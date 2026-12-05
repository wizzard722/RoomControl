"""Comfort profiles per person ("Comfortprofiel"): whose brightness counts here?

The learned standard brightness (learn.py, room option "learn_brightness") is
also kept per person, once RoomControl knows who is in the room. Without extra
sensors it knows that in these cases, in this order:

1. "sensor": the person's room sensor (general setting "profiles" →
   "room_sensors": {person: sensor whose state is the room, e.g. Bermuda's
   "Area" sensor}) names this room (its area id or area name);
2. "operated": the person switched or dimmed a lamp of this room through Home
   Assistant (app, dashboard, voice with a user) in the last OPERATOR_MIN
   minutes — Home Assistant gives the user with the change;
3. "own_room": exactly one of the room's linked persons (room → Motion &
   presence) is home;
4. "alone": exactly one person of the household is home.
Otherwise nobody in particular: the household's learned brightness counts.

General setting "profiles": {"on": bool, "persons": [person ids] ([] = the
household), "room_sensors": {person: sensor}}.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .rooms import household_persons, room_persons, stored_room

SETTING_PROFILES = "profiles"
OPERATOR_MIN = 60


def profiles_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = hass.data.get(DOMAIN, {}).get("settings", {}).get(SETTING_PROFILES)
    return cfg if isinstance(cfg, dict) else {}


def _persons(hass: HomeAssistant) -> list[str]:
    chosen = [p for p in profiles_cfg(hass).get("persons") or [] if p]
    return chosen or household_persons(hass)


def _home(hass: HomeAssistant, person: str) -> bool:
    return (st := hass.states.get(person)) is not None and st.state == "home"


@callback
def person_of_context(hass: HomeAssistant, context: Context | None) -> str | None:
    """The person whose Home Assistant user made this change."""
    user = context.user_id if context is not None else None
    if not user:
        return None
    for person in _persons(hass):
        if (st := hass.states.get(person)) is not None and st.attributes.get("user_id") == user:
            return person
    return None


@callback
def note_operator(hass: HomeAssistant, area_id: str, context: Context | None) -> str | None:
    """A lamp of the room changed: remember who did it (if Home Assistant knows)."""
    if not profiles_cfg(hass).get("on"):
        return None
    person = person_of_context(hass, context)
    if person is not None:
        hass.data.setdefault(DOMAIN, {}).setdefault("profile_operator", {})[area_id] = (person, dt_util.utcnow())
    return person


def _sensor_room(hass: HomeAssistant, sensor: str | None) -> str | None:
    if not sensor or (st := hass.states.get(sensor)) is None:
        return None
    value = str(st.state or "").strip()
    if not value or value in ("unknown", "unavailable", "not_home", "away"):
        return None
    reg = ar.async_get(hass)
    if reg.async_get_area(value) is not None:
        return value
    for area in reg.async_list_areas():
        if area.name.casefold() == value.casefold():
            return area.id
    return None


@callback
def who_in_room(hass: HomeAssistant, area_id: str) -> tuple[str | None, str | None]:
    """(person, how) — whose profile counts in this room now, or (None, None)."""
    cfg = profiles_cfg(hass)
    if not cfg.get("on"):
        return None, None
    persons = _persons(hass)
    sensors = cfg.get("room_sensors") or {}
    here = [p for p in persons if _sensor_room(hass, sensors.get(p)) == area_id]
    if len(here) == 1:
        return here[0], "sensor"
    if len(here) > 1:
        return None, None  # several people here: the household's profile
    op = hass.data.get(DOMAIN, {}).get("profile_operator", {}).get(area_id)
    if op is not None and op[0] in persons and dt_util.utcnow() - op[1] <= timedelta(minutes=OPERATOR_MIN) \
            and _home(hass, op[0]):
        return op[0], "operated"
    linked = [p for p in room_persons(hass, stored_room(hass, area_id)) if p in persons and _home(hass, p)]
    if len(linked) == 1:
        return linked[0], "own_room"
    home = [p for p in persons if _home(hass, p)]
    if len(home) == 1 and len([p for p in household_persons(hass) if _home(hass, p)]) == 1:
        return home[0], "alone"
    return None, None
