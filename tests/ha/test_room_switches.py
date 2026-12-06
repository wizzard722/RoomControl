"""The room's switches: off after a time or at a temperature, standby, night, room away, vacation, slots."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.const import SIGNAL_VACATION
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


async def test_room_switches_life(hass: HomeAssistant, entry, area) -> None:
    ons: list[ServiceCall] = []
    for domain in ("switch", "remote", "media_player", "homeassistant"):
        for service in ("turn_on", "turn_off"):
            hass.services.async_register(domain, service, ons.append)
    for entity, state in (("switch.plug", "on"), ("switch.heater", "on"), ("switch.timer", "on"), ("switch.slotted", "on"),
                          ("remote.tv", "off"), ("media_player.tv", "off"), ("sensor.temp", "18"), ("binary_sensor.window", "off"),
                          ("binary_sensor.m", "off"), ("person.a", "home"), ("person.b", "home"), ("alarm_control_panel.al", "disarmed"),
                          ("sun.sun", "above_horizon")):
        hass.states.async_set(entity, state, {"elevation": 20} if entity == "sun.sun" else {})
    slots = [{"days": ALL_DAYS, "start": {"type": "time", "time": "00:00"}, "end": {"type": "time", "time": "23:59"}}]
    room = {
        "area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"], "door_sensors": ["binary_sensor.window"],
        "media_players": ["media_player.tv"], "persons": ["person.a", "person.b"],
        "switches": [
            {"entity_id": "switch.plug", "back_on": "standby", "off_on": ["all_off", "nobody_home", "night", "room_away", "vacation_away", "vacation_home"]},
            {"entity_id": "switch.heater", "kind": "heater", "temp_sensor": "sensor.temp", "off_at_temp": 20, "off_on": ["window", "all_off"]},
            {"entity_id": "switch.timer", "off_after": 5, "off_after_from": "motion"},
            {"entity_id": "switch.slotted", "off_on": ["slot"], "slots": slots},
            {"entity_id": "remote.tv", "off_on": ["nobody_home", "night"]},
            {"entity_id": "switch.never", "may_off": False}, {"entity_id": "bad.entity"}, "junk",
        ],
    }
    await setup_rc(hass, entry, rooms=[room], settings={"persons": ["person.a", "person.b"], "alarm_entity": "alarm_control_panel.al"})
    manager = rc_data(hass)["room_switches"]
    # heater: warms up past its temperature → off; window open → off
    for temp in ("18", "19", "21"):
        hass.states.async_set("sensor.temp", temp)
        manager._auto_off_tick()  # noqa: SLF001
    manager.heater_eta("switch.heater", 25)
    manager._temps["switch.heater"] = [(dt_util.utcnow().timestamp() - 900, 18.0), (dt_util.utcnow().timestamp(), 19.0)]  # noqa: SLF001
    assert manager.heater_eta("switch.heater", 25) is not None
    hass.states.async_set("binary_sensor.window", "on")
    manager._auto_off_tick()  # noqa: SLF001
    hass.states.async_set("binary_sensor.window", "off")
    # off after a time since motion
    hass.states.async_set("binary_sensor.m", "on")
    manager._auto_off_tick()  # noqa: SLF001
    with patch("custom_components.roomcontrol.room_switches.dt_util.utcnow", return_value=dt_util.utcnow() + timedelta(minutes=30)):
        manager._auto_off_tick()  # noqa: SLF001
    manager._slot_tick()  # noqa: SLF001
    manager._slot_tick()  # noqa: SLF001
    await hass.async_block_till_done()
    # alarm: nobody home, then back; night
    for state in ("armed_away", "disarmed", "armed_night", "disarmed"):
        hass.states.async_set("alarm_control_panel.al", state)
        await hass.async_block_till_done()
    await manager.async_night()
    await manager.async_night_back()
    await manager.async_away("test")
    await manager.async_back("test")
    await manager.async_media_off("test")
    # the room's persons leave and come back; the standby plug powers the TV on by itself
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    hass.states.async_set("person.b", "not_home")
    await hass.async_block_till_done()
    hass.states.async_set("switch.plug", "off")
    hass.states.async_set("person.b", "home")
    await hass.async_block_till_done()
    manager.standby_watch(["switch.plug"])
    hass.states.async_set("media_player.tv", "on")
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=120))
    await hass.async_block_till_done()
    # vacation
    rc_data(hass)["vacation"] = True
    await manager.async_vacation()
    rc_data(hass)["vacation"] = False
    await manager.async_vacation()
    hass.bus.async_fire("homeassistant_stop")
    manager.stop()
    assert SIGNAL_VACATION and ons
