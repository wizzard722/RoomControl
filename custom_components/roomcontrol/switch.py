"""Switch platform: a "Dim" switch on every room device (the room's 1% mode)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .data import RoomControlConfigEntry, rc_data
from .entity import GeneralEntity, RoomControlEntity, RoomEntity, any_available, keep_room_entities
from .clocks import SIGNAL_CLOCKS_UPDATED, clock_key, clock_modes, clock_skip, room_clocks
from .entity_ids import with_roomcontrol_ids
from .const import (
    ALARM_ARMED_HOME,
    ALARM_TRANSITIONAL,
    ALARM_DISARMED,
    DOMAIN,
    DUSK_ELEVATION_DEFAULT,
    SETTING_DUSK_ELEVATION,
    SETTING_SUN_ENTITY,
    SETTING_ALARM_ENTITY,
    SETTING_LATE_HOME_PERSONS,
    SIGNAL_CONFIG_UPDATED,
    SIGNAL_HOLIDAY_SCHEDULE,
    SIGNAL_LATE_HOME,
    SIGNAL_ROOM_LIGHT,
    SIGNAL_VACATION,
)
from .rooms import all_dim_rooms, managed_areas, room_lights, stored_room
from .holiday_question import set_holiday_schedule
from .nspanel import PANEL_PLATFORM, holiday_entries
from .slots import hm_minutes, mode_slots, slot_part
from .announce import CONF_ANNOUNCE_OFF, announce_rooms
from .const import CONF_MEDIA_PLAYERS


def _unique_id(area_id: str) -> str:
    return f"{DOMAIN}_{area_id}_dim"


# No polling; every action goes through another integration, which limits
# its own calls. 0 = no limit on parallel updates for this platform.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoomControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Keep one Dim switch per room that has lamps."""
    async_add_entities = with_roomcontrol_ids(hass, "switch", async_add_entities)
    entities: dict[str, RoomDimSwitch] = {}

    @callback
    def _sync(*_: Any) -> None:
        areas = managed_areas(hass)
        wanted = {
            room["area_id"]
            for room in rc_data(hass).get("rooms", [])
            if room.get("area_id") in areas and room_lights(hass, room["area_id"])
        }
        new = [RoomDimSwitch(a) for a in wanted - entities.keys()]
        for entity in new:
            entities[entity.area_id] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for area_id in list(entities.keys() - wanted):
            del entities[area_id]
            if entity_id := ent_reg.async_get_entity_id("switch", DOMAIN, _unique_id(area_id)):
                ent_reg.async_remove(entity_id)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync))
    keep_room_entities(hass, entry, "switch", async_add_entities, RoomManualSwitch)

    # One on/off switch per alarm clock.
    clocks: dict[str, ClockSwitch] = {}

    @callback
    def _sync_clocks(*_: Any) -> None:
        areas = managed_areas(hass)
        wanted = {clock_key(a, c["id"]) for a, c in room_clocks(hass) if a in areas}
        new = [ClockSwitch(k) for k in wanted - clocks.keys()]
        for entity in new:
            clocks[entity.key] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for key in list(clocks.keys() - wanted):
            del clocks[key]
            if entity_id := ent_reg.async_get_entity_id("switch", DOMAIN, _clock_unique_id(key)):
                ent_reg.async_remove(entity_id)

    _sync_clocks()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_clocks))

    # The former "Stofzuigschema" switches (cleaning moments on/off per room)
    # are gone: each moment has its own on/off. Remove leftover entities.
    ent_reg = er.async_get(hass)
    for entity in list(er.async_entries_for_config_entry(ent_reg, entry.entry_id)):
        if entity.domain == "switch" and entity.unique_id.startswith(f"{DOMAIN}_") and entity.unique_id.endswith("_vacuum"):
            ent_reg.async_remove(entity.entity_id)

    # Per lock: "op slot als niemand thuis" and "sluittijden" (Configuratie).
    locks: dict[tuple[str, str, str], LockOptionSwitch] = {}

    @callback
    def _sync_locks(*_: Any) -> None:
        from .lock import wanted_locks

        wanted = {(a, e, opt) for (a, e) in wanted_locks(hass) for opt in LOCK_OPTIONS}
        new = [LockOptionSwitch(a, e, opt) for (a, e, opt) in wanted - locks.keys()]
        for entity in new:
            locks[(entity.area_id, entity.target, entity.option)] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for key in list(locks.keys() - wanted):
            del locks[key]
            if entity_id := ent_reg.async_get_entity_id("switch", DOMAIN, _lock_unique_id(*key)):
                ent_reg.async_remove(entity_id)

    _sync_locks()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_locks))

    # One "Omroepen" switch per room with media players (Configuratie).
    announce: dict[str, AnnounceSwitch] = {}

    @callback
    def _sync_announce(*_: Any) -> None:
        wanted = set(announce_rooms(hass))
        new = [AnnounceSwitch(a) for a in wanted - announce.keys()]
        for entity in new:
            announce[entity.area_id] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for area_id in list(announce.keys() - wanted):
            del announce[area_id]
            if entity_id := ent_reg.async_get_entity_id("switch", DOMAIN, _announce_unique_id(area_id)):
                ent_reg.async_remove(entity_id)

    _sync_announce()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_announce))

    # One "Vakantie" switch for the whole house, on the General device.
    async_add_entities([VacationSwitch(), LeaveSwitch()])

    # One "Feestdagschema" switch for the whole house, on the General device.
    async_add_entities([HolidayScheduleSwitch()])

    # One "Alles dim" switch for the whole house, on the General device.
    async_add_entities([AllDimSwitch()])

    # One "Later thuis" switch per chosen person, on the General device.
    late: dict[str, LateHomeSwitch] = {}

    @callback
    def _sync_late(*_: Any) -> None:
        settings = rc_data(hass).get("settings", {})
        wanted = {p for p in settings.get(SETTING_LATE_HOME_PERSONS, []) or [] if p}
        new = [LateHomeSwitch(p) for p in wanted - late.keys()]
        for entity in new:
            late[entity.person] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for person in list(late.keys() - wanted):
            del late[person]
            rc_data(hass).setdefault("late_home_active", set()).discard(person)
            if entity_id := ent_reg.async_get_entity_id("switch", DOMAIN, _late_unique_id(person)):
                ent_reg.async_remove(entity_id)
        async_dispatcher_send(hass, SIGNAL_LATE_HOME)

    _sync_late()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_late))


