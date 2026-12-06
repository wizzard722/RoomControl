"""Unusual use: base load, standby per device and unassigned use per hour."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components import roomcontrol
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.energy_meter import EnergyMeter
from custom_components.roomcontrol.unusual import Unusual, _num, _p90

from .conftest import setup_rc

FRIDGE = "keuken|meter:koel"
TV = "woon|switch:switch.tv"


def _night(house: float, parts: dict[str, float] | None = None) -> dict[str, Any]:
    return {"n": 24, "house": house, "parts": parts or {}, "names": {k: k.split(":")[-1].upper() for k in parts or {}}}


def _learning(hass: HomeAssistant, standby: dict[str, float]) -> Any:
    learning = rc_data(hass)["device_learning"]
    learning.learners = {k: SimpleNamespace(data={"standby": w}) for k, w in standby.items()}
    learning.names = {FRIDGE: "Koelkast", TV: "Tv"}
    return learning


def _meter(hass: HomeAssistant, nights: dict[str, Any], days: dict[str, Any]) -> Any:
    meter = rc_data(hass)["meter"]
    meter.nights, meter.days = nights, days
    return meter


async def _setup(hass: HomeAssistant, entry: Any, cfg: dict[str, Any] | None = None) -> Unusual:
    await setup_rc(hass, entry, settings={"energy": {"price_kwh": 0.25}, **({"unusual": cfg} if cfg is not None else {})})
    return rc_data(hass)["unusual"]


def _local(day: int = 20, hour: int = 7) -> datetime:
    return dt_util.as_local(dt_util.utcnow()).replace(year=2026, month=11, day=day, hour=hour, minute=5)


async def test_helpers() -> None:
    assert _num({"x": 5}, "x", 1) == 5 and _num({"x": True}, "x", 1) == 1 and _num({"x": -2}, "x", 1) == 1
    assert _p90([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]) == 9


async def test_base_load(hass: HomeAssistant, entry: Any) -> None:
    hass.config.language = "nl"
    un = await _setup(hass, entry)
    local = _local()
    nights = {(local.date() - timedelta(days=i)).isoformat(): _night(120, {TV: 10}) for i in range(3, 31)}
    meter = _meter(hass, nights, {})
    sent: list[str] = []
    with patch("custom_components.roomcontrol.device_watch.persistent_notification.async_create",
               side_effect=lambda h, m, **k: sent.append(m)):
        assert un.base_state(local, {}) is None  # last nights missing
        for i in range(3):
            nights[(local.date() - timedelta(days=i)).isoformat()] = _night(200, {TV: 12, FRIDGE: 40})
        state = un.base_state(local, {})
        assert state is not None and state["ref"] == 120 and [p["key"] for p in state["more"]] == [FRIDGE]
        assert un.check(dt_util.as_utc(local)) == ["base"]
        assert sent[-1].startswith("Het sluipverbruik is 3 nachten op rij hoger dan normaal: 200 W 's nachts, normaal 120 W (+80 W")
        assert "KOEL (+40 W)" in sent[-1]
        # the same episode: no second message
        un.data.pop("checked")
        assert un.check(dt_util.as_utc(local + timedelta(days=0))) == []
        # back to normal, then up again without known parts
        nights[local.date().isoformat()] = _night(130)
        assert not un.check_base(local, {}) and "base_alert" not in un.data
        nights[local.date().isoformat()] = _night(300)
        hass.config.language = "en"
        assert un.check_base(local, {"mute": [FRIDGE]})
        assert "cannot see which device" in sent[-1]
        # not enough reference nights
        meter.nights = {k: v for k, v in nights.items() if k >= (local.date() - timedelta(days=8)).isoformat()}
        assert un.base_state(local, {}) is None
    un.data["checked"] = None
    rc_data(hass)["settings"]["unusual"] = {"on": False}
    assert un.check(dt_util.as_utc(local)) == []


async def test_standby(hass: HomeAssistant, entry: Any) -> None:
    hass.config.language = "nl"
    un = await _setup(hass, entry, {"base": False, "rest": False})
    local = _local()
    learning = _learning(hass, {FRIDGE: 2.0, TV: 1.0})
    _meter(hass, {}, {})
    un.data["sb"] = {FRIDGE: {(local.date() - timedelta(days=i)).isoformat(): (14.0 if i < 7 else 2.0) for i in range(0, 35)},
                     TV: {(local.date() - timedelta(days=i)).isoformat(): 1.0 for i in range(1, 35)},
                     "gone|x": {"2020-01-01": 1.0}}
    learning.learners[FRIDGE].data["standby"] = 14.0
    sent: list[str] = []
    with patch("custom_components.roomcontrol.device_watch.persistent_notification.async_create",
               side_effect=lambda h, m, **k: sent.append(m)):
        assert un.check(dt_util.as_utc(local)) == ["standby"]
        assert sent == ["Koelkast gebruikt al een week meer in rust: 14 W, normaal 2 W (+12 W, ongeveer € 2,16 per maand)."]
        assert "gone|x" not in un.data["sb"] and un.data["sb"][TV][local.date().isoformat()] == 1.0
        assert un.check_standby(local, {}) == 0  # once per episode
        un.data["sb"][FRIDGE][local.date().isoformat()] = 2.0
        assert un.check_standby(local, {}) == 0 and FRIDGE not in un.data["sb_alert"]
        un.data["sb"][FRIDGE][local.date().isoformat()] = 20.0
        assert un.check_standby(local, {"mute": [FRIDGE]}) == 0
    status = un.status()
    assert [d["name"] for d in status["devices"]] == ["Koelkast", "Tv"]
    assert status["devices"][0]["muted"] is False and status["last"][0]["kind"] == "standby"


async def test_rest_per_hour(hass: HomeAssistant, entry: Any) -> None:
    hass.config.language = "en"
    un = await _setup(hass, entry, {"base": False, "standby": False, "rest_w": 300})
    local = _local(hour=14)
    days: dict[str, Any] = {}
    for i in range(0, 29):
        d = (local.date() - timedelta(days=i)).isoformat()
        days[d] = {"hours": {"rest": [0.2 + (0.01 * (i % 5)) for _ in range(24)]}}
    _meter(hass, {}, days)
    today = days[local.date().isoformat()]["hours"]["rest"]
    sent: list[str] = []
    with patch("custom_components.roomcontrol.device_watch.persistent_notification.async_create",
               side_effect=lambda h, m, **k: sent.append(m)):
        today[13] = 0.9
        assert un.check(dt_util.as_utc(local)) == []  # one hour is not enough
        today[12] = 0.8
        un.data.pop("rest_hour")
        assert un.check(dt_util.as_utc(local)) == ["rest"]
        assert sent[-1].startswith("The use RoomControl cannot assign to a room has been higher than normal for 2 hours: 850 W")
        un.data.pop("rest_hour")
        assert un.check(dt_util.as_utc(local)) == []  # once a day
        un.data.pop("rest_sent")
        days[local.date().isoformat()]["filled"] = [13]
        assert un.rest_state(local) is None
        days[local.date().isoformat()]["hours"] = {}
        assert un.rest_state(local) is None
        days[local.date().isoformat()] = {"hours": {"rest": today}}
        _meter(hass, {}, {local.date().isoformat(): days[local.date().isoformat()]})
        assert un.rest_state(local) is None  # no history


async def test_meter_keeps_rest_and_nights(hass: HomeAssistant, entry: Any) -> None:
    await setup_rc(hass, entry)
    meter = EnergyMeter(hass)
    day: dict[str, Any] = {}
    meter._per_hour(day, 3, 0.5, 1000.0, {}, [], 200.0, 300.0)
    assert day["hours"]["rest"][3] == 0.25
    status = {"rooms": {}, "phases": {"l1": 400.0}, "phase_detail": {}}
    now = dt_util.utcnow()
    meter.add(status, now)
    meter.add(status, now + timedelta(seconds=30))
    key = dt_util.as_local(now + timedelta(seconds=30)).strftime("%Y-%m-%d")
    assert sum(meter.days[key]["hours"]["rest"]) > 0


async def test_ws_and_unload(hass: HomeAssistant, entry: Any) -> None:
    un = await _setup(hass, entry, {"mute": [TV]})
    _learning(hass, {TV: 1.0})
    today = dt_util.as_local(dt_util.utcnow()).date()
    un.data["sb"] = {TV: {(today - timedelta(days=i)).isoformat(): 1.0 for i in range(0, 30)}}
    connection = MagicMock()
    roomcontrol.ws_unusual(hass, connection, {"id": 1, "type": "roomcontrol/unusual"})
    result = connection.send_result.call_args[0][1]
    assert result["devices"] == [{"key": TV, "name": "Tv", "muted": True, "standby": 1.0, "ref": 1.0, "alert": False}]
    un._tick()
    rc_data(hass).pop("device_watch")
    un._send("rest", "x")
    rc_data(hass).pop("unusual")
    roomcontrol.ws_unusual(hass, connection, {"id": 2, "type": "roomcontrol/unusual"})
    assert connection.send_result.call_args[0][1] == {}
    rc_data(hass)["unusual"] = un
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert un._unsub is None
