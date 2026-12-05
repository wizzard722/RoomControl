"""Light bundle tile dragged on the panel (roomcontrol/bundle_level): the lamps
go to the dragged level by hand, also over a fixed level and a running Dim;
0% switches them off; Dim starting again dims them as usual."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from roomcontrol.const import DOMAIN
from roomcontrol.light import RoomControlLight

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def setup():
    hass = HomeAssistant(tempfile.mkdtemp())
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    lamp = "light.lamp"
    async def on(c):
        cur = hass.states.get(lamp)
        b = c.data.get("brightness") or (round(c.data["brightness_pct"] * 2.55) if "brightness_pct" in c.data
                                         else (cur.attributes.get("brightness", 255) if cur and cur.state == "on" else 255))
        hass.states.async_set(lamp, "on", {"brightness": b})
    async def off(c):
        hass.states.async_set(lamp, "off")
    hass.services.async_register("light", "turn_on", on); hass.services.async_register("light", "turn_off", off)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -20})
    a = ar.async_get(hass).async_create("Huiskamer")
    hass.states.async_set(lamp, "off")
    g = {"id": "g1", "lights": [lamp]}
    room = {"area_id": a.id, "lights": [{"entity_id": lamp}], "groups": [g], "fixed_levels": {lamp: 80}}
    hass.data[DOMAIN] = {"rooms": [room], "settings": {}, "entities": {}}
    e = RoomControlLight(hass, a.id); e.hass = hass; e.entity_id = "light.rc_h"; e._members = [lamp]
    e.async_write_ha_state = lambda: None
    await e.async_added_to_hass()
    return hass, e, lamp

def st(hass, lamp):
    s = hass.states.get(lamp); return round(s.attributes.get("brightness") / 2.55) if s.state == "on" else "off"

async def settle(hass):
    for _ in range(4):
        await hass.async_block_till_done(); await asyncio.sleep(0.02)

async def main():
    hass, e, lamp = await setup()
    check("fixed level is 80%", e._fixed_levels().get(lamp), 80)
    await e.async_set_hand_level([lamp], 40); await settle(hass)
    check("dragged from off: 40%, not the fixed 80%", st(hass, lamp), 40)
    check("counts as set by hand", lamp in e._hand_set, True)
    await e.async_set_hand_level([lamp], 65); await settle(hass)
    check("dragged further: 65%", st(hass, lamp), 65)
    await e.async_set_hand_level([lamp], 0); await settle(hass)
    check("dragged to 0%: off", st(hass, lamp), "off")
    check("off: no longer set by hand", lamp in e._hand_set, False)
    await e.async_set_hand_level(["light.other"], 50); await settle(hass)
    check("lamp outside the room: ignored", st(hass, lamp), "off")
    # Dim running: a dragged level wins for now.
    await e.async_set_dim(True); await settle(hass)
    await e.async_set_hand_level([lamp], 60); await settle(hass)
    check("during Dim: dragged level 60% kept", st(hass, lamp), 60)
    # Dim starting again dims it as usual.
    await e.async_set_dim(False); await settle(hass)
    await e.async_set_dim(True); await settle(hass)
    check("Dim starting again: 1%", st(hass, lamp), 1)
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
