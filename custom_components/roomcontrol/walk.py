"""Walk-ahead light ("Licht vooruit"): light the room you are about to walk into.

RoomControl learns from the rooms' own motion sensors which room people walk
into after entering a room, and with enough data also from where they came
(the direction): on the landing at night, coming from the bedroom, most walk on
to the bathroom; coming from the bathroom, back to the bedroom.

Learning (store "roomcontrol.walk"):
- an "entry" into a room is motion starting there after ENTRY_GAP seconds
  without a start there;
- an entry into B within WINDOW seconds after an entry into another room A
  counts as A → B (when the layout (Indeling) gives A neighbours, only those
  count, so two people in two places don't make a route);
- the room before A (entered at most PREV_WINDOW seconds before A) makes the
  direction: Z > A → B;
- per day part ("day" 07–18, "evening" 18–23, "night" 23–07); with fewer than
  MIN_N entries in a day part all parts are counted together.
At the first start the motion history of Home Assistant's recorder (up to
BOOT_DAYS days) is replayed, so it does not start from nothing.

Acting, per room that has the room option "walk_ahead": {"on": bool,
"min": 60 (%), "night_only": bool}: an entry into a room A whose learned chance
to walk on into this room is at least "min" switches this room's motion lamps
on early (the room decides itself: dark enough, someone home, its Dim level and
learned brightness — exactly as for motion). Without motion here within HOLD
seconds they go off again (a "miss"); motion in time is a "hit". A door with a
sensor between two rooms (layout link) that opens right after motion on one
side lights the other side the same way (no learning needed).
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .data import rc_data
from .const import DOMAIN, SIGNAL_CONFIG_UPDATED

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.walk"
CONF_WALK_AHEAD = "walk_ahead"
ENTRY_GAP = 120  # s without a motion start: the next start is an entry
WINDOW = 30  # s: an entry this soon after another room's entry is a walk between them
PREV_WINDOW = 120  # s: the room before (direction)
DOOR_WINDOW = 60  # s: motion on one side this recently, then the door opens
MIN_N = 6  # entries before a chance counts (per day part / direction)
DEFAULT_MIN = 60  # %
HOLD = 45  # s for motion in the room lit ahead
BOOT_DAYS = 10
BANDS = ("day", "evening", "night")
MOTION_ON = ("on", "detected", "occupied", "home")
DOOR_OPEN = ("on", "open")


def band_of(local: datetime) -> str:
    h = local.hour
    if 7 <= h < 18:
        return "day"
    if 18 <= h < 23:
        return "evening"
    return "night"


def walk_cfg(room: dict[str, Any] | None) -> dict[str, Any]:
    cfg = (room or {}).get(CONF_WALK_AHEAD)
    return cfg if isinstance(cfg, dict) else {}


class WalkModel:
    """Counts entries and walks; pure data, no Home Assistant."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        data = data or {}
        self.n: dict[str, dict[str, int]] = data.get("n") or {}
        self.trans: dict[str, dict[str, dict[str, int]]] = data.get("trans") or {}
        self.n2: dict[str, dict[str, int]] = data.get("n2") or {}
        self.trans2: dict[str, dict[str, dict[str, int]]] = data.get("trans2") or {}
        self.stats: dict[str, dict[str, int]] = data.get("stats") or {}
        self.since: str | None = data.get("since")
        self.booted: bool = bool(data.get("booted"))
        self.last_start: dict[str, float] = {}  # area → last motion start (s)
        self.entries: list[tuple[str, float]] = []  # recent entries (area, t), newest last

    def as_dict(self) -> dict[str, Any]:
        return {"n": self.n, "trans": self.trans, "n2": self.n2, "trans2": self.trans2,
                "stats": self.stats, "since": self.since, "booted": self.booted}

    def motion_start(self, area: str, t: float, band: str, neighbours: list[str] | None = None) -> tuple[str | None, bool]:
        """A motion start in `area` at t. Returns (the room before, entry?)."""
        last = self.last_start.get(area)
        self.last_start[area] = t
        if last is not None and t - last < ENTRY_GAP:
            return None, False  # still the same visit
        if self.since is None:
            self.since = dt_util.utc_from_timestamp(t).isoformat()
        before = next(((a, ta) for a, ta in reversed(self.entries) if a != area), None)
        if before is not None and t - before[1] <= WINDOW and (not neighbours or before[0] in neighbours):
            a = before[0]
            self._add(self.trans.setdefault(a, {}).setdefault(band, {}), area)
            prev = self._prev(a, before[1])
            if prev is not None:
                self._add(self.trans2.setdefault(f"{prev}>{a}", {}).setdefault(band, {}), area)
        prev_here = self._prev(area, t)
        self.n.setdefault(area, {})[band] = self.n.get(area, {}).get(band, 0) + 1
        if prev_here is not None:
            key = f"{prev_here}>{area}"
            self.n2.setdefault(key, {})[band] = self.n2.get(key, {}).get(band, 0) + 1
        self.entries.append((area, t))
        self.entries = [(a, ta) for a, ta in self.entries if t - ta <= PREV_WINDOW + WINDOW][-10:]
        return prev_here, True

    def _prev(self, area: str, t: float) -> str | None:
        """The room entered before `area` (entered at t), within PREV_WINDOW."""
        for a, ta in reversed(self.entries):
            if ta >= t:
                continue
            if a == area:
                return None
            return a if t - ta <= PREV_WINDOW else None
        return None

    @staticmethod
    def _add(counts: dict[str, int], area: str) -> None:
        counts[area] = counts.get(area, 0) + 1

    @staticmethod
    def _chance(n: dict[str, int], trans: dict[str, dict[str, int]], band: str, to: str) -> tuple[float, int] | None:
        if n.get(band, 0) >= MIN_N:
            return trans.get(band, {}).get(to, 0) / n[band], n[band]
        total = sum(n.values())
        if total >= MIN_N:
            return sum(t.get(to, 0) for t in trans.values()) / total, total
        return None

    def chance(self, area: str, to: str, band: str, prev: str | None = None) -> tuple[float, int, bool] | None:
        """(chance, entries it is based on, with direction) of walking from area into `to`."""
        if prev is not None:
            key = f"{prev}>{area}"
            if (c := self._chance(self.n2.get(key, {}), self.trans2.get(key, {}), band, to)) is not None:
                return min(1.0, c[0]), c[1], True
        if (c := self._chance(self.n.get(area, {}), self.trans.get(area, {}), band, to)) is not None:
            return min(1.0, c[0]), c[1], False
        return None

    def targets(self, area: str) -> set[str]:
        out: set[str] = set()
        for counts in self.trans.get(area, {}).values():
            out.update(counts)
        return out

    def routes(self, area: str) -> dict[str, list[dict[str, Any]]]:
        """For the panel: walks out of and into `area`, per day part."""
        out: list[dict[str, Any]] = []
        into: list[dict[str, Any]] = []
        for band in BANDS:
            n = self.n.get(area, {}).get(band, 0)
            for to, k in sorted(self.trans.get(area, {}).get(band, {}).items(), key=lambda x: -x[1]):
                out.append({"to": to, "band": band, "n": n, "k": k, "pct": round(100 * k / n) if n else None})
            for src, bands in self.trans.items():
                if src == area:
                    continue
                k = bands.get(band, {}).get(area, 0)
                if k:
                    m = self.n.get(src, {}).get(band, 0)
                    into.append({"from": src, "band": band, "n": m, "k": k, "pct": round(100 * k / m) if m else None})
        dirs: list[dict[str, Any]] = []
        for key, bands in self.trans2.items():
            prev, _, mid = key.partition(">")
            if mid != area:
                continue
            for band, counts in bands.items():
                n = self.n2.get(key, {}).get(band, 0)
                for to, k in counts.items():
                    dirs.append({"from": prev, "to": to, "band": band, "n": n, "k": k,
                                 "pct": round(100 * k / n) if n else None})
        dirs.sort(key=lambda d: (-(d["pct"] or 0), d["band"]))
        result: dict[str, Any] = {"out": out, "into": into, "dirs": dirs[:12],
                "entries": sum(self.n.get(area, {}).values()), "stats": self.stats.get(area, {})}
        return result

    def forget(self, area: str | None = None) -> None:
        if area is None:
            self.n, self.trans, self.n2, self.trans2, self.stats = {}, {}, {}, {}, {}
            self.since = None
            return
        self.n.pop(area, None)
        self.trans.pop(area, None)
        for bands in self.trans.values():
            for counts in bands.values():
                counts.pop(area, None)
        for key in [k for k in self.n2 if area in k.split(">")]:
            self.n2.pop(key, None)
        for key in [k for k in self.trans2 if area in k.split(">")]:
            self.trans2.pop(key, None)
        for bands in self.trans2.values():
            for counts in bands.values():
                counts.pop(area, None)
        self.stats.pop(area, None)


