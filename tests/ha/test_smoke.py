"""Smoke: the actions at the start, "all safe" and the detectors' maintenance."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.smoke import SmokeManager, _number, battery_entity, smoke_active

from .conftest import setup_rc


def _record(hass: HomeAssistant, domain: str, service: str) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    hass.services.async_register(domain, service, calls.append)
    return calls


async def test_smoke_full_cycle(hass: HomeAssistant, entry, area) -> None:
    room = {"area_id": area.id, "lights": [{"entity_id": "light.a"}, {"entity_id": "light.b"}],
            "fans": ["fan.f"], "covers": ["cover.c"], "locks": [{"entity_id": "lock.l"}],
            "media_players": ["media_player.tv"], "vacuums": ["vacuum.v"]}
    await setup_rc(hass, entry, rooms=[room], settings={
        "smoke_detectors": ["binary_sensor.rook"], "smoke_switches": ["switch.koffie"],
        "smoke_actions": {"locks": True}})
    hass.states.async_set("light.a", "off", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set("light.b", "off", {"supported_color_modes": ["onoff"]})
    hass.states.async_set("switch.koffie", "on")
    hass.states.async_set("media_player.tv", "playing")
    calls = {k: _record(hass, *k.split(".")) for k in (
        "light.turn_on", "fan.turn_off", "cover.open_cover", "lock.unlock",
        "media_player.media_stop", "vacuum.return_to_base", "switch.turn_off", "switch.turn_on")}
    smoke: SmokeManager = rc_data(hass)["smoke"]
    with patch("custom_components.roomcontrol.smoke.async_announce", AsyncMock()), \
         patch("custom_components.roomcontrol.smoke.anyone_home", return_value=True):
        hass.states.async_set("binary_sensor.rook", "on")
        await hass.async_block_till_done()
        assert smoke_active(hass) and smoke.status()["smoke_now"] == ["binary_sensor.rook"]
        assert len(calls["light.turn_on"]) == 2
        for key in ("fan.turn_off", "cover.open_cover", "lock.unlock", "media_player.media_stop",
                    "vacuum.return_to_base", "switch.turn_off"):
            assert calls[key], key
        smoke._trigger("binary_sensor.rook")  # already active: only the signal
        assert smoke._memory_data()["active"] is True
        hass.states.async_set("binary_sensor.rook", "off")
        smoke.clear()
        await hass.async_block_till_done()
        assert not smoke_active(hass) and calls["switch.turn_on"]
        smoke.clear()  # nothing to clear


async def test_smoke_locks_stay_locked_when_nobody_home(hass: HomeAssistant, entry, area) -> None:
    room = {"area_id": area.id, "lights": [], "locks": [{"entity_id": "lock.l"}]}
    await setup_rc(hass, entry, rooms=[room], settings={
        "smoke_detectors": ["binary_sensor.rook"], "smoke_actions": {"locks": True}})
    unlock = _record(hass, "lock", "unlock")
    with patch("custom_components.roomcontrol.smoke.anyone_home", return_value=False):
        hass.states.async_set("binary_sensor.rook", "on")
        await hass.async_block_till_done()
    assert not unlock


async def test_smoke_failing_service_does_not_stop(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "fans": ["fan.f"]}])
    smoke: SmokeManager = rc_data(hass)["smoke"]

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("boom")

    hass.services.async_register("fan", "turn_off", boom)
    await smoke._call("fan", "turn_off", {"entity_id": "fan.f"})
    with patch("custom_components.roomcontrol.room_switches.async_turn", AsyncMock(side_effect=RuntimeError("x"))):
        await smoke._turn(["switch.x"], True)


async def test_smoke_restore_after_restart(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "fans": ["fan.f"]}])

    class Mem:
        def get(self, key):
            return {"active": True, "since": "2026-01-01T10:00:00+00:00", "areas": [area.id, 5],
                    "switches_were_on": ["switch.a", 3], "maintenance_sent": {"binary_sensor.r": "2026-01-01T10:00:00+00:00", "x": 1}}

        def register(self, key, fn):
            return lambda: None

        def changed(self):
            pass

    rc_data(hass)["memory"] = Mem()
    smoke = SmokeManager(hass)
    smoke.start()
    assert smoke.active and smoke.areas == [area.id] and smoke._switches_were_on == ["switch.a"]
    assert "binary_sensor.r" in smoke._maintenance_sent
    smoke.clear()
    smoke.stop()


async def test_smoke_maintenance(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "fans": ["fan.f"]}],
                   settings={"smoke_detectors": ["binary_sensor.r1", "binary_sensor.r2"]})
    smoke: SmokeManager = rc_data(hass)["smoke"]
    events = []
    hass.bus.async_listen("roomcontrol_smoke_maintenance", events.append)
    # A detector with a low battery (sensor on the same device).
    reg = er.async_get(hass)
    from homeassistant.helpers import device_registry as dr
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    cfg = MockConfigEntry(domain="test")
    cfg.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=cfg.entry_id, identifiers={("test", "1")})
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    reg.async_get_or_create("binary_sensor", "test", "r1", suggested_object_id="r1", device_id=device.id)
    reg.async_get_or_create("sensor", "test", "bat", suggested_object_id="bat", device_id=device.id,
                            original_device_class="battery")
    hass.states.async_set("binary_sensor.r1", "off", {"friendly_name": "Rook 1"})
    hass.states.async_set("sensor.bat", "10")
    hass.states.async_set("binary_sensor.r2", "unavailable")
    assert battery_entity(hass, "binary_sensor.r1") == "sensor.bat"
    assert battery_entity(hass, "binary_sensor.zzz") is None
    assert smoke._area_of("binary_sensor.r1") == area.id and smoke._area_of("binary_sensor.zzz") is None
    assert smoke._area_name(None) == "?"
    smoke._maintenance()
    assert [e.data["entity_id"] for e in events] == []  # events are fired later: wait
    await hass.async_block_till_done()
    assert [e.data["entity_id"] for e in events] == ["binary_sensor.r1"]
    smoke._maintenance()  # repeats only after a day
    await hass.async_block_till_done()
    assert len(events) == 1
    # Offline for a day
    smoke._maintenance_sent.clear()
    later = dt_util.utcnow() + timedelta(hours=30)
    with patch("custom_components.roomcontrol.smoke.dt_util.utcnow", return_value=later):
        smoke._maintenance()
    await hass.async_block_till_done()
    assert {e.data["entity_id"] for e in events} == {"binary_sensor.r1", "binary_sensor.r2"}
    # Battery fine again: the notification clears
    hass.states.async_set("sensor.bat", "90")
    smoke._maintenance()
    assert "binary_sensor.r1" not in smoke._maintenance_sent
    # A binary battery sensor
    assert _number("x") is None and _number("3") == 3.0
    smoke.stop()