class RoomLightSwitch(RoomEntity, SwitchEntity):
    """A mode of the room's light: follows that light's state."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._watching: str | None = None
        self._unsub: CALLBACK_TYPE | None = None

    def _room_light(self) -> Any:
        return rc_data(self.hass).get("entities", {}).get(self.area_id)

    def _read(self, light: Any) -> None:
        """Take the mode over from the room's light."""
        raise NotImplementedError

    @callback
    def _refresh(self, *_: Any) -> None:
        light = self._room_light()
        # Follow the room's light: its state changes when the mode changes.
        entity_id = getattr(light, "entity_id", None)
        if entity_id != self._watching:
            if self._unsub:
                self._unsub()
            self._watching = entity_id
            self._unsub = async_track_state_change_event(self.hass, [entity_id], self._refresh) if entity_id else None
        self._attr_available = light is not None
        self._attr_is_on = False
        if light is not None:
            self._read(light)
        if self.entity_id:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._refresh()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._refresh))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_ROOM_LIGHT, self._refresh))

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None


class RoomDimSwitch(RoomLightSwitch):
    """The room's 1% mode: on = lamps that are on go to 1%, lamps that go on burn at 1%."""

    _attr_translation_key = "dim"
    _rc_id_name = "Dim"  # for the entity ID (entity_ids.py)
    _attr_entity_category = EntityCategory.CONFIG  # "Configuratie" on the device page

    def __init__(self, area_id: str) -> None:
        super().__init__(area_id)
        self._attr_unique_id = _unique_id(area_id)

    def _read(self, light: Any) -> None:
        self._attr_is_on = bool(light.dimmed)

    async def async_turn_on(self, **kwargs: Any) -> None:
        if (light := self._room_light()) is not None:
            await light.async_set_dim(True)
        self._refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if (light := self._room_light()) is not None:
            await light.async_set_dim(False)
        self._refresh()


class RoomManualSwitch(RoomLightSwitch):
    """Take over: on = RoomControl leaves the room alone for the room's own
    duration (until), off = RoomControl controls it again."""

    _attr_translation_key = "manual"
    _rc_id_name = "Overnemen"  # for the entity ID (entity_ids.py)

    def __init__(self, area_id: str) -> None:
        super().__init__(area_id)
        self._attr_unique_id = f"{DOMAIN}_{area_id}_manual"

    def _read(self, light: Any) -> None:
        until = light.manual_until
        self._attr_is_on = until is not None
        self._attr_extra_state_attributes = {"until": until.isoformat() if until else None}

    async def async_turn_on(self, **kwargs: Any) -> None:
        if (light := self._room_light()) is not None:
            light.async_set_manual(None)
        self._refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if (light := self._room_light()) is not None:
            light.async_set_manual(0)
        self._refresh()


