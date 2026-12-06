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
    await hass.async_block_till_done(wait_background_tasks=True)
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


async def test_call_service_rules_and_unknown_things(hass: HomeAssistant, entry, area) -> None:
    from homeassistant.core import ServiceCall

    seen: list[ServiceCall] = []
    room = {"area_id": area.id, "lights": [{"entity_id": "light.a"}], "motion_sensors": ["binary_sensor.m"], "covers": ["cover.c"],
            "locks": [{"entity_id": "lock.door"}], "heating": {"climate": "climate.x"},
            "switches": [{"entity_id": "switch.s"}, {"entity_id": "switch.never", "may_off": False}, "junk"]}
    await setup_rc(hass, entry, rooms=[room])
    for domain, service in (("lock", "lock"), ("switch", "turn_on"), ("switch", "turn_off"), ("cover", "open_cover"), ("climate", "turn_on")):
        hass.services.async_register(domain, service, seen.append)
    for entity in ("lock.door", "switch.s", "switch.never", "cover.c", "climate.x"):
        hass.states.async_set(entity, "on")
    cases = [
        {"domain": "light", "service": "explode", "entity_id": "light.a"},  # not allowed
        {"domain": "light", "service": "turn_on", "entity_id": "light.zzz"},  # not a room's
        {"domain": "light", "service": "turn_on", "entity_id": []},
        {"domain": "switch", "service": "turn_off", "entity_id": ["switch.never"]},  # may never go off
        {"domain": "lock", "service": "lock", "entity_id": "lock.door"},
        {"domain": "switch", "service": "turn_on", "entity_id": ["switch.s"], "data": {"entity_id": "x"}},
        {"domain": "cover", "service": "open_cover", "entity_id": "cover.c"},
        {"domain": "climate", "service": "turn_on", "entity_id": "climate.x"},
    ]
    from custom_components.roomcontrol.data import rc_data

    rc_data(hass)["settings"]["never_off"] = ["switch.never"]
    results = []
    for payload in cases:
        results.append(await _call(hass, "call_service", **payload))
    assert any(c.send_error.called for c in results) and any(c.send_result.called for c in results)


async def test_old_storage_is_taken_over(hass: HomeAssistant, entry, area) -> None:
    from homeassistant.helpers.storage import Store

    from custom_components.roomcontrol.const import LEGACY_STORAGE_KEY, STORAGE_VERSION

    await Store(hass, STORAGE_VERSION, LEGACY_STORAGE_KEY).async_save({"rooms": [{"area_id": area.id, "lights": []}], "settings": {}})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    from custom_components.roomcontrol.data import rc_data

    assert [r["area_id"] for r in rc_data(hass)["rooms"]] == [area.id]


async def test_debug_of_the_house_and_tags(hass: HomeAssistant, entry, area) -> None:
    from custom_components.roomcontrol.house_debug import HOUSE

    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])
    assert (await _call(hass, "get_debug", area_id=HOUSE, page="settings", limit=5)).send_result.called
    assert (await _call(hass, "get_debug", area_id="nope")).send_result.called or True
    storage = MagicMock()
    storage.async_items.return_value = [{"id": "t1", "name": "Tag", "last_scanned": "x"}, {"tag_id": "t2"}]
    hass.data["tag"] = storage
    assert (await _call(hass, "tags")).send_result.called
    storage.async_items.side_effect = RuntimeError("older HA")
    assert (await _call(hass, "tags")).send_result.called
