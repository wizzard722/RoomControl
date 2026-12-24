"""Entities for a wall panel (NSPanel): take over, upcoming, departure check, energy now, all safe."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import _async_save
from custom_components.roomcontrol.const import DOMAIN, SIGNAL_CONFIG_UPDATED
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.energy_meter import SIGNAL_METER

from .conftest import setup_rc

PRICES = "sensor.price"


def _id(hass: HomeAssistant, domain: str, unique_id: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id)


def _state(hass: HomeAssistant, domain: str, unique_id: str) -> Any:
    entity_id = _id(hass, domain, unique_id)
    assert entity_id is not None, unique_id
    return hass.states.get(entity_id)


async def _press(hass: HomeAssistant, domain: str, service: str, unique_id: str) -> None:
    await hass.services.async_call(domain, service, {"entity_id": _id(hass, domain, unique_id)}, blocking=True)
    await hass.async_block_till_done()


def _room(area_id: str, **extra: Any) -> dict[str, Any]:
    return {"area_id": area_id, "lights": [{"entity_id": "light.a"}], "motion_sensors": ["binary_sensor.m"], **extra}


async def test_manual_switch(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("light.a", "off")
    await setup_rc(hass, entry, rooms=[_room(area.id, manual_duration=30)])
    uid = f"roomcontrol_{area.id}_manual"
    assert _state(hass, "switch", uid).state == "off"
    assert _state(hass, "switch", uid).attributes["until"] is None

    await _press(hass, "switch", "turn_on", uid)
    state = _state(hass, "switch", uid)
    light = rc_data(hass)["entities"][area.id]
    assert state.state == "on" and light.manual_active
    left = dt_util.parse_datetime(state.attributes["until"]) - dt_util.utcnow()
    assert timedelta(minutes=29) < left <= timedelta(minutes=30)

    await _press(hass, "switch", "turn_off", uid)
    assert _state(hass, "switch", uid).state == "off" and not light.manual_active

    light.async_set_manual(10)  # taken over in the panel: the switch follows
    await hass.async_block_till_done()
    assert _state(hass, "switch", uid).state == "on"
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=11))
    await hass.async_block_till_done()
    assert _state(hass, "switch", uid).state == "off"


async def test_room_light_added_last(hass: HomeAssistant, entry, area) -> None:
    """Home Assistant sets the platforms up in any order: the room's entities wait for its light."""
    from custom_components.roomcontrol import light as light_platform

    real = light_platform.async_setup_entry

    async def late(*args: Any) -> None:
        await asyncio.sleep(0.05)
        await real(*args)

    hass.states.async_set("light.a", "off")
    with patch.object(light_platform, "async_setup_entry", late):
        await setup_rc(hass, entry, rooms=[_room(area.id)])
    assert _state(hass, "switch", f"roomcontrol_{area.id}_manual").state == "off"
    assert _state(hass, "switch", f"roomcontrol_{area.id}_dim").state == "off"
    assert _state(hass, "sensor", f"roomcontrol_{area.id}_upcoming").state == "unknown"


async def test_smoke_is_not_taken_over(hass: HomeAssistant, entry, area) -> None:
    """Smoke pauses the rooms too, but nobody took them over; "All safe" ends it."""
    hass.states.async_set("binary_sensor.smoke", "off")
    await setup_rc(hass, entry, rooms=[_room(area.id)], settings={"smoke_detectors": ["binary_sensor.smoke"]})
    smoke = rc_data(hass)["smoke"]
    smoke._trigger("binary_sensor.smoke")
    await hass.async_block_till_done()
    assert smoke.active
    assert _state(hass, "switch", f"roomcontrol_{area.id}_manual").state == "off"
    await _press(hass, "button", "press", "roomcontrol_smoke_clear")
    assert not smoke.active


async def test_upcoming(hass: HomeAssistant, entry, area, freezer) -> None:
    freezer.move_to("2026-12-24 12:00:00+00:00")
    hass.config.time_zone = "UTC"
    dt_util.set_default_time_zone(dt_util.UTC)
    hass.states.async_set("light.a", "off")
    clock = {"id": "c1", "name": "Opstaan", "time": "12:30", "days": list(range(7)), "enabled": True}
    await setup_rc(hass, entry, rooms=[_room(area.id, alarm_clocks=[clock])])
    uid = f"roomcontrol_{area.id}_upcoming"
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
    await hass.async_block_till_done()
    state = _state(hass, "sensor", uid)
    items = state.attributes["items"]
    assert items == rc_data(hass)["entities"][area.id].upcoming()
    assert items[0]["kind"] == "clock" and items[0]["names"] == ["Opstaan"]
    assert dt_util.parse_datetime(state.state) == dt_util.parse_datetime(items[0]["at"])
    assert state.attributes["device_class"] == "timestamp"

    await _async_save(hass, rooms=[_room(area.id)])
    await hass.async_block_till_done()
    state = _state(hass, "sensor", uid)
    assert state.state == "unknown" and state.attributes["items"] == []


