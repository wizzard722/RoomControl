"""Diagnostics (Settings → Devices & services → RoomControl → ⋮ → Download
diagnostics): version, rooms, energy settings and the estimated meters
(est_meters.py). Names and entity IDs of people and places are redacted."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .data import RoomControlConfigEntry, rc_data
from .const import VERSION

TO_REDACT = {"car_name", "name", "names", "notify", "persons", "person", "latitude", "longitude"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: RoomControlConfigEntry) -> dict[str, Any]:
    from .est_meters import estimated_meters, meter_watts  # noqa: PLC0415

    data = rc_data(hass)
    settings = data.get("settings", {}) or {}
    energy = data.get("energy")
    meter = data.get("meter")
    status = getattr(energy, "last_status", None) if energy is not None else None
    watts = meter_watts(hass, status)
    totals = getattr(meter, "device_totals", {}) if meter is not None else {}
    return {
        "version": VERSION,
        "rooms": len(data.get("rooms", []) or []),
        "energy_settings": async_redact_data(settings.get("energy") or {}, TO_REDACT),
        "heating_outdoor": async_redact_data((settings.get("heating") or {}).get("outdoor") or [], TO_REDACT),
        "estimated_meters": [
            {"key": m["key"], "kind": m["kind"], "watts": watts.get(m["key"]),
             "kwh": round(totals.get(m["key"], 0.0), 3)}
            for m in estimated_meters(hass)
        ],
    }
