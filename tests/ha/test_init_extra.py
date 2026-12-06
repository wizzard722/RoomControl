"""Entry migration, unload/reload and the panel commands' less-used branches."""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import MagicMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from custom_components import roomcontrol
from custom_components.roomcontrol.const import DOMAIN

from .conftest import setup_rc


async def _call(hass: HomeAssistant, command: str, **payload: Any) -> MagicMock:
    handler = getattr(roomcontrol, f"ws_{command}")
    msg = handler._ws_schema({"id": 1, "type": f"{DOMAIN}/{command}", **payload})  # noqa: SLF001
    connection = MagicMock()
    result = handler(hass, connection, msg)
    if asyncio.iscoroutine(result):
        await result
    await hass.async_block_till_done()
    return connection


async def test_migrate_old_entries(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": []}])
    old = MockConfigEntry(domain=DOMAIN, title="old", version=1, data={"rooms": [{"area_id": "x_area", "lights": []}]})
    old.add_to_hass(hass)
    assert await roomcontrol.async_migrate_entry(hass, old) is False  # a main entry exists
    await hass.async_block_till_done()
    first = MockConfigEntry(domain=DOMAIN, title="first", version=1, data={"rooms": [{"area_id": "y_area", "lights": []}]})
    entry_main = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_remove(entry_main.entry_id)
    await hass.async_block_till_done()
    first.add_to_hass(hass)
    assert await roomcontrol.async_migrate_entry(hass, first) is True
    assert first.version == 2
    newer = MockConfigEntry(domain=DOMAIN, version=2, data={})
    assert await roomcontrol.async_migrate_entry(hass, newer) is True


async def test_unload_and_reload(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_devices_and_heating_branches(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])
    data = hass.data[DOMAIN] if DOMAIN in hass.data else entry.runtime_data
    profile = {"key": f"{area.id}|switch:switch.x", "name": "x"}
    other = {"key": f"{area.id}|meter:y", "name": "y"}
    learning = roomcontrol._data(hass)["device_learning"]  # noqa: SLF001
    offpay = roomcontrol._data(hass)["offpay"]  # noqa: SLF001
    with patch.object(learning, "profiles", return_value=[dict(profile), dict(other)]), \
         patch.object(offpay, "analysis", return_value={"ok": 1}), patch.object(offpay, "kind", return_value=("heater", True)):
        c = await _call(hass, "devices", area_id=area.id, forget=f"{area.id}|switch:switch.x", trial="start", key=f"{area.id}|switch:switch.x")
        assert c.send_result.called
        await _call(hass, "devices", area_id=area.id, trial="stop", key=f"{area.id}|switch:switch.x")
    with patch.object(learning, "profiles", return_value=[dict(profile)]), patch.object(offpay, "analysis", side_effect=RuntimeError("boom")):
        await _call(hass, "devices", area_id=area.id)
    for payload in ({"schedule_id": "abc"}, {"selector_id": "s1", "area_id": area.id}, {"selector_id": "s1"}, {"selector_entity": "input_number.nope"}):
        await _call(hass, "heating", **payload)
    assert data is not None
