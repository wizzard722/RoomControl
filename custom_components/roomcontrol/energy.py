"""Power per room and a "dumb" EV charger: is the car charging?

General setting "energy":
{"phases": 1 | 3,
 "phase_sensors": {"L1": sensor, "L2": sensor, "L3": sensor},  # consumed power per phase (W or kW)
 "has_solar": bool, "has_battery": bool (ignored since 3.0.7: no home battery),
 "produced_sensors": {"L1": sensor, ...},  # with solar or battery: power returned per phase
 "solar_sensors": {"L1": sensor, ...},  # optional: solar output per phase
 (older: "solar_sensor" + "solar_phase": "all" | "L1" | "L2" | "L3")
 "battery_sensor": sensor (+ discharging, − charging), "battery_phase": "all" | "L1"…,  # optional
 "charger_room": area id, "charger_phase": "L1" | "L2" | "L3",
 "charge_from_kw": 1.2,          # above this the car counts as charging
 "charger_max_kw": 3.7,
 "car_name": "Audi A3", "battery_kwh": 8.8,
 "soc_sensor": sensor (%), "charging_sensor": entity, "plug_sensor": entity,  # optional
 "price_kwh": 0.25,              # fixed price per kWh (without a price sensor)
 "history_days": 730}            # how long charging sessions are kept (0: forever)

Charging sessions (Store "roomcontrol.ev_sessions"): [{"start", "end", "kwh"
(the charger's use, the estimate added up), "grid_kwh" / "solar_kwh" (the
part from the grid / from your own solar panels and home battery: while the
house as a whole returns power, the car runs on its own power; else the
grid part is at most what the house takes from the grid), "battery_kwh"
(into the battery: the rise of the battery level × its size, when known),
"cost" (€, the grid part at the price of each moment; own power is free;
older sessions: all kWh), "saved" (€, the sun part at the price of each
moment: what it would have cost from the grid, less what feeding it in would
have brought, see tariff.py), "soc_from", "soc_to"}].

Room options: "phase": "L1" | "L2" | "L3" (3 phases only) and
"power": {"bundle:<group id>" | "switch:<entity>": {"sensor": entity} | {"watts": n}};
a light bundle may instead have one sensor per lamp: {"sensors": {lamp: sensor}}.
Energy (kWh) sensors per lamp / switch: {"energy": {entity: sensor | "none"}}
(without a choice: the kWh sensor on the same device); kept for later use.

A light bundle counts its watts times the brightness of its lamps that are
on; a switch its watts when on; a power sensor counts as it is.
The house's use on a phase = consumed − returned (+ the solar panels' and the
home battery's output on that phase, when their sensors are set; "all"
spreads them evenly over the phases). The car ≈ the use on the charger's
phase − the rooms on that phase; with 3 phases also at most the whole house
(all phases) − all rooms, so a room without a phase of its own still counts.
A charging cable sensor that says "not connected" means: not charging.

After a start (Home Assistant restarted, or RoomControl reloaded) the
sensors are often unknown for a while. For STARTUP_HOLD after the start:
- a session that was running when RoomControl stopped is not ended while
  there is nothing to decide with (no phase reading and the car says
  nothing): it waits for the sensors (why "starting");
- the car's charging sensor, while unknown, counts with the last state it
  reported before the stop (kept in the Store as "car", when at most
  CAR_MEMORY_MAX old), so a car that charges is seen again at once;
- each sensor that comes back (from unknown / unavailable) starts a check
  right away instead of at the next 30-second tick.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.const import STATE_ON
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .data import rc_data
from .const import CONF_GROUPS, DOMAIN
from .ev import EvNotifier, price_status
from .rooms import managed_areas

SETTING_ENERGY = "energy"
SIGNAL_ENERGY = "roomcontrol_energy"  # sent after each check (every 30 s)
PHASES = ("L1", "L2", "L3")
SUN_MISSING_MIN = 30  # minutes without a solar forecast before the panel says so
CHARGE_EFFICIENCY = 0.9  # of the power drawn, this much ends up in the battery
SOC_BRIDGE_MAX = 10.0  # percent points: a car reading further below the estimate wins
_LOGGER = logging.getLogger(__name__)
CHARGING_STATES = {"charging", "on", "true", "laden", "bezig met laden"}


def _cfg(hass: HomeAssistant) -> dict[str, Any]:
    return rc_data(hass).get("settings", {}).get(SETTING_ENERGY) or {}


def _watts(hass: HomeAssistant, entity: str | None) -> float | None:
    """A power sensor in W (kW converted); None when unknown."""
    st = hass.states.get(entity) if entity else None
    if st is None:
        return None
    try:
        value = float(st.state)
    except (TypeError, ValueError):
        return None
    unit = str(st.attributes.get("unit_of_measurement") or "W").lower()
    return value * 1000 if unit == "kw" else value / 1000 if unit == "mw" else value


def _num(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@callback
def auto_sensor(hass: HomeAssistant, entity_id: str, unit: str = "w") -> str | None:
    """A sensor in this unit ("w": power, "kwh": energy) on the same device
    as this lamp or switch, if any."""
    ent_reg = er.async_get(hass)
    entry = ent_reg.async_get(entity_id)
    if entry is None or not entry.device_id:
        return None
    units = (unit,)  # W only (the user chose that), kWh only
    words = ("power", "vermogen", "verbruik") if unit == "w" else ("energy", "energie", "total", "totaal")
    found: list[tuple[tuple[int, int, int], str]] = []
    for other in er.async_entries_for_device(ent_reg, entry.device_id):
        if other.domain != "sensor" or other.disabled_by:
            continue
        st = hass.states.get(other.entity_id)
        have = str((st.attributes.get("unit_of_measurement") if st else None) or other.unit_of_measurement or "").lower()
        if have not in units:
            continue
        try:
            numeric = st is not None and float(st.state) == float(st.state)
        except (TypeError, ValueError):
            numeric = False
        name = f"{other.entity_id} {other.original_name or ''} {other.name or ''}".lower()
        # Best first: a value now, then the right kind, then a fitting name.
        rank = (0 if numeric else 1,
                0 if (st.attributes.get("device_class") if st else other.original_device_class) in ("power", "energy") else 1,
                0 if any(w in name for w in words) else 1)
        found.append((rank, other.entity_id))
    return sorted(found)[0][1] if found else None


@callback
def auto_power_sensor(hass: HomeAssistant, entity_id: str) -> str | None:
    """The power sensor (W) on the same device as this lamp or switch."""
    return auto_sensor(hass, entity_id, "w")


@callback
def energy_sensors(hass: HomeAssistant, conf: dict[str, Any], entities: list[str]) -> dict[str, str]:
    """The energy (kWh) sensor per lamp / switch: chosen ("energy": {entity:
    sensor | "none"}), else matched on the same device. Kept for features
    that count consumption over time."""
    chosen = conf.get("energy") or {}
    out: dict[str, str] = {}
    for entity in entities:
        pick = chosen.get(entity)
        if pick == "none":
            continue
        if pick or (pick := auto_sensor(hass, entity, "kwh")):
            out[entity] = pick
    return out


def _kwh(hass: HomeAssistant, entity: str | None) -> float | None:
    st = hass.states.get(entity) if entity else None
    try:
        value = float(st.state) if st is not None else None
    except (TypeError, ValueError):
        return None
    if value is None:
        return None
    unit = str(st.attributes.get("unit_of_measurement") or "kWh").lower() if st is not None else "kwh"
    return value / 1000 if unit == "wh" else value


@callback
def room_parts(hass: HomeAssistant, room: dict[str, Any]) -> list[dict[str, Any]]:
    """Power of each light bundle and switch of the room: [{key, name, watts, source}].

    A part without a choice of its own uses the power sensor on the same
    device as its lamp / switch (matched automatically). A chosen sensor
    wins; "none" means: no sensor for this lamp / switch."""
    from .room_switches import room_switches  # here: avoids an import cycle

    power = room.get("power") or {}
    out: list[dict[str, Any]] = []
    for index, group in enumerate(room.get(CONF_GROUPS, []) or []):
        key = f"bundle:{group.get('id') or index}"
        conf = power.get(key) or {}
        lamps = [e for e in group.get("lights", []) or [] if e]
        fixed = "watts" in conf and conf.get("mode") != "sensor"
        chosen = conf.get("sensors") or {}
        per_lamp: dict[str, str] = {}
        auto = False
        if not fixed and not conf.get("sensor"):
            for lamp in lamps:
                pick = chosen.get(lamp)
                if pick == "none":
                    continue
                if not pick and (pick := auto_power_sensor(hass, lamp)):
                    auto = True
                if pick:
                    per_lamp[lamp] = pick
        if per_lamp:
            # One power sensor per lamp of the bundle: their sum.
            values = [w for w in (_watts(hass, x) for x in per_lamp.values()) if w is not None]
            watts, source = (sum(values) if values else None), "sensor"
        elif conf.get("sensor") and not fixed:
            watts, source = _watts(hass, conf["sensor"]), "sensor"
        else:
            on = [s for s in (hass.states.get(e) for e in lamps) if s is not None and s.state == STATE_ON]
            level = (sum((s.attributes.get("brightness") or 255) for s in on) / (255 * len(on))) if on else 0
            watts, source = (_num(conf.get("watts"), 0) * level if on else 0.0), "watts"
        energy = energy_sensors(hass, conf, lamps)
        kwh = [v for v in (_kwh(hass, x) for x in energy.values()) if v is not None]
        out.append({"key": key, "kind": "bundle", "name": (group.get("name") or "").strip() or f"#{index + 1}",
                    "watts": watts, "source": source, "auto": auto, "sensors": per_lamp,
                    "energy": energy, "kwh": round(sum(kwh), 3) if kwh else None})
    for sw in room_switches(room):
        key = f"switch:{sw['entity_id']}"
        conf = power.get(key) or {}
        fixed = "watts" in conf and conf.get("mode") != "sensor"
        sensor = conf.get("sensor")
        auto = False
        if not fixed and not sensor:
            sensor = auto_power_sensor(hass, sw["entity_id"])
            auto = bool(sensor)
        if sensor and sensor != "none" and not fixed:
            watts, source = _watts(hass, sensor), "sensor"
        else:
            st = hass.states.get(sw["entity_id"])
            watts, source = (_num(conf.get("watts"), 0) if st is not None and st.state == STATE_ON else 0.0), "watts"
        st = hass.states.get(sw["entity_id"])
        energy = energy_sensors(hass, conf, [sw["entity_id"]])
        sw_kwh = _kwh(hass, energy.get(sw["entity_id"]))
        out.append({"key": key, "kind": "switch",
                    "name": (st.attributes.get("friendly_name") if st else None) or sw["entity_id"],
                    "watts": watts, "source": source, "auto": auto,
                    "sensor": sensor if sensor and sensor != "none" and not fixed else None,
                    "energy": energy, "kwh": None if sw_kwh is None else round(sw_kwh, 3)})
    out += room_meters(hass, room, out)
    return out


# Integrations of solar inverters and home batteries: their power sensors are
# production (or storage), never a room's use.
PRODUCER_PLATFORMS = {
    "enphase_envoy", "solaredge", "solaredge_local", "sma", "fronius", "growatt_server", "goodwe", "solax",
    "huawei_solar", "apsystems", "apsystems_ecu_r", "hoymiles_wifi", "opendtu", "solarman", "sunpower",
    "solis", "foxess", "sungrow", "powerwall", "sonnen", "victron", "omnik_inverter", "solarlog", "zeversolar",
}


def _sensor_ids(value: Any) -> set[str]:
    """Every "sensor.…" in a (nested) value."""
    if isinstance(value, str):
        return {value} if value.startswith("sensor.") else set()
    if isinstance(value, dict):
        return {x for v in value.values() for x in _sensor_ids(v)}
    if isinstance(value, list):
        return {x for v in value for x in _sensor_ids(v)}
    return set()


@callback
def not_room_meters(hass: HomeAssistant) -> tuple[set[str], set[str]]:
    """Sensors and devices that are never a room's meter: the house's own
    meters and producers. RoomControl's energy settings (phase, produced,
    solar and battery sensors), the grid, solar and battery sources of Home
    Assistant's Energy dashboard, the metered outdoor units of the air
    conditioners (they count in the rooms of their indoor units), the devices
    of all these and the devices behind them (e.g. the microinverters behind
    an Envoy), and devices of solar / battery integrations."""
    cfg = _cfg(hass)
    sensors = _sensor_ids([cfg.get(k) for k in ("phase_sensors", "produced_sensors", "solar_sensors", "solar_sensor", "battery_sensor")])
    heating = rc_data(hass).get("settings", {}).get("heating") or {}
    sensors |= _sensor_ids([u.get("sensor") for u in heating.get("outdoor") or [] if isinstance(u, dict) and u.get("mode") != "phase"])
    manager = hass.data.get("energy_manager")
    prefs = getattr(manager, "data", None) if manager is not None and not isinstance(manager, asyncio.Event) else None
    if isinstance(prefs, dict):
        sensors |= _sensor_ids([src for src in prefs.get("energy_sources") or []
                                if isinstance(src, dict) and src.get("type") in ("grid", "solar", "battery")])
    ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
    devices = {e.device_id for x in sensors if (e := ent_reg.async_get(x)) is not None and e.device_id}
    for entry in ent_reg.entities.values():
        if entry.platform in PRODUCER_PLATFORMS and entry.device_id:
            devices.add(entry.device_id)
    devices |= {d.id for d in dev_reg.devices.values() if d.via_device_id and d.via_device_id in devices}
    return sensors, devices


_MEASURE_WORDS = {
    "energie", "energy", "vermogen", "power", "verbruik", "consumption", "spanning", "voltage",
    "stroom", "current", "frequentie", "frequency", "totaal", "total", "huidig", "actueel",
    "w", "kw", "kwh", "a", "v", "hz",
}


def meter_name(names: list[str], device: str | None = None) -> str:
    """A name for a meter from its sensors' names: their common start, without
    measurement words ("Combi-oven energie" + "Combi-oven vermogen" →
    "Combi-oven"); else the device name; else the first sensor's name."""
    words = [str(n).split() for n in names if n]
    common: list[str] = []
    if words:
        for parts in zip(*words):
            if all(p.lower() == parts[0].lower() for p in parts):
                common.append(parts[0])
            else:
                break
    while common and common[-1].lower().strip(":-()") in _MEASURE_WORDS:
        common.pop()
    if not common and words:
        first = [w for w in words[0] if w.lower().strip(":-()") not in _MEASURE_WORDS]
        common = first if len(words) == 1 else []
    return " ".join(common) or device or (names[0] if names else "?")


