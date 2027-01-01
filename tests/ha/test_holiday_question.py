"""The holiday question on the NSPanels: Yes = the holiday schedule today (Christmas and New Year's Eve)."""
from __future__ import annotations

from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry, async_fire_time_changed, async_mock_service)

from homeassistant.components.persistent_notification import _async_get_or_create_notifications
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.const import SIGNAL_CONFIG_UPDATED
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

SWITCH = "switch.roomcontrol_generiek_feestdagschema"
NOTE = "roomcontrol_holiday_question"


class House:
    """A house with two panels (one in the group that is asked) and a holiday schedule; no holiday calendar."""

    def __init__(self, hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory) -> None:
        self.hass, self.entry, self.freezer = hass, entry, freezer
        self.asked: list[dict[str, Any]] = []
        self.selector = async_mock_service(hass, "input_number", "set_value")
        self.panels: dict[str, tuple[str, str]] = {}  # name → (device id, config entry id)
        for name in ("hall", "bed"):
            own = MockConfigEntry(domain="nspanel_easy")
            own.add_to_hass(hass)
            esphome = MockConfigEntry(domain="esphome", data={"device_name": f"nspanel-{name}"})
            esphome.add_to_hass(hass)
            device = dr.async_get(hass).async_get_or_create(config_entry_id=own.entry_id, identifiers={("esphome", name)})
            dr.async_get(hass).async_update_device(device.id, add_config_entry_id=esphome.entry_id)
            er.async_get(hass).async_get_or_create("sensor", "nspanel_easy", name, device_id=device.id, config_entry=own)
            self.panels[name] = (device.id, own.entry_id)
        hass.services.async_register("nspanel_easy", "notify", self._notify)

    def _notify(self, call: ServiceCall) -> None:
        self.asked.append(dict(call.data))

    def settings(self, target: str | None = "g1", holiday_on: bool = True) -> dict[str, Any]:
        return {"alarm_entity": "alarm_control_panel.a", "nspanel": {
                    "on": True, "groups": [{"id": "g1", "name": "Beneden", "panels": ["nspanel_hall"]}], "sources": {"holiday": target}},
                "heating": {"selector": "input_number.house", "holiday_on": holiday_on, "rules": {"disarmed": 1, "holiday": 3}}}

    async def start(self, at: str, **kwargs: Any) -> None:
        await self.hass.config.async_set_time_zone("Europe/Amsterdam")
        self.freezer.move_to(dt_util.parse_datetime(at).replace(tzinfo=dt_util.get_default_time_zone()))
        self.hass.states.async_set("input_number.house", "1", {"min": 1, "max": 5})
        self.hass.states.async_set("alarm_control_panel.a", "disarmed")
        await setup_rc(self.hass, self.entry, settings=self.settings(**kwargs))

    async def to(self, at: str) -> list[dict[str, Any]]:
        """Go to this time; what the panels were sent then."""
        self.asked.clear()
        self.freezer.move_to(dt_util.parse_datetime(at).replace(tzinfo=dt_util.get_default_time_zone()))
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()
        return list(self.asked)

    async def close(self, reason: str, message: str = "feestdagvraag") -> list[dict[str, Any]]:
        self.asked.clear()
        self.hass.bus.async_fire("nspanel_easy_message_closed", {"id": message, "reason": reason})
        await self.hass.async_block_till_done()
        return list(self.asked)

    async def turn(self, on: bool) -> None:
        await self.hass.services.async_call("switch", "turn_on" if on else "turn_off", {"entity_id": SWITCH}, blocking=True)
        await self.hass.async_block_till_done()

    @property
    def switch(self) -> str:
        return self.hass.states.get(SWITCH).state

    @property
    def note(self) -> bool:
        return NOTE in _async_get_or_create_notifications(self.hass)

    @property
    def schedule(self) -> int | None:
        return int(self.selector[-1].data["value"]) if self.selector else None


@pytest.fixture
def house(hass: HomeAssistant, entry, freezer: FrozenDateTimeFactory) -> House:
    hass.config.language = "nl"
    return House(hass, entry, freezer)


