"""Diagnostics: everything needed to help, with names redacted."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.roomcontrol.diagnostics import async_get_config_entry_diagnostics

from .conftest import setup_rc


async def test_diagnostics(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("light.a", "off")
    rooms = [{"area_id": area.id, "lights": [{"entity_id": "light.a"}],
              "groups": [{"id": "g1", "name": "Leeslamp", "lights": ["light.a"]}]}]
    await setup_rc(hass, entry, rooms=rooms, settings={"persons": ["person.paul"], "alarm": {"code": "1234"}})
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["loaded"] is True
    assert diag["rooms"] == 1
    assert diag["room_config"][0]["groups"][0]["name"] == "**REDACTED**"
    assert diag["settings"]["persons"] == "**REDACTED**"
    assert diag["settings"]["alarm"]["code"] == "**REDACTED**"
    assert diag["controllers"]["clocks"] is True
    assert area.id in diag["room_state"]
    assert "error" not in diag["room_state"][area.id]
    assert isinstance(diag["room_log"][area.id], list)
    assert isinstance(diag["house_log"], list)
    assert "1234" not in str(diag)
