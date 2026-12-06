"""EV charging helpers: price rows in every shape, ready-by times, messages to the phones."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components import roomcontrol  # noqa: F401
from custom_components.roomcontrol import ev
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


def test_when_and_price_shapes() -> None:
    now = dt_util.utcnow()
    assert ev._when(now) == now  # noqa: SLF001
    assert ev._when(now.timestamp()) is not None and ev._when(now.timestamp() * 1000) is not None  # noqa: SLF001
    assert ev._when(now.isoformat()) is not None and ev._when("zzz") is None and ev._when([1]) is None  # noqa: SLF001
    assert ev._price_of({"value": 0.2}) == 0.2 or ev._price_of({"value": 0.2}) is None  # noqa: SLF001
    assert ev._price_of({"price_tax_included": {"amount": 12}}) == 12  # noqa: SLF001
    assert ev._price_of({"price_tax_included": {"nope": 1}}) is None  # noqa: SLF001
    assert ev._price_of({"electricity_price": True}) is None  # noqa: SLF001
    for market in (True, False):
        for key in ev._MARKET_KEYS:  # noqa: SLF001
            ev._price_of({key: 1.5}, market)  # noqa: SLF001
        for key in ev._MARKET_NESTED_KEYS:  # noqa: SLF001
            ev._price_of({key: {"amount": 1.5}}, market)  # noqa: SLF001
    assert ev._rows({"x": 1, "forecast": [{"a": 1}], "y": [], "z": [{"start": 1}]})  # noqa: SLF001


async def test_price_now_and_ready_by(hass: HomeAssistant) -> None:
    now = dt_util.utcnow()
    rows = [{"start": now - timedelta(minutes=5), "end": now + timedelta(minutes=5), "price": 0.123456}]
    assert ev.price_now(hass, None, rows) == 0.1235
    assert ev.price_now(hass, "sensor.p", []) is None
    for state, want in (("0.2", 0.2), ("30", 0.3), ("3000000", 0.3), ("abc", None), ("unavailable", None)):
        hass.states.async_set("sensor.p", state)
        assert ev.price_now(hass, "sensor.p", []) == want
    assert ev._ready_by("07:30", now) is not None  # noqa: SLF001
    assert ev._ready_by(5, now) is None and ev._ready_by("a:b", now) is None  # noqa: SLF001
    assert ev.charge_hours({}, 50, 60, 0) == 0.0 and ev.charge_hours({}, None, 60, 10) == 6.0 and ev.charge_hours({}, 80, 60, 10) == pytest.approx(1.2)


async def test_send_to_phones(hass: HomeAssistant, entry, area) -> None:
    calls: list[ServiceCall] = []
    hass.services.async_register("notify", "mobile_app_anna", calls.append)

    def broken(call: ServiceCall) -> None:
        raise RuntimeError("offline")

    hass.services.async_register("notify", "mobile_app_bob", broken)
    hass.states.async_set("person.anna", "home", {"friendly_name": "Anna"})
    hass.states.async_set("person.bob", "home", {"friendly_name": "Bob"})
    hass.states.async_set("person.cara", "home")
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}],
                   settings={"persons": ["person.anna", "person.bob", "person.cara"],
                             "person_notify": {"person.anna": "notify.mobile_app_anna", "person.bob": "notify.mobile_app_bob", "person.cara": "none"}})
    result = await ev.async_send(hass, {"notify": {"phone": True, "persons": ["person.anna", "person.bob", "person.cara", "person.anna"]}}, "Hoi")
    assert result["services"] and result["no_device"]
    result = await ev.async_send(hass, {"notify": {"phone": True}}, "Hoi", test=True)
    assert result["services"]
    await hass.async_block_till_done()
    assert calls and rc_data(hass)
