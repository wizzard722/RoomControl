"""Energy history: day totals kept for years (Energy → Kosten and Verbruik).

energy_meter.py keeps every day in detail for KEEP_DAYS (400) days in its
own store, which is written every two minutes. Before a day is dropped
there, its totals move here (compact(): kWh and € bought and returned,
solar, house, car, not assigned and per room), into a store of their own
that is written at most every ten minutes. Days are kept for the general
setting energy → bill → "keep_years" years (DEFAULT_YEARS; 0 = always).

Days from before RoomControl counted (or that it missed entirely) are
filled in once from Home Assistant's long-term statistics, which Home
Assistant keeps for good: the Energy dashboard's grid (in and out) and
solar meters per day, and their cost from:
 1. the Energy dashboard's own cost (stat_cost / stat_compensation, or the
    cost sensors Home Assistant makes for a price entity or number);
 2. else the energy contract (tariff.py): the price sensor's hourly mean
    times the kWh in that hour (dynamic contracts), or the fixed price;
    feed-in at the fixed feed-in price, or the market price sensor's
    hourly mean minus the feed-in cost.
Those days carry "src": "ha" and have no rooms, car or not assigned.
The user can fill again (button on the Kosten tab, WS
roomcontrol/energy_history_fill): days from Home Assistant are then
replaced, days RoomControl measured never are.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from typing import Any, cast

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .data import rc_data

DEFAULT_YEARS = 10
YEAR_CHOICES = (2, 5, 10, 20, 0)  # 0: always
FILL_DELAY = 120  # seconds after start before the first fill from Home Assistant
FLOAT_KEYS = ("grid_in", "grid_out", "cost_in", "earn_out", "solar", "house", "house_cost", "car", "unassigned")
FAR_BACK = "2000-01-01"


def keep_years(hass: HomeAssistant) -> int:
    """Years of day totals to keep (0: always)."""
    bill = (rc_data(hass).get("settings", {}).get("energy") or {}).get("bill") or {}
    value = bill.get("keep_years")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return DEFAULT_YEARS
    return int(value)


def compact(day: dict[str, Any]) -> dict[str, Any]:
    """The totals of one energy_meter day (its detail left out)."""
    out: dict[str, Any] = {}
    for key in FLOAT_KEYS:
        value = day.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            out[key] = round(float(value), 4)
    for key in ("rooms", "rooms_cost"):
        rooms = {a: round(float(v), 4) for a, v in (day.get(key) or {}).items()
                 if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) >= 0.00005}
        if rooms:
            out[key] = rooms
    out["src"] = day.get("src") if day.get("src") == "ha" else "rc"
    return out


def _cutoff(today: date, years: int) -> str | None:
    """The first day kept (None: all)."""
    if years <= 0:
        return None
    try:
        return today.replace(year=today.year - years).isoformat()
    except ValueError:  # 29 February
        return (today - timedelta(days=1)).replace(year=today.year - years).isoformat()


def energy_ids(hass: HomeAssistant, prefs: dict[str, Any]) -> dict[str, set[str]]:
    """Statistic ids of the Energy dashboard: grid in / out, solar, and the
    cost of grid in ("cost_in") and what returning brought ("earn_out")."""
    ids: dict[str, set[str]] = {k: set() for k in ("grid_in", "grid_out", "solar", "cost_in", "earn_out")}
    cost_sensors: dict[str, str] = cast("dict[str, Any]", hass.data.get("energy") or {}).get("cost_sensors") or {}

    def take(flow: dict[str, Any], stat: str, kind: str, money: str, money_kind: str) -> None:
        sid = flow.get(stat)
        if not sid:
            return
        ids[kind].add(sid)
        if flow.get(money):
            ids[money_kind].add(flow[money])
        elif sid in cost_sensors:
            ids[money_kind].add(cost_sensors[sid])

    for s in prefs.get("energy_sources") or []:
        if s.get("type") == "grid":
            for f in s.get("flow_from") or []:
                take(f, "stat_energy_from", "grid_in", "stat_cost", "cost_in")
            for f in s.get("flow_to") or []:
                take(f, "stat_energy_to", "grid_out", "stat_compensation", "earn_out")
            take(s, "stat_energy_from", "grid_in", "stat_cost", "cost_in")
            take(s, "stat_energy_to", "grid_out", "stat_compensation", "earn_out")
        elif s.get("type") == "solar" and s.get("stat_energy_from"):
            ids["solar"].add(s["stat_energy_from"])
    return ids


def _midnight(key: str, now: datetime) -> datetime:
    return datetime.combine(date.fromisoformat(key), time(), tzinfo=now.tzinfo)


def _start(row: dict[str, Any]) -> datetime:
    t = row["start"]
    return dt_util.as_local(dt_util.utc_from_timestamp(t) if isinstance(t, (int, float)) else t)


def per_day(stats: dict[str, list[dict[str, Any]]], ids: set[str]) -> dict[str, float]:
    """The "change" of these statistics added up per local day."""
    out: dict[str, float] = {}
    for sid, rows in stats.items():
        if sid not in ids:
            continue
        for r in rows:
            if r.get("change") is None:
                continue
            key = _start(r).strftime("%Y-%m-%d")
            out[key] = out.get(key, 0.0) + float(r["change"])
    return out


def per_hour(stats: dict[str, list[dict[str, Any]]], ids: set[str], key: str = "change") -> dict[datetime, float]:
    """The "change" (summed) or "mean" (averaged) of these statistics per hour."""
    sums: dict[datetime, list[float]] = {}
    for sid, rows in stats.items():
        if sid not in ids:
            continue
        for r in rows:
            if r.get(key) is None:
                continue
            acc = sums.setdefault(_start(r), [0.0, 0.0])
            acc[0] += float(r[key])
            acc[1] += 1
    return {t: (v[0] if key == "change" else v[0] / v[1]) for t, v in sums.items()}


def priced(kwh: dict[datetime, float], price: dict[datetime, float]) -> dict[str, float]:
    """kWh per hour times the price in that hour, per local day (only days
    where every hour with kWh has a price)."""
    out: dict[str, float] = {}
    missing: set[str] = set()
    for t, v in kwh.items():
        key = t.strftime("%Y-%m-%d")
        if t not in price:
            if v > 0.0005:
                missing.add(key)
            continue
        out[key] = out.get(key, 0.0) + max(0.0, v) * price[t]
    return {k: v for k, v in out.items() if k not in missing}


class EnergyHistory:
    """Day totals kept for years, and filled in from Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.energy_history")
        self.days: dict[str, dict[str, Any]] = {}
        self.filled_at: str | None = None
        self.filled: int = 0  # days added by the last fill
        self.busy = False
        self._unsub: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.days = {k: v for k, v in (data.get("days") or {}).items() if isinstance(v, dict)}
        self.filled_at = data.get("filled_at") if isinstance(data.get("filled_at"), str) else None
        self.filled = int(data.get("filled") or 0)

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"days": self.days, "filled_at": self.filled_at,
                                              "filled": self.filled}, 600)

    @callback
    def start(self, measured: Callable[[], set[str]]) -> None:
        """Fill in from Home Assistant once, a little after start."""
        if self.filled_at is not None:
            return

        @callback
        def _go(_now: datetime) -> None:
            self._unsub = None
            self.hass.async_create_background_task(self.async_fill(measured()), f"{DOMAIN} energy history fill")

        self._unsub = async_call_later(self.hass, FILL_DELAY, _go)

    @callback
    def shutdown(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    def put(self, key: str, day: dict[str, Any]) -> None:
        """Keep a day that energy_meter drops (never over a day RoomControl measured)."""
        old = self.days.get(key)
        if old is not None and old.get("src") == "rc" and day.get("src") == "ha":
            return
        self.days[key] = compact(day)
        self._save()

    def prune(self, today: date) -> None:
        cut = _cutoff(today, keep_years(self.hass))
        if cut is None:
            return
        old = [k for k in self.days if k < cut]
        for k in old:
            del self.days[k]
        if old:
            self._save()

    def status(self) -> dict[str, Any]:
        keys = sorted(self.days)
        return {
            "years": keep_years(self.hass), "days": len(keys),
            "ha_days": sum(1 for v in self.days.values() if v.get("src") == "ha"),
            "first": keys[0] if keys else None, "filled_at": self.filled_at, "filled": self.filled,
            "busy": self.busy,
        }

    # ── filling in from Home Assistant ─────────────────────────────────

    async def _prefs(self) -> dict[str, Any] | None:
        try:
            from homeassistant.components.energy.data import async_get_manager  # noqa: PLC0415

            manager = await async_get_manager(self.hass)
        except Exception:  # noqa: BLE001 - no Energy dashboard
            return None
        return cast("dict[str, Any]", manager.data or {})

    async def _stats(self, start: datetime, end: datetime, ids: set[str], period: str,
                     types: set[str]) -> dict[str, list[dict[str, Any]]]:
        from homeassistant.components.recorder.statistics import statistics_during_period  # noqa: PLC0415
        from homeassistant.helpers.recorder import get_instance  # noqa: PLC0415

        return cast("dict[str, list[dict[str, Any]]]", await get_instance(self.hass).async_add_executor_job(
            statistics_during_period, self.hass, dt_util.as_utc(start), dt_util.as_utc(end), ids, period, None, types))

    async def _contract_cost(self, ids: dict[str, set[str]], start: datetime, end: datetime,
                             days: set[str]) -> tuple[dict[str, float], dict[str, float]]:
        """Cost and earnings per day from the energy contract (tariff.py)."""
        from .tariff import MARKET_SOURCES, _derive, _num, market_sensor  # noqa: PLC0415

        cfg = rc_data(self.hass).get("settings", {}).get("energy") or {}
        source = cfg.get("market_source") if cfg.get("market_source") in MARKET_SOURCES else "auto"
        buy_sensor = cfg.get("price_sensor") or None
        sell_sensor = market_sensor(self.hass) if source in ("auto", "nordpool", "sensor") else None
        need = ids["grid_in"] | ids["grid_out"]
        if buy_sensor:
            need.add(buy_sensor)
        if sell_sensor:
            need.add(sell_sensor)
        stats = await self._stats(start, end, need, "hour", {"change", "mean"})
        kin = per_hour(stats, ids["grid_in"])
        kout = per_hour(stats, ids["grid_out"])
        cost: dict[str, float] = {}
        earn: dict[str, float] = {}
        buy_mean = per_hour(stats, {buy_sensor}, "mean") if buy_sensor else {}
        if buy_mean:
            cost = priced(kin, buy_mean)
        elif isinstance(cfg.get("price_kwh"), (int, float)):
            for t, v in kin.items():
                key = t.strftime("%Y-%m-%d")
                cost[key] = cost.get(key, 0.0) + max(0.0, v) * float(cfg["price_kwh"])
        fee = _num(cfg.get("feed_in_cost_kwh"))
        if source == "fixed":
            for t, v in kout.items():
                key = t.strftime("%Y-%m-%d")
                earn[key] = earn.get(key, 0.0) + max(0.0, v) * (_num(cfg.get("feed_in_kwh")) - fee)
        else:
            sell_mean = per_hour(stats, {sell_sensor}, "mean") if sell_sensor else {}
            if not sell_mean and source in ("auto", "derived") and buy_mean:
                sell_mean = {t: _derive(p, cfg) for t, p in buy_mean.items()}
            if sell_mean:
                earn = priced(kout, {t: p - fee for t, p in sell_mean.items()})
            elif not kout or all(v <= 0.0005 for v in kout.values()):
                earn = dict.fromkeys(cost, 0.0)
        return ({k: v for k, v in cost.items() if k in days}, {k: v for k, v in earn.items() if k in days})

    async def async_fill(self, measured: set[str], force: bool = False) -> dict[str, Any]:
        """Fill the days RoomControl has nothing for from Home Assistant's
        statistics (force: also replace the days filled before)."""
        if self.busy:
            return self.status()
        self.busy = True
        try:
            await self._fill(measured, force)
        except Exception:  # noqa: BLE001 - no recorder or statistics: try again from the button
            pass
        finally:
            self.busy = False
        return self.status()

    async def _fill(self, measured: set[str], force: bool) -> None:
        prefs = await self._prefs()
        ids = energy_ids(self.hass, prefs or {})
        now = dt_util.as_local(dt_util.utcnow())
        self.filled_at = now.isoformat()
        self.filled = 0
        if not ids["grid_in"]:
            self._save()
            return
        today = now.date()
        cut = _cutoff(today, keep_years(self.hass))
        start = _midnight(cut or FAR_BACK, now)
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        energy = ids["grid_in"] | ids["grid_out"] | ids["solar"]
        money = ids["cost_in"] | ids["earn_out"]
        stats = await self._stats(start, end, energy | money, "day", {"change"})
        grid_in = per_day(stats, ids["grid_in"])

        def wanted(key: str) -> bool:
            if key in measured or key >= today.isoformat():
                return False
            old = self.days.get(key)
            return old is None or (force and old.get("src") == "ha")

        keys = sorted(k for k in grid_in if wanted(k))
        if not keys:
            self._save()
            return
        grid_out = per_day(stats, ids["grid_out"])
        solar = per_day(stats, ids["solar"])
        cost_in = per_day(stats, ids["cost_in"]) if ids["cost_in"] else {}
        earn_out = per_day(stats, ids["earn_out"]) if ids["earn_out"] else {}
        if not ids["cost_in"]:
            cost_in, earn2 = await self._contract_cost(ids, _midnight(keys[0], now), end, set(keys))
            if not ids["earn_out"]:
                earn_out = earn2
        for key in keys:
            gi = max(0.0, grid_in[key])
            go = max(0.0, grid_out.get(key, 0.0))
            day: dict[str, Any] = {"grid_in": gi, "grid_out": go, "src": "ha"}
            if ids["solar"]:
                day["solar"] = max(0.0, solar.get(key, 0.0))
            house = max(0.0, gi - go + day.get("solar", 0.0))
            day["house"] = house
            earn = earn_out.get(key)
            if earn is None and (ids["earn_out"] or go <= 0.0005):
                earn = 0.0
            # without what returning brought the day's cost would be too high: left out
            if key in cost_in and earn is not None:
                day["cost_in"] = cost_in[key]
                day["earn_out"] = earn
                if gi > 0:
                    day["house_cost"] = house * cost_in[key] / gi
            self.days[key] = compact(day)
            self.filled += 1
        self.prune(today)
        self._save()
