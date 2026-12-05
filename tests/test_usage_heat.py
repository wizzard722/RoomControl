"""Energy → Verbruik heatmap: average house kWh per weekday × hour, and hours
kept longer than parts."""
import asyncio, sys, tempfile, types
from datetime import datetime, date, timedelta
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
    hass.data[DOMAIN] = {"settings": {"energy": {}}}
    m = EM.EnergyMeter(hass)
    today = date(2026, 12, 5)  # Saturday
    for i in range(0, 40):
        d = today - timedelta(days=i)
        h = [0.1] * 24
        h[19] = 1.0 + (i // 7) * 0.2 if d.weekday() == 0 else 0.5  # Monday evening peak, rising per week back
        m.days[d.isoformat()] = {"house": sum(h), "hours": {"house": h}, "parts": {}, "filled": []}
    m.days["2026-12-03"]["hours"]["house"] = [0.0] * 24  # empty day (Thursday) is skipped
    hm = m.heat(today)
    check("27 full days used (28 back minus one empty)", hm["days"], 27)
    check("Monday 19h average over 4 Mondays", hm["grid"][0][19], round((1.0 + 1.2 + 1.4 + 1.6) / 4, 3))
    check("Saturday (today left out) still has 4 days", hm["grid"][5][3], 0.1)
    check("7 rows of 24", (len(hm["grid"]), len(hm["grid"][0])), (7, 24))
    empty = EM.EnergyMeter(hass).heat(today)
    check("no data: zero days, rows None", (empty["days"], empty["grid"][0]), (0, None))
    check("hours kept longer than parts", EM.HOURS_DAYS >= 28 + 1 and EM.HOURS_DAYS > EM.PARTS_DAYS, True)
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