SETTING_ALL_DIM_SLOTS = "all_dim_slots"  # time slots, same format as a light bundle's
SETTING_ALL_DIM_WINDOW = "all_dim_window"  # older: one {"start", "end"} window, every day
SETTING_ALL_DIM_FOLLOWS_ALARM = "all_dim_follows_alarm"  # armed home → all dim, disarmed → all back (default on)


SETTING_ALL_DIM_MODE = "all_dim_mode"  # "alarm" | "slots": what switches All dim (one of the two)


def all_dim_mode(settings: dict[str, Any]) -> str:
    """What switches All dim by itself: "alarm" (follows the alarm: Armed
    Home → on, Disarmed → off) or "slots" (its time slots). One of the two;
    the alarm by default when there is an alarm panel. Older settings: the
    alarm unless "all_dim_follows_alarm" was switched off."""
    has_alarm = bool(settings.get(SETTING_ALARM_ENTITY))
    mode = settings.get(SETTING_ALL_DIM_MODE)
    if mode in ("alarm", "slots"):
        return mode if mode == "slots" or has_alarm else "slots"
    return "alarm" if has_alarm and settings.get(SETTING_ALL_DIM_FOLLOWS_ALARM, True) is not False else "slots"


def all_dim_slots(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The time slots in which "Alles dim" is on by itself (an older single
    window counts as one slot on every day); none while All dim follows the
    alarm (the slots stay stored)."""
    settings = rc_data(hass).get("settings", {})
    if all_dim_mode(settings) != "slots":
        return []
    slots = settings.get(SETTING_ALL_DIM_SLOTS)
    if isinstance(slots, list):
        return [x for x in slots if isinstance(x, dict)]
    window = settings.get(SETTING_ALL_DIM_WINDOW)
    if isinstance(window, dict) and hm_minutes(window.get("start")) is not None and hm_minutes(window.get("end")) is not None:
        return [{"days": [0, 1, 2, 3, 4, 5, 6], "start": {"type": "time", "time": window["start"]},
                 "end": {"type": "time", "time": window["end"]}}]
    return []


def _sun_phase(hass: HomeAssistant) -> tuple[str, bool]:
    """("light" | "dusk" | "dark", sun down) from the sun entity of the settings."""
    settings = rc_data(hass).get("settings", {})
    sun = hass.states.get(settings.get(SETTING_SUN_ENTITY) or "sun.sun")
    if sun is not None and sun.state == "below_horizon":
        return "dark", True
    elevation = sun.attributes.get("elevation") if sun is not None else None
    limit = settings.get(SETTING_DUSK_ELEVATION, DUSK_ELEVATION_DEFAULT)
    if isinstance(elevation, (int, float)) and isinstance(limit, (int, float)) and elevation < limit:
        return "dusk", False
    return "light", False


def all_dim_active(hass: HomeAssistant) -> bool:
    """One of the All dim time slots runs now (vacation slots in vacation mode)."""
    slots = mode_slots(all_dim_slots(hass), rc_data(hass).get("vacation"))
    if not slots:
        return False
    phase, sun_down = _sun_phase(hass)
    now = dt_util.now()
    return any(slot_part(slot, now, phase, sun_down) is not None for slot in slots)


class AllDimSwitch(GeneralEntity, RestoreEntity, SwitchEntity):
    """All rooms (with lamps, not hidden) in 1% mode at once — the "Alles dim"
    button of the panel. On when every one of those rooms is dimmed.

    With a time window (general settings) it switches on by itself when the
    window starts and off when it ends; in between it can still be switched
    by hand. "Follows the alarm": Armed Home → all dim, Disarmed → all back.
    A restart changes nothing, unless a slot or the alarm changed meanwhile."""

    _last_alarm: str | None = None

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_translation_key = "all_dim"
    _rc_id_name = "Alles dim"
    _attr_unique_id = f"{DOMAIN}_all_dim"

    def __init__(self) -> None:
        self._watching: list[str] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._window: tuple[int, int] | None = None
        self._window_unsubs: list[CALLBACK_TYPE] = []
        self._in_window: bool | None = None
        self._alarm_unsub: CALLBACK_TYPE | None = None
        self._alarm_watching: str | None = None

    def _room_lights(self) -> list[Any]:
        entities = rc_data(self.hass).get("entities", {})
        return [e for a in all_dim_rooms(self.hass) if (e := entities.get(a)) is not None and e.follows_dim]

    @callback
    def _refresh(self, *_: Any) -> None:
        lights = self._room_lights()
        # Follow the room lights: their state changes when the 1% mode changes.
        watch = sorted(e.entity_id for e in lights if e.entity_id)
        if watch != self._watching:
            if self._unsub:
                self._unsub()
            self._watching = watch
            self._unsub = async_track_state_change_event(self.hass, watch, self._refresh) if watch else None
        self._attr_available = bool(lights)
        self._attr_is_on = bool(lights) and all(e.dimmed for e in lights)
        self._attr_extra_state_attributes = {
            "dimmed_rooms": sorted(e._area_id for e in lights if e.dimmed),
            "time_slots": len(all_dim_slots(self.hass)),
            "time_slot_active": bool(self._in_window),
            "alarm_state": getattr(self, "_last_alarm", None),
        }
        if self.entity_id:
            self.async_write_ha_state()

    @callback
    def _on_config(self, *_: Any) -> None:
        self._refresh()
        self._setup_window()
        self._setup_alarm()

    @callback
    def _setup_alarm(self) -> None:
        settings = rc_data(self.hass).get("settings", {})
        alarm = settings.get(SETTING_ALARM_ENTITY) if all_dim_mode(settings) == "alarm" else None
        if alarm == self._alarm_watching:
            return
        if self._alarm_unsub:
            self._alarm_unsub()
            self._alarm_unsub = None
        self._alarm_watching = alarm or None
        if alarm:
            self._alarm_unsub = async_track_state_change_event(self.hass, [alarm], self._on_alarm)
            if getattr(self, "_started", False):
                # The option was just switched on (or another alarm chosen): apply its state now.
                self._last_alarm = self._alarm_now() or self._last_alarm
                self._follow_alarm(self._alarm_now())

    def _alarm_now(self) -> str | None:
        """The alarm panel's settled state now (None: no panel, or not settled)."""
        alarm = rc_data(self.hass).get("settings", {}).get(SETTING_ALARM_ENTITY)
        st = self.hass.states.get(alarm) if alarm else None
        return st.state if st is not None and st.state not in ALARM_TRANSITIONAL else None

    @callback
    def _on_alarm(self, event: Any) -> None:
        """Follows the alarm: Armed Home → all dim, Disarmed → all back. The
        last settled state is remembered (also across a restart)."""
        new = event.data.get("new_state")
        if new is None or new.state in ALARM_TRANSITIONAL:
            return
        if not getattr(self, "_started", True):
            return  # before the start _startup decides (it compares with the state from before the restart)
        previous, self._last_alarm = self._last_alarm, new.state
        self._refresh()
        if new.state == previous:
            return  # same state (also from before the restart): nothing new
        self._follow_alarm(new.state)

    @callback
    def _follow_alarm(self, state: str | None) -> bool:
        """Armed Home → all dim, Disarmed → all back; True when the alarm decided."""
        lights = self._room_lights()
        if state == ALARM_ARMED_HOME:
            if lights and not all(e.dimmed for e in lights):
                self.hass.async_create_task(self._set(True))
            return True
        if state == ALARM_DISARMED:
            if any(e.dimmed for e in lights):
                self.hass.async_create_task(self._set(False))
            return True
        return False

    @callback
    def _startup(self, _hass: Any = None) -> None:
        """Home Assistant has started. Every room keeps its own Dim (memory.py),
        so only act on what changed while RoomControl was down: a time slot
        that started or ended, and (follows the alarm) another alarm state.
        All dim that was on is put back, also in rooms without a memory."""
        inside = all_dim_active(self.hass)
        want: bool | None = True if self._restored_on or (self._restored_on is None and inside) else None
        if self._restored_inside is not None and self._restored_inside != inside:
            want = inside
        settings = rc_data(self.hass).get("settings", {})
        alarm = self._alarm_now()
        if (
            all_dim_mode(settings) == "alarm"
            and alarm in (ALARM_ARMED_HOME, ALARM_DISARMED)
            and alarm != self._last_alarm
        ):
            want = alarm == ALARM_ARMED_HOME
        if alarm is not None:
            self._last_alarm = alarm
        self._in_window = inside
        lights = self._room_lights()
        if want and not all(e.dimmed for e in lights):
            self.hass.async_create_task(self._set(True))
        elif want is False and any(e.dimmed for e in lights):
            self.hass.async_create_task(self._set(False))
        else:
            self._refresh()
        self._started = True

    @callback
    def _setup_window(self) -> None:
        """Check the time slots every minute (and now); act when one starts or ends."""
        wanted = bool(all_dim_slots(self.hass))
        if wanted and not self._window_unsubs:
            self._window_unsubs.append(async_track_time_interval(self.hass, self._window_tick, timedelta(minutes=1)))
        elif not wanted and self._window_unsubs:
            for unsub in self._window_unsubs:
                unsub()
            self._window_unsubs = []
        self._window_tick()

    @callback
    def _window_tick(self, _now: Any = None) -> None:
        """Only a change counts: a slot starts → all dim, the last one ends → all back.
        In between the user may switch it by hand."""
        if not getattr(self, "_started", True):
            return  # until Home Assistant has started: _startup decides
        inside = all_dim_active(self.hass)
        previous, self._in_window = self._in_window, inside
        if inside and not previous:
            self.hass.async_create_task(self._set(True))
        elif previous and not inside:
            self.hass.async_create_task(self._set(False))
        elif self.entity_id:
            self._refresh()

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        self._restored_on = last.state == "on" if last is not None and last.state in ("on", "off") else None
        self._restored_inside = last.attributes.get("time_slot_active") if last is not None else None
        self._last_alarm = last.attributes.get("alarm_state") if last is not None else None
        self._started = False
        self._refresh()
        self._setup_alarm()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._on_config))
        self.async_on_remove(async_at_started(self.hass, self._startup_then_window))

    @callback
    def _startup_then_window(self, _hass: Any = None) -> None:
        self._startup()
        self._setup_window()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        for unsub in self._window_unsubs:
            unsub()
        self._window_unsubs = []
        if self._alarm_unsub:
            self._alarm_unsub()
            self._alarm_unsub = None

    async def _set(self, dim: bool) -> None:
        for light in self._room_lights():
            await light.async_set_dim(dim)
        self._refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


