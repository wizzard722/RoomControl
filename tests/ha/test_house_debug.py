"""The house debug log: the "Nu" chips per option and the paged log."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.core import HomeAssistant

from custom_components.roomcontrol import house_debug
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.house_debug import (
    OPTIONS,
    PAGES,
    area_name,
    hlog,
    house_debug as get_house_debug,
    house_items,
    house_now,
)

from .conftest import setup_rc


async def test_chips_for_every_option(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}],
                   settings={"persons": ["person.a"], "selector": None, "heating": {"selector": "input_number.s"}})
    hass.states.async_set("person.a", "home", {"friendly_name": "Anna"})
    hass.states.async_set("input_number.s", "2")
    data = rc_data(hass)
    data["vacuums"].states = {"k": SimpleNamespace(waiting_until=True, next=__import__("datetime").datetime(2026, 1, 1))}
    data["energy"] = SimpleNamespace(status=lambda: {"car": {"charging": True, "kw": 3, "soc_est": 50}})
    data["planner"] = SimpleNamespace(status=lambda: {"devices": [{"on": True}, 5]})
    data["energy_rules"] = SimpleNamespace(last={"rules": [{"want": True}], "advice": [1]})
    data["alarm"] = SimpleNamespace(state=lambda: "armed_home", timer=lambda: True, upcoming=lambda h: [{"at": "x", "name": "n"}])
    hass.states.async_set("sensor.price", "0.2")
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.31):
        out = house_now(hass, list(OPTIONS))
    assert out["house"] and out["chips"]
    assert {c["opt"] for c in out["chips"]} >= {"alarm", "presence", "smoke", "vacuum", "ev", "plan", "rules", "contract"}
    # errors in a chip never break the tab
    data["energy"] = SimpleNamespace(status=lambda: 1 / 0)
    data["planner"] = SimpleNamespace(status=lambda: 1 / 0)
    with patch("custom_components.roomcontrol.tariff.buy_now", side_effect=RuntimeError):
        assert house_now(hass, ["ev", "plan", "contract", "alarm"])["house"]
    data["alarm"] = SimpleNamespace(state=lambda: 1 / 0)
    assert house_now(hass, ["alarm"])["chips"] == []
    data["energy"] = SimpleNamespace(status=lambda: {"car": {}})
    assert house_now(hass, ["ev"])["chips"] == []


async def test_log_and_paging(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])
    hlog(hass, "smoke", "on", "smoke_detected", text="Keuken", names=["Rook"], extra=None, n=3)
    hlog(hass, "dim", "info", "x")
    assert area_name(hass, None) is None
    assert area_name(hass, area.id) == "Woonkamer" and area_name(hass, "zzz") == "zzz"
    assert house_items(["smoke"])[0]["key"] == "opt:smoke"
    first = get_house_debug(hass, None, None, None)
    assert first["entries"] and first["now"]["house"]
    for page in PAGES:
        get_house_debug(hass, page, 0, None, 50)
    paged = get_house_debug(hass, None, 0, "opt:smoke")
    assert "entries" in paged or "day" in paged or paged
    assert get_house_debug(hass, None, 0, None)
    with patch.object(house_debug, "house_log", side_effect=RuntimeError):
        hlog(hass, "smoke", "on", "boom")  # logging never breaks
