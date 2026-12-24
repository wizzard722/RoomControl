"""Actions get_alarm_clocks / save_alarm_clock, and pages that don't undo them."""
from __future__ import annotations

from copy import deepcopy
from typing import Any
from unittest.mock import MagicMock

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components import roomcontrol
from custom_components.roomcontrol.const import DOMAIN
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.merge import merge_items

from .conftest import setup_rc

CLOCK = {"id": "c1", "name": "Werk", "time": "07:00", "days": [0, 1], "enabled": True, "bundles": ["g1"],
         "music": True, "media": {"media_content_id": "library://playlist/12"}, "stop_light": True}


def _room(area_id: str, **extra: Any) -> dict[str, Any]:
    return {"area_id": area_id, "lights": [{"entity_id": "light.a"}, {"entity_id": "light.b"}],
            "groups": [{"id": "g1", "lights": ["light.a"]}, {"id": "g2", "name": "Bed", "lights": ["light.b"]}],
            "alarm_clocks": [CLOCK], **extra}


async def _call(hass: HomeAssistant, action: str, **data: Any) -> Any:
    return await hass.services.async_call(DOMAIN, action, data, blocking=True, return_response=True)


async def test_get(hass: HomeAssistant, entry, area) -> None:
    registry = er.async_get(hass)
    for platform, uid in (("sonos", "here"), ("music_assistant", "loose"), ("sonos", "elsewhere")):
        registry.async_get_or_create("media_player", platform, uid, suggested_object_id=uid)
        hass.states.async_set(f"media_player.{uid}", "idle", {"friendly_name": uid.title()})
    registry.async_update_entity("media_player.here", area_id=area.id)
    await setup_rc(hass, entry, rooms=[
        _room(area.id), {"area_id": "bad", "covers": ["cover.c"], "media_players": ["media_player.gone"],
                         "alarm_clocks": [{**CLOCK, "id": "c2"}]}])
    got = await _call(hass, "get_alarm_clocks", area_id=area.id)
    assert got["clocks"] == [CLOCK]
    assert got["defaults"] == {
        "name": "", "time": "07:00", "days": [0, 1, 2, 3, 4], "enabled": True, "bundles": ["g1", "g2"],
        "snooze": False, "snoozes": 3, "snooze_minutes": 5, "music": False, "volume_start": 10, "volume_end": 35,
        "stop_music": True, "stop_light": False}
    assert got["bundles"] == [{"id": "g1", "name": "Lichtbundel 1"}, {"id": "g2", "name": "Bed"}]
    assert got["covers"] is False
    assert got["players"] == [{"entity_id": "media_player.here", "name": "Here"},
                              {"entity_id": "media_player.loose", "name": "Loose"}]
    assert got["media"] == [
        {"media_content_id": "library://playlist/12", "media_content_type": "music", "title": "12"}]
    got = await _call(hass, "get_alarm_clocks", area_id="bad")
    assert got["covers"] is True
    assert got["players"] == [{"entity_id": "media_player.gone", "name": "media_player.gone"}]
    # one player to choose from: a new clock has it already
    registry.async_remove("media_player.loose")
    hass.states.async_remove("media_player.loose")
    got = await _call(hass, "get_alarm_clocks", area_id=area.id)
    assert got["defaults"]["media_player"] == "media_player.here"


async def test_save(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[_room(area.id), {"area_id": "bad"}])
    # change: only the given fields; strings (ESPHome sends those) are converted
    assert await _call(hass, "save_alarm_clock", area_id=area.id, clock_id="c1", time="06:45", days=["4", "0"],
                       snoozes="2", covers_open="true",
                       media={"media_content_id": "x", "title": "X"}) == {"clock_id": "c1"}
    clocks = rc_data(hass)["rooms"][0]["alarm_clocks"]
    assert clocks == [{**CLOCK, "time": "06:45", "days": [0, 4], "snoozes": 2, "covers_open": True,
                       "media": {"media_content_id": "x", "media_content_type": "music", "title": "X"}}]
    # new: from the defaults, and it gets its switch
    new_id = (await _call(hass, "save_alarm_clock", area_id=area.id, time="08:00", bundles=["g2"]))["clock_id"]
    await hass.async_block_till_done()
    new = rc_data(hass)["rooms"][0]["alarm_clocks"][1]
    assert new["id"] == new_id and new["time"] == "08:00" and new["bundles"] == ["g2"] and new["stop_music"] is True
    switches = {s.attributes.get("roomcontrol_clock"): s for s in hass.states.async_all("switch")}
    assert switches[f"{area.id}:{new_id}"].attributes["time"] == "08:00"
    assert switches[f"{area.id}:c1"].attributes["time"] == "06:45"
    stored = await rc_data(hass)["store"].async_load()
    assert [c["id"] for c in stored["rooms"][0]["alarm_clocks"]] == ["c1", new_id]
    # a room without clocks yet
    await _call(hass, "save_alarm_clock", area_id="bad")
    assert len(rc_data(hass)["rooms"][1]["alarm_clocks"]) == 1