async def test_asked_every_hour_until_yes(house: House) -> None:
    await house.start("2027-12-23 22:30")
    assert house.switch == "on" and await house.to("2027-12-23 23:00") == []
    assert await house.to("2027-12-24 00:00") == [] and house.switch == "off"
    assert await house.to("2027-12-24 08:00") == [] and not house.note
    for hour in (9, 10):
        sent = await house.to(f"2027-12-24 {hour:02}:00")
        assert sent == [{  # only the panel of the group, by its own config entry
            "config_entry_id": house.panels["hall"][1], "id": "feestdagvraag", "title": "Feestdagschema aanzetten?",
            "message": "Wil je het feestdagschema voor de verwarming? Ja = aanzetten, OK = niet aanzetten.",
            "action": "Ja", "level": "warning", "timeout": 3600}]
        assert house.note
        for reason in ("timeout", "cleared"):
            assert await house.close(reason) == []  # no answer
        assert await house.close("action", "other") == []
    assert await house.to("2027-12-24 10:30") == []
    assert len(await house.to("2027-12-24 20:00")) == 1 and await house.to("2027-12-24 21:00") == []
    assert house.switch == "off"

    confirm = await house.close("action")
    assert [(c["id"], c["timeout"], c["config_entry_id"]) for c in confirm] == [("feestdagvraag", 10, house.panels["hall"][1])]
    assert house.switch == "on" and not house.note
    assert house.schedule == 3  # the 24th is not in a calendar: Yes makes it a holiday

    assert await house.close("ok") == [] and house.switch == "on"  # OK on the confirmation is no answer
    for day in (25, 26):  # one answer for Christmas
        assert await house.to(f"2027-12-{day} 09:00") == [] and house.switch == "on"
    await house.to("2027-12-27 00:00")
    assert house.switch == "on" and house.schedule == 1  # an ordinary day

    await house.to("2027-12-31 00:00")
    assert house.switch == "off" and len(await house.to("2027-12-31 09:00")) == 1  # a new question
    await house.to("2028-01-01 00:00")
    assert house.switch == "on" and not house.note


async def test_no_keeps_it_off_until_after_christmas(house: House) -> None:
    await house.start("2027-12-24 08:30")
    await house.to("2027-12-24 09:00")
    assert len(await house.close("ok")) == 1
    assert house.switch == "off" and not house.note
    assert await house.to("2027-12-25 09:00") == [] and house.switch == "off"
    await house.to("2027-12-27 00:00")
    assert house.switch == "on"


async def test_the_switch_answers_too(house: House) -> None:
    await house.start("2027-12-24 08:30")
    await house.to("2027-12-24 09:00")
    await house.turn(True)
    assert house.switch == "on" and house.schedule == 3 and not house.note
    assert await house.to("2027-12-24 10:00") == []
    await house.turn(False)  # changed my mind
    assert house.switch == "off" and house.schedule == 1
    assert await house.to("2027-12-24 11:00") == []


async def test_switched_off_before_stays_off_after(house: House) -> None:
    await house.start("2027-12-23 20:30")
    await house.turn(False)
    await house.to("2027-12-24 09:00")
    await house.close("action")
    assert house.switch == "on"
    await house.to("2027-12-27 00:00")
    assert house.switch == "off"


@pytest.mark.parametrize("answer", ["action", "ok", None])
async def test_kept_over_a_reload(hass: HomeAssistant, entry, house: House, answer: str | None) -> None:
    await house.start("2027-12-24 08:30")
    await house.to("2027-12-24 09:00")
    if answer:
        await house.close(answer)
    house.selector.clear()
    hass.states.async_set("input_number.house", "3" if answer == "action" else "1", {"min": 1, "max": 5})
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert house.switch == ("on" if answer == "action" else "off")
    assert {c.data["value"] for c in house.selector} <= {3 if answer == "action" else 1}  # no switching back and forth
    assert len(await house.to("2027-12-24 10:00")) == (0 if answer else 1)
    await house.to("2027-12-27 00:00")
    assert house.switch == "on"


async def test_no_question_without_panels_or_schedule(hass: HomeAssistant, house: House) -> None:
    """Nothing to ask (on): the holiday schedule works as on any holiday."""
    await house.start("2027-12-24 08:30", target="none")
    assert await house.to("2027-12-24 09:00") == [] and house.switch == "on" and not house.note
    for settings, state in ((house.settings(), "off"), (house.settings(holiday_on=False), "on"),
                            (house.settings(), "off"), (house.settings("gone"), "on")):
        rc_data(hass)["settings"] = settings
        async_dispatcher_send(hass, SIGNAL_CONFIG_UPDATED)
        await hass.async_block_till_done()
        assert house.switch == state


async def test_a_panel_that_fails(hass: HomeAssistant, house: House) -> None:
    await house.start("2027-12-24 08:30", target=None)
    tried: list[str] = []

    def broken(call: ServiceCall) -> None:
        tried.append(call.data["config_entry_id"])
        raise RuntimeError("offline")

    hass.services.async_register("nspanel_easy", "notify", broken)
    await house.to("2027-12-24 09:00")
    assert sorted(tried) == sorted(p[1] for p in house.panels.values())  # the other one still gets it
    hass.services.async_remove("nspanel_easy", "notify")
    await house.to("2027-12-24 10:00")
    assert house.note  # Home Assistant still shows it
    await house.turn(True)
    assert house.switch == "on"
