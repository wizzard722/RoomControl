import asyncio, sys, tempfile, types
from datetime import datetime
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

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam")); await hass.async_start()
    hass.data[DOMAIN] = {"settings": {"energy": {"bill": {}}}}
    m = EM.EnergyMeter(hass)
    now = dt_util.as_utc(datetime(2026, 12, 5, 21, 0, tzinfo=dt_util.get_default_time_zone()))
    for d in range(1, 6):
        # house 10 kWh for € 2.50 (0.25/kWh): rooms 4 + car 5 + not assigned 1
        m.days[f"2026-12-{d:02d}"] = {"cost_in": 2.4, "earn_out": 0.1, "grid_in": 9.6, "grid_out": 0.5, "house": 10.0, "house_cost": 2.5,
                                      "rooms": {"keuken": 3.0, "hal": 1.0}, "rooms_cost": {"keuken": 0.75, "hal": 0.25}, "car": 5.0, "unassigned": 1.0}
    m.days["2026-12-06"] = {"cost_in": 9.0, "house": 1.0}  # tomorrow: not counted
    for d in range(1, 31):
        m.days[f"2026-11-{d:02d}"] = {"cost_in": 3.0, "earn_out": 0.0}
    async def gas(start, end):
        return {}, False
    with patch.object(EM.dt_util, "utcnow", return_value=now), patch.object(m, "_gas_days", gas):
        b = await m.async_bill()
        jan = m._bill_breakdown("2027-01", [1])
    check("bought and returned", (b["cost_in"], b["earn_out"]), (12.0, 0.5))
    check("house kWh and cost", (b["house_kwh"], b["house_cost"]), (50.0, 12.5))
    bd = {(r["kind"], r.get("area")): (r["kwh"], r["cost"]) for r in b["breakdown"]}
    check("car at the day's average price", bd[("car", None)], (25.0, 6.25))
    check("not assigned", bd[("unassigned", None)], (5.0, 1.25))
    check("rooms", (bd[("room", "keuken")], bd[("room", "hal")]), ((15.0, 3.75), (5.0, 1.25)))
    check("sorted by cost", [r["kind"] for r in b["breakdown"]][0], "car")
    check("parts add up to the house", round(sum(r["cost"] for r in b["breakdown"]), 2), 12.5)
    check("november up to the 5th", b["prev"], {"month": "2026-11", "elec": 15.0, "days": 5})
    check("january looks at december", jan["prev"]["month"], "2026-12")
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