def _clock_unique_id(key: str) -> str:
    return f"{DOMAIN}_clock_{key.replace(':', '_')}_enabled"


class ClockSwitch(RoomControlEntity, SwitchEntity):
    """An alarm clock on or off; attributes say when it goes off next."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_entity_category = EntityCategory.CONFIG  # "Configuratie" on the device page

    def __init__(self, key: str) -> None:
        self.key = key
        self._attr_unique_id = _clock_unique_id(key)

    @property
    def device_info(self) -> DeviceInfo:
        """On the room's device."""
        return DeviceInfo(identifiers={(DOMAIN, self.key.partition(":")[0])})

    def _manager(self) -> Any:
        return rc_data(self.hass).get("clocks")

    def _clock(self) -> dict[str, Any] | None:
        manager = self._manager()
        found = manager.find(self.key) if manager else None
        return found[2] if found else None

    _attr_translation_key = "alarm_clock"

    @property
    def _rc_id_name(self) -> str:  # for the entity ID (entity_ids.py)
        return f"Wekker {self._placeholders()['name']}".strip()

    def _placeholders(self) -> dict[str, str]:
        clock = self._clock() or {}
        return {"name": (clock.get("name") or "").strip() or clock.get("time", "")}

    @property
    def is_on(self) -> bool:
        return bool((self._clock() or {}).get("enabled", True))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        manager = self._manager()
        state = manager.states.get(self.key) if manager else None
        clock = self._clock() or {}
        return {
            "time": clock.get("time"),
            "days": clock.get("days", []),
            "once": bool(clock.get("once")),
            "next_ring": state.next.isoformat() if state and state.next else None,
            "ringing": bool(state and state.ringing),
            "snoozed_until": state.snoozed_until.isoformat() if state and state.snoozed_until else None,
            "step": state.step if state else 0,
            "vacation": clock_modes(clock),
            "skipped_by": clock_skip(self.hass, clock),  # the vacation mode it does not go off in, now
            "roomcontrol_clock": self.key,  # "<area>:<clock id>": the panel's home tile finds the clock's switch by it
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CLOCKS_UPDATED, self.async_write_ha_state))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self.async_write_ha_state))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_VACATION, self.async_write_ha_state))

    async def async_turn_on(self, **kwargs: Any) -> None:
        if manager := self._manager():
            await manager.set_enabled(self.key, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if manager := self._manager():
            await manager.set_enabled(self.key, False)


# ── "Omroepen" per room ─────────────────────────────────────────────────────


def _announce_unique_id(area_id: str) -> str:
    return f"{DOMAIN}_{area_id}_announce"


class AnnounceSwitch(RoomEntity, SwitchEntity):
    """The room's speakers take part in announcements (Omroepen). Off: none
    of them; per speaker it can be set in the panel."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_translation_key = "announce"
    _rc_id_name = "Omroepen"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._attr_unique_id = _announce_unique_id(area_id)

    def _players(self) -> list[str]:
        return [p for p in (stored_room(self.hass, self.area_id) or {}).get(CONF_MEDIA_PLAYERS, []) or [] if p]

    @property
    def is_on(self) -> bool:
        off = set((stored_room(self.hass, self.area_id) or {}).get(CONF_ANNOUNCE_OFF, []) or [])
        return any(p not in off for p in self._players())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        off = set((stored_room(self.hass, self.area_id) or {}).get(CONF_ANNOUNCE_OFF, []) or [])
        return {"speakers": [p for p in self._players() if p not in off]}

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self.async_write_ha_state))

    async def _set(self, on: bool) -> None:
        from . import _async_save  # here: avoids an import cycle

        rooms = []
        for room in rc_data(self.hass).get("rooms", []):
            if room.get("area_id") == self.area_id:
                room = {k: v for k, v in room.items() if k != CONF_ANNOUNCE_OFF}
                if not on:
                    room[CONF_ANNOUNCE_OFF] = self._players()
            rooms.append(room)
        await _async_save(self.hass, rooms=rooms)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


# ── "Vakantie" for the whole house, on the General device ──────────────────


class VacationSwitch(GeneralEntity, RestoreEntity, SwitchEntity):
    """Vakantie: a state of the alarm. On while the alarm is on Armed
    Vacation (everyone further away than the alarm's distance limit), off
    when it leaves it. Switched by hand it sets the alarm: on → Armed
    Vacation; off → Disarmed (someone home) or Armed Away (nobody home).
    Without an alarm panel it is a plain switch, kept across restarts.
    Vakantie goes above Verlof: switching on, it switches Verlof off.
    hass.data "vacation" holds False, "home" (verlof) or "away" (vakantie)."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_translation_key = "vacation"
    _rc_id_name = "Vakantie"
    _attr_unique_id = f"{DOMAIN}_vacation"

    def __init__(self) -> None:
        self._unsub_alarm: CALLBACK_TYPE | None = None

    @property
    def is_on(self) -> bool:
        return rc_data(self.hass).get("vacation") == "away"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"roomcontrol_vacation": True, "vacation_kind": "away" if self.is_on else None}

    def _alarm_entity(self) -> str | None:
        return rc_data(self.hass).get("settings", {}).get(SETTING_ALARM_ENTITY) or None

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        rc_data(self.hass)["vacation_switch"] = self
        if last is not None and last.state == "on" and not self._alarm_entity():
            set_vacation_mode(self.hass, "away")
        self._watch_alarm()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._watch_alarm))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_VACATION, self.async_write_ha_state))
        from .vacuums import SIGNAL_VACUUM_ALARM  # noqa: PLC0415

        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_VACUUM_ALARM, self._apply_alarm_now))
        self.async_on_remove(self._stop_watching)
        self.async_on_remove(async_at_started(self.hass, self._apply_alarm_now))

    @callback
    def _stop_watching(self) -> None:
        if self._unsub_alarm:
            self._unsub_alarm()
            self._unsub_alarm = None

    @callback
    def _watch_alarm(self, *_: Any) -> None:
        self._stop_watching()
        if alarm := self._alarm_entity():
            self._unsub_alarm = async_track_state_change_event(self.hass, [alarm], self._on_alarm)
            if self.hass.is_running:
                self._apply_alarm_now()

    @callback
    def _apply_alarm_now(self, _hass: Any = None) -> None:
        """Follow the alarm's state now: Armed Vacation → on, else off."""
        alarm = self._alarm_entity()
        st = self.hass.states.get(alarm) if alarm else None
        if st is None or st.state in ALARM_TRANSITIONAL or st.state in ("unavailable", "unknown"):
            return  # not known yet: _on_alarm applies it when it is
        # The vacuum disarmed it for a run while nobody is home: the state it held counts.
        state = rc_data(self.hass).get("vacuum_alarm_hold") or st.state
        if (state == "armed_vacation") != self.is_on:
            set_vacation_mode(self.hass, "away" if state == "armed_vacation" else None)

    @callback
    def _on_alarm(self, event: Any) -> None:
        new = event.data.get("new_state")
        if new is None or new.state in ALARM_TRANSITIONAL:
            return
        self._apply_alarm_now()

    async def _set_alarm(self, on: bool) -> bool:
        """Set the alarm to match; False when there is no alarm (automation)."""
        auto = rc_data(self.hass).get("alarm")
        if not self._alarm_entity() or auto is None:
            return False
        if on:
            await auto.set_state("armed_vacation", "vacation_switch")
        else:
            await auto.set_state("disarmed" if auto.anyone_home() else "armed_away", "vacation_switch")
        return True

    async def async_turn_on(self, **kwargs: Any) -> None:
        set_vacation_mode(self.hass, "away")
        await self._set_alarm(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on:
            set_vacation_mode(self.hass, None)
            await self._set_alarm(False)


class LeaveSwitch(GeneralEntity, RestoreEntity, SwitchEntity):
    """Verlof (leave): days off at home. Switched by hand only; the alarm is
    not touched. Time slots, alarm clocks etc. set for Verlof count while it
    is on. Vakantie goes above it: when Vakantie comes on, Verlof goes off."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_translation_key = "leave"
    _rc_id_name = "Verlof"
    _attr_unique_id = f"{DOMAIN}_leave"

    @property
    def is_on(self) -> bool:
        return rc_data(self.hass).get("vacation") in ("home", True)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"roomcontrol_leave": True}

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        if last is not None and last.state == "on" and not rc_data(self.hass).get("vacation"):
            set_vacation_mode(self.hass, "home")
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_VACATION, self.async_write_ha_state))

    async def async_turn_on(self, **kwargs: Any) -> None:
        if rc_data(self.hass).get("vacation") == "away":
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="leave_during_vacation")
        set_vacation_mode(self.hass, "home")

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on:
            set_vacation_mode(self.hass, None)


@callback
def set_vacation_mode(hass: HomeAssistant, mode: str | None) -> None:
    """None (normal), "home" (verlof) or "away" (vakantie); tells everyone."""
    data = rc_data(hass)
    value = mode if mode in ("home", "away") else False
    if data.get("vacation") == value:
        return
    data["vacation"] = value
    async_dispatcher_send(hass, SIGNAL_VACATION)


class HolidayScheduleSwitch(GeneralEntity, RestoreEntity, SwitchEntity):
    """Feestdagschema: off = the heating skips the rule "holiday" (heating.py),
    for the house and for rooms with their own schedule. On by default.
    Attribute "nspanels": the panels (device ids) for the holiday question."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_translation_key = "holiday_schedule"
    _rc_id_name = "Feestdagschema"
    _attr_unique_id = f"{DOMAIN}_holiday_schedule"

    @property
    def is_on(self) -> bool:
        return rc_data(self.hass).get("holiday_schedule", True)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"nspanels": sorted(holiday_entries(self.hass))}

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        set_holiday_schedule(self.hass, last is None or last.state != "off")
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_HOLIDAY_SCHEDULE, self.async_write_ha_state))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self.async_write_ha_state))
        self.async_on_remove(self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry))

    @callback
    def _on_registry(self, event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """A panel came or went."""
        entry = er.async_get(self.hass).async_get(event.data["entity_id"])
        if entry is None or entry.platform == PANEL_PLATFORM:  # None: removed
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        rc_data(self.hass)["holiday_question"].answer(True)  # also the answer on the days it is asked

    async def async_turn_off(self, **kwargs: Any) -> None:
        rc_data(self.hass)["holiday_question"].answer(False)


# ── "Later thuis" (home later) per person, on the General device ─────────────


def _late_unique_id(person: str) -> str:
    return f"{DOMAIN}_late_home_{person.replace('.', '_')}"


def late_home_active(hass: HomeAssistant) -> set[str]:
    """Persons whose "Later thuis" switch is on."""
    return set(rc_data(hass).setdefault("late_home_active", set()))


class LateHomeSwitch(GeneralEntity, RestoreEntity, SwitchEntity):
    """Someone comes home later: rooms set for it keep their bundles on.

    Can be switched on and off at any time, also while the person is home;
    goes off by itself when they come home (from away to home)."""

    _attr_device_class = SwitchDeviceClass.SWITCH


    def __init__(self, person: str) -> None:
        self.person = person
        self._attr_unique_id = _late_unique_id(person)
        self._unsub: CALLBACK_TYPE | None = None

    _attr_translation_key = "late_home"

    @property
    def _rc_id_name(self) -> str:  # for the entity ID (entity_ids.py)
        return f"Later thuis {self._placeholders()['person']}"

    def _placeholders(self) -> dict[str, str]:
        st = self.hass.states.get(self.person) if self.hass else None
        return {"person": (st.attributes.get("friendly_name") if st else None) or self.person.split(".", 1)[-1]}

    def _active(self) -> set[str]:
        return rc_data(self.hass).setdefault("late_home_active", set())

    @property
    def is_on(self) -> bool:
        return self.person in self._active()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        st = self.hass.states.get(self.person)
        return {"person": self.person, "person_home": bool(st and st.state == "home")}

    def _home(self) -> bool:
        st = self.hass.states.get(self.person)
        return st is not None and st.state == "home"

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        # On before the restart: on again, unless the person came home in between.
        if last is not None and last.state == "on" and not (self._home() and not last.attributes.get("person_home")):
            self._active().add(self.person)
            async_dispatcher_send(self.hass, SIGNAL_LATE_HOME)  # rooms pick it up after a restart
        self._unsub = async_track_state_change_event(self.hass, [self.person], self._on_person)
        self.async_on_remove(self._unsub)

    @callback
    def _on_person(self, event: Any) -> None:
        old = event.data.get("old_state")
        came_home = self._home() and (old is None or old.state != "home")
        if came_home and self.person in self._active():
            # Home now: the switch goes off and the held rooms may go off.
            # A moment later, so the alarm's "someone comes home" (which may
            # keep the lamps on a while longer) is seen first: no flicker.
            self.hass.loop.call_soon(self._set, False)
        else:
            self.async_write_ha_state()

    @callback
    def _set(self, on: bool) -> None:
        active = self._active()
        if on:
            active.add(self.person)
        else:
            active.discard(self.person)
        self.async_write_ha_state()
        async_dispatcher_send(self.hass, SIGNAL_LATE_HOME)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._set(False)


# option key → (name suffix, icon, default)
LOCK_OPTIONS = {
    "away_lock": ("op slot als niemand thuis", False),
    "slots_enabled": ("sluittijden", True),
}


def _lock_unique_id(area_id: str, entity_id: str, option: str) -> str:
    return f"{DOMAIN}_{area_id}_lock_{entity_id.partition('.')[2]}_{option}"


class LockOptionSwitch(RoomEntity, SwitchEntity):
    """One option of a lock: lock when nobody is home / its lock times."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    _attr_entity_category = EntityCategory.CONFIG  # "Configuratie" on the device page

    def __init__(self, area_id: str, target: str, option: str) -> None:
        self.area_id = area_id
        self.target = target
        self.option = option
        self._attr_unique_id = _lock_unique_id(area_id, target, option)

    def _manager(self) -> Any:
        return rc_data(self.hass).get("locks")

    def _lock(self) -> dict[str, Any]:
        manager = self._manager()
        found = manager.find(self.area_id, self.target) if manager else None
        return found[1] if found else {}

    @property
    def translation_key(self) -> str:
        return f"lock_{self.option}"

    @property
    def _rc_id_name(self) -> str:  # for the entity ID (entity_ids.py)
        return f"{self._placeholders()['lock']} – {LOCK_OPTIONS[self.option][0]}"

    def _placeholders(self) -> dict[str, str]:
        state = self.hass.states.get(self.target) if self.hass else None
        return {"lock": (state.attributes.get("friendly_name") if state else None) or self.target}

    @property
    def is_on(self) -> bool:
        return bool(self._lock().get(self.option, LOCK_OPTIONS[self.option][1]))

    @property
    def available(self) -> bool:
        """Unavailable while its lock is."""
        return any_available([self.hass.states.get(self.target)])

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self.async_write_ha_state))
        self.async_on_remove(async_track_state_change_event(self.hass, [self.target], self._lock_changed))

    @callback
    def _lock_changed(self, _event: Any) -> None:
        self.async_write_ha_state()

    async def _set(self, value: bool) -> None:
        if manager := self._manager():
            await manager.set_option(self.area_id, self.target, {self.option: value})

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
