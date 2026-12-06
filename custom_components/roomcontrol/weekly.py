"""Weekly report ("Weekrapport"): the week's energy in one message and on the panel.

The report is made from the energy meter's days (energy_meter.py) and its
saving coach (coach()):

- use: the house's kWh and what electricity cost (taken × price − returned ×
  feed-in price), against the same days of the week before;
- sun: what the panels made and how much of it the house used itself;
- car and air conditioners: kWh and € (the car at the week's average price,
  the air conditioners as metered per indoor unit);
- the rooms that used most (with last week's kWh);
- the best tip of the coach (with what it brings per week);
- what stood out: lamps on in empty rooms, devices on while nobody was home,
  a higher base load at night, a room that used much more than last week.

The panel shows it on Energy → Week (this week or a week back). Once a week,
at the chosen day and time, the report goes out as a melding in Home
Assistant (default) and, when chosen, to persons' devices.

General setting "weekly":
 {"on": bool,
  "day": 0–6 (Monday = 0; default 6, Sunday),
  "time": "HH:MM" (default "19:00"),
  "ha": bool (default on: a melding in Home Assistant),
  "persons": [person entity, …] (also to these persons' devices; default none)}

On Sunday the running week is sent (Monday up to Sunday evening); on any other
day the week before, so a report never covers only a day or two.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_CONFIG_UPDATED
from .data import rc_data
from .person_notify import person_notify_service

SETTING_WEEKLY = "weekly"
NOTIFICATION_ID = f"{DOMAIN}_weekly"
DEFAULT_DAY = 6
DEFAULT_TIME = "19:00"
MAX_OFFSET = 52
ROOMS_SHOWN = 3

_TEXT: dict[str, dict[str, str]] = {
    "nl": {
        "title": "Weekrapport week {week}",
        "empty": "Er is deze week nog geen verbruik gemeten.",
        "use": "Verbruik {kwh}",
        "use_prev": "Verbruik {kwh} ({pct} t.o.v. vorige week)",
        "cost": "Kosten {eur}",
        "cost_prev": "Kosten {eur} (vorige week {prev})",
        "sun": "Zon {kwh}, {pct} % zelf gebruikt",
        "car": "Auto {kwh} · {eur}",
        "ac": "Airco {kwh} · {eur}",
        "rooms": "Meeste verbruik: {rooms}",
        "tip": "Tip: {text} ({eur} per week)",
        "tip_idle": "{name} uit als de ruimte leeg is",
        "tip_away": "{name} uit als niemand thuis is",
        "tip_task": "{name} rond {best} starten",
        "tip_unassigned": "{pct} % van het verbruik is aan geen ruimte toegewezen",
        "n_idle": "Lampen {n}× aan in een lege ruimte ({eur})",
        "n_away": "{name} {h} uur aan terwijl niemand thuis was",
        "n_base": "Sluipverbruik 's nachts {now} W (was {before} W)",
        "n_room": "{room} gebruikte {pct} % meer dan vorige week",
        "n_peak": "Hoogste dag: {day} met {kwh}",
        "notable": "Opvallend: {text}",
        "unassigned": "Niet toegewezen",
        "days": "ma di wo do vr za zo",
    },
    "en": {
        "title": "Weekly report week {week}",
        "empty": "No use has been measured this week yet.",
        "use": "Use {kwh}",
        "use_prev": "Use {kwh} ({pct} vs last week)",
        "cost": "Cost {eur}",
        "cost_prev": "Cost {eur} (last week {prev})",
        "sun": "Sun {kwh}, {pct} % used yourself",
        "car": "Car {kwh} · {eur}",
        "ac": "Air conditioning {kwh} · {eur}",
        "rooms": "Most use: {rooms}",
        "tip": "Tip: {text} ({eur} a week)",
        "tip_idle": "{name} off when the room is empty",
        "tip_away": "{name} off when nobody is home",
        "tip_task": "start {name} around {best}",
        "tip_unassigned": "{pct} % of the use is not assigned to a room",
        "n_idle": "Lamps on {n}× in an empty room ({eur})",
        "n_away": "{name} on for {h} hours while nobody was home",
        "n_base": "Base load at night {now} W (was {before} W)",
        "n_room": "{room} used {pct} % more than last week",
        "n_peak": "Busiest day: {day} with {kwh}",
        "notable": "Stood out: {text}",
        "unassigned": "Not assigned",
        "days": "Mon Tue Wed Thu Fri Sat Sun",
    },
}


def _lang(hass: HomeAssistant) -> str:
    return "nl" if (hass.config.language or "").lower().startswith("nl") else "en"


def weekly_cfg(hass: HomeAssistant) -> dict[str, Any]:
    cfg = rc_data(hass).get("settings", {}).get(SETTING_WEEKLY)
    return cfg if isinstance(cfg, dict) else {}


def send_time(cfg: dict[str, Any]) -> tuple[int, int, int]:
    """(weekday, hour, minute) of the weekly message; bad values fall back to Sunday 19:00."""
    day = cfg.get("day", DEFAULT_DAY)
    day = day if isinstance(day, int) and 0 <= day <= 6 else DEFAULT_DAY
    try:
        hour, minute = (int(x) for x in str(cfg.get("time") or DEFAULT_TIME).split(":", 1))
        if not (0 <= hour < 24 and 0 <= minute < 60):
            raise ValueError
    except ValueError:
        hour, minute = 19, 0
    return day, hour, minute


def _sum(days: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    """The totals of these days (only days that were measured)."""
    out: dict[str, Any] = {"measured": 0, "house": 0.0, "house_cost": 0.0, "solar": 0.0, "grid_in": 0.0, "grid_out": 0.0,
                           "car": 0.0, "car_cost": 0.0, "ac": 0.0, "ac_cost": 0.0, "cost": None, "rooms": {},
                           "idle_n": 0, "idle_eur": 0.0, "away": {}, "names": {}, "per_day": []}
    for k in keys:
        day = days.get(k)
        if not day:
            continue
        out["measured"] += 1
        house = float(day.get("house", 0.0))
        out["per_day"].append((k, house))
        for key in ("house", "house_cost", "solar", "grid_in", "grid_out", "car"):
            out[key] += float(day.get(key, 0.0))
        avg = day["house_cost"] / house if house > 0 and day.get("house_cost") is not None else None
        if avg is not None:
            out["car_cost"] += float(day.get("car", 0.0)) * avg
        if "cost_in" in day:
            out["cost"] = (out["cost"] or 0.0) + float(day.get("cost_in", 0.0)) - float(day.get("earn_out", 0.0))
        for rec in (day.get("ac") or {}).values():
            out["ac"] += float(rec.get("kwh", 0.0))
            out["ac_cost"] += float(rec.get("eur", 0.0))
        for area, kwh in (day.get("rooms") or {}).items():
            out["rooms"][area] = out["rooms"].get(area, 0.0) + float(kwh)
        for rec in (day.get("idle") or {}).values():
            out["idle_n"] += int(rec.get("n", 0))
            out["idle_eur"] += float(rec.get("eur", 0.0))
        for key, rec in (day.get("away") or {}).items():
            row = out["away"].setdefault(key, [0.0, 0.0])
            row[0] += float(rec.get("h", 0.0))
            row[1] += float(rec.get("eur", 0.0))
        out["names"].update(day.get("names") or {})
    return out


def _base_load(nights: dict[str, Any], days: list[str]) -> dict[str, int] | None:
    """The nights of this week against the nights before it (the meter keeps 14)."""
    good = {k: v for k, v in nights.items() if isinstance(v, dict) and v.get("n", 0) >= 20}
    now = [v["house"] for k, v in good.items() if k in days]
    before = [v["house"] for k, v in good.items() if days and k < days[0]]
    if len(now) < 3 or len(before) < 3:
        return None
    w_now, w_before = sum(now) / len(now), sum(before) / len(before)
    if w_now - w_before >= 30 and w_now >= w_before * 1.2:
        return {"now": round(w_now), "before": round(w_before)}
    return None


def _area_name(hass: HomeAssistant, area: str) -> str:
    from .house_debug import area_name  # noqa: PLC0415

    return area_name(hass, area) or area


@callback
def week_report(hass: HomeAssistant, offset: int = 0) -> dict[str, Any] | None:
    """The report of the week `offset` weeks back (0 = this week, up to today). None without the energy meter."""
    meter = rc_data(hass).get("meter")
    if meter is None:
        return None
    offset = max(0, min(MAX_OFFSET, offset))
    today = dt_util.as_local(dt_util.utcnow()).date()
    days, prev, start, end = meter._period_days("week", offset, today)  # noqa: SLF001 - same package
    now, before = _sum(meter.days, days), _sum(meter.days, prev)
    has_prev = before["measured"] > 0

    def r(v: float | None, n: int = 2) -> float | None:
        return None if v is None else round(v, n)

    self_use = max(0.0, now["solar"] - now["grid_out"])
    rooms = [{"area": a, "name": _area_name(hass, a), "kwh": r(v),
              "prev": r(before["rooms"].get(a, 0.0)) if has_prev else None}
             for a, v in sorted(now["rooms"].items(), key=lambda kv: -kv[1]) if v >= 0.05][:ROOMS_SHOWN]
    notable: list[dict[str, Any]] = []
    if now["idle_n"] >= 3:
        notable.append({"kind": "idle", "n": now["idle_n"], "eur": r(now["idle_eur"])})
    if now["away"]:
        key, (h, eur) = max(now["away"].items(), key=lambda kv: kv[1][0])
        if h >= 10:
            notable.append({"kind": "away", "name": now["names"].get(key, key.split("|", 1)[1]), "h": round(h), "eur": r(eur)})
    if (base := _base_load(meter.nights, days)) is not None:
        notable.append({"kind": "base", **base})
    if has_prev:
        ups = [(a, v, before["rooms"].get(a, 0.0)) for a, v in now["rooms"].items()]
        ups = [u for u in ups if u[1] - u[2] >= 1 and u[2] > 0 and u[1] >= u[2] * 1.3]
        if ups:
            a, v, p = max(ups, key=lambda u: u[1] - u[2])
            notable.append({"kind": "room", "area": a, "name": _area_name(hass, a), "pct": round((v / p - 1) * 100)})
    if len(now["per_day"]) >= 3:
        day, kwh = max(now["per_day"], key=lambda x: x[1])
        notable.append({"kind": "peak", "day": day, "kwh": r(kwh, 1)})
    tip = None
    if offset == 0:
        try:
            tips = meter.coach().get("tips") or []
        except Exception:  # noqa: BLE001 - the tip is a bonus
            tips = []
        tip = next((t for t in tips if t.get("per_week")), tips[0] if tips else None)
        if tip is not None and tip.get("area"):
            tip = {**tip, "room": _area_name(hass, tip["area"])}
    return {
        "week": start.isocalendar()[1], "offset": offset, "start": start.isoformat(), "end": end.isoformat(),
        "days": len(days), "measured": now["measured"], "running": end >= today,
        "house": r(now["house"]), "cost": r(now["cost"]), "house_cost": r(now["house_cost"]),
        "prev": {"house": r(before["house"]), "cost": r(before["cost"]), "days": len(prev)} if has_prev else None,
        "solar": r(now["solar"]) if now["solar"] >= 0.05 else None,
        "self_use": r(self_use) if now["solar"] >= 0.05 else None,
        "self_pct": round(min(1.0, self_use / now["solar"]) * 100) if now["solar"] >= 0.05 else None,
        "grid_in": r(now["grid_in"]), "grid_out": r(now["grid_out"]),
        "car": {"kwh": r(now["car"]), "eur": r(now["car_cost"])} if now["car"] >= 0.05 else None,
        "ac": {"kwh": r(now["ac"]), "eur": r(now["ac_cost"])} if now["ac"] >= 0.05 else None,
        "rooms": rooms, "tip": tip, "notable": notable,
        "first": min(meter.days) if meter.days else None,
    }


def _num(value: float, lang: str, digits: int = 1) -> str:
    text = f"{value:,.{digits}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".") if lang == "nl" else text


def _kwh(value: float, lang: str) -> str:
    return f"{_num(value, lang, 0 if value >= 100 else 1)} kWh"


def _eur(value: float, lang: str) -> str:
    return f"€ {_num(value, lang, 2)}"


def _tip_text(tip: dict[str, Any], t: dict[str, str]) -> str:
    name = str(tip.get("name") or "")
    if tip.get("room") and name:
        name = f"{name} ({tip['room']})"
    kind = tip.get("kind")
    if kind == "idle":
        return t["tip_idle"].format(name=name)
    if kind == "away":
        return t["tip_away"].format(name=name)
    if kind == "task":
        return t["tip_task"].format(name=name, best=tip.get("best") or "")
    return t["tip_unassigned"].format(pct=tip.get("pct") or 0)


def _notable_text(n: dict[str, Any], t: dict[str, str], lang: str) -> str:
    kind = n["kind"]
    if kind == "idle":
        return t["n_idle"].format(n=n["n"], eur=_eur(n["eur"], lang))
    if kind == "away":
        return t["n_away"].format(name=n["name"], h=n["h"])
    if kind == "base":
        return t["n_base"].format(now=n["now"], before=n["before"])
    if kind == "room":
        return t["n_room"].format(room=n["name"], pct=n["pct"])
    day = date.fromisoformat(n["day"])
    return t["n_peak"].format(day=t["days"].split()[day.weekday()], kwh=_kwh(n["kwh"], lang))


@callback
def build_message(hass: HomeAssistant, rep: dict[str, Any]) -> tuple[str, str]:
    """Title and text (one line per subject) of the report."""
    lang = _lang(hass)
    t = _TEXT[lang]
    title = t["title"].format(week=rep["week"])
    if not rep.get("measured"):
        return title, t["empty"]
    lines = []
    prev = rep.get("prev") or {}
    if prev.get("house"):
        pct = round((rep["house"] / prev["house"] - 1) * 100)
        lines.append(t["use_prev"].format(kwh=_kwh(rep["house"], lang), pct=f"{pct:+d} %".replace("-", "−")))
    else:
        lines.append(t["use"].format(kwh=_kwh(rep["house"], lang)))
    if rep.get("cost") is not None:
        if prev.get("cost") is not None:
            lines.append(t["cost_prev"].format(eur=_eur(rep["cost"], lang), prev=_eur(prev["cost"], lang)))
        else:
            lines.append(t["cost"].format(eur=_eur(rep["cost"], lang)))
    if rep.get("solar") is not None:
        lines.append(t["sun"].format(kwh=_kwh(rep["solar"], lang), pct=rep["self_pct"]))
    for key in ("car", "ac"):
        if rep.get(key):
            lines.append(t[key].format(kwh=_kwh(rep[key]["kwh"], lang), eur=_eur(rep[key]["eur"], lang)))
    if rep.get("rooms"):
        lines.append(t["rooms"].format(rooms=", ".join(f"{x['name']} {_kwh(x['kwh'], lang)}" for x in rep["rooms"])))
    if (tip := rep.get("tip")) is not None:
        lines.append(t["tip"].format(text=_tip_text(tip, t), eur=_eur(tip.get("per_week") or 0.0, lang)))
    if rep.get("notable"):
        lines.append(t["notable"].format(text="; ".join(_notable_text(n, t, lang) for n in rep["notable"])))
    return title, "\n".join(lines)


class Weekly:
    """Sends the weekly report at the chosen day and time."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._unsubs: list[CALLBACK_TYPE] = []
        self._timer: CALLBACK_TYPE | None = None
        self.last_sent: str | None = None

    @callback
    def start(self) -> None:
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync))
        self._sync()

    @callback
    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._timer is not None:
            self._timer()
            self._timer = None

    @callback
    def _sync(self, *_: Any) -> None:
        if self._timer is not None:
            self._timer()
            self._timer = None
        cfg = weekly_cfg(self.hass)
        if not cfg.get("on"):
            return
        _day, hour, minute = send_time(cfg)
        self._timer = async_track_time_change(self.hass, self._tick, hour=hour, minute=minute, second=0)

    @callback
    def _tick(self, now: datetime) -> None:
        cfg = weekly_cfg(self.hass)
        if not cfg.get("on") or dt_util.as_local(now).weekday() != send_time(cfg)[0]:
            return
        self.send()

    def _targets(self, cfg: dict[str, Any]) -> list[str]:
        raw = cfg.get("persons")
        persons: list[Any] = raw if isinstance(raw, list) else []
        return sorted({s for p in persons if isinstance(p, str) and (s := person_notify_service(self.hass, p))})

    @callback
    def send(self, test: bool = False) -> dict[str, Any]:
        """Make the report and send it now. Returns {"title", "message", "to"}."""
        cfg = weekly_cfg(self.hass)
        today = dt_util.as_local(dt_util.utcnow()).date()
        rep = week_report(self.hass, 0 if today.weekday() == 6 else 1)
        if rep is None:
            return {"title": None, "message": None, "to": []}
        title, message = build_message(self.hass, rep)
        to: list[str] = []
        if cfg.get("ha", True) or (test and not self._targets(cfg)):
            persistent_notification.async_create(self.hass, message, title=title, notification_id=NOTIFICATION_ID)
            to.append("ha")
        for service in self._targets(cfg):
            self.hass.async_create_task(self.hass.services.async_call(
                "notify", service.split(".", 1)[1], {"title": title, "message": message,
                                                     "data": {"tag": NOTIFICATION_ID}}, blocking=False))
            to.append(service)
        from .house_debug import sent  # noqa: PLC0415

        sent(self.hass, "weekly", f"{title}: {message}", to)
        if not test:
            self.last_sent = dt_util.utcnow().isoformat()
        return {"title": title, "message": message, "to": to}

    def next_at(self) -> str | None:
        """When the next report goes out (ISO, local time), None when off."""
        cfg = weekly_cfg(self.hass)
        if not cfg.get("on"):
            return None
        day, hour, minute = send_time(cfg)
        now = dt_util.as_local(dt_util.utcnow())
        at = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=(day - now.weekday()) % 7)
        if at <= now:
            at += timedelta(days=7)
        return at.isoformat()

    def status(self) -> dict[str, Any]:
        return {"last_sent": self.last_sent, "next": self.next_at(), "targets": self._targets(weekly_cfg(self.hass))}
