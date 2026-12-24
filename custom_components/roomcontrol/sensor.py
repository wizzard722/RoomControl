"""Sensor platform: per room with curtains, the curtain state RoomControl knows;
on the General device "Auto laden", the car's charging power (energy.py); and
per air conditioner and car charger without a meter a device of its own with
"Vermogen" (W) and "Energie" (kWh), RoomControl's estimate (est_meters.py).

It hangs on the room's device (Sensors) and shows open, closed or partly
open from what RoomControl remembers (see covers_known), not from the
curtain's own, often wrong, state.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.util import dt as dt_util

from .data import RoomControlConfigEntry, rc_data
from .clocks import SIGNAL_CLOCKS_UPDATED
from .departure import departure_entities, departure_items
from .entity import GeneralEntity, RoomControlEntity, RoomEntity, any_available, keep_room_entities
from .const import CONF_COVERS, DOMAIN, SIGNAL_CONFIG_UPDATED, SIGNAL_ROOM_LIGHT
from .energy import SIGNAL_ENERGY
from .covers_known import CLOSED, OPEN, PARTLY, SIGNAL_COVERS_KNOWN, known_covers
from .entity_ids import with_roomcontrol_ids
from .est_meters import METER_PREFIX, estimated_meters, is_meter_identifier, meter_watts
from .rooms import managed_areas, stored_room


def _unique_id(area_id: str) -> str:
    return f"{DOMAIN}_{area_id}_covers_state"


# No polling; every action goes through another integration, which limits
# its own calls. 0 = no limit on parallel updates for this platform.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RoomControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One "Curtains status" sensor per room with curtains."""
    async_add_entities = with_roomcontrol_ids(hass, "sensor", async_add_entities)
    entities: dict[str, CoversStateSensor] = {}

    @callback
    def _sync(*_: Any) -> None:
        areas = managed_areas(hass)
        wanted = {
            r["area_id"] for r in rc_data(hass).get("rooms", [])
            if r.get("area_id") in areas and r.get(CONF_COVERS)
        }
        new = [CoversStateSensor(a) for a in wanted - entities.keys()]
        for entity in new:
            entities[entity.area_id] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for area_id in list(entities.keys() - wanted):
            del entities[area_id]
            if entity_id := ent_reg.async_get_entity_id("sensor", DOMAIN, _unique_id(area_id)):
                ent_reg.async_remove(entity_id)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync))

    # "Energie" per room (kWh, energy_meter.py): while energy management is on
    # and phase sensors are set; for Home Assistant's Energy dashboard.
    # With it, on the General device, "Energie nu": the whole house (W).
    energy_entities: dict[str, RoomEnergySensor] = {}
    energy_now: list[EnergyNowSensor] = []

    @callback
    def _sync_energy(*_: Any) -> None:
        from .const import energy_enabled  # noqa: PLC0415

        energy = rc_data(hass).get("settings", {}).get("energy") or {}
        on = energy_enabled(hass) and bool(energy.get("phase_sensors"))
        areas = managed_areas(hass)
        wanted = {r["area_id"] for r in rc_data(hass).get("rooms", []) if r.get("area_id") in areas} if on else set()
        if on and not energy_now:
            energy_now.append(EnergyNowSensor())
            async_add_entities(energy_now)
        elif not on and energy_now:
            energy_now.clear()
            if entity_id := er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_energy_now"):
                er.async_get(hass).async_remove(entity_id)
        new = [RoomEnergySensor(a) for a in wanted - energy_entities.keys()]
        for entity in new:
            energy_entities[entity.area_id] = entity
        if new:
            async_add_entities(new)
        ent_reg = er.async_get(hass)
        for area_id in list(energy_entities.keys() - wanted):
            del energy_entities[area_id]
            if entity_id := ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{area_id}_energy"):
                ent_reg.async_remove(entity_id)

    _sync_energy()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_energy))
    # "Auto laden" on the General device: is the car charging, and how fast.
    async_add_entities([EvChargingSensor(), DepartureSensor()])
    keep_room_entities(hass, entry, "sensor", async_add_entities, UpcomingSensor)

    # An estimated meter (W + kWh) per air conditioner and car charger without a meter.
    meters: dict[str, list[_EstimatedMeter]] = {}

    @callback
    def _sync_meters(*_: Any) -> None:
        wanted = {m["key"]: m for m in estimated_meters(hass)}
        new: list[_EstimatedMeter] = []
        for key in wanted.keys() - meters.keys():
            meters[key] = [EstimatedPowerSensor(wanted[key]), EstimatedEnergySensor(wanted[key])]
            new += meters[key]
        for key, ents in meters.items():
            if key in wanted:
                for ent in ents:
                    ent.update_meter(wanted[key])
        if new:
            async_add_entities(new)
        ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
        for key in list(meters.keys() - wanted.keys()):
            for ent in meters.pop(key):
                if entity_id := ent_reg.async_get_entity_id("sensor", DOMAIN, ent.unique_id or ""):
                    ent_reg.async_remove(entity_id)
        # Devices of meters no longer wanted (also from before a restart) leave.
        for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            ids = [i[1] for i in device.identifiers if i[0] == DOMAIN]
            keys = [i[len(METER_PREFIX):] for i in ids if is_meter_identifier(i)]
            if keys and not any(k in wanted for k in keys):
                for e in er.async_entries_for_device(ent_reg, device.id, include_disabled_entities=True):
                    ent_reg.async_remove(e.entity_id)
                if dev_reg.async_get(device.id) is not None:  # not gone with its last entity
                    dev_reg.async_update_device(device.id, remove_config_entry_id=entry.entry_id)

    _sync_meters()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_UPDATED, _sync_meters))
    # A climate that gets a power sensor of its own, or is renamed: checked again.
    entry.async_on_unload(hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, _sync_meters))


