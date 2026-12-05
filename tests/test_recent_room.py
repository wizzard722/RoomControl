"""Energy → Overview "What happened" / planned blocks: every row carries its
room (area id + the room's name), so the panel can show "Bedroom: Ceiling off"
instead of a bare "Ceiling off"; an unknown area gives no name."""
import asyncio, sys, tempfile, types
from datetime import timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.energy_meter as EM
from roomcontrol.house_debug import house_log
from roomcontrol.debug_log import DebugBuffer

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

def log(*entries):
    buf = DebugBuffer("x"); buf.entries = list(entries)
    return types.SimpleNamespace(_debug=buf)

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await ar.async_load(hass); await hass.async_start()
    reg = ar.async_get(hass)
    bed, attic = reg.async_create("Slaapkamer"), reg.async_create("Zolder")
    now = dt_util.utcnow()
    at = lambda m: (now - timedelta(minutes=m)).isoformat()
    hass.data[DOMAIN] = {"settings": {}, "entities": {
        bed.id: log({"at": at(10), "kind": "off", "reason": "alarm armed away", "bundles": ["Plafond", "Nachtkastjes"]},
                    {"at": at(9), "kind": "adjust", "reason": "lux_up", "bundles": ["Plafond"]}),
        attic.id: log({"at": at(8), "kind": "off", "reason": "alarm armed away", "bundles": ["Schuine dak", "Plafond"]}),
        "gone_area": log({"at": at(5), "kind": "off", "reason": "plan_wait", "bundles": ["Espressomachine"]}),
    }}
    m = EM.EnergyMeter(hass)
    rows = m._recent()
    check("newest first, only on/off", [r["bundles"] for r in rows],
          [["Espressomachine"], ["Schuine dak", "Plafond"], ["Plafond", "Nachtkastjes"]])
    check("each row has its room's name", [r["room"] for r in rows], [None, "Zolder", "Slaapkamer"])
    check("and its area id", rows[2]["area"], bed.id)
    # planned blocks carry the device's room too
    start = (now + timedelta(hours=2)).isoformat()
    plan = {"block": {"start": start, "end": (now + timedelta(hours=3)).isoformat(), "avg": 0.2},
            "device": {"kind": "use", "name": "Wasmachine", "area": bed.id}, "mode_used": "auto"}
    hass.data[DOMAIN]["planner"] = types.SimpleNamespace(plans={"w": plan})
    up = m._upcoming()
    check("planned: room of the device", (up[0]["name"], up[0]["area"], up[0]["room"]), ("Wasmachine", bed.id, "Slaapkamer"))
    plan["device"].pop("area")
    check("planned without a room: no name", m._upcoming()[0]["room"], None)
    # the house log (Debug tab) keeps the device's room for planned switching
    from roomcontrol.planner import Planner
    p = Planner.__new__(Planner); p.hass = hass
    hass.states.async_set("switch.espresso", "off")
    async def svc(call): pass
    hass.services.async_register("switch", "turn_off", svc)
    await p._switch({"name": "Espressomachine", "area": attic.id, "entity": "switch.espresso"}, False, "wait")
    e = house_log(hass).entries[-1]
    check("room log got it too", hass.data[DOMAIN]["entities"][attic.id]._debug.entries[-1]["reason"], "plan_wait")
    check("house log: planned switch keeps the room", (e["reason"], e["bundles"], e.get("area")), ("plan_wait", ["Espressomachine"], attic.id))
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
