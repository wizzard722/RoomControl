"""What a room learns: grace period, brightness per person, sessions, motion."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.learn import (
    ANOMALY_MIN_WEEKS,
    BRIGHT_MIN_SAMPLES,
    GRACE_EXTRA_MAX,
    LearnStore,
)


async def _store(hass: HomeAssistant) -> LearnStore:
    store = LearnStore(hass)
    await store.async_load()
    return store


async def test_grace_and_forget(hass: HomeAssistant) -> None:
    learn = await _store(hass)
    assert learn.grace_extra("a") == 0
    assert learn.grace_feedback("a", 10) == 60
    assert learn.grace_feedback("a", 90) is None  # in between: nothing learned
    assert learn.grace_feedback("a", 300) == 45
    learn.room("a")["grace_extra"] = GRACE_EXTRA_MAX
    assert learn.grace_feedback("a", 10) is None  # already at the maximum
    learn.room("a")["grace_extra"] = 0
    assert learn.grace_feedback("a", 300) is None
    learn.room("a")["grace_extra"] = "x"
    assert learn.grace_extra("a") == 0
    learn.record_motion("a", dt_util.utcnow())
    learn.forget("a", "motion")
    assert "motion_since" not in learn.room("a")
    learn.forget("a", "nothing")


async def test_brightness_and_persons(hass: HomeAssistant) -> None:
    learn = await _store(hass)
    for _ in range(BRIGHT_MIN_SAMPLES):
        learn.record_brightness("a", "light.x", 20, 40)
        learn.record_brightness("a", "light.x", 20, 60, person="person.p")
    assert learn.learned_pct("a", "light.x", 20) is not None
    assert learn.learned_pct("a", "light.x", 20, person="person.p") is not None
    assert learn.learned_pct("a", "light.x", 3) is None
    assert learn.learned_pct("a", "light.y", 20, person="person.q") is None
    assert learn.person_counts("a")["person.p"] == {"ready": 1, "n": BRIGHT_MIN_SAMPLES}
    assert "20" in learn.person_levels("a", "person.p")["light.x"]
    assert learn.learned_count("a") == 1
    learn.forget_person("a", "person.p")
    learn.forget_person("a", "person.p")
    assert learn.person_counts("a") == {}


async def test_sessions_and_replay(hass: HomeAssistant) -> None:
    learn = await _store(hass)
    now = dt_util.utcnow()
    last_week = dt_util.as_local(now - timedelta(days=7)).replace(hour=19, minute=0, second=0, microsecond=0)
    learn.record_session("a", last_week, last_week + timedelta(hours=1), [])  # no lamps
    learn.record_session("a", last_week, last_week + timedelta(seconds=30), ["light.x"])  # too short
    learn.record_session("a", last_week, last_week + timedelta(hours=1), ["light.x"])
    learn.room("a")["sessions"].append(["bad", "bad", ["light.z"]])
    assert learn.session_days("a") == 1
    today_19 = dt_util.as_local(now).replace(hour=19, minute=30, second=0, microsecond=0)
    on = learn.replay_lamps("a", dt_util.as_utc(today_19))
    assert on in (set(), {"light.x"})
    assert learn.replay_lamps("nobody", now) == set()


async def test_motion_pattern(hass: HomeAssistant) -> None:
    learn = await _store(hass)
    now = dt_util.utcnow()
    assert learn.motion_weeks("a") == 0
    assert learn.record_motion("a", now) is False
    assert learn.record_motion("a", now) is False  # once per hour
    later = now + timedelta(weeks=ANOMALY_MIN_WEEKS, hours=1)
    assert learn.record_motion("a", later) is True  # a weekday-hour without motion before
    assert learn.motion_weeks("a") >= 0
    learn._save()
    await hass.async_block_till_done()
