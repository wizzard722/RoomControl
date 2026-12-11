"""Schemer slot: lamps already on keep their brightness; the ramp only raises
them, and a brightness set by hand stays for the rest of schemer."""
from __future__ import annotations

from unittest.mock import patch

from homeassistant.core import HomeAssistant

from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc
from .test_light_scenarios import ALL_DAYS, _fake_lights, _room


async def test_dusk_slot_keeps_lamps_that_are_on(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("light.a", "on", {"brightness": 128, "supported_color_modes": ["brightness"]})  # 50%
    hass.states.async_set("light.b", "off", {"supported_color_modes": ["brightness"]})
    hass.states.async_set("light.c", "off", {"supported_color_modes": ["brightness"]})
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20})
    cfg = _room(area.id, lux_sensor=None, follow_daylight=False)
    cfg["groups"][0]["slots"] = [{"days": ALL_DAYS, "start": {"type": "dusk"}, "end": {"type": "sunrise"}}]
    await setup_rc(hass, entry, rooms=[cfg], settings={"persons": ["person.a"]})
    calls = _fake_lights(hass)
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    room = rc_data(hass)["entities"][area.id]
    lamps = ["light.a", "light.b"]
    with patch.object(room, "_phase", return_value="dusk"), patch.object(room, "_dusk_bundle", return_value=True), \
         patch.object(room, "_normal_pct", return_value=80), patch.object(room, "_lux_lamps_now", return_value=[]), \
         patch.object(room, "_evening_lamps", return_value=lamps):
        with patch.object(room, "_dusk_progress", return_value=0.0):
            # schemer starts: the lamp that is on keeps 50%, the lamp that was off starts at 1%
            assert room._phase_levels(lamps) == {"light.a": 50, "light.b": 1}  # noqa: SLF001
            # "Herstel" still goes back to the ramp
            assert room._phase_levels(lamps, keep_on=False)["light.a"] == 1  # noqa: SLF001
            calls.clear()
            room._dusk_ramp()  # noqa: SLF001
            await hass.async_block_till_done()
            assert not [c for c in calls if "light.a" in c.data["entity_id"]]  # not dimmed
        with patch.object(room, "_dusk_progress", return_value=0.75):
            # the ramp passes 50%: up to 60%
            room._dusk_ramp()  # noqa: SLF001
            await hass.async_block_till_done()
            assert hass.states.get("light.a").attributes["brightness"] == round(60 * 255 / 100)
            # set by hand during schemer: the ramp leaves it alone, also after the hand period
            room._mark_dusk_hand(["light.a"])  # noqa: SLF001
            room._hand_set.discard("light.a")  # noqa: SLF001
        with patch.object(room, "_dusk_progress", return_value=1.0):
            calls.clear()
            room._dusk_ramp()  # noqa: SLF001
            await hass.async_block_till_done()
            assert not [c for c in calls if "light.a" in c.data["entity_id"]]
    # schemer over: the next schemer ramps again
    with patch.object(room, "_phase", return_value="dark"):
        room._dusk_ramp()  # noqa: SLF001
    assert not room._dusk_hand  # noqa: SLF001
    assert room._on_pct("light.c") is None  # noqa: SLF001
