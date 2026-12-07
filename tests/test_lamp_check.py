"""Periodic lamp check: lamps are put back to what the rules want now (a
command that got lost, a lamp back on after a power cut), but a lamp switched
by hand (wall switch, app, the panel) stays as it is, also during a time slot
after sunset; a lamp that keeps refusing is tried at most LAMP_CHECK_MAX_FIXES
times an hour."""
import asyncio, sys, tempfile, types
from datetime import timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN, LAMP_CHECK_MAX_FIXES
import roomcontrol.light as L

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

class Clock:
    """light.dt_util with a clock that runs `ahead` later than the real one."""
    ahead = timedelta(0)
    def __getattr__(self, name): return getattr(dt_util, name)
    def utcnow(self): return dt_util.utcnow() + self.ahead
import roomcontrol.control as C
clock = Clock(); L.dt_util = clock; C.dt_util = clock

ALWAYS = {"days": list(range(7)), "start": {"type": "time", "time": "00:00"}, "end": {"type": "time", "time": "00:00"},
          "holiday": "normal"}

async def setup(slot=True, full=False, memory=None, start="off"):
    clock.ahead = timedelta(0)
    hass = HomeAssistant(tempfile.mkdtemp())
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    lamp = "light.lamp"
    lost = {"on": False}  # True: the lamp misses commands
    calls = []
    async def on(c):
        calls.append("on")
        if not lost["on"]: hass.states.async_set(lamp, "on", {"brightness": 128})
    async def off(c):
        calls.append("off")
        if not lost["on"]: hass.states.async_set(lamp, "off")
    hass.services.async_register("light", "turn_on", on); hass.services.async_register("light", "turn_off", off)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    a = ar.async_get(hass).async_create("Huiskamer")
    hass.states.async_set(lamp, start); hass.states.async_set("binary_sensor.m", "off")
    g = {"id": "g1", "lights": [lamp], **({"own_times": True, "slots": [ALWAYS]} if slot else {})}
    room = {"area_id": a.id, "lights": [{"entity_id": lamp}], "motion_sensors": ["binary_sensor.m"],
            "motion_off_delay": 60, "groups": [g], **({"full_control": True} if full else {})}
    hass.data[DOMAIN] = {"rooms": [room], "settings": {"persons": ["person.a"]}, "entities": {}}
    hass.states.async_set("person.a", "home")
    from roomcontrol.memory import Memory
    mem = Memory(hass); mem.data = dict(memory or {}); hass.data[DOMAIN]["memory"] = mem
    e = L.RoomControlLight(hass, a.id); e.hass = hass; e.entity_id = "light.rc_h"; e._members = [lamp]
    e.async_write_ha_state = lambda: None
    await e.async_added_to_hass()
    hass.data[DOMAIN]["entities"][a.id] = e
    await settle(hass)
    return hass, e, lamp, lost, calls

async def settle(hass):
    for _ in range(3):
        await hass.async_block_till_done(); await asyncio.sleep(0.02)

def st(hass, lamp):
    return hass.states.get(lamp).state

async def later(hass, e, minutes=2):
    """Time passes (no settling any more) and the periodic check runs."""
    clock.ahead += timedelta(minutes=minutes)
    e._lamp_check(); await settle(hass)

