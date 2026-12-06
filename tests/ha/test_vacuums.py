"""Vacuum moments: when they start, who must be home and the alarm during a run."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.vacuums import PlanState, _hhmm, plan_key

from .conftest import setup_rc


def test_helpers() -> None:
    assert plan_key("a", "p") == "a:p"
    assert _hhmm("07:30") == (7, 30) and _hhmm("x") is None and _hhmm("25:00") is None
    state = PlanState()
    state.cancel()


PLAN = {"id": "p1", "time": "10:00", "days": [0, 1, 2, 3, 4, 5, 6], "enabled": True}


async def _setup(hass, entry, area, plan=None, settings=None):
    plan = {**PLAN, **(plan or {})}
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
                                        "vacuums": ["vacuum.v"], "vacuum_plans": [plan]}],
                   settings={"persons": ["person.a"], "alarm_entity": "alarm_control_panel.huis", **(settings or {})})
    return rc_data(hass)["vacuums"]


def _calls(hass: HomeAssistant, domain: str, service: str) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    hass.services.async_register(domain, service, calls.append)
    return calls


async def test_moment_starts_and_info(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area)
    start = _calls(hass, "vacuum", "start")
    hass.states.async_set("person.a", "home")
    key = plan_key(area.id, "p1")
    assert mgr.find(key) and mgr.find("zzz") is None
    assert mgr.rooms_with_vacuum() == [area.id]
    info = mgr.plan_info(area.id)
    assert info["p1"]["next"] is not None
    await mgr._moment(key)
    await hass.async_block_till_done()
    assert len(start) == 1 and "vacuum.v" in mgr.runs
    assert mgr.plan_info(area.id)["p1"]["last_run"]
    # the run ends: docked
    hass.states.async_set("vacuum.v", "cleaning")
    hass.states.async_set("vacuum.v", "docked")
    await hass.async_block_till_done()
    assert "vacuum.v" not in mgr.runs and area.id in mgr.last_clean
    await mgr._moment("unknown")
    await mgr.async_start()


async def test_blocked_waiting_and_retry(hass: HomeAssistant, entry, area) -> None:
    later = (dt_util.now() + timedelta(hours=2)).strftime("%H:%M")
    mgr = await _setup(hass, entry, area, {"home_persons": ["person.a"], "retry": True, "retry_until": later})
    start = _calls(hass, "vacuum", "start")
    hass.states.async_set("person.a", "not_home")
    key = plan_key(area.id, "p1")
    assert mgr.blocked(mgr.find(key)[2]) == "not_allowed"
    if dt_util.now().hour < 22:
        await mgr._moment(key)
        assert mgr.states[key].last_note == "waiting"
        hass.states.async_set("person.a", "home")
        await hass.async_block_till_done()
        assert len(start) == 1
    assert mgr._retry_until({"retry": True, "retry_until": "xx"}) is None
    # blocked, no retry
    mgr2_plan = mgr.find(key)[2]
    mgr2_plan["retry"] = False
    hass.states.async_set("person.a", "not_home")
    await mgr._moment(key)
    assert mgr.states[key].last_note == "not_allowed"
    # the alarm state allows it
    mgr2_plan["alarm_states"] = ["armed_away"]
    hass.states.async_set("alarm_control_panel.huis", "armed_away")
    assert mgr.blocked(mgr2_plan) is None
    assert mgr.blocked({}) is None
    # waiting moment that expired or vanished
    mgr.states[key].waiting_until = dt_util.now() - timedelta(minutes=1)
    mgr._start_waiting()
    assert mgr.states[key].waiting_until is None
    mgr.states[key].waiting_until = dt_util.now() + timedelta(minutes=1)
    mgr.states["gone"] = PlanState()
    mgr.states["gone"].waiting_until = dt_util.now() + timedelta(minutes=1)
    mgr._start_waiting()
    assert mgr.states["gone"].waiting_until is None


async def test_nobody_home_alarm(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area, settings={"alarm": {"code": "1234"}})
    start = _calls(hass, "vacuum", "start")
    disarm: list[ServiceCall] = []

    def do_disarm(call: ServiceCall) -> None:
        disarm.append(call)
        hass.states.async_set("alarm_control_panel.huis", "disarmed")

    hass.services.async_register("alarm_control_panel", "alarm_disarm", do_disarm)
    arm_away = _calls(hass, "alarm_control_panel", "alarm_arm_away")
    arm_vacation = _calls(hass, "alarm_control_panel", "alarm_arm_vacation")
    hass.states.async_set("person.a", "not_home")
    hass.states.async_set("alarm_control_panel.huis", "armed_vacation")
    assert await mgr.start_clean(area_id=area.id)
    assert start and disarm and disarm[0].data["code"] == "1234"
    assert rc_data(hass)["vacuum_alarm_hold"] == "armed_vacation"
    hass.states.async_set("vacuum.v", "cleaning")
    hass.states.async_set("vacuum.v", "docked")
    await hass.async_block_till_done()
    assert arm_vacation and not arm_away
    # someone home: left alone; and a person coming home clears the hold
    rc_data(hass)["vacuum_alarm_hold"] = "armed_home"
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    assert "vacuum_alarm_hold" not in rc_data(hass)
    assert await mgr._run_over("vacuum.v") is None


async def test_start_clean_edge_cases(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area)
    hass.states.async_set("person.a", "home")
    assert not await mgr.start_clean(area_id="nope")
    assert not await mgr.start_clean(key="nope")
    with patch("custom_components.roomcontrol.vacuums.smoke_active", return_value=True):
        assert not await mgr.start_clean(area_id=area.id)
    # no vacuum service registered → the start fails
    key = plan_key(area.id, "p1")
    assert not await mgr.start_clean(key=key)
    assert mgr.states[key].last_note == "start_failed"
    # the alarm service failing is only logged
    def boom(call: ServiceCall) -> None:
        raise RuntimeError("code needed")

    hass.services.async_register("alarm_control_panel", "alarm_arm_away", boom)
    await mgr._alarm("alarm_arm_away")
    assert await mgr._alarm("alarm_arm_home") is None
    mgr.stop()
