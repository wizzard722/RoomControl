"""Room option "fan_off_min": a fan at 1% counts as off."""
from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er

from custom_components.roomcontrol.const import DOMAIN
from custom_components.roomcontrol.rooms import fan_is_on

from .conftest import setup_rc


@pytest.mark.parametrize(("state", "pct", "off_min", "expected"), [
    ("on", 1, True, False),
    ("on", 2, True, True),
    ("on", 1, False, True),
    ("on", 1, None, True),
    ("on", None, True, True),
    ("off", 40, True, False),
    ("unavailable", None, True, False),
])
def test_fan_is_on(state: str, pct: int | None, off_min: bool | None, expected: bool) -> None:
    assert fan_is_on(State("fan.f", state, {"percentage": pct}), off_min) is expected


@pytest.mark.parametrize("off_min", [True, False])
async def test_room_fan(hass: HomeAssistant, entry: MockConfigEntry, area: ar.AreaEntry, off_min: bool) -> None:
    hass.states.async_set("fan.f", "on", {"percentage": 1})
    await setup_rc(hass, entry, [{"area_id": area.id, "fans": ["fan.f"], "fan_off_min": off_min}])
    fan = er.async_get(hass).async_get_entity_id("fan", DOMAIN, f"{DOMAIN}_{area.id}_fans")
    assert fan is not None

    st = hass.states.get(fan)
    assert st is not None
    assert (st.state, st.attributes["percentage"]) == (("off", 0) if off_min else ("on", 1))

    hass.states.async_set("fan.f", "on", {"percentage": 33})
    await hass.async_block_till_done()
    st = hass.states.get(fan)
    assert st is not None
    assert (st.state, st.attributes["percentage"]) == ("on", 33)

    # Mocked after setup, so they catch the calls of the entity itself.
    entity = hass.data["entity_components"]["fan"].get_entity(fan)
    speed = async_mock_service(hass, "fan", "set_percentage")
    turn_on = async_mock_service(hass, "fan", "turn_on")
    await entity.async_turn_on()
    assert [c.data["percentage"] for c in speed] == ([33] if off_min else [])
    assert len(turn_on) == (0 if off_min else 1)
