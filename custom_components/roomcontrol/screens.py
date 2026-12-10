"""Screens (zonwering): sun shades that follow the sun on their own window.

A room's screens are kept apart from its curtains (a cover is either one).
Each screen has a kind, the direction its window faces and how far it goes
down. RoomControl works out per screen what it wants now, in this order:

1. wind: wind or gusts (from the weather integration) at or above the kind's
   limit: up (an awning: in), also over a screen set by hand; it stays up
   until it has been calm for "calm_min" minutes. A screen put down by hand
   during the wind goes up again.
2. by hand: a screen moved by anyone but RoomControl's screen rules (remote,
   wall switch, Home Assistant, the panel) is left alone until the sun is
   really down (sunset; set while the sun is down: until the morning
   opening). "Weer automatisch" ends that earlier. Kept over a restart.
3. dark (sun below the horizon, RoomControl's "donker"): closed (room option
   "night", default off: then up when dark; an awning always goes in).
4. morning: closed until the opening time ("open_at" "time"); "light" (the
   default) = open from sunrise.
5. day: the sun is on the window (azimuth within "spread" degrees of the
   window's direction, at least "elev_min" high) and it is sunny (weather
   integration: solar irradiance W/m², lux, or cloud coverage %, the first
   source that has a fresh value; no source: the sun's position only). Then
   down when (room options, each on/off):
   - "heat": the room threatens to get too warm (RoomMind thermostat: at
     least its target + "heat_margin", or rising 0.5 °C in 30 min while at
     its target; RoomMind heating = keep up, the sun is free warmth);
   - "tv": the TV is on and the sun is low (≤ "glare_elev"): asked first
     ("tv_ask", default) on the phones of who is home and on the TV;
     yes = down, no = not asked again until sunset, no answer = nothing;
   - "always": whenever the sun is on the window.
   Otherwise up. In the evening below "elev_min" nothing changes until dark.
Check: every CHECK_EVERY a screen that should be where RoomControl last put
it is compared with its real position; off by more than CHECK_TOLERANCE
(a command that got lost, a screen that was offline) it is sent again, at
most CHECK_MAX times an hour, never while it moves or within CHECK_SETTLE of
a command, and never when it was set by hand (that holds until dark).
Down waits "down_min" minutes, up "up_min" minutes (no flapping with
clouds); dark, morning and wind act at once. Every move and why goes into
the room's debug log ("Wat er gebeurde").

Room option "screens":
 {"items": [{"entity_id", "kind": "zip" | "venetian" | "awning" | "shutter",
             "facing": degrees (0 N, 90 E, 180 S, 270 W), "down": % (default
             100), "tilt": % (venetian, default 50)}],
  "auto": bool (default on), "heat": bool (on), "tv": media_player or a list of
  them, "tv_power": [{"entity": power sensor (W), "w": watts from which the
  device counts as on (default 30)}, ...] (TV, amplifier, ...): watching = any
  of these players on or any of these sensors at or above its threshold,
  "tv_on": bool (on), "tv_ask": bool (on), "tv_notify": notify service of the
  TV, "always": bool (off), "night": bool (off), "temp_sensor": a sensor when
  there is no RoomMind thermostat, "open_at": "light" | "time", "open_time"}
General setting "screens":
 {"sources": [sensor (W/m² or lx) | weather entity, ...] in order,
  "wind": [weather | sensor, ...] (default: the weather entities in sources),
  "irr_min": 300, "lux_min": 40000, "cloud_max": 40, "elev_min": 12,
  "spread": 75, "down_min": 10, "up_min": 20, "calm_min": 20,
  "wind_kmh": {kind: km/h}, "heat_margin": 1.0, "heat_max": 24,
  "glare_elev": 35, "ask_min": 3}
A screen's "side" (front | back | left | right) gives its direction when the
house is known (general setting "house" from the BAG, see house.py). Without a
side (or "side": "layout") a screen placed on a wall in the layout (Indeling,
general setting "layout": items[entity] on the room's wall) faces out of that
wall, turned to the compass with the house's "rotate"; "side": "own" (or no
house / no place on a wall) uses its own "facing". "sun_from" / "sun_to" (compass degrees, clockwise)
replace the general "spread" for that screen, e.g. when a wall or a tree next
to the window blocks part of the sun.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.const import ATTR_ENTITY_ID, EVENT_CALL_SERVICE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Context, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SETTING_SUN_ENTITY, SIGNAL_CONFIG_UPDATED
from .data import rc_data
from .house import house_cfg, house_front
from .person_notify import person_notify_service
from .rooms import SETTING_LAYOUT, household_persons

_LOGGER = logging.getLogger(__name__)

CONF_SCREENS = "screens"
SETTING_SCREENS = "screens"
STORAGE_KEY = f"{DOMAIN}.screens"
KINDS = ("zip", "venetian", "awning", "shutter")
WIND_KMH = {"zip": 50.0, "venetian": 40.0, "awning": 30.0, "shutter": 70.0}
DEFAULTS: dict[str, float] = {
    "irr_min": 300, "lux_min": 40000, "cloud_max": 40, "elev_min": 12, "spread": 75,
    "down_min": 10, "up_min": 20, "calm_min": 20, "heat_margin": 1.0, "heat_max": 24,
    "glare_elev": 35, "ask_min": 3,
}
STALE = timedelta(hours=3)  # a weather value older than this is not used
CALL_WINDOW = timedelta(minutes=3)  # a move this soon after a command is that command's
RISE = 0.5  # °C in RISE_WINDOW: the room is warming up fast
RISE_WINDOW = timedelta(minutes=30)
TV_OFF = ("off", "standby", STATE_UNAVAILABLE, STATE_UNKNOWN)
TV_POWER_W = 30.0  # default threshold: a device drawing this much counts as on
ACTION_YES = "ROOMCONTROL_SCREENS_YES"
ACTION_NO = "ROOMCONTROL_SCREENS_NO"
SUPPORT_SET_POSITION = 4
SUPPORT_SET_TILT = 128
NOW_ACTING = ("wind", "dark", "morning", "resume")
CHECK_EVERY = timedelta(minutes=5)
CHECK_SETTLE = timedelta(minutes=5)
CHECK_TOLERANCE = 5  # level points
CHECK_MAX = 3  # fixes per screen per hour

_TEXT: dict[str, dict[str, str]] = {
    "nl": {"ask_title": "Zon in je ogen?", "ask": "{room}: de zon schijnt bij de tv naar binnen. Screens omlaag?",
           "tv": "Zon in je ogen? Screens omlaag: antwoord op je telefoon of in RoomControl.",
           "yes": "Ja, omlaag", "no": "Nee"},
    "en": {"ask_title": "Sun in your eyes?", "ask": "{room}: the sun shines in at the TV. Screens down?",
           "tv": "Sun in your eyes? Screens down: answer on your phone or in RoomControl.",
           "yes": "Yes, down", "no": "No"},
}


def _lang(hass: HomeAssistant) -> str:
    return "nl" if (hass.config.language or "").lower().startswith("nl") else "en"


def screens_cfg(room: dict[str, Any] | None) -> dict[str, Any]:
    cfg = (room or {}).get(CONF_SCREENS)
    return cfg if isinstance(cfg, dict) else {}


SIDES = {"front": 0.0, "back": 180.0, "left": 90.0, "right": 270.0}


def tv_players(cfg: dict[str, Any]) -> list[str]:
    """The room's TV media players ("tv": one entity or a list)."""
    tv = cfg.get("tv")
    items = tv if isinstance(tv, list) else [tv]
    return [e for e in items if isinstance(e, str) and e]


