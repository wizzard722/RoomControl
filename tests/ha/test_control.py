"""Full control: what RoomControl wants is put back when something else changes it."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.control import (
    _matches,
    _restore_call,
    _wanted,
    rc_call,
    record,
)
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


def _calls(hass: HomeAssistant, domain: str, *services: str) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    for service in services:
        hass.services.async_register(domain, service, calls.append)
    return calls


async def _setup(hass, entry, area, reverse=False):
    room = {"area_id": area.id, "lights": [{"entity_id": "light.a"}, "light.b"], "covers": ["cover.c"], "full_control": True}
    if reverse:
        room["covers_inverted"] = ["cover.c"]
    await setup_rc(hass, entry, rooms=[room])
    return rc_data(hass)["full_control"]


async def test_record_and_restore_calls(hass: HomeAssistant) -> None:
    for service, data in (("turn_on", {"entity_id": "light.a", "brightness_pct": 50}), ("turn_off", {"entity_id": ["light.a"]})):
        record(hass, "light", service, data)
    record(hass, "light", "turn_on", {"entity_id": "light.a"})
    record(hass, "light", "turn_on", {"entity_id": "light.a", "brightness": 100})
    record(hass, "light", "turn_on", {"entity_id": "light.a", "rgb_color": [1, 2, 3]})
    assert _wanted(hass)["light.a"]["brightness"] == 100
    record(hass, "cover", "open_cover", {"entity_id": "cover.c"})
    assert _wanted(hass)["cover.c"]["cover"] == "open"
    record(hass, "cover", "close_cover", {"entity_id": "cover.c"})
    record(hass, "cover", "set_cover_position", {"entity_id": "cover.c", "position": 40})
    record(hass, "cover", "stop_cover", {"entity_id": "cover.c"})
    assert _wanted(hass)["cover.c"]["free"]
    assert _restore_call("light.a", {"on": False})[1] == "turn_off"
    assert _restore_call("light.a", {"on": True, "brightness": 80})[2]["brightness"] == 80
    assert _restore_call("cover.c", {"position": 30})[1] == "set_cover_position"
    assert _restore_call("cover.c", {"cover": "open"})[1] == "open_cover"
    assert _restore_call("cover.c", {"cover": "closed"})[1] == "close_cover"
    assert _restore_call("cover.c", {"free": True}) is None


async def test_matches(hass: HomeAssistant) -> None:
    hass.states.async_set("light.a", "on", {"brightness": 100})
    st = hass.states.get("light.a")
    assert _matches(hass, st, {"on": True, "brightness": 102})
    assert not _matches(hass, st, {"on": True, "brightness": 200})
    assert not _matches(hass, st, {"on": False})
    assert _matches(hass, st, {"on": True})
    hass.states.async_set("cover.c", "open", {"current_position": 50})
    cov = hass.states.get("cover.c")
    assert _matches(hass, cov, {"position": 52})
    assert not _matches(hass, cov, {"position": 90})
    assert _matches(hass, cov, {"cover": "open"})
    assert not _matches(hass, cov, {"cover": "closed"})
    assert _matches(hass, cov, {"free": True})
    hass.states.async_set("cover.d", "closed")
    assert _matches(hass, hass.states.get("cover.d"), {"position": 50})
    assert _matches(hass, hass.states.get("cover.d"), {"cover": "closed"})


async def test_light_put_back(hass: HomeAssistant, entry, area) -> None:
    ctl = await _setup(hass, entry, area)
    on = _calls(hass, "light", "turn_on", "turn_off")
    hass.states.async_set("light.a", "unavailable")
    hass.states.async_set("light.a", "on", {"brightness": 100})  # the first known state is kept
    await hass.async_block_till_done()
    assert _wanted(hass)["light.a"]["on"] is True
    hass.states.async_set("light.a", "off")  # changed from outside
    await hass.async_block_till_done()
    assert on and on[-1].service == "turn_on"
    assert ctl._memory_data()["light.a"]["on"] is True
    # RoomControl itself turns it off: after its own command the state matches
    await rc_call(hass, "light", "turn_off", {"entity_id": "light.a"})
    hass.states.async_set("light.b", "on")
    hass.states.async_set("light.b", "off")  # no wanted state yet: taken from the old state
    await hass.async_block_till_done()
    # a light that keeps changing is left alone after a few reverts
    for i in range(8):
        hass.states.async_set("light.a", "on" if i % 2 else "off")
        await hass.async_block_till_done()
    # unknown state is ignored; manual control forgets
    hass.states.async_set("light.a", "unknown")
    rc_data(hass).setdefault("entities", {})[area.id] = type("E", (), {"_manual": True})()
    hass.states.async_set("light.a", "off")
    await hass.async_block_till_done()
    assert "light.a" not in _wanted(hass)


async def test_cover_free_and_recheck(hass: HomeAssistant, entry, area) -> None:
    ctl = await _setup(hass, entry, area, reverse=True)
    opened = _calls(hass, "cover", "open_cover", "close_cover", "set_cover_position")
    hass.states.async_set("cover.c", "closed")
    # a reversed curtain gets the opposite command
    await rc_call(hass, "cover", "open_cover", {"entity_id": ["cover.c", "cover.other"]})
    assert {c.service for c in opened} == {"open_cover", "close_cover"}
    await rc_call(hass, "cover", "open_cover", {"entity_id": "cover.c"}, invert=False)
    # a toggle/stop: free; within the grace period nothing is done
    record(hass, "cover", "stop_cover", {"entity_id": "cover.c"})
    hass.states.async_set("cover.c", "open", {"current_position": 20})
    await hass.async_block_till_done()
    # wanted position, state still moving: a recheck is planned
    record(hass, "cover", "set_cover_position", {"entity_id": "cover.c", "position": 80})
    hass.states.async_set("cover.c", "open", {"current_position": 10})
    await hass.async_block_till_done()
    assert "cover.c" in ctl._rechecks
    cb = ctl._recheck_cb("cover.c")
    ctl._rechecks.pop("cover.c")()
    ctl._rechecks["cover.c"] = lambda: None
    later = dt_util.utcnow() + timedelta(minutes=5)
    with patch("custom_components.roomcontrol.control.dt_util.utcnow", return_value=later):
        cb(None)
    # leaving full control forgets the entity
    rooms = rc_data(hass)["rooms"]
    rooms[0]["full_control"] = False
    ctl._sync()
    assert "cover.c" not in ctl._room_of
    ctl.stop()
    # restoring from memory
    class Mem:
        def get(self, key):
            return {"light.a": {"on": True, "at": "2026-01-01T10:00:00+00:00"}, "x": 5}

        def register(self, key, fn):
            return lambda: None

    rc_data(hass)["memory"] = Mem()
    _wanted(hass).clear()
    ctl.start()
    assert "light.a" in _wanted(hass)
    ctl.stop()
