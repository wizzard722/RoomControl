"""Air conditioners' power reaches the panel: an indoor unit no room chose counts in its
own area, a room with only an air conditioner is in the energy status, and a unit with
a power sensor of its own (no outdoor unit) shows that sensor's power."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from roomcontrol.const import DOMAIN
import roomcontrol.energy as E
import roomcontrol.heating as HT

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def main():
    hass = HomeAssistant(tempfile.mkdtemp())
    await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    hass.config_entries = config_entries.ConfigEntries(hass, {}); await hass.config_entries.async_initialize()
    entry = ConfigEntry(version=1, minor_version=1, domain="lg_thinq", title="x", data={}, options={}, source="user", unique_id=None, discovery_keys={}, subentries_data=None)
    hass.config_entries._entries[entry.entry_id] = entry
    areg, dreg, ereg = ar.async_get(hass), dr.async_get(hass), er.async_get(hass)
    woon, studeer, zolder, berg = (areg.async_create(n) for n in ("Woon", "Studeer", "Zolder", "Berging"))

    def unit(key, area):
        dev = dreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("lg", key)}, name=key)
        dreg.async_update_device(dev.id, area_id=area)
        return dev, ereg.async_get_or_create("climate", "lg_thinq", key, device_id=dev.id, suggested_object_id=key).entity_id

    _, c_woon = unit("ac_woon", woon.id)        # chosen by no room, its area is a managed room
    _, c_stud = unit("ac_studeer", studeer.id)  # a room with only this air conditioner
    _, c_berg = unit("ac_berg", berg.id)        # area hidden by the user
    d_zol, c_zol = unit("ac_zolder", zolder.id)  # own power sensor, no outdoor unit
    p_zol = ereg.async_get_or_create("sensor", "lg_thinq", "ac_zolder_power", device_id=d_zol.id, suggested_object_id="ac_zolder_power").entity_id
    S = hass.states.async_set
    for c in (c_woon, c_stud, c_berg, c_zol):
        S(c, "cool", {"hvac_action": "cooling", "friendly_name": c.split(".")[1]})
    S(p_zol, "640", {"unit_of_measurement": "W", "device_class": "power"})
    S("sensor.buiten", "900", {"unit_of_measurement": "W"})
    S("light.woon", "off")
    rooms = [{"area_id": woon.id, "lights": [{"entity_id": "light.woon"}]},
             {"area_id": berg.id, "hidden": True},
             {"area_id": zolder.id, "heating": {"devices": [c_zol]}}]
    hass.data[DOMAIN] = {"rooms": rooms, "settings": {"energy": {"phases": 1, "phase_sensors": {"L1": "sensor.l1"}},
                         "heating": {"outdoor": [{"name": "Buiten", "sensor": "sensor.buiten", "units": [c_woon, c_stud, c_berg]}]}}}
    S("sensor.l1", "3000", {"unit_of_measurement": "W"})

    check("a unit no room chose: the room of its area", HT.device_room(hass, c_woon), woon.id)
    rooms[0]["heating"] = {"devices": [c_stud]}
    check("a room that chose it goes first", HT.device_room(hass, c_stud), woon.id)
    del rooms[0]["heating"]
    check("areas with an air conditioner", HT.ac_areas(hass) >= {woon.id, studeer.id, zolder.id}, True)

    st = E.Energy(hass).status()
    r = st["rooms"]
    check("managed room and the air-conditioner-only rooms are in the status (hidden one not)",
          sorted(r), sorted([woon.id, studeer.id, zolder.id]))
    ac = lambda area: {p["key"]: p["watts"] for p in r[area]["parts"] if p["kind"] == "ac"}
    check("outdoor 900 W split over the three running units: 300 W each where a room counts",
          (ac(woon.id), ac(studeer.id)), ({f"ac:{c_woon}": 300.0}, {f"ac:{c_stud}": 300.0}))
    check("room power includes its air conditioner", (r[woon.id]["watts"], r[studeer.id]["watts"]), (300.0, 300.0))
    check("own power sensor of the zolder unit counts as the room's meter",
          [(p["kind"], p["watts"]) for p in r[zolder.id]["parts"]], [("meter", 640.0)])

    hass.data[DOMAIN]["energy"] = types.SimpleNamespace(last_status=st)
    rs = HT.room_status(hass, zolder.id)
    d = rs["devices"][0]
    check("heating card: the unit's own sensor, measured", (d["share_w"], d.get("metered"), d.get("power_sensor")), (640.0, True, p_zol))
    S(p_zol, "unavailable", {"unit_of_measurement": "W"})
    check("own sensor without a value: unknown", HT.room_status(hass, zolder.id)["devices"][0]["share_w"], None)
    rooms[2]["heating"]["devices"] = [c_stud]
    d2 = HT.room_status(hass, zolder.id)["devices"][0]
    check("a unit on an outdoor unit keeps its share", (d2["share_w"], d2.get("metered")), (300.0, None))
    # an estimated outdoor unit says how it got its number (panel: the sum under the unit)
    hass.data[DOMAIN]["settings"]["heating"]["outdoor"] = [{"name": "MU3R19", "mode": "phase", "phase": "L3", "max_kw": 1.76, "units": [c_woon]}]
    st3 = {"three": True, "phases": {"L1": 300.0, "L2": 200.0, "L3": 3500.0}, "car": {},
           "rooms": {"dak": {"phase": "L3", "watts": 2900.0, "parts": [{"key": "switch:switch.dak", "name": "Dak", "watts": 2900.0}]},
                     "woon": {"phase": "L1", "watts": 30.0, "parts": []}}}
    u = HT.outdoor_split(hass, st3)[0]
    check("estimate: L3 3500 − Dak 2900 = 600 W", u["watts"], 600.0)
    check("its sum", (u["calc"]["phase_w"], u["calc"]["rooms_w"], u["calc"]["rooms"][0]["area"], u["calc"]["rooms"][0]["top"], u["calc"]["unknown"], u["calc"]["house_cap"]),
          (3500, 2900, "dak", [{"name": "Dak", "watts": 2900}], 0, None))
    st3["phases"]["L3"] = 2900.0
    check("a room on the phase that takes it all: 0 W, and the sum shows why", (HT.outdoor_split(hass, st3)[0]["watts"], HT.outdoor_split(hass, st3)[0]["calc"]["rooms_w"]), (0.0, 2900))
    st3["rooms"]["dak"]["phase"] = None; st3["phases"]["L3"] = 1100.0
    cu = HT.outdoor_split(hass, st3)[0]
    check("a room without a phase: the whole house limits it (shown)", (cu["watts"], cu["calc"]["house_cap"]), (0.0, -1330))
    check("one phase: a sum as well", HT.outdoor_split(hass, {**st3, "three": False})[0]["calc"] is not None, True)
    # producers and the house's own meters are never a room's meter (the Envoy and its inverters on "Dak")
    dak = areg.async_create("Dak")
    env_entry = ConfigEntry(version=1, minor_version=1, domain="enphase_envoy", title="e", data={}, options={}, source="user", unique_id=None, discovery_keys={}, subentries_data=None)
    hass.config_entries._entries[env_entry.entry_id] = env_entry
    envoy = dreg.async_get_or_create(config_entry_id=env_entry.entry_id, identifiers={("enphase_envoy", "1220")}, name="Envoy")
    dreg.async_update_device(envoy.id, area_id=dak.id)
    inv = dreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("x", "inv1")}, name="Inverter 1", via_device=("enphase_envoy", "1220"))
    dreg.async_update_device(inv.id, area_id=dak.id)
    e_env = ereg.async_get_or_create("sensor", "enphase_envoy", "prod", device_id=envoy.id, suggested_object_id="envoy_production").entity_id
    e_inv = ereg.async_get_or_create("sensor", "other", "inv1", device_id=inv.id, suggested_object_id="inverter_1").entity_id
    p1 = dreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("x", "p1")}, name="P1")
    dreg.async_update_device(p1.id, area_id=dak.id)
    e_p1 = ereg.async_get_or_create("sensor", "dsmr", "p1w", device_id=p1.id, suggested_object_id="p1_power").entity_id
    ereg.async_get_or_create("sensor", "dsmr", "p1kwh", device_id=p1.id, suggested_object_id="p1_energy")
    plug = dreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("x", "mu2")}, name="LG MU2R15")
    dreg.async_update_device(plug.id, area_id=dak.id)
    e_plug = ereg.async_get_or_create("sensor", "shelly", "mu2", device_id=plug.id, suggested_object_id="mu2_power").entity_id
    kast = dreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={("x", "boiler")}, name="Boiler")
    dreg.async_update_device(kast.id, area_id=dak.id)
    e_boil = ereg.async_get_or_create("sensor", "shelly", "boiler", device_id=kast.id, suggested_object_id="boiler_power").entity_id
    for e, w in ((e_env, 1170), (e_inv, 173), (e_p1, 2500), (e_plug, 2.4), (e_boil, 400)):
        S(e, str(w), {"unit_of_measurement": "W"})
    S("sensor.p1_energy", "12345", {"unit_of_measurement": "kWh"})
    hass.data["energy_manager"] = types.SimpleNamespace(data={"energy_sources": [
        {"type": "grid", "flow_from": [{"stat_energy_from": "sensor.p1_energy"}], "flow_to": []}]})
    hass.data[DOMAIN]["settings"]["heating"]["outdoor"] = [{"name": "MU2R15", "sensor": e_plug, "units": []}]
    from roomcontrol.energy import room_meters, not_room_meters
    found = [m["sensor"] for m in room_meters(hass, {"area_id": dak.id}, [])]
    check("Dak: only the boiler is a meter (no Envoy, its inverter, the grid meter or a metered outdoor unit)", found, [e_boil])
    sens, devs = not_room_meters(hass)
    check("left out", ({envoy.id, inv.id, p1.id, plug.id} <= devs, e_plug in sens), (True, True))
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
