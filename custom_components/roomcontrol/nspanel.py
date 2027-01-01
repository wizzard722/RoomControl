"""Messages on NSPanels (NSPanel Easy or the NSPanel Custom firmware, ESPHome).

An NSPanel Easy panel offers the actions esphome.<panel>_notification_show
(label, message) and esphome.<panel>_notification_clear. RoomControl finds
the panels by those actions, shows its messages on them and clears them
again after a while (the panel itself keeps a message until it is cleared).

A panel with the NSPanel Custom firmware also offers esphome.<panel>_notify:
a queue of messages with a level, a priority and a sound, that closes a
message by itself. RoomControl then uses that one, so smoke and the alarm are
shown first and heard.

General setting "nspanel": {
  "on": bool,
  "seconds": 60,                   # how long a message stays (0: until the next)
  "groups": [{"id": str, "name": str, "panels": [panel names]}],
  "sources": {"alarm" | "ev" | "smoke" | "doorbell" | "announce" | "holiday": target}}

A target is "all" (every panel found, the default), "none", or a group's
id. "holiday" is the question of holiday_question.py. The alarm (per state: "nspanel") and the car messages ("notify" →
"nspanel") can choose their own target over the source's.
(Older: a source true/false = "all"/"none"; "panels" is no longer used.)
"""
from __future__ import annotations

import logging
import math
from typing import Any

import voluptuous as vol

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_call_later

from .data import rc_data

_LOGGER = logging.getLogger(__name__)

SETTING_NSPANEL = "nspanel"
PANEL_PLATFORM = "nspanel_easy"  # a device with an entity of this integration is an NSPanel
SOURCES = ("alarm", "ev", "smoke", "doorbell", "announce", "devices")
_SHOW, _CLEAR = "_notification_show", "_notification_clear"
_NOTIFY, _NOTIFY_CLEAR = "_notify", "_notify_clear"
DEFAULT_SECONDS = 60
CLEAR_SECONDS = 10  # how long "All safe" stays
# How a message looks on a panel with the notify action: level, priority
# (the highest is shown first) and beep. "alarm_<state>" is for that state.
_INFO = ("info", 10, False)
_STYLES = {
    "smoke": ("alarm", 90, True),
    "smoke_clear": _INFO,
    "alarm_triggered": ("alarm", 80, True),
    "alarm_pending": ("warning", 75, True),
    "doorbell": ("doorbell", 70, True),
}


_LABELS = {
    "nl": {"alarm": "Alarm", "ev": "Auto laden", "smoke": "Rook!", "doorbell": "Deurbel", "announce": "Bericht", "devices": "Apparaten"},
    "en": {"alarm": "Alarm", "ev": "Car charging", "smoke": "Smoke!", "doorbell": "Doorbell", "announce": "Message", "devices": "Devices"},
}


def label(hass: HomeAssistant, source: str) -> str:
    lang = "nl" if (hass.config.language or "").lower().startswith("nl") else "en"
    return _LABELS[lang].get(source, "RoomControl")


def nspanel_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = rc_data(hass).get("settings", {}).get(SETTING_NSPANEL)
    return cfg if isinstance(cfg, dict) else {}


@callback
def found_panels(hass: HomeAssistant) -> list[str]:
    """The NSPanel Easy panels: those with a notification_show action."""
    services = hass.services.async_services().get("esphome", {})
    return sorted(name[: -len(_SHOW)] for name in services if name.endswith(_SHOW))


@callback
def groups(hass: HomeAssistant) -> list[dict[str, Any]]:
    return [g for g in nspanel_cfg(hass).get("groups") or [] if isinstance(g, dict) and g.get("id")]


@callback
def source_target(hass: HomeAssistant, source: str) -> str:
    value = (nspanel_cfg(hass).get("sources") or {}).get(source, "all")
    if value is True or value is None:
        return "all"
    if value is False:
        return "none"
    return str(value)


@callback
def target_panels(hass: HomeAssistant, target: str | None) -> list[str]:
    """The panels of a target: "all", "none" or a group id (or name)."""
    found = found_panels(hass)
    if target in (None, "", "all"):
        return found
    if target == "none":
        return []
    for group in groups(hass):
        if target in (group["id"], group.get("name")):
            return [p for p in group.get("panels") or [] if p in found]
    return []  # a group that no longer exists


@callback
def holiday_entries(hass: HomeAssistant) -> dict[str, str | None]:
    """The panels for the holiday question, also those offline now.
    Device id → the panel's config entry, which nspanel_easy.notify takes."""
    target = source_target(hass, "holiday")
    if not nspanel_cfg(hass).get("on") or target == "none":
        return {}
    group = next((g for g in groups(hass) if target in (g["id"], g.get("name"))), {})
    return {e.device_id: e.config_entry_id for e in er.async_get(hass).entities.values()
            if e.platform == PANEL_PLATFORM and e.device_id and not e.disabled_by
            and (target == "all" or _panel_name(hass, e.device_id) in (group.get("panels") or []))}


def _panel_name(hass: HomeAssistant, device_id: str) -> str | None:
    """A panel's name in the groups: as in its actions, so the ESPHome name."""
    device = dr.async_get(hass).async_get(device_id)
    for entry_id in device.config_entries if device else ():
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None and entry.domain == "esphome":
            return str(entry.data.get("device_name", "")).replace("-", "_")
    return None


