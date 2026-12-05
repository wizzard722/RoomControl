"""Linked rooms on several floors: motion goes one floor up or down only
(ground floor → 1st, not 2nd; 1st → both; 2nd → 1st, not ground floor)."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr, floor_registry as fr
from roomcontrol.const import DOMAIN
from roomcontrol.light import RoomControlLight
from roomcontrol.rooms import motion_group, linked_group, group_motion_sensors

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def setup():
    hass = HomeAssistant(tempfile.mkdtemp())
    await fr.async_load(hass); await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass)
    await hass.async_start()
    floors = fr.async_get(hass)
    # Created out of order: the order comes from the level.
    f2 = floors.async_create("Tweede", level=2); f0 = floors.async_create("Begane grond", level=0)
    f1 = floors.async_create("Eerste", level=1)
    areas = ar.async_get(hass)
    ids = {}
    for key, name, floor in (("bg", "Hal", f0), ("e1", "Overloop 1", f1), ("e2", "Overloop 2", f2),
                             ("bg2", "Gang", f0), ("zolder", "Zolder", None)):
        ids[key] = areas.async_create(name, floor_id=floor.floor_id if floor else None).id
    return hass, ids

async def lamps_test():
    hass, ids = await setup()
    async def lon(c):
        for x in [c.data["entity_id"]] if isinstance(c.data["entity_id"], str) else c.data["entity_id"]:
            hass.states.async_set(x, "on")
    async def loff(c):
        for x in [c.data["entity_id"]] if isinstance(c.data["entity_id"], str) else c.data["entity_id"]:
            hass.states.async_set(x, "off")
    hass.services.async_register("light", "turn_on", lon); hass.services.async_register("light", "turn_off", loff)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    keys = ("bg", "e1", "e2")
    # A chain like a staircase: ground floor ↔ 1st (set on the ground floor), 1st ↔ 2nd (set on the 2nd).
    rooms = [
        {"area_id": ids["bg"], "lights": [{"entity_id": "light.bg"}], "motion_sensors": ["binary_sensor.bg"], "linked_rooms": [ids["e1"]]},
        {"area_id": ids["e1"], "lights": [{"entity_id": "light.e1"}], "motion_sensors": ["binary_sensor.e1"]},
        {"area_id": ids["e2"], "lights": [{"entity_id": "light.e2"}], "motion_sensors": ["binary_sensor.e2"], "linked_rooms": [ids["e1"]]},
    ]
    hass.data[DOMAIN] = {"rooms": rooms, "entities": {}, "settings": {}}
    ents = {}
    for k in keys:
        hass.states.async_set(f"light.{k}", "off"); hass.states.async_set(f"binary_sensor.{k}", "off")
    for k in keys:
        e = RoomControlLight(hass, ids[k]); e.hass = hass; e.entity_id = f"light.rc_{k}"; e._members = [f"light.{k}"]
        await e.async_added_to_hass(); ents[k] = e
    await hass.async_block_till_done()
    state = lambda: {k: hass.states.get(f"light.{k}").state for k in keys}

    async def motion(k):
        for x in keys:
            hass.states.async_set(f"light.{x}", "off")
        hass.states.async_set(f"binary_sensor.{k}", "on"); await hass.async_block_till_done()
        got = state()
        hass.states.async_set(f"binary_sensor.{k}", "off"); await hass.async_block_till_done()
        return got

    check("motion ground floor → 1st on, 2nd not", await motion("bg"), {"bg": "on", "e1": "on", "e2": "off"})
    check("motion 1st floor → ground floor and 2nd on", await motion("e1"), {"bg": "on", "e1": "on", "e2": "on"})
    check("motion 2nd floor → 1st on, ground floor not", await motion("e2"), {"bg": "off", "e1": "on", "e2": "on"})
    # Off-timer: the 2nd floor's own motion keeps the 1st floor on but not the ground floor.
    hass.states.async_set("binary_sensor.e2", "on"); await hass.async_block_till_done()
    check("2nd floor motion holds 1st floor", ents["e1"]._any_motion(), True)
    check("2nd floor motion does not hold ground floor", ents["bg"]._any_motion(), False)
    check("status: motion_rooms of ground floor", ents["bg"].extra_state_attributes.get("motion_rooms"), [ids["e1"]])
    check("status: linked_rooms unchanged (whole group)", sorted(ents["bg"].extra_state_attributes.get("linked_rooms")), sorted([ids["e1"], ids["e2"]]))
    for e in ents.values():
        await e.async_will_remove_from_hass()
    await hass.async_stop()

async def group_test():
    hass, ids = await setup()
    def links(*pairs, extra=()):
        rooms = {}
        for a, b in pairs:
            rooms.setdefault(ids[a], {"area_id": ids[a], "linked_rooms": []})["linked_rooms"].append(ids[b])
            rooms.setdefault(ids[b], {"area_id": ids[b], "linked_rooms": []})
        for k in extra:
            rooms.setdefault(ids[k], {"area_id": ids[k], "linked_rooms": []})
        for k, r in rooms.items():
            r["motion_sensors"] = [f"binary_sensor.{next(n for n, v in ids.items() if v == k)}"]
        hass.data[DOMAIN] = {"rooms": list(rooms.values()), "entities": {}, "settings": {}}
    name = {v: k for k, v in ids.items()}
    mg = lambda k: sorted(name[a] for a in motion_group(hass, ids[k]))

    links(("bg", "e1"), ("e1", "e2"))
    check("chain: ground floor", mg("bg"), ["bg", "e1"])
    check("chain: 1st floor", mg("e1"), ["bg", "e1", "e2"])
    check("chain: 2nd floor", mg("e2"), ["e1", "e2"])
    check("chain: sensors of ground floor", sorted(group_motion_sensors(hass, ids["bg"])), ["binary_sensor.bg", "binary_sensor.e1"])
    check("chain: linked_group still whole group", len(linked_group(hass, ids["bg"])), 3)

    links(("bg", "e2"))
    check("only ground floor + 2nd: neighbours", mg("bg"), ["bg", "e2"])

    links(("bg", "bg2"), ("bg2", "e1"), ("e1", "e2"))
    check("two rooms on the ground floor: both with the 1st", mg("bg"), ["bg", "bg2", "e1"])
    check("two rooms on the ground floor: 1st sees both + 2nd", mg("e1"), ["bg", "bg2", "e1", "e2"])
    check("two rooms on the ground floor: 2nd sees only 1st", mg("e2"), ["e1", "e2"])

    links(("bg", "e1"), ("e1", "e2"), ("e2", "zolder"))
    check("room without floor shares with all", mg("zolder"), ["bg", "e1", "e2", "zolder"])
    check("ground floor sees room without floor", mg("bg"), ["bg", "e1", "zolder"])

    # All on one floor / no floors: the whole group, as before.
    areas = ar.async_get(hass)
    for k in ("e1", "e2"):
        areas.async_update(ids[k], floor_id=None)
    links(("bg", "e1"), ("e1", "e2"))
    check("without floors: whole group", mg("bg"), ["bg", "e1", "e2"])
    await hass.async_stop()

async def main():
    await lamps_test()
    await group_test()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
