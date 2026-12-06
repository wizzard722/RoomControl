"""Off-peak savings: recording switch periods, the analysis, advice and trials."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.offpay import OffPay, _hm, hour_key

from .conftest import setup_rc

KEY = "AREA|switch:switch.boiler"


def test_helpers() -> None:
    assert _hm("06:30") == (6, 30) and _hm("x") is None and _hm("30:00") is None
    assert hour_key(dt_util.utcnow()).count("T") == 1


async def _offpay(hass, entry, area, power=None):
    key = KEY.replace("AREA", area.id)
    room = {"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
            "switches": [{"entity_id": "switch.boiler"}], "power": {"switch:switch.boiler": power or {}}}
    await setup_rc(hass, entry, rooms=[room], settings={"energy": {"enabled": True, "price_sensor": "sensor.prijs"}})
    off: OffPay = rc_data(hass)["offpay"]
    return off, key


def _fill(off: OffPay, key: str) -> None:
    now = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    hours = {}
    periods = []
    for day in range(1, 12):
        base = now - timedelta(days=day)
        for h in range(24):
            t = base.replace(hour=h)
            hours[hour_key(t)] = 0.2 if day % 3 else 0.02 if h < 6 else 0.3
        if day % 3 == 0:
            off_t = base.replace(hour=0, minute=30)
            periods.append({"off": off_t.isoformat(), "on": (off_t + timedelta(hours=6)).isoformat(), "why": "trial"})
    off.periods["switch.boiler"] = periods
    off.learning = SimpleNamespace(learners={key: SimpleNamespace(data={"hours": hours, "run_w": 2000})}, sensors={key: "x"})
    for t in list(hours):
        off.prices[t] = 0.2


async def test_record_and_boot(hass: HomeAssistant, entry, area) -> None:
    off, key = await _offpay(hass, entry, area)
    off.learning = SimpleNamespace(learners={}, sensors={key: "x"})
    assert off.switches() == {key: "switch.boiler"}
    off._sync()
    hass.states.async_set("switch.boiler", "on")
    hass.states.async_set("switch.boiler", "off")
    hass.states.async_set("switch.boiler", "on")
    await hass.async_block_till_done()
    assert off.periods["switch.boiler"][-1]["why"] == "hand" and off.periods["switch.boiler"][-1]["on"]
    rc_data(hass).setdefault("switch_why", {})["switch.boiler"] = "slot"
    off._record("switch.boiler", "on", "off", dt_util.utcnow())
    assert off.periods["switch.boiler"][-1]["why"] == "slot"
    # the boot reads the recorder's history
    rows = [SimpleNamespace(state="on", last_changed=dt_util.utcnow() - timedelta(days=2)),
            SimpleNamespace(state="off", last_changed=dt_util.utcnow() - timedelta(days=1)),
            SimpleNamespace(state="on", last_changed=dt_util.utcnow() - timedelta(hours=20))]
    with patch.object(off, "_async_history", AsyncMock(return_value=rows)):
        await off._async_boot_switch("switch.boiler")
    prices = [SimpleNamespace(state=s, last_changed=dt_util.utcnow()) for s in ("0.21", "x", "21", "2100000")]
    with patch.object(off, "_async_history", AsyncMock(return_value=prices)):
        await off._async_boot_prices()
        assert off.prices
    assert await off._async_history("switch.boiler") == []  # no recorder in the test
    off._sync()
    off.shutdown()


async def test_prices_tick_and_schedule(hass: HomeAssistant, entry, area) -> None:
    off, key = await _offpay(hass, entry, area)
    now = dt_util.utcnow()
    with patch("custom_components.roomcontrol.tariff.buy_rows",
               return_value=[{"start": now - timedelta(hours=1), "price": 0.3}, {"start": now + timedelta(hours=1), "price": 0.5}]), \
         patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.25):
        off._record_prices(now)
        off._record_prices(now)
        assert hour_key(now - timedelta(hours=1)) in off.prices
    off.prices["2000-01-01T00"] = 1.0
    with patch("custom_components.roomcontrol.offpay.dt_util.utcnow", return_value=now.replace(minute=5)):
        off._tick()
    assert "2000-01-01T00" not in off.prices
    with patch("custom_components.roomcontrol.offpay.dt_util.utcnow", return_value=now.replace(minute=0)):
        off._tick()
    # energy switched off: a held switch is given back
    off.learning = SimpleNamespace(learners={}, sensors={key: "x"})
    off.trials[key] = {"off_now": True, "started": "2026-01-01", "on": "06:30"}
    with patch("custom_components.roomcontrol.const.energy_enabled", return_value=False):
        turned = AsyncMock()
        with patch("custom_components.roomcontrol.room_switches.async_turn", turned):
            off._tick()
            await hass.async_block_till_done()
        assert off.trials[key]["off_now"] is False
        off._on_switch(SimpleNamespace(data={"entity_id": "switch.boiler", "old_state": None, "new_state": None}))


async def test_analysis_and_advice(hass: HomeAssistant, entry, area) -> None:
    off, key = await _offpay(hass, entry, area, power={"kind": "warm", "ready_by": "06:30"})
    assert off.analysis("nope")["reasons"] == []
    _fill(off, key)
    result = off.analysis(key)
    assert result["kind"] == "warm" and result["guessed"] is False
    assert result["reasons"] and result["reasons"][0]["why"] == "trial"
    assert result["advice"] is None or "off" in result["advice"] or "needs_ready" in result["advice"]
    assert off.kind(key) == ("warm", False)
    # without the ready-by time the advice asks for it
    rooms = rc_data(hass)["rooms"]
    rooms[0]["power"]["switch:switch.boiler"] = {"kind": "standby"}
    assert off.analysis(key)["advice"] is None
    rooms[0]["power"]["switch:switch.boiler"] = {"watch": {"cool": True}}
    assert off.kind(key) == ("cool", True)
    rooms[0]["power"]["switch:switch.boiler"] = {"kind": "warm"}
    off.kind(key)
    results = {"trial": [{"off": dt_util.utcnow().timestamp() - 40000, "hours": 6.0, "back_kwh": 0.6, "saved": 1.0, "back": 0.2}]}
    assert off._advice(key, results, {h: 0.2 for h in range(24)}, 0.2) == {"needs_ready": True, "enough": True}
    assert off._advice(key, {}, {}, 0.2) == {"needs_ready": True, "enough": False}
    rooms[0]["power"]["switch:switch.boiler"] = {"kind": "warm", "ready_by": "06:30"}
    advice = off._advice(key, results, {h: 0.2 for h in range(24)}, 0.2)
    assert advice is None or advice["ready_by"] == "06:30"
    off.prices.clear()
    assert off._profile_prices(None)[3] == 0.0


async def test_trial_cycle(hass: HomeAssistant, entry, area) -> None:
    off, key = await _offpay(hass, entry, area, power={"ready_by": "06:30"})
    off.learning = SimpleNamespace(learners={}, sensors={key: "x"})
    assert off._trial_status(key) is None
    off.start_trial(key)
    assert off._trial_status(key)["night"] == 1
    calls = []
    hass.states.async_set("switch.boiler", "on")
    local = dt_util.now().replace(hour=1, minute=0, second=0, microsecond=0)
    with patch("custom_components.roomcontrol.room_switches.async_turn", AsyncMock(side_effect=lambda *a: calls.append(a))):
        off._run_trials(dt_util.as_utc(local))
        await hass.async_block_till_done()
        assert off.trials[key]["off_now"] is True and calls
        off._run_trials(dt_util.as_utc(local.replace(hour=12)))  # the window is over: back on
        await hass.async_block_till_done()
        assert off.trials[key]["off_now"] is False and len(calls) == 2
        off.trials[key]["started"] = (dt_util.now().date() - timedelta(days=30)).isoformat()
        off._run_trials(dt_util.as_utc(local))
        assert key not in off.trials
        off.start_trial(key)
        off.trials[key]["off_now"] = True
        off.stop_trial(key)
        await hass.async_block_till_done()
        assert key not in off.trials
        off.stop_trial("nope")


async def test_auto_schedules(hass: HomeAssistant, entry, area) -> None:
    off, key = await _offpay(hass, entry, area, power={"auto_schedule": True})
    learner = SimpleNamespace(data={})
    off.learning = SimpleNamespace(learners={key: learner}, sensors={key: "x"})
    proposal = {"enough": True, "proposal": [{"time": "07:00", "days": [0]}]}
    with patch("custom_components.roomcontrol.usage.usage", return_value=proposal):
        off._auto_schedules(dt_util.utcnow())
        await hass.async_block_till_done()
        assert learner.data["auto_week"]
        off._auto_schedules(dt_util.utcnow())  # same week: nothing
    assert rc_data(hass)["rooms"][0]["switches"][0].get("slots") == proposal["proposal"]