@callback
def chosen_panels(hass: HomeAssistant) -> list[str]:
    return found_panels(hass)


def _timers(hass: HomeAssistant) -> dict[str, CALLBACK_TYPE]:
    return rc_data(hass).setdefault("nspanel_timers", {})


def _all_safe(hass: HomeAssistant) -> tuple[str, str]:
    """Title (also the button on the smoke message) and text of "All safe"."""
    if (hass.config.language or "").lower().startswith("nl"):
        return "Alles veilig", "De rookmelding is voorbij."
    return "All safe", "The smoke alert is over."


async def async_show(hass: HomeAssistant, label: str, message: str,
                     seconds: float | None = None, panels: list[str] | None = None,
                     source: str = "message", state: str | None = None) -> list[str]:
    """Show a message on the panels; clear it after `seconds`. Returns the panels.

    `source` and `state` (the alarm's, or "clear" after smoke) choose the level, and which earlier
    message it replaces, on a panel with the notify action."""
    cfg = nspanel_cfg(hass)
    targets = panels if panels is not None else chosen_panels(hass)
    if seconds is None:
        value = cfg.get("seconds")
        seconds = float(value) if isinstance(value, (int, float)) else DEFAULT_SECONDS
    level, priority, beep = _STYLES.get(f"{source}_{state}") or _STYLES.get(source, _INFO)
    notify = {
        "title": label[:60], "message": message, "level": level, "priority": priority, "beep": beep,
        # The alarm's state apart: "X comes home" must not replace "the alarm is going off".
        "notify_id": f"roomcontrol_{source}" + ("_state" if state and source == "alarm" else ""),
        "timeout_s": max(0, math.ceil(seconds)), "action": "",
    }
    if source == "smoke" and state is None:
        # Stays while there is smoke: until closed, or "All safe" replaces it. NSPanel
        # Control handles the button (it presses RoomControl's "All safe").
        notify |= {"timeout_s": 0, "action": _all_safe(hass)[0]}
    timers = _timers(hass)
    shown: list[str] = []
    for panel in targets:
        try:
            if hass.services.has_service("esphome", panel + _NOTIFY):
                try:
                    await hass.services.async_call("esphome", panel + _NOTIFY, notify, blocking=True)
                    shown.append(panel)  # the panel closes it by itself
                    continue
                except vol.Invalid as err:  # another firmware version, with other fields
                    _LOGGER.debug("NSPanel %s: notify refused, using notification_show: %s", panel, err)
            await hass.services.async_call(
                "esphome", panel + _SHOW, {"label": label[:60], "message": message}, blocking=True)
        except Exception as err:  # noqa: BLE001 - one panel offline must not stop the rest
            _LOGGER.warning("NSPanel %s: showing a message failed: %s", panel, err)
            from .house_debug import hlog  # noqa: PLC0415

            hlog(hass, "nspanel", "blocked", "nspanel_failed", names=[panel], text=str(err))
            continue
        shown.append(panel)
        if (old := timers.pop(panel, None)) is not None:
            old()
        if seconds and seconds > 0:
            @callback
            def _clear(_now: Any, panel: str = panel) -> None:
                timers.pop(panel, None)
                hass.async_create_task(async_clear(hass, [panel], own=True))

            timers[panel] = async_call_later(hass, seconds, _clear)
    from .house_debug import hlog  # noqa: PLC0415

    if shown:
        hlog(hass, "nspanel", "on", "nspanel_shown", names=shown, text=f"{label}: {message}")
    elif not targets:
        hlog(hass, "nspanel", "blocked", "nspanel_none", text=f"{label}: {message}")
    return shown


async def async_clear(hass: HomeAssistant, panels: list[str] | None = None, own: bool = False) -> None:
    """Clear the panels. With `own` only the message of notification_show:
    notify_clear closes every message on the panel, also those of others."""
    for panel in panels if panels is not None else chosen_panels(hass):
        for action in (_CLEAR,) if own else (_CLEAR, _NOTIFY_CLEAR):
            if not hass.services.has_service("esphome", panel + action):
                continue
            try:
                await hass.services.async_call("esphome", panel + action, {}, blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("NSPanel %s: clearing the message failed: %s", panel, err)


@callback
def nspanel_message(hass: HomeAssistant, source: str, message: str, title: str | None = None,
                    target: str | None = None, state: str | None = None, seconds: float | None = None) -> None:
    """A RoomControl message of this kind: on the panels, when that is chosen."""
    cfg = nspanel_cfg(hass)
    if not cfg.get("on") or not message:
        return
    panels = target_panels(hass, target if target else source_target(hass, source))
    if not panels:
        return
    hass.async_create_task(async_show(hass, title or label(hass, source), message, seconds, panels, source, state))


@callback
def nspanel_smoke_clear(hass: HomeAssistant) -> None:
    """"All safe": a short message takes the place of the smoke message."""
    title, message = _all_safe(hass)
    nspanel_message(hass, "smoke", message, title=title, state="clear", seconds=CLEAR_SECONDS)


@callback
def stop_timers(hass: HomeAssistant) -> None:
    for unsub in _timers(hass).values():
        unsub()
    _timers(hass).clear()
