"""Weekly report: the week's energy from the meter's days, the message and sending it."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import ws_weekly
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.weekly import (
    _base_load,
    _notable_text,
    _num,
    _tip_text,
    _TEXT,
    build_message,
    send_time,
    week_report,
)

from .conftest import setup_rc

# Wednesday 9 December 2026, noon in Amsterdam: the week runs Mon 7 – Sun 13.
WED = datetime(2026, 12, 9, 11, 0, tzinfo=dt_util.UTC)


def _d(day: int, house: float, **extra: Any) -> dict[str, Any]:
    return {"house": house, "house_cost": house * 0.3, "cost_in": house * 0.25, "earn_out": 0.5, **extra}


async def _setup(hass: HomeAssistant, entry, area, weekly: dict[str, Any] | None = None):
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}],
                   settings={"energy": {}, "weekly": weekly or {"on": True},
                             "person_notify": {"person.a": "notify.mobile_a"}})
    meter = rc_data(hass)["meter"]
    meter.days.clear()
    meter.nights.clear()
    a = area.id
    meter.days.update({
        # last week: Mon 30 Nov – Sun 6 Dec
        "2026-11-30": _d(0, 10.0, rooms={a: 2.0}),
        "2026-12-01": _d(1, 12.0, rooms={a: 2.0}),
        "2026-12-02": _d(2, 11.0, rooms={a: 1.0}),
        # this week up to Wednesday
        "2026-12-07": _d(0, 9.0, solar=4.0, grid_out=1.0, grid_in=6.0, car=3.0, rooms={a: 4.0},
                         ac={f"{a}|ac:x": {"kwh": 1.5, "eur": 0.4}},
                         idle={f"{a}|bundle:g": {"n": 2, "eur": 0.2, "kwh": 0.5}},
                         away={f"{a}|switch:switch.tv": {"h": 8.0, "eur": 0.1, "w": 20}},
                         names={f"{a}|switch:switch.tv": "Tv"}),
        "2026-12-08": _d(1, 14.0, solar=2.0, grid_out=0.0, rooms={a: 3.0},
                         idle={f"{a}|bundle:g": {"n": 2, "eur": 0.1, "kwh": 0.3}},
                         away={f"{a}|switch:switch.tv": {"h": 5.0, "eur": 0.1, "w": 20}}),
        "2026-12-09": {"house": 0.0},  # measured, nothing yet (no price)
    })
    for i, w in enumerate((100, 110, 105)):
        meter.nights[f"2026-11-{25 + i}"] = {"n": 30, "house": w}
    for i, w in enumerate((180, 190, 200)):
        meter.nights[f"2026-12-0{7 + i}"] = {"n": 30, "house": w}
    meter.nights["2026-12-01"] = {"n": 3, "house": 999}  # too few samples
    return meter


async def test_report_and_message(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area)
    with patch.object(dt_util, "utcnow", return_value=WED):
        rep = week_report(hass)
    assert rep is not None
    assert (rep["week"], rep["days"], rep["measured"], rep["running"]) == (50, 3, 3, True)
    assert rep["house"] == 23.0 and rep["prev"]["house"] == 33.0
    assert rep["cost"] == round(23 * 0.25 - 1.0, 2)
    assert (rep["solar"], rep["self_use"], rep["self_pct"]) == (6.0, 5.0, 83)
    assert rep["car"]["kwh"] == 3.0 and rep["ac"] == {"kwh": 1.5, "eur": 0.4}
    assert rep["rooms"][0]["kwh"] == 7.0 and rep["rooms"][0]["prev"] == 5.0
    kinds = [n["kind"] for n in rep["notable"]]
    assert kinds == ["idle", "away", "base", "room", "peak"]
    assert rep["notable"][2] == {"kind": "base", "now": 190, "before": 105}
    for lang in ("nl", "en"):
        hass.config.language = lang
        title, message = build_message(hass, rep)
        assert "50" in title and len(message.splitlines()) == 8
    hass.config.language = "nl"
    assert "−30 %" in build_message(hass, rep)[1]
    assert "€ 4,75" in build_message(hass, rep)[1]
    # a week back: no tip, no "running"
    with patch.object(dt_util, "utcnow", return_value=WED):
        back = week_report(hass, 1)
    assert back is not None and back["tip"] is None and not back["running"] and back["prev"] is None
    assert back["solar"] is None and back["car"] is None
    assert build_message(hass, back)[1].startswith("Verbruik 33,0 kWh\nKosten")
    with patch.object(dt_util, "utcnow", return_value=WED):
        empty = week_report(hass, 5)
    assert empty is not None and build_message(hass, empty)[1] == _TEXT["nl"]["empty"]


async def test_room_up_and_tip(hass: HomeAssistant, entry, area) -> None:
    meter = await _setup(hass, entry, area)
    meter.days["2026-12-08"]["rooms"] = {area.id: 30.0}
    tip = {"id": "idle|x", "kind": "idle", "area": area.id, "name": "Plafond", "per_week": 0.8}
    with patch.object(dt_util, "utcnow", return_value=WED), \
         patch.object(type(meter), "coach", return_value={"tips": [tip]}):
        rep = week_report(hass)
    assert rep is not None
    assert any(n["kind"] == "room" and n["pct"] == 580 for n in rep["notable"])
    assert rep["tip"]["room"] == "Woonkamer"
    assert "Plafond (Woonkamer)" in build_message(hass, rep)[1]
    with patch.object(dt_util, "utcnow", return_value=WED), \
         patch.object(type(meter), "coach", side_effect=RuntimeError):
        assert week_report(hass)["tip"] is None  # type: ignore[index]


def test_helpers() -> None:
    assert send_time({}) == (6, 19, 0)
    assert send_time({"day": 2, "time": "07:30"}) == (2, 7, 30)
    assert send_time({"day": 9, "time": "25:00"}) == (6, 19, 0)
    assert send_time({"time": "x"}) == (6, 19, 0)
    assert _num(1234.5, "nl") == "1.234,5" and _num(1234.5, "en") == "1,234.5"
    t = _TEXT["en"]
    assert _tip_text({"kind": "away", "name": "Tv"}, t) == "Tv off when nobody is home"
    assert _tip_text({"kind": "task", "name": "Vaatwasser", "best": "13:00"}, t) == "start Vaatwasser around 13:00"
    assert "42 %" in _tip_text({"kind": "unassigned", "pct": 42}, t)
    assert _notable_text({"kind": "room", "name": "Hal", "pct": 50}, t, "en") == "Hal used 50 % more than last week"
    assert _notable_text({"kind": "peak", "day": "2026-12-07", "kwh": 14.0}, t, "en") == "Busiest day: Mon with 14.0 kWh"
    assert _base_load({}, ["2026-12-07"]) is None
    nights = {f"d{i}": {"n": 30, "house": 100} for i in range(3)} | {f"e{i}": {"n": 30, "house": 110} for i in range(3)}
    assert _base_load(nights, ["e0", "e1", "e2"]) is None  # only 10 W more


async def test_send_and_schedule(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area, {"on": True, "day": 2, "time": "12:00", "persons": ["person.a", 5]})
    calls: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_a", calls.append)
    weekly = rc_data(hass)["weekly"]
    with patch.object(dt_util, "utcnow", return_value=WED):
        st = weekly.status()
        assert st["targets"] == ["notify.mobile_a"]
        assert st["next"].startswith("2026-12-16T12:00")  # today's moment has passed
        weekly._tick(WED + timedelta(days=1))  # Thursday: not the day
        assert weekly.last_sent is None
        weekly._tick(WED)
        await hass.async_block_till_done()
    assert weekly.last_sent is not None and len(calls) == 1
    assert calls[0].data["title"] == "Weekly report week 49"  # Wednesday: the week before
    # off: no timer, no next
    rc_data(hass)["settings"]["weekly"] = {"on": False}
    weekly._sync()
    assert weekly._timer is None and weekly.next_at() is None
    weekly._tick(WED)
    # on Sunday the running week; a test without persons goes to Home Assistant anyway
    rc_data(hass)["settings"]["weekly"] = {"on": True, "ha": False}
    weekly._sync()
    sunday = datetime(2026, 12, 13, 17, 0, tzinfo=dt_util.UTC)
    with patch.object(dt_util, "utcnow", return_value=sunday):
        sent = weekly.send(test=True)
        assert weekly.next_at().startswith("2026-12-13T19:00")  # type: ignore[union-attr]
    assert sent["to"] == ["ha"] and "50" in sent["title"]
    rc_data(hass).pop("meter")
    assert weekly.send() == {"title": None, "message": None, "to": []}
    assert week_report(hass) is None
    weekly.stop()
    assert weekly._timer is None


async def test_websocket(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area)
    conn = MagicMock()
    with patch.object(dt_util, "utcnow", return_value=WED):
        ws_weekly(hass, conn, {"id": 1, "type": "roomcontrol/weekly", "offset": 1, "send": True})
    result = conn.send_result.call_args[0][1]
    assert result["report"]["offset"] == 1 and result["sent"]["to"] == ["ha"]
    rc_data(hass).pop("weekly").stop()
    ws_weekly(hass, conn, {"id": 2, "type": "roomcontrol/weekly"})
    assert conn.send_result.call_args[0][1] == {}
