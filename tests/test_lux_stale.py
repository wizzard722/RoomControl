"""Lux sensor without a usable value: unavailable, or its value old (not
reported for LUX_STALE_HOURS, e.g. an empty battery keeps the last value).
Lux control then steps aside and motion + sun down switch the lamps; the
diagnosis shows the sensor, its value and how long ago it reported."""
import asyncio, sys, tempfile, types
from datetime import timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN, LUX_STALE_HOURS
from roomcontrol.light import RoomControlLight
import roomcontrol.rooms as R

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

class Clock:
    """rooms.dt_util with a clock that runs `ahead` later than the real one."""
    ahead = timedelta(0)
    def __getattr__(self, name): return getattr(dt_util, name)
    def utcnow(self): return dt_util.utcnow() + self.ahead
clock = Clock(); R.dt_util = clock

async def setup(lux="63", home=True):
    hass = HomeAssistant(tempfile.mkdtemp())
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    lamp = "light.lamp"
    async def on(c): hass.states.async_set(lamp, "on", {"brightness": 128})
    async def off(c): hass.states.async_set(lamp, "off")
    hass.services.async_register("light", "turn_on", on); hass.services.async_register("light", "turn_off", off)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    a = ar.async_get(hass).async_create("Huiskamer")
    hass.states.async_set(lamp, "off"); hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("sensor.lux", lux, {"friendly_name": "Huiskamer lichtsterkte"})
    g = {"id": "g1", "lights": [lamp], "lux_control": True, **({"lux_home": True} if home else {})}
    room = {"area_id": a.id, "lights": [{"entity_id": lamp}], "lux_sensors": ["sensor.lux"], "target_lux": 50,
            "dark_lux": 40, "motion_sensors": ["binary_sensor.m"], "motion_off_delay": 60, "groups": [g]}
    hass.data[DOMAIN] = {"rooms": [room], "settings": {"persons": ["person.a"]}, "entities": {}}
    hass.states.async_set("person.a", "home")
    e = RoomControlLight(hass, a.id); e.hass = hass; e.entity_id = "light.rc_h"; e._members = [lamp]
    e.async_write_ha_state = lambda: None
    await e.async_added_to_hass()
    e._last_motion_at = dt_util.utcnow() - timedelta(hours=1)
    return hass, e, lamp

def st(hass, lamp):
    return hass.states.get(lamp).state

async def motion(hass):
    hass.states.async_set("binary_sensor.m", "on"); await hass.async_block_till_done(); await asyncio.sleep(0.05)

async def main():
    # 1. Fresh 63 lx, target 50: lux control decides, too light → stays off (as set).
    clock.ahead = timedelta(0)
    hass, e, lamp = await setup()
    check("fresh: reading counts", R.room_lux(hass, e._room), 63.0)
    check("fresh: lux control drives", e._lux_lamps_now(), [lamp])
    await motion(hass); e._regulate_lux(force=True); await asyncio.sleep(0.05)
    check("fresh 63 lx: stays off", st(hass, lamp), "off")
    # 2. Same value, but not reported for LUX_STALE_HOURS: old → does not count.
    clock.ahead = timedelta(hours=LUX_STALE_HOURS, minutes=5)
    r = R.lux_sensor_reading(hass, "sensor.lux")
    check("old: marked stale", (r["value"], r["stale"], r["ok"], r["name"]), (63, True, False, "Huiskamer lichtsterkte"))
    check("old: age in minutes", r["age"] >= LUX_STALE_HOURS * 60, True)
    check("old: room lux None", R.room_lux(hass, e._room), None)
    check("old: lux control steps aside", e._lux_lamps_now(), [])
    check("old: chip says why", (e.lux_status() or {}).get("paused"), "no_lux")
    check("old: dark (no value counts as dark)", e._is_dark(), True)
    check("old: motion may switch", e._motion_ok(lamp), True)
    hass.states.async_set("binary_sensor.m", "off"); await hass.async_block_till_done()
    await motion(hass)
    check("old: motion + sun down → on", st(hass, lamp), "on")
    now = e.debug_now()
    b = now["bundles"][0]
    check("diagnosis: motion decides", (b["wants"], b["rules"]["win"]), ("motion", "motion"))
    check("diagnosis: lux rule shows the sensor", [s["name"] for s in b["rules"]["d"]["lux"]["sensors"]], ["Huiskamer lichtsterkte"])
    check("diagnosis: lux_sensors stale", [s["stale"] for s in now["lux_sensors"]], [True])
    await hass.async_stop()
    # 3. Unavailable: no value → same fallback.
    clock.ahead = timedelta(0)
    hass, e, lamp = await setup(lux="unavailable")
    r = R.lux_sensor_reading(hass, "sensor.lux")
    check("unavailable: no value", (r["value"], r["state"], r["ok"]), (None, "unavailable", False))
    check("unavailable: lux control steps aside", e._lux_lamps_now(), [])
    await motion(hass)
    check("unavailable: motion + sun down → on", st(hass, lamp), "on")
    # 4. Sensor back with a fresh value: lux control drives again.
    hass.states.async_set("sensor.lux", "5", {"friendly_name": "Huiskamer lichtsterkte"})
    check("back: lux control again", e._lux_lamps_now(), [lamp])
    await hass.async_stop()
    # 5. Missing entity.
    hass = HomeAssistant(tempfile.mkdtemp())
    check("missing entity", R.lux_sensor_reading(hass, "sensor.gone"),
          {"entity": "sensor.gone", "name": "sensor.gone", "state": None, "value": None, "age": None, "ok": False})
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    if not ok: sys.exit(1)

asyncio.run(main())
