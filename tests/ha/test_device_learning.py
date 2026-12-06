"""A device's power curve: runs, programs, use per quarter, history replay."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import device_learning as dl
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


def _run(learner: dl.Learner, start: float, minutes: int, watts: float) -> dict | None:
    done = None
    t = start
    learner.feed(t - 60, 2.0)
    for _ in range(minutes):
        t += 60
        learner.feed(t, watts)
    for _ in range(14):
        t += 60
        done = learner.feed(t, 2.0) or done
    return done


def test_learner_runs_and_programs() -> None:
    learner = dl.Learner()
    start = dt_util.utcnow().timestamp() - 5 * 86400
    first = _run(learner, start, 40, 1500)
    second = _run(learner, start + 7200, 41, 1520)  # the same program again
    third = _run(learner, start + 14400, 15, 400)  # another one
    assert first and second and third
    assert len({c["prog"] for c in learner.data["cycles"]}) == 2
    assert _run(learner, start + 20000, 1, 500) is None  # too short
    learner.feed(start + 99999, None)  # sensor gone
    learner.feed(start + 100000, 3.0)
    learner.feed(start + 100100, 3000.0)
    learner.feed(start + 100100, 3000.0)  # same reading again
    learner.feed(start + 200000, 3000.0)  # a gap too long to count
    learner.prune()
    assert learner.threshold() > 0


async def test_device_learning_follows_sensors(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("sensor.pw", "2", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.wash", "on")
    room = {"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
            "switches": [{"entity_id": "switch.wash", "power_sensor": "sensor.pw"}]}
    hass.states.async_set("binary_sensor.m", "off")
    await setup_rc(hass, entry, rooms=[room], settings={"energy": {"enabled": True}})
    learning = rc_data(hass)["device_learning"]
    key = f"{area.id}|switch:switch.wash"
    learning.sensors = {key: "sensor.pw"}
    learning.names = {key: "Wasmachine"}
    learning.learners[key] = dl.Learner({"sensor": "sensor.pw", "boot": True})
    done: list = []
    learning.on_done = lambda k, run: done.append((k, run))
    t0 = dt_util.utcnow()
    for minute, watts in [(0, "2"), (1, "1500"), (30, "1500"), (31, "2"), (50, "2")]:
        state = State("sensor.pw", watts, {"unit_of_measurement": "kW" if minute == 30 else "W"}, last_updated=t0 + timedelta(minutes=minute))
        event = SimpleNamespace(data={"entity_id": "sensor.pw", "new_state": state, "old_state": None})
        learning._on_change(event)  # noqa: SLF001
    learning._on_change(SimpleNamespace(data={"entity_id": "sensor.pw", "new_state": None, "old_state": None}))  # noqa: SLF001
    learning._on_change(SimpleNamespace(data={"entity_id": "sensor.other", "new_state": None, "old_state": None}))  # noqa: SLF001
    learning._tick()  # noqa: SLF001
    assert learning.profile(key) is not None and learning.profile("nope") is None
    assert learning.profiles(area.id)
    learning.forget(key)
    learning.forget("nope")
    # a sensor that is not a number
    hass.states.async_set("sensor.pw", "unavailable")
    learning._tick()  # noqa: SLF001
    # the history replay: with rows, and without a recorder
    now = dt_util.utcnow()
    rows = {"sensor.pw": [SimpleNamespace(state=str(w), attributes={}, last_updated=now - timedelta(hours=5, minutes=-m))
                          for m, w in ((0, 2), (5, 1500), (50, 1500), (55, 2), (120, 2))]}
    instance = MagicMock(async_add_executor_job=AsyncMock(return_value=rows))
    learning.learners[key] = dl.Learner({"sensor": "sensor.pw"})
    with patch("homeassistant.helpers.recorder.get_instance", return_value=instance):
        await learning._async_boot(key, "sensor.pw")  # noqa: SLF001
    learning.learners[key] = dl.Learner({"sensor": "sensor.pw"})
    with patch("homeassistant.helpers.recorder.get_instance", side_effect=RuntimeError("none")):
        await learning._async_boot(key, "sensor.pw")  # noqa: SLF001
    learning._sync()  # noqa: SLF001
    learning.shutdown()
    assert dl._watts(None) is None and dl._watts(State("sensor.x", "abc")) is None
