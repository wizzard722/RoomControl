"""NSPanel messages: sources, groups, timers and a panel that is offline."""
from __future__ import annotations

from datetime import timedelta

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import nspanel as N

from .conftest import setup_rc


async def test_panels_groups_and_timers(hass: HomeAssistant, entry, area) -> None:
    shown: list[ServiceCall] = []

    def broken(call: ServiceCall) -> None:
        raise RuntimeError("offline")

    for panel in ("nsp_a", "nsp_b"):
        hass.services.async_register("esphome", panel + "_notification_show", shown.append)
        hass.services.async_register("esphome", panel + "_notification_clear", shown.append)
    hass.services.async_register("esphome", "nsp_c_notification_show", broken)
    hass.services.async_register("esphome", "nsp_c_notification_clear", broken)
    settings = {"nspanel": {"on": True, "seconds": 5, "groups": [{"id": "g1", "name": "Boven", "panels": ["nsp_a", "nsp_zzz"]}, "junk"],
                            "sources": {"alarm": True, "ev": False, "smoke": "g1", "doorbell": "Boven", "announce": "gone", "devices": None}}}
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}], settings=settings)
    assert N.found_panels(hass) == ["nsp_a", "nsp_b", "nsp_c"]
    assert [N.source_target(hass, s) for s in ("alarm", "ev", "smoke", "devices", "other")] == ["all", "none", "g1", "all", "all"]
    for source in ("alarm", "ev", "smoke", "doorbell", "announce", "devices", "other"):
        N.nspanel_message(hass, source, "Hoi", target=None)
    N.nspanel_message(hass, "alarm", "", title="x")
    await hass.async_block_till_done()
    assert await N.async_show(hass, "Test", "Hoi", seconds=0, panels=["nsp_a"]) == ["nsp_a"]
    assert await N.async_show(hass, "Test", "Hoi", seconds=3, panels=["nsp_a", "nsp_c"]) == ["nsp_a"]
    assert await N.async_show(hass, "Test", "Hoi", seconds=3, panels=["nsp_a"]) == ["nsp_a"]  # replaces the running timer
    assert await N.async_show(hass, "Test", "Hoi", panels=[]) == []
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
    await hass.async_block_till_done()
    await N.async_clear(hass, ["nsp_c", "nsp_zzz"])
    await N.async_clear(hass)
    N.stop_timers(hass)
    assert shown
