"""Overview → Today: "more/less than yesterday at this time" leaves charging the car out (vs_yesterday)."""
import sys, tempfile, types, asyncio
from datetime import datetime, timedelta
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

now = datetime(2026, 12, 5, 12, 0)
def yday(house_h=0.75, car=None, car_hours=None):
    d = {"house": house_h * 24, "hours": {"house": [house_h] * 24}}  # 9 kWh up to 12:00
    if car is not None:
        d["car"] = car
    if car_hours is not None:
        d["hours"]["car"] = car_hours
    return d

vs = EM.vs_yesterday
check("no car: plain difference", vs({"house": 10.0}, yday(), now), {"kwh": 1.0, "ex_car": False})
check("no car, tiny difference: nothing", vs({"house": 9.02}, yday(), now), None)
check("car today explains it (screenshot case): nothing", vs({"house": 17.7, "car": 8.5}, yday(), now), None)
check("car today, house itself clearly more: shown without car", vs({"house": 19.0, "car": 8.0}, yday(), now), {"kwh": 2.0, "ex_car": True})
check("car today, house itself less: shown without car", vs({"house": 14.0, "car": 8.0}, yday(), now), {"kwh": -3.0, "ex_car": True})
ch = [0.0] * 24; ch[2] = 7.0; ch[3] = 3.0  # yesterday charged 10 kWh at night
check("car yesterday explains 'less': nothing", vs({"house": 4.0}, yday(1.15, 10.0, ch), now), None)
check("car yesterday, house clearly more: without car", vs({"house": 6.0}, yday(1.15, 10.0, ch), now), {"kwh": 2.2, "ex_car": True})
ch2 = [0.0] * 24; ch2[20] = 10.0  # charged yesterday evening, after this time
check("car yesterday only later in the day: plain difference", vs({"house": 10.0}, yday(0.75, 10.0, ch2), now), {"kwh": 1.0, "ex_car": False})
check("yesterday charged but hours unknown (first day): nothing", vs({"house": 12.0}, yday(1.15, 10.0), now), None)
check("no hours yesterday: nothing", vs({"house": 12.0}, {"house": 20.0}, now), None)

async def main():
    # the car's charging goes into the day's hours, the same watts as the day total
    hass = HomeAssistant(tempfile.mkdtemp()); dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam")); await hass.async_start()
    hass.data[DOMAIN] = {"settings": {"energy": {"price_kwh": 0.30, "market_source": "fixed"}}}
    m = EM.EnergyMeter(hass)
    tz = dt_util.get_default_time_zone()
    t = dt_util.as_utc(datetime(2026, 12, 4, 2, 0, tzinfo=tz))
    st = {"configured": True, "phases": {"L1": 8000}, "phase_detail": {"L1": {"consumed": 8000, "produced": 0, "solar": None}},
          "rooms": {}, "car": {"charging": True, "kw": 7.0}}
    for i in range(121):
        m.add(st, t + timedelta(seconds=30 * i))
    d = m.days["2026-12-04"]
    check("car hours sum = day car", round(sum(d["hours"]["car"]), 3), round(d["car"], 3))
    check("car 7 kWh in hours 2+3 (last tick is 03:00)", round(d["hours"]["car"][2] + d["hours"]["car"][3], 2), 7.0)
    # overview2 carries the comparison: yesterday 8 kWh by 12:00 of which 7 car; today 1.5 house, no car
    m.days["2026-12-05"] = {"house": 1.2, "rooms": {}, "rooms_cost": {}}
    hass.data[DOMAIN]["energy"] = types.SimpleNamespace(last_status={"rooms": {}, "car": {}})
    with patch.object(EM.dt_util, "utcnow", return_value=dt_util.as_utc(datetime(2026, 12, 5, 12, 0, tzinfo=tz))):
        o = m.overview2()
    check("overview2: yesterday's charging left out, difference too small", o["vs_yesterday"], None)
    check("overview2: house_upto still there", round(o["yesterday"]["house_upto"], 1), 8.0)
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