async def main():
    # 1. Slot + dark: the slot switches the lamp on at start.
    hass, e, lamp, lost, calls = await setup()
    check("slot dark: on at start", st(hass, lamp), "on")
    check("expected: on by the slot", e.lamp_expected(), {lamp: (True, "slot")})
    # The lamp drops off the network and comes back off (lost its state): put back.
    hass.states.async_set(lamp, "unavailable"); await settle(hass)
    hass.states.async_set(lamp, "off"); await settle(hass)
    check("back from unavailable: not by hand", lamp in e._hand_switch, False)
    check("back from unavailable: check scheduled", e._lamp_check_soon is not None, True)
    await later(hass, e)
    check("check: back on", st(hass, lamp), "on")
    # 2. Switched off by hand (wall switch) during the slot: stays off.
    clock.ahead += timedelta(minutes=5)
    hass.states.async_set(lamp, "off"); await settle(hass)
    check("wall switch off: by hand", lamp in e._hand_switch, True)
    e._keep_evening_on(); await settle(hass)
    check("evening loop leaves the hand-off lamp", st(hass, lamp), "off")
    await later(hass, e)
    check("check leaves the hand-off lamp", st(hass, lamp), "off")
    # RoomControl switches it itself again (here: the slot re-applied by an auto on): normal again.
    e._auto_on("own times", lamps=[lamp]); await settle(hass)
    check("RoomControl switches it again: no longer by hand", (st(hass, lamp), lamp in e._hand_switch), ("on", False))
    await hass.async_stop()

    # 3. No slot: RoomControl switched it off last; power cut → lamp comes back on → off again.
    hass, e, lamp, lost, calls = await setup(slot=False)
    e._auto_off("no motion", lamps=[lamp]); await settle(hass)
    hass.states.async_set(lamp, "on", {"brightness": 255}); await settle(hass)  # wall switch, not after unavailable
    check("switched on by hand: kept", lamp in e._hand_switch, True)
    await later(hass, e)
    check("hand on stays on", st(hass, lamp), "on")
    e._auto_off("no motion", lamps=[lamp]); await settle(hass)
    check("RoomControl off: hand flag gone", (st(hass, lamp), lamp in e._hand_switch), ("off", False))
    hass.states.async_set(lamp, "unavailable"); await settle(hass)
    hass.states.async_set(lamp, "on", {"brightness": 255}); await settle(hass)  # power back: lamp on by itself
    check("power back: not by hand", lamp in e._hand_switch, False)
    check("expected: off", e.lamp_expected(), {lamp: (False, "off")})
    e._lamp_check(); await settle(hass)
    check("settling: not yet", st(hass, lamp), "on")
    await later(hass, e)
    check("power back: off again", st(hass, lamp), "off")
    # Motion holds it: motion on → expected on by motion, not off.
    hass.states.async_set("binary_sensor.m", "on"); await settle(hass)
    check("motion: on", st(hass, lamp), "on")
    check("expected: on by motion", e.lamp_expected().get(lamp), (True, "motion"))
    # A missed off while motion runs: nothing to fix (motion wants it on).
    await hass.async_stop()

    # 4. Panel: a bundle switched off through RoomControl during the slot stays off.
    hass, e, lamp, lost, calls = await setup()
    await e.async_call_lamps("turn_off", [lamp]); await settle(hass)
    check("panel off: by hand", (st(hass, lamp), lamp in e._hand_switch), ("off", True))
    clock.ahead += timedelta(minutes=2)
    e._keep_evening_on(); await later(hass, e)
    check("panel off stays off", st(hass, lamp), "off")
    saved = {e._memory_key(): e._memory_data()}
    check("memory: hand switch kept", list(saved[e._memory_key()]["hand_switch"]), [lamp])
    check("memory: last command kept", saved[e._memory_key()]["wanted"][lamp]["on"], False)
    await hass.async_stop()

    # 4b. After a restart: the lamp switched off by hand stays off (slot + dark).
    hass, e, lamp, lost, calls = await setup(memory=saved)
    check("restart: hand switch restored", (lamp in e._hand_switch, st(hass, lamp)), (True, "off"))
    await later(hass, e)
    check("restart: check leaves it", st(hass, lamp), "off")
    await hass.async_stop()

    # 4c. After a restart: RoomControl's last "off" is known; a lamp on after the power came back goes off.
    hass, e, lamp, lost, calls = await setup(slot=False)
    e._auto_off("no motion", lamps=[lamp]); await settle(hass)
    saved = {e._memory_key(): e._memory_data()}
    await hass.async_stop()
    hass, e, lamp, lost, calls = await setup(slot=False, memory=saved, start="on")  # on by itself while down
    check("restart: last off restored", e.lamp_expected(), {lamp: (False, "off")})
    await later(hass, e)
    check("restart: power-on lamp off again", st(hass, lamp), "off")
    await hass.async_stop()

    # 5. A lamp that keeps missing its commands: at most LAMP_CHECK_MAX_FIXES tries an hour.
    hass, e, lamp, lost, calls = await setup()
    lost["on"] = True
    hass.states.async_set(lamp, "unavailable"); await settle(hass)
    hass.states.async_set(lamp, "off"); await settle(hass)
    calls.clear()
    for _ in range(LAMP_CHECK_MAX_FIXES + 2):
        await later(hass, e, 6)
    check("refusing lamp: tries", calls.count("on"), LAMP_CHECK_MAX_FIXES)
    check("refusing lamp: gave up", lamp in e._lamp_gave_up, True)
    await later(hass, e, 61)
    check("an hour later: tries again", calls.count("on"), LAMP_CHECK_MAX_FIXES + 1)
    await hass.async_stop()

    # 6. Manual control / full control: nothing checked.
    hass, e, lamp, lost, calls = await setup()
    e.async_set_manual(60)
    check("manual: nothing expected", e.lamp_expected(), {})
    await hass.async_stop()
    hass, e, lamp, lost, calls = await setup(full=True)
    check("full control: nothing expected", e.lamp_expected(), {})
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    if not ok: sys.exit(1)

asyncio.run(main())