async def test_room_entities_go_with_the_room(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[_room(area.id)])
    assert _id(hass, "switch", f"roomcontrol_{area.id}_manual") and _id(hass, "sensor", f"roomcontrol_{area.id}_upcoming")
    await _async_save(hass, rooms=[])
    await hass.async_block_till_done()
    assert not _id(hass, "switch", f"roomcontrol_{area.id}_manual")
    assert not _id(hass, "sensor", f"roomcontrol_{area.id}_upcoming")


async def test_departure_and_all_off(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("binary_sensor.door", "on", {"friendly_name": "Voordeur"})
    hass.states.async_set("binary_sensor.link", "off")
    hass.states.async_set("media_player.tv", "playing", {"friendly_name": "TV"})
    hass.states.async_set("lock.voor", "locked")
    hass.states.async_set("switch.iron", "off")
    hass.states.async_set("climate.ac", "off")
    room = _room(area.id, door_sensors=["binary_sensor.door"], media_players=["media_player.tv"], locks=["lock.voor"],
                 switches=[{"entity_id": "switch.iron", "off_on": []}], heating={"devices": ["climate.ac"]})
    await setup_rc(hass, entry, rooms=[room], settings={
        "layout": {"links": [{"a": area.id, "b": "x", "sensor": "binary_sensor.link"}, "bad"]}})
    uid = "roomcontrol_departure"
    state = _state(hass, "sensor", uid)
    assert state.state == "2"
    assert state.attributes["items"] == [
        {"kind": "openings", "entity_id": "binary_sensor.door", "name": "Voordeur", "state": "on"},
        {"kind": "media", "entity_id": "media_player.tv", "name": "TV", "state": "playing"},
    ]
    # Follows every kind right away.
    for count, (entity_id, value) in enumerate((("binary_sensor.link", "on"), ("lock.voor", "unlocked"),
                                                ("switch.iron", "on"), ("climate.ac", "cool")), start=3):
        hass.states.async_set(entity_id, value)
        await hass.async_block_till_done()
        assert _state(hass, "sensor", uid).state == str(count), entity_id

    async def stop(call: ServiceCall) -> None:
        hass.states.async_set(call.data["entity_id"], "idle")

    hass.services.async_register("media_player", "media_stop", stop)
    await _press(hass, "button", "press", "roomcontrol_all_off")
    kinds = [i["kind"] for i in _state(hass, "sensor", uid).attributes["items"]]
    assert "media" not in kinds and "openings" in kinds


async def test_energy_now(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("sensor.used", "0", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.back", "500", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.sun", "1200", {"unit_of_measurement": "W"})
    start = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    prices = [0.30, 0.30, 0.30, 0.10, 0.12, 0.30]
    hass.states.async_set(PRICES, "0.30", {"unit_of_measurement": "EUR/kWh", "raw_today": [
        {"start": (start + timedelta(hours=i)).isoformat(), "end": (start + timedelta(hours=i + 1)).isoformat(), "value": p}
        for i, p in enumerate(prices)]})
    energy = {"phase_sensors": {"L1": "sensor.used"}, "produced_sensors": {"L1": "sensor.back"},
              "has_solar": True, "solar_sensor": "sensor.sun", "price_sensor": PRICES}
    await setup_rc(hass, entry, rooms=[_room(area.id)], settings={"energy_enabled": True, "energy": energy})
    meter = rc_data(hass)["meter"]
    meter.days[dt_util.now().strftime("%Y-%m-%d")] = {"house": 4.256, "house_cost": 1.234}
    rc_data(hass)["energy"].last_status = rc_data(hass)["energy"].status()
    async_dispatcher_send(hass, SIGNAL_METER)
    await hass.async_block_till_done()
    state = _state(hass, "sensor", "roomcontrol_energy_now")
    assert state.state == "700"
    assert state.attributes["unit_of_measurement"] == "W"
    got = {k: state.attributes[k] for k in ("grid_w", "solar_w", "price", "today_kwh", "today_cost")}
    assert got == {"grid_w": -500, "solar_w": 1200, "price": 0.30, "today_kwh": 4.26, "today_cost": 1.23}
    assert dt_util.parse_datetime(state.attributes["cheapest_start"]) == start + timedelta(hours=3)
    assert dt_util.parse_datetime(state.attributes["cheapest_end"]) == start + timedelta(hours=5)

    # Without energy management the sensor goes.
    await _async_save(hass, settings={"energy_enabled": False, "energy": energy})
    await hass.async_block_till_done()
    assert not _id(hass, "sensor", "roomcontrol_energy_now")


async def test_energy_now_unknown(hass: HomeAssistant, entry, area) -> None:
    """A phase sensor that is away: no guess, the sensor is unavailable."""
    await setup_rc(hass, entry, rooms=[_room(area.id)], settings={
        "energy_enabled": True, "energy": {"phase_sensors": {"L1": "sensor.gone"}}})
    state = _state(hass, "sensor", "roomcontrol_energy_now")
    assert state.state == "unavailable"


@pytest.mark.parametrize(("heating", "thermostat", "expected"), [
    ({"climate": "climate.thermo", "devices": ["climate.ac", "climate.thermo"]}, "climate.thermo", ["climate.thermo", "climate.ac"]),
    ({"devices": ["climate.ac"]}, None, ["climate.ac"]),
    (None, None, []),
])
async def test_climate_attributes(hass: HomeAssistant, entry, area, heating, thermostat, expected) -> None:
    hass.states.async_set("light.a", "off")
    room = _room(area.id, **({"heating": heating} if heating else {}))
    await setup_rc(hass, entry, rooms=[room])
    attrs = hass.states.get(rc_data(hass)["entities"][area.id].entity_id).attributes
    assert attrs["climate_entity"] == thermostat
    assert attrs["climate_entities"] == expected


async def test_roommind_thermostat_without_a_choice(hass: HomeAssistant, entry, area) -> None:
    """As in the panel: RoomMind's own thermostat of the room counts when none was chosen."""
    hass.states.async_set("light.a", "off")
    hass.states.async_set(f"climate.roommind_{area.id}", "heat")
    await setup_rc(hass, entry, rooms=[_room(area.id)])
    attrs = hass.states.get(rc_data(hass)["entities"][area.id].entity_id).attributes
    assert attrs["climate_entity"] == f"climate.roommind_{area.id}"


async def test_names_in_dutch(hass: HomeAssistant, entry, area) -> None:
    hass.config.language = "nl"
    await setup_rc(hass, entry, rooms=[_room(area.id)])
    for domain, uid, entity_id, name in (
        ("switch", f"roomcontrol_{area.id}_manual", "switch.roomcontrol_woonkamer_overnemen", "Woonkamer Overnemen"),
        ("sensor", f"roomcontrol_{area.id}_upcoming", "sensor.roomcontrol_woonkamer_straks", "Woonkamer Straks"),
        ("sensor", "roomcontrol_departure", "sensor.roomcontrol_generiek_vertrekcheck", "Generiek Vertrekcheck"),
        ("button", "roomcontrol_all_off", "button.roomcontrol_generiek_vertrekcheck_alles_uit", "Generiek Vertrekcheck alles uit"),
        ("button", "roomcontrol_smoke_clear", "button.roomcontrol_generiek_alles_veilig", "Generiek Alles veilig"),
    ):
        assert _id(hass, domain, uid) == entity_id
        assert hass.states.get(entity_id).name == name


async def test_car_is_charging(hass: HomeAssistant, entry, area) -> None:
    uid = "roomcontrol_car_charging"
    hass.states.async_set("sensor.car", "charging")
    energy = {"charger_room": area.id, "charging_sensor": "sensor.car"}
    await setup_rc(hass, entry, settings={"energy_enabled": True, "energy": energy})
    assert _id(hass, "binary_sensor", uid) == "binary_sensor.roomcontrol_generiek_autoladen"
    assert _state(hass, "binary_sensor", uid).state == "on"

    hass.states.async_set("sensor.car", "idle")
    rc_data(hass)["energy"]._tick()  # noqa: SLF001
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", uid).state == "off"

    for settings in ({"energy_enabled": True, "energy": {}}, {"energy_enabled": False, "energy": energy}):
        rc_data(hass)["settings"] = settings
        async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
        await hass.async_block_till_done()
        assert _state(hass, "binary_sensor", uid).state == "unavailable"
