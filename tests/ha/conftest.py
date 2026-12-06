"""Shared fixtures: RoomControl as a custom integration on a test instance."""
from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar

from custom_components.roomcontrol.const import DOMAIN

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/roomcontrol in every test."""


@pytest.fixture(autouse=True)
def no_frontend(hass: HomeAssistant) -> Generator[None]:
    """The panel and the cards need http/frontend (and the frontend package);
    the backend tests don't: mark them as set up and catch the calls."""
    hass.config.components.update({"http", "frontend", "panel_custom"})
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    with patch("homeassistant.components.panel_custom.async_register_panel", AsyncMock()) as panel:
        yield panel


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="RoomControl", unique_id=DOMAIN, version=2, data={})


@pytest.fixture
def area(hass: HomeAssistant) -> ar.AreaEntry:
    return ar.async_get(hass).async_create("Woonkamer")


async def setup_rc(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    rooms: list[dict[str, Any]] | None = None,
    settings: dict[str, Any] | None = None,
) -> None:
    """Store rooms/settings, then set up RoomControl with its entry."""
    from homeassistant.helpers.storage import Store

    from custom_components.roomcontrol.const import STORAGE_KEY, STORAGE_VERSION

    await Store(hass, STORAGE_VERSION, STORAGE_KEY).async_save({"rooms": rooms or [], "settings": settings or {}})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
