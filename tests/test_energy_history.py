"""Energy history: day totals kept for years and filled in from Home Assistant."""
import asyncio, sys, tempfile, types
from datetime import datetime, timedelta
from unittest.mock import patch
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.energy_meter as EM
import roomcontrol.energy_history as EH

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))


def rows_day(values, tz):
    """Day statistics rows {date: change}."""
    return [{"start": datetime.fromisoformat(k).replace(tzinfo=tz).timestamp(), "change": v} for k, v in values.items()]


def rows_hour(values, key, tz):
    return [{"start": datetime.fromisoformat(k).replace(tzinfo=tz).timestamp(), key: v} for k, v in values.items()]


async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam")); await hass.async_start()
    tz = dt_util.get_default_time_zone()
    hass.data[DOMAIN] = {"settings": {"energy": {"bill": {}}}}
    m = EM.EnergyMeter(hass)
    await m.async_load()
    now = dt_util.as_utc(datetime(2026, 12, 12, 13, 0, 5, tzinfo=tz))

    # ── a day older than 400 days moves to the history, with its totals ──
    old = {"grid_in": 10.0, "grid_out": 2.0, "cost_in": 3.0, "earn_out": 0.2, "house": 9.0, "house_cost": 2.7,
           "car": 1.0, "unassigned": 2.0, "rooms": {"kitchen": 1.23456, "hall": 0.0}, "rooms_cost": {"kitchen": 0.37},
           "parts": {"kitchen|x": {"kwh": 1}}, "hours": {"house": [0.1] * 24}, "idle": {"a": 1}}
    m.days["2025-10-01"] = dict(old)
    m.days["2026-12-11"] = {"grid_in": 5.0, "cost_in": 1.0, "earn_out": 0.0, "house": 5.0}
    m._last = now - timedelta(seconds=30)
    with patch.object(EM.dt_util, "utcnow", return_value=now):
        m.add({"rooms": {}, "phases": {}, "phase_detail": {}}, now)
    check("old day gone from the detailed days", "2025-10-01" in m.days, False)
    h = m.history.days.get("2025-10-01")
    check("old day kept in the history", h is not None, True)
    check("history keeps totals only", sorted(h), ["car", "cost_in", "earn_out", "grid_in", "grid_out", "house", "house_cost", "rooms", "rooms_cost", "src", "unassigned"])
    check("rooms rounded, empty rooms left out", h["rooms"], {"kitchen": 1.2346})
    check("marked as measured by RoomControl", h["src"], "rc")
    check("day() reads both", (m.day("2025-10-01")["cost_in"], m.day("2026-12-11")["cost_in"], m.day("2020-01-01")), (3.0, 1.0, None))

    async def no_gas(start, end):
        return {}, False
    with patch.object(EM.dt_util, "utcnow", return_value=now), patch.object(m, "_gas_days", no_gas):
        b = await m.async_bill("2025-10")
        cur = await m.async_bill()
    check("old month in the list", "2025-10" in cur["months"], True)
    check("since = first day in the history", cur["since"], "2025-10-01")
    check("old month's bill from the history", (b["elec"], b["kwh_in"]), (2.8, 10.0))
    check("old month: rooms in the breakdown", [r["kind"] for r in b["breakdown"]], ["unassigned", "room", "car"])
    check("history status in the bill", (cur["history"]["years"], cur["history"]["days"]), (10, 1))
    with patch.object(EM.dt_util, "utcnow", return_value=now):
        u = EM.EnergyMeter.usage(m, "year", 1)
    check("Verbruik last year from the history", (u["house"], u["measured"], u["first"]), (9.0, 1, "2025-10-01"))

    # ── kept years ──
    check("keep_years default", EH.keep_years(hass), 10)
    for v, want in ((5, 5), (0, 0), (-1, 10), ("x", 10), (True, 10)):
        hass.data[DOMAIN]["settings"]["energy"]["bill"]["keep_years"] = v
        check(f"keep_years {v!r}", EH.keep_years(hass), want)
    m.history.days["2019-05-01"] = {"src": "rc"}
    hass.data[DOMAIN]["settings"]["energy"]["bill"]["keep_years"] = 0
    m.history.prune(now.date())
    check("always: nothing pruned", "2019-05-01" in m.history.days, True)
    hass.data[DOMAIN]["settings"]["energy"]["bill"]["keep_years"] = 5
    m.history.prune(now.date())
    check("5 years: 2019 pruned, 2025 kept", ("2019-05-01" in m.history.days, "2025-10-01" in m.history.days), (False, True))
    check("29 February cut-off", EH._cutoff(datetime(2028, 2, 29).date(), 1), "2027-02-28")
    hass.data[DOMAIN]["settings"]["energy"]["bill"]["keep_years"] = 10

    # ── a measured day is never overwritten by one from Home Assistant ──
    m.history.put("2025-10-01", {"grid_in": 1.0, "src": "ha"})
    check("put: ha does not replace rc", m.history.days["2025-10-01"]["grid_in"], 10.0)
    m.history.put("2025-09-01", {"grid_in": 1.0, "src": "ha"})
    m.history.put("2025-09-01", {"grid_in": 2.0})
    check("put: rc replaces ha", m.history.days["2025-09-01"], {"grid_in": 2.0, "src": "rc"})
    del m.history.days["2025-09-01"]

    # ── energy_ids from the Energy dashboard ──
    hass.data["energy"] = {"cost_sensors": {"sensor.out2": "sensor.out2_compensation"}}
    prefs = {"energy_sources": [
        {"type": "grid", "flow_from": [{"stat_energy_from": "sensor.in1", "stat_cost": "sensor.in1_cost"}],
         "flow_to": [{"stat_energy_to": "sensor.out2", "stat_compensation": None}]},
        {"type": "solar", "stat_energy_from": "sensor.pv"}, {"type": "gas", "stat_energy_from": "sensor.gas"}]}
    ids = EH.energy_ids(hass, prefs)
    check("ids", {k: sorted(v) for k, v in ids.items()},
          {"grid_in": ["sensor.in1"], "grid_out": ["sensor.out2"], "solar": ["sensor.pv"],
           "cost_in": ["sensor.in1_cost"], "earn_out": ["sensor.out2_compensation"]})
    ids2 = EH.energy_ids(hass, {"energy_sources": [{"type": "grid", "stat_energy_from": "sensor.a", "stat_energy_to": "sensor.b"}]})
    check("ids: new grid format", (sorted(ids2["grid_in"]), sorted(ids2["grid_out"]), sorted(ids2["cost_in"])), (["sensor.a"], ["sensor.b"], []))

    # ── fill from Home Assistant with the dashboard's own cost ──
    calls = []
    day_stats = {
        "sensor.in1": rows_day({"2024-01-01": 12.0, "2024-01-02": 8.0, "2025-10-01": 99.0, "2026-12-11": 99.0}, tz),
        "sensor.out2": rows_day({"2024-01-01": 2.0, "2024-01-02": 0.0}, tz),
        "sensor.pv": rows_day({"2024-01-01": 4.0, "2024-01-02": 1.0}, tz),
        "sensor.in1_cost": rows_day({"2024-01-01": 3.6, "2024-01-02": 2.4}, tz),
        "sensor.out2_compensation": rows_day({"2024-01-01": 0.1}, tz),
    }

    async def stats(start, end, sids, period, types_):
        calls.append((period, sorted(sids), start.date().isoformat(), end.date().isoformat()))
        return {k: v for k, v in day_stats.items() if k in sids}

    async def get_prefs():
        return prefs
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats), patch.object(m.history, "_prefs", get_prefs):
        st = await m.history.async_fill(set(m.days))
    check("fill: asks day statistics from the cut-off to today", calls[0][0::2], ("day", "2016-12-12"))
    d1 = m.history.days["2024-01-01"]
    check("fill day 1", d1, {"grid_in": 12.0, "grid_out": 2.0, "cost_in": 3.6, "earn_out": 0.1, "solar": 4.0,
                             "house": 14.0, "house_cost": 4.2, "src": "ha"})
    check("fill day 2: no compensation that day → 0", (m.history.days["2024-01-02"]["earn_out"], m.history.days["2024-01-02"]["house"]), (0.0, 9.0))
    check("fill never touches measured days", (m.history.days["2025-10-01"]["grid_in"], "2026-12-11" in m.history.days), (10.0, False))
    check("status after fill", (st["filled"], st["ha_days"], st["first"], st["busy"], st["filled_at"] is not None), (2, 2, "2024-01-01", False, True))
    with patch.object(EM.dt_util, "utcnow", return_value=now), patch.object(m, "_gas_days", no_gas):
        b = await m.async_bill("2024-01")
    check("bill rows marked from HA", (b["ha_days"], b["rows"][0]["ha"], b["rows"][0]["elec"]), (2, True, 3.5))

    # again without force: nothing new; with force the HA days are replaced
    day_stats["sensor.in1"] = rows_day({"2024-01-01": 20.0, "2024-01-02": 8.0}, tz)
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats), patch.object(m.history, "_prefs", get_prefs):
        st = await m.history.async_fill(set(m.days))
        check("no force: kept", (st["filled"], m.history.days["2024-01-01"]["grid_in"]), (0, 12.0))
        st = await m.history.async_fill(set(m.days), force=True)
        check("force: replaced", (st["filled"], m.history.days["2024-01-01"]["grid_in"]), (2, 20.0))

    # ── fill priced by the contract: dynamic price sensor (hourly mean) ──
    m.history.days = {}
    hass.data[DOMAIN]["settings"]["energy"].update({"price_sensor": "sensor.price", "market_source": "fixed",
                                                    "feed_in_kwh": 0.1, "feed_in_cost_kwh": 0.02})
    prefs2 = {"energy_sources": [{"type": "grid", "flow_from": [{"stat_energy_from": "sensor.in1"}],
                                  "flow_to": [{"stat_energy_to": "sensor.out1"}]}]}
    hass.data["energy"] = {"cost_sensors": {}}
    day_stats = {"sensor.in1": rows_day({"2024-03-01": 3.0, "2024-03-02": 1.0}, tz),
                 "sensor.out1": rows_day({"2024-03-01": 1.0}, tz)}
    hour_stats = {"sensor.in1": rows_hour({"2024-03-01T10:00": 1.0, "2024-03-01T11:00": 2.0, "2024-03-02T10:00": 1.0}, "change", tz),
                  "sensor.out1": rows_hour({"2024-03-01T12:00": 1.0}, "change", tz),
                  "sensor.price": rows_hour({"2024-03-01T10:00": 0.2, "2024-03-01T11:00": 0.3}, "mean", tz)}

    async def stats2(start, end, sids, period, types_):
        src = day_stats if period == "day" else hour_stats
        return {k: v for k, v in src.items() if k in sids}

    async def get_prefs2():
        return prefs2
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats2), patch.object(m.history, "_prefs", get_prefs2):
        await m.history.async_fill(set(m.days))
    d = m.history.days["2024-03-01"]
    check("dynamic: cost = kWh × hourly price", (d["cost_in"], d["earn_out"]), (0.8, 0.08))
    check("dynamic: a day with an hour without price has no cost", "cost_in" in m.history.days["2024-03-02"], False)

    # fixed contract, market price for feed-in from a sensor
    m.history.days = {}
    hass.data[DOMAIN]["settings"]["energy"] = {"bill": {}, "price_kwh": 0.25, "market_source": "sensor",
                                                "market_sensor": "sensor.market", "feed_in_cost_kwh": 0.01}
    hour_stats["sensor.market"] = rows_hour({"2024-03-01T12:00": 0.05}, "mean", tz)
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats2), patch.object(m.history, "_prefs", get_prefs2):
        await m.history.async_fill(set(m.days))
    d = m.history.days["2024-03-01"]
    check("fixed price, market feed-in", (d["cost_in"], d["earn_out"]), (0.75, 0.04))
    check("day without export: earn 0", (m.history.days["2024-03-02"]["cost_in"], m.history.days["2024-03-02"]["earn_out"]), (0.25, 0.0))

    # "derived" feed-in from the price sensor; no feed-in price at all → cost left out on export days
    m.history.days = {}
    hass.data[DOMAIN]["settings"]["energy"] = {"bill": {}, "price_sensor": "sensor.price", "market_source": "derived",
                                                "energy_tax_kwh": 0.1, "buy_markup_kwh": 0.0}
    hour_stats["sensor.price"] = rows_hour({"2024-03-01T10:00": 0.242, "2024-03-01T11:00": 0.242, "2024-03-01T12:00": 0.242,
                                            "2024-03-02T10:00": 0.242}, "mean", tz)
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats2), patch.object(m.history, "_prefs", get_prefs2):
        await m.history.async_fill(set(m.days))
    check("derived feed-in", m.history.days["2024-03-01"]["earn_out"], 0.1)
    m.history.days = {}
    hass.data[DOMAIN]["settings"]["energy"] = {"bill": {}, "price_kwh": 0.25, "market_source": "nordpool"}
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_stats", stats2), \
            patch.object(m.history, "_prefs", get_prefs2), patch("roomcontrol.tariff.market_sensor", return_value=None):
        await m.history.async_fill(set(m.days))
    check("unknown feed-in: no cost on an export day, kWh kept", ("cost_in" in m.history.days["2024-03-01"], m.history.days["2024-03-01"]["grid_in"]), (False, 3.0))
    check("unknown feed-in: cost on a day without export", m.history.days["2024-03-02"]["cost_in"], 0.25)

    # ── no Energy dashboard / statistics failing ──
    async def none_prefs():
        return None
    m.history.days = {}
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_prefs", none_prefs):
        st = await m.history.async_fill(set())
    check("no dashboard: nothing, but marked as tried", (st["filled"], st["days"], st["filled_at"] is not None), (0, 0, True))

    async def boom(*a):
        raise RuntimeError("no recorder")
    with patch.object(EH.dt_util, "utcnow", return_value=now), patch.object(m.history, "_prefs", get_prefs2), patch.object(m.history, "_stats", boom):
        st = await m.history.async_fill(set())
    check("statistics failing: no crash, not busy", (st["days"], st["busy"]), (0, False))
    m.history.busy = True
    check("busy: returns the status", (await m.history.async_fill(set()))["busy"], True)
    m.history.busy = False
    check("real _prefs without energy: None", await m.history._prefs() in (None, {}), True)

    # ── start: fills once after a delay; not again once filled ──
    fills = []

    async def fake_fill(measured, force=False):
        fills.append(sorted(measured))
        return {}
    m.history.filled_at = None
    with patch.object(m.history, "async_fill", fake_fill):
        m.start()
        check("start: a fill is planned", m.history._unsub is not None, True)
        m.history._unsub()
        m.history._unsub = None
        m.history.start(lambda: {"2026-12-11"})
        m.history.shutdown()
        check("shutdown cancels the planned fill", m.history._unsub, None)
        m.history.filled_at = "x"
        m.history.start(lambda: set())
        check("already filled: nothing planned", m.history._unsub, None)
        m.history.filled_at = None
        with patch.object(EH, "FILL_DELAY", 0.01):
            m.history.start(lambda: {"2026-12-11"})
            await asyncio.sleep(0.1)
            await hass.async_block_till_done()
        check("planned fill ran with the measured days", fills, [["2026-12-11"]])
    m.shutdown()

    # ── rows without a value; no export and no feed-in price ──
    check("per_day skips empty rows", EH.per_day({"s": [{"start": 0, "change": None}]}, {"s"}), {})
    check("per_hour skips empty rows", EH.per_hour({"s": [{"start": 0, "mean": None}]}, {"s"}, "mean"), {})
    hass.data[DOMAIN]["settings"]["energy"] = {"bill": {}, "price_kwh": 0.25, "market_source": "nordpool"}
    hour_stats.pop("sensor.out1")
    with patch.object(m.history, "_stats", stats2), patch("roomcontrol.tariff.market_sensor", return_value=None):
        c, e = await m.history._contract_cost({"grid_in": {"sensor.in1"}, "grid_out": {"sensor.out1"}},
                                              now, now, {"2024-03-01"})
    check("no export, no feed-in price: earnings 0", (round(c["2024-03-01"], 3), e), (0.75, {"2024-03-01": 0.0}))

    # ── store round trip ──
    m.history.days = {"2024-01-01": {"grid_in": 1.0, "src": "ha"}}
    m.history.filled_at, m.history.filled = "2026-12-12T10:00:00", 1
    await m.history._store.async_save({"days": m.history.days, "filled_at": m.history.filled_at, "filled": 1})
    h2 = EH.EnergyHistory(hass)
    await h2.async_load()
    check("store round trip", (h2.days, h2.filled_at, h2.filled), (m.history.days, "2026-12-12T10:00:00", 1))
    m.history._save()

    await hass.async_stop(); print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