async def test_media_list_is_short(hass: HomeAssistant, entry, area) -> None:
    def clock(i: str, **media: str) -> dict[str, Any]:
        return {**CLOCK, "id": i, "media": {"media_content_id": f"library://{i}", **media}}

    await setup_rc(hass, entry, rooms=[
        {"area_id": "bad", "alarm_clocks": [*(clock(f"o{i}") for i in range(20)), clock("own", title="Radio 2")]},
        _room(area.id, alarm_clocks=[clock("own"), {**CLOCK, "media": None}])])
    media = (await _call(hass, "get_alarm_clocks", area_id=area.id))["media"]
    assert len(media) == 12 and [m["title"] for m in media[:2]] == ["Radio 2", "o0"]
    assert len((await _call(hass, "get_alarm_clocks", area_id="bad"))["media"]) == 21  # all of its own


async def test_once_changes_the_switch(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[_room(area.id)])
    await _call(hass, "save_alarm_clock", area_id=area.id, clock_id="c1", once=True)
    await hass.async_block_till_done()
    (switch,) = [s for s in hass.states.async_all("switch") if s.attributes.get("roomcontrol_clock")]
    assert switch.attributes["once"] is True


async def test_save_errors(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[_room(area.id)])
    for data, key in (({"area_id": "zolder"}, "unknown_area"), ({"clock_id": "nope"}, "unknown_clock"),
                      ({"bundles": ["g9"]}, "unknown_bundle")):
        with pytest.raises(ServiceValidationError) as err:
            await _call(hass, "save_alarm_clock", **{"area_id": area.id, **data})
        assert err.value.translation_key == key
    with pytest.raises(ServiceValidationError):
        await _call(hass, "get_alarm_clocks", area_id="zolder")
    for bad in ({"time": "24:00"}, {"time": "7:00"}, {"time": "07:00\n"}, {"days": [7]}, {"snoozes": 11},
                {"snooze_minutes": 0}, {"volume_end": 101}, {"media_player": "light.a"}, {"media": {}}, {"x": 1}):
        with pytest.raises(ServiceValidationError) as err:
            await _call(hass, "save_alarm_clock", area_id=area.id, **bad)
        assert err.value.translation_key == "invalid_clock"
    assert rc_data(hass)["rooms"][0]["alarm_clocks"] == [CLOCK]


async def test_open_page_keeps_panel_change(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[_room(area.id), {"area_id": "bad", "target_lux": 1}])
    page = deepcopy(rc_data(hass)["rooms"])  # as the page loaded it
    connection = MagicMock(subscriptions={})
    roomcontrol.ws_subscribe_config(hass, connection, {"id": 5, "type": f"{DOMAIN}/subscribe_config"})
    assert connection.send_message.call_count == 1  # on (re)connecting
    await _call(hass, "save_alarm_clock", area_id=area.id, clock_id="c1", time="06:00")
    assert connection.send_message.call_count == 2  # the page hears of it
    connection.subscriptions[5]()
    # The page saves another room, from its old copy.
    msg = roomcontrol.ws_set_config._ws_schema({
        "id": 6, "type": f"{DOMAIN}/set_config", "base": page,
        "config": {"rooms": [page[0], {**page[1], "target_lux": 50}]}})
    roomcontrol.ws_set_config(hass, connection, msg)
    await hass.async_block_till_done(wait_background_tasks=True)
    rooms = rc_data(hass)["rooms"]
    assert rooms[0]["alarm_clocks"][0]["time"] == "06:00" and rooms[1]["target_lux"] == 50
    connection.send_result.assert_called_with(6, {"success": True, "rooms": rooms})
    assert connection.send_message.call_count == 2  # unsubscribed


def test_merge() -> None:
    def rooms(*clocks: dict[str, Any], **extra: Any) -> list[dict[str, Any]]:
        return [{"area_id": "a", "alarm_clocks": list(clocks), **extra}]

    c1, c2, c3 = ({"id": i, "time": "07:00", "name": ""} for i in ("c1", "c2", "c3"))
    base = rooms(c1, c2, grace=1, gone=1)
    # the page renames c1 and drops "gone"; elsewhere: c1's time, c2 removed, c3 added, grace
    new = rooms({**c1, "name": "Werk"}, c2, grace=1)
    stored = rooms({**c1, "time": "06:00"}, c3, grace=2, gone=1)
    assert merge_items(base, new, stored, "area_id") == rooms(
        {**c1, "time": "06:00", "name": "Werk"}, c3, grace=2)
    # removed on the page: stays removed; the page's own order is kept
    assert merge_items(base, rooms(c2, grace=1, gone=1), base, "area_id") == rooms(c2, grace=1, gone=1)
    assert merge_items(base, rooms(c2, c1, grace=1, gone=1), base, "area_id") == rooms(c2, c1, grace=1, gone=1)
    # a room added on the page, and one added elsewhere
    assert merge_items([], [{"area_id": "x"}], [{"area_id": "y"}], "area_id") == [{"area_id": "x"}, {"area_id": "y"}]
    # items without an id can't be matched: as before
    assert merge_items([{}], [{"n": 1}], [{"n": 2}], "id") == [{"n": 1}]
