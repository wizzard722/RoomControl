"""Screens: follow the sun on their window, by hand until sunset, wind first, TV question."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

import custom_components.roomcontrol as roomcontrol
from custom_components.roomcontrol import house as H, screens as S
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

SUN = "sun.test"
ZUID = "cover.screen_zuid"
WEST = "cover.screen_west"
LUIFEL = "cover.luifel"


def _sun(hass: HomeAssistant, azimuth: float = 180, elevation: float = 40, state: str = "above_horizon",
         rising: bool = False) -> None:
    now = dt_util.utcnow()
    hass.states.async_set(SUN, state, {"azimuth": azimuth, "elevation": elevation, "rising": rising,
                                       "next_setting": (now + timedelta(hours=4)).isoformat(),
                                       "next_rising": (now + timedelta(hours=14)).isoformat()})


async def _setup(hass: HomeAssistant, entry: Any, area: Any, room_cfg: dict[str, Any] | None = None,
                 general: dict[str, Any] | None = None) -> tuple[S.Screens, list[tuple[str, dict[str, Any], str]]]:
    calls: list[tuple[str, dict[str, Any], str]] = []

    async def cover(call: ServiceCall) -> None:
        calls.append((call.service, dict(call.data), call.context.id))
        entity = call.data["entity_id"]
        entity = entity[0] if isinstance(entity, list) else entity
        st = hass.states.get(entity)
        attrs = dict(st.attributes) if st else {}
        if call.service == "set_cover_position":
            attrs["current_position"] = call.data["position"]
            hass.states.async_set(entity, "closed" if call.data["position"] == 0 else "open", attrs)
        elif call.service in ("open_cover", "close_cover"):
            hass.states.async_set(entity, "open" if call.service == "open_cover" else "closed", attrs)

    hass.states.async_set(ZUID, "open", {"current_position": 100, "supported_features": 15})
    hass.states.async_set(WEST, "open", {"current_position": 100, "supported_features": 15 | 128})
    hass.states.async_set(LUIFEL, "closed", {"supported_features": 3})
    hass.states.async_set("weather.knmi", "sunny", {"cloud_coverage": 10, "wind_speed": 10, "wind_gust_speed": 20,
                                                    "wind_speed_unit": "km/h"})
    hass.states.async_set("climate.roommind_" + area.id, "heat",
                          {"current_temperature": 23.0, "temperature": 21.0, "hvac_action": "idle"})
    _sun(hass)
    room = {"area_id": area.id, "lights": [], "screens": {
        "items": [{"entity_id": ZUID, "kind": "zip", "facing": 180, "down": 85},
                  {"entity_id": WEST, "kind": "venetian", "facing": 270, "tilt": 40},
                  {"entity_id": LUIFEL, "kind": "awning", "facing": 180},
                  {"entity_id": ""}, "bad"],
        **(room_cfg or {})}}
    await setup_rc(hass, entry, rooms=[room], settings={
        "sun_entity": SUN, "persons": ["person.a"], "person_notify": {"person.a": "notify.mobile_a"},
        "screens": {"sources": ["sensor.dood", "weather.knmi"], "down_min": 0, "up_min": 0, **(general or {})}})
    for service in ("set_cover_position", "open_cover", "close_cover", "stop_cover", "set_cover_tilt_position"):
        hass.services.async_register("cover", service, cover)
    scr: S.Screens = rc_data(hass)["screens"]
    return scr, calls


def _pos(calls: list[tuple[str, dict[str, Any], str]], entity: str) -> list[Any]:
    return [(c[0], c[1].get("position", c[1].get("tilt_position"))) for c in calls
            if c[1].get("entity_id") == entity]


def test_helpers() -> None:
    assert S.angle_off(350, 10) == 20 and S.angle_off(180, 180) == 0
    assert S.sun_on_window(180, 200, 30, {}) and not S.sun_on_window(180, 300, 30, {})
    assert not S.sun_on_window(180, 180, 5, {}) and not S.sun_on_window(180, None, 30, {})
    assert S.sun_arc({"sun_from": 100, "sun_to": 400}) == (100, 40) and S.sun_arc({"sun_from": 1}) is None
    assert S.sun_on_window(180, 120, 30, {}, (100, 200)) and not S.sun_on_window(180, 230, 30, {}, (100, 200))
    assert S.sun_on_window(0, 10, 30, {}, (300, 40)) and not S.sun_on_window(0, 10, 5, {}, (300, 40))
    assert S.level_to_position("zip", 85) == 15 and S.level_to_position("awning", 85) == 85
    assert S.position_to_level("zip", 15) == 85 and S.position_to_level("awning", 40) == 40
    assert S._kmh("10", "m/s") == 36 and S._kmh("x", "km/h") is None and S._num(True) is None
    assert S.wind_limit({"wind_kmh": {"zip": 70}}, "zip") == 70 and S.wind_limit({}, "awning") == 30
    assert S.wind_sources({"sources": ["sensor.x", "weather.a"]}) == ["weather.a"]
    assert S.wind_sources({"wind": ["sensor.w"]}) == ["sensor.w"]
    assert S._g({"elev_min": True}, "elev_min") == 12 and S._parse(None) is None
    assert S.screens_cfg({"screens": []}) == {} and S._clamp(150, 1) == 100
    room = {"screens": {"items": [{"entity_id": "cover.a", "side": "front", "facing": 270},
                                  {"entity_id": "cover.b", "side": "left"}, {"entity_id": "cover.c", "side": "right"},
                                  {"entity_id": "cover.d", "side": "back"}, {"entity_id": "cover.e", "facing": 45}]}}
    assert [i["facing"] for i in S.screen_items(room, H.house_front({"front": 90}))] == [90, 180, 0, 270, 45]
    assert [i["facing"] for i in S.screen_items(room, H.house_front({}))] == [270, 180, 180, 180, 45]
    assert H.house_front({"front": True}) is None and H.house_front({"front": 450}) == 90


def test_layout_facing() -> None:
    """A screen on a wall in the layout faces out of that wall, turned by the house."""
    lay = {"rooms": {"r": {"x": 0, "y": 0, "w": 400, "h": 200}},
           "items": {"cover.w": {"rx": 0.0, "ry": 0.5}, "cover.s": {"rx": 0.5, "ry": 0.98},
                     "cover.e": {"rx": 0.97, "ry": 0.4}, "cover.n": {"rx": 0.3, "ry": 0.02}}}
    house = {"rotate": 0}
    assert [S.layout_facing(lay, house, "r", e) for e in ("cover.n", "cover.e", "cover.s", "cover.w")] == [0, 90, 180, 270]
    assert S.layout_facing(lay, {"rotate": 90}, "r", "cover.n") == 90
    # the same outline drawn the other way round gives the same answer
    ccw = {**lay, "rooms": {"r": {"x": 0, "y": 0, "w": 400, "h": 200,
                                  "points": [[0, 0], [0, 200], [400, 200], [400, 0]]}}}
    assert S.layout_facing(ccw, {"rotate": -10}, "r", "cover.e") == 80
    assert S.layout_facing(lay, {}, "r", "cover.n") is None
    assert S.layout_facing(lay, house, "x", "cover.n") is None
    assert S.layout_facing(lay, house, "r", "cover.zz") is None
    assert S.layout_facing(None, house, "r", "cover.n") is None
    assert S.layout_facing({"rooms": {"r": {"x": 0, "y": 0, "w": 0, "h": 0, "points": [[0, 0], [0, 0], [0, 0]]}},
                            "items": {"c": {"rx": 0, "ry": 0}}}, house, "r", "c") is None
    room = {"screens": {"items": [{"entity_id": "cover.w", "facing": 180}, {"entity_id": "cover.e", "side": "own", "facing": 45},
                                  {"entity_id": "cover.s", "side": "front"}, {"entity_id": "cover.n", "side": "layout"}]}}
    faces = {"cover.w": 270.0, "cover.e": 90.0, "cover.s": 180.0, "cover.n": 0.0}
    got = S.screen_items(room, 200.0, faces)
    assert [(i["facing"], i["facing_src"]) for i in got] == [(270, "layout"), (45, "own"), (200, "side"), (0, "layout")]
    assert [i["facing_src"] for i in S.screen_items(room)] == ["own", "own", "own", "own"]


async def test_sources(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.irr", "610", {"unit_of_measurement": "W/m²"})
    hass.states.async_set("sensor.lux", "12000", {"unit_of_measurement": "lx"})
    hass.states.async_set("sensor.text", "hoog")
    hass.states.async_set("weather.owm", "cloudy", {"cloud_coverage": 80})
    hass.states.async_set("weather.cond", "sunny", {})
    hass.states.async_set("weather.odd", "strange", {})
    assert S.sunny(hass, {"sources": ["sensor.text", "sensor.irr"]})["ok"] is True
    assert S.sunny(hass, {"sources": ["sensor.lux"]})["ok"] is False
    assert S.sunny(hass, {"sources": ["weather.owm"]})["kind"] == "cloud"
    assert S.sunny(hass, {"sources": ["weather.odd", "weather.cond"]})["kind"] == "condition"
    assert S.sunny(hass, {})["ok"] is None
    later = dt_util.utcnow() + timedelta(hours=4)
    assert S.sunny(hass, {"sources": ["sensor.irr"]}, later)["ok"] is None  # too old
    hass.states.async_set("sensor.wind", "15", {"unit_of_measurement": "m/s"})
    hass.states.async_set("weather.calm", "sunny", {})
    assert S.wind_now(hass, {"wind": ["weather.calm", "sensor.wind"]})["kmh"] == 54
    assert S.wind_now(hass, {"wind": ["sensor.none"]})["kmh"] is None


async def test_follow_sun_heat_hand_wind_and_night(hass: HomeAssistant, entry: Any, area: Any) -> None:
    scr, calls = await _setup(hass, entry, area, {"night": True})
    assert scr.applied[ZUID] == "up" and scr.applied[LUIFEL] == "up"
    scr.tick()
    await hass.async_block_till_done()
    # south sun, sunny, room above target + 1 °C: south screen down to 85 %, awning out
    assert ("set_cover_position", 15) in _pos(calls, ZUID)
    assert ("open_cover", None) in _pos(calls, LUIFEL)
    assert _pos(calls, WEST) == []  # sun not on the west window
    assert scr.status(area.id)["items"][0]["want"] == "down"
    # a move RoomControl made is not "by hand"
    assert ZUID not in scr.hand
    # by hand: someone raises the south screen → stays up, even with sun
    calls.clear()
    await hass.services.async_call("cover", "open_cover", {"entity_id": ZUID}, blocking=True, context=Context())
    await hass.async_block_till_done()
    assert ZUID in scr.hand
    scr.tick()
    await hass.async_block_till_done()
    assert [c for c in _pos(calls, ZUID) if c[0] != "open_cover"] == []
    assert scr.status(area.id)["items"][0]["reason"] == "hand"
    # wind: gusts over the zip limit → up, even by hand; a screen put down during wind goes up again
    hass.states.async_set(ZUID, "open", {"current_position": 50, "supported_features": 15})
    hass.states.async_set("weather.knmi", "sunny", {"cloud_coverage": 10, "wind_speed": 30,
                                                    "wind_gust_speed": 65, "wind_speed_unit": "km/h"})
    calls.clear()
    scr.tick()
    await hass.async_block_till_done()
    assert ("set_cover_position", 100) in _pos(calls, ZUID)
    assert ("close_cover", None) in _pos(calls, LUIFEL)  # the awning goes in at 30 km/h
    calls.clear()
    scr.tick()
    await hass.async_block_till_done()
    assert _pos(calls, ZUID) == []  # already up / not again within 3 min
    # calm again: the lock stays until calm_min has passed
    hass.states.async_set("weather.knmi", "sunny", {"cloud_coverage": 10, "wind_speed": 5,
                                                    "wind_speed_unit": "km/h"})
    now = dt_util.utcnow()
    assert scr._wind_on("zip", 5, now)
    assert not scr._wind_on("zip", 5, now + timedelta(minutes=21))
    assert scr.status(area.id)["items"][1]["reason"] == "wind"  # the venetian blind: not calm long enough yet
    scr.wind_since.clear()
    # sunset: by hand ends, closed for the night
    scr.hand[ZUID] = (now - timedelta(minutes=1)).isoformat()
    _sun(hass, azimuth=300, elevation=-2, state="below_horizon")
    await hass.async_block_till_done()
    assert ZUID not in scr.hand
    assert ("set_cover_position", 0) in _pos(calls, ZUID)
    assert ("set_cover_tilt_position", 0) in _pos(calls, WEST)
    log = rc_data(hass)["entities"][area.id].debug_log(50)
    reasons = {e["reason"] for e in log}
    assert {"screens_down_heat", "screens_hand", "screens_hand_end", "screens_closed_dark", "screens_up_wind"} <= reasons


async def test_remote_resume_cloud_and_morning(hass: HomeAssistant, entry: Any, area: Any) -> None:
    scr, calls = await _setup(hass, entry, area, {"heat": False, "always": True, "open_at": "time",
                                                  "open_time": "23:59", "night": True})
    # a remote: the screen moves without a service call → by hand
    hass.states.async_set(ZUID, "open", {"current_position": 60, "supported_features": 15})
    await hass.async_block_till_done()
    assert ZUID in scr.hand
    hass.states.async_set(ZUID, "open", {"current_position": 50, "supported_features": 15})
    await hass.async_block_till_done()  # the same move, within the window
    scr.resume(area.id)
    await hass.async_block_till_done()
    assert ZUID not in scr.hand and ("set_cover_position", 15) in _pos(calls, ZUID)
    # clouds: up
    hass.states.async_set("weather.knmi", "cloudy", {"cloud_coverage": 90})
    calls.clear()
    scr.tick()
    await hass.async_block_till_done()
    assert ("set_cover_position", 100) in _pos(calls, ZUID)
    # morning before the opening time: closed; by hand at night lasts until the opening
    _sun(hass, azimuth=100, elevation=5, rising=True)
    calls.clear()
    scr.evaluate(area.id)
    await hass.async_block_till_done()
    assert ("set_cover_position", 0) in _pos(calls, ZUID)
    _sun(hass, state="below_horizon", elevation=-5)
    scr.set_hand(ZUID, "screens_hand")
    assert scr.hand[ZUID] > dt_util.utcnow().isoformat()
    scr.set_hand("cover.unknown", "screens_hand")
    # evening, sun too low and not on the window: no opinion
    _sun(hass, azimuth=300, elevation=5)
    want, reason, _d = scr.wanted(area.id, rc_data(hass)["rooms"][0], S.screen_items(rc_data(hass)["rooms"][0])[0])
    assert (want, reason) == (None, "hand")
    scr.hand.clear()
    want, reason, _d = scr.wanted(area.id, rc_data(hass)["rooms"][0], S.screen_items(rc_data(hass)["rooms"][0])[0])
    assert (want, reason) == (None, "evening")


async def test_tv_question(hass: HomeAssistant, entry: Any, area: Any) -> None:
    sent: list[dict[str, Any]] = []

    async def notify(call: ServiceCall) -> None:
        sent.append({"service": call.service, **call.data})

    hass.services.async_register("notify", "mobile_a", notify)
    hass.services.async_register("notify", "tv", notify)
    hass.states.async_set("person.a", "home")
    hass.states.async_set("media_player.tv", "on")
    scr, calls = await _setup(hass, entry, area, {"heat": False, "tv": "media_player.tv",
                                                  "tv_notify": "notify.tv"})
    _sun(hass, azimuth=180, elevation=20)
    scr.tick()
    await hass.async_block_till_done()
    assert [s["service"] for s in sent] == ["mobile_a", "tv"]
    assert sent[0]["data"]["actions"][0]["action"] == f"{S.ACTION_YES}_{area.id}"
    assert _pos(calls, ZUID) == [] and scr.ask[area.id]["state"] == "asking"
    scr.tick()  # not asked twice
    await hass.async_block_till_done()
    assert len(sent) == 2
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"{S.ACTION_YES}_{area.id}"})
    await hass.async_block_till_done()
    assert ("set_cover_position", 15) in _pos(calls, ZUID)
    # "no": not asked again until sunset
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"{S.ACTION_NO}_{area.id}"})
    await hass.async_block_till_done()
    assert scr.ask[area.id]["state"] == "no"
    # no answer: silent; the TV going off clears it
    scr.ask[area.id] = {"state": "asking", "at": (dt_util.utcnow() - timedelta(minutes=5)).isoformat()}
    assert scr._ask_state(area.id, dt_util.utcnow()) == "silent"
    hass.states.async_set("media_player.tv", "off")
    scr.tick()
    assert area.id not in scr.ask
    scr.ask[area.id] = {"state": "no", "until": (dt_util.utcnow() - timedelta(minutes=1)).isoformat()}
    assert scr._ask_state(area.id, dt_util.utcnow()) is None
    # straight down without asking
    hass.states.async_set("media_player.tv", "playing")
    rc_data(hass)["rooms"][0]["screens"]["tv_ask"] = False
    item = S.screen_items(rc_data(hass)["rooms"][0])[0]
    assert scr.wanted(area.id, rc_data(hass)["rooms"][0], item)[1] == "tv"


def test_tv_sources_config() -> None:
    assert S.tv_players({"tv": "media_player.a"}) == ["media_player.a"]
    assert S.tv_players({"tv": ["media_player.a", "", 3, "media_player.b"]}) == ["media_player.a", "media_player.b"]
    assert S.tv_players({}) == []
    assert S.tv_power({"tv_power": [{"entity": "sensor.tv_w", "w": 45}, {"entity": "sensor.amp_w"},
                                    {"entity": "sensor.x", "w": -1}, {"entity": ""}, "bad", {"w": 3}]}) == [
        ("sensor.tv_w", 45.0), ("sensor.amp_w", S.TV_POWER_W), ("sensor.x", S.TV_POWER_W)]
    assert S.tv_power({"tv_power": None}) == []
    assert S.has_tv({"tv_power": [{"entity": "sensor.tv_w"}]}) and not S.has_tv({"tv": ""})


async def test_tv_several_players_and_power(hass: HomeAssistant, entry: Any, area: Any) -> None:
    hass.states.async_set("media_player.shield", "off")
    hass.states.async_set("media_player.tv", "off")
    hass.states.async_set("sensor.amp_w", "4.5", {"unit_of_measurement": "W"})
    scr, _calls = await _setup(hass, entry, area, {
        "heat": False, "tv_ask": False, "tv": ["media_player.shield", "media_player.tv"],
        "tv_power": [{"entity": "sensor.amp_w", "w": 20}, {"entity": "sensor.gone"}]})
    _sun(hass, azimuth=180, elevation=20)
    room = rc_data(hass)["rooms"][0]
    item = S.screen_items(room)[0]
    assert scr.wanted(area.id, room, item)[1] != "tv"
    hass.states.async_set("sensor.amp_w", "85")  # the amplifier is on
    assert scr.wanted(area.id, room, item)[:2] == ("down", "tv")
    hass.states.async_set("sensor.amp_w", "unavailable")
    hass.states.async_set("media_player.tv", "playing")  # the second player
    assert scr.wanted(area.id, room, item)[:2] == ("down", "tv")
    tv = scr.status(area.id)["tv"]
    assert tv["on"] is True and tv["entity"] == "media_player.shield"
    assert [(s["entity"], s["kind"], s["on"]) for s in tv["sources"]] == [
        ("media_player.shield", "player", False), ("media_player.tv", "player", True),
        ("sensor.amp_w", "power", False), ("sensor.gone", "power", False)]
    assert tv["sources"][2]["w"] == 20.0 and tv["sources"][2]["value"] is None


async def test_heat_rules_ws_store_and_unload(hass: HomeAssistant, entry: Any, area: Any) -> None:
    scr, calls = await _setup(hass, entry, area, {"temp_sensor": "sensor.t"})
    room = rc_data(hass)["rooms"][0]
    hass.states.async_set("climate.roommind_" + area.id, "heat",
                          {"current_temperature": 20.0, "temperature": 21.0, "hvac_action": "heating"})
    heat = scr.heat(room)
    assert heat["heating"] and not heat["too_warm"]
    item = S.screen_items(room)[0]
    assert scr.wanted(area.id, room, item)[1] == "free_heat"
    # warming fast while at the target
    hass.states.async_set("climate.roommind_" + area.id, "heat",
                          {"current_temperature": 21.0, "temperature": 21.0, "hvac_action": "idle"})
    now = dt_util.utcnow()
    scr._temps[area.id] = __import__("collections").deque([(now - timedelta(minutes=40), 20.3)])
    assert scr.heat(room, now)["too_warm"]
    # no thermostat: the room's own sensor and the general maximum
    hass.states.async_set("climate.roommind_" + area.id, "unavailable")
    hass.states.async_set("sensor.t", "25")
    heat = scr.heat(room)
    assert heat["source"] == "sensor.t" and heat["limit"] == 24 and heat["too_warm"]
    room["heating"] = {"climate": "climate.own"}
    assert S.room_climate(hass, room) == "climate.own"
    # auto off
    room["screens"]["auto"] = False
    assert scr.wanted(area.id, room, item)[1] == "off"
    room["screens"]["auto"] = True
    # panel: Up / Down / Stop by hand, resume, answer, errors
    connection = MagicMock()
    connection.context.return_value = Context()
    for command in ("down", "stop", "up"):
        roomcontrol.ws_screens(hass, connection, {"id": 1, "type": "roomcontrol/screens", "area_id": area.id,
                                                  "entity_id": ZUID, "command": command})
        await hass.async_block_till_done()
    assert [c[0] for c in calls[-3:]] == ["set_cover_position", "stop_cover", "open_cover"]
    assert ZUID in scr.hand
    roomcontrol.ws_screens(hass, connection, {"id": 2, "type": "roomcontrol/screens", "area_id": area.id,
                                              "entity_id": LUIFEL, "command": "down"})
    await hass.async_block_till_done()
    assert calls[-1][0] == "open_cover"
    # a level from the home page: a position where the screen has one, else up / down
    roomcontrol.ws_screens(hass, connection, {"id": 2, "type": "roomcontrol/screens", "area_id": area.id,
                                              "entity_id": ZUID, "command": "level", "level": 60})
    await hass.async_block_till_done()
    assert calls[-1][:2] == ("set_cover_position", {"entity_id": ZUID, "position": 40})
    roomcontrol.ws_screens(hass, connection, {"id": 2, "type": "roomcontrol/screens", "area_id": area.id,
                                              "entity_id": LUIFEL, "command": "level", "level": 70})
    await hass.async_block_till_done()
    assert calls[-1][0] == "open_cover"
    roomcontrol.ws_screens(hass, connection, {"id": 2, "type": "roomcontrol/screens", "area_id": area.id,
                                              "entity_id": LUIFEL, "command": "level", "level": 10})
    await hass.async_block_till_done()
    assert calls[-1][0] == "close_cover"
    roomcontrol.ws_screens(hass, connection, {"id": 3, "type": "roomcontrol/screens", "area_id": area.id,
                                              "resume": True, "answer": "no"})
    await hass.async_block_till_done()
    result = connection.send_result.call_args[0][1]
    assert len(result["items"]) == 3 and result["ask"]["state"] == "no" and result["sunny"]["ok"] is True
    roomcontrol.ws_screens(hass, connection, {"id": 4, "type": "roomcontrol/screens", "area_id": "x",
                                              "entity_id": ZUID, "command": "up"})
    await hass.async_block_till_done()
    assert connection.send_error.called
    # windows of the sun on a window: with a location there is a stretch for the south
    hass.config.latitude, hass.config.longitude = 52.1, 5.1
    assert S.sun_windows(hass, 180, {})
    assert S.sun_windows(hass, 180, {}, arc=(0, 1)) == []
    # stored and read back
    scr.hand[ZUID] = "2099-01-01T00:00:00+00:00"
    scr._save()
    await hass.async_block_till_done()
    again = S.Screens(hass)
    await scr._store.async_save({"hand": scr.hand, "applied": scr.applied, "ask": scr.ask})
    await again.async_load()
    assert again.hand[ZUID].startswith("2099")
    assert again._from_state(LUIFEL, "awning") in ("up", "down") and again._from_state("cover.none", "zip") is None
    rc_data(hass).pop("screens")
    roomcontrol.ws_screens(hass, connection, {"id": 5, "type": "roomcontrol/screens", "area_id": area.id})
    await hass.async_block_till_done()
    assert connection.send_result.call_args[0][1] == {}
    rc_data(hass)["screens"] = scr
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert scr._track is None


async def test_layout_faces_in_status(hass: HomeAssistant, entry: Any, area: Any) -> None:
    """The west screen placed on the south wall in the layout faces south."""
    scr, _calls = await _setup(hass, entry, area)
    rc_data(hass)["settings"]["house"] = {"rotate": 0, "front": 180, "outline": [[0, 0], [5, 0], [5, 5]]}
    rc_data(hass)["settings"]["layout"] = {"rooms": {area.id: {"x": 0, "y": 0, "w": 400, "h": 200}},
                                           "items": {WEST: {"rx": 0.5, "ry": 1.0}}}
    assert S.room_faces(hass, area.id, rc_data(hass)["rooms"][0]) == {WEST: 180.0}
    items = scr.status(area.id)["items"]
    assert (items[1]["facing"], items[1]["facing_src"]) == (180.0, "layout")
    assert items[0]["facing_src"] == "own"
    assert WEST in S.all_screens(hass)


async def test_dark_up_by_default_and_check(hass: HomeAssistant, entry: Any, area: Any) -> None:
    """Without "night" the screens go up when dark; the check puts a screen back where it belongs."""
    scr, calls = await _setup(hass, entry, area)
    scr.tick()
    await hass.async_block_till_done()
    assert ("set_cover_position", 15) in _pos(calls, ZUID)
    now = dt_util.utcnow()
    # the command got lost: the screen went offline and came back up
    hass.states.async_set(ZUID, "unavailable", {})
    await hass.async_block_till_done()
    hass.states.async_set(ZUID, "open", {"current_position": 100, "supported_features": 15})
    await hass.async_block_till_done()
    assert ZUID not in scr.hand
    calls.clear()
    scr.evaluate(area.id, now=now + timedelta(minutes=1))  # too soon after the command
    await hass.async_block_till_done()
    assert _pos(calls, ZUID) == []
    scr.evaluate(area.id, now=now + timedelta(minutes=10))
    await hass.async_block_till_done()
    assert ("set_cover_position", 15) in _pos(calls, ZUID)
    assert "screens_fix_down" in {e["reason"] for e in rc_data(hass)["entities"][area.id].debug_log(50)}
    # checked again within 5 minutes: nothing
    hass.states.async_set(ZUID, "opening", {"current_position": 100, "supported_features": 15})
    calls.clear()
    scr.evaluate(area.id, now=now + timedelta(minutes=12))
    scr.evaluate(area.id, now=now + timedelta(minutes=20))  # moving: never
    await hass.async_block_till_done()
    assert _pos(calls, ZUID) == []
    # at most CHECK_MAX fixes an hour
    hass.states.async_set(ZUID, "open", {"current_position": 100, "supported_features": 15})
    scr._fixes[ZUID] = S.deque([now + timedelta(minutes=29)] * S.CHECK_MAX)
    scr.evaluate(area.id, now=now + timedelta(minutes=30))
    await hass.async_block_till_done()
    assert _pos(calls, ZUID) == []
    # dark: up (not closed)
    calls.clear()
    _sun(hass, azimuth=300, elevation=-2, state="below_horizon")
    await hass.async_block_till_done()
    assert ("set_cover_position", 100) in _pos(calls, ZUID)
    assert scr.status(area.id)["items"][0]["reason"] == "dark"
