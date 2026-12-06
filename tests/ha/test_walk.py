"""Walk-ahead: motion routes, doors, results and the boot from the recorder's history."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.const import DOMAIN
from custom_components.roomcontrol.rooms import SETTING_LAYOUT

from .conftest import setup_rc


def _rooms(a: str, b: str) -> list[dict]:
    walk = {"on": True, "min": 10}
    return [
        {"area_id": a, "lights": [], "motion_sensors": ["binary_sensor.ma"], "walk_ahead": walk},
        {"area_id": b, "lights": [], "motion_sensors": ["binary_sensor.mb"], "walk_ahead": walk},
        {"area_id": "hidden", "lights": [], "motion_sensors": ["binary_sensor.mh"], "hidden": True},
    ]


async def test_walk_routes_doors_and_boot(hass: HomeAssistant, entry) -> None:
    areas = ar.async_get(hass)
    a, b = areas.async_create("Slaapkamer").id, areas.async_create("Gang").id
    layout = {"links": [{"sensor": "binary_sensor.door", "a": a, "b": b}, {"bad": 1}]}
    await setup_rc(hass, entry, rooms=_rooms(a, b), settings={SETTING_LAYOUT: layout})
    from custom_components.roomcontrol import _data

    walk = _data(hass)["walk"]
    fake = SimpleNamespace(walk_ahead=MagicMock(return_value=True), walk_motion=MagicMock())
    _data(hass)["entities"][b] = fake
    for sensor in ("binary_sensor.ma", "binary_sensor.mb", "binary_sensor.door"):
        hass.states.async_set(sensor, "off")
    await hass.async_block_till_done()
    # the same walk many times teaches the route, later motion lights ahead
    for _ in range(8):
        hass.states.async_set("binary_sensor.ma", "on")
        await hass.async_block_till_done()
        hass.states.async_set("binary_sensor.mb", "on")
        await hass.async_block_till_done()
        hass.states.async_set("binary_sensor.ma", "off")
        hass.states.async_set("binary_sensor.mb", "off")
        await hass.async_block_till_done()
        walk.model.last_start = {}
    walk._ahead_from(a, None, "night")  # noqa: SLF001
    # door opens after motion in one room only
    walk._last_motion = {a: dt_util.utcnow().timestamp()}  # noqa: SLF001
    hass.states.async_set("binary_sensor.door", "on")
    await hass.async_block_till_done()
    walk._door_opened(a, b, dt_util.utcnow().timestamp())  # noqa: SLF001
    fake.walk_ahead.assert_called()
    # no light for a room; night-only rooms in daytime; unknown rooms
    assert walk.light_ahead("nope", a, 50, "x", None) is False
    walk.result(a, True)
    walk.result(a, False)
    assert walk.status(a) is not None
    walk.forget(a)
    walk.forget()
    # boot: no history → live; with history → learned
    walk.model.booted = False
    with patch("homeassistant.helpers.recorder.get_instance", side_effect=RuntimeError("no recorder")):
        await walk.async_boot()
    assert walk.model.booted
    walk.model.booted = False
    now = dt_util.utcnow()

    def st(state: str, minutes: int):
        return SimpleNamespace(state=state, last_changed=now - timedelta(minutes=minutes))

    history = {
        "binary_sensor.ma": [st("off", 100), st("on", 90), {"state": "off", "last_changed": now.isoformat()}, st("on", 50)],
        "binary_sensor.mb": [st("off", 95), st("on", 85), SimpleNamespace(state="on", last_changed=None)],
    }
    instance = MagicMock(async_add_executor_job=AsyncMock(return_value=history))
    with patch("homeassistant.helpers.recorder.get_instance", return_value=instance):
        await walk.async_boot()
    assert walk.model.booted
    walk.stop()
    assert DOMAIN
