"""Energy meter: filling hours from statistics, tips, usage periods and the bill."""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.energy_meter import EnergyMeter
from custom_components.roomcontrol.offpay import hour_key

from .conftest import setup_rc


async def _meter(hass, entry, area):
    await setup_rc(hass, entry, rooms=[{
        "area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
        "groups": [{"id": "g1", "name": "Plafond", "lights": ["light.a"]}],
        "switches": [{"entity_id": "switch.tv", "off_on": ["all_off"]}]}], settings={"energy": {}})
    meter: EnergyMeter = rc_data(hass)["meter"]
    meter.days.clear()
    return meter


def _day(offset: int) -> str:
    return (dt_util.as_local(dt_util.utcnow()).date() - timedelta(days=offset)).isoformat()


async def test_fill_hours_from_statistics(hass: HomeAssistant, entry, area) -> None:
    meter = await _meter(hass, entry, area)
    now = dt_util.as_local(dt_util.utcnow())
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    manager = SimpleNamespace(data={"energy_sources": [
        {"type": "grid", "flow_from": [{"stat_energy_from": "a"}, {}], "flow_to": [{"stat_energy_to": "b"}],
         "stat_energy_from": "c", "stat_energy_to": "d"}, {"type": "solar", "stat_energy_from": "s"}, {"type": "gas"}]})
    stats = {"a": [{"start": start.timestamp(), "change": 1.0}, {"start": start.timestamp(), "change": None}],
             "b": [{"start": start, "change": 0.2}], "s": [{"start": (start - timedelta(days=1)).timestamp(), "change": 5}],
             "c": [{"start": start.timestamp(), "change": 0.5}]}
    instance = SimpleNamespace(async_add_executor_job=AsyncMock(return_value=stats))
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=manager)), \
         patch("homeassistant.helpers.recorder.get_instance", return_value=instance):
        await meter.async_fill_hours()
        meter._filled_day = None
        with patch.object(dt_util, "utcnow", return_value=dt_util.utcnow().replace(hour=5)):
            meter._filled_day = None
            await meter.async_fill_hours()
        await meter.async_fill_hours()  # once a day
    meter._filled_day = None
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(side_effect=RuntimeError)):
        await meter.async_fill_hours()
    meter._filled_day = None
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=SimpleNamespace(data={}))):
        await meter.async_fill_hours()
    meter._filled_day = None
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=manager)), \
         patch("homeassistant.helpers.recorder.get_instance", side_effect=RuntimeError):
        await meter.async_fill_hours()
    meter.fill_hours("2026-01-01", {"grid_in": [1.0] * 24, "grid_out": [0.0] * 24, "solar": [0.0] * 24}, {1, 2, 23}, 12)
    assert meter.days["2026-01-01"]["filled"] == [1, 2]


async def test_coach_tips_apply_and_dismiss(hass: HomeAssistant, entry, area) -> None:
    meter = await _meter(hass, entry, area)
    today = dt_util.as_local(dt_util.utcnow()).date()
    week = meter._week()
    for d in week:
        meter.days[d] = {
            "cost_in": 3.0, "earn_out": 1.0, "house": 10.0, "unassigned": 5.0, "house_cost": 2.0,
            "rooms_cost": {area.id: 1.5}, "names": {f"{area.id}|bundle:g1": "Plafond", f"{area.id}|switch:switch.tv": "TV"},
            "idle": {f"{area.id}|bundle:g1": {"n": 5, "kwh": 1.0, "eur": 0.5}, f"{area.id}|bundle:zz": {"n": 1, "kwh": 0.1, "eur": 0.01}},
            "away": {f"{area.id}|switch:switch.tv": {"h": 12, "w": 20, "eur": 0.4}, f"{area.id}|switch:switch.x": {"h": 1, "eur": 0.0}}}
    for d in meter._week(1):
        meter.days[d] = {"cost_in": 4.0, "earn_out": 0.0}
    rc_data(hass)["planner"] = SimpleNamespace(runs=[{"at": dt_util.utcnow().isoformat(), "key": "car", "ref": 3.0, "cost": 2.0}])
    light = SimpleNamespace(_debug=SimpleNamespace(entries=[{"kind": "off", "reason": "no_motion", "at": dt_util.utcnow().isoformat()}]))
    rc_data(hass).setdefault("entities", {})["x"] = light
    coach = meter.coach()
    assert coach["tips"] and coach["good"] and coach["rooms"] and coach["cost"] is not None
    kinds = {t["kind"] for t in coach["tips"]}
    assert {"idle", "away"} <= kinds
    assert await meter.async_apply(f"idle|{area.id}|bundle:g1")
    assert rc_data(hass)["rooms"][0]["groups"][0]["idle_off"] is True
    assert await meter.async_apply(f"away|{area.id}|switch:switch.tv")
    assert "nobody_home" in rc_data(hass)["rooms"][0]["switches"][0]["off_on"]
    assert not await meter.async_apply("nope")
    meter.dismiss("unassigned")
    meter.dismiss("unassigned")
    assert meter.coach()["dismissed"] == 1
    # a task program started at a dear hour
    offpay = SimpleNamespace(
        prices={f"{d}T{h:02d}": (0.5 if h == 19 else 0.1) for d in week for h in range(24)},
        switches=lambda: {"k": "switch.wm"}, kind=lambda key: ("task", False),
        learning=SimpleNamespace(names={"k": "Wasmachine"}, learners={"k": SimpleNamespace(data={"cycles": [
            {"start": dt_util.as_utc(dt_util.as_local(dt_util.utcnow()).replace(
                year=date.fromisoformat(d).year, month=date.fromisoformat(d).month, day=date.fromisoformat(d).day,
                hour=19, minute=0)).isoformat(), "kwh": 1.5} for d in week] + [{"start": "bad", "kwh": 1}]})}))
    rc_data(hass)["offpay"] = offpay
    tips = meter._task_tips(week, 1.0)
    assert len(week) < 2 or (tips and tips[0]["kind"] == "task")
    rc_data(hass)["offpay"] = None
    assert meter._task_tips(week, 1.0) == []
    assert today.isoformat() in week


