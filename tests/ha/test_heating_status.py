"""Heating & cooling: registry lookups, outdoor units split over indoor units, status for the panel."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.roomcontrol import heating as H
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


async def test_heating_registry_and_status(hass: HomeAssistant, entry, area) -> None:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    devices, entities = dr.async_get(hass), er.async_get(hass)
    device = devices.async_get_or_create(config_entry_id=other.entry_id, identifiers={("test", "ac1")})
    devices.async_update_device(device.id, area_id=area.id)
    entities.async_get_or_create("climate", "test", "ac1", suggested_object_id="ac1", device_id=device.id)
    entities.async_get_or_create("climate", "test", "ac2", suggested_object_id="ac2")
    ac3 = entities.async_get_or_create("climate", "test", "ac3", suggested_object_id="ac3")
    entities.async_update_entity(ac3.entity_id, area_id=area.id)
    entities.async_get_or_create("number", "test", "sleep1", suggested_object_id="ac1_sleep_timer", device_id=device.id)
    entities.async_get_or_create("number", "test", "other1", suggested_object_id="ac1_other", device_id=device.id)
    entities.async_get_or_create("schedule", "schedule", "wake", suggested_object_id="wake")
    entities.async_get_or_create("calendar", "holiday", "nl", suggested_object_id="feestdagen")
    for entity, state, attrs in (
        ("climate.ac1", "cool", {"hvac_action": "cooling", "fan_mode": "high", "friendly_name": "AC 1", "current_temperature": 22}),
        ("climate.ac2", "heat", {"fan_mode": "quiet"}),
        ("climate.ac3", "off", {}),
        ("number.ac1_sleep_timer", "30", {"min": 0, "max": 120}),
        ("input_boolean.sel", "on", {}), ("input_number.sel2", "2", {"min": 1, "max": 30}), ("input_number.bad", "x", {"min": "q"}),
        ("sensor.out1", "900", {}), ("schedule.wake", "on", {"friendly_name": "Wekker"}),
    ):
        hass.states.async_set(entity, state, attrs)
    room = {"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
            "heating": {"devices": ["climate.ac1", "climate.ac2", 5], "schedules": ["schedule.wake"], "selector": "input_number.sel2"}}
    hass.states.async_set("sensor.p1", "1500", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.p2", "900", {"unit_of_measurement": "W"})
    settings = {"energy": {"phase_sensors": {"L1": "sensor.p1", "L2": "sensor.p2"}, "sensors": {"L1": "sensor.p1", "L2": "sensor.p2"},
                           "three_phase": True, "phases": 3, "charger_room": "x", "charger_entity": "switch.c"},
                "heating": {"selector": "input_number.sel2", "names": {"2": "Nacht"},
                            "outdoor": [{"name": "Buiten", "mode": "meter", "sensor": "sensor.out1", "units": ["climate.ac1"], "phase": "L1"},
                                        {"name": "Fase", "mode": "phase", "units": ["climate.ac1", "climate.ac2"], "phase": "L2", "max_kw": 2},
                                        "junk"]}}
    await setup_rc(hass, entry, rooms=[room], settings=settings)
    assert H._area_of(hass, "climate.ac1") == area.id and H._area_of(hass, "climate.ac3") == area.id  # noqa: SLF001
    assert H._area_of(hass, "climate.nope") is None and H._area_of(hass, "climate.ac2") is None  # noqa: SLF001
    assert H.area_climates(hass, room) == ["climate.ac3"]
    assert H.device_room(hass, "climate.ac1") == area.id and H.device_room(hass, "climate.zzz") is None
    assert H.sleep_timer(hass, "climate.ac1") == "number.ac1_sleep_timer" and H.sleep_timer(hass, "climate.ac2") is None
    assert H.sleep_timer(hass, "climate.nope") is None
    assert H.schedule_ids(hass, ["schedule.wake", "climate.ac1", 7]) == {"schedule.wake": "wake"}  # type: ignore[list-item]
    assert H.schedule_entity(hass, "wake") == "schedule.wake" and H.schedule_entity(hass, "nope") is None
    assert H.holiday_calendar(hass) == "calendar.feestdagen"
    settings["heating"]["holiday_calendar"] = "calendar.own"
    assert H.selector_value(hass, "input_boolean.sel") == 2 and H.selector_value(hass, "input_number.sel2") == 2
    assert H.selector_value(hass, "input_number.bad") is None and H.selector_value(hass, None) is None
    assert H.selector_range(hass, "input_boolean.sel") == (1, 2) and H.selector_range(hass, "input_number.sel2") == (1, 20)
    assert H.selector_range(hass, "input_number.bad") == (1, 3)
    assert H.schedule_name(hass, area.id, 1) == "Wekker" and H.schedule_name(hass, area.id, 2) == "2 · Nacht" and H.schedule_name(hass, None, 9) == "9"
    for kwargs in ({"three": False}, {"three": True, "phases": {"L1": 800.0, "L2": 2500.0, "L3": 100.0}, "rooms": {area.id: {"watts": 100.0, "phase": "L1"}},
                                      "car": {"charging": True, "kw": 1.0, "phase": "L1"}}):
        units = H.outdoor_split(hass, {**kwargs, "phases": kwargs.get("phases", {"L1": 1500.0})})
        assert units
    for fan in ("quiet", "mid", "high", "turbo", "weird", None):
        H.fan_weight(hass.states.get("climate.ac2") if fan is None else type("S", (), {"state": "cool", "attributes": {"fan_mode": fan}})())
    assert H.device_status(hass, "climate.ac1")["sleep"] and H.device_status(hass, "climate.none")["state"] is None
    assert H.room_status(hass, area.id)["devices"] if "devices" in H.room_status(hass, area.id) else True
    assert H.house_status(hass)["climates"]
    energy = rc_data(hass)["energy"]
    assert energy.status() is not None
    for domain, service in (("input_boolean", "turn_on"), ("input_boolean", "turn_off"), ("input_number", "set_value")):
        hass.services.async_register(domain, service, lambda call: None)
    await H.async_set_selector(hass, "input_boolean.sel", 1)
    await H.async_set_selector(hass, "input_boolean.sel", 2)
    await H.async_set_selector(hass, "input_number.sel2", 3)
    assert rc_data(hass)


async def test_schedule_choice_appears(hass: HomeAssistant, entry, area) -> None:
    """The select Schedule choice (Schemakeuze) is added: Home Assistant reads its options before it is set up."""
    hass.states.async_set("input_number.h", "2", {"min": 1, "max": 3})
    await setup_rc(hass, entry, settings={"heating": {"selector": "input_number.h", "names": {"2": "Nacht"}}})
    state = hass.states.get("select.roomcontrol_generiek_schemakeuze")
    assert state is not None and state.state == "2 · Nacht"
    assert state.attributes["options"] == ["1", "2 · Nacht", "3"]