@callback
def room_meters(hass: HomeAssistant, room: dict[str, Any], parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dummy switches: power (W) and energy (kWh) sensors in the room's area
    that belong to none of its lamps or switches, one per device (e.g. the
    meter of a washing machine). They count in the room's power. Never the
    house's own meters or producers (not_room_meters: solar inverters, a
    battery, the grid meter, a metered outdoor unit).
    Room option "power": {"meter:<device id or sensor>": {"hidden": true} |
    {"sensor": W sensor | "none", "energy_sensor": kWh sensor | "none",
    "name": a name of the user's own}}. Without a name of its own the meter is
    named after its sensors (meter_name).
    A meter can also be added by hand, any power sensor (in any area or none,
    e.g. an oven's meter without a switch): "meter:<sensor>": {"sensor":
    sensor, "added": true}; its device is then not found again automatically."""
    from .room_switches import room_switches  # here: avoids an import cycle

    area = room.get("area_id")
    if not area:
        return []
    ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
    taken_devices: set[str] = set()
    for entity in [e for g in room.get(CONF_GROUPS, []) or [] for e in g.get("lights", []) or []] + [
            sw["entity_id"] for sw in room_switches(room)]:
        entry = ent_reg.async_get(entity)
        if entry is not None and entry.device_id:
            taken_devices.add(entry.device_id)
    taken_sensors = {x for p in parts for x in [*(p.get("sensors") or {}).values(), *(p.get("energy") or {}).values()]}
    for conf in (room.get("power") or {}).values():
        taken_sensors |= {conf.get("sensor")} | set((conf.get("sensors") or {}).values()) | set((conf.get("energy") or {}).values())
    groups: dict[str, dict[str, Any]] = {}
    added = {
        key: conf for key, conf in (room.get("power") or {}).items()
        if key.startswith("meter:") and isinstance(conf, dict) and conf.get("added") and conf.get("sensor")
    }
    for key, conf in list(added.items()):
        entry = ent_reg.async_get(conf["sensor"])
        if entry is not None and entry.platform == DOMAIN:
            # RoomControl's own sensors (a room's energy, an estimated meter of
            # an air conditioner or the car) already count: never a meter as well.
            del added[key]
            continue
        device = dev_reg.async_get(entry.device_id) if entry is not None and entry.device_id else None
        if device is not None:
            taken_devices.add(device.id)  # its other sensors are not a meter of their own
        st = hass.states.get(conf["sensor"])
        kwh = [
            e.entity_id for e in ent_reg.entities.values()
            if device is not None and e.device_id == device.id and e.domain == "sensor"
            and str(((s := hass.states.get(e.entity_id)) and s.attributes.get("unit_of_measurement")) or e.unit_of_measurement or "").lower() == "kwh"
        ]
        groups[key] = {"w": [conf["sensor"]], "kwh": kwh, "added": True,
                       "names": [(st.attributes.get("friendly_name") if st else None) or conf["sensor"]],
                       "device": (device.name_by_user or device.name) if device else None}
    # Meters added by hand in another room count there, not here as well.
    elsewhere: set[str] = set()
    for other in rc_data(hass).get("rooms", []):
        if other.get("area_id") == area:
            continue
        for key, conf in (other.get("power") or {}).items():
            if key.startswith("meter:") and isinstance(conf, dict) and conf.get("added") and conf.get("sensor"):
                elsewhere.add(conf["sensor"])
                if (e := ent_reg.async_get(conf["sensor"])) is not None and e.device_id:
                    elsewhere.add(e.device_id)
    house_sensors, house_devices = not_room_meters(hass)
    for entry in ent_reg.entities.values():
        if entry.domain != "sensor" or entry.disabled_by or entry.platform == DOMAIN:
            continue
        if entry.entity_id in elsewhere or (entry.device_id and entry.device_id in elsewhere):
            continue
        if entry.entity_id in house_sensors or (entry.device_id and entry.device_id in house_devices):
            continue  # the house's own meters, solar, a battery, a metered outdoor unit: not a room's use
        device = dev_reg.async_get(entry.device_id) if entry.device_id else None
        if (entry.area_id or (device.area_id if device else None)) != area:
            continue
        if entry.device_id in taken_devices or entry.entity_id in taken_sensors:
            continue
        st = hass.states.get(entry.entity_id)
        unit = str((st.attributes.get("unit_of_measurement") if st else None) or entry.unit_of_measurement or "").lower()
        if unit not in ("w", "kw", "kwh"):
            continue
        key = f"meter:{entry.device_id or entry.entity_id}"
        if key in added:
            continue
        group = groups.setdefault(key, {"w": [], "kwh": [], "names": [],
                                        "device": (device.name_by_user or device.name) if device else None})
        group["kwh" if unit == "kwh" else "w"].append(entry.entity_id)
        group["names"].append((st.attributes.get("friendly_name") if st else None) or entry.original_name or entry.entity_id)
    power = room.get("power") or {}
    out = []
    for group in groups.values():
        group["name"] = meter_name(group["names"], group["device"])
    for key, group in sorted(groups.items(), key=lambda kv: str(kv[1]["name"]).lower()):
        conf = power.get(key) or {}
        w_sensor = conf.get("sensor") or (sorted(group["w"])[0] if group["w"] else None)
        e_sensor = conf.get("energy_sensor") or (sorted(group["kwh"])[0] if group["kwh"] else None)
        w_sensor = None if w_sensor == "none" else w_sensor
        e_sensor = None if e_sensor == "none" else e_sensor
        m_kwh = _kwh(hass, e_sensor)
        out.append({"key": key, "kind": "meter", "name": (conf.get("name") or "").strip() or group["name"],
                    "found_name": group["name"], "hidden": bool(conf.get("hidden")), "added": bool(group.get("added")),
                    # No power sensor (only kWh): unknown, it can't be subtracted.
                    "watts": None if conf.get("hidden") or not w_sensor else _watts(hass, w_sensor),
                    "no_power": not w_sensor,
                    "source": "sensor", "auto": not conf.get("sensor"), "sensor": w_sensor,
                    "energy_sensor": e_sensor, "kwh": None if m_kwh is None else round(m_kwh, 3),
                    "w_options": sorted(group["w"]), "kwh_options": sorted(group["kwh"])})
    return out


CHARGE_CONFIRM = timedelta(seconds=90)
STARTUP_HOLD = timedelta(minutes=30)  # after a start: wait for sensors that are not up yet
CAR_MEMORY_MAX = timedelta(hours=2)  # the car's last charging state counts this long after it was seen
_NO_STATE = (None, "unknown", "unavailable")


class Energy:
    """Keeps track of the car's charging: since when, how much and what it cost,
    and the past charging sessions."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._unsub: CALLBACK_TYPE | None = None
        self._above_since: datetime | None = None  # the estimate went over the limit
        self.charging_since: datetime | None = None
        self.charged_kwh = 0.0
        self.cost = 0.0
        self.grid_kwh = 0.0
        self.solar_kwh = 0.0
        self.saved = 0.0
        self.priced = False  # a price was known for (part of) this session
        self.soc_from: float | None = None
        self.soc_last: float | None = None
        # The car's battery level sensor (e.g. Audi Connect) updates only now
        # and then: what was charged since its last update, to estimate it.
        self.kwh_since_soc = 0.0
        self._soc_seen: tuple[str, str] | None = None
        self._soc_value: float | None = None  # the car's previous reading
        self._last: datetime | None = None
        self.sessions: list[dict[str, Any]] = []
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.ev_sessions")
        self.notifier = EvNotifier(hass)
        self.sun: list[dict[str, Any]] = []  # solar forecast periods (solar_forecast.py)
        self.sun_empty_since: datetime | None = None
        self.last_status: dict[str, Any] | None = None  # the status of the last tick (planner.py)
        self._sun_at: datetime | None = None
        self._sun_for: tuple[str, ...] = ()
        self._started = dt_util.utcnow()  # this start of RoomControl (STARTUP_HOLD)
        self._car_said: dict[str, Any] | None = None  # {"charging": bool, "at": iso}: the car's sensor, last known
        self._unsub_states: CALLBACK_TYPE | None = None
        self._unsub_started: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.sessions = [s for s in data.get("sessions", []) if isinstance(s, dict)]
        cur = data.get("current")
        if isinstance(cur, dict) and (since := dt_util.parse_datetime(cur.get("since") or "")):
            # Charging when Home Assistant stopped: carry on with that session.
            self.charging_since = since
            self.charged_kwh = float(cur.get("kwh") or 0)
            self.cost = float(cur.get("cost") or 0)
            self.grid_kwh = float(cur.get("grid_kwh") or 0)
            self.solar_kwh = float(cur.get("solar_kwh") or 0)
            self.saved = float(cur.get("saved") or 0)
            self.priced = bool(cur.get("priced"))
            self.soc_from = cur.get("soc_from")
        car = data.get("car")
        if isinstance(car, dict) and isinstance(car.get("charging"), bool) and dt_util.parse_datetime(car.get("at") or ""):
            self._car_said = {"charging": car["charging"], "at": car["at"]}
        self._started = dt_util.utcnow()
        self._prune()

    def _data(self) -> dict[str, Any]:
        cur = None
        if self.charging_since:
            cur = {"since": self.charging_since.isoformat(), "kwh": self.charged_kwh, "cost": self.cost,
                   "grid_kwh": self.grid_kwh, "solar_kwh": self.solar_kwh, "saved": self.saved,
                   "priced": self.priced, "soc_from": self.soc_from}
        return {"sessions": self.sessions, "current": cur, "car": self._car_said}

    def _keep(self) -> None:
        self._store.async_delay_save(self._data, 5)

    async def async_flush(self) -> None:
        """Write the Store now (RoomControl is unloaded / reloaded): the
        running session and the car's last state must be there for the next start."""
        await self._store.async_save(self._data())

    def starting(self, now: datetime | None = None) -> bool:
        """Within STARTUP_HOLD of this start."""
        return (now or dt_util.utcnow()) - self._started < STARTUP_HOLD

    def _car_charging(self, cfg: dict[str, Any], now: datetime) -> tuple[bool | None, bool]:
        """The car's charging sensor: (charging or None, from memory). While it
        is unknown just after a start, the state it last reported counts."""
        entity = cfg.get("charging_sensor")
        if not entity:
            return None, False
        st = self.hass.states.get(entity)
        if st is not None and st.state not in _NO_STATE:
            value = str(st.state).lower() in CHARGING_STATES
            if self._car_said is None or self._car_said.get("charging") != value:
                self._car_said = {"charging": value, "at": now.isoformat()}
                self._keep()
            elif now - (dt_util.parse_datetime(self._car_said.get("at") or "") or now) >= timedelta(minutes=10):
                self._car_said["at"] = now.isoformat()  # still the same: keep it fresh
                self._keep()
            return value, False
        said = self._car_said
        at = dt_util.parse_datetime((said or {}).get("at") or "")
        if said is not None and at is not None and self.starting(now) and now - at <= CAR_MEMORY_MAX:
            return bool(said.get("charging")), True
        return None, False

    def _prune(self) -> None:
        days = _num(_cfg(self.hass).get("history_days"), 730)
        if days > 0:
            since = (dt_util.utcnow() - timedelta(days=days)).isoformat()
            self.sessions = [s for s in self.sessions if (s.get("end") or "") >= since]

    def price_kwh(self) -> float | None:
        """The price per kWh now: the price sensor, else the fixed price."""
        from .tariff import buy_now  # noqa: PLC0415

        return buy_now(self.hass)

    @callback
    def start(self) -> None:
        self._started = dt_util.utcnow()
        self._unsub = async_track_time_interval(self.hass, self._tick, timedelta(seconds=30))
        # A first check as soon as Home Assistant runs (at once on a reload).
        self._unsub_started = async_at_started(self.hass, self._first_tick)
        cfg = _cfg(self.hass)
        watch = [e for e in [*(cfg.get("phase_sensors") or {}).values(), *(cfg.get("produced_sensors") or {}).values(),
                             cfg.get("charging_sensor"), cfg.get("plug_sensor"), cfg.get("soc_sensor")]
                 if isinstance(e, str) and e]
        if watch:
            self._unsub_states = async_track_state_change_event(self.hass, sorted(set(watch)), self._sensor_back)

    @callback
    def _first_tick(self, _hass: Any = None) -> None:
        self._unsub_started = None
        self._tick()

    @callback
    def _sensor_back(self, event: Any) -> None:
        """A sensor of the car check came up after a start: check now."""
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if not self.starting() or new is None or new.state in _NO_STATE:
            return
        if old is None or old.state in _NO_STATE:
            self._tick()

    @callback
    def stop(self) -> None:
        for name in ("_unsub", "_unsub_states", "_unsub_started"):
            if (unsub := getattr(self, name)) is not None:
                unsub()
                setattr(self, name, None)

    @callback
    def _end_session(self, now: datetime) -> None:
        if self.charging_since is None:
            return
        battery = _num(_cfg(self.hass).get("battery_kwh"), 8.8)
        added = None
        if self.soc_from is not None and self.soc_last is not None and self.soc_last >= self.soc_from:
            added = round((self.soc_last - self.soc_from) / 100 * battery, 2)
        from .house_debug import hlog  # noqa: PLC0415

        hlog(self.hass, "ev", "off", "ev_stopped", kwh=round(self.charged_kwh, 2),
             eur=round(self.cost, 2) if self.priced else None)
        if self.charged_kwh >= 0.05 or added:
            self.sessions.append({
                "start": self.charging_since.isoformat(), "end": now.isoformat(),
                "kwh": round(self.charged_kwh, 2), "battery_kwh": added,
                "cost": round(self.cost, 2) if self.priced else None,
                "grid_kwh": round(self.grid_kwh, 2), "solar_kwh": round(self.solar_kwh, 2),
                "saved": round(self.saved, 2) if self.priced else None,
                "soc_from": self.soc_from, "soc_to": self.soc_last,
            })
        self.charging_since, self._last = None, None
        self.charged_kwh, self.cost, self.priced = 0.0, 0.0, False
        self.grid_kwh = self.solar_kwh = self.saved = 0.0
        self.soc_from = None
        self._prune()
        self._keep()

    async def async_refresh_sun(self) -> None:
        from .solar_forecast import async_read, periods  # noqa: PLC0415

        ids = tuple(i for i in _cfg(self.hass).get("solar_forecast") or [] if isinstance(i, str))
        self._sun_for, self._sun_at = ids, dt_util.utcnow()
        had = bool(self.sun)
        self.sun = periods(await async_read(self.hass, list(ids))) if ids else []
        from .house_debug import hlog  # noqa: PLC0415

        if ids and not self.sun:
            if self.sun_empty_since is None:
                hlog(self.hass, "sun", "blocked", "sun_empty")
            self.sun_empty_since = self.sun_empty_since or dt_util.utcnow()
        else:
            if self.sun and (not had or self.sun_empty_since is not None):
                today = dt_util.as_local(dt_util.utcnow()).date()
                kwh = sum(p["kw"] * (p["end"] - p["start"]).total_seconds() / 3600 for p in self.sun
                          if isinstance(p.get("start"), datetime) and dt_util.as_local(p["start"]).date() == today)
                hlog(self.hass, "sun", "info", "sun_forecast", kwh=round(kwh, 1))
            self.sun_empty_since = None

    def sun_missing(self) -> bool:
        """A solar forecast is chosen but has given nothing for SUN_MISSING_MIN minutes."""
        since = self.sun_empty_since
        return since is not None and dt_util.utcnow() - since >= timedelta(minutes=SUN_MISSING_MIN)

    @callback
    def _tick(self, _now: Any = None) -> None:
        from .const import energy_enabled  # noqa: PLC0415

        if not energy_enabled(self.hass):
            return  # energy management switched off: nothing is measured or kept
        ids = tuple(i for i in _cfg(self.hass).get("solar_forecast") or [] if isinstance(i, str))
        # Every 15 minutes; while it gave nothing (e.g. just after a restart, before the
        # forecast integration is up) every minute.
        every = timedelta(minutes=1 if not self.sun else 15)
        if ids != self._sun_for or (ids and (self._sun_at is None or dt_util.utcnow() - self._sun_at >= every)):
            self._sun_for, self._sun_at = ids, dt_util.utcnow()
            self.hass.async_create_task(self.async_refresh_sun())
        cfg = _cfg(self.hass)
        new_reading = False
        if (st := self.hass.states.get(cfg.get("soc_sensor") or "")) is not None:
            seen = (st.state, st.last_updated.isoformat())
            if seen != self._soc_seen:
                self._soc_seen, new_reading = seen, True  # a new reading from the car
        status = self.status()
        self.last_status = status
        car = status.get("car") or {}
        now = dt_util.utcnow()
        soc = car.get("soc")
        if car.get("charging"):
            if self.charging_since is None:
                from .house_debug import hlog  # noqa: PLC0415

                hlog(self.hass, "ev", "on", "ev_charging", why=f"ev_{car.get('why') or status.get('why') or 'power'}",
                     names=[str(car["name"])] if car.get("name") else None, kw=car.get("kw"), soc=soc)
                self.charging_since, self.charged_kwh, self.cost, self.priced = now, 0.0, 0.0, False
                self.grid_kwh = self.solar_kwh = self.saved = 0.0
                self.soc_from = soc
            elif self._last is not None and car.get("kw"):
                hours = (now - self._last).total_seconds() / 3600
                kwh = car["kw"] * hours
                self.charged_kwh += kwh
                self.kwh_since_soc += kwh
                grid = self.grid_share(status, kwh, hours)
                self.grid_kwh += grid
                self.solar_kwh += kwh - grid
                if (price := self.price_kwh()) is not None:
                    from .tariff import sell_now  # noqa: PLC0415

                    self.cost += grid * price
                    # Own power: what it would have cost, less what feeding it in would have brought.
                    sell = sell_now(self.hass)
                    self.saved += (kwh - grid) * (price - (sell if sell is not None else 0.0))
                    self.priced = True
            if self.soc_from is None:
                self.soc_from = soc
            if soc is not None:
                self.soc_last = soc
            if car.get("why") != "starting":
                self._last = now  # waiting for the sensors: no kWh known, keep the last reading time
            self._keep()
        else:
            if soc is not None:
                self.soc_last = soc
            self._end_session(now)
        if new_reading:
            self._take_reading(cfg, soc)
        if car:
            # The charged kWh as it is now (the status was made before adding).
            car = {**car, "charged_kwh": round(self.charged_kwh, 1) if self.charging_since else car.get("charged_kwh"),
                   "cost": round(self.cost, 2) if self.charging_since and self.priced else car.get("cost")}
        self.notifier.update(_cfg(self.hass), car, status.get("price"))
        async_dispatcher_send(self.hass, SIGNAL_ENERGY)

    @staticmethod
    def grid_share(status: dict[str, Any], kwh: float, hours: float) -> float:
        """The part of these kWh that came from the grid: at most what the
        house as a whole takes from the grid (consumed − returned, over all
        phases) during that time."""
        detail = status.get("phase_detail") or {}
        used = [d.get("consumed") for d in detail.values()]
        if not used or any(u is None for u in used):
            return kwh
        back = [d.get("produced") for d in detail.values()]
        # "Consumed" may be a signed net sensor (negative while returning, e.g.
        # Enphase's "Net Power Consumption") with no separate "returned" sensor;
        # without solar the house's import always covers the car: all grid.
        net_kw = (sum(used) - sum(b or 0 for b in back)) / 1000  # the house's import from the grid now
        return float(min(kwh, max(0.0, net_kw) * hours))

    def _debug(self, cfg: dict[str, Any], phase: str, phase_w: Any, on_phase: list[tuple[str, float]],
               est_kw: Any, from_kw: float, car_says: Any, plugged: Any, soc: Any) -> dict[str, Any]:
        """Everything that goes into "is the car charging?", for the panel's debug view."""
        hass = self.hass

        def ent(entity: str | None) -> dict[str, Any] | None:
            if not entity:
                return None
            st = hass.states.get(entity)
            return {"entity": entity, "state": st.state if st else "missing",
                    "unit": st.attributes.get("unit_of_measurement") if st else None,
                    "name": st.attributes.get("friendly_name") if st else None,
                    "changed": st.last_changed.isoformat() if st else None}

        three = int(_num(cfg.get("phases"), 1)) == 3
        return {
            "phases": 3 if three else 1,
            "charger_phase": phase,
            "consumed": ent((cfg.get("phase_sensors") or {}).get(phase)),
            "returned": ent((cfg.get("produced_sensors") or {}).get(phase)),
            "solar": ent((cfg.get("solar_sensors") or {}).get(phase)) or ent(cfg.get("solar_sensor")),
            "battery": ent(cfg.get("battery_sensor")),
            "house_on_phase_w": phase_w,
            "rooms_on_phase": [{"area": a, "watts": w} for a, w in on_phase],
            "estimate_kw": est_kw,
            "charge_from_kw": from_kw,
            "charger_max_kw": _num(cfg.get("charger_max_kw"), 3.7),
            "car_charging_sensor": ent(cfg.get("charging_sensor")),
            "car_says_charging": car_says,
            "plug_sensor": ent(cfg.get("plug_sensor")),
            "plugged": plugged,
            "soc_sensor": ent(cfg.get("soc_sensor")),
            "soc": soc,
            "session_since": self.charging_since.isoformat() if self.charging_since else None,
            "session_kwh": round(self.charged_kwh, 3),
            "checked_at": dt_util.utcnow().isoformat(),
        }

    def _take_reading(self, cfg: dict[str, Any], soc: float | None) -> None:
        """The car sent a new battery level. A level at or above what RoomControl
        estimated counts as it is. One below it is mostly the car reporting late:
        the estimate then stays where it was (no jump back) and only the part the
        car has not reported yet stays estimated — unless they differ by more
        than SOC_BRIDGE_MAX, then the car is right."""
        battery = _num(cfg.get("battery_kwh"), 8.8)
        before = None
        if self._soc_value is not None and battery:
            before = min(100.0, self._soc_value + self.kwh_since_soc * CHARGE_EFFICIENCY / battery * 100)
        self._soc_value = soc
        if soc is None or before is None or soc >= before or before - soc > SOC_BRIDGE_MAX:
            self.kwh_since_soc = 0.0
        else:
            self.kwh_since_soc = (before - soc) / 100 * battery / CHARGE_EFFICIENCY

    def history(self) -> dict[str, Any]:
        """Totals for today (the running session included), this month, the
        last 30 and 365 days, and every session kept (the running one too),
        newest first, each with its average grid price."""
        now = dt_util.now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month = today.replace(day=1)
        running = None
        if self.charging_since is not None:
            running = {"start": self.charging_since.isoformat(), "end": dt_util.utcnow().isoformat(),
                       "kwh": round(self.charged_kwh, 2), "grid_kwh": round(self.grid_kwh, 2),
                       "solar_kwh": round(self.solar_kwh, 2), "battery_kwh": None,
                       "cost": round(self.cost, 2) if self.priced else None,
                       "saved": round(self.saved, 2) if self.priced else None, "running": True}

        def total(rows: list[dict[str, Any]]) -> dict[str, Any]:
            costs = [r["cost"] for r in rows if r.get("cost") is not None]
            return {"count": len(rows), "kwh": round(sum(r.get("kwh") or 0 for r in rows), 1),
                    "grid_kwh": round(sum(r.get("grid_kwh", r.get("kwh")) or 0 for r in rows), 1),
                    "solar_kwh": round(sum(r.get("solar_kwh") or 0 for r in rows), 1),
                    "battery_kwh": round(sum(r.get("battery_kwh") or 0 for r in rows), 1),
                    "cost": round(sum(costs), 2) if costs else None,
                    "saved": round(sum(r["saved"] for r in rows if r.get("saved") is not None), 2)
                    if any(r.get("saved") is not None for r in rows) else None}

        rows = self.sessions + ([running] if running else [])

        def after(when: datetime) -> list[dict[str, Any]]:
            return [r for r in rows if (t := dt_util.parse_datetime(r.get("end") or "")) and t >= when]

        def with_price(r: dict[str, Any]) -> dict[str, Any]:
            grid = r.get("grid_kwh", r.get("kwh")) or 0
            price = round(r["cost"] / grid, 3) if r.get("cost") is not None and grid > 0 else None
            return {**r, "price": price}

        year = after(now - timedelta(days=365))
        return {
            "today": total(after(today)), "month": total(after(month)),
            "days30": total(after(now - timedelta(days=30))), "days365": total(year),
            "all": total(self.sessions),
            "days": _num(_cfg(self.hass).get("history_days"), 730),
            # every session kept (the panel's week / month / year), newest first
            "sessions": [with_price(r) for r in reversed(rows)],
        }

    def status(self) -> dict[str, Any]:
        """For the panel: per room its power and phase; per phase its power; the
        car; the outdoor units of the air conditioners (heating.py), added to
        the rooms of their indoor units (part kind "ac")."""
        out = self._status()
        try:
            from .heating import device_room, outdoor_split  # noqa: PLC0415

            units = outdoor_split(self.hass, out)
        except Exception:  # noqa: BLE001 - never break the energy status
            _LOGGER.exception("Energy: outdoor units failed")
            units = []
        rooms = out.get("rooms") or {}
        for u in units:
            for climate, w in u["split"].items():
                area = device_room(self.hass, climate)
                if area not in rooms:
                    continue
                st = self.hass.states.get(climate)
                rooms[area]["parts"].append({"key": f"ac:{climate}", "kind": "ac", "name": (st.attributes.get("friendly_name") if st else None) or climate,
                                             "watts": w, "source": "estimate" if u["mode"] == "phase" else "sensor", "unit": u["name"]})
                rooms[area]["watts"] = round(rooms[area]["watts"] + w, 1)
        out["outdoor"] = units
        return out

    def _status(self) -> dict[str, Any]:
        hass = self.hass
        cfg = _cfg(hass)
        three = int(_num(cfg.get("phases"), 1)) == 3
        managed = managed_areas(hass)
        stored = {r.get("area_id"): r for r in rc_data(hass).get("rooms", []) if r.get("area_id")}
        # A room with an air conditioner counts as well, also when RoomControl
        # manages nothing else in it (no lamps, sensors or switches): else the
        # air conditioner's power would be lost (heating.ac_areas).
        from .heating import ac_areas  # noqa: PLC0415

        extra: list[str] = []
        if more := ac_areas(hass) - managed:
            existing = {a.id for a in ar.async_get(hass).async_list_areas()}
            extra = sorted(a for a in more if a in existing and not (stored.get(a) or {}).get("hidden"))
        rooms: dict[str, Any] = {}
        for room in [*rc_data(hass).get("rooms", []), *({"area_id": a} for a in extra if a not in stored)]:
            area = room.get("area_id")
            if area not in managed and area not in extra:
                continue
            parts = room_parts(hass, room)
            rooms[area] = {
                "phase": (room.get("phase") if three else "L1") or None,
                "watts": round(sum(p["watts"] or 0 for p in parts), 1),
                "parts": [{**p, "watts": None if p["watts"] is None else round(p["watts"], 1)} for p in parts],
            }
        sensors = cfg.get("phase_sensors") or {}
        produced = cfg.get("produced_sensors") or {}
        names = PHASES if three else ("L1",)
        gen = bool(cfg.get("has_solar"))  # a home battery is no longer part of RoomControl

        def share(sensor_key: str, phase_key: str, on: bool) -> dict[str, float]:
            """A solar / battery output spread over the phases it is on."""
            w = _watts(hass, cfg.get(sensor_key)) if on else None
            if w is None:
                return {}
            where = cfg.get(phase_key) or "all"
            if not three:
                return {"L1": w}
            return {p: w / 3 for p in names} if where == "all" else {where: w}

        per_phase_solar = {p: x for p, x in (cfg.get("solar_sensors") or {}).items() if x and p in names}
        if cfg.get("has_solar") and per_phase_solar:
            solar = {p: w for p, x in per_phase_solar.items() if (w := _watts(hass, x)) is not None}
        else:
            solar = share("solar_sensor", "solar_phase", bool(cfg.get("has_solar")))
        battery = share("battery_sensor", "battery_phase", False)
        detail: dict[str, Any] = {}
        phases: dict[str, float | None] = {}
        for p in names:
            if not sensors.get(p):
                continue
            used = _watts(hass, sensors.get(p))
            back = _watts(hass, produced.get(p)) if gen and produced.get(p) else None
            if used is None:
                phases[p] = None
            else:
                phases[p] = round(used - (back or 0) + solar.get(p, 0) + battery.get(p, 0), 1)
            detail[p] = {"consumed": used, "produced": back,
                         "solar": round(solar[p], 1) if p in solar else None,
                         "battery": round(battery[p], 1) if p in battery else None}
        out: dict[str, Any] = {"configured": bool(phases), "three": three, "phases": phases,
                               "phase_detail": detail, "rooms": rooms}
        from .tariff import status as tariff_status  # noqa: PLC0415

        out["tariff"] = tariff_status(hass)  # the energy contract: prices now and their source
        charger_phase = (cfg.get("charger_phase") or "L1") if three else "L1"
        if not cfg.get("charger_room") and not cfg.get("soc_sensor"):
            if cfg.get("price_sensor"):
                out["price"] = price_status(hass, cfg, {"battery_kwh": _num(cfg.get("battery_kwh"), 8.8)}, self.sun)
            return out
        phase_w = phases.get(charger_phase)
        on_phase = [(a, r["watts"]) for a, r in rooms.items() if r["phase"] == charger_phase]
        from .heating import metered_outdoor  # noqa: PLC0415

        metered = metered_outdoor(hass, three)  # air conditioners' outdoor units with a meter
        est_phase = None if phase_w is None else max(0.0, (phase_w - sum(w for _, w in on_phase) - metered.get(charger_phase, 0.0)) / 1000)
        # The whole house − every room: catches a room whose phase is not set
        # (it is then not on the charger's phase list). The lower one counts.
        no_phase = [(a, r["watts"]) for a, r in rooms.items() if three and not r["phase"] and r["watts"]]
        house_w = sum(v for v in phases.values() if v is not None) if phases and all(v is not None for v in phases.values()) else None
        rooms_w = sum(r["watts"] for r in rooms.values())
        est_total = None if house_w is None or not three else max(0.0, (house_w - rooms_w - sum(metered.values())) / 1000)
        est_kw = est_phase if est_total is None or est_phase is None else min(est_phase, est_total)
        soc = None
        if (st := hass.states.get(cfg.get("soc_sensor") or "")) is not None:
            try:
                soc = float(st.state)
            except (TypeError, ValueError):
                soc = None
        now = dt_util.utcnow()
        charging_state, remembered = self._car_charging(cfg, now)
        plugged = None
        if (st := hass.states.get(cfg.get("plug_sensor") or "")) is not None and st.state not in ("unknown", "unavailable"):
            plugged = str(st.state).lower() in ("on", "connected", "plugged", "true", "locked")
        from_kw = _num(cfg.get("charge_from_kw"), 1.2)
        # The power drawn decides (the car's own sensor, e.g. Audi Connect, is
        # often minutes late): above the limit the car is charging. The car's
        # sensor can only add to that (it says charging while the estimate is low).
        above = est_kw is not None and est_kw >= from_kw
        self._above_since = (self._above_since or now) if above else None
        # A short peak (an oven or kettle heating up, a meter that reports a
        # little later than the phase sensor) is not the car: the estimate has
        # to stay over the limit for CHARGE_CONFIRM before a session starts.
        by_power = above and (self.charging_since is not None or (self._above_since is not None and now - self._above_since >= CHARGE_CONFIRM))
        charging = by_power or charging_state is True
        why = ("power" if by_power else "car") if charging else (
            "no_phase_sensor" if phase_w is None else "confirming" if above else "below_limit")
        if charging and plugged is False and charging_state is not True:
            # The charging cable is not connected: something else draws the power.
            charging, why = False, "unplugged"
        if charging and why == "car" and remembered:
            why = "car_before_start"
        # Just after a start, with no phase reading and nothing from the car:
        # a session that ran before the stop waits for the sensors.
        held = (not charging and self.charging_since is not None and phase_w is None
                and charging_state is None and plugged is not False and self.starting(now))
        if held:
            charging, why = True, "starting"
        car_kwh = _num(cfg.get("battery_kwh"), 8.8)
        # Charging: the estimate when it is plausible, else the charger's maximum.
        kw = (est_kw if est_kw is not None and est_kw >= from_kw else _num(cfg.get("charger_max_kw"), 3.7)) if charging and not held else 0.0
        # The battery level now: the car's last reading plus what went in since
        # (charging losses of about 10% left out).
        soc_est = None
        if soc is not None:
            soc_est = round(min(100.0, soc + self.kwh_since_soc * CHARGE_EFFICIENCY / car_kwh * 100), 1) if car_kwh else soc
        soc_at = st.last_updated.isoformat() if (st := hass.states.get(cfg.get("soc_sensor") or "")) is not None else None
        full_at = None
        if charging and soc_est is not None and kw:
            hours = max(0.0, (100 - soc_est) / 100 * car_kwh / kw)
            full_at = (dt_util.now() + timedelta(hours=hours)).isoformat()
        out["car"] = {
            "name": (cfg.get("car_name") or "").strip(),
            "room": cfg.get("charger_room"), "phase": charger_phase,
            "charging": bool(charging), "kw": round(kw, 2) if kw else 0.0,
            "estimate_kw": None if est_kw is None else round(est_kw, 2),
            "from_sensor": charging_state is not None,
            "soc": soc, "battery_kwh": car_kwh, "soc_est": soc_est, "soc_at": soc_at,
            "kwh_since_soc": round(self.kwh_since_soc, 2),
            "kwh": None if soc_est is None else round(soc_est / 100 * car_kwh, 1),
            "plugged": plugged, "full_at": full_at,
            "since": self.charging_since.isoformat() if self.charging_since else None,
            "charged_kwh": round(self.charged_kwh, 1) if self.charging_since else None,
            "cost": round(self.cost, 2) if self.charging_since and self.priced else None,
            "grid_kwh": round(self.grid_kwh, 1) if self.charging_since else None,
            "solar_kwh": round(self.solar_kwh, 1) if self.charging_since else None,
            "price_kwh": self.price_kwh(),
            "phase_watts": phase_w, "phase_detail": detail.get(charger_phase) or {},
            "minus": [{"area": a, "watts": w} for a, w in on_phase],
            "why": why, "from_kw": from_kw, "car_says": charging_state, "car_says_remembered": remembered,
            "debug": {**self._debug(cfg, charger_phase, phase_w, on_phase, est_kw, from_kw, charging_state, plugged, soc),
                      "estimate_phase_kw": None if est_phase is None else round(est_phase, 3),
                      "estimate_total_kw": None if est_total is None else round(est_total, 3),
                      "house_total_w": None if house_w is None else round(house_w, 1),
                      "rooms_total_w": round(rooms_w, 1),
                      "rooms_no_phase": [{"area": a, "watts": w} for a, w in no_phase],
                      "room_parts": {a: [{"name": x["name"], "watts": x["watts"], "source": x["source"]}
                                         for x in rooms[a]["parts"] if x.get("watts")]
                                     for a, _w in on_phase + no_phase}},
        }
        if cfg.get("price_sensor"):
            out["price"] = price_status(hass, cfg, out["car"], self.sun)
        out["history"] = self.history()
        return out
