"""Doel-lux: only without a running time slot, only with someone in the room
(motion, or within the grace period); off when nobody is there; day and night;
a brightness set by hand counts for 30 minutes."""
import asyncio, sys, tempfile, types
from datetime import timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
from roomcontrol.light import RoomControlLight
import roomcontrol.light as L

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def setup(sun="above_horizon", slot=False, daylight=50, home=False):
    hass = HomeAssistant(tempfile.mkdtemp())
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    lamp = "light.lamp"
    def lux_now():
        st = hass.states.get(lamp); b = st.attributes.get("brightness", 0) if st and st.state == "on" else 0
        return daylight + b * 2
    async def on(c):
        b = c.data.get("brightness") or (round(c.data["brightness_pct"] * 2.55) if "brightness_pct" in c.data else 255)
        hass.states.async_set(lamp, "on", {"brightness": b}); hass.states.async_set("sensor.lux", str(lux_now()))
    async def off(c):
        hass.states.async_set(lamp, "off"); hass.states.async_set("sensor.lux", str(lux_now()))
    hass.services.async_register("light", "turn_on", on); hass.services.async_register("light", "turn_off", off)
    hass.states.async_set("sun.sun", sun, {"elevation": 30 if sun == "above_horizon" else -20})
    a = ar.async_get(hass).async_create("Kantoor")
    hass.states.async_set(lamp, "off"); hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("sensor.lux", str(lux_now()))
    g = {"id": "g1", "lights": [lamp], "lux_control": True, **({"lux_home": True} if home else {})}
    if slot:
        g.update({"own_times": True, "slots": [{"days": [0,1,2,3,4,5,6], "start": {"type": "time", "time": "00:00"},
                                                "end": {"type": "time", "time": "23:59"}}]})
    room = {"area_id": a.id, "lights": [{"entity_id": lamp}], "lux_sensors": ["sensor.lux"], "target_lux": 300,
            "motion_sensors": ["binary_sensor.m"], "motion_off_delay": 60, "groups": [g]}
    hass.data[DOMAIN] = {"rooms": [room], "settings": {"persons": ["person.a"], "alarm_entity": "alarm_control_panel.h"}, "entities": {}}
    hass.states.async_set("person.a", "home"); hass.states.async_set("alarm_control_panel.h", "disarmed")
    e = RoomControlLight(hass, a.id); e.hass = hass; e.entity_id = "light.rc_k"; e._members = [lamp]
    e.async_write_ha_state = lambda: None
    await e.async_added_to_hass()
    e._last_motion_at = dt_util.utcnow() - timedelta(hours=1)
    return hass, e, lamp

def st(hass, lamp):
    s = hass.states.get(lamp); return s.attributes.get("brightness") if s.state == "on" else "off"

async def run(hass, e, n=12):
    t = dt_util.utcnow()
    for _ in range(n):
        t += timedelta(seconds=40); e._regulate_lux(now=t); await asyncio.sleep(0.02)

async def main():
    # 1. Nobody in the room: nothing happens, also when it is too dark.
    hass, e, lamp = await setup()
    await run(hass, e); check("nobody: stays off", st(hass, lamp), "off")
    check("chip: paused nobody", (e.lux_status() or {}).get("paused"), "nobody")
    # 2. Motion, too dark: on, and brighter towards the target.
    hass.states.async_set("binary_sensor.m", "on"); await hass.async_block_till_done(); await asyncio.sleep(0.05)
    check("motion: switched on at once", st(hass, lamp) != "off", True)
    await run(hass, e)
    b = st(hass, lamp); check("motion: brighter towards 300 lux", isinstance(b, int) and 100 <= b <= 140, True)
    check("chip: regulating", (e.lux_status() or {}).get("paused"), None)
    # 3. Motion gone: grace period; after it, off (tick backup).
    hass.states.async_set("binary_sensor.m", "off"); await hass.async_block_till_done()
    check("motion gone: grace period runs for the lux lamp", e._cancel_motion_off is not None, True)
    e._last_motion_at = dt_util.utcnow() - timedelta(seconds=120)
    if e._cancel_motion_off: e._cancel_motion_off(); e._cancel_motion_off = None
    e._lux_tick(); await asyncio.sleep(0.05)
    check("nobody any more: off", st(hass, lamp), "off")
    await hass.async_stop()

    # 4. Night (sun down): also regulated.
    hass, e, lamp = await setup(sun="below_horizon", daylight=0)
    hass.states.async_set("binary_sensor.m", "on"); await hass.async_block_till_done(); await asyncio.sleep(0.05)
    await run(hass, e)
    b = st(hass, lamp); check("night: regulated to the target", isinstance(b, int) and 130 <= b <= 170, True)
    await hass.async_stop()

    # 5. Time slot running: lux control does nothing.
    hass, e, lamp = await setup(slot=True)
    check("slot: no lux lamps", e._lux_lamps_now(), [])
    check("chip: paused slot", (e.lux_status() or {}).get("paused"), "slot")
    await hass.async_stop()

    # 6. Set by hand: left alone, for 30 minutes.
    hass, e, lamp = await setup(daylight=0)
    hass.states.async_set("binary_sensor.m", "on"); await hass.async_block_till_done(); await asyncio.sleep(0.05)
    await run(hass, e)
    e._hand_set.add(lamp); e._hand_set_at[lamp] = dt_util.utcnow()
    hass.states.async_set(lamp, "on", {"brightness": 40}); hass.states.async_set("sensor.lux", "80")
    await run(hass, e, 3); check("hand: brightness kept", st(hass, lamp), 40)
    check("chip: paused hand", (e.lux_status() or {}).get("paused"), "hand")
    e._hand_set_at[lamp] = dt_util.utcnow() - timedelta(minutes=31)
    await run(hass, e, 6); check("hand over after 30 min: regulated again", (st(hass, lamp) or 0) > 40, True)
    # 7. Late brightness report of what RoomControl asked: not by hand.
    check("as commanded", e._as_commanded(lamp, hass.data[DOMAIN]["wanted"][lamp]["brightness"] + 2), True)
    check("other brightness: not as commanded", e._as_commanded(lamp, 10), False)
    await hass.async_stop()
    # 8. "Someone home" bundle: on without motion, off when nobody home, off once at night.
    hass, e, lamp = await setup(daylight=0, home=True)
    await run(hass, e, 6)
    check("home: on without motion", st(hass, lamp) != "off", True)
    check("home: no grace period for it", e._idle_lamps(), [])
    hass.states.async_set("person.a", "not_home"); await hass.async_block_till_done(); await asyncio.sleep(0.05)
    check("home: nobody home → off at once", st(hass, lamp), "off")
    check("chip: away", (e.lux_status() or {}).get("paused"), "away")
    hass.states.async_set("person.a", "home"); await hass.async_block_till_done(); await asyncio.sleep(0.05)
    await run(hass, e, 3)
    check("home: back home → on", st(hass, lamp) != "off", True)
    hass.states.async_set("alarm_control_panel.h", "armed_night"); await hass.async_block_till_done()
    e._lux_tick(); await asyncio.sleep(0.05)
    check("home: armed night → off", st(hass, lamp), "off")
    hass.states.async_set(lamp, "on", {"brightness": 80}); e._lux_tick(); await asyncio.sleep(0.05)
    check("home: switched on by hand at night stays on", st(hass, lamp), 80)
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