class CoversStateSensor(RoomEntity, SensorEntity):
    """Open / closed / partly open: the room's curtains as RoomControl knows them."""

    _attr_translation_key = "covers_state"
    _rc_id_name = "Gordijnen status"  # for the entity ID (entity_ids.py)
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [OPEN, CLOSED, PARTLY]

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._attr_unique_id = _unique_id(area_id)
        self._members: list[str] = []
        self._unsub: CALLBACK_TYPE | None = None


    @callback
    def _refresh(self, *_: Any) -> None:
        room = stored_room(self.hass, self.area_id) or {}
        members = [c for c in room.get(CONF_COVERS, []) or [] if c]
        if members != self._members:
            if self._unsub:
                self._unsub()
            self._members = members
            # Curtains that were never commanded follow the device until then.
            self._unsub = async_track_state_change_event(self.hass, members, self._refresh) if members else None
        known = known_covers(self.hass, self._members)
        self._attr_available = any_available(self.hass.states.get(c) for c in self._members)
        self._attr_native_value = known["state"] if known else None
        self._attr_extra_state_attributes = {
            "position": known["position"] if known else None,
            "roomcontrol_area": self.area_id,
            "roomcontrol_covers": known["covers"] if known else {},
        }
        if self.entity_id:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._refresh()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._refresh))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_COVERS_KNOWN, self._refresh))

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None


class RoomEnergySensor(RoomEntity, SensorEntity):
    """The room's energy use (kWh, ever increasing), added up by RoomControl
    from the power of its light bundles, switches and meters."""

    _attr_translation_key = "room_energy"
    _rc_id_name = "Energie"  # for the entity ID (entity_ids.py)
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._attr_unique_id = f"{DOMAIN}_{area_id}_energy"

    async def async_added_to_hass(self) -> None:
        from .energy_meter import SIGNAL_METER  # noqa: PLC0415

        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_METER, self._refresh))
        self._refresh()

    @callback
    def _refresh(self, *_: Any) -> None:
        meter = rc_data(self.hass).get("meter")
        value = (getattr(meter, "totals", {}) or {}).get(self.area_id) if meter is not None else None
        new = None if value is None else round(value, 3)
        if new != self._attr_native_value or not self.entity_id:
            self._attr_native_value = new if new is not None else 0.0
            if self.entity_id:
                self.async_write_ha_state()


