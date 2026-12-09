"""A room with only switches (a utility room with a washing machine plug) is
managed: its switches go off at their moments and it is in the energy status."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from roomcontrol.rooms import managed_areas, room_managed
import roomcontrol.room_switches as RS
ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))
async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await ar.async_load(hass); await hass.async_start()
    wash = ar.async_get(hass).async_create("Washok")
    empty = ar.async_get(hass).async_create("Zolder")
    hass.data["roomcontrol"] = {"settings": {}, "rooms": [
        {"area_id": wash.id, "switches": [{"entity_id": "switch.wasmachine", "off_on": ["smoke"]},
                                          {"entity_id": "switch.cv", "may_off": False}]},
        {"area_id": empty.id, "switches": [{}], "lights": []},
    ]}
    check("switches only: managed", room_managed(hass.data["roomcontrol"]["rooms"][0]), True)
    check("empty switch entry: not managed", room_managed(hass.data["roomcontrol"]["rooms"][1]), False)
    check("hidden room with switches: not managed", room_managed({"hidden": True, "switches": [{"entity_id": "switch.x"}]}), False)
    check("managed areas", managed_areas(hass), {wash.id})
    check("washing machine goes off at smoke", RS.switches_for(hass, "smoke"), ["switch.wasmachine"])
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
