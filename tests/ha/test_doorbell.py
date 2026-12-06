"""Doorbell: ring detection, quiet hours, notifications and the away message."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.doorbell import DoorbellManager, in_quiet

from .conftest import setup_rc


def test_in_quiet() -> None:
    assert not in_quiet(None, 10)
    assert not in_quiet({"from": "22:00", "to": "22:00"}, 10)
    assert in_quiet({"from": "22:00", "to": "07:00"}, 23 * 60)
    assert in_quiet({"from": "22:00", "to": "07:00"}, 60)
    assert not in_quiet({"from": "22:00", "to": "07:00"}, 12 * 60)
    assert in_quiet({"from": "01:00", "to": "05:00"}, 120)


async def _manager(hass, entry, area, bell):
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
                                        "media_players": ["media_player.tv"], "doorbell": bell}])
    return rc_data(hass)["doorbells"]


async def test_ring_binary_sensor(hass: HomeAssistant, entry, area) -> None:
    bell = {"entity": "binary_sensor.bel", "camera": "camera.deur", "announce": True}
    mgr = await _manager(hass, entry, area, bell)
    hass.states.async_set("camera.deur", "idle", {"access_token": "abc"})
    hass.states.async_set("media_player.tv", "playing")
    pause = AsyncMock()
    hass.services.async_register("media_player", "media_pause", pause)
    events = []
    hass.bus.async_listen("roomcontrol_doorbell", events.append)
    with patch("custom_components.roomcontrol.doorbell.async_announce", AsyncMock()) as say, \
         patch("custom_components.roomcontrol.doorbell.anyone_home", return_value=True), \
         patch("custom_components.roomcontrol.doorbell.room_occupied", return_value=True), \
         patch("custom_components.roomcontrol.doorbell.presence_allows", return_value=True):
        hass.states.async_set("binary_sensor.bel", "off")
        hass.states.async_set("binary_sensor.bel", "on")
        await hass.async_block_till_done()
        assert events and events[0].data["camera"] == "camera.deur"
        assert say.await_count == 1
        # a second ring within the debounce is ignored
        hass.states.async_set("binary_sensor.bel", "off")
        hass.states.async_set("binary_sensor.bel", "on")
        await hass.async_block_till_done()
        assert len(events) == 1


async def test_ring_event_entity_and_quiet(hass: HomeAssistant, entry, area) -> None:
    now = dt_util.now()
    bell = {"entity": "event.bel", "quiet": {"from": f"{(now.hour - 1) % 24:02d}:00", "to": f"{(now.hour + 1) % 24:02d}:00"}}
    mgr = await _manager(hass, entry, area, bell)
    events = []
    hass.bus.async_listen("roomcontrol_doorbell", events.append)
    hass.states.async_set("event.bel", "unavailable")
    hass.states.async_set("event.bel", "2026-01-01T10:00:00", {"event_type": "ring"})
    await hass.async_block_till_done()
    assert not events  # coming back from unavailable is no ring
    hass.states.async_set("event.bel", "2026-01-01T10:01:00", {"event_type": "ring"})
    await hass.async_block_till_done()
    assert events and events[0].data["quiet"] is True
    hass.states.async_set("event.bel", "2026-01-01T10:02:00", {"event_type": "motion"})
    await hass.async_block_till_done()
    assert len(events) == 1


async def test_away_message(hass: HomeAssistant, entry, area) -> None:
    bell = {"entity": "binary_sensor.bel", "away_message": {"entity": "select.scherm", "value": "Weg"}}
    mgr = await _manager(hass, entry, area, bell)
    hass.states.async_set("select.scherm", "Welkom", {"options": ["Welkom", "Weg"]})
    selected = []

    async def select_option(call):
        selected.append(call.data["option"])
        hass.states.async_set("select.scherm", call.data["option"], {"options": ["Welkom", "Weg"]})

    hass.services.async_register("select", "select_option", select_option)
    with patch("custom_components.roomcontrol.doorbell.household_persons", return_value=["person.a"]), \
         patch("custom_components.roomcontrol.doorbell.anyone_home", return_value=False):
        mgr._on_presence()
        await hass.async_block_till_done()
    assert selected == ["Weg"] and mgr._memory_data() == {"away_shown": True, "saved_message": {"select.scherm": "Welkom"}}
    with patch("custom_components.roomcontrol.doorbell.household_persons", return_value=["person.a"]), \
         patch("custom_components.roomcontrol.doorbell.anyone_home", return_value=True):
        mgr._on_presence()
        await hass.async_block_till_done()
    assert selected == ["Weg", "Welkom"] and mgr._memory_data() is None
    # text entities and a select without the option
    texts = []
    hass.services.async_register("text", "set_value", lambda call: texts.append(call.data["value"]))
    await mgr._async_set_message("text.scherm", "Hoi")
    await mgr._async_set_message("select.scherm", "Onbekend")
    await hass.async_block_till_done()
    assert texts == ["Hoi"]


async def test_memory_restore(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])

    class Mem:
        def __init__(self):
            self.saved = {}

        def get(self, key):
            return {"away_shown": True, "saved_message": {"select.x": "Oud", "bad": 5}}

        def register(self, key, fn):
            return lambda: None

    data = rc_data(hass)
    data["memory"] = Mem()
    mgr = DoorbellManager(hass)
    with patch.object(mgr, "_sync"):
        mgr.start()
    assert mgr._away_shown and mgr._saved_message == {"select.x": "Oud"}
    assert mgr._call
    def boom(call):
        raise RuntimeError("boom")

    hass.services.async_register("x", "y", boom)
    await mgr._call("x", "y", {})
