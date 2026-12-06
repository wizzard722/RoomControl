"""Unusual use ("Afwijkend verbruik"): a message when the house or a device uses more than it normally does.

Three checks, each on what RoomControl already measures:

- base: the house's base load (energy_meter nights, 03:00–05:00) is NIGHTS
  nights in a row more than "base_w" W above the median of the nights in the
  four weeks before (at least MIN_REF nights). The message lists the metered
  parts that use more at night since then ("what is new"). Checked once a day
  after CHECK_HOUR.
- standby: a metered device (device_learning) uses more at rest than it
  learned: its standby every day of the last STANDBY_DAYS days at least
  "standby_w" W and STANDBY_PCT % above the median of the four weeks before
  (a snapshot per day is kept here, MIN_REF days needed).
- rest: what RoomControl cannot assign to a room ("niet toegewezen", house
  minus rooms minus car) is REST_HOURS full hours in a row more than "rest_w"
  W above the median of that hour in the four weeks before, and above that
  hour's highest-but-few (p90). At most one message a day.

Against false alarms: enough history first, a margin in watts and a
percentage, several nights / days / hours in a row, and one message per
episode (it only comes back after the use was normal again). Devices can be
muted one by one.

General setting "unusual":
 {"on": bool (default on),
  "base": bool, "base_w": W (default 50), "nights": n (default 3),
  "standby": bool, "standby_w": W (default 10),
  "rest": bool, "rest_w": W (default 300),
  "mute": ["<area>|<part key>", …]}
Messages go where the device messages go (general setting "device_notify").
Kept in .storage/roomcontrol.unusual.
"""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
from statistics import median
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .data import rc_data

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = "roomcontrol.unusual"
SETTING = "unusual"
CHECK_HOUR = 6  # local hour from which last night counts as complete
NIGHT_MIN_N = 20  # energy ticks a night needs to count
REF_DAYS = 28
MIN_REF = 10  # nights / days of history before a check can warn
NIGHTS = 3
BASE_W = 50.0
STANDBY_DAYS = 7
STANDBY_W = 10.0
STANDBY_PCT = 50.0
STANDBY_KEEP = REF_DAYS + STANDBY_DAYS + 2
REST_W = 300.0
REST_HOURS = 2
PART_MIN_W = 5.0  # a part counts as "new on" from this many W more at night
PARTS_MAX = 3
MONTH_H = 24 * 30

_TEXT: dict[str, dict[str, str]] = {
    "nl": {
        "title": "Afwijkend verbruik",
        "base": "Het sluipverbruik is {n} nachten op rij hoger dan normaal: {w} W 's nachts, normaal {ref} W (+{d} W{eur}).",
        "base_new": " Sindsdien meer: {list}.",
        "base_unknown": " RoomControl ziet niet welk apparaat het is: het zit in het niet-toegewezen verbruik.",
        "standby": "{name} gebruikt al een week meer in rust: {w} W, normaal {ref} W (+{d} W{eur}).",
        "rest": "Het verbruik dat RoomControl niet aan een ruimte kan toewijzen is al {h} uur hoger dan normaal: {w} W, normaal {ref} W. Staat er iets aan zonder meter?",
        "eur": ", ongeveer € {eur} per maand",
    },
    "en": {
        "title": "Unusual use",
        "base": "The base load has been higher than normal for {n} nights in a row: {w} W at night, normally {ref} W (+{d} W{eur}).",
        "base_new": " Using more since then: {list}.",
        "base_unknown": " RoomControl cannot see which device it is: it is in the unassigned use.",
        "standby": "{name} has used more at rest for a week: {w} W, normally {ref} W (+{d} W{eur}).",
        "rest": "The use RoomControl cannot assign to a room has been higher than normal for {h} hours: {w} W, normally {ref} W. Is something on without a meter?",
        "eur": ", about € {eur} a month",
    },
}


def _lang(hass: HomeAssistant) -> str:
    return "nl" if (hass.config.language or "").lower().startswith("nl") else "en"


def unusual_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = rc_data(hass).get("settings", {}).get(SETTING)
    return cfg if isinstance(cfg, dict) else {}


