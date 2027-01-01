"""RoomControl's runtime data: one typed object for the whole integration.

The rooms and settings are loaded in `async_setup` (the panel and its
WebSocket commands work at domain level) and kept under the typed key
`DATA_KEY` in `hass.data`. When the config entry is set up, the same object
becomes `entry.runtime_data` (typed `RoomControlConfigEntry`), and the
entry's controllers are stored in it; unloading the entry removes them
again. Code reads it through `rc_data(hass)` or `entry.runtime_data`.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, TypedDict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.helpers.entity import Entity

    from .alarm_auto import AlarmAutomation
    from .battery import HomeBattery
    from .clocks import ClockManager
    from .debug_log import DebugBuffer
    from .control import FullControl
    from .covers_known import CoverMemory
    from .departure import Departure
    from .unusual import Unusual
    from .device_learning import DeviceLearning
    from .device_watch import DeviceWatch
    from .doorbell import DoorbellManager
    from .energy import Energy
    from .energy_meter import EnergyMeter
    from .energy_rules import EnergyRules
    from .heating import Heating
    from .holiday_question import HolidayQuestion
    from .house_debug import HouseWatch
    from .lamp_sync import LampSync
    from .learn import LearnStore
    from .locks import LockManager
    from .memory import Memory
    from .nordpool_prices import NordPoolPrices
    from .offpay import OffPay
    from .planner import Planner
    from .washdata import WashData
    from .predict import Predictor
    from .room_switches import RoomSwitches
    from .screens import Screens
    from .smoke import SmokeManager
    from .tags import Tags
    from .vacuums import VacuumManager
    from .walk import Walk
    from .weekly import Weekly

FanKey = tuple[str, ...]


class RoomControlData(TypedDict, total=False):
    """Everything RoomControl keeps while it runs (not persisted as is)."""

    # Domain level (async_setup): the stored configuration.
    store: Store[dict[str, Any]]
    rooms: list[dict[str, Any]]
    settings: dict[str, Any]
    # Entry level (async_setup_entry … async_unload_entry).
    loaded: bool
    entities: dict[Any, Any]  # area id → the room's RoomControlLight
    memory: Memory
    clocks: ClockManager
    vacuums: VacuumManager
    locks: LockManager
    learn: LearnStore
    cover_memory: CoverMemory
    device_learning: DeviceLearning
    device_watch: DeviceWatch
    offpay: OffPay
    nordpool: NordPoolPrices
    full_control: FullControl
    smoke: SmokeManager
    doorbells: DoorbellManager
    alarm: AlarmAutomation
    lamp_sync: LampSync
    room_switches: RoomSwitches
    energy: Energy
    planner: Planner
    washdata: WashData
    energy_rules: EnergyRules
    meter: EnergyMeter
    predict: Predictor
    heating_ctl: Heating
    holiday_question: HolidayQuestion
    tags: Tags
    house_watch: HouseWatch
    departure: Departure
    unusual: Unusual
    walk: Walk
    screens: Screens
    weekly: Weekly
    battery: HomeBattery
    # Shared state between modules.
    vacation: bool | str  # False, "home" (Verlof) or "away" (Vakantie)
    holiday_schedule: bool  # the switch Feestdagschema: off = the heating skips the rule "holiday"
    vacuum_alarm_hold: str
    nordpool_cache: dict[str, dict[str, Any]]
    wanted: dict[str, dict[str, Any]]
    switch_why: dict[str, str]
    profile_operator: dict[str, tuple[str, datetime]]
    late_home_active: set[str]
    last_motion: tuple[str, datetime]
    fan_store: Store[dict[str, Any]]
    fan_restored: dict[FanKey, dict[str, Any]]
    fan_applied: dict[FanKey, int]
    fan_cmd_at: dict[FanKey, datetime]
    fan_reverts: dict[FanKey, list[datetime]]
    house_debug: DebugBuffer
    fan_activity: dict[FanKey, Any]
    arrive_active: set[str]
    vacation_switch: Any
    nspanel_timers: dict[str, CALLBACK_TYPE]
    entity_objects: dict[str, Entity]


DATA_KEY: HassKey[RoomControlData] = HassKey(DOMAIN)

type RoomControlConfigEntry = ConfigEntry[RoomControlData]


def rc_data(hass: HomeAssistant) -> RoomControlData:
    """RoomControl's runtime data (an empty one before setup)."""
    return hass.data.setdefault(DATA_KEY, RoomControlData())