class EvChargingSensor(GeneralEntity, SensorEntity):
    """The car's charging power (kW, 0 when not charging) on the General
    device, with the charging details as attributes (see energy.py)."""

    _attr_translation_key = "ev_charging"  # "Auto laden" / "Car charging", after HA's language
    _rc_id_name = "Auto laden"  # for the entity ID (entity_ids.py)
    _attr_unique_id = f"{DOMAIN}_ev_charging"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_suggested_display_precision = 2

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_ENERGY, self._refresh))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._refresh))
        self._refresh()

    def _status(self) -> dict[str, Any]:
        energy = rc_data(self.hass).get("energy")
        return energy.status() if energy is not None else {}

    @callback
    def _refresh(self, *_: Any) -> None:
        status = self._status()
        car = status.get("car") or None
        self._attr_available = car is not None
        self._attr_native_value = (car.get("kw") or 0.0) if car else None
        if not car:
            self._attr_extra_state_attributes = {}
        else:
            price = status.get("price") or {}
            best = price.get("cheapest") or {}
            hist = status.get("history") or {}
            today, month, year = hist.get("today") or {}, hist.get("month") or {}, hist.get("days365") or {}
            last = next((r for r in hist.get("sessions") or [] if not r.get("running")), None) or {}
            room = car.get("room")
            from homeassistant.helpers import area_registry as ar  # noqa: PLC0415

            area = ar.async_get(self.hass).async_get_area(room) if room else None
            self._attr_extra_state_attributes = {
                # The car now
                "charging": bool(car.get("charging")),
                "car": car.get("name") or None,
                "battery_level": car.get("soc"),
                "battery_level_estimate": car.get("soc_est"),
                "battery_level_at": car.get("soc_at"),
                "battery_kwh": car.get("kwh"),
                "battery_size_kwh": car.get("battery_kwh"),
                "plugged_in": car.get("plugged"),
                "full_at": car.get("full_at"),
                # This charging session
                "charging_since": car.get("since"),
                "charged_kwh": car.get("charged_kwh") or 0.0,
                "solar_kwh": car.get("solar_kwh") or 0.0,
                "grid_kwh": car.get("grid_kwh") or 0.0,
                "cost": car.get("cost"),
                "price_kwh": car.get("price_kwh"),
                # How it is worked out
                "estimate_kw": car.get("estimate_kw"),
                "from_car": bool(car.get("from_sensor")),
                "phase_power_w": car.get("phase_watts"),
                "room": area.name if area else room,
                "phase": car.get("phase"),
                # Energy price and the cheapest time to charge
                "price_now": price.get("now"),
                "needed_kwh": price.get("kwh"),
                "needed_hours": price.get("hours"),
                "cheapest_start": best.get("start"),
                "cheapest_end": best.get("end"),
                "cheapest_price": best.get("avg"),
                "cheapest_cost": best.get("cost"),
                "cheapest_sun_pct": best.get("sun_pct"),
                "ready_by": price.get("ready_by"),
                # Charged
                "today_kwh": today.get("kwh", 0.0),
                "today_cost": today.get("cost"),
                "month_sessions": month.get("count", 0),
                "month_kwh": month.get("kwh", 0.0),
                "month_solar_kwh": month.get("solar_kwh", 0.0),
                "month_grid_kwh": month.get("grid_kwh", 0.0),
                "month_cost": month.get("cost"),
                "month_saved": month.get("saved"),
                "year_kwh": year.get("kwh", 0.0),
                "year_cost": year.get("cost"),
                "year_saved": year.get("saved"),
                "last_session_end": last.get("end"),
                "last_session_kwh": last.get("kwh"),
                "last_session_cost": last.get("cost"),
            }
            # Leave out what does not apply (no such sensor or setting).
            self._attr_extra_state_attributes = {
                k: v for k, v in self._attr_extra_state_attributes.items() if v is not None
            }
        if self.hass is not None and self.entity_id:
            self.async_write_ha_state()