def tv_power(cfg: dict[str, Any]) -> list[tuple[str, float]]:
    """The room's TV power sensors with their thresholds: [(entity, watts)]."""
    out: list[tuple[str, float]] = []
    for item in cfg.get("tv_power") or []:
        if not isinstance(item, dict) or not isinstance(item.get("entity"), str) or not item["entity"]:
            continue
        w = _num(item.get("w"))
        out.append((item["entity"], w if w is not None and w >= 0 else TV_POWER_W))
    return out


def has_tv(cfg: dict[str, Any]) -> bool:
    return bool(tv_players(cfg) or tv_power(cfg))


def _num_ok(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def layout_facing(layout: Any, house: Any, area_id: str, entity_id: str) -> float | None:
    """The compass direction out of the wall a screen sits on in the layout.

    The layout is drawn in the house's own frame: turning it by the house's
    "rotate" (degrees) puts north up. None without a house, a room or a place."""
    if not isinstance(layout, dict) or not isinstance(house, dict) or not _num_ok(house.get("rotate")):
        return None
    room = (layout.get("rooms") or {}).get(area_id)
    item = (layout.get("items") or {}).get(entity_id)
    if not isinstance(room, dict) or not isinstance(item, dict):
        return None
    if not all(_num_ok(room.get(k)) for k in ("x", "y", "w", "h")) or not (_num_ok(item.get("rx")) and _num_ok(item.get("ry"))):
        return None
    x, y, w, h = (float(room[k]) for k in ("x", "y", "w", "h"))
    pts = room.get("points")
    poly: list[tuple[float, float]] = (
        [(float(p[0]), float(p[1])) for p in pts]
        if isinstance(pts, list) and len(pts) >= 3
        and all(isinstance(p, (list, tuple)) and len(p) >= 2 and _num_ok(p[0]) and _num_ok(p[1]) for p in pts)
        else [(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    px, py = x + float(item["rx"]) * w, y + float(item["ry"]) * h
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    best: tuple[float, float, float] | None = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        if not l2:
            continue
        t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / l2))
        dist = (a[0] + t * dx - px) ** 2 + (a[1] + t * dy - py) ** 2
        length = math.sqrt(l2)
        nx, ny = (dy / length, -dx / length) if area >= 0 else (-dy / length, dx / length)
        if best is None or dist < best[0]:
            best = (dist, nx, ny)
    if best is None:
        return None
    rot = math.radians(float(house["rotate"]))
    rx = best[1] * math.cos(rot) - best[2] * math.sin(rot)
    ry = best[1] * math.sin(rot) + best[2] * math.cos(rot)
    return round(math.degrees(math.atan2(rx, -ry)) % 360.0, 1)


def room_faces(hass: HomeAssistant, area_id: str, room: dict[str, Any] | None) -> dict[str, float]:
    """entity → direction out of its wall in the layout, for the room's screens."""
    settings = rc_data(hass).get("settings", {})
    layout, house = settings.get(SETTING_LAYOUT), house_cfg(hass)
    out: dict[str, float] = {}
    for item in screens_cfg(room).get("items") or []:
        if isinstance(item, dict) and isinstance(item.get("entity_id"), str):
            face = layout_facing(layout, house, area_id, item["entity_id"])
            if face is not None:
                out[item["entity_id"]] = face
    return out


def screen_items(room: dict[str, Any] | None, front: float | None = None,
                 faces: dict[str, float] | None = None) -> list[dict[str, Any]]:
    """The room's screens with a valid entity, defaults filled in.

    A screen on a side of the house ("side": front | back | left | right, left
    and right as seen standing in front of the house) faces the house's front
    direction turned by that side; else, unless "side" is "own", the direction
    out of its wall in the layout ("faces"); else its own "facing". The item's
    "facing_src" says which: side | layout | own."""
    out: list[dict[str, Any]] = []
    for item in screens_cfg(room).get("items") or []:
        if not isinstance(item, dict) or not isinstance(item.get("entity_id"), str) or not item["entity_id"]:
            continue
        kind = item.get("kind") if item.get("kind") in KINDS else "zip"
        facing, src = item.get("facing"), "own"
        if front is not None and item.get("side") in SIDES:
            facing, src = (front + SIDES[item["side"]]) % 360.0, "side"
        elif item.get("side") != "own" and faces and item["entity_id"] in faces:
            facing, src = faces[item["entity_id"]], "layout"
        out.append({**item, "kind": kind, "facing_src": src,
                    "facing": float(facing) if isinstance(facing, (int, float)) else 180.0,
                    "down": _clamp(item.get("down"), 100), "tilt": _clamp(item.get("tilt"), 50)})
    return out


def _clamp(value: Any, default: int) -> int:
    return max(0, min(100, int(value))) if isinstance(value, (int, float)) else default


def all_screens(hass: HomeAssistant) -> dict[str, tuple[str, dict[str, Any]]]:
    """Every screen: entity id → (area id, item)."""
    out: dict[str, tuple[str, dict[str, Any]]] = {}
    front = house_front(house_cfg(hass))
    for room in rc_data(hass).get("rooms", []):
        if room.get("area_id") and not room.get("hidden"):
            for item in screen_items(room, front, room_faces(hass, room["area_id"], room)):
                out.setdefault(item["entity_id"], (room["area_id"], item))
    return out


def general_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = rc_data(hass).get("settings", {}).get(SETTING_SCREENS)
    return cfg if isinstance(cfg, dict) else {}


def _g(cfg: dict[str, Any], key: str) -> float:
    value = cfg.get(key)
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else DEFAULTS[key]


def angle_off(azimuth: float, facing: float) -> float:
    """How far (0–180°) the sun is from straight in front of the window."""
    return abs((azimuth - facing + 180.0) % 360.0 - 180.0)


def sun_arc(item: dict[str, Any] | None) -> tuple[float, float] | None:
    """A screen's own sun angles: the sun counts from "sun_from" clockwise to
    "sun_to" (compass degrees), or None when not set."""
    lo, hi = (item or {}).get("sun_from"), (item or {}).get("sun_to")
    if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and _num_ok(lo) and _num_ok(hi):
        return float(lo) % 360.0, float(hi) % 360.0
    return None


def sun_on_window(facing: float, azimuth: float | None, elevation: float | None, cfg: dict[str, Any],
                  arc: tuple[float, float] | None = None) -> bool:
    if azimuth is None or elevation is None:
        return False
    if elevation < _g(cfg, "elev_min"):
        return False
    if arc is not None:
        return (azimuth - arc[0]) % 360.0 <= (arc[1] - arc[0]) % 360.0
    return angle_off(azimuth, facing) <= _g(cfg, "spread")


def _num(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fresh(state: Any, now: datetime) -> bool:
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    seen = max(state.last_updated, getattr(state, "last_reported", state.last_updated))
    return bool(now - seen <= STALE)


@callback
def sunny(hass: HomeAssistant, cfg: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Is it sunny? The first source with a fresh value decides.

    {"ok": True | False | None (no source: the sun's position only),
     "source", "value", "unit", "kind": "irr" | "lux" | "cloud" | "none"}"""
    now = now or dt_util.utcnow()
    for source in [s for s in cfg.get("sources") or [] if isinstance(s, str) and s]:
        st = hass.states.get(source)
        if not _fresh(st, now) or st is None:
            continue
        if source.startswith("weather."):
            cover = _num(st.attributes.get("cloud_coverage"))
            if cover is not None:
                return {"ok": cover <= _g(cfg, "cloud_max"), "source": source, "value": cover, "unit": "%",
                        "kind": "cloud"}
            if st.state in ("sunny", "clear-night", "partlycloudy", "cloudy", "fog", "rainy", "pouring",
                            "snowy", "lightning", "lightning-rainy", "hail", "windy", "windy-variant",
                            "snowy-rainy", "exceptional"):
                return {"ok": st.state == "sunny", "source": source, "value": st.state, "unit": "",
                        "kind": "condition"}
            continue
        value = _num(st.state)
        if value is None:
            continue
        unit = str(st.attributes.get("unit_of_measurement") or "")
        if "lx" in unit.lower():
            return {"ok": value >= _g(cfg, "lux_min"), "source": source, "value": value, "unit": unit, "kind": "lux"}
        return {"ok": value >= _g(cfg, "irr_min"), "source": source, "value": value, "unit": unit or "W/m²",
                "kind": "irr"}
    return {"ok": None, "source": None, "value": None, "unit": "", "kind": "none"}


_TO_KMH = {"km/h": 1.0, "m/s": 3.6, "mph": 1.609344, "kn": 1.852, "kt": 1.852, "ft/s": 1.09728}


def _kmh(value: Any, unit: Any) -> float | None:
    number = _num(value)
    if number is None:
        return None
    return number * _TO_KMH.get(str(unit or "km/h").lower().replace("kmh", "km/h"), 1.0)


def wind_sources(cfg: dict[str, Any]) -> list[str]:
    chosen = [s for s in cfg.get("wind") or [] if isinstance(s, str) and s]
    return chosen or [s for s in cfg.get("sources") or [] if isinstance(s, str) and s.startswith("weather.")]


@callback
def wind_now(hass: HomeAssistant, cfg: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """{"kmh": wind or gusts, whichever is higher (None: unknown), "source"}."""
    now = now or dt_util.utcnow()
    for source in wind_sources(cfg):
        st = hass.states.get(source)
        if not _fresh(st, now) or st is None:
            continue
        if source.startswith("weather."):
            unit = st.attributes.get("wind_speed_unit") or "km/h"
            values = [v for v in (_kmh(st.attributes.get("wind_speed"), unit),
                                  _kmh(st.attributes.get("wind_gust_speed"), unit)) if v is not None]
        else:
            values = [v for v in (_kmh(st.state, st.attributes.get("unit_of_measurement")),) if v is not None]
        if values:
            return {"kmh": round(max(values), 1), "source": source}
    return {"kmh": None, "source": None}


def wind_limit(cfg: dict[str, Any], kind: str) -> float:
    value = (cfg.get("wind_kmh") or {}).get(kind)
    return float(value) if isinstance(value, (int, float)) and value > 0 else WIND_KMH.get(kind, 50.0)


def room_climate(hass: HomeAssistant, room: dict[str, Any]) -> str | None:
    heating = room.get("heating") if isinstance(room.get("heating"), dict) else {}
    climate = (heating or {}).get("climate")
    if isinstance(climate, str) and climate:
        return climate
    own = f"climate.roommind_{room.get('area_id')}"
    return own if hass.states.get(own) is not None else None


def _sun_entity(hass: HomeAssistant) -> str:
    return str(rc_data(hass).get("settings", {}).get(SETTING_SUN_ENTITY) or "sun.sun")


def _parse(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    return dt_util.parse_datetime(value) if isinstance(value, str) else None


def level_to_position(kind: str, level: int) -> int:
    """How far down/out (0 = up/in, 100 = fully down/out) → cover position."""
    return level if kind == "awning" else 100 - level


def position_to_level(kind: str, position: int) -> int:
    return position if kind == "awning" else 100 - position


class Screens:
    """Moves every room's screens; remembers what was set by hand."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORAGE_KEY)
        self.hand: dict[str, str] = {}  # entity → until (utc iso)
        self.applied: dict[str, str | None] = {}  # entity → "down" | "up" | "closed" | None (unknown)
        self.reason: dict[str, str] = {}  # entity → why (last decision)
        self.pending: dict[str, dict[str, Any]] = {}
        self.ask: dict[str, dict[str, Any]] = {}  # area → {"state": asking|yes|no|silent, "at", "until"}
        self.wind_since: dict[str, datetime] = {}  # kind → when the wind came (still blowing / not calm yet)
        self.calm_since: dict[str, datetime] = {}
        self._ctx: deque[str] = deque(maxlen=200)
        self._call_at: dict[str, datetime] = {}
        self._wind_cmd: dict[str, datetime] = {}
        self._checked: dict[str, datetime] = {}
        self._fixes: dict[str, deque[datetime]] = {}
        self._temps: dict[str, deque[tuple[datetime, float]]] = {}
        self._unsubs: list[CALLBACK_TYPE] = []
        self._track: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        try:
            data = await self._store.async_load() or {}
        except Exception:  # noqa: BLE001 - a damaged file: start empty
            data = {}
        self.hand = {k: v for k, v in (data.get("hand") or {}).items() if isinstance(v, str)}
        self.applied = {k: v for k, v in (data.get("applied") or {}).items() if v in ("down", "up", "closed", None)}
        self.ask = {k: v for k, v in (data.get("ask") or {}).items() if isinstance(v, dict)}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"hand": self.hand, "applied": self.applied, "ask": self.ask}, 5)

    @callback
    def start(self) -> None:
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync))
        self._unsubs.append(self.hass.bus.async_listen(EVENT_CALL_SERVICE, self._on_call, self._is_cover))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._on_action))
        self._unsubs.append(async_track_time_interval(self.hass, self.tick, timedelta(minutes=1)))
        self._sync()

    @callback
    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._track is not None:
            self._track()
            self._track = None

    @callback
    def _sync(self, *_: Any) -> None:
        if self._track is not None:
            self._track()
            self._track = None
        screens = all_screens(self.hass)
        for entity in screens:
            if entity not in self.applied:
                self.applied[entity] = self._from_state(entity, screens[entity][1]["kind"])
        watch = [*screens, _sun_entity(self.hass)]
        self._track = async_track_state_change_event(self.hass, watch, self._on_state)

    def _from_state(self, entity: str, kind: str) -> str | None:
        st = self.hass.states.get(entity)
        if st is None or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        position = _num(st.attributes.get("current_position"))
        if position is not None:
            return "down" if position_to_level(kind, int(position)) >= 50 else "up"
        closed = st.state in ("closed", "closing")
        return ("up" if closed else "down") if kind == "awning" else ("down" if closed else "up")

    # ── what is wanted ───────────────────────────────────────────────────

    def _sun(self) -> tuple[float | None, float | None, bool, bool]:
        """(azimuth, elevation, below the horizon, rising)."""
        st = self.hass.states.get(_sun_entity(self.hass))
        if st is None:
            return None, None, False, dt_util.now().hour < 12
        rising = st.attributes.get("rising")
        return (_num(st.attributes.get("azimuth")), _num(st.attributes.get("elevation")),
                st.state == "below_horizon", rising if isinstance(rising, bool) else dt_util.now().hour < 12)

    @callback
    def heat(self, room: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
        """{"current", "target", "limit", "heating", "too_warm", "source"} for the room."""
        now = now or dt_util.utcnow()
        g = general_cfg(self.hass)
        climate = room_climate(self.hass, room)
        current = target = None
        heating = False
        source = None
        if climate and (st := self.hass.states.get(climate)) is not None and st.state not in (STATE_UNAVAILABLE,
                                                                                               STATE_UNKNOWN):
            source = climate
            current = _num(st.attributes.get("current_temperature"))
            target = _num(st.attributes.get("temperature")) if st.state != "off" else None
            heating = st.attributes.get("hvac_action") == "heating"
        sensor = screens_cfg(room).get("temp_sensor")
        if current is None and isinstance(sensor, str) and (st := self.hass.states.get(sensor)) is not None:
            current, source = _num(st.state), sensor
        limit = (target + _g(g, "heat_margin")) if target is not None else _g(g, "heat_max")
        rising = False
        if current is not None:
            temps = self._temps.setdefault(str(room.get("area_id")), deque(maxlen=120))
            if not temps or now - temps[-1][0] >= timedelta(minutes=1):
                temps.append((now, current))
            old = [t for at, t in temps if now - at >= RISE_WINDOW]
            rising = bool(old) and current - old[-1] >= RISE
        too_warm = (not heating and current is not None
                    and (current >= limit or (rising and current >= (target if target is not None else limit - 1))))
        return {"current": current, "target": target, "limit": round(limit, 1), "heating": heating,
                "rising": rising, "too_warm": too_warm, "source": source}

    def _wind_on(self, kind: str, kmh: float | None, now: datetime) -> bool:
        """Is the wind lock on for this kind? Stays on until calm for calm_min."""
        g = general_cfg(self.hass)
        if kmh is not None and kmh >= wind_limit(g, kind):
            self.wind_since.setdefault(kind, now)
            self.calm_since.pop(kind, None)
            return True
        if kind not in self.wind_since:
            return False
        calm = self.calm_since.setdefault(kind, now)
        if now - calm >= timedelta(minutes=_g(g, "calm_min")):
            self.wind_since.pop(kind, None)
            self.calm_since.pop(kind, None)
            return False
        return True

    def _open_time(self, room: dict[str, Any]) -> int | None:
        cfg = screens_cfg(room)
        if cfg.get("open_at") != "time" or not isinstance(cfg.get("open_time"), str):
            return None
        try:
            hour, minute = (int(p) for p in cfg["open_time"].split(":")[:2])
        except ValueError:
            return None
        return hour * 60 + minute

    @callback
    def wanted(self, area: str, room: dict[str, Any], item: dict[str, Any],
               now: datetime | None = None, act: bool = True) -> tuple[str | None, str, dict[str, Any]]:
        """(want: "down" | "up" | "closed" | None (leave it), reason, details)."""
        now = now or dt_util.utcnow()
        g, cfg, kind, entity = general_cfg(self.hass), screens_cfg(room), item["kind"], item["entity_id"]
        wind = wind_now(self.hass, g, now)
        if self._wind_on(kind, wind["kmh"], now):
            return "up", "wind", {"kmh": wind["kmh"], "limit": wind_limit(g, kind)}
        if (until := _parse(self.hand.get(entity))) is not None and until > now:
            return None, "hand", {"until": until.isoformat()}
        if cfg.get("auto") is False:
            return None, "off", {}
        azimuth, elevation, down, rising = self._sun()
        if down:
            if kind == "awning":
                return "up", "dark", {}
            return ("closed", "dark", {}) if cfg.get("night") is True else ("up", "dark", {})
        local = dt_util.as_local(now)
        if (rising and (minutes := self._open_time(room)) is not None
                and local.hour * 60 + local.minute < minutes and cfg.get("night") is True and kind != "awning"):
            return "closed", "morning", {}
        on = sun_on_window(item["facing"], azimuth, elevation, g, sun_arc(item))
        if not on:
            if not rising and elevation is not None and elevation < _g(g, "elev_min"):
                return None, "evening", {}
            return "up", "no_sun", {"azimuth": azimuth, "elevation": elevation}
        sun = sunny(self.hass, g, now)
        if sun["ok"] is False:
            return "up", "cloudy", {"value": sun["value"], "unit": sun["unit"]}
        detail = {"value": sun["value"], "unit": sun["unit"]}
        if cfg.get("heat", True):
            heat = self.heat(room, now)
            if heat["too_warm"]:
                return "down", "heat", {**detail, "temp": heat["current"], "limit": heat["limit"]}
        if (cfg.get("tv_on", True) and has_tv(cfg) and elevation is not None
                and elevation <= _g(g, "glare_elev") and self._watching(cfg)):
            if not cfg.get("tv_ask", True):
                return "down", "tv", detail
            answer = self._ask_state(area, now)
            if answer == "yes":
                return "down", "tv", detail
            if answer is None and act:
                self._ask(area, room, now)
                return None, "tv_asking", detail
            if answer in (None, "asking"):
                return None, "tv_asking", detail
        if cfg.get("always"):
            return "down", "sun", detail
        heat = self.heat(room, now) if cfg.get("heat", True) else {}
        return "up", "free_heat" if heat.get("heating") else "sun_ok", detail

    def _tv_sources(self, cfg: dict[str, Any]) -> list[dict[str, Any]]:
        """Every TV source of the room with whether it counts as on now."""
        out: list[dict[str, Any]] = []
        for entity in tv_players(cfg):
            st = self.hass.states.get(entity)
            out.append({"entity": entity, "kind": "player", "on": st is not None and st.state not in TV_OFF,
                        "state": st.state if st is not None else None})
        for entity, w in tv_power(cfg):
            st = self.hass.states.get(entity)
            value = _num(st.state) if st is not None else None
            out.append({"entity": entity, "kind": "power", "w": w, "value": value,
                        "on": value is not None and value >= w})
        return out

    def _watching(self, cfg: dict[str, Any]) -> bool:
        """Is any of the room's TV sources on (a player, or a sensor at its threshold)?"""
        return any(src["on"] for src in self._tv_sources(cfg))

    # ── asking at the TV ──────────────────────────────────────────────────

    def _ask_state(self, area: str, now: datetime) -> str | None:
        """None (not asked), "asking", "yes", "no", "silent" (no answer)."""
        ask = self.ask.get(area)
        if not ask:
            return None
        until = _parse(ask.get("until"))
        if until is not None and until <= now:
            self.ask.pop(area, None)
            return None
        state = str(ask.get("state"))
        at = _parse(ask.get("at"))
        if state == "asking" and at is not None and now - at >= timedelta(minutes=_g(general_cfg(self.hass), "ask_min")):
            ask["state"] = state = "silent"
            self._log(area, "info", "screens_tv_silent", None)
            self._save()
        return state

    def _until_sunset(self, now: datetime) -> str:
        st = self.hass.states.get(_sun_entity(self.hass))
        nxt = _parse(st.attributes.get("next_setting")) if st is not None else None
        if st is not None and st.state == "below_horizon":
            nxt = _parse(st.attributes.get("next_rising"))
        return (nxt or now + timedelta(hours=12)).isoformat()

    @callback
    def _ask(self, area: str, room: dict[str, Any], now: datetime) -> None:
        self.ask[area] = {"state": "asking", "at": now.isoformat(), "until": self._until_sunset(now)}
        self._save()
        lang = _lang(self.hass)
        t = _TEXT[lang]
        name = self._room_name(area)
        title, message = t["ask_title"], t["ask"].format(room=name)
        data = {"tag": f"{DOMAIN}_screens_{area}",
                "actions": [{"action": f"{ACTION_YES}_{area}", "title": t["yes"]},
                            {"action": f"{ACTION_NO}_{area}", "title": t["no"]}]}
        to: list[str] = []
        for person in household_persons(self.hass):
            st = self.hass.states.get(person)
            if st is None or st.state != "home":
                continue
            if (service := person_notify_service(self.hass, person)) and service not in to:
                to.append(service)
                self._notify(service, {"title": title, "message": message, "data": data})
        tv_notify = screens_cfg(room).get("tv_notify")
        if isinstance(tv_notify, str) and tv_notify.startswith("notify."):
            to.append(tv_notify)
            self._notify(tv_notify, {"title": title, "message": t["tv"]})
        self._log(area, "info", "screens_tv_ask", None, to=", ".join(to) or None)

    def _notify(self, service: str, data: dict[str, Any]) -> None:
        if not self.hass.services.has_service("notify", service.split(".", 1)[1]):
            return
        self.hass.async_create_task(self.hass.services.async_call("notify", service.split(".", 1)[1], data,
                                                                  blocking=False))

    @callback
    def answer(self, area: str, yes: bool) -> None:
        """The answer to the TV question (phone button or panel)."""
        now = dt_util.utcnow()
        self.ask[area] = {"state": "yes" if yes else "no", "at": now.isoformat(), "until": self._until_sunset(now)}
        self._save()
        self._log(area, "info", "screens_tv_yes" if yes else "screens_tv_no", None)
        self.evaluate(area, force=yes)

    @callback
    def _on_action(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        for prefix, yes in ((ACTION_YES + "_", True), (ACTION_NO + "_", False)):
            if action.startswith(prefix):
                self.answer(action[len(prefix):], yes)

    # ── moving ────────────────────────────────────────────────────────────

    @callback
    def tick(self, _now: Any = None) -> None:
        now = dt_util.utcnow()
        for entity, until in list(self.hand.items()):
            at = _parse(until)
            if at is None or at <= now:
                self.hand.pop(entity, None)
                area = all_screens(self.hass).get(entity, ("", {}))[0]
                if area:
                    self._log(area, "info", "screens_hand_end", entity)
                self._save()
        for area, ask in list(self.ask.items()):
            room = self._room(area)
            cfg = screens_cfg(room) if room else {}
            if ask.get("state") in ("asking", "silent") and has_tv(cfg) and not self._watching(cfg):
                self.ask.pop(area, None)  # the TV went off: ask again next time
                self._save()
        for area in {a for a, _i in all_screens(self.hass).values()}:
            self.evaluate(area, now=now)

    @callback
    def evaluate(self, area: str, force: bool = False, now: datetime | None = None) -> None:
        now = now or dt_util.utcnow()
        room = self._room(area)
        if room is None:
            return
        for item in screen_items(room, house_front(house_cfg(self.hass)), room_faces(self.hass, area, room)):
            want, reason, detail = self.wanted(area, room, item, now)
            self._decide(area, item, want, "resume" if force and want is not None and reason != "wind" else reason,
                         detail, now)

    def _decide(self, area: str, item: dict[str, Any], want: str | None, reason: str,
                detail: dict[str, Any], now: datetime) -> None:
        entity = item["entity_id"]
        self.reason[entity] = reason
        if reason == "wind":
            self.pending.pop(entity, None)
            last = self._wind_cmd.get(entity)
            if self._level(entity, item["kind"]) not in (None, 0) and (last is None or now - last >= CALL_WINDOW):
                self._wind_cmd[entity] = now
                self._apply(area, item, "up", reason, detail)
            elif self.applied.get(entity) != "up":
                self.applied[entity] = "up"
                self._save()
            return
        if want is None or (want == self.applied.get(entity) and reason != "resume"):
            self.pending.pop(entity, None)
            if want is not None and self._off_target(item, want, now):
                self._apply(area, item, want, reason, detail, fix=True)
            return
        g = general_cfg(self.hass)
        wait = 0.0 if reason in NOW_ACTING else _g(g, "down_min" if want == "down" else "up_min")
        pending = self.pending.get(entity)
        if pending is None or pending.get("want") != want:
            pending = self.pending[entity] = {"want": want, "since": now, "reason": reason}
        if now - pending["since"] < timedelta(minutes=wait):
            return
        self.pending.pop(entity, None)
        self._apply(area, item, want, reason, detail)

    @staticmethod
    def _target(item: dict[str, Any], want: str) -> int:
        if item["kind"] == "awning" and want == "closed":
            return 0
        return int(item["down"]) if want == "down" else 100 if want == "closed" else 0

    def _off_target(self, item: dict[str, Any], want: str, now: datetime) -> bool:
        """The periodic check: is the screen not where RoomControl put it?"""
        entity = item["entity_id"]
        last = self._checked.get(entity)
        if last is not None and now - last < CHECK_EVERY:
            return False
        self._checked[entity] = now
        called = self._call_at.get(entity)
        if called is not None and now - called < CHECK_SETTLE:
            return False
        st = self.hass.states.get(entity)
        if st is None or st.state in ("opening", "closing"):
            return False
        level = self._level(entity, item["kind"])
        if level is None or abs(level - self._target(item, want)) <= CHECK_TOLERANCE:
            return False
        fixes = self._fixes.setdefault(entity, deque())
        while fixes and now - fixes[0] >= timedelta(hours=1):
            fixes.popleft()
        if len(fixes) >= CHECK_MAX:
            return False
        fixes.append(now)
        return True

    def _level(self, entity: str, kind: str) -> int | None:
        st = self.hass.states.get(entity)
        if st is None:
            return None
        position = _num(st.attributes.get("current_position"))
        if position is not None:
            return position_to_level(kind, int(position))
        if st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        closed = st.state in ("closed", "closing")
        if kind == "awning":
            return 0 if closed else 100
        return 100 if closed else 0

    @callback
    def _apply(self, area: str, item: dict[str, Any], want: str, reason: str, detail: dict[str, Any],
               fix: bool = False) -> None:
        entity, kind = item["entity_id"], item["kind"]
        level = self._target(item, want)
        st = self.hass.states.get(entity)
        features = int(st.attributes.get("supported_features") or 0) if st is not None else 0
        calls: list[tuple[str, dict[str, Any]]] = []
        if features & SUPPORT_SET_POSITION:
            calls.append(("set_cover_position", {ATTR_ENTITY_ID: entity,
                                                 "position": level_to_position(kind, level)}))
        else:
            deploy = level > 0
            service = ("open_cover" if deploy else "close_cover") if kind == "awning" else (
                "close_cover" if deploy else "open_cover")
            calls.append((service, {ATTR_ENTITY_ID: entity}))
        if kind == "venetian" and features & SUPPORT_SET_TILT and want in ("down", "closed"):
            calls.append(("set_cover_tilt_position", {ATTR_ENTITY_ID: entity,
                                                      "tilt_position": 0 if want == "closed" else item["tilt"]}))
        self.applied[entity] = want
        self._save()
        for service, data in calls:
            context = Context()
            self._ctx.append(context.id)
            self.hass.async_create_task(self._call(service, data, context))
        self._log(area, "info", f"screens_fix_{want}" if fix else f"screens_{want}_{reason}", entity, why=reason,
                  level=level,
                  **{k: v for k, v in detail.items() if k in ("value", "unit", "temp", "limit", "kmh")})

    async def _call(self, service: str, data: dict[str, Any], context: Context) -> None:
        try:
            await self.hass.services.async_call("cover", service, data, blocking=True, context=context)
        except Exception:  # noqa: BLE001 - one screen failing must not stop the others
            _LOGGER.warning("Screens: %s on %s failed", service, data.get(ATTR_ENTITY_ID))

    # ── set by hand ───────────────────────────────────────────────────────

    @staticmethod
    @callback
    def _is_cover(event_data: Any) -> bool:
        return bool(event_data.get("domain") == "cover")

    @callback
    def _on_call(self, event: Event) -> None:
        data = event.data.get("service_data") or {}
        ids = data.get(ATTR_ENTITY_ID) or []
        ids = [ids] if isinstance(ids, str) else list(ids)
        screens = all_screens(self.hass)
        mine = event.context.id in self._ctx
        now = dt_util.utcnow()
        for entity in ids:
            if entity not in screens:
                continue
            self._call_at[entity] = now
            if not mine:
                self.set_hand(entity, "screens_hand", now)

    @callback
    def _on_state(self, event: Event[EventStateChangedData]) -> None:
        entity = event.data["entity_id"]
        if entity == _sun_entity(self.hass):
            old, new = event.data.get("old_state"), event.data.get("new_state")
            if old is not None and new is not None and old.state != new.state:
                self.tick()  # sunrise / sunset: act now
            return
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if old is None or new is None or STATE_UNAVAILABLE in (old.state, new.state) or STATE_UNKNOWN in (
                old.state, new.state):
            return
        moved = old.state != new.state or old.attributes.get("current_position") != new.attributes.get(
            "current_position")
        if not moved:
            return
        now = dt_util.utcnow()
        last = self._call_at.get(entity)
        if last is not None and now - last < CALL_WINDOW:
            return  # the move of a command (RoomControl's own, or one already counted as by hand)
        self._call_at[entity] = now  # one move = one "by hand"
        self.set_hand(entity, "screens_hand_remote", now)

    @callback
    def set_hand(self, entity: str, reason: str, now: datetime | None = None) -> None:
        now = now or dt_util.utcnow()
        screens = all_screens(self.hass)
        if entity not in screens:
            return
        area = screens[entity][0]
        until = self._until_sunset(now)
        if (sun := self.hass.states.get(_sun_entity(self.hass))) is not None:
            if sun.state == "below_horizon":
                room = self._room(area) or {}
                if (minutes := self._open_time(room)) is not None:
                    local = dt_util.as_local(now)
                    opening = local.replace(hour=minutes // 60, minute=minutes % 60, second=0, microsecond=0)
                    if opening <= local:
                        opening += timedelta(days=1)
                    until = dt_util.as_utc(opening).isoformat()
        self.hand[entity] = until
        self.applied[entity] = None  # its position is the user's now
        self.pending.pop(entity, None)
        self._save()
        self._log(area, "info", reason, entity, until=until)

    @callback
    def resume(self, area: str, entity: str | None = None) -> None:
        """ "Weer automatisch": forget what was set by hand and act now."""
        for e, (a, _i) in all_screens(self.hass).items():
            if a == area and (entity is None or e == entity):
                self.hand.pop(e, None)
                self.applied[e] = None
        if area in self.ask and self.ask[area].get("state") == "no":
            self.ask.pop(area, None)
        self._save()
        self._log(area, "info", "screens_resume", entity)
        self.evaluate(area, force=True)

    async def async_command(self, area: str, entity: str, command: str, context: Context | None = None,
                            level: int | None = None) -> None:
        """The panel's Up / Stop / Down / a level (0 up … 100 down): by hand."""
        screens = all_screens(self.hass)
        if entity not in screens or screens[entity][0] != area:
            raise ValueError("not a screen of this room")
        item = screens[entity][1]
        st = self.hass.states.get(entity)
        features = int(st.attributes.get("supported_features") or 0) if st is not None else 0
        data: dict[str, Any]
        if command == "level" and level is not None and features & SUPPORT_SET_POSITION:
            service, data = "set_cover_position", {ATTR_ENTITY_ID: entity,
                                                   "position": level_to_position(item["kind"], max(0, min(100, level)))}
        elif command == "level":
            command = "down" if (level or 0) >= 50 else "up"
            deploy = command == "down"
            service = ("open_cover" if deploy else "close_cover") if item["kind"] == "awning" else (
                "close_cover" if deploy else "open_cover")
            data = {ATTR_ENTITY_ID: entity}
        elif command == "stop":
            service, data = "stop_cover", {ATTR_ENTITY_ID: entity}
        elif command == "down" and features & SUPPORT_SET_POSITION:
            service, data = "set_cover_position", {ATTR_ENTITY_ID: entity,
                                                   "position": level_to_position(item["kind"], item["down"])}
        else:
            deploy = command == "down"
            service = ("open_cover" if deploy else "close_cover") if item["kind"] == "awning" else (
                "close_cover" if deploy else "open_cover")
            data = {ATTR_ENTITY_ID: entity}
        await self.hass.services.async_call("cover", service, data, blocking=True, context=context or Context())

    # ── for the panel ─────────────────────────────────────────────────────

    def _room(self, area: str) -> dict[str, Any] | None:
        return next((r for r in rc_data(self.hass).get("rooms", []) if r.get("area_id") == area), None)

    def _room_name(self, area: str) -> str:
        from homeassistant.helpers import area_registry as ar  # noqa: PLC0415

        entry = ar.async_get(self.hass).async_get_area(area)
        return entry.name if entry is not None else area

    def _log(self, area: str, kind: str, reason: str, entity: str | None, **detail: Any) -> None:
        entity_obj = rc_data(self.hass).get("entities", {}).get(area)
        if entity_obj is None:
            return
        if entity is not None:
            st = self.hass.states.get(entity)
            detail["device"] = (st.attributes.get("friendly_name") if st is not None else None) or entity
        try:
            entity_obj._dbg(kind, reason, item=entity, **{k: v for k, v in detail.items() if v is not None})
        except Exception:  # noqa: BLE001 - logging must never break moving
            pass

    @callback
    def status(self, area: str) -> dict[str, Any]:
        now = dt_util.utcnow()
        room = self._room(area) or {}
        g = general_cfg(self.hass)
        azimuth, elevation, down, rising = self._sun()
        items = []
        for item in screen_items(room, house_front(house_cfg(self.hass)), room_faces(self.hass, area, room)):
            entity = item["entity_id"]
            st = self.hass.states.get(entity)
            want, reason, detail = self.wanted(area, room, item, now, act=False)
            items.append({
                "entity_id": entity, "kind": item["kind"], "facing": item["facing"], "down": item["down"],
                "facing_src": item["facing_src"],
                "level": self._level(entity, item["kind"]),
                "state": st.state if st is not None else None,
                "want": want, "reason": reason, "detail": detail, "applied": self.applied.get(entity),
                "hand_until": self.hand.get(entity),
                "pending": ({"want": p["want"], "since": p["since"].isoformat()}
                            if (p := self.pending.get(entity)) else None),
                "sun_on": sun_on_window(item["facing"], azimuth, elevation, g, sun_arc(item)),
                "windows": sun_windows(self.hass, item["facing"], g, arc=sun_arc(item)),
            })
        ask = self.ask.get(area)
        return {
            "items": items, "front": house_front(house_cfg(self.hass)),
            "sun": {"azimuth": azimuth, "elevation": elevation, "down": down, "rising": rising},
            "sunny": sunny(self.hass, g, now), "wind": wind_now(self.hass, g, now),
            "heat": self.heat(room, now) if room else None,
            "tv": {"entity": next(iter(tv_players(screens_cfg(room))), None),
                   "on": self._watching(screens_cfg(room)),
                   "sources": self._tv_sources(screens_cfg(room))},
            "ask": ask,
        }


@callback
def sun_windows(hass: HomeAssistant, facing: float, cfg: dict[str, Any],
                day: datetime | None = None, arc: tuple[float, float] | None = None) -> list[list[str]]:
    """When the sun is on a window today: [["10:40", "15:20"], ...] (local time)."""
    try:
        from astral.sun import azimuth as astral_azimuth, elevation as astral_elevation  # noqa: PLC0415

        from homeassistant.helpers.sun import get_astral_location  # noqa: PLC0415

        location, _elev = get_astral_location(hass)
    except Exception:  # noqa: BLE001 - no location: no forecast
        return []
    start = dt_util.start_of_local_day(day)
    out: list[list[str]] = []
    began: datetime | None = None
    step = timedelta(minutes=10)
    for i in range(0, 24 * 6 + 1):
        at = start + step * i
        try:
            on = sun_on_window(facing, float(astral_azimuth(location.observer, at)),
                               float(astral_elevation(location.observer, at)), cfg, arc)
        except Exception:  # noqa: BLE001
            on = False
        if on and began is None:
            began = at
        elif not on and began is not None:
            out.append([dt_util.as_local(began).strftime("%H:%M"), dt_util.as_local(at).strftime("%H:%M")])
            began = None
    return out
