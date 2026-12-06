"""Service actions: bad input raises a translated ServiceValidationError."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.roomcontrol.const import DOMAIN

from .conftest import setup_rc


async def test_announce_errors(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id}])
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "announce", {"message": "  "}, blocking=True)
    assert err.value.translation_key == "empty_message"
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "announce", {"message": "Hoi", "areas": "zolder"}, blocking=True)
    assert err.value.translation_key == "unknown_area"
    assert err.value.translation_placeholders == {"areas": "zolder"}
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "announce", {"message": "Hoi", "areas": [area.id]}, blocking=True)
    assert err.value.translation_key == "no_tts"


async def test_announce_speaks(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id}], settings={"announce_tts": "tts.x"})
    with patch("custom_components.roomcontrol.async_announce", AsyncMock(return_value=["media_player.k"])) as say:
        result = await hass.services.async_call(
            DOMAIN, "announce", {"message": "Hoi", "areas": area.id}, blocking=True, return_response=True)
    assert result == {"players": ["media_player.k"]}
    say.assert_awaited_once()
    assert say.await_args.args[1:] == ("Hoi", [area.id])


async def test_nspanel_errors(hass: HomeAssistant, entry) -> None:
    await setup_rc(hass, entry, settings={"nspanel": {"groups": [{"id": "g1", "name": "Boven", "panels": ["nsp_a"]}]}})
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "nspanel_message", {"message": "Hoi", "group": "Zolder"}, blocking=True)
    assert err.value.translation_key == "unknown_panel_group"
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "nspanel_message", {"message": "Hoi", "group": "Boven"}, blocking=True)
    assert err.value.translation_key == "no_nspanels"


async def test_nspanel_failed_and_shown(hass: HomeAssistant, entry) -> None:
    await setup_rc(hass, entry)
    with (
        patch("custom_components.roomcontrol.found_panels", return_value=["nsp_a"]),
        patch("custom_components.roomcontrol.target_panels", return_value=["nsp_a"]),
        patch("custom_components.roomcontrol.nspanel_show", AsyncMock(return_value=[])),
        pytest.raises(HomeAssistantError) as err,
    ):
        await hass.services.async_call(DOMAIN, "nspanel_message", {"message": "Hoi"}, blocking=True)
    assert err.value.translation_key == "nspanel_failed"
    with (
        patch("custom_components.roomcontrol.found_panels", return_value=["nsp_a"]),
        patch("custom_components.roomcontrol.target_panels", return_value=["nsp_a"]),
        patch("custom_components.roomcontrol.nspanel_show", AsyncMock(return_value=["nsp_a"])),
    ):
        result = await hass.services.async_call(
            DOMAIN, "nspanel_message", {"message": "Hoi"}, blocking=True, return_response=True)
    assert result == {"panels": ["nsp_a"]}
