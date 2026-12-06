"""Small pure helpers: their edge cases."""
from __future__ import annotations

from datetime import timedelta

import pytest

from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import need
from custom_components.roomcontrol.control import _from_state
from custom_components.roomcontrol.rooms import combine_lux


@pytest.mark.parametrize(("mode", "want"), [("min", 1), ("max", 9), ("sum", 15), ("median", 5), (None, 5), ("average", 5)])
def test_combine_lux(mode, want) -> None:
    assert combine_lux([1, 5, 9], mode) == want
    assert combine_lux([], mode) is None
    assert combine_lux([2, 4, 6, 8], "median") == 5


def test_need_helpers() -> None:
    now = dt_util.utcnow()
    assert need.parse_hm("07:30") == 30 and need.parse_hm("7") is None and need.parse_hm("a:b") is None and need.parse_hm("25:00") is None
    assert need.parse_hm(5) is None
    assert need.accepted_week("x") is None and need.accepted_week([None] * 7) is None
    week = need.accepted_week(["07:00", None, "08:00", "bad", "09:00", None, None])
    assert week and need.next_set(week, now) is not None
    assert need.next_set([{"q": None, "learned": False}] * 7, now) is None
    assert need.next_need([], now)[1] is False
    learned = [{"q": 28, "learned": True}] * 7
    at, flag = need.next_need(learned, now)
    assert flag and at > now
    assert need._iso("2026-01-01") and not need._iso("zzz") and not need._iso(None)  # type: ignore[arg-type]
    blocks = [["bad"], (dt_util.utcnow().isoformat(), (dt_util.utcnow() + timedelta(minutes=40)).isoformat()), ["x", "y"], "junk"]
    assert need._own(blocks)
    use = {"2026-01-01": {"x": [3, 200, "a", 5]}, "bad": {"x": [3]}, "2026-01-02": {}, "2026-01-03": None}
    assert need.first_uses(use, "x", blocks, ["2026-01-05", "zzz"]) is not None


def test_from_state(hass: HomeAssistant) -> None:
    assert _from_state(hass, State("light.a", "on", {"brightness": 5}))["on"] is True
    assert _from_state(hass, State("cover.a", "open", {"current_position": 30}))["position"] == 30
    assert _from_state(hass, State("cover.b", "closed", {}))["cover"] == "closed"
    assert _from_state(hass, State("cover.b", "opening", {}))["cover"] == "open"
