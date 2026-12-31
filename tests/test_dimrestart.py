"""Dim switched on by hand stays on after a restart of Home Assistant."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from roomcontrol.const import DOMAIN
from roomcontrol.light import RoomControlLight
from roomcontrol.memory import Memory
import roomcontrol.switch as SW

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

ALARM = "alarm_control_panel.huis"

async def boot(d, settings, alarm, last):
    """Start Home Assistant with two rooms and the All dim switch; `last` = its state before the restart."""
    hass = HomeAssistant(d)
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    async def nop(c): pass
    for s in ("turn_on", "turn_off"):
        hass.services.async_register("light", s, nop)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    if alarm:
        hass.states.async_set(ALARM, alarm)
    reg = ar.async_get(hass); rooms = []
    for name, lamp in (("Woonkamer", "light.wk"), ("Keuken", "light.ke")):
        a = reg.async_get_area_by_name(name) or reg.async_create(name)
        hass.states.async_set(lamp, "on", {"brightness": 200})
        rooms.append({"area_id": a.id, "lights": [{"entity_id": lamp}], "groups": [{"id": "g1", "lights": [lamp]}]})
    hass.data[DOMAIN] = {"rooms": rooms, "settings": settings, "entities": {}}
    mem = Memory(hass); await mem.async_load(); mem.start(); hass.data[DOMAIN]["memory"] = mem
    ents = []
    for r, lamp in zip(rooms, ("light.wk", "light.ke")):
        e = RoomControlLight(hass, r["area_id"]); e.hass = hass; e.entity_id = f"light.rc_{lamp[6:]}"
        e._members = [lamp]; await e.async_added_to_hass(); ents.append(e)
    sw = SW.AllDimSwitch(); sw.hass = hass; sw.entity_id = "switch.roomcontrol_generiek_alles_dim"
    async def last_state(): return last
    sw.async_get_last_state = last_state
    await sw.async_added_to_hass(); await hass.async_block_till_done()
    return hass, ents, sw

async def restart(settings, before, after, dim_all, late=None):
    """Dim by hand (one room, or all), restart, and what the rooms and All dim are then."""
    d = tempfile.mkdtemp()
    hass, ents, sw = await boot(d, settings, before, None)
    if dim_all: await sw.async_turn_on()
    else: await ents[0].async_set_dim(True)
    await hass.async_block_till_done()
    last = State.from_dict(hass.states.get(sw.entity_id).as_dict())
    await hass.async_stop()
    hass, ents, sw = await boot(d, settings, after, last)
    if late:
        hass.states.async_set(ALARM, late); await hass.async_block_till_done()
    got = tuple(e.dimmed for e in ents)
    await hass.async_stop()
    return got

async def main():
    follow = {"alarm_entity": ALARM}
    check("one room, no alarm", await restart({}, None, None, False), (True, False))
    check("all dim, no alarm", await restart({}, None, None, True), (True, True))
    check("one room, alarm stays disarmed", await restart(follow, "disarmed", "disarmed", False), (True, False))
    check("all dim, alarm stays disarmed", await restart(follow, "disarmed", "disarmed", True), (True, True))
    check("one room, alarm disarmed but late", await restart(follow, "disarmed", "unavailable", False, late="disarmed"), (True, False))
    check("all dim, disarmed while down, alarm late", await restart(follow, "armed_away", "unavailable", True, late="disarmed"), (False, False))
    check("one room, armed away", await restart(follow, "armed_away", "armed_away", False), (True, False))
    check("disarmed while down: all back", await restart(follow, "armed_away", "disarmed", True), (False, False))
    check("armed home while down: all dim", await restart(follow, "disarmed", "armed_home", False), (True, True))
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
