"""Locks: lock times, locking when nobody is home, catching up missed times."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.locks import LockManager, _minutes, lock_key

from .conftest import setup_rc

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def _lock_calls(hass: HomeAssistant) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    hass.services.async_register("lock", "lock", calls.append)
    return calls


async def _setup(hass, entry, area, lock):
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
                                        "locks": [{"entity_id": "lock.voor", **lock}]}])
    return rc_data(hass)["locks"]


def test_helpers() -> None:
    assert lock_key("a", "lock.x") == "a:lock.x"
    assert _minutes(3, 5) == 3.0 and _minutes("x", 5) == 5.0 and _minutes(-1, 5) == 5.0
    assert LockManager._time_of({"time": "22:30"}) == 22 * 60 + 30
    assert LockManager._time_of({"start": {"type": "time", "time": "07:00"}}) == 7 * 60
    assert LockManager._time_of({"start": {"type": "sunset"}}) is None


async def test_lock_at_time(hass: HomeAssistant, entry, area) -> None:
    local = dt_util.now().replace(hour=22, minute=1, second=0, microsecond=0)
    mgr = await _setup(hass, entry, area, {"slots": [{"time": "22:00", "days": ALL_DAYS}]})
    calls = _lock_calls(hass)
    hass.states.async_set("lock.voor", "unlocked", {"friendly_name": "Voordeur"})
    with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=dt_util.as_utc(local)):
        mgr.evaluate()
        await hass.async_block_till_done()
        assert [c.data["entity_id"] for c in calls] == [["lock.voor"]]
        mgr.evaluate()  # once per day
        await hass.async_block_till_done()
        assert len(calls) == 1
        assert mgr.find(area.id, "lock.voor") is not None and mgr.find(area.id, "x") is None
        info = mgr.lock_info(area.id, mgr.find(area.id, "lock.voor")[1], dt_util.as_utc(local))
        assert info["next"] and info["away_lock"] is False
    assert mgr.next_time({"slots_enabled": False}, dt_util.utcnow()) is None
    assert mgr.next_time({"slots": [{"time": "22:00", "days": []}, {"enabled": False, "time": "1:00"}]}, dt_util.utcnow()) is None
    assert mgr.due_times("k", {"slots_enabled": False}, dt_util.utcnow()) == []


async def test_already_locked_and_unavailable(hass: HomeAssistant, entry, area) -> None:
    local = dt_util.now().replace(hour=22, minute=2, second=0, microsecond=0)
    mgr = await _setup(hass, entry, area, {"slots": [{"time": "22:00", "days": ALL_DAYS}]})
    calls = _lock_calls(hass)
    now = dt_util.as_utc(local)
    with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=now):
        hass.states.async_set("lock.voor", "unavailable")
        mgr.evaluate()
        hass.states.async_set("lock.voor", "locked")
        mgr.evaluate()
    await hass.async_block_till_done()
    assert not calls
    # a missed time that the lock never became available for
    key = lock_key(area.id, "lock.voor")
    mgr._catch_up[key] = now
    mgr._started = now - timedelta(hours=2)
    hass.states.async_set("lock.voor", "unavailable")
    with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=now):
        mgr.evaluate()
    assert key not in mgr._catch_up


async def test_lock_when_away(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area, {"away_lock": True, "away_minutes": 2})
    calls = _lock_calls(hass)
    start = dt_util.utcnow()
    hass.states.async_set("lock.voor", "unlocked")
    with patch("custom_components.roomcontrol.locks.anyone_home", return_value=False):
        with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=start):
            mgr.evaluate()
        later = start + timedelta(minutes=3)
        with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=later):
            mgr.evaluate()
            await hass.async_block_till_done()
            assert len(calls) == 1
            mgr.evaluate()  # retry only after 5 minutes
            await hass.async_block_till_done()
            assert len(calls) == 1
    with patch("custom_components.roomcontrol.locks.anyone_home", return_value=True):
        mgr.evaluate()
    assert mgr._away_since is None
    with patch("custom_components.roomcontrol.locks.smoke_active", return_value=True):
        mgr.evaluate()


async def test_missed_time_catch_up(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area, {"slots": [{"time": "03:00", "days": ALL_DAYS}]})
    calls = _lock_calls(hass)
    now = dt_util.utcnow()
    mgr._last_seen = now - timedelta(days=1)
    mgr._catch_up_done = False
    hass.states.async_set("lock.voor", "unlocked")
    local_now = dt_util.as_local(now)
    # make sure 03:00 lies between last seen and now
    with patch("custom_components.roomcontrol.locks.dt_util.utcnow", return_value=dt_util.as_utc(local_now.replace(hour=12))):
        mgr.evaluate()
        await hass.async_block_till_done()
    assert calls
    assert mgr.missed_time({"slots_enabled": False}, now, now) is None
    mgr._catch_up_done = False
    mgr._last_seen = None
    mgr.evaluate()


async def test_lock_failures_room_and_options(hass: HomeAssistant, entry, area) -> None:
    mgr = await _setup(hass, entry, area, {})
    entity = AsyncMock()
    rc_data(hass).setdefault("entities", {})[area.id] = entity

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("jammed")

    hass.services.async_register("lock", "lock", boom)
    await mgr._lock(["lock.voor"], area.id)
    await mgr.lock_room(area.id)
    await mgr.lock_room("nope")
    await mgr.set_option(area.id, "lock.voor", {"away_lock": True})
    assert rc_data(hass)["rooms"][0]["locks"][0]["away_lock"] is True
    mgr._log("nope", "x", "lock.voor")
    mgr.stop()
    await mgr.async_load()