async def test_profile_totals_and_periods(hass: HomeAssistant, entry, area) -> None:
    meter = await _meter(hass, entry, area)
    for i in range(1, 4):
        meter.days[_day(i)] = {"hours": {"house": [0.5] * 24}}
    meter.days["x"] = {"hours": {"house": [0.0] * 3}}
    assert meter.use_profile(7)["days"] == 3
    meter.days.clear()
    assert meter.use_profile() is None
    today = _day(0)
    meter.days[today] = {"heat": {f"{area.id}|switch:h": {"kwh": 1.0, "eur": 0.3}},
                         "ac": {f"{area.id}|ac:climate.a": {"kwh": 2.0, "eur": 0.6, "heat": 1.0, "heat_eur": 0.3}}}
    totals = meter.heat_totals(None)
    assert totals["day"]["kwh"] == 1.0 and totals["day"]["kwh_hp"] == 1.0
    assert meter.heat_totals("other")["day"]["kwh"] == 0.0
    assert meter.device_today(area.id, "climate.a")["kwh"] == 2.0 and meter.device_today(area.id, "climate.z") is None
    meter._per_outdoor(meter.days[today], 0.5, 0.2, {"outdoor": [{"split": {"climate.a": 1000}, "heating": {"climate.a": True}}]})
    meter._per_outdoor(meter.days[today], 0.5, None, {"outdoor": [{"split": {"climate.b": 500}}]})
    base_day = date(2026, 3, 15)
    for period in ("day", "week", "month", "year"):
        for offset in (0, 1, 14):
            days, prev, start, end = EnergyMeter._period_days(period, offset, base_day)
            assert days and len(prev) <= len(days) + 31 and start <= end
    assert EnergyMeter._period_days("month", 3, date(2026, 1, 5))[2].year == 2025
    assert meter._upcoming() == []
    rc_data(hass)["planner"] = SimpleNamespace(plans={"p": {"block": {"start": (dt_util.utcnow() + timedelta(hours=1)).isoformat(),
                                                                       "end": (dt_util.utcnow() + timedelta(hours=2)).isoformat()},
                                                             "device": {"area": area.id, "kind": "washer"}},
                                                        "q": {"done": True, "block": {}}})
    rc_data(hass)["battery"] = SimpleNamespace(plan=[1], blocks=lambda: [
        {"action": "charge", "start": "a", "end": (dt_util.utcnow() + timedelta(hours=1)).isoformat(), "price": 0.1},
        {"action": "self", "start": "b", "end": "x"}])
    assert {u["kind"] for u in meter._upcoming()} == {"plan", "battery"}


async def test_gas_nights_and_overview(hass: HomeAssistant, entry, area) -> None:
    meter = await _meter(hass, entry, area)
    assert meter.base_load() is None
    meter.nights = {_day(i): {"n": 30, "house": 200.0, "parts": {f"{area.id}|x": 50.0, "k": 0.1}, "names": {f"{area.id}|x": "Koelkast"}}
                    for i in range(1, 4)}
    base = meter.base_load()
    assert base["nights"] == 3 and base["parts"][0]["name"] == "Koelkast"
    end = dt_util.utcnow()
    manager = SimpleNamespace(data={"energy_sources": [{"type": "gas", "stat_energy_from": "gas1"}]})
    stats = {"gas1": [{"start": end.timestamp(), "change": 1.5}, {"start": end, "change": None}]}
    instance = SimpleNamespace(async_add_executor_job=AsyncMock(return_value=stats))
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=manager)), \
         patch("homeassistant.helpers.recorder.get_instance", return_value=instance):
        out, has = await meter._gas_days(end - timedelta(days=3), end)
        assert has and sum(out.values()) == 1.5
        bill = await meter.async_bill()
        assert bill["month"] if "month" in bill else bill
        await meter.async_bill("2026-01")
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=SimpleNamespace(data={}))):
        assert await meter._gas_days(end - timedelta(days=3), end) == ({}, False)
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(side_effect=RuntimeError)):
        assert await meter._gas_days(end - timedelta(days=3), end) == ({}, False)
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=manager)), \
         patch("homeassistant.helpers.recorder.get_instance", side_effect=RuntimeError):
        assert await meter._gas_days(end - timedelta(days=3), end) == ({}, True)
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.3):
        assert meter.overview()["base"]["month"] > 0
        meter.overview2()
    assert meter.usage("week", 0) and meter.usage("month", 1) and meter.usage("year", 0) and meter.usage("day", 0)
    assert hour_key(dt_util.utcnow())
