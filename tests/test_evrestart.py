"""After a restart (Home Assistant or a reload of RoomControl) the car's
charging is seen again: a running session is not ended while the sensors
are still unknown, the car's last charging state counts until its sensor
reports, a sensor that comes back starts a check at once, and the Store is
written on unload."""
import asyncio, sys, tempfile, types
from datetime import timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util
import roomcontrol.energy as E
ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))
async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await ar.async_load(hass); await hass.async_start()
    S = hass.states.async_set
    cfg = {"phases": 1, "phase_sensors": {"L1": "sensor.net"}, "charger_room": "garage", "charge_from_kw": 1.2,
           "charging_sensor": "sensor.car_charging"}
    hass.data["roomcontrol"] = {"rooms": [], "settings": {"energy": cfg}}
    t = [dt_util.utcnow()]; E.dt_util.utcnow = lambda: t[0]
    def go(mins):
        t[0] = t[0] + timedelta(minutes=mins)

    # 1. Charging before the stop: power and the car both say so.
    en = E.Energy(hass); await en.async_load()
    S("sensor.net", "3600", {"unit_of_measurement": "W"}); S("sensor.car_charging", "charging")
    en._tick(); go(5); en._tick()
    check("charging before the restart", (en.last_status["car"]["charging"], en.charging_since is not None), (True, True))
    since = en.charging_since
    en.stop(); await en.async_flush()  # unload (a reload) writes the Store at once
    saved = await E.Energy(hass)._store.async_load() or {}
    check("store holds the session and the car's state",
          (saved.get("current") is not None, (saved.get("car") or {}).get("charging")), (True, True))

    # 2. Start again with every sensor unknown (Home Assistant just booted).
    S("sensor.net", "unavailable"); S("sensor.car_charging", "unknown")
    go(1)
    en2 = E.Energy(hass); await en2.async_load()
    en2._tick()
    c = en2.last_status["car"]
    check("sensors unknown: still charging, from the car's last state", (c["charging"], c["why"], c["car_says_remembered"]), (True, "car_before_start", True))
    check("the session carries on (not ended)", (en2.charging_since == since, len(en2.sessions)), (True, 0))

    # 3. No car memory (only power): the session waits for the phase sensor.
    en2._car_said = None
    en2._tick(); c = en2.last_status["car"]
    check("no phase value, no car value: session held", (c["charging"], c["why"], c["kw"]), (True, "starting", 0.0))
    check("held session not ended", en2.charging_since == since, True)

    # 4. The phase sensor comes back: a check runs at once (no 90 s confirmation for the running session).
    en2.start(); await hass.async_block_till_done()
    S("sensor.net", "3500", {"unit_of_measurement": "W"}); await hass.async_block_till_done()
    c = en2.last_status["car"]
    check("sensor back → checked at once, charging by power", (c["charging"], c["why"]), (True, "power"))
    en2.stop()

    # 5. After STARTUP_HOLD the memory no longer counts and an unknown phase ends the session.
    S("sensor.net", "unavailable"); S("sensor.car_charging", "unavailable")
    en2._car_said = {"charging": True, "at": t[0].isoformat()}
    go(31); en2._tick(); c = en2.last_status["car"]
    check("after 30 min: no guessing any more", (c["charging"], c["why"], en2.charging_since), (False, "no_phase_sensor", None))

    # 6. A car memory older than CAR_MEMORY_MAX does not count.
    en3 = E.Energy(hass); await en3.async_load(); en3.charging_since = None
    en3._car_said = {"charging": True, "at": (t[0] - timedelta(hours=3)).isoformat()}
    en3._tick(); c = en3.last_status["car"]
    check("old car state ignored", c["charging"], False)

    # 7. The car's real state wins over the memory and is remembered.
    S("sensor.car_charging", "off"); en3._tick()
    check("car says off → remembered off", (en3.last_status["car"]["charging"], en3._car_said["charging"]), (False, False))

    # 8. No session before the stop, power above the limit at start: confirmed like always (90 s).
    en4 = E.Energy(hass); await en4.async_load(); en4.sessions = []; en4.charging_since = None; en4._car_said = None
    S("sensor.car_charging", "unknown"); S("sensor.net", "3600", {"unit_of_measurement": "W"})
    en4._tick(); check("new session still confirms", en4.last_status["car"]["why"], "confirming")
    t[0] = t[0] + timedelta(seconds=95); en4._tick(); check("then charging", en4.last_status["car"]["charging"], True)

    # 9. start() runs a first check right away when Home Assistant already runs (reload).
    en5 = E.Energy(hass); await en5.async_load(); en5.start(); await hass.async_block_till_done()
    check("reload: first check at once", en5.last_status is not None, True)
    en5.stop()
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
