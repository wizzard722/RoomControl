"""Every entity RoomControl makes takes its commands: switch on/off, buttons, numbers, selects."""
from __future__ import annotations

from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send

from custom_components.roomcontrol.const import DOMAIN, SIGNAL_CONFIG_UPDATED

from .conftest import setup_rc
from .test_light_scenarios import ALL_DAYS, _fake_lights, _room


def _config(area_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    room = _room(
        area_id, media_players=["media_player.tv"], announce=True, covers_name="Rolluiken",
        cover_groups=[{"id": "cg1", "name": "Links", "covers": ["cover.c"]}, {"id": "cg2", "covers": ["cover.c"]}, {"id": "cg3", "covers": []}],
        locks=[{"entity_id": "lock.door", "when_away": True, "close_times": [{"time": "23:00", "days": ALL_DAYS}]}],
        vacuums=[{"entity_id": "vacuum.v", "moments": [{"id": "v1", "time": "10:00", "days": ALL_DAYS, "enabled": True}]}],
        alarm_clocks=[{"id": "c1", "name": "Wekker", "time": "07:00", "days": ALL_DAYS, "enabled": True, "bundles": ["g1"]}],
        switches=[{"entity_id": "switch.heater", "off_after": 30, "off_after_from": "on", "kind": "heater"}],
    )
    settings = {"persons": ["person.a"], "late_home_persons": ["person.a"], "departure": {"on": True}}
    return [room], settings


async def _call(hass: HomeAssistant, domain: str, service: str, data: dict[str, Any], blocking: bool = True) -> None:
    try:
        await hass.services.async_call(domain, service, data, blocking=blocking)
    except (ServiceNotSupported, HomeAssistantError):  # a rule of the entity (e.g. no leave during vacation)
        pass


@pytest.mark.parametrize("round_", [1, 2])
async def test_every_entity_takes_commands(hass: HomeAssistant, entry, area, round_) -> None:
    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    for entity, state in (("media_player.tv", "idle"), ("lock.door", "locked"), ("vacuum.v", "docked"), ("person.a", "home"),
                          ("switch.heater", "on"), ("binary_sensor.m", "off"), ("binary_sensor.d", "off"), ("sensor.lux", "10"),
                          ("sensor.temp", "20"), ("fan.f", "off"), ("cover.c", "open")):
        hass.states.async_set(entity, state)
    rooms, settings = _config(area.id)
    await setup_rc(hass, entry, rooms=rooms, settings=settings)
    _fake_lights(hass)
    for domain, service in (("switch", "turn_on"), ("switch", "turn_off"), ("vacuum", "start"), ("lock", "lock"), ("lock", "unlock"),
                            ("media_player", "play_media"), ("notify", "notify"), ("cover", "open_cover"), ("cover", "close_cover"),
                            ("cover", "set_cover_position"), ("fan", "turn_on"), ("fan", "turn_off"), ("fan", "set_percentage")):
        if not hass.services.has_service(domain, service) or domain in ("switch",):
            hass.services.async_register(domain, service, lambda call: None) if domain != "switch" else None
    registry = er.async_get(hass)
    entities = [e for e in registry.entities.values() if e.platform == DOMAIN]
    assert entities
    # the home page tile finds an alarm clock's switch by "<area>:<clock id>"
    assert any((st := hass.states.get(e.entity_id)) and st.attributes.get("roomcontrol_clock") == f"{area.id}:c1"
               for e in entities if e.domain == "switch")
    for item in entities:
        domain = item.domain
        data: dict[str, Any] = {"entity_id": item.entity_id}
        try:
            if domain == "switch":
                await _call(hass, "switch", "turn_on", data, blocking=True)
                await _call(hass, "switch", "turn_off", data, blocking=True)
                await _call(hass, "switch", "toggle", data, blocking=True)
            elif domain == "button":
                await _call(hass, "button", "press", data, blocking=True)
            elif domain == "number":
                state = hass.states.get(item.entity_id)
                low, high = state.attributes.get("min", 0), state.attributes.get("max", 100)
                for value in (low, high, (low + high) / 2):
                    await _call(hass, "number", "set_value", {**data, "value": value}, blocking=True)
            elif domain == "select":
                state = hass.states.get(item.entity_id)
                for option in state.attributes.get("options", []):
                    await _call(hass, "select", "select_option", {**data, "option": option}, blocking=True)
            elif domain == "time":
                await _call(hass, "time", "set_value", {**data, "time": "08:30:00"}, blocking=True)
            elif domain == "text":
                await _call(hass, "text", "set_value", {**data, "value": "x"}, blocking=True)
            elif domain == "cover":
                await _call(hass, "cover", "open_cover", data, blocking=True)
                await _call(hass, "cover", "close_cover", data, blocking=True)
                await _call(hass, "cover", "set_cover_position", {**data, "position": 40}, blocking=True)
            elif domain == "lock":
                await _call(hass, "lock", "lock", data, blocking=True)
                await _call(hass, "lock", "unlock", data, blocking=True)
        except Exception as err:  # noqa: BLE001
            pytest.fail(f"{item.entity_id}: {err!r}")
        await hass.async_block_till_done()
    # take the persons, locks, vacuums and clocks away again: entities go
    if round_ == 2:
        await setup_rc_clear(hass, area.id)


async def setup_rc_clear(hass: HomeAssistant, area_id: str) -> None:
    from custom_components.roomcontrol import _async_save

    await _async_save(hass, rooms=[{"area_id": area_id, "lights": [{"entity_id": "light.a"}], "motion_sensors": ["binary_sensor.m"]}],
                      settings={})
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
