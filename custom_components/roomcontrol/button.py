"""Button platform: "stop" for every alarm clock and "Alles op slot" for rooms
with several locks, on the room's device; "Vertrekcheck alles uit" and "Alles
veilig" (after smoke) on the General device.

There is no snooze button: an alarm clock goes one step brighter each
interval by itself. Snooze buttons of older versions are removed."""
from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .data import RoomControlConfigEntry, rc_data
from .entity import GeneralEntity, RoomControlEntity, RoomEntity, any_available
from .clocks import SIGNAL_CLOCKS_UPDATED, clock_key, room_clocks
from .entity_ids import with_roomcontrol_ids
from .const import DOMAIN, SIGNAL_CONFIG_UPDATED
from .rooms import managed_areas, room_locks, stored_room

ACTIONS = ("stop",)
ACTION_NAMES = {"snooze": "sluimeren", "stop": "stoppen"}


def _unique_id(key: str, action: str) -> str:
    return f"{DOMAIN}_clock_{key.replace(':', '_')}_{action}"


# No polling; every action goes through another integration, which limits
# its own calls. 0 = no limit on parallel updates for this platform.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoomControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Keep a stop button per alarm clock (and remove old snooze buttons)."""
    async_add_entities = with_roomcontrol_ids(hass, "button", async_add_entities)
    entities: dict[tuple[str, str], ClockButton] = {}

    @callback
    def _sync(*_: Any) -> None:
        areas = managed_areas(hass)
        wanted = {
            (clock_key(area_id, clock["id"]), action)
            for area_id, clock in room_clocks(hass) if area_id in areas
            for action in ACTIONS
        }
        new = [ClockButton(key, action) for key, action in wanted - entities.keys()]
        for entity in new:
            entities[(entity.key, entity.action)] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for key, action in list(entities.keys() - wanted):
            del entities[(key, action)]
            if entity_id := ent_reg.async_get_entity_id("button", DOMAIN, _unique_id(key, action)):
                ent_reg.async_remove(entity_id)

    # Snooze buttons from older versions: away from the devices.
    ent_reg = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if reg_entry.domain == "button" and reg_entry.unique_id.endswith("_snooze"):
            ent_reg.async_remove(reg_entry.entity_id)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync))

    async_add_entities([DepartureOffButton(), SmokeClearButton()])

    # "Alles op slot" for rooms with more than one lock.
    lock_buttons: dict[str, LockAllButton] = {}

    @callback
    def _sync_locks(*_: Any) -> None:
        from .lock import wanted_locks

        count: dict[str, int] = {}
        for area_id, _entity in wanted_locks(hass):
            count[area_id] = count.get(area_id, 0) + 1
        wanted = {a for a, n in count.items() if n > 1}
        new = [LockAllButton(a) for a in wanted - lock_buttons.keys()]
        for entity in new:
            lock_buttons[entity.area_id] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for area_id in list(lock_buttons.keys() - wanted):
            del lock_buttons[area_id]
            if entity_id := ent_reg.async_get_entity_id("button", DOMAIN, _lock_all_unique_id(area_id)):
                ent_reg.async_remove(entity_id)

    _sync_locks()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_locks))


def _lock_all_unique_id(area_id: str) -> str:
    return f"{DOMAIN}_{area_id}_lock_all"


class LockAllButton(RoomEntity, ButtonEntity):
    """Lock every lock of the room."""

    _attr_translation_key = "lock_all"
    _rc_id_name = "Alles op slot"
    _attr_extra_state_attributes = {"roomcontrol_lock_all": True}  # found by the dashboard cards

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._attr_unique_id = _lock_all_unique_id(area_id)

    def _locks(self) -> list[str]:
        return [lock["entity_id"] for lock in room_locks(stored_room(self.hass, self.area_id))]

    @property
    def available(self) -> bool:
        """Unavailable when none of the room's locks is."""
        return any_available(self.hass.states.get(e) for e in self._locks())

    async def async_added_to_hass(self) -> None:
        @callback
        def _follow(*_: Any) -> None:
            if unsub:
                unsub.pop()()
            unsub.append(async_track_state_change_event(self.hass, self._locks(), _write))

        @callback
        def _write(*_: Any) -> None:
            self.async_write_ha_state()

        unsub: list[Any] = []
        _follow()
        
        @callback
        def _unsub_all() -> None:
            for u in unsub:
                u()

        self.async_on_remove(_unsub_all)
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, _follow))

    async def async_press(self) -> None:
        if (manager := rc_data(self.hass).get("locks")) is not None:
            await manager.lock_room(self.area_id)


class DepartureOffButton(GeneralEntity, ButtonEntity):
    """The departure check's "All off": what is still on and may be switched off."""

    _attr_translation_key = "all_off"
    _rc_id_name = "Vertrekcheck alles uit"  # for the entity ID (entity_ids.py)
    _attr_unique_id = f"{DOMAIN}_all_off"

    async def async_press(self) -> None:
        if (departure := rc_data(self.hass).get("departure")) is not None:
            await departure.switch_off()


class SmokeClearButton(GeneralEntity, ButtonEntity):
    """"All safe" after smoke: RoomControl takes over again."""

    _attr_translation_key = "smoke_clear"
    _rc_id_name = "Alles veilig"  # for the entity ID (entity_ids.py)
    _attr_unique_id = f"{DOMAIN}_smoke_clear"

    async def async_press(self) -> None:
        if (smoke := rc_data(self.hass).get("smoke")) is not None:
            smoke.clear()


class ClockButton(RoomControlEntity, ButtonEntity):
    """Stop one alarm clock."""

    def __init__(self, key: str, action: str) -> None:
        self.key = key
        self.action = action
        area_id = key.partition(":")[0]
        self._attr_unique_id = _unique_id(key, action)
        self._area_id = area_id

    @property
    def device_info(self) -> DeviceInfo:
        """On the room's device."""
        return DeviceInfo(identifiers={(DOMAIN, self._area_id)})

    def _manager(self) -> Any:
        return rc_data(self.hass).get("clocks")

    @property
    def translation_key(self) -> str:
        return f"alarm_clock_{self.action}"

    @property
    def _rc_id_name(self) -> str:  # for the entity ID (entity_ids.py)
        return " ".join(p for p in ("Wekker", self._placeholders()["name"], ACTION_NAMES[self.action]) if p)

    def _placeholders(self) -> dict[str, str]:
        manager = self._manager()
        found = manager.find(self.key) if manager else None
        return {"name": ((found[2].get("name") or "").strip() or found[2].get("time", "")) if found else ""}

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Whether pressing does something now (the clock is going off or snoozing)."""
        manager = self._manager()
        state = manager.states.get(self.key) if manager else None
        return {"active": bool(state and state.active)}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CLOCKS_UPDATED, self.async_write_ha_state))

    async def async_press(self) -> None:
        manager = self._manager()
        if manager is None:
            return
        await manager.stop(self.key)
