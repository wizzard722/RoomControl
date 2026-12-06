"""Using your own sun after net metering ends ("Zon zelf gebruiken").

From 1 January 2027 a kWh sent back to the grid only earns the bare market
price (minus feed-in costs), while a kWh used at home still saves the full
price with taxes. This module tells when power is best used:

- a "good moment" now (binary sensor "Goed moment voor stroom" on the General
  device, and the home page): the sun gives more than the house uses (the real
  surplus over the phases, else the expected one), the price is negative, or
  it is one of the cheapest quarters of the coming day;
- the sun stretches of the coming day: expected sun (solar_forecast.py) minus
  the house's expected use per hour (energy_meter.use_profile, else the base
  load), where at least "min_w" is left;
- start advice per device with a learned program that RoomControl does not
  switch itself: WashData devices (washdata.py) and metered switches whose
  kind is "task" with a recognised program (device_learning.py). For each
  the best start in the coming day (sun first, then price), what it costs
  then and now, and the share from the sun;
- plug-in advice for the car while it is not plugged in: the best time to
  plug in before it is needed (need.py), with the sun surplus or the saving.

Advice only: nothing is switched here (Planning and the energy rules do
that). With "notify" on, one message a day when a good sun stretch starts
and there is something to start, on the channels of "device_notify".

Inside the general setting "energy":
 "solar_use": {"min_w": 300,      # surplus that counts as a good moment (W)
               "notify": false}   # the daily message
"""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
import math
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .data import rc_data

if TYPE_CHECKING:
    from .planner import Planner

_LOGGER = logging.getLogger(__name__)

DEFAULT_MIN_W = 300
HORIZON = timedelta(hours=24)
CHEAP_SHARE = 0.25  # the cheapest quarter of the coming day's prices counts as cheap
CHEAP_SPREAD = 0.02  # € per kWh between cheapest and dearest before "cheap" means anything
MIN_SAVING = 0.05  # € a run must save before advising to wait
RECENT = timedelta(hours=3)  # ran this recently: no advice
CACHE = timedelta(seconds=60)
NOTIFICATION_ID = f"{DOMAIN}_solar_use"

_TEXT: dict[str, dict[str, str]] = {
    "nl": {
        "title": "Goed moment voor stroom",
        "sun": "Er is nu {w} zonnestroom over tot {end}.",
        "start": "Start nu: {items}.",
        "plug": "Steek {car} nu in.",
        "car": "de auto",
    },
    "en": {
        "title": "Good moment to use power",
        "sun": "There is {w} of solar power to spare until {end}.",
        "start": "Start now: {items}.",
        "plug": "Plug in {car} now.",
        "car": "the car",
    },
}


def _lang(hass: HomeAssistant) -> str:
    return "nl" if (hass.config.language or "").lower().startswith("nl") else "en"


def _num(value: Any, default: float) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def settings(hass: HomeAssistant) -> dict[str, Any]:
    """The "solar_use" part of the energy settings, with defaults."""
    raw = (rc_data(hass).get("settings", {}).get("energy") or {}).get("solar_use")
    conf: dict[str, Any] = raw if isinstance(raw, dict) else {}
    return {"min_w": max(0.0, _num(conf.get("min_w"), DEFAULT_MIN_W)), "notify": conf.get("notify") is True}


def use_kw_at(profile: dict[str, Any] | None, when: datetime, base_kw: float) -> float:
    """The house's expected use (kW) in the local hour of `when`."""
    kw = (profile or {}).get("kw")
    if isinstance(kw, list) and len(kw) == 24:
        value = kw[dt_util.as_local(when).hour]
        if isinstance(value, (int, float)):
            return float(value)
    return base_kw


def with_surplus(rows: list[dict[str, Any]], profile: dict[str, Any] | None, base_kw: float) -> list[dict[str, Any]]:
    """Quarters (planner.quarters) with the house's expected use and what the sun leaves over."""
    out = []
    for r in rows:
        use = use_kw_at(profile, r["start"], base_kw)
        out.append({**r, "use_kw": use, "surplus_kw": max(0.0, (r.get("sun_kw") or 0.0) - use)})
    return out


