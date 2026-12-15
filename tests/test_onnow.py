"""Energy → Overview → "On now": the lines (devices, "other devices", "not assigned") add up to the house."""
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

def status(parts, house_w, car=None):
    rooms = {}
    for area, kind, name, w in parts:
        r = rooms.setdefault(area, {"phase": "L1", "watts": 0.0, "parts": []})
        r["parts"].append({"key": f"{kind}:{name}", "kind": kind, "name": name, "watts": w})
        r["watts"] += w or 0
    return {"configured": True, "phases": {"L1": house_w},
            "phase_detail": {"L1": {"consumed": house_w, "produced": 0, "solar": None, "battery": None}},
            "rooms": rooms, "car": car or {}}

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam")); await hass.async_start()
    hass.data[DOMAIN] = {"settings": {"energy": {"price_kwh": 0.30, "market_source": "fixed"}}}
    m = EM.EnergyMeter(hass)
    t = dt_util.as_utc(datetime(2026, 12, 5, 23, 27, tzinfo=dt_util.get_default_time_zone()))
    parts = [("huiskamer", "ac", "Airco Huiskamer", 875), ("werkkamer", "switch", "Werkplek", 68),
             ("achtertuin", "bundle", "Pergola", 44), ("achtertuin", "switch", "Pergola voeding", 24),
             ("keuken", "meter", "Koelkast", 20), ("keuken", "bundle", "Spots", 18), ("hal", "bundle", "Hal", 12),
             ("werkkamer", "meter", "Printer", 9), ("slaapkamer", "switch", "Lader", 0.4), ("hal", "meter", "Router", None)]
    st = status(parts, 1300)
    hass.data[DOMAIN]["energy"] = types.SimpleNamespace(last_status=st, status=lambda: st)
    with patch.object(EM.dt_util, "utcnow", return_value=t):
        o = {**m.overview(), **m.overview2()}
    check("six biggest one by one", [x["name"] for x in o["live"]], ["Airco Huiskamer", "Werkplek", "Pergola", "Pergola voeding", "Koelkast", "Spots"])
    check("the rest in one line (below 1 W and unknown left out)", {k: o["live_rest"][k] for k in ("n", "watts")}, {"n": 2, "watts": 21.0})
    check("the rest line carries its devices, to fold out", [x["name"] for x in o["live_rest"]["items"]], ["Hal", "Printer"])
    shown = sum(x["watts"] for x in o["live"]) + o["live_rest"]["watts"] + o["now"]["unassigned_w"]
    check("lines add up to the house", round(shown), o["now"]["house_w"])
    # few devices: no "other devices" line; the car while charging
    st2 = status(parts[:2], 4000, car={"charging": True, "kw": 3.0, "name": "Audi"})
    hass.data[DOMAIN]["energy"] = types.SimpleNamespace(last_status=st2, status=lambda: st2)
    with patch.object(EM.dt_util, "utcnow", return_value=t):
        o = {**m.overview(), **m.overview2()}
    check("no rest line", o["live_rest"], None)
    check("car first", (o["live"][0]["kind"], o["live"][0]["name"], o["live"][0]["watts"]), ("car", "Audi", 3000))
    check("car + rooms + not assigned = house", round(sum(x["watts"] for x in o["live"]) + o["now"]["unassigned_w"]), 4000)
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
