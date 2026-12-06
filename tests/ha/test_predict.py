"""The room predictor, once it is ready: chance now, upcoming, replay, status and forgetting."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.predict import RoomPredictor

from .conftest import setup_rc
from .test_light_scenarios import _fake_lights, _room


async def test_ready_predictor(hass: HomeAssistant, entry, area) -> None:
    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    now = dt_util.utcnow()
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20, "next_rising": (now + timedelta(hours=10)).isoformat(),
                                                       "next_setting": (now + timedelta(hours=4)).isoformat()})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("person.a", "home", {"friendly_name": "Anna"})
    other = _room("zzz_other", motion_sensors=["binary_sensor.m2"])
    other["lights"] = [{"entity_id": "light.o"}]
    other["groups"] = []
    hass.states.async_set("light.o", "off")
    hass.states.async_set("binary_sensor.m2", "off")
    cfg = _room(area.id, persons=["person.a"], predict={"soon": True})
    await setup_rc(hass, entry, rooms=[cfg, other], settings={"persons": ["person.a"]})
    _fake_lights(hass)
    predictor = rc_data(hass)["predict"]
    assert predictor.chance_now(area.id) is None and predictor.upcoming(area.id) == [] and predictor.replay_want(area.id, now) is None
    today = dt_util.as_local(now).date()
    room = predictor.rooms.setdefault(area.id, RoomPredictor())
    room.first = (today - timedelta(days=20)).isoformat()
    room.conf = {(today - timedelta(days=i)).isoformat(): [30, 5, 40, 5] for i in range(1, 10)}
    assert predictor.ready(area.id)
    # teach the quarters of the day: in use in the evening
    for _ in range(40):
        room.day.learn(["slot:wd:20", "person:person.a", "dark"], 1)
        room.day.learn(["slot:wd:8", "person:person.a"], 0)
        room.now.learn(["slot:wd:20", "since:0-5", "lamps"], 1)
    room.now.n = 5000
    light = rc_data(hass)["entities"][area.id]
    for lamps, motion in ((False, False), (True, False), (False, True)):
        hass.states.async_set("light.a", "on" if lamps else "off", {"supported_color_modes": ["color_temp"]})
        hass.states.async_set("binary_sensor.m", "on" if motion else "off")
        await hass.async_block_till_done()
        predictor.chance_now(area.id)
        predictor.upcoming(area.id)
        predictor.replay_want(area.id, now + timedelta(hours=3))
        predictor.status(area.id)
    light._session_start = now - timedelta(minutes=10)  # noqa: SLF001
    learn = rc_data(hass)["learn"]
    sessions = learn.room(area.id).setdefault("sessions", [])
    for i in range(5):
        start = now - timedelta(days=i + 1, hours=1)
        sessions.append([start.isoformat(), (start + timedelta(minutes=30 + 10 * i)).isoformat()])
    sessions.append(["bad", "bad"])
    assert predictor.status(area.id)["remaining_min"] is not None
    # a young room borrows the day model of its linked rooms that know more
    predictor.rooms["zzz_other"] = RoomPredictor()
    predictor.rooms["zzz_other"].first = (today - timedelta(days=10)).isoformat()
    predictor._day_model("zzz_other")  # noqa: SLF001
    room.first = (today - timedelta(days=1)).isoformat()
    predictor._day_model(area.id)  # noqa: SLF001
    for tick in range(20):
        predictor._tick(now + timedelta(minutes=tick))  # noqa: SLF001
    predictor.forget(area.id)
    assert area.id not in predictor.rooms
