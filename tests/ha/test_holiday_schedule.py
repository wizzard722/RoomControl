"""The "Holiday schedule" switch (Feestdagschema): off = a holiday is an ordinary day for the heating."""
from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service, mock_restore_cache

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send

from custom_components.roomcontrol.const import DOMAIN, SIGNAL_CONFIG_UPDATED
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

SWITCH = "switch.roomcontrol_generiek_feestdagschema"
HOUSE, ROOM = "input_number.house", "input_number.room"


async def _setup(hass: HomeAssistant, entry, area) -> list:
    """A holiday, disarmed: schedule 3 on a holiday, else 1; for the house and a room with its own selector."""
    calls = async_mock_service(hass, "input_number", "set_value")
    for entity in (HOUSE, ROOM):
        hass.states.async_set(entity, "2", {"min": 1, "max": 5})
    hass.states.async_set("alarm_control_panel.a", "disarmed")
    hass.states.async_set("calendar.h", "on")
    rules = {"holiday_on": True, "rules": {"disarmed": 1, "holiday": 3}}
    room = {"area_id": area.id, "lights": [], "heating": {"scope": "room", "selector": ROOM, **rules}}
    await setup_rc(hass, entry, rooms=[room], settings={
        "alarm_entity": "alarm_control_panel.a", "heating": {"selector": HOUSE, "holiday_calendar": "calendar.h", **rules}})
    return calls


def _sent(calls: list) -> dict[str, float]:
    """Selector → value, and start over."""
    out: dict[str, float] = {}
    for call in calls:
        ids = call.data["entity_id"]
        for entity in [ids] if isinstance(ids, str) else ids:
            assert entity not in out, "set twice"
            out[entity] = call.data["value"]
    calls.clear()
    return out


async def test_switch_skips_the_holiday_rule(hass: HomeAssistant, entry, area) -> None:
    calls = await _setup(hass, entry, area)
    assert er.async_get(hass).async_get_entity_id("switch", DOMAIN, "roomcontrol_holiday_schedule") == SWITCH
    assert hass.states.get(SWITCH).state == "on"  # the default: nothing changes
    assert _sent(calls) == {HOUSE: 3, ROOM: 3}

    for service, state, value in (("turn_off", "off", 1), ("turn_on", "on", 3)):
        await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get(SWITCH).state == state
        assert _sent(calls) == {HOUSE: value, ROOM: value}  # at once, not at the next minute
        assert rc_data(hass)["heating_ctl"].situations()["holiday"]  # the panel still says "Today: holiday"


@pytest.mark.parametrize(("before", "value"), [("off", 1), ("on", 3), ("unavailable", 3)])
async def test_kept_after_a_restart(hass: HomeAssistant, entry, area, before: str, value: int) -> None:
    mock_restore_cache(hass, [State(SWITCH, before)])
    calls = await _setup(hass, entry, area)
    assert hass.states.get(SWITCH).state == ("off" if before == "off" else "on")
    assert _sent(calls) == {HOUSE: value, ROOM: value}  # never the holiday schedule first


async def test_nspanels_attribute(hass: HomeAssistant, entry, area) -> None:
    """The panels for the holiday question: all nspanel_easy devices, or those of the chosen group."""
    entities = er.async_get(hass)

    def panel(name: str, platform: str = "nspanel_easy") -> str:
        esphome = MockConfigEntry(domain="esphome", data={"device_name": name})
        esphome.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(config_entry_id=esphome.entry_id, identifiers={("test", name)})
        for key in ("a", "b"):  # more entities: the device counts once
            entities.async_get_or_create("sensor", platform, f"{name}_{key}", device_id=device.id)
        return device.id

    hall, bed = panel("nspanel-hall"), panel("nspanelbed")
    panel("lamp", "esphome")
    entities.async_get_or_create("sensor", "nspanel_easy", "no_device")
    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    loose = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("test", "loose")})
    entities.async_get_or_create("sensor", "nspanel_easy", "loose", device_id=loose.id)  # not an ESPHome device: in no group

    def shown() -> set[str]:
        value = hass.states.get(SWITCH).attributes["nspanels"]
        assert isinstance(value, list) and len(value) == len(set(value))
        return set(value)

    async def choose(**nspanel: Any) -> set[str]:
        rc_data(hass)["settings"] = {"nspanel": {"groups": [{"id": "g1", "panels": ["nspanel_hall", "nspanel_gone"]}], **nspanel}}
        async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
        await hass.async_block_till_done()
        return shown()

    await setup_rc(hass, entry, settings={"nspanel": {"on": True}})
    assert shown() == {hall, bed, loose.id}  # all panels is the default

    kitchen = panel("kitchen")  # a panel added later too
    await hass.async_block_till_done()
    assert shown() == {hall, bed, loose.id, kitchen}
    dr.async_get(hass).async_remove_device(kitchen)
    await hass.async_block_till_done()
    assert shown() == {hall, bed, loose.id}

    assert await choose(on=True, sources={"holiday": "g1"}) == {hall}
    assert await choose(on=True, sources={"holiday": "none"}) == set()  # empty: no panel
    assert await choose(on=True, sources={"holiday": "removed"}) == set()
    assert await choose(on=False) == set()  # no messages on the panels at all