class EnergyNowSensor(GeneralEntity, SensorEntity):
    """What the house uses now (W), with the grid, sun, price and today."""

    _attr_translation_key = "energy_now"
    _rc_id_name = "Energie nu"  # for the entity ID (entity_ids.py)
    _attr_unique_id = f"{DOMAIN}_energy_now"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 0

    async def async_added_to_hass(self) -> None:
        from .energy_meter import SIGNAL_METER  # noqa: PLC0415

        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_METER, self._refresh))
        self._refresh()

    @callback
    def _refresh(self, *_: Any) -> None:
        meter = rc_data(self.hass).get("meter")
        now = meter.now() if meter is not None else {}
        self._attr_native_value = now.pop("house_w", None)
        self._attr_available = self._attr_native_value is not None
        self._attr_extra_state_attributes = now
        self.async_write_ha_state()


class DepartureSensor(GeneralEntity, SensorEntity):
    """How many things are still on or open in the house (departure.py)."""

    _attr_translation_key = "departure"
    _rc_id_name = "Vertrekcheck"  # for the entity ID (entity_ids.py)
    _attr_unique_id = f"{DOMAIN}_departure"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self) -> None:
        self._watching: set[str] = set()
        self._unsub: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._refresh))
        # A device that starts or ends a run has no state change of its own.
        self.async_on_remove(async_track_time_change(self.hass, self._refresh, second=0))
        self._refresh()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _refresh(self, *_: Any) -> None:
        watch = departure_entities(self.hass)
        if watch != self._watching:
            if self._unsub:
                self._unsub()
            self._watching = watch
            self._unsub = async_track_state_change_event(self.hass, watch, self._refresh) if watch else None
        items = departure_items(self.hass)
        self._attr_native_value = len(items)
        self._attr_extra_state_attributes = {"items": [
            {"kind": i["kind"], "entity_id": i["entity_id"], "name": i["name"],
             "state": st.state if (st := self.hass.states.get(i["entity_id"])) is not None else None}
            for i in items
        ]}
        self.async_write_ha_state()


class UpcomingSensor(RoomEntity, SensorEntity):
    """When RoomControl does something next in the room, and what comes after (panel "Straks")."""

    _attr_translation_key = "upcoming"
    _rc_id_name = "Straks"  # for the entity ID (entity_ids.py)
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, area_id: str) -> None:
        self.area_id = area_id
        self._attr_unique_id = f"{DOMAIN}_{area_id}_upcoming"
        self._watching: str | None = None
        self._unsub: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        for signal in (SIGNAL_CONFIG_UPDATED, SIGNAL_CLOCKS_UPDATED, SIGNAL_ROOM_LIGHT):
            self.async_on_remove(async_dispatcher_connect(self.hass, signal, self._refresh))
        # What was upcoming passes, and what is a day ahead comes into view.
        self.async_on_remove(async_track_time_change(self.hass, self._refresh, second=0))
        self._refresh()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _refresh(self, *_: Any) -> None:
        light = rc_data(self.hass).get("entities", {}).get(self.area_id)
        entity_id = getattr(light, "entity_id", None)
        if entity_id != self._watching:  # e.g. a grace period that starts
            if self._unsub:
                self._unsub()
            self._watching = entity_id
            self._unsub = async_track_state_change_event(self.hass, [entity_id], self._refresh) if entity_id else None
        items = light.upcoming() if light is not None else []
        self._attr_available = light is not None
        self._attr_native_value = dt_util.parse_datetime(items[0]["at"]) if items else None
        self._attr_extra_state_attributes = {"items": items}
        self.async_write_ha_state()


