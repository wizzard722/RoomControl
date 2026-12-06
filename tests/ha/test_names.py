"""Entity names are translated; entity IDs keep the Dutch names they always had."""
from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant

from .conftest import setup_rc


ROOMS = lambda area_id: [{  # noqa: E731
    "area_id": area_id,
    "lights": [{"entity_id": "light.a"}],
    "groups": [{"id": "g1", "name": "", "lights": ["light.a"]}, {"id": "g2", "name": "Leeslamp", "lights": ["light.a"]}],
    "fans": ["fan.f"],
    "covers": ["cover.c"],
}]

EXPECTED = {
    "en": {
        "cover.roomcontrol_woonkamer_gordijnen": "Woonkamer Curtains",
        "fan.roomcontrol_woonkamer_ventilator": "Woonkamer Fan",
        "light.roomcontrol_woonkamer_groep_1": "Woonkamer Group 1",
        "light.roomcontrol_woonkamer_leeslamp": "Woonkamer Leeslamp",
        "notify.roomcontrol_generiek_omroepen": "General Announce",
        "switch.roomcontrol_generiek_alles_dim": "General All dim",
        "switch.roomcontrol_generiek_vakantie": "General Vacation",
        "switch.roomcontrol_generiek_verlof": "General Leave",
        "switch.roomcontrol_woonkamer_dim": "Woonkamer Dim",
    },
    "nl": {
        "cover.roomcontrol_woonkamer_gordijnen": "Woonkamer Gordijnen",
        "fan.roomcontrol_woonkamer_ventilator": "Woonkamer Ventilator",
        "light.roomcontrol_woonkamer_groep_1": "Woonkamer Groep 1",
        "notify.roomcontrol_generiek_omroepen": "Generiek Omroepen",
        "switch.roomcontrol_generiek_alles_dim": "Generiek Alles dim",
        "switch.roomcontrol_generiek_vakantie": "Generiek Vakantie",
    },
}


@pytest.mark.parametrize("language", ["en", "nl"])
async def test_translated_names_stable_ids(hass: HomeAssistant, entry, area, language: str) -> None:
    hass.config.language = language
    for entity_id, state in (("light.a", "off"), ("fan.f", "off"), ("cover.c", "closed")):
        hass.states.async_set(entity_id, state)
    await setup_rc(hass, entry, rooms=ROOMS(area.id))
    for entity_id, name in EXPECTED[language].items():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.name == name


async def test_custom_names_win(hass: HomeAssistant, entry, area) -> None:
    hass.states.async_set("fan.f", "off")
    room = {**ROOMS(area.id)[0], "fans_name": "Plafondfan", "covers_name": "Rolluiken"}
    await setup_rc(hass, entry, rooms=[room])
    assert hass.states.get("fan.roomcontrol_woonkamer_plafondfan").name == "Woonkamer Plafondfan"
    assert hass.states.get("cover.roomcontrol_woonkamer_rolluiken").name == "Woonkamer Rolluiken"
