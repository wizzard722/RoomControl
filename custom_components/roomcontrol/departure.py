"""Departure check ("Vertrekcheck"): one message when the last person leaves.

When the last person of the household (Presence in the general settings)
leaves, RoomControl waits DELAY seconds (its own "nobody home" actions run
first: lamps off, switches off, locks) and then sends one message with what is
still on or open and that RoomControl does not take care of itself:

- openings: the rooms' door/window sensors and the doors of the layout
  (Indeling) that have a sensor, while open;
- climate: the rooms' air conditioners / heaters (room → Heating → devices)
  that are not off;
- devices: metered devices in the middle of a run (device learning), except
  fridges and freezers (watch "cool");
- switches: room switches that are on and are not switched off when nobody is
  home (no "nobody_home" / "room_away" moment), except "may never go off";
- locks: the rooms' locks that are not locked;
- media: the rooms' media players that are playing.

Nothing on or open: no message (unless "all_clear").

General setting "departure":
 {"on": bool,
  "to": "last" (default: the person who left last) | "all" (every household person),
  "ha": bool (default on: also a melding in Home Assistant),
  "items": {"openings" | "climate" | "devices" | "switches" | "locks" | "media": bool}  (default all on),
  "off": {"climate" | "switches" | "media": bool}  (what the "All off" button may do; default all on),
  "remind_min": minutes (0/none: no reminder) — a second message when an opening is still open,
  "all_clear": bool (a message "everything is closed and off" too)}

The phone message has buttons (Home Assistant companion app actions):
ACTION_OFF ("All off": climates off, switches off, media stopped, as allowed)
and ACTION_IGNORE. Everything is logged in the house's debug log (option
"departure") and in Meldingen.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .data import rc_data
from .const import DOMAIN, SIGNAL_CONFIG_UPDATED
from .person_notify import person_notify_service
from .rooms import household_persons

_LOGGER = logging.getLogger(__name__)

SETTING_DEPARTURE = "departure"
DELAY = 45  # s after the last person left
ACTION_OFF = "ROOMCONTROL_DEPARTURE_OFF"
ACTION_IGNORE = "ROOMCONTROL_DEPARTURE_IGNORE"
ITEMS = ("openings", "climate", "devices", "switches", "locks", "media")
OFF_KINDS = ("climate", "switches", "media")
NOTIFICATION_ID = f"{DOMAIN}_departure"
OPEN_STATES = ("on", "open")
CLIMATE_IDLE = ("off", "unavailable", "unknown")
SWITCH_AWAY_MOMENTS = ("nobody_home", "room_away")

_TEXT: dict[str, dict[str, Any]] = {
    "nl": {
        "title": "Je bent weg",
        "title_n": "Je bent weg – {n} dingen staan nog aan of open",
        "title_one": "Je bent weg – 1 ding staat nog aan of open",
        "clear": "Alles is dicht en uit.",
        "remind_title": "Staat nog open",
        "open": "{name} open",
        "climate": "{name} {mode}",
        "device": "{name} bezig sinds {time}",
        "switch": "{name} aan",
        "switch_w": "{name} aan ({w} W)",
        "lock": "{name} niet op slot",
        "media": "{name} speelt",
        "btn_off": "Alles uit",
        "btn_ignore": "Negeer",
        "mode": {"cool": "koelt", "heat": "verwarmt", "dry": "droogt", "fan_only": "ventileert",
                 "heat_cool": "staat aan", "auto": "staat aan"},
        "done": "Uitgezet: {names}.",
    },
    "en": {
        "title": "You left",
        "title_n": "You left – {n} things are still on or open",
        "title_one": "You left – 1 thing is still on or open",
        "clear": "Everything is closed and off.",
        "remind_title": "Still open",
        "open": "{name} open",
        "climate": "{name} {mode}",
        "device": "{name} running since {time}",
        "switch": "{name} on",
        "switch_w": "{name} on ({w} W)",
        "lock": "{name} not locked",
        "media": "{name} playing",
        "btn_off": "All off",
        "btn_ignore": "Ignore",
        "mode": {"cool": "cooling", "heat": "heating", "dry": "drying", "fan_only": "fan",
                 "heat_cool": "on", "auto": "on"},
        "done": "Switched off: {names}.",
    },
}


def _lang(hass: HomeAssistant) -> str:
    return "nl" if (hass.config.language or "").lower().startswith("nl") else "en"


def departure_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = rc_data(hass).get("settings", {}).get(SETTING_DEPARTURE)
    return cfg if isinstance(cfg, dict) else {}


def _item_on(cfg: dict[str, Any], kind: str) -> bool:
    return (cfg.get("items") or {}).get(kind, True) is not False


def _off_on(cfg: dict[str, Any], kind: str) -> bool:
    return (cfg.get("off") or {}).get(kind, True) is not False


def _name(hass: HomeAssistant, entity_id: str) -> str:
    st = hass.states.get(entity_id)
    return (st.attributes.get("friendly_name") if st is not None else None) or entity_id


def _state(hass: HomeAssistant, entity_id: str) -> str | None:
    st = hass.states.get(entity_id)
    return st.state if st is not None else None


@callback
def departure_items(hass: HomeAssistant, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """What is still on or open now: [{"kind", "entity_id", "name", "area", ...}]."""
    from .heating import room_devices  # noqa: PLC0415
    from .rooms import SETTING_LAYOUT  # noqa: PLC0415

    cfg = departure_cfg(hass) if cfg is None else cfg
    data = rc_data(hass)
    rooms = [r for r in data.get("rooms", []) if r.get("area_id")]
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(kind: str, entity_id: str, area: str | None, **extra: Any) -> None:
        if entity_id in seen:
            return
        seen.add(entity_id)
        out.append({"kind": kind, "entity_id": entity_id, "name": _name(hass, entity_id), "area": area, **extra})

    if _item_on(cfg, "openings"):
        for room in rooms:
            for sensor in room.get("door_sensors") or []:
                if isinstance(sensor, str) and _state(hass, sensor) in OPEN_STATES:
                    add("openings", sensor, room["area_id"])
        layout = data.get("settings", {}).get(SETTING_LAYOUT) or {}
        for link in layout.get("links") or []:
            sensor = link.get("sensor") if isinstance(link, dict) else None
            if isinstance(sensor, str) and sensor and _state(hass, sensor) in OPEN_STATES:
                add("openings", sensor, link.get("a"))
    if _item_on(cfg, "climate"):
        for room in rooms:
            for climate in room_devices(hass, room):
                if (state := _state(hass, climate)) is not None and state not in CLIMATE_IDLE:
                    add("climate", climate, room["area_id"], mode=state)
    if _item_on(cfg, "devices") and (learning := data.get("device_learning")) is not None:
        for key, learner in learning.learners.items():
            if learner.run is None:
                continue
            area, _, part = key.partition("|")
            found: dict[str, Any] | None = next((r for r in rooms if r["area_id"] == area), None)
            watch = (((found or {}).get("power") or {}).get(part) or {}).get("watch") or {}
            if watch.get("cool"):
                continue  # a fridge or freezer always runs
            since = dt_util.as_local(dt_util.utc_from_timestamp(learner.run["start"]))
            entity = part.split(":", 1)[1] if ":" in part else part
            if entity in seen:
                continue
            seen.add(entity)
            out.append({"kind": "devices", "entity_id": entity, "key": key, "area": area,
                        "name": learning.names.get(key) or _name(hass, entity), "since": since.strftime("%H:%M")})
    if _item_on(cfg, "switches"):
        for room in rooms:
            for sw in room.get("switches") or []:
                entity = str(sw["entity_id"]) if isinstance(sw, dict) and sw.get("entity_id") else ""
                if not entity or sw.get("may_off") is False or entity in seen:
                    continue
                moments = sw.get("off_on") if isinstance(sw.get("off_on"), list) else ["all_off", "nobody_home", "smoke"]
                if any(m in moments for m in SWITCH_AWAY_MOMENTS):
                    continue  # RoomControl switches it off itself
                if _state(hass, entity) == "on":
                    watts = None
                    learning = data.get("device_learning")
                    sensor = learning.sensors.get(f"{room['area_id']}|switch:{entity}") if learning is not None else None
                    if sensor and (st := hass.states.get(sensor)) is not None:
                        try:
                            watts = round(float(st.state))
                        except ValueError:
                            watts = None
                    add("switches", entity, room["area_id"], watts=watts)
    if _item_on(cfg, "locks"):
        for room in rooms:
            for lock in room.get("locks") or []:
                lock_id: Any = lock.get("entity_id") if isinstance(lock, dict) else lock  # a lock is a dict or an entity id
                if isinstance(lock_id, str) and _state(hass, lock_id) in ("unlocked", "open", "opening", "unlocking", "jammed"):
                    add("locks", lock_id, room["area_id"])
    if _item_on(cfg, "media"):
        for room in rooms:
            for player in room.get("media_players") or []:
                if isinstance(player, str) and _state(hass, player) == "playing":
                    add("media", player, room["area_id"])
    return out


@callback
def departure_entities(hass: HomeAssistant) -> set[str]:
    """Everything whose state the check looks at (a device's run comes from device learning)."""
    from .heating import room_devices  # noqa: PLC0415
    from .rooms import SETTING_LAYOUT  # noqa: PLC0415

    data = rc_data(hass)
    layout = data.get("settings", {}).get(SETTING_LAYOUT) or {}
    found: list[Any] = [link.get("sensor") for link in layout.get("links") or [] if isinstance(link, dict)]
    for room in data.get("rooms", []):
        found += [*(room.get("door_sensors") or []), *room_devices(hass, room), *(room.get("media_players") or [])]
        found += [x.get("entity_id") if isinstance(x, dict) else x for x in [*(room.get("switches") or []), *(room.get("locks") or [])]]
    return {e for e in found if isinstance(e, str) and e}


def _line(item: dict[str, Any], lang: str) -> str:
    t = _TEXT[lang]
    kind = item["kind"]
    return str(_line_text(t, kind, item))


def _line_text(t: dict[str, Any], kind: str, item: dict[str, Any]) -> Any:
    if kind == "openings":
        return t["open"].format(name=item["name"])
    if kind == "climate":
        return t["climate"].format(name=item["name"], mode=t["mode"].get(item.get("mode"), item.get("mode") or ""))
    if kind == "devices":
        return t["device"].format(name=item["name"], time=item.get("since") or "")
    if kind == "switches":
        if item.get("watts"):
            return t["switch_w"].format(name=item["name"], w=item["watts"])
        return t["switch"].format(name=item["name"])
    if kind == "locks":
        return t["lock"].format(name=item["name"])
    return t["media"].format(name=item["name"])


def can_switch_off(items: list[dict[str, Any]], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """The items the "All off" button switches off."""
    return [i for i in items if i["kind"] in OFF_KINDS and _off_on(cfg, i["kind"])]


@callback
def build_message(hass: HomeAssistant, items: list[dict[str, Any]], cfg: dict[str, Any]) -> tuple[str, str]:
    lang = _lang(hass)
    t = _TEXT[lang]
    if not items:
        return t["title"], t["clear"]
    title = t["title_one"] if len(items) == 1 else t["title_n"].format(n=len(items))
    return title, " · ".join(_line(i, lang) for i in items)


class Departure:
    """Watches the household; sends the check when the last person has left."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._unsubs: list[CALLBACK_TYPE] = []
        self._track: CALLBACK_TYPE | None = None
        self._timer: CALLBACK_TYPE | None = None
        self._remind: CALLBACK_TYPE | None = None
        self._last: str | None = None
        self.last_items: list[dict[str, Any]] = []
        self.last_at: str | None = None

    @callback
    def start(self) -> None:
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._on_action))
        self._sync()

    @callback
    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for attr in ("_track", "_timer", "_remind"):
            if (unsub := getattr(self, attr)) is not None:
                unsub()
                setattr(self, attr, None)

    @callback
    def _sync(self, *_: Any) -> None:
        if self._track is not None:
            self._track()
            self._track = None
        persons = household_persons(self.hass)
        if persons:
            self._track = async_track_state_change_event(self.hass, persons, self._on_person)

    def _home(self, person: str) -> bool:
        return _state(self.hass, person) == "home"

    @callback
    def _on_person(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if new is None:
            return
        persons = household_persons(self.hass)
        if new.state == "home":
            for attr in ("_timer", "_remind"):
                if (unsub := getattr(self, attr)) is not None:
                    unsub()
                    setattr(self, attr, None)
            return
        if old is None or old.state != "home" or any(self._home(p) for p in persons):
            return
        if not departure_cfg(self.hass).get("on"):
            return
        self._last = new.entity_id
        if self._timer is not None:
            self._timer()
        self._timer = async_call_later(self.hass, DELAY, self._check)

    @callback
    def _check(self, _now: Any = None) -> None:
        self._timer = None
        persons = household_persons(self.hass)
        if any(self._home(p) for p in persons):
            return
        self.run(self._last)

    @callback
    def run(self, last: str | None, test: bool = False) -> dict[str, Any]:
        """Collect and send now. Returns {"items", "title", "message", "to"}."""
        cfg = departure_cfg(self.hass)
        items = departure_items(self.hass, cfg)
        self.last_items, self.last_at = items, dt_util.utcnow().isoformat()
        title, message = build_message(self.hass, items, cfg)
        from .house_debug import hlog  # noqa: PLC0415

        if not items and not cfg.get("all_clear") and not test:
            hlog(self.hass, "departure", "info", "departure_clear", names=[_name(self.hass, last)] if last else None)
            return {"items": [], "title": title, "message": message, "to": []}
        to = self._send(title, message, items, cfg, last)
        hlog(self.hass, "departure", "info", "departure_test" if test else "departure_sent",
             names=[i["name"] for i in items], text=message, to=", ".join(to) or None)
        remind = cfg.get("remind_min")
        if not test and isinstance(remind, (int, float)) and remind > 0 and any(i["kind"] == "openings" for i in items):
            if self._remind is not None:
                self._remind()
            self._remind = async_call_later(self.hass, float(remind) * 60, self._reminder)
        return {"items": items, "title": title, "message": message, "to": to}

    def _targets(self, cfg: dict[str, Any], last: str | None) -> list[str]:
        persons = household_persons(self.hass)
        chosen = persons if cfg.get("to") == "all" or not last else [last]
        return sorted({s for p in chosen if (s := person_notify_service(self.hass, p))})

    @callback
    def _send(self, title: str, message: str, items: list[dict[str, Any]], cfg: dict[str, Any],
              last: str | None, buttons: bool = True) -> list[str]:
        lang = _lang(self.hass)
        to: list[str] = []
        if cfg.get("ha", True):
            persistent_notification.async_create(self.hass, message, title=title, notification_id=NOTIFICATION_ID)
            to.append("ha")
        data: dict[str, Any] = {"tag": NOTIFICATION_ID}
        if buttons and items:
            actions = []
            if can_switch_off(items, cfg):
                actions.append({"action": ACTION_OFF, "title": _TEXT[lang]["btn_off"]})
            actions.append({"action": ACTION_IGNORE, "title": _TEXT[lang]["btn_ignore"]})
            data["actions"] = actions
        for service in self._targets(cfg, last):
            self.hass.async_create_task(self.hass.services.async_call(
                "notify", service.split(".", 1)[1], {"title": title, "message": message, "data": data}, blocking=False))
            to.append(service)
        from .house_debug import sent  # noqa: PLC0415

        sent(self.hass, "departure", f"{title}: {message}", to)
        return to

    @callback
    def _reminder(self, _now: Any = None) -> None:
        self._remind = None
        if any(self._home(p) for p in household_persons(self.hass)):
            return
        cfg = departure_cfg(self.hass)
        still = [i for i in departure_items(self.hass, cfg) if i["kind"] == "openings"]
        if not still:
            return
        lang = _lang(self.hass)
        message = " · ".join(_line(i, lang) for i in still)
        self._send(_TEXT[lang]["remind_title"], message, still, cfg, self._last, buttons=False)
        from .house_debug import hlog  # noqa: PLC0415

        hlog(self.hass, "departure", "info", "departure_remind", names=[i["name"] for i in still], text=message)

    @callback
    def _on_action(self, event: Event) -> None:
        action = event.data.get("action")
        if action == ACTION_OFF:
            self.hass.async_create_task(self.switch_off())
        elif action == ACTION_IGNORE:
            from .house_debug import hlog  # noqa: PLC0415

            hlog(self.hass, "departure", "info", "departure_ignored")
            persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)

    async def switch_off(self) -> list[str]:
        """"All off": what is still on now and may be switched off."""
        cfg = departure_cfg(self.hass)
        items = can_switch_off(departure_items(self.hass, cfg), cfg)
        done: list[str] = []
        for item in items:
            domain, service = {"climate": ("climate", "turn_off"), "switches": ("switch", "turn_off"),
                               "media": ("media_player", "media_stop")}[item["kind"]]
            entity = item["entity_id"]
            if item["kind"] == "switches" and not entity.startswith("switch."):
                domain = entity.split(".", 1)[0]
                service = "turn_off"
            try:
                await self.hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity}, blocking=True)
                done.append(item["name"])
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Departure: could not switch off %s", entity)
        from .house_debug import hlog  # noqa: PLC0415

        lang = _lang(self.hass)
        text = _TEXT[lang]["done"].format(names=", ".join(done)) if done else ""
        hlog(self.hass, "departure", "off", "departure_off", names=done, text=text)
        persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)
        return done

    def status(self) -> dict[str, Any]:
        cfg = departure_cfg(self.hass)
        return {"items": departure_items(self.hass, cfg), "last_at": self.last_at,
                "targets": self._targets(cfg, None)}

