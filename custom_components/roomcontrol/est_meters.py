"""Estimated meters: a device of its own for each air conditioner and the car
charger without a meter, with a power (W) and an energy (kWh) sensor.

RoomControl already estimates their power (energy.py, heating.py):
- an air conditioner (indoor unit, a climate in general setting "heating" →
  "outdoor" → "units"): its share of the outdoor unit's power (measured, or
  estimated from the phase), split over the indoor units that run;
- the car charger (general setting "energy" → "charger_room"): the car's
  charging power, estimated from the charger's phase.

These devices make those estimates usable elsewhere, e.g. in Home
Assistant's Energy dashboard → Individual devices. A device is only made for
what has no meter of its own:
- an indoor unit with a power sensor (W) on its own device: no device;
- an indoor unit that is the only unit on a metered outdoor unit: that meter
  is its meter, no device;
- the car charger is always estimated (RoomControl has no charger meter).

Device identifier "meter:<key>" (key "ac:<entity registry id of the climate>"
or "ev"): stays the same when the climate or the car is renamed. The kWh are
added up in energy_meter.py (EnergyMeter.device_totals, kept with the other
energy totals); the sensors also restore their last value, so a total never
goes back after a restart (see EnergyMeter.restore_device_total).

The sensors are RoomControl's own (platform roomcontrol), so energy.py's
room_meters never picks them up as an extra meter of a room: the estimate is
already part of the room's power (part kind "ac") or the car.
"""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

METER_PREFIX = "meter:"  # device identifier prefix of an estimated meter
EV_KEY = "ev"


def is_meter_identifier(identifier: str) -> bool:
    return identifier.startswith(METER_PREFIX)


@callback
def ac_key(hass: HomeAssistant, climate: str) -> str:
    """Stable key of an indoor unit: its entity registry id (kept on rename)."""
    entry = er.async_get(hass).async_get(climate)
    return f"ac:{entry.id if entry is not None else climate}"


def _friendly(hass: HomeAssistant, entity_id: str) -> str:
    st = hass.states.get(entity_id)
    name = st.attributes.get("friendly_name") if st is not None else None
    if not name:
        entry = er.async_get(hass).async_get(entity_id)
        name = (entry.name or entry.original_name) if entry is not None else None
    return str(name or entity_id.split(".", 1)[-1].replace("_", " ").capitalize())


def ac_name(hass: HomeAssistant, climate: str) -> str:
    """"Airco Huiskamer": the climate's name, with "Airco" in front when it
    doesn't say so itself."""
    name = _friendly(hass, climate)
    low = name.lower()
    return name if any(w in low for w in ("airco", "air con", "aircon", "klima", "warmtepomp", "heat pump")) else f"Airco {name}"


@callback
def estimated_meters(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The devices to have: [{"key", "kind": "ac" | "ev", "name", "area", "entity"}].

    Empty while energy management is off."""
    from .const import energy_enabled  # noqa: PLC0415
    from .energy import auto_power_sensor  # noqa: PLC0415
    from .heating import _area_of, device_room, outdoor_units  # noqa: PLC0415

    if not energy_enabled(hass):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for unit in outdoor_units(hass):
        climates = [c for c in unit.get("units") or [] if isinstance(c, str) and c]
        metered = unit.get("mode") != "phase"
        if metered and len(climates) == 1:
            continue  # the outdoor unit's meter measures this one air conditioner
        for climate in climates:
            if climate in seen or auto_power_sensor(hass, climate):
                continue  # listed twice, or a meter of its own
            seen.add(climate)
            out.append({"key": ac_key(hass, climate), "kind": "ac", "name": ac_name(hass, climate),
                        "area": device_room(hass, climate) or _area_of(hass, climate), "entity": climate})
    cfg = hass.data.get(DOMAIN, {}).get("settings", {}).get("energy") or {}
    if cfg.get("charger_room"):
        car = (cfg.get("car_name") or "").strip()
        out.append({"key": EV_KEY, "kind": "ev", "name": f"EV {car}" if car else "EV",
                    "area": cfg.get("charger_room"), "entity": None})
    return out


@callback
def meter_watts(hass: HomeAssistant, status: dict[str, Any] | None) -> dict[str, float | None]:
    """Power now per key from an energy status (energy.py Energy.status):
    every indoor unit of an outdoor unit and the car. None: unknown now (e.g.
    a phase sensor without a value)."""
    out: dict[str, float | None] = {}
    if not status:
        return out
    for unit in status.get("outdoor") or []:
        split = unit.get("split") or {}
        known = unit.get("watts") is not None
        for climate in [*(unit.get("units") or []), *split]:
            key = ac_key(hass, climate)
            if key not in out:  # not running: 0 W; outdoor unit unknown: None
                out[key] = split.get(climate, 0.0) if known else None
    car = status.get("car")
    if car is not None:
        out[EV_KEY] = float(car.get("kw") or 0.0) * 1000 if car.get("charging") else 0.0
    return out