def windows(rows: list[dict[str, Any]], min_kw: float) -> list[dict[str, Any]]:
    """Unbroken stretches where the expected surplus is at least `min_kw`."""
    out: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    for r in [*rows, None]:
        if r is not None and (r["surplus_kw"] >= min_kw if min_kw > 0 else r["surplus_kw"] > 0):
            if cur and cur[-1]["end"] != r["start"]:
                out.append(_window(cur))
                cur = []
            cur.append(r)
            continue
        if cur:
            out.append(_window(cur))
            cur = []
    return out


def _window(rows: list[dict[str, Any]]) -> dict[str, Any]:
    kw = [r["surplus_kw"] for r in rows]
    return {"start": rows[0]["start"], "end": rows[-1]["end"], "avg_kw": sum(kw) / len(kw),
            "max_kw": max(kw), "kwh": sum(kw) / 4}


def cheap_level(rows: list[dict[str, Any]]) -> float | None:
    """The price at or below which a quarter counts as cheap, or None (flat or unknown prices)."""
    prices = sorted(r["buy"] for r in rows if r.get("buy") is not None)
    if len(prices) < 4 or prices[-1] - prices[0] < CHEAP_SPREAD:
        return None
    level = prices[int(len(prices) * CHEAP_SHARE)]
    return float(level) if level < prices[len(prices) // 2] else None  # mostly the same price: nothing is cheap


def run_cost(rows: list[dict[str, Any]], kw: float, hours: float) -> dict[str, Any]:
    """Running `kw` for `hours` from the first row: cost (€), kWh from the sun.

    The sun's surplus is valued at the feed-in price (what it would have
    earned), the rest at the buy price."""
    left = hours
    cost: float | None = 0.0
    sun = total = 0.0
    for r in rows:
        if left <= 0:
            break
        part = min(0.25, left)
        left -= part
        need = kw * part
        own = min(need, r["surplus_kw"] * part)
        grid = need - own
        total += need
        sun += own
        if cost is not None:
            if r.get("buy") is None and grid > 1e-9:
                cost = None
            else:
                cost += grid * (r.get("buy") or 0.0) + own * (r.get("sell") or 0.0)
    return {"cost": cost, "sun_kwh": sun, "kwh": total}


def best_start(rows: list[dict[str, Any]], kw: float, hours: float, latest_end: datetime | None = None) -> dict[str, Any] | None:
    """The best quarter to start a run of `kw` for `hours` in `rows` (lowest cost,
    else most sun; the earliest of equals), with the same run started now."""
    n = max(1, math.ceil(hours * 4 - 1e-9))
    if kw <= 0 or hours <= 0 or len(rows) < n:
        return None
    now = run_cost(rows, kw, hours)
    by_sun = any(r.get("buy") is None for r in rows)  # prices not known for the whole day: sun only
    best: tuple[float, int, dict[str, Any]] | None = None
    for i in range(len(rows) - n + 1):
        end = rows[i]["start"] + timedelta(hours=hours)
        if latest_end is not None and i and end > latest_end:
            break
        got = now if i == 0 else run_cost(rows[i:], kw, hours)
        score = -got["sun_kwh"] if by_sun or got["cost"] is None else got["cost"] - got["sun_kwh"] * 1e-6
        if best is None or score < best[0] - 1e-9:
            best = (score, i, got)
    if best is None:
        return None
    _score, i, got = best
    start = rows[i]["start"]
    priced = [r["buy"] for r in rows[i:i + n] if r.get("buy") is not None]
    saving = None if got["cost"] is None or now["cost"] is None else now["cost"] - got["cost"]
    sun_pct = round(100 * got["sun_kwh"] / got["kwh"]) if got["kwh"] > 0 else 0
    return {"start": start, "end": start + timedelta(hours=hours), "index": i, "kwh": got["kwh"],
            "cost": got["cost"], "cost_now": now["cost"], "saving": saving, "sun_pct": sun_pct,
            "sun_pct_now": round(100 * now["sun_kwh"] / now["kwh"]) if now["kwh"] > 0 else 0,
            "avg": sum(priced) / len(priced) if priced else None,
            "surplus_kw": max((r["surplus_kw"] for r in rows[i:i + n]), default=0.0)}


def advise(best: dict[str, Any]) -> dict[str, Any]:
    """Start now or wait, and why: "sun", "negative", "cheap" or "now" (no better time)."""
    later = best["index"] > 0 and (best["saving"] is None or best["saving"] >= MIN_SAVING) and (
        best["saving"] is not None or best["sun_pct"] > best["sun_pct_now"])
    if best["sun_pct"] >= 50:
        reason = "sun"
    elif best["avg"] is not None and best["avg"] < 0:
        reason = "negative"
    elif later:
        reason = "cheap"
    else:
        reason = "now"
    return {"wait": later, "reason": reason}


class SolarUse:
    """Works out the good moments and the advice (part of the planner)."""

    def __init__(self, hass: HomeAssistant, planner: Planner) -> None:
        self.hass = hass
        self.planner = planner
        self.sent: str | None = None  # local date of the last daily message
        self._cache: dict[str, Any] | None = None
        self._at: datetime | None = None

    # ── data ───────────────────────────────────────────────────────────────

    def rows(self, now: datetime) -> list[dict[str, Any]]:
        from .solar_forecast import DEFAULT_BASE_LOAD_W  # noqa: PLC0415

        cfg = rc_data(self.hass).get("settings", {}).get("energy") or {}
        base_kw = _num(cfg.get("base_load_w"), DEFAULT_BASE_LOAD_W) / 1000
        meter = rc_data(self.hass).get("meter")
        profile = meter.use_profile() if meter is not None else None
        return with_surplus(self.planner.quarters(now + HORIZON), profile, base_kw)

    def _programs(self) -> list[dict[str, Any]]:
        """Devices with a learned program that RoomControl does not switch itself."""
        from .washdata import get as washdata  # noqa: PLC0415

        hass = self.hass
        now = dt_util.utcnow()
        switched = {p["device"].get("learn_key") for p in self.planner.plans.values()
                    if p.get("mode_used") in ("cheap", "sun", "use") and p.get("controllable")}
        out: list[dict[str, Any]] = []
        wd = washdata(hass)
        wd_keys: set[str] = set()
        for d in wd.devices() if wd is not None else []:
            if d["key"]:
                wd_keys.add(d["key"])
            if d["key"] in switched or d["running"] or not d["hours"] or not d["kwh"]:
                continue
            last = d.get("last") or {}
            ended = dt_util.parse_datetime(str(last.get("at") or ""))
            if ended is not None and now - ended < RECENT:
                continue
            out.append({"key": d["key"] or f"wd:{d['entry_id']}", "name": d["name"], "type": d["type"],
                        "program": last.get("program"), "kwh": float(d["kwh"]), "hours": float(d["hours"]),
                        "area": d["area"]})
        offpay = rc_data(hass).get("offpay")
        learning = getattr(offpay, "learning", None)
        learners = getattr(learning, "learners", {}) or {}
        for key, learner in learners.items():
            if key in wd_keys or key in switched or offpay is None or learning is None or offpay.kind(key)[0] != "task":
                continue
            if getattr(learner, "run", None) is not None:
                continue
            data = learner.data
            known = [(pid, p) for pid, p in (data.get("programs") or {}).items() if (p.get("n") or 0) >= 3]
            if not known:
                continue
            pid, prog = max(known, key=lambda kv: kv[1].get("n") or 0)
            cycles = data.get("cycles") or []
            if cycles:
                begun = dt_util.parse_datetime(str(cycles[-1].get("start") or ""))
                if begun is not None and now - (begun + timedelta(minutes=_num(cycles[-1].get("min"), 0.0))) < RECENT:
                    continue
            area, _sep, part = key.partition("|")
            room = next((r for r in rc_data(hass).get("rooms", []) if r.get("area_id") == area), {})
            names = (((room.get("power") or {}).get(part) or {}).get("programs") or {})
            minutes, kwh = _num(prog.get("min"), 0.0), _num(prog.get("kwh"), 0.0)
            if minutes <= 0 or kwh <= 0:
                continue
            out.append({"key": key, "name": learning.names.get(key, key), "type": "task",
                        "program": names.get(pid) if isinstance(names.get(pid), str) else None,
                        "kwh": kwh, "hours": minutes / 60, "area": area})
        return out

    def _car(self, rows: list[dict[str, Any]], now: datetime) -> dict[str, Any] | None:
        energy = rc_data(self.hass).get("energy")
        car = ((getattr(energy, "last_status", None) or {}).get("car") or {}) if energy else {}
        if not car or car.get("charging") or car.get("plugged") is not False:
            return None  # only while it is unplugged: then plugging in is the choice
        cfg = rc_data(self.hass).get("settings", {}).get("energy") or {}
        kw = _num(cfg.get("charger_max_kw"), 3.7)
        kwh = self.planner._car_kwh(cfg)
        if kw <= 0 or kwh <= 0.2:
            return None
        plan = self.planner.plans.get("car") or {}
        need = dt_util.parse_datetime(str((plan.get("need") or {}).get("at") or ""))
        latest = need if need is not None and need > now + timedelta(hours=1) else None
        best = best_start(rows, kw, kwh / kw, latest)
        if best is None:
            return None
        return {"key": "car", "kind": "car", "name": (cfg.get("car_name") or "").strip() or None,
                "kw": kw, "hours": round(kwh / kw, 2), **self._out(best),
                "need_at": latest.isoformat() if latest else None}

    @staticmethod
    def _out(best: dict[str, Any]) -> dict[str, Any]:
        def r2(v: float | None) -> float | None:
            return None if v is None else round(v, 2)

        return {"start": best["start"].isoformat(), "end": best["end"].isoformat(), "kwh": round(best["kwh"], 2),
                "cost": r2(best["cost"]), "cost_now": r2(best["cost_now"]), "saving": r2(best["saving"]),
                "sun_pct": best["sun_pct"], "surplus_kw": round(best["surplus_kw"], 2), **advise(best)}

    # ── status ─────────────────────────────────────────────────────────────

    def status(self, now: datetime | None = None) -> dict[str, Any]:
        now = now or dt_util.utcnow()
        if self._cache is not None and self._at is not None and now - self._at < CACHE:
            return self._cache
        conf = settings(self.hass)
        rows = self.rows(now)
        min_kw = conf["min_w"] / 1000
        wins = windows(rows, min_kw)
        surplus = self.planner._surplus_w()
        expected = rows[0]["surplus_kw"] * 1000 if rows else None
        surplus_w = surplus if surplus is not None else expected
        buy = rows[0]["buy"] if rows else None
        cheap = cheap_level(rows)
        if surplus_w is not None and surplus_w >= max(1.0, conf["min_w"]):
            reason: str | None = "sun"
        elif buy is not None and buy < 0:
            reason = "negative"
        elif buy is not None and cheap is not None and buy <= cheap:
            reason = "cheap"
        else:
            reason = None
        advice = []
        for dev in self._programs():
            best = best_start(rows, dev["kwh"] / dev["hours"], dev["hours"])
            if best is not None:
                advice.append({**dev, "kind": "program", "kwh": round(dev["kwh"], 2), "hours": round(dev["hours"], 2),
                               **self._out(best)})
        car = self._car(rows, now)
        if car is not None:
            advice.append(car)
        advice.sort(key=lambda a: (a["wait"], a["start"], a["kind"] == "car"))
        nxt = next((w for w in wins if w["end"] > now), None)
        sun_known = any(r["sun_kw"] for r in rows)
        self._cache = {
            "on": reason is not None, "reason": reason,
            "surplus_w": None if surplus_w is None else round(surplus_w),
            "measured": surplus is not None, "min_w": round(conf["min_w"]), "notify": conf["notify"],
            "price": None if buy is None else round(buy, 4), "cheap_below": None if cheap is None else round(cheap, 4),
            "sun_known": sun_known, "net_metering_ends": "2027-01-01",
            "next": None if nxt is None else {"start": nxt["start"].isoformat(), "end": nxt["end"].isoformat(),
                                              "avg_kw": round(nxt["avg_kw"], 2), "max_kw": round(nxt["max_kw"], 2),
                                              "kwh": round(nxt["kwh"], 1), "now": nxt["start"] <= now},
            "windows": [{"start": w["start"].isoformat(), "end": w["end"].isoformat(), "avg_kw": round(w["avg_kw"], 2),
                         "kwh": round(w["kwh"], 1)} for w in wins[:4]],
            "sun_kwh": round(sum(w["kwh"] for w in wins), 1),
            "advice": advice,
        }
        self._at = now
        return self._cache

    def invalidate(self) -> None:
        self._cache = None

    # ── the daily message ──────────────────────────────────────────────────

    def tick(self, now: datetime) -> None:
        """Once a day, when a sun stretch is on and there is something to start: one message."""
        from .rooms import anyone_home  # noqa: PLC0415

        conf = settings(self.hass)
        if not conf["notify"]:
            return
        today = dt_util.as_local(now).strftime("%Y-%m-%d")
        if self.sent == today:
            return
        st = self.status(now)
        nxt = st.get("next")
        if st.get("reason") != "sun" or not nxt or not nxt.get("now"):
            return
        items = [a for a in st["advice"] if not a["wait"] and a["reason"] == "sun"]
        if not items or not anyone_home(self.hass):
            return
        self.sent = today
        self.planner._save()
        self._send(self._message(st, items))

    def _message(self, st: dict[str, Any], items: list[dict[str, Any]]) -> str:
        lang = _lang(self.hass)
        t = _TEXT[lang]
        end = dt_util.as_local(dt_util.parse_datetime(st["next"]["end"]) or dt_util.utcnow()).strftime("%H:%M")
        watts = st.get("surplus_w") or 0
        w = f"{watts / 1000:.1f} kW".replace(".", "," if lang == "nl" else ".") if watts >= 1000 else f"{round(watts)} W"
        parts = [t["sun"].format(w=w, end=end)]
        progs = [a for a in items if a["kind"] == "program"]
        if progs:
            names = []
            for a in progs:
                kwh = f"{a['kwh']:.1f}".replace(".", "," if lang == "nl" else ".")
                names.append(f"{a['name']} ({a['program'] + ', ' if a.get('program') else ''}~{kwh} kWh)")
            parts.append(t["start"].format(items=", ".join(names)))
        if any(a["kind"] == "car" for a in items):
            car = next(a for a in items if a["kind"] == "car")
            parts.append(t["plug"].format(car=car.get("name") or t["car"]))
        return " ".join(parts)

    def _send(self, message: str) -> None:
        from .house_debug import sent  # noqa: PLC0415
        from .nspanel import nspanel_message  # noqa: PLC0415
        from .person_notify import person_notify_service  # noqa: PLC0415

        hass = self.hass
        cfg = rc_data(hass).get("settings", {}).get("device_notify") or {}
        title = _TEXT[_lang(hass)]["title"]
        to: list[str] = []
        if cfg.get("ha", True):
            persistent_notification.async_create(hass, message, title=title, notification_id=NOTIFICATION_ID)
            to.append("ha")
        if cfg.get("phone"):
            persons = [p for p in cfg.get("persons") or [] if p] or list(rc_data(hass).get("settings", {}).get("persons") or [])
            for service in sorted({s for p in persons if (s := person_notify_service(hass, p))}):
                hass.async_create_task(hass.services.async_call(
                    "notify", service.split(".", 1)[1], {"title": title, "message": message}, blocking=False))
                to.append(service)
        target = cfg.get("nspanel") or "none"
        if target != "none":
            nspanel_message(hass, "devices", message, title=title, target=target)
            to.append(target)
        sent(hass, "solar", message, to)
        _LOGGER.debug("Solar use message: %s", message)
