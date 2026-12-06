"""Repair issues for entities a room uses that no longer exist."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send

from custom_components.roomcontrol.const import DOMAIN, SIGNAL_CONFIG_UPDATED
from custom_components.roomcontrol.repairs import async_check, room_entities

from .conftest import setup_rc


def test_room_entities() -> None:
    room = {
        "lights": [{"entity_id": "light.a"}, "light.b"],
        "motion_sensors": ["binary_sensor.m"],
        "covers": ["cover.c"],
        "fans": ["fan.f"],
        "media_players": ["media_player.s"],
        "door_sensors": ["binary_sensor.d"],
        "fan_temp_sensor": "sensor.t",
        "locks": [{"entity_id": "lock.l"}, {"name": "no id"}],
        "schedules": ["schedule.old"],  # not used any more: ignored
    }
    found = room_entities(room)
    assert "schedule.old" not in found
    for entity_id in ("light.a", "light.b", "binary_sensor.m", "cover.c", "fan.f", "media_player.s",
                      "binary_sensor.d", "sensor.t", "lock.l"):
        assert entity_id in found


async def test_missing_entities_issue(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("light.a", "off")
    rooms = [{"area_id": area.id, "lights": [{"entity_id": "light.a"}, {"entity_id": "light.gone"}]},
             {"area_id": "removed_area", "lights": [{"entity_id": "light.other_gone"}]}]
    await setup_rc(hass, entry, rooms=rooms, settings={"heating": {"selector": "input_number.gone"}})
    async_check(hass)
    issues = ir.async_get(hass)
    issue = issues.async_get_issue(DOMAIN, f"missing_entities_{area.id}")
    assert issue is not None
    assert issue.translation_placeholders == {"room": "Woonkamer", "entities": "light.gone"}
    assert issues.async_get_issue(DOMAIN, "missing_entities_removed_area") is None
    assert issues.async_get_issue(DOMAIN, "missing_heating_selectors") is not None

    # The entity comes back: the issue goes away after the next check.
    hass.states.async_set("light.gone", "off")
    hass.states.async_set("input_number.gone", "1")
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, f"missing_entities_{area.id}") is None
    assert issues.async_get_issue(DOMAIN, "missing_heating_selectors") is None


async def test_issues_removed_with_entry(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [{"entity_id": "light.gone"}]}])
    async_check(hass)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"missing_entities_{area.id}") is not None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"missing_entities_{area.id}") is None
