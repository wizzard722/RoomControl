"""NSPanel messages: sources, groups, timers and a panel that is offline."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import voluptuous as vol
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import nspanel as N
from custom_components.roomcontrol.alarm_auto import AlarmAutomation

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


async def test_notify_action(hass: HomeAssistant, entry, area) -> None:
    """Custom firmware: notify with level, priority and beep; else notification_show."""
    calls: list[tuple[str, dict]] = []

    def add(name: str, schema: vol.Schema | None = None) -> None:
        hass.services.async_register(
            "esphome", name, lambda call: calls.append((call.service, dict(call.data))), schema=schema)

    for panel in ("custom", "easy", "older"):
        add(panel + "_notification_show")
        add(panel + "_notification_clear")
    add("custom_notify", vol.Schema({
        vol.Required("title"): str, vol.Required("message"): str, vol.Required("timeout_s"): int,
        vol.Required("level"): str, vol.Required("notify_id"): str, vol.Required("beep"): bool,
        vol.Required("priority"): int, vol.Required("action"): str}))
    add("custom_notify_clear")
    add("older_notify_clear")
    add("older_notify", vol.Schema({vol.Required("title"): str}))
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": []}],
                   settings={"nspanel": {"on": True, "seconds": 0.5}})

    async def sent(source: str, state: str | None = None) -> dict[str, dict]:
        calls.clear()
        N.nspanel_message(hass, source, "Hoi", title="T", state=state)
        await hass.async_block_till_done()
        return dict(calls)

    got = await sent("smoke")
    assert got == {
        "custom_notify": {"title": "T", "message": "Hoi", "timeout_s": 1, "level": "alarm",
                          "notify_id": "roomcontrol_smoke", "beep": True, "priority": 90, "action": ""},
        "easy_notification_show": {"label": "T", "message": "Hoi"},
        "older_notification_show": {"label": "T", "message": "Hoi"},
    }
    for source, state, want in (
        ("doorbell", None, ("doorbell", 70, True, "roomcontrol_doorbell")),
        ("alarm", "triggered", ("alarm", 80, True, "roomcontrol_alarm_state")),
        ("alarm", "pending", ("warning", 75, True, "roomcontrol_alarm_state")),
        ("alarm", "disarmed", ("info", 10, False, "roomcontrol_alarm_state")),
        ("alarm", None, ("info", 10, False, "roomcontrol_alarm")),
        ("ev", None, ("info", 10, False, "roomcontrol_ev")),
    ):
        data = (await sent(source, state))["custom_notify"]
        assert (data["level"], data["priority"], data["beep"], data["notify_id"]) == want

    calls.clear()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
    await hass.async_block_till_done()
    assert sorted(name for name, _ in calls) == ["easy_notification_clear", "older_notification_clear"]
    calls.clear()
    await N.async_clear(hass, ["custom", "easy"])
    assert [name for name, _ in calls] == ["custom_notification_clear", "custom_notify_clear", "easy_notification_clear"]
    calls.clear()
    assert await N.async_show(hass, "T", "Hoi", seconds=0, panels=["custom"]) == ["custom"]
    assert calls[0][1]["timeout_s"] == 0


async def test_alarm_state_reaches_the_panel(hass: HomeAssistant, entry, area) -> None:
    """The alarm going off is an alarm message; its other messages are not."""
    calls: list[dict] = []
    hass.services.async_register("esphome", "p_notification_show", lambda call: None)
    hass.services.async_register("esphome", "p_notify", lambda call: calls.append(dict(call.data)))
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": []}], settings={"nspanel": {"on": True}})
    auto = AlarmAutomation(hass)
    for st in ({"notify": "Gaat af"}, {"text": "Gaat af", "nspanel": "all"}):
        with patch.object(auto, "state_cfg", return_value=st):
            await auto._run_state("triggered")
    auto._notify("Paul komt thuis.")
    await hass.async_block_till_done()
    assert sorted(c["level"] for c in calls) == ["alarm", "alarm", "info"]  # separate tasks: any order
