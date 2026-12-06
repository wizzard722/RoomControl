"""Announcements (speakers, volume) and the solar forecast helpers."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import announce, solar_forecast
from custom_components.roomcontrol.announce import (
    _async_restore_volumes,
    announce_players,
    announce_rooms,
    announce_tts,
    announce_volume,
    async_announce,
    room_occupied,
)
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


async def _setup(hass, entry, area, settings=None, room=None):
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
                                        "media_players": ["media_player.k", "media_player.z"],
                                        "announce_off": ["media_player.z"], **(room or {})}],
                   settings=settings or {})


async def test_settings_and_players(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area, settings={"smoke_tts": "tts.old", "volumes": {"announce": 40, "smoke": "x"}})
    assert announce_tts(hass) == "tts.old"
    rc_data(hass)["settings"]["announce_tts"] = "tts.new"
    assert announce_tts(hass) == "tts.new"
    assert announce_rooms(hass) == [area.id]
    assert announce_players(hass) == ["media_player.k"]
    assert announce_players(hass, areas=["other"]) == []
    hass.states.async_set("binary_sensor.m", "off")
    assert room_occupied(hass, rc_data(hass)["rooms"][0])
    assert room_occupied(hass, {})
    with patch("custom_components.roomcontrol.announce.dt_util.utcnow", return_value=dt_util.utcnow() + timedelta(hours=1)):
        assert not room_occupied(hass, rc_data(hass)["rooms"][0])
        assert announce_players(hass, occupied_only=True) == []
    with patch("custom_components.roomcontrol.announce.presence_allows", return_value=False):
        assert announce_players(hass) == []
    assert announce_volume(hass, "announce") == 0.4
    assert announce_volume(hass, "smoke") is None


async def test_async_announce(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area, settings={"announce_tts": "tts.x", "volumes": {"announce": 50}})
    speak: list[ServiceCall] = []
    volume: list[ServiceCall] = []
    hass.services.async_register("tts", "speak", speak.append)
    hass.services.async_register("media_player", "volume_set", volume.append)
    hass.states.async_set("media_player.k", "idle", {"volume_level": 0.2, "friendly_name": "Keuken"})
    with patch.object(announce, "RESTORE_START", 0), patch.object(announce, "RESTORE_MAX", 1):
        assert await async_announce(hass, "Hoi") == ["media_player.k"]
        await hass.async_block_till_done()
    assert speak and len(volume) == 2 and volume[-1].data["volume_level"] == 0.2
    assert await async_announce(hass, "") == []
    rc_data(hass)["settings"]["announce_tts"] = None
    assert await async_announce(hass, "Hoi") == []
    rc_data(hass)["settings"]["announce_tts"] = "tts.x"
    rc_data(hass)["rooms"][0]["media_players"] = []
    assert await async_announce(hass, "Hoi") == []


async def test_announce_failures(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area, settings={"announce_tts": "tts.x", "volumes": {"announce": 50}})

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("speaker gone")

    hass.services.async_register("tts", "speak", boom)
    hass.services.async_register("media_player", "volume_set", boom)
    hass.states.async_set("media_player.k", "idle", {"volume_level": 0.2})
    with patch.object(announce, "RESTORE_START", 0):
        assert await async_announce(hass, "Hoi") == []
        await hass.async_block_till_done()
    hass.states.async_set("media_player.k", "playing")
    with patch.object(announce, "RESTORE_START", 0), patch.object(announce, "RESTORE_MAX", 1), \
         patch("custom_components.roomcontrol.announce.asyncio.sleep", AsyncMock()):
        await _async_restore_volumes(hass, {"media_player.k": 0.3})


async def test_solar_forecast(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain="forecast_x", title="Zon")
    entry.add_to_hass(hass)
    now = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    data = {"wh_hours": {now.isoformat(): 500, (now + timedelta(hours=1)).isoformat(): 1000, "bad": "x", now - timedelta(hours=1): 100}}
    platform = SimpleNamespace(async_get_solar_forecast=AsyncMock(return_value=data))
    with patch("custom_components.roomcontrol.solar_forecast.async_get_energy_platforms", create=True), \
         patch("homeassistant.components.energy.websocket_api.async_get_energy_platforms",
               AsyncMock(side_effect=RuntimeError("no energy"))), \
         patch("custom_components.roomcontrol.solar_forecast.async_get_integration",
               AsyncMock(return_value=SimpleNamespace(async_get_platform=AsyncMock(return_value=platform)))):
        assert await solar_forecast._platforms(hass) == {"forecast_x": platform.async_get_solar_forecast}
        assert await solar_forecast.async_list(hass) == [{"id": entry.entry_id, "title": "Zon", "domain": "forecast_x"}]
        wh = await solar_forecast.async_read(hass, [entry.entry_id, "nope"])
        assert len(wh) == 3
        platform.async_get_solar_forecast.side_effect = RuntimeError("down")
        assert await solar_forecast.async_read(hass, [entry.entry_id]) == {}
    with patch("custom_components.roomcontrol.solar_forecast.async_get_integration", AsyncMock(side_effect=RuntimeError("x"))), \
         patch("homeassistant.components.energy.websocket_api.async_get_energy_platforms", AsyncMock(side_effect=RuntimeError("x"))):
        assert await solar_forecast._platforms(hass) == {}
    p = solar_forecast.periods({now: 1000, now + timedelta(hours=1): 500})
    assert p[0]["kw"] == 1.0
    assert solar_forecast.sun_kw_at(p, now, now + timedelta(hours=2)) == 0.75
    assert solar_forecast.sun_kw_at(p, now, now) == 0.0
    assert solar_forecast.grid_share(1, 0.4, 0) == 1.0
    assert solar_forecast.grid_share(3, 1, 1) == 0.0
