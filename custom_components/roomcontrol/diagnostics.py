"""Diagnostics (Settings → Devices & services → RoomControl → ⋮ → Download
diagnostics): version, the rooms and settings, what every room's light sees
and wants now, the controllers that run, the energy state, the estimated
meters (est_meters.py) and the newest lines of each debug log. Names, texts,
codes and people are redacted."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import VERSION
from .data import RoomControlConfigEntry, rc_data

TO_REDACT = {
    "car_name", "name", "names", "notify", "persons", "person", "latitude", "longitude",
    "code", "text", "texts", "message", "title", "who", "friendly_name", "label", "bag_id",
}

# Controllers (data.py) that run while the entry is loaded.
CONTROLLERS = (
    "memory", "clocks", "vacuums", "locks", "learn", "cover_memory", "device_learning", "device_watch",
    "offpay", "nordpool", "full_control", "smoke", "doorbells", "alarm", "lamp_sync", "room_switches",
    "energy", "planner", "energy_rules", "meter", "predict", "heating_ctl", "tags", "house_watch",
    "departure", "walk", "unusual", "weekly", "screens",
)
LOG_LINES = 50


def _safe(func: Any) -> Any:
    """A part that fails must not break the whole download."""
    try:
        return func()
    except Exception as err:  # noqa: BLE001
        return {"error": type(err).__name__}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: RoomControlConfigEntry) -> dict[str, Any]:
    from .est_meters import estimated_meters, meter_watts  # noqa: PLC0415
    from .house_debug import house_log  # noqa: PLC0415

    data = rc_data(hass)
    settings = data.get("settings", {}) or {}
    energy = data.get("energy")
    meter = data.get("meter")
    status = getattr(energy, "last_status", None) if energy is not None else None
    watts = meter_watts(hass, status)
    totals = getattr(meter, "device_totals", {}) if meter is not None else {}
    lights = data.get("entities", {}) or {}
    return {
        "version": VERSION,
        "loaded": bool(data.get("loaded")),
        "rooms": len(data.get("rooms", []) or []),
        "room_config": async_redact_data(list(data.get("rooms", []) or []), TO_REDACT),
        "settings": async_redact_data(settings, TO_REDACT),
        "energy_settings": async_redact_data(settings.get("energy") or {}, TO_REDACT),
        "heating_outdoor": async_redact_data((settings.get("heating") or {}).get("outdoor") or [], TO_REDACT),
        "controllers": {key: key in data for key in CONTROLLERS},
        "vacation": data.get("vacation"),
        "room_state": {
            area: _safe(lambda light=light: async_redact_data(light.debug_now(), TO_REDACT))
            for area, light in lights.items()
        },
        "room_log": {
            area: _safe(lambda light=light: async_redact_data(light.debug_log(LOG_LINES), TO_REDACT))
            for area, light in lights.items()
        },
        "house_log": _safe(lambda: async_redact_data(house_log(hass).newest(LOG_LINES), TO_REDACT)),
        "energy_status": _safe(lambda: async_redact_data(status or {}, TO_REDACT)),
        "estimated_meters": [
            {"key": m["key"], "kind": m["kind"], "watts": watts.get(m["key"]),
             "kwh": round(totals.get(m["key"], 0.0), 3)}
            for m in estimated_meters(hass)
        ],
    }
