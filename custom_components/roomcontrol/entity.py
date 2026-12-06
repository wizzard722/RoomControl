"""Base entities shared by every RoomControl platform.

Every RoomControl entity is named relative to its device
(`has_entity_name`), is updated by events instead of polling, and sits on
one of three kinds of device: a room (identifier = area id), the General
device, or an estimated meter.
"""
from __future__ import annotations

from collections.abc import Iterable

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import State
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.typing import UndefinedType

from .const import DOMAIN, GENERAL_DEVICE

MANUFACTURER = "RoomControl"


def any_available(states: Iterable[State | None]) -> bool:
    """At least one of the entities RoomControl follows exists and is not
    unavailable (entity-unavailable: RoomControl's entity goes with them)."""
    return any(st is not None and st.state != STATE_UNAVAILABLE for st in states)


def room_device(area_id: str) -> DeviceInfo:
    """The device of a room (created by the room's light)."""
    return DeviceInfo(identifiers={(DOMAIN, area_id)})


def general_device() -> DeviceInfo:
    """The General device: house-wide entities."""
    return DeviceInfo(
        identifiers={(DOMAIN, GENERAL_DEVICE)},
        translation_key="general",
        manufacturer=MANUFACTURER,
    )


class RoomControlEntity(Entity):
    """Named after its device, no polling."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    @property
    def name(self) -> str | UndefinedType | None:
        """The translated name; before the entity is on a platform (no
        translations yet) the name its entity ID is made from."""
        if getattr(self, "platform_data", None) is None and not hasattr(self, "_attr_name"):
            if (id_name := getattr(self, "_rc_id_name", None)) is not None:
                return str(id_name)
        return super().name


class RoomEntity(RoomControlEntity):
    """An entity on a room's device (`area_id`), unless it sets its own."""

    area_id: str

    @property
    def device_info(self) -> DeviceInfo | None:
        return self._attr_device_info or room_device(self.area_id)


class GeneralEntity(RoomControlEntity):
    """An entity on the General device."""

    @property
    def device_info(self) -> DeviceInfo | None:
        return general_device()
