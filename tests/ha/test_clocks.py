"""Alarm clocks: going off, snoozing, curtains, music and stopping."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.clocks import ClockManager, ClockState, next_ring, room_clocks
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

CLOCK = {"id": "c1", "name": "Wekker", "time": "07:00", "days": [0, 1, 2, 3, 4, 5, 6], "enabled": True,
         "bundles": ["g1"], "snooze": True, "snoozes": 2, "snooze_minutes": 5, "music": True,
         "media_player": "media_player.k", "media": {"media_content_id": "x"}, "music_repeat": True,
         "covers_open": True, "stop_light": True}


def test_next_ring() -> None:
    now = dt_util.now().replace(hour=8, minute=0)
    assert next_ring({"time": "x"}, now) is None
    assert next_ring({"time": "07:00", "days": [now.weekday()]}, now) > now
    assert next_ring({"time": "09:00", "days": []}, now).hour == 9  # once
    assert next_ring({"time": "07:00", "days": [99]}, now) is not None


def test_steps() -> None:
    assert ClockManager.snoozes({}) == 0 and ClockManager.snoozes({"snooze": True, "snoozes": "x"}) == 3
    assert ClockManager.step_pct(CLOCK, 0) == 33 and ClockManager.step_pct(CLOCK, 9) == 100
    assert ClockManager.step_volume({"snooze": False, "volume_end": 40}, 0) == 0.4
    assert ClockManager.step_volume(CLOCK, 1) > ClockManager.step_volume(CLOCK, 0)
    assert ClockManager.stop_actions({}) == (True, False)
    assert ClockManager._snooze_minutes({"snooze_minutes": 0}) == 9
    assert ClockManager._covers({}, CLOCK) == []
    assert ClockManager.cover_steps({}) == (0, 5)
    assert ClockManager.cover_steps(CLOCK) == (2, 5)
    own = {**CLOCK, "covers_steps": "own", "covers_snoozes": 4, "covers_snooze_minutes": 2}
    assert ClockManager.cover_steps(own) == (4, 2)
    assert ClockManager.cover_steps({**own, "covers_snoozes": "x", "covers_snooze_minutes": 0}) == (3, 9)
    assert ClockManager.cover_pct(own, 1) == 40
    state = ClockState()
    assert not state.active
    state.snoozed_until = dt_util.utcnow()
    assert state.active
    state.cancel()


def _calls(hass: HomeAssistant, domain: str, *services: str) -> dict[str, list[ServiceCall]]:
    out: dict[str, list[ServiceCall]] = {}
    for service in services:
        out[service] = []
        hass.services.async_register(domain, service, out[service].append)
    return out


async def _setup(hass, entry, area, clock=None):
    room = {"area_id": area.id, "lights": [{"entity_id": "light.a"}], "groups": [{"id": "g1", "lights": ["light.a"]}],
            "covers": ["cover.c", "cover.d"], "media_players": ["media_player.k"], "alarm_clocks": [{**CLOCK, **(clock or {})}]}
    await setup_rc(hass, entry, rooms=[room])
    mgr: ClockManager = rc_data(hass)["clocks"]
    light = SimpleNamespace(_dbg=MagicMock(), async_call_lamps=AsyncMock())
    rc_data(hass).setdefault("entities", {})[area.id] = light
    return mgr, f"{area.id}:c1", light


async def test_ring_snooze_stop(hass: HomeAssistant, entry, area) -> None:
    mgr, key, light = await _setup(hass, entry, area)
    media = _calls(hass, "media_player", "volume_set", "play_media", "repeat_set", "media_stop")
    covers = _calls(hass, "cover", "set_cover_position", "open_cover")
    hass.states.async_set("media_player.k", "idle", {"supported_features": 262144, "repeat": "off"})
    hass.states.async_set("cover.c", "closed", {"supported_features": 4})
    hass.states.async_set("cover.d", "closed", {"supported_features": 0})
    assert room_clocks(hass) and mgr.find(key) and mgr.find("x:y") is None
    await mgr._ring(key, 0)
    await hass.async_block_till_done()
    state = mgr.states[key]
    assert state.ringing and media["play_media"] and media["repeat_set"]
    assert covers["set_cover_position"] and covers["open_cover"]
    assert mgr.lamps_ringing(area.id) == {"light.a"}
    light.async_call_lamps.assert_awaited()
    # the player stops by itself: with repeat it plays again
    hass.states.async_set("media_player.k", "playing")
    hass.states.async_set("media_player.k", "idle")
    await hass.async_block_till_done()
    assert state.music_restarted is not None
    hass.states.async_set("media_player.k", "playing")
    await mgr._ring(key, 1)  # the next step: louder, the music plays on
    hass.states.async_set("media_player.k", "idle")
    state.music_on = True
    await mgr._ring(key, 2)  # the music had stopped: again
    await mgr.snooze(key)  # no snoozes left at the last step: stop
    assert not state.ringing
    await mgr.snooze(key)  # not ringing
    await mgr._ring(key, 0)
    await mgr.snooze(key)
    assert state.snoozed_until is not None and media["media_stop"]
    await mgr.stop(key)
    assert not state.active
    await mgr.stop("nope")
    await mgr.snooze("nope")
    await mgr.auto_stop("nope")
    await mgr.auto_stop(key)  # not active


async def test_auto_stop_and_keep_music(hass: HomeAssistant, entry, area) -> None:
    mgr, key, light = await _setup(hass, entry, area, {"stop_music": False})
    _calls(hass, "media_player", "volume_set", "play_media", "repeat_set", "media_stop")
    _calls(hass, "cover", "set_cover_position", "open_cover")
    await mgr._ring(key, 0)
    state = mgr.states[key]
    await mgr.auto_stop(key)
    assert state.lamps_released and state.active  # the music goes on
    light.async_call_lamps.assert_awaited_with("turn_off", ["light.a"])
    mgr._finish(key, state, music_off=True)
    await hass.async_block_till_done()
    assert not state.active


async def test_skips_and_once(hass: HomeAssistant, entry, area) -> None:
    mgr, key, light = await _setup(hass, entry, area, {"once": True, "persons": ["person.a"], "music": False})
    hass.states.async_set("person.a", "not_home")
    await mgr._ring(key, 0)
    assert not mgr.states[key].ringing
    light._dbg.assert_called()
    hass.states.async_set("person.a", "home")
    await mgr._ring(key, 0)
    await hass.async_block_till_done()
    assert mgr.states[key].ringing and mgr.states[key].once_ringing
    assert rc_data(hass)["rooms"][0]["alarm_clocks"][0]["enabled"] is False
    # disabled while going off: not a one-time clock → stops
    rc_data(hass)["rooms"][0]["alarm_clocks"][0]["once"] = False
    mgr.states[key].once_ringing = False
    mgr.sync()
    await hass.async_block_till_done()
    assert not mgr.states[key].active
    await mgr._ring(key, 0)  # disabled: nothing
    with patch("custom_components.roomcontrol.clocks.clock_skip", return_value="vakantie"):
        rc_data(hass)["rooms"][0]["alarm_clocks"][0]["enabled"] = True
        await mgr._ring(key, 0)
    with patch("custom_components.roomcontrol.clocks.smoke_active", return_value=True):
        await mgr._ring(key, 0)
        await mgr._cover_step(key, 0)
    await mgr._ring("nope", 0)
    await mgr._cover_step("nope", 0)
    await mgr.set_enabled(key, True)
    await mgr.set_enabled("nope", True)


async def test_music_errors_and_cover_steps(hass: HomeAssistant, entry, area) -> None:
    mgr, key, _ = await _setup(hass, entry, area)

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("player gone")

    for service in ("volume_set", "play_media", "repeat_set", "media_stop"):
        hass.services.async_register("media_player", service, boom)
    hass.services.async_register("cover", "set_cover_position", boom)
    hass.states.async_set("media_player.k", "idle", {"supported_features": 262144})
    hass.states.async_set("cover.c", "closed", {"supported_features": 4})
    clock = mgr.find(key)[2]
    await mgr._music_start(key, clock)
    await mgr._music_start(key, {**clock, "music": False})
    await mgr._music_start(key, {**clock, "media_player": None, "media": {}})
    await mgr._set_volume(key, clock, 1)
    await mgr._repeat(key, "media_player.k", "all")
    await mgr._repeat(key, "media_player.zzz", "all")
    state = mgr.states[key]
    state.music_on = True
    state.repeat_before = "off"
    await mgr._music_stop(key, clock)
    await mgr._cover_step(key, 0)
    assert mgr._player(key, clock) == "media_player.k"
    assert mgr._player("zzz:q", {"media_player": "media_player.x"}) == "media_player.x"
    assert not mgr._playing(key, clock)
    mgr.shutdown()
