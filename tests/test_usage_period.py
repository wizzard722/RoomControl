import asyncio, sys, tempfile, types
from datetime import datetime, date
from unittest.mock import patch
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.energy_meter as EM

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

def day(k, hal, car=0.0, parts=True):
    house = k + hal + car + 1.0
    d = {"house": house, "house_cost": house * 0.25, "rooms": {"keuken": k, "hal": hal}, "rooms_cost": {"keuken": k * 0.25, "hal": hal * 0.25},
         "car": car, "unassigned": 1.0}
    if parts:
        d["parts"] = {"keuken|meter:vaat": {"kwh": k * 0.6, "min": 90, "n": 1}, "keuken|switch:koel": {"kwh": k * 0.4, "min": 1440, "n": 1}}
        d["names"] = {"keuken|meter:vaat": "Vaatwasser", "keuken|switch:koel": "Koelkast"}
    return d

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam")); await hass.async_start()
    hass.data[DOMAIN] = {"settings": {"energy": {}}}
    m = EM.EnergyMeter(hass)
    # Saturday 5 Dec 2026; week starts Monday 30 Nov
    now = dt_util.as_utc(datetime(2026, 12, 5, 21, 0, tzinfo=dt_util.get_default_time_zone()))
    for d in range(1, 31):
        m.days[f"2026-11-{d:02d}"] = day(2.0, 0.5, parts=d >= 28)
    for d in range(1, 6):
        m.days[f"2026-12-{d:02d}"] = day(3.0, 0.5, car=4.0 if d == 2 else 0.0)
    D = EM.EnergyMeter._period_days
    days, prev, s, e = D("week", 0, date(2026, 12, 5))
    check("running week: Mon..Sat", (days[0], days[-1], len(days)), ("2026-11-30", "2026-12-05", 6))
    check("week before: as many days", (prev[0], prev[-1]), ("2026-11-23", "2026-11-28"))
    days, prev, s, e = D("month", 1, date(2026, 1, 10))
    check("month back over the year", (days[0], days[-1], prev[0]), ("2025-12-01", "2025-12-31", "2025-11-01"))
    check("prev month capped at its length", len(prev), 30)
    days, prev, s, e = D("day", 2, date(2026, 12, 5))
    check("day offset 2", (days, prev), (["2026-12-03"], ["2026-12-02"]))
    with patch.object(EM.dt_util, "utcnow", return_value=now):
        w = m.usage("week")
        mo = m.usage("month", 1)
        dy = m.usage("day")
    check("week house kWh (Mon 3.5 + 5 days 4.5 + car 4)", w["house"], 30.0)
    check("week compared with 6 days before", w["prev"]["days"], 6)
    check("car this week", w["car"]["kwh"], 4.0)
    check("rooms sorted, keuken first", [r["area"] for r in w["rooms"]], ["keuken", "hal"])
    check("keuken vs before", (w["rooms"][0]["kwh"], w["rooms"][0]["prev"]), (17.0, 12.0))
    check("devices shown (parts on every day)", (w["devices"], [d["name"] for d in w["rooms"][0]["devices"]]), (True, ["Vaatwasser", "Koelkast"]))
    check("november: no devices (parts gone)", mo["devices"], False)
    check("november house", mo["house"], 30 * 3.5)
    check("today running", (dy["running"], dy["days"]), (True, 1))
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
