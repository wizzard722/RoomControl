"""Setup and unload of the config entry."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.roomcontrol.const import DOMAIN

from .conftest import setup_rc


async def test_setup_and_unload(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [{"entity_id": "light.lamp"}]}])
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.async_entity_ids("light")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.data[DOMAIN]["loaded"] is False