class Walk:
    """Follows the rooms' motion sensors and the layout's door sensors."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORAGE_KEY)
        self.model = WalkModel()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._track: CALLBACK_TYPE | None = None
        self._sensor_room: dict[str, str] = {}
        self._door_link: dict[str, tuple[str, str]] = {}
        self._last_motion: dict[str, float] = {}

    async def async_load(self) -> None:
        self.model = WalkModel(await self._store.async_load() or {})

    def _save(self) -> None:
        self._store.async_delay_save(self.model.as_dict, 120)

    @callback
    def start(self) -> None:
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync))
        self._sync()

    @callback
    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._track is not None:
            self._track()
            self._track = None

    def _rooms(self) -> list[dict[str, Any]]:
        return [r for r in rc_data(self.hass).get("rooms", []) if r.get("area_id")]

    @callback
    def _sync(self, *_: Any) -> None:
        from .rooms import SETTING_LAYOUT, room_motion_sensors  # noqa: PLC0415

        self._sensor_room = {}
        for room in self._rooms():
            if room.get("hidden"):
                continue
            for sensor in room_motion_sensors(room):
                self._sensor_room.setdefault(sensor, room["area_id"])
        self._door_link = {}
        layout = rc_data(self.hass).get("settings", {}).get(SETTING_LAYOUT) or {}
        for link in layout.get("links") or []:
            if isinstance(link, dict) and link.get("sensor") and link.get("a") and link.get("b"):
                self._door_link[link["sensor"]] = (link["a"], link["b"])
        if self._track is not None:
            self._track()
        entities = sorted(set(self._sensor_room) | set(self._door_link))
        self._track = async_track_state_change_event(self.hass, entities, self._on_change) if entities else None

    def _neighbours(self, area: str) -> list[str]:
        from .rooms import room_neighbours  # noqa: PLC0415

        try:
            return [n["area_id"] for n in room_neighbours(self.hass, area)]
        except Exception:  # noqa: BLE001
            return []

    @callback
    def _on_change(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if new is None:
            return
        entity = new.entity_id
        t = new.last_changed.timestamp()
        if entity in self._door_link:
            if new.state in DOOR_OPEN and (old is None or old.state not in DOOR_OPEN):
                self._door_opened(*self._door_link[entity], t)
            if entity not in self._sensor_room:
                return
        area = self._sensor_room.get(entity)
        if area is None or new.state not in MOTION_ON or (old is not None and old.state in MOTION_ON):
            return
        self._last_motion[area] = t
        band = band_of(dt_util.as_local(new.last_changed))
        prev, entry = self.model.motion_start(area, t, band, self._neighbours(area))
        if not entry:
            return
        self._save()
        self._hit(area)
        self._ahead_from(area, prev, band)

    @callback
    def _hit(self, area: str) -> None:
        light = self._light(area)
        if light is not None and hasattr(light, "walk_motion"):
            light.walk_motion()

    def _light(self, area: str) -> Any:
        return rc_data(self.hass).get("entities", {}).get(area)

    @callback
    def _ahead_from(self, area: str, prev: str | None, band: str) -> None:
        rooms = {r["area_id"]: r for r in self._rooms()}
        candidates = set(self.model.targets(area)) | set(self._neighbours(area))
        for to in candidates:
            cfg = walk_cfg(rooms.get(to))
            if to == area or not cfg.get("on"):
                continue
            if cfg.get("night_only") and band != "night":
                continue
            found = self.model.chance(area, to, band, prev)
            if found is None:
                continue
            chance, n, directed = found
            minimum = cfg.get("min") if isinstance(cfg.get("min"), (int, float)) else DEFAULT_MIN
            if chance * 100 < (minimum or 0):
                continue
            self.light_ahead(to, area, round(chance * 100), "direction" if directed else "route", prev)

    @callback
    def _door_opened(self, a: str, b: str, t: float) -> None:
        rooms = {r["area_id"]: r for r in self._rooms()}
        recent = {x for x in (a, b) if t - self._last_motion.get(x, 0) <= DOOR_WINDOW}
        if len(recent) != 1:
            return
        src = recent.pop()
        to = b if src == a else a
        cfg = walk_cfg(rooms.get(to))
        if not cfg.get("on"):
            return
        if cfg.get("night_only") and band_of(dt_util.as_local(dt_util.utc_from_timestamp(t))) != "night":
            return
        self.light_ahead(to, src, None, "door", None)

    @callback
    def light_ahead(self, to: str, src: str, pct: int | None, why: str, prev: str | None) -> bool:
        light = self._light(to)
        if light is None or not hasattr(light, "walk_ahead"):
            return False
        return bool(light.walk_ahead(src, pct, why, prev))

    @callback
    def result(self, area: str, hit: bool) -> None:
        """The room lit ahead saw motion in time (hit) or not (miss)."""
        stats = self.model.stats.setdefault(area, {"n": 0, "hit": 0})
        stats["n"] = stats.get("n", 0) + 1
        stats["hit"] = stats.get("hit", 0) + (1 if hit else 0)
        self._save()

    # ── start: learn from the recorder's history ──────────────────────────

    async def async_boot(self) -> None:
        """Replay the recorder's motion history once (first start)."""
        if self.model.booted or not self._sensor_room:
            return
        try:
            from homeassistant.components.recorder import history
            from homeassistant.helpers.recorder import get_instance  # noqa: PLC0415

            end = dt_util.utcnow()
            start = end - timedelta(days=BOOT_DAYS)
            sensors = list(self._sensor_room)
            states = await get_instance(self.hass).async_add_executor_job(
                lambda: history.get_significant_states(self.hass, start, end, sensors, significant_changes_only=False)
            )
        except Exception as err:  # noqa: BLE001 - no recorder, no history: learn live
            _LOGGER.debug("Walk: no history (%s)", err)
            self.model.booted = True
            return
        events: list[tuple[float, str]] = []
        for sensor, items in (states or {}).items():
            prev_on = None
            for st in items:
                state = getattr(st, "state", None) if not isinstance(st, dict) else st.get("state")
                changed = getattr(st, "last_changed", None) if not isinstance(st, dict) else dt_util.parse_datetime(str(st.get("last_changed")))
                if changed is None:
                    continue
                on = state in MOTION_ON
                if on and prev_on is False:
                    events.append((changed.timestamp(), sensor))
                prev_on = on
        events.sort()
        live = self.model
        boot = WalkModel(live.as_dict())
        for t, sensor in events:
            area = self._sensor_room.get(sensor)
            if area:
                boot.motion_start(area, t, band_of(dt_util.as_local(dt_util.utc_from_timestamp(t))), self._neighbours(area))
        boot.booted = True
        boot.last_start, boot.entries = live.last_start, live.entries
        self.model = boot
        self._save()
        _LOGGER.debug("Walk: learned from %d motion starts in the history", len(events))

    def status(self, area: str) -> dict[str, Any]:
        return {**self.model.routes(area), "since": self.model.since, "booted": self.model.booted}

    def forget(self, area: str | None = None) -> None:
        self.model.forget(area)
        self._save()
