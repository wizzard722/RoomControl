"""The "Holiday schedule" switch (Feestdagschema): off = a holiday is an ordinary day for the heating."""
from __future__ import annotations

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
    """The panels for the holiday messages: every nspanel_easy device, but not the ones switched off in Settings."""
    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    entities = er.async_get(hass)

    def panel(name: str, platform: str = "nspanel_easy") -> str:
        device = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("test", name)})
        for key in ("a", "b"):  # more entities: the device counts once
            entities.async_get_or_create("sensor", platform, f"{name}_{key}", device_id=device.id)
        return device.id

    hall, bed = panel("hall"), panel("bed")
    panel("lamp", "esphome")
    entities.async_get_or_create("sensor", "nspanel_easy", "no_device")
    await setup_rc(hass, entry, settings={"nspanel": {"holiday_off": [bed]}})

    def shown() -> set[str]:
        value = hass.states.get(SWITCH).attributes["nspanels"]
        assert isinstance(value, list) and len(value) == len(set(value))
        return set(value)

    assert shown() == {hall}

    kitchen = panel("kitchen")  # a panel added later is on
    await hass.async_block_till_done()
    assert shown() == {hall, kitchen}

    dr.async_get(hass).async_remove_device(kitchen)
    await hass.async_block_till_done()
    assert shown() == {hall}

    rc_data(hass)["settings"] = {"nspanel": {"holiday_off": [hall, bed]}}
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
    assert shown() == set()  # empty: no panel

    rc_data(hass)["settings"] = {}
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
    assert shown() == {hall, bed}
