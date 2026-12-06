"""Departure check: what is still on when the last person leaves."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.departure import (
    ACTION_IGNORE,
    ACTION_OFF,
    Departure,
    _item_on,
    _off_on,
    _state,
    build_message,
    can_switch_off,
    departure_items,
)

from .conftest import setup_rc


async def _setup(hass, entry, area, cfg=None):
    room = {"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
            "door_sensors": ["binary_sensor.deur"], "locks": [{"entity_id": "lock.voor"}, "lock.achter"],
            "media_players": ["media_player.tv"],
            "switches": [{"entity_id": "switch.pers", "off_on": []}, {"entity_id": "switch.auto", "off_on": ["nobody_home"]},
                         {"entity_id": "switch.nee", "may_off": False}],
            "power": {"switch:switch.pers": {}}}
    await setup_rc(hass, entry, rooms=[room], settings={
        "persons": ["person.a", "person.b"], "departure": {"on": True, **(cfg or {})},
        "layout": {"links": [{"a": area.id, "b": "x", "kind": "door", "sensor": "binary_sensor.link"}, "bad"]},
        "person_notify": {"person.a": "notify.mobile_a", "person.b": "none"}})
    return rc_data(hass)["departure"]


def _states(hass: HomeAssistant) -> None:
    hass.states.async_set("binary_sensor.deur", "on", {"friendly_name": "Voordeur"})
    hass.states.async_set("binary_sensor.link", "open")
    hass.states.async_set("lock.voor", "unlocked")
    hass.states.async_set("lock.achter", "jammed")
    hass.states.async_set("media_player.tv", "playing")
    hass.states.async_set("switch.pers", "on", {"friendly_name": "Strijkijzer"})
    hass.states.async_set("switch.auto", "on")
    hass.states.async_set("switch.nee", "on")
    hass.states.async_set("sensor.w", "850.4")


def test_helpers() -> None:
    assert _item_on({}, "x") and not _item_on({"items": {"x": False}}, "x")
    assert _off_on({}, "x") and not _off_on({"off": {"x": False}}, "x")


async def test_items_and_messages(hass: HomeAssistant, entry, area) -> None:
    dep = await _setup(hass, entry, area)
    _states(hass)
    rc_data(hass)["device_learning"] = SimpleNamespace(
        sensors={f"{area.id}|switch:switch.pers": "sensor.w"}, names={"k": "Wasmachine"},
        learners={"k": SimpleNamespace(run={"start": dt_util.utcnow().timestamp()}),
                  f"{area.id}|switch:fridge": SimpleNamespace(run=None)})
    hass.states.async_set("climate.ac", "cool")
    with patch("custom_components.roomcontrol.heating.room_devices", return_value=["climate.ac", "climate.off"]):
        hass.states.async_set("climate.off", "off")
        items = departure_items(hass)
    kinds = {i["kind"] for i in items}
    assert kinds == {"openings", "climate", "devices", "switches", "locks", "media"}
    assert not any(i["entity_id"] in ("switch.auto", "switch.nee") for i in items)
    assert next(i for i in items if i["entity_id"] == "switch.pers")["watts"] == 850
    assert _state(hass, "nope") is None
    for lang in ("nl", "en"):
        hass.config.language = lang
        title, message = build_message(hass, items, {})
        assert message.count("·") == len(items) - 1
        assert build_message(hass, items[:1], {})[0] != title
        assert build_message(hass, [], {})[1]
    assert {i["kind"] for i in can_switch_off(items, {"off": {"media": False}})} == {"climate", "switches"}
    only = departure_items(hass, {"items": {k: False for k in ("openings", "climate", "devices", "switches", "locks")}})
    assert [i["kind"] for i in only] == ["media"]
    assert dep.status()["items"] is not None


async def test_leaving_and_reminders(hass: HomeAssistant, entry, area) -> None:
    dep = await _setup(hass, entry, area, {"remind_min": 5, "to": "all", "all_clear": False})
    _states(hass)
    sent: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_a", sent.append)
    hass.states.async_set("person.a", "home")
    hass.states.async_set("person.b", "home")
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    assert dep._timer is None  # b is still home
    hass.states.async_set("person.b", "not_home")
    await hass.async_block_till_done()
    assert dep._timer is not None
    hass.states.async_set("person.a", "not_home", {"x": 1})  # no change of home → not a departure
    dep._check()
    await hass.async_block_till_done()
    assert dep.last_items and dep._remind is not None and sent
    assert sent[0].data["data"]["actions"][0]["action"] == ACTION_OFF
    # the reminder only names what is still open
    dep._reminder()
    # coming home cancels the timers
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    assert dep._remind is None and dep._timer is None
    dep._reminder()  # someone home: nothing
    # nothing to report: no message unless "all clear" is on
    for key in ("binary_sensor.deur", "binary_sensor.link", "lock.voor", "lock.achter", "media_player.tv", "switch.pers"):
        hass.states.async_set(key, "off")
    assert dep.run("person.a")["to"] == []
    rc_data(hass)["settings"]["departure"]["all_clear"] = True
    assert dep.run("person.a", test=True)["items"] == []
    rc_data(hass)["settings"]["departure"]["ha"] = False
    dep._reminder()
    dep._check()


async def test_actions_and_switch_off(hass: HomeAssistant, entry, area) -> None:
    dep = await _setup(hass, entry, area)
    _states(hass)
    off = {k: [] for k in ("switch.turn_off", "media_player.media_stop")}
    for key, calls in off.items():
        hass.services.async_register(*key.split("."), calls.append)

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("no")

    hass.services.async_register("climate", "turn_off", boom)
    hass.states.async_set("climate.ac", "heat")
    with patch("custom_components.roomcontrol.heating.room_devices", return_value=["climate.ac"]):
        done = await dep.switch_off()
    assert "Strijkijzer" in done and off["media_player.media_stop"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": ACTION_IGNORE})
    hass.bus.async_fire("mobile_app_notification_action", {"action": ACTION_OFF})
    hass.bus.async_fire("mobile_app_notification_action", {"action": "other"})
    await hass.async_block_till_done()
    dep.stop()
    dep.stop()