class _EstimatedMeter(RoomControlEntity, SensorEntity):
    """An air conditioner or the car charger without a meter: RoomControl's
    estimate, on a device of its own (est_meters.py)."""

    _kind = ""

    def __init__(self, meter: dict[str, Any]) -> None:
        self.key = meter["key"]
        self._meter = meter
        self._attr_unique_id = f"{DOMAIN}_meter_{self.key.replace(':', '_')}_{self._kind}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{METER_PREFIX}{self.key}")},
            name=meter["name"],
            manufacturer="RoomControl",
            model="Geschatte meter",
        )

    @callback
    def update_meter(self, meter: dict[str, Any]) -> None:
        """Name or area changed in the settings: follow (unless the user renamed
        the device or moved it to another area in Home Assistant)."""
        self._meter = meter
        if self.hass is not None and self.entity_id:
            self._device_follow()
            self._refresh()

    @callback
    def _device_follow(self) -> None:
        dev_reg = dr.async_get(self.hass)
        device = dev_reg.async_get_device(identifiers={(DOMAIN, f"{METER_PREFIX}{self.key}")})
        if device is None:
            return
        changes: dict[str, Any] = {}
        if device.name != self._meter["name"]:
            changes["name"] = self._meter["name"]
        if device.area_id is None and self._meter.get("area"):
            from homeassistant.helpers import area_registry as ar  # noqa: PLC0415

            if ar.async_get(self.hass).async_get_area(self._meter["area"]) is not None:
                changes["area_id"] = self._meter["area"]
        if changes:
            dev_reg.async_update_device(device.id, **changes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"estimated": True, "roomcontrol_kind": self._meter["kind"]}
        if self._meter.get("entity"):
            attrs["roomcontrol_entity"] = self._meter["entity"]
        return attrs

    async def async_added_to_hass(self) -> None:
        from .energy_meter import SIGNAL_METER  # noqa: PLC0415

        await super().async_added_to_hass()  # RestoreSensor: keeps the last value
        self._device_follow()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_ENERGY, self._refresh))
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_METER, self._refresh))
        self._refresh()

    @callback
    def _refresh(self, *_: Any) -> None:
        raise NotImplementedError


class EstimatedPowerSensor(_EstimatedMeter):
    """Power now (W): the air conditioner's share of its outdoor unit, or the car charging."""

    _kind = "power"
    _attr_translation_key = "estimated_power"
    _rc_id_name = "Vermogen"  # for the entity ID (entity_ids.py)
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 0

    @callback
    def _refresh(self, *_: Any) -> None:
        energy = rc_data(self.hass).get("energy")
        status = getattr(energy, "last_status", None) if energy is not None else None
        if not status:
            new: float | None = None  # no energy tick yet
        else:
            watts = meter_watts(self.hass, status)
            new = watts.get(self.key, 0.0)
        new = None if new is None else round(max(0.0, new), 1)
        changed = new != self._attr_native_value or self._attr_available != (new is not None)
        self._attr_native_value = new
        self._attr_available = new is not None
        if changed and self.entity_id:
            self.async_write_ha_state()


class EstimatedEnergySensor(_EstimatedMeter, RestoreSensor):
    """Energy (kWh, only goes up): the estimated power added up (energy_meter.py)."""

    _kind = "energy"
    _attr_translation_key = "estimated_energy"
    _rc_id_name = "Energie"  # for the entity ID (entity_ids.py)
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    def __init__(self, meter: dict[str, Any]) -> None:
        super().__init__(meter)
        self._restored: float | None = None
        self._handed = False  # the restored value was given to the energy meter

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_sensor_data()
        try:
            value = float(last.native_value) if last is not None and isinstance(last.native_value, (int, float, str)) else None
        except (TypeError, ValueError):
            value = None
        self._restored = value if value is not None and value >= 0 else None
        self._attr_native_value = self._restored
        await super().async_added_to_hass()

    @callback
    def _refresh(self, *_: Any) -> None:
        meter = rc_data(self.hass).get("meter")
        if meter is None or not hasattr(meter, "device_totals"):
            return  # not started yet: keep the restored value
        if not self._handed:
            self._handed = True
            if self._restored is not None:
                meter.restore_device_total(self.key, self._restored)
        total = meter.device_totals.get(self.key, 0.0)
        current = self._attr_native_value if isinstance(self._attr_native_value, (int, float)) else None
        new = round(max(total, current or 0.0), 3)
        if new != current or current is None:
            self._attr_native_value = new
            if self.entity_id:
                self.async_write_ha_state()
