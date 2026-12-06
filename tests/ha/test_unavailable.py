"""entity-unavailable: RoomControl's entities go unavailable with what they follow."""
from __future__ import annotations

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from .conftest import setup_rc


async def test_follow_members(hass: HomeAssistant, entry, area) -> None:
    for entity_id, state in (("light.a", "on"), ("fan.f", "off"), ("cover.c", "closed"), ("lock.l", "locked"), ("lock.m", "locked")):
        hass.states.async_set(entity_id, state)
    rooms = [{
        "area_id": area.id,
        "lights": [{"entity_id": "light.a"}],
        "groups": [{"id": "g1", "name": "", "lights": ["light.a"]}],
        "fans": ["fan.f"],
        "covers": ["cover.c"],
        "locks": [{"entity_id": "lock.l"}, {"entity_id": "lock.m"}],
    }]
    await setup_rc(hass, entry, rooms=rooms)
    followers = (
        "light.roomcontrol_woonkamer_groep_1",
        "fan.roomcontrol_woonkamer_ventilator",
        "cover.roomcontrol_woonkamer_gordijnen",
        "sensor.roomcontrol_woonkamer_gordijnen_status",
        "lock.roomcontrol_woonkamer_lock_l",
        "button.roomcontrol_woonkamer_alles_op_slot",
    )
    for entity_id in followers:
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.state != STATE_UNAVAILABLE, entity_id

    for entity_id in ("light.a", "fan.f", "cover.c", "lock.l", "lock.m"):
        hass.states.async_set(entity_id, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    for entity_id in followers:
        assert hass.states.get(entity_id).state == STATE_UNAVAILABLE, entity_id
    assert hass.states.get("light.roomcontrol_woonkamer").state == STATE_UNAVAILABLE

    hass.states.async_set("light.a", "off")
    await hass.async_block_till_done()
    assert hass.states.get("light.roomcontrol_woonkamer_groep_1").state == "off"
