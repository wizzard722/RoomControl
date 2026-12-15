"""The panel's websocket commands all answer (and do not crash) on a set-up entry."""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import MagicMock

import pytest

from homeassistant.core import HomeAssistant

from custom_components import roomcontrol
from custom_components.roomcontrol.const import DOMAIN

from .conftest import setup_rc

COMMANDS: list[tuple[str, dict[str, Any]]] = [
    ("get_config", {}),
    ("set_config", {"config": {"rooms": [], "settings": {}}}),
    ("set_dim", {"dim": True}),
    ("set_dim", {"dim": False, "area_id": "AREA"}),
    ("set_manual", {"area_id": "AREA", "minutes": 5}),
    ("set_manual", {"area_id": "AREA", "minutes": 0}),
    ("set_manual", {"area_id": "nope"}),
    ("call_service", {"domain": "light", "service": "turn_on", "entity_id": "light.x"}),
    ("restore_auto", {"area_id": "AREA"}),
    ("restore_auto", {"area_id": "AREA", "lamps": ["light.x"]}),
    ("bundle_level", {"area_id": "AREA", "group_id": "g", "pct": 50}),
    ("announce", {"message": "Hoi"}),
    ("test_text", {"message": "Hoi", "channel": "notify"}),
    ("test_text", {"message": "Hoi", "channel": "spoken"}),
    ("alarm_status", {}),
    ("energy_status", {}),
    ("devices", {"area_id": "AREA"}),
    ("devices", {"area_id": "AREA", "forget": "switch:x"}),
    ("devices", {"area_id": "AREA", "trial": "start", "key": "k"}),
    ("devices", {"area_id": "AREA", "trial": "stop", "key": "k"}),
    ("tags", {}),
    ("tags", {"test": 1}),
    ("nspanel", {}),
    ("nspanel", {"action": "test", "message": "Hoi"}),
    ("nspanel", {"action": "clear"}),
    ("solar_forecasts", {}),
    ("ev_test", {"event": "started"}),
    ("alarm_test", {"state": "armed_away"}),
    ("smoke_clear", {}),
    ("forget_learned", {"area_id": "AREA", "what": "brightness"}),
    ("forget_learned", {"area_id": "AREA", "what": "predict"}),
    ("get_debug", {"area_id": "AREA"}),
    ("get_debug", {"area_id": "AREA", "day": 1, "limit": 10, "item": "x"}),
    ("get_debug", {"area_id": "AREA", "page": "settings"}),
    ("get_debug", {"area_id": "AREA", "page": "energy"}),
    ("get_debug", {"area_id": "AREA", "page": "ev"}),
    ("get_debug", {"area_id": "AREA", "page": "alarm"}),
    ("energy_overview", {}),
    ("heating", {}),
    ("heating", {"area_id": "AREA"}),
    ("heating", {"area_id": "AREA", "set": 2}),
    ("energy_overview2", {}),
    ("energy_usage", {}),
    ("energy_usage", {"period": "month", "offset": 1}),
    ("energy_phases", {}),
    ("energy_bill", {}),
    ("energy_bill", {"month": "2026-11"}),
    ("energy_history_fill", {}),
    ("energy_coach", {}),
    ("energy_coach", {"reset": True}),
    ("energy_coach", {"dismiss": "x"}),
    ("energy_coach", {"apply": "x"}),
    ("departure", {}),
    ("departure", {"test": True}),
    ("departure", {"off": True}),
    ("walk", {"area_id": "AREA"}),
    ("walk", {"area_id": "AREA", "forget": True}),
    ("profiles", {"area_id": "AREA"}),
    ("profiles", {"area_id": "AREA", "forget": "x"}),
    ("battery", {}),
    ("battery_sim", {}),
    ("battery_sim", {"days": 7, "sizes": [{"kwh": 5, "kw": 2}]}),
    ("battery_test", {"action": "idle"}),
    ("battery_test", {"action": "charge", "power": 100}),
    ("predict", {"area_id": "AREA"}),
    ("plan", {}),
    ("energy_rules", {}),
    ("energy_rules_preview", {"rule": {}}),
    ("vacuum_start", {"area_id": "AREA"}),
]


@pytest.mark.parametrize(("command", "payload"), COMMANDS, ids=[f"{c}-{i}" for i, (c, _) in enumerate(COMMANDS)])
async def test_command_answers(hass: HomeAssistant, entry, area, command, payload) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": []}])
    handler = getattr(roomcontrol, f"ws_{command}")
    schema = handler._ws_schema  # noqa: SLF001
    msg = {"id": 1, "type": f"{DOMAIN}/{command}", **{k: (area.id if v == "AREA" else v) for k, v in payload.items()}}
    if schema:
        msg = schema(msg)
    connection = MagicMock()
    result = handler(hass, connection, msg)
    if asyncio.iscoroutine(result):
        await result
    await hass.async_block_till_done(wait_background_tasks=True)
    assert connection.send_result.called or connection.send_error.called or connection.send_message.called
