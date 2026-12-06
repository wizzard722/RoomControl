"""A room with lamps, sensors, doors, a fan and a curtain living through a day."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.const import SIGNAL_CONFIG_UPDATED
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def _fake_lights(hass: HomeAssistant) -> list[ServiceCall]:
    calls: list[ServiceCall] = []

    def turn_on(call: ServiceCall) -> None:
        calls.append(call)
        ids = call.data["entity_id"]
        for entity_id in ([ids] if isinstance(ids, str) else ids):
            attrs = {"supported_color_modes": ["color_temp", "rgb"], "min_color_temp_kelvin": 2000, "max_color_temp_kelvin": 6500,
                     "brightness": round(call.data.get("brightness_pct", 100) * 255 / 100) if "brightness_pct" in call.data
                     else call.data.get("brightness", 255)}
            hass.states.async_set(entity_id, "on", attrs, context=call.context)

    def turn_off(call: ServiceCall) -> None:
        calls.append(call)
        ids = call.data["entity_id"]
        for entity_id in ([ids] if isinstance(ids, str) else ids):
            hass.states.async_set(entity_id, "off", {"supported_color_modes": ["color_temp"]}, context=call.context)

    hass.services.async_register("light", "turn_on", turn_on)
    hass.services.async_register("light", "turn_off", turn_off)
    return calls


def _room(area_id: str, **extra: Any) -> dict[str, Any]:
    return {
        "area_id": area_id,
        "lights": [{"entity_id": "light.a"}, {"entity_id": "light.b"}, {"entity_id": "light.c"}],
        "groups": [
            {"id": "g1", "name": "Plafond", "lights": ["light.a", "light.b"], "own_times": True,
             "slots": [{"days": ALL_DAYS, "start": {"type": "time", "time": "00:00"}, "end": {"type": "time", "time": "23:59"},
                        "dim_at": "22:00"}]},
            {"id": "g2", "name": "Sfeer", "lights": ["light.c"]}],
        "motion_sensors": ["binary_sensor.m"], "door_sensors": ["binary_sensor.d"],
        "lux_sensor": "sensor.lux", "fans": ["fan.f"], "fan_temp_sensor": "sensor.temp", "covers": ["cover.c"],
        "follow_daylight": True, "door_turn_on": True,
        **extra,
    }


async def test_a_day_in_the_room(hass: HomeAssistant, entry, area) -> None:
    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp", "rgb"]})
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10, "next_dusk": (dt_util.utcnow() + timedelta(hours=3)).isoformat(),
                                                       "next_rising": (dt_util.utcnow() + timedelta(hours=9)).isoformat(),
                                                       "next_setting": (dt_util.utcnow() + timedelta(hours=2)).isoformat()})
    hass.states.async_set("sensor.lux", "5", {"unit_of_measurement": "lx"})
    hass.states.async_set("sensor.temp", "29", {"unit_of_measurement": "°C"})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("binary_sensor.d", "off")
    hass.states.async_set("fan.f", "off", {"percentage": 0})
    hass.states.async_set("cover.c", "open", {"current_position": 100})
    await setup_rc(hass, entry, rooms=[_room(area.id)], settings={"persons": ["person.a"]})
    calls = _fake_lights(hass)
    hass.states.async_set("person.a", "home")
    room = rc_data(hass)["entities"][area.id]
    # motion on: the lamps come on; motion off: they stay for the grace period
    hass.states.async_set("binary_sensor.m", "on")
    await hass.async_block_till_done()
    assert calls
    hass.states.async_set("binary_sensor.m", "off")
    await hass.async_block_till_done()
    # somebody else switches a lamp (wall switch, app) and dims it by hand
    hass.states.async_set("light.c", "on", {"brightness": 200, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.c", "on", {"brightness": 90, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.c", "on", {"brightness": 0, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.c", "off")
    await hass.async_block_till_done()
    # a door opens and closes
    hass.states.async_set("binary_sensor.d", "on")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.d", "off")
    await hass.async_block_till_done()
    # the fan follows the temperature
    hass.states.async_set("sensor.temp", "31")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.temp", "18")
    await hass.async_block_till_done()
    # the alarm and the persons
    hass.states.async_set("person.a", "not_home")
    await hass.async_block_till_done()
    hass.states.async_set("person.a", "home")
    await hass.async_block_till_done()
    # what the panel asks
    assert room.upcoming(24) is not None
    assert room.debug_now() is not None
    room.async_write_ha_state()
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
    with patch("custom_components.roomcontrol.light.smoke_active", return_value=True):
        hass.states.async_set("light.a", "off")
        await hass.async_block_till_done()


async def test_away_replay_anomalies_and_panel_calls(hass: HomeAssistant, entry, area) -> None:
    from homeassistant.helpers import area_registry as ar

    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("sensor.lux", "5")
    hass.states.async_set("person.a", "not_home")
    hass.states.async_set("alarm_control_panel.huis", "armed_away")
    room_cfg = _room(area.id, away_replay=True, anomaly_alerts=True, adaptive_grace=True, learn_brightness=True,
                     persons=["person.a"], last_motion_hold=True, media_hold=True, media_players=["media_player.tv"])
    await setup_rc(hass, entry, rooms=[room_cfg], settings={"persons": ["person.a"], "alarm_entity": "alarm_control_panel.huis"})
    calls = _fake_lights(hass)
    room = rc_data(hass)["entities"][area.id]
    learn = rc_data(hass)["learn"]
    now = dt_util.utcnow()
    last_week = dt_util.as_local(now - timedelta(days=7))
    start = last_week.replace(hour=max(0, dt_util.as_local(now).hour - 1), minute=0)
    learn.record_session(area.id, start, start + timedelta(hours=3), ["light.a", "light.b"])
    # replay while nobody is home
    room._replay_step()
    await hass.async_block_till_done()
    room._smart_tick()
    # the replay ends when the alarm goes off
    hass.states.async_set("alarm_control_panel.huis", "disarmed")
    await hass.async_block_till_done()
    room._replay_on = {"light.a"}
    hass.states.async_set("light.a", "on", {"brightness": 100})
    room._replay_step()
    await hass.async_block_till_done()
    # lights on for hours without motion; motion at an unusual hour
    room._last_motion_at = now - timedelta(hours=5)
    room._long_on_sent = False
    hass.states.async_set("light.b", "on", {"brightness": 100})
    room._long_on_check()
    room._notify("motion", "anomaly_motion")
    room._notify("motion", "anomaly_motion")  # not repeated
    # the panel's calls
    room.restore_auto()
    room.restore_auto(["light.a"])
    await hass.async_block_till_done()
    room.async_set_manual(10)
    room.restore_auto(["light.a"])
    room.async_set_manual(0)
    room.async_set_manual(None)
    hass.states.async_set("media_player.tv", "playing")
    hass.states.async_set("binary_sensor.m", "on")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.m", "off")
    await hass.async_block_till_done()
    hass.states.async_set("media_player.tv", "idle")
    await hass.async_block_till_done()
    assert room.upcoming(48) is not None and room.debug_now() is not None and calls is not None
    # the area is renamed, a new one is added and removed
    registry = ar.async_get(hass)
    registry.async_update(area.id, name="Zitkamer")
    await hass.async_block_till_done()
    other = registry.async_create("Zolder")
    await hass.async_block_till_done()
    registry.async_delete(other.id)
    await hass.async_block_till_done()
    assert rc_data(hass)["entities"][area.id] is not None


async def test_dusk_slots_alarm_and_windows(hass: HomeAssistant, entry, area) -> None:
    now = dt_util.utcnow()
    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 3, "next_dusk": (now + timedelta(hours=2)).isoformat(),
                                                       "next_setting": (now + timedelta(hours=3)).isoformat(),
                                                       "next_rising": (now + timedelta(hours=12)).isoformat()})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("binary_sensor.m2", "off")
    hass.states.async_set("sensor.lux", "50")
    hass.states.async_set("alarm_control_panel.huis", "disarmed")
    local = dt_util.as_local(now)
    slot = {"days": ALL_DAYS, "start": {"type": "dusk"}, "end": {"type": "sunrise"}, "dim_at": f"{local.hour:02d}:00"}
    slot2 = {"days": ALL_DAYS, "start": {"type": "time", "time": f"{(local.hour - 1) % 24:02d}:00"},
             "end": {"type": "time", "time": f"{(local.hour + 1) % 24:02d}:00"}, "dim_at": f"{local.hour:02d}:00"}
    room_cfg = _room(area.id, motion_sensors=["binary_sensor.m", "binary_sensor.m2"],
                     motion_windows={"binary_sensor.m2": {"start": "00:00", "end": "23:59"}},
                     target_lux=200, dark_lux=100, lux_control=True, lux_mode="target", default_brightness=60,
                     alarm_rules={"armed_home": {"mode": "dim"}}, dim_on_armed_home=True, turn_off_on_armed_home=True,
                     fixed_levels={"light.a": 40}, motion_off_delay=60, covers_follow=True, covers_close_at="dusk",
                     covers_open_at="time", covers_open_time="07:30", full_control=True)
    room_cfg["groups"][0]["slots"] = [slot, slot2]
    room_cfg["groups"][1].update({"own_times": True, "slots": [slot2]})
    await setup_rc(hass, entry, rooms=[room_cfg], settings={"alarm_entity": "alarm_control_panel.huis", "persons": ["person.a"]})
    calls = _fake_lights(hass)
    hass.states.async_set("person.a", "home")
    room = rc_data(hass)["entities"][area.id]
    room._dusk_ramp()
    room._update_slot_dim()
    assert room.upcoming(48) and room.debug_now()
    # the sun sets in steps; lamps on at dusk follow it
    for elevation in (4, 2, 1, -1):
        hass.states.async_set("sun.sun", "above_horizon" if elevation > 0 else "below_horizon",
                              {"elevation": elevation, "next_dusk": (now + timedelta(hours=2)).isoformat(),
                               "next_setting": (now + timedelta(hours=3)).isoformat(), "next_rising": (now + timedelta(hours=12)).isoformat()})
        await hass.async_block_till_done()
        room._dusk_ramp()
    hass.states.async_set("binary_sensor.m", "on")
    hass.states.async_set("binary_sensor.m2", "on")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.lux", "400")
    await hass.async_block_till_done()
    room._regulate_lux(force=True)
    await hass.async_block_till_done()
    # the alarm: armed home (dim), armed night, away, back to disarmed
    for state in ("armed_home", "armed_night", "armed_away", "armed_vacation", "disarmed"):
        hass.states.async_set("alarm_control_panel.huis", state)
        await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("binary_sensor.m2", "off")
    await hass.async_block_till_done()
    # lamps changed from outside: colours, brightness, off
    hass.states.async_set("light.b", "on", {"brightness": 255, "color_temp_kelvin": 2700, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.b", "on", {"brightness": 120, "color_temp_kelvin": 2700, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.b", "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set("light.b", "off")
    await hass.async_block_till_done()
    assert calls
    # a configuration change while it all runs
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    rc_data(hass)["rooms"][0]["motion_sensors"] = ["binary_sensor.m"]
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()
    rc_data(hass)["rooms"][0]["lights"] = [{"entity_id": "light.a"}]
    rc_data(hass)["rooms"][0]["groups"] = [{"id": "g1", "name": "Plafond", "lights": ["light.a"]}]
    async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
    await hass.async_block_till_done()


async def test_prediction_learning_media_and_fan(hass: HomeAssistant, entry, area) -> None:
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    now = dt_util.utcnow()
    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("sensor.temp", "20", {"unit_of_measurement": "°C"})
    hass.states.async_set("fan.f", "off", {"percentage": 0, "supported_features": 1})
    hass.states.async_set("media_player.tv", "idle")
    hass.states.async_set("person.a", "home", {"friendly_name": "Anna"})
    hass.states.async_set("switch.heater", "on", {"friendly_name": "Kachel"})
    room_cfg = _room(area.id, predict={"soon": True, "grace": True, "replay": True, "slots": True}, learn_brightness=True,
                     media_hold=True, media_players=["media_player.tv"], fans=["fan.f"], fan_motion=True, fan_run_on=1, fan_temp_min=24,
                     fan_temp_speed=50, fan_steps=[{"minutes": 0, "percentage": 40}, {"minutes": 5, "percentage": 80}], anomaly_alerts=True, away_replay=True, persons=["person.a"],
                     alarm_clocks=[{"id": "c1", "name": "Wekker", "time": "07:00", "days": ALL_DAYS, "enabled": True, "bundles": ["g1"]}],
                     switches=[{"entity_id": "switch.heater", "off_after": 30, "off_after_from": "on", "kind": "heater"}])
    await setup_rc(hass, entry, rooms=[room_cfg], settings={"persons": ["person.a"]})
    calls = _fake_lights(hass)
    room = rc_data(hass)["entities"][area.id]
    fan_calls: list[ServiceCall] = []
    hass.services.async_register("fan", "turn_on", fan_calls.append)
    hass.services.async_register("fan", "turn_off", fan_calls.append)
    hass.services.async_register("fan", "set_percentage", fan_calls.append)
    # motion: the lamps and the fan; a hand-set brightness is learned after it settled
    hass.states.async_set("binary_sensor.m", "on")
    await hass.async_block_till_done()
    hass.states.async_set("light.a", "on", {"brightness": 60, "supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=120))
    await hass.async_block_till_done()
    hass.states.async_set("sensor.temp", "27")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.m", "off")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.temp", "19")
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=30))
    await hass.async_block_till_done()
    # media keeps the lights on, then goes quiet
    hass.states.async_set("media_player.tv", "playing")
    await hass.async_block_till_done()
    hass.states.async_set("media_player.tv", "paused")
    await hass.async_block_till_done()
    hass.states.async_set("media_player.tv", "idle")
    await hass.async_block_till_done()
    assert room.upcoming(24) is not None and room._predict_grace_factor() > 0
    assert room._bundle_names(None) and room._bundle_names(["light.zzz"])
    # high and low chances change the grace
    predictor = rc_data(hass).get("predict")
    for chance in (0.9, 0.1, 0.5, None):
        with patch.object(predictor, "chance_now", return_value=chance):
            room._predict_grace_factor()
    with patch.object(predictor, "chance_now", side_effect=RuntimeError):
        assert room._predict_grace_factor() == 1.0
    with patch.object(predictor, "replay_want", return_value=True), patch.object(predictor, "upcoming", return_value=[{"at": now + timedelta(hours=1), "kind": "predict_on", "p": 80}]):
        room.upcoming(24)
        room._replay_step()


async def test_hand_learning_dusk_ramp_and_room_entity(hass: HomeAssistant, entry, area) -> None:
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp", "rgb"]})
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 8})
    hass.states.async_set("binary_sensor.m", "off")
    hass.states.async_set("binary_sensor.d", "off")
    hass.states.async_set("sensor.lux", "50", {"unit_of_measurement": "lx"})
    hass.states.async_set("sensor.temp", "20", {"unit_of_measurement": "°C"})
    hass.states.async_set("fan.f", "off", {"percentage": 0})
    hass.states.async_set("cover.c", "open", {"current_position": 100})
    cfg = _room(area.id, learn_brightness=True, adaptive_grace=True, anomaly_alerts=True)
    await setup_rc(hass, entry, rooms=[cfg], settings={"persons": ["person.a"]})
    calls = _fake_lights(hass)
    room = rc_data(hass)["entities"][area.id]
    entity_id = room.entity_id
    # the room's own light: on/off by hand, with brightness and colour
    await hass.services.async_call("light", "turn_on", {"entity_id": entity_id, "brightness": 120, "color_temp_kelvin": 3000}, blocking=True)
    await hass.services.async_call("light", "turn_on", {"entity_id": entity_id, "rgb_color": [255, 0, 0]}, blocking=True)
    await hass.services.async_call("light", "turn_off", {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()
    # a hand-set lamp: after it settled its brightness is learned
    hass.states.async_set("light.a", "on", {"brightness": 140, "supported_color_modes": ["color_temp", "rgb"]})
    await hass.async_block_till_done()
    hass.states.async_set("light.a", "on", {"brightness": 90, "supported_color_modes": ["color_temp", "rgb"]})
    await hass.async_block_till_done()
    with patch.object(room, "_recently_commanded", return_value=False), patch.object(room, "_lamp_dimmed", return_value=False), \
         patch.object(room, "_fixed_levels", return_value={}), patch.object(room, "_lux_lamps_now", return_value=[]):
        room._maybe_learn_brightness("light.a")  # noqa: SLF001
        room._maybe_learn_brightness("light.a")  # noqa: SLF001  (restarts the timer)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=40))
        await hass.async_block_till_done()
    # motion, idle, motion again quickly (grace learning), anomaly when the room is normally quiet
    for state in ("on", "off", "on", "off"):
        hass.states.async_set("binary_sensor.m", state)
        await hass.async_block_till_done()
    # the sun sinks: schemer ramps the lamps that are on
    hass.states.async_set("sensor.lux", "5", {"unit_of_measurement": "lx"})
    for elevation in (4, 2, -1, -4, -8):
        hass.states.async_set("sun.sun", "below_horizon", {"elevation": elevation})
        room._dusk_ramp()  # noqa: SLF001
        await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.d", "on")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.d", "off")
    await hass.async_block_till_done()
    # the lamps went off by themselves and motion returns soon after: the grace is learned
    learn = rc_data(hass)["learn"]
    room._idle_off_at = dt_util.utcnow() - timedelta(seconds=40)  # noqa: SLF001
    with patch.object(learn, "record_motion", return_value=True):
        room._own_motion_seen(True)  # noqa: SLF001
    room._own_motion_seen(False)  # noqa: SLF001
    # a replay by the predictor's usual lamps
    predictor = rc_data(hass)["predict"]
    with patch.object(room, "_replay_active", return_value=True), patch.object(predictor, "replay_want", return_value=True), \
         patch.object(learn, "replay_lamps", return_value=set()), patch.object(room, "_predict_on", return_value=True), patch.object(room, "_usual_lamps", return_value={"light.a"}):
        room._replay_step()  # noqa: SLF001
    with patch.object(room, "_replay_active", return_value=True), patch.object(predictor, "replay_want", return_value=False), patch.object(learn, "replay_lamps", return_value={"light.a"}), \
         patch.object(room, "_predict_on", return_value=True):
        room._replay_step()  # noqa: SLF001
    with patch.object(room, "_replay_active", return_value=True), patch.object(room, "_predict_on", return_value=True), \
         patch.object(predictor, "replay_want", side_effect=RuntimeError):
        room._replay_step()  # noqa: SLF001
    learn.room(area.id)["sessions"] = [["a", "b", ["light.a"]], ["a", "b", ["light.a", "light.b"]], ["a", "b"]]
    assert room._usual_lamps(learn) == {"light.a", "light.b"}  # noqa: SLF001
    # the 1% mode: lamps burn at 1% and come back
    await room.async_set_dim(True)
    await hass.services.async_call("light", "turn_on", {"entity_id": entity_id, "brightness": 200}, blocking=True)
    await room.async_set_dim(False)
    await hass.services.async_call("light", "turn_off", {"entity_id": entity_id}, blocking=True)
    # manual mode: no automatic changes, then unload with every timer running
    room.async_set_manual(5)
    room._dusk_ramp()  # noqa: SLF001
    hass.states.async_set("binary_sensor.m", "on")
    await hass.async_block_till_done()
    assert calls
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_old_bundle_ids_are_renamed(hass: HomeAssistant, entry, area) -> None:
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers.storage import Store

    from custom_components.roomcontrol.const import DOMAIN, STORAGE_KEY, STORAGE_VERSION

    for entity in ("light.a", "light.b", "light.c"):
        hass.states.async_set(entity, "off", {"supported_color_modes": ["color_temp"]})
    await Store(hass, STORAGE_VERSION, STORAGE_KEY).async_save({"rooms": [_room(area.id)], "settings": {}})
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("light", DOMAIN, f"{DOMAIN}_{area.id}_group_g1", suggested_object_id="plafond",
                                       original_name="Plafond", config_entry=entry)
    mine = registry.async_get_or_create("light", DOMAIN, f"{DOMAIN}_{area.id}_group_g2", suggested_object_id="eigen_naam",
                                        original_name="Sfeer", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old.entity_id) is None or old.entity_id.startswith("light.roomcontrol_")
    assert registry.async_get("light.eigen_naam") is not None and mine
    assert any(e.entity_id.startswith("light.roomcontrol_") for e in registry.entities.values() if e.platform == DOMAIN)
