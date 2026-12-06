"""Repair issues (Settings → Repairs): entities RoomControl is set up to use
that no longer exist in Home Assistant.

One issue per room lists the room's missing lamps, sensors, curtains, fans,
locks and speakers; one issue for the house lists missing heating schedule
selectors (RoomMind). The user fixes them in the RoomControl panel (remove
or replace the entity), or by bringing the entity back; the issue then goes
away by itself. Checked shortly after start, after every change in the panel
and every 15 minutes (an integration may load late or come back).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.start import async_at_started

from .const import (
    CONF_COVERS,
    CONF_DOOR_SENSORS,
    CONF_FAN_TEMP_SENSOR,
    CONF_FANS,
    CONF_MEDIA_PLAYERS,
    DOMAIN,
    SIGNAL_CONFIG_UPDATED,
)
from .data import rc_data
from .rooms import room_locks, room_lux_sensors, room_motion_sensors

CHECK_EVERY = timedelta(minutes=15)
START_DELAY = 120  # s after Home Assistant started: other integrations load first
ROOM_ISSUE = "missing_entities_"
HEATING_ISSUE = "missing_heating_selectors"


def _ids(value: Any) -> list[str]:
    """Entity IDs in a config value (a string, or a list of strings / {"entity_id": …})."""
    if isinstance(value, str):
        return [value] if "." in value else []
    out: list[str] = []
    for item in value or [] if isinstance(value, list) else []:
        if isinstance(item, str) and "." in item:
            out.append(item)
        elif isinstance(item, dict) and isinstance(item.get("entity_id"), str):
            out.append(item["entity_id"])
    return out


def room_entities(room: dict[str, Any]) -> list[str]:
    """The entities a room is set up to use (lamps, sensors, curtains, …)."""
    found = [
        *_ids(room.get("lights")),
        *room_motion_sensors(room),
        *room_lux_sensors(room),
        *_ids(room.get(CONF_COVERS)),
        *_ids(room.get(CONF_FANS)),
        *_ids(room.get(CONF_MEDIA_PLAYERS)),
        *_ids(room.get(CONF_DOOR_SENSORS)),
        *_ids(room.get(CONF_FAN_TEMP_SENSOR)),
        *(lock["entity_id"] for lock in room_locks(room) if isinstance(lock.get("entity_id"), str)),
    ]
    return list(dict.fromkeys(found))


def _exists(hass: HomeAssistant, registry: er.EntityRegistry, entity_id: str) -> bool:
    return hass.states.get(entity_id) is not None or registry.async_get(entity_id) is not None


def heating_selectors(hass: HomeAssistant) -> list[str]:
    from .heating import general_cfg, heating_cfg  # noqa: PLC0415

    found = _ids(general_cfg(hass).get("selector"))
    for room in rc_data(hass).get("rooms", []) or []:
        cfg = heating_cfg(room)
        if cfg.get("scope", "room") == "room":
            found += _ids(cfg.get("selector"))
    return list(dict.fromkeys(found))


@callback
def async_check(hass: HomeAssistant) -> None:
    """Create, update or remove the repair issues."""
    registry = er.async_get(hass)
    areas = ar.async_get(hass)
    wanted: set[str] = set()
    for room in rc_data(hass).get("rooms", []) or []:
        area_id = room.get("area_id") if isinstance(room, dict) else None
        if not area_id or (area := areas.async_get_area(area_id)) is None:
            continue  # a removed area: its room is not used
        missing = [e for e in room_entities(room) if not _exists(hass, registry, e)]
        if not missing:
            continue
        issue_id = ROOM_ISSUE + area_id
        wanted.add(issue_id)
        ir.async_create_issue(
            hass, DOMAIN, issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="missing_entities",
            translation_placeholders={"room": area.name, "entities": ", ".join(missing)},
        )
    if missing_sel := [e for e in heating_selectors(hass) if not _exists(hass, registry, e)]:
        wanted.add(HEATING_ISSUE)
        ir.async_create_issue(
            hass, DOMAIN, HEATING_ISSUE,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="missing_heating_selectors",
            translation_placeholders={"entities": ", ".join(missing_sel)},
        )
    for (domain, issue_id) in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id not in wanted and (
            issue_id.startswith(ROOM_ISSUE) or issue_id == HEATING_ISSUE
        ):
            ir.async_delete_issue(hass, DOMAIN, issue_id)


@callback
def async_setup_repairs(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Check now and then (see the module doc); stops with the entry."""

    @callback
    def _check(*_: Any) -> None:
        async_check(hass)

    @callback
    def _started(_hass: HomeAssistant) -> None:
        entry.async_on_unload(async_call_later(hass, START_DELAY, _check))

    entry.async_on_unload(async_at_started(hass, _started))
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _check))
    entry.async_on_unload(async_track_time_interval(hass, _check, CHECK_EVERY))


@callback
def async_clear_repairs(hass: HomeAssistant) -> None:
    """The entry is removed: its issues go too."""
    for (domain, issue_id) in list(ir.async_get(hass).issues):
        if domain == DOMAIN:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