def _num(cfg: dict[str, Any], key: str, default: float) -> float:
    value = cfg.get(key)
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else default


def _p90(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(0.9 * (len(ordered) - 1))))]


def _w(value: float) -> str:
    return str(int(round(value)))


class Unusual:
    """Runs the three checks every 10 minutes and remembers what it warned about."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORAGE_KEY)
        self.data: dict[str, Any] = {}
        self._unsub: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        data = await self._store.async_load()
        self.data = data if isinstance(data, dict) else {}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: self.data, 30)

    @callback
    def start(self) -> None:
        self._unsub = async_track_time_interval(self.hass, self._tick, timedelta(minutes=10))

    @callback
    def stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    # ── helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _muted(key: str, cfg: dict[str, Any]) -> bool:
        return key in (cfg.get("mute") or [])

    def _eur(self, watts: float, lang: str) -> str:
        from .tariff import buy_now  # noqa: PLC0415

        price = buy_now(self.hass)
        if price is None:
            return ""
        eur = f"{watts / 1000 * MONTH_H * price:.2f}"
        return _TEXT[lang]["eur"].format(eur=eur.replace(".", "," if lang == "nl" else "."))

    def _send(self, kind: str, message: str, key: str = "house", name: str | None = None) -> None:
        last = self.data.setdefault("last", [])
        last.insert(0, {"at": dt_util.utcnow().isoformat(), "kind": kind, "text": message})
        del last[10:]
        self._save()
        watch = rc_data(self.hass).get("device_watch")
        if watch is None:
            return
        lang = _lang(self.hass)
        watch._send(key, f"unusual_{kind}", message, title=_TEXT[lang]["title"], name=name or _TEXT[lang]["title"])

    # ── the checks ─────────────────────────────────────────────────────────

    @callback
    def _tick(self, _now: Any = None) -> None:
        self.check(dt_util.utcnow())

    def check(self, now: datetime) -> list[str]:
        """Run what is due; returns the kinds that sent a message."""
        from .const import energy_enabled  # noqa: PLC0415

        cfg = unusual_cfg(self.hass)
        if not energy_enabled(self.hass) or cfg.get("on") is False:
            return []
        local = dt_util.as_local(now)
        out: list[str] = []
        today = local.strftime("%Y-%m-%d")
        if local.hour >= CHECK_HOUR and self.data.get("checked") != today:
            self.data["checked"] = today
            self._snapshot(today)
            if cfg.get("base") is not False and self.check_base(local, cfg):
                out.append("base")
            if cfg.get("standby") is not False:
                out += ["standby"] * self.check_standby(local, cfg)
            self._save()
        hour_key = local.strftime("%Y-%m-%dT%H")
        if cfg.get("rest") is not False and self.data.get("rest_hour") != hour_key:
            self.data["rest_hour"] = hour_key
            if self.check_rest(local, cfg):
                out.append("rest")
        return out

    def _nights(self) -> dict[str, dict[str, Any]]:
        meter = rc_data(self.hass).get("meter")
        nights = getattr(meter, "nights", None) or {}
        return {k: v for k, v in nights.items() if isinstance(v, dict) and v.get("n", 0) >= NIGHT_MIN_N}

    def base_state(self, local: datetime, cfg: dict[str, Any]) -> dict[str, Any] | None:
        """The last nights against the four weeks before (None: not enough nights yet)."""
        n = int(_num(cfg, "nights", NIGHTS))
        nights = self._nights()
        days = [(local.date() - timedelta(days=i)).isoformat() for i in range(n)]
        if not all(d in nights for d in days):
            return None
        first = local.date() - timedelta(days=n - 1)
        ref_days = [(first - timedelta(days=i)).isoformat() for i in range(1, REF_DAYS + 1)]
        ref_nights = [nights[d] for d in ref_days if d in nights]
        if len(ref_nights) < MIN_REF:
            return None
        ref = median(float(v["house"]) for v in ref_nights)
        recent = [float(nights[d]["house"]) for d in days]
        # what uses more at night now: parts averaged over the recent nights against the reference nights
        names: dict[str, str] = {}
        def avg(group: list[dict[str, Any]]) -> dict[str, float]:
            acc: dict[str, float] = {}
            for v in group:
                for k, w in (v.get("parts") or {}).items():
                    acc[k] = acc.get(k, 0.0) + float(w)
                    names[k] = (v.get("names") or {}).get(k, k)
            return {k: w / len(group) for k, w in acc.items()}
        now_parts, ref_parts = avg([nights[d] for d in days]), avg(ref_nights)
        more = sorted(((k, w - ref_parts.get(k, 0.0)) for k, w in now_parts.items()
                       if w - ref_parts.get(k, 0.0) >= PART_MIN_W and not self._muted(k, cfg)), key=lambda kv: -kv[1])
        return {"ref": round(ref, 1), "recent": [round(w, 1) for w in recent], "ref_nights": len(ref_nights),
                "more": [{"key": k, "name": names.get(k, k), "watts": round(d, 1)} for k, d in more[:PARTS_MAX]]}

    def check_base(self, local: datetime, cfg: dict[str, Any]) -> bool:
        state = self.base_state(local, cfg)
        if state is None:
            return False
        margin = _num(cfg, "base_w", BASE_W)
        ref, recent = state["ref"], state["recent"]
        if recent[0] <= ref + margin / 2:
            self.data.pop("base_alert", None)  # back to normal: a new episode may warn again
        if self.data.get("base_alert") or not all(w > ref + margin for w in recent):
            return False
        self.data["base_alert"] = local.date().isoformat()
        lang = _lang(self.hass)
        t = _TEXT[lang]
        now_w = sum(recent) / len(recent)
        msg = t["base"].format(n=len(recent), w=_w(now_w), ref=_w(ref), d=_w(now_w - ref), eur=self._eur(now_w - ref, lang))
        if state["more"]:
            msg += t["base_new"].format(list=", ".join(f"{p['name']} (+{_w(p['watts'])} W)" for p in state["more"]))
        else:
            msg += t["base_unknown"]
        self._send("base", msg)
        return True

    def _snapshot(self, today: str) -> None:
        """Each device's learned standby today (kept STANDBY_KEEP days)."""
        learning = rc_data(self.hass).get("device_learning")
        sb: dict[str, dict[str, float]] = self.data.setdefault("sb", {})
        cut = (dt_util.parse_date(today) or dt_util.now().date()) - timedelta(days=STANDBY_KEEP)
        for key, learner in (getattr(learning, "learners", None) or {}).items():
            value = learner.data.get("standby")
            if isinstance(value, (int, float)):
                sb.setdefault(key, {})[today] = round(float(value), 1)
        for key in list(sb):
            sb[key] = {d: w for d, w in sb[key].items() if d >= cut.isoformat()}
            if not sb[key] or key not in (getattr(learning, "learners", None) or {}):
                sb.pop(key)

    def standby_state(self, key: str, local: datetime) -> dict[str, Any] | None:
        days = (self.data.get("sb") or {}).get(key) or {}
        recent_days = [(local.date() - timedelta(days=i)).isoformat() for i in range(STANDBY_DAYS)]
        if not all(d in days for d in recent_days):
            return None
        first = local.date() - timedelta(days=STANDBY_DAYS - 1)
        ref_vals = [days[d] for i in range(1, REF_DAYS + 1) if (d := (first - timedelta(days=i)).isoformat()) in days]
        if len(ref_vals) < MIN_REF:
            return None
        return {"ref": round(median(ref_vals), 1), "low": min(days[d] for d in recent_days), "now": days[recent_days[0]]}

    def check_standby(self, local: datetime, cfg: dict[str, Any]) -> int:
        learning = rc_data(self.hass).get("device_learning")
        names = getattr(learning, "names", None) or {}
        margin = _num(cfg, "standby_w", STANDBY_W)
        alerts: dict[str, str] = self.data.setdefault("sb_alert", {})
        lang = _lang(self.hass)
        sent = 0
        for key in list((self.data.get("sb") or {})):
            state = self.standby_state(key, local)
            if state is None or self._muted(key, cfg):
                continue
            ref, low, now_w = state["ref"], state["low"], state["now"]
            limit = max(ref + margin, ref * (1 + STANDBY_PCT / 100))
            if now_w <= ref + (limit - ref) / 2:
                alerts.pop(key, None)
            if alerts.get(key) or low < limit:
                continue
            alerts[key] = local.date().isoformat()
            name = names.get(key, key)
            self._send("standby", _TEXT[lang]["standby"].format(
                name=name, w=_w(now_w), ref=_w(ref), d=_w(now_w - ref), eur=self._eur(now_w - ref, lang)), key=key, name=name)
            sent += 1
        return sent

    def rest_state(self, local: datetime) -> list[dict[str, Any]] | None:
        """The last REST_HOURS full hours: unassigned use against that hour in the four weeks before."""
        meter = rc_data(self.hass).get("meter")
        days: dict[str, Any] = getattr(meter, "days", None) or {}
        out = []
        for back in range(1, REST_HOURS + 1):
            t = local - timedelta(hours=back)
            hrs = (days.get(t.strftime("%Y-%m-%d")) or {}).get("hours") or {}
            rest = hrs.get("rest")
            if not isinstance(rest, list) or len(rest) != 24 or t.hour in ((days.get(t.strftime("%Y-%m-%d")) or {}).get("filled") or []):
                return None
            ref_vals = []
            for i in range(1, REF_DAYS + 1):
                r = ((days.get((t - timedelta(days=i)).strftime("%Y-%m-%d")) or {}).get("hours") or {}).get("rest")
                if isinstance(r, list) and len(r) == 24:
                    ref_vals.append(float(r[t.hour]) * 1000)
            if len(ref_vals) < MIN_REF:
                return None
            out.append({"hour": t.hour, "watts": float(rest[t.hour]) * 1000, "ref": median(ref_vals), "p90": _p90(ref_vals)})
        return out

    def check_rest(self, local: datetime, cfg: dict[str, Any]) -> bool:
        if self.data.get("rest_sent") == local.date().isoformat():
            return False
        hours = self.rest_state(local)
        if hours is None:
            return False
        margin = _num(cfg, "rest_w", REST_W)
        if not all(h["watts"] > h["ref"] + margin and h["watts"] > h["p90"] for h in hours):
            return False
        self.data["rest_sent"] = local.date().isoformat()
        self._save()
        lang = _lang(self.hass)
        now_w = sum(h["watts"] for h in hours) / len(hours)
        ref = sum(h["ref"] for h in hours) / len(hours)
        self._send("rest", _TEXT[lang]["rest"].format(h=len(hours), w=_w(now_w), ref=_w(ref)))
        return True

    # ── for the panel ──────────────────────────────────────────────────────

    def status(self) -> dict[str, Any]:
        """What the checks see now, the devices that can be muted, and the last messages."""
        cfg = unusual_cfg(self.hass)
        local = dt_util.as_local(dt_util.utcnow())
        learning = rc_data(self.hass).get("device_learning")
        names = getattr(learning, "names", None) or {}
        # Before CHECK_HOUR last night is not complete yet: look from yesterday.
        base_at = local if local.hour >= CHECK_HOUR else local - timedelta(days=1)
        base = self.base_state(base_at, cfg)
        devices = []
        for key in sorted(getattr(learning, "learners", None) or {}, key=lambda k: str(names.get(k, k)).lower()):
            state = self.standby_state(key, local) or self.standby_state(key, local - timedelta(days=1))
            learner = learning.learners[key] if learning is not None else None
            devices.append({"key": key, "name": names.get(key, key), "muted": self._muted(key, cfg),
                            "standby": learner.data.get("standby") if learner is not None else None,
                            "ref": state["ref"] if state else None, "alert": bool((self.data.get("sb_alert") or {}).get(key))})
        return {"base": base, "base_alert": self.data.get("base_alert"), "devices": devices,
                "rest_sent": self.data.get("rest_sent"), "last": self.data.get("last") or []}
