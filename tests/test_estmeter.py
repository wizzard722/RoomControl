"""Estimated meters (est_meters.py, sensor.py): a device with W + kWh per air
conditioner and car charger without a meter."""
import asyncio, sys, tempfile, types
from datetime import datetime, timedelta
from unittest.mock import patch
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.sensor as S
import roomcontrol.energy_meter as EM
import roomcontrol.est_meters as EST
from roomcontrol.energy import room_meters

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass)
    from homeassistant import config_entries
    hass.config_entries = config_entries.ConfigEntries(hass, {}); await hass.config_entries.async_initialize(); await hass.async_start()
    dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam"))
    entry = ConfigEntry(version=1, minor_version=1, domain=DOMAIN, title="RoomControl", data={}, source="user",
                        options={}, unique_id=None, discovery_keys={}, subentries_data=None)
    hass.config_entries._entries[entry.entry_id] = entry
    area_reg, ent_reg, dev_reg = ar.async_get(hass), er.async_get(hass), dr.async_get(hass)
    woon = area_reg.async_create("Huiskamer"); slaap = area_reg.async_create("Slaapkamer"); zolder = area_reg.async_create("Zolder")
    other = ConfigEntry(version=1, minor_version=1, domain="lg", title="LG", data={}, source="user",
                                    options={}, unique_id=None, discovery_keys={}, subentries_data=None)
    hass.config_entries._entries[other.entry_id] = other
    def climate(name, area, power=False):
        d = dev_reg.async_get_or_create(config_entry_id=other.entry_id, identifiers={("lg", name)}, name=name)
        dev_reg.async_update_device(d.id, area_id=area)
        e = ent_reg.async_get_or_create("climate", "lg", name, device_id=d.id, suggested_object_id=name)
        hass.states.async_set(e.entity_id, "heat", {"friendly_name": name.capitalize(), "hvac_action": "heating", "fan_mode": "mid"})
        if power:
            p = ent_reg.async_get_or_create("sensor", "lg", name + "_p", device_id=d.id, suggested_object_id=name + "_power",
                                            unit_of_measurement="W")
            hass.states.async_set(p.entity_id, "300", {"unit_of_measurement": "W"})
        return e
    c_woon, c_slaap, c_zolder, c_single = climate("huiskamer", woon.id), climate("airco slaapkamer", slaap.id), climate("zolder", zolder.id, power=True), climate("studeer", zolder.id)
    hass.data[DOMAIN] = {
        "rooms": [{"area_id": woon.id, "lights": []}],
        "settings": {
            "energy": {"phase_sensors": {"L1": "sensor.l1"}, "charger_room": zolder.id, "car_name": "Audi A3"},
            "heating": {"outdoor": [
                {"name": "Buiten 1", "mode": "phase", "phase": "L1", "units": [c_woon.entity_id, c_slaap.entity_id, c_zolder.entity_id]},
                {"name": "Buiten 2", "mode": "meter", "sensor": "sensor.b2", "units": [c_single.entity_id]},
            ]}},
    }

    # 1. Which devices: two indoor units (not the one with its own meter, not the only unit on a meter) + the car
    ms = {m["key"]: m for m in EST.estimated_meters(hass)}
    check("meters", sorted(m["name"] for m in ms.values()), ["Airco Huiskamer", "Airco slaapkamer", "EV Audi A3"])
    check("key = registry id (stable on rename)", f"ac:{c_woon.id}" in ms, True)
    check("area of the indoor unit", ms[f"ac:{c_woon.id}"]["area"], woon.id)
    hass.data[DOMAIN]["settings"]["energy_enabled"] = False
    check("energy off: none", EST.estimated_meters(hass), [])
    hass.data[DOMAIN]["settings"]["energy_enabled"] = True

    # 2. Sensor platform: a device per meter with W + kWh, in the room's area
    added = []
    unloads = []
    entry.async_on_unload = lambda f: unloads.append(f)
    with patch.object(S, "with_roomcontrol_ids", lambda h, d, f: f), patch.object(S, "managed_areas", lambda h: {woon.id}):
        async def add(ents, *_a, **_k):
            added.extend(ents)
        from homeassistant.helpers.entity_platform import EntityPlatform
        import logging
        plat = EntityPlatform(hass=hass, logger=logging.getLogger("t"), domain="sensor", platform_name=DOMAIN,
                              platform=None, scan_interval=timedelta(seconds=30), entity_namespace=None)
        plat.config_entry = entry
        def add_cb(ents, update_before_add=False):
            ents = list(ents); added.extend(ents)
            hass.async_create_task(plat.async_add_entities(ents))
        await S.async_setup_entry(hass, entry, add_cb)
        await hass.async_block_till_done()
        est = [e for e in added if isinstance(e, S._EstimatedMeter)]
        check("6 sensors (3 × W + kWh)", len(est), 6)
        dev = dev_reg.async_get_device(identifiers={(DOMAIN, f"meter:ac:{c_woon.id}")})
        check("device name + area", (dev.name, dev.area_id, dev.manufacturer), ("Airco Huiskamer", woon.id, "RoomControl"))
        evdev = dev_reg.async_get_device(identifiers={(DOMAIN, "meter:ev")})
        check("EV device in the charger's room", (evdev.name, evdev.area_id), ("EV Audi A3", zolder.id))
        pw = next(e for e in est if isinstance(e, S.EstimatedPowerSensor) and e.key == f"ac:{c_woon.id}")
        en = next(e for e in est if isinstance(e, S.EstimatedEnergySensor) and e.key == f"ac:{c_woon.id}")
        check("W sensor classes", (pw.device_class, pw.state_class, pw.native_unit_of_measurement), ("power", "measurement", "W"))
        check("kWh sensor classes", (en.device_class, en.state_class, en.native_unit_of_measurement), ("energy", "total_increasing", "kWh"))
        check("unique ids", (pw.unique_id, en.unique_id), (f"{DOMAIN}_meter_ac_{c_woon.id}_power", f"{DOMAIN}_meter_ac_{c_woon.id}_energy"))
        check("translation keys", (pw.translation_key, en.translation_key), ("estimated_power", "estimated_energy"))

        # 3. Power from the energy status; kWh added up by the energy meter
        status = {"configured": True, "phases": {"L1": 3000}, "phase_detail": {}, "rooms": {},
                  "outdoor": [{"index": 0, "watts": 1200.0, "split": {c_woon.entity_id: 800.0, c_slaap.entity_id: 400.0},
                               "units": [c_woon.entity_id, c_slaap.entity_id, c_zolder.entity_id]},
                              {"index": 1, "watts": 0.0, "split": {}, "units": [c_single.entity_id]}],
                  "car": {"charging": True, "kw": 3.7}}
        hass.data[DOMAIN]["energy"] = types.SimpleNamespace(last_status=status, status=lambda: status)
        meter = EM.EnergyMeter(hass); hass.data[DOMAIN]["meter"] = meter
        pw._refresh()
        check("W now", hass.states.get(pw.entity_id).state, "800.0")
        t = dt_util.as_utc(datetime(2026, 12, 5, 14, 0, tzinfo=dt_util.get_default_time_zone()))
        for i in range(121):  # one hour at 30 s
            meter.add(status, t + timedelta(seconds=30 * i))
        check("kWh airco huiskamer", round(meter.device_totals[f"ac:{c_woon.id}"], 3), 0.8)
        check("kWh EV", round(meter.device_totals["ev"], 3), 3.7)
        check("room totals unchanged (no extra room)", meter.totals, {})
        en._refresh()
        check("kWh sensor", hass.states.get(en.entity_id).state, "0.8")
        # unknown outdoor power → W unavailable
        status["outdoor"][0]["watts"] = None
        pw._refresh()
        check("W unavailable when unknown", hass.states.get(pw.entity_id).state, "unavailable")
        status["outdoor"][0]["watts"] = 1200.0

        # 4. Restore: the store lost the last part; the sensor's restored value wins, never back
        meter2 = EM.EnergyMeter(hass)
        meter2.device_totals = {f"ac:{c_woon.id}": 0.5}
        en2 = S.EstimatedEnergySensor(ms[f"ac:{c_woon.id}"]); en2.hass = hass; en2._restored = 0.8; en2._attr_native_value = 0.8
        hass.data[DOMAIN]["meter"] = meter2
        en2._refresh()
        check("restored 0.8 > stored 0.5", (en2.native_value, meter2.device_totals[f"ac:{c_woon.id}"]), (0.8, 0.8))
        # floors also survive the meter's own load coming after the sensor
        meter3 = EM.EnergyMeter(hass); meter3.restore_device_total("ev", 4.0)
        with patch.object(meter3._store, "async_load", return_value={"device_totals": {"ev": 3.0}}):
            await meter3.async_load()
        check("load after restore keeps 4.0", meter3.device_totals["ev"], 4.0)
        # restore from the state machine via RestoreSensor
        class Last: native_value = 2.5; native_unit_of_measurement = "kWh"
        en3 = S.EstimatedEnergySensor(ms["ev"]); en3.hass = hass
        with patch.object(S.EstimatedEnergySensor, "async_get_last_sensor_data", return_value=Last()):
            hass.data[DOMAIN].pop("meter")
            en3.entity_id = "sensor.x_ev"
            await en3.async_added_to_hass()
        check("restored value shown before the meter runs", en3.native_value, 2.5)
        hass.data[DOMAIN]["meter"] = meter2
        en3._refresh()
        check("meter gets the restored floor", meter2.device_totals.get("ev"), 2.5)

        # 5. No double counting: room_meters skips RoomControl's sensors (auto and added by hand)
        room = {"area_id": woon.id, "lights": [], "power": {f"meter:{pw.entity_id}": {"sensor": pw.entity_id, "added": True}}}
        check("room_meters ignores estimated meters", [m["key"] for m in room_meters(hass, room, [])], [])

        # 6. A climate that gets its own meter: its device goes away
        p = ent_reg.async_get_or_create("sensor", "lg", "huiskamer_p", device_id=ent_reg.async_get(c_woon.entity_id).device_id,
                                        suggested_object_id="huiskamer_power", unit_of_measurement="W")
        hass.states.async_set(p.entity_id, "500", {"unit_of_measurement": "W"})
        await hass.async_block_till_done()
        check("device removed once it has a meter", dev_reg.async_get_device(identifiers={(DOMAIN, f"meter:ac:{c_woon.id}")}) is None
              or entry.entry_id not in dev_reg.async_get_device(identifiers={(DOMAIN, f"meter:ac:{c_woon.id}")}).config_entries, True)
        check("its sensors removed", ent_reg.async_get_entity_id("sensor", DOMAIN, pw.unique_id), None)
        check("car stays", dev_reg.async_get_device(identifiers={(DOMAIN, "meter:ev")}) is not None, True)

        # 7. Renaming the car follows on the device
        hass.data[DOMAIN]["settings"]["energy"]["car_name"] = "Tesla"
        from roomcontrol.const import SIGNAL_CONFIG_UPDATED
        from homeassistant.helpers.dispatcher import async_dispatcher_send
        async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED); await hass.async_block_till_done()
        check("EV device renamed", dev_reg.async_get_device(identifiers={(DOMAIN, "meter:ev")}).name, "EV Tesla")

        # 8. Diagnostics
        from roomcontrol.diagnostics import async_get_config_entry_diagnostics
        diag = await async_get_config_entry_diagnostics(hass, entry)
        check("diagnostics: meters, car name redacted", (len(diag["estimated_meters"]), diag["energy_settings"]["car_name"]), (2, "**REDACTED**"))
    for f in unloads: f()
    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
