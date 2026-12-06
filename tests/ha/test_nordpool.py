"""Nord Pool prices: finding the sensor and fetching the day's prices."""
from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import nordpool_prices as NP
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


async def test_nordpool_fetch(hass: HomeAssistant, entry, area) -> None:
    np_entry = MockConfigEntry(domain="nordpool", title="Nord Pool NL")
    np_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    current = registry.async_get_or_create("sensor", "nordpool", "NL-current_price", config_entry=np_entry, suggested_object_id="nl_price")
    registry.async_get_or_create("sensor", "nordpool", "NL-raw", config_entry=np_entry, suggested_object_id="nl_raw")
    registry.async_get_or_create("sensor", "other", "x", suggested_object_id="other")
    hass.states.async_set(current.entity_id, "0.1", {})
    hass.states.async_set("sensor.nl_raw", "0.1", {"raw_today": [{"x": 1}]})
    assert NP.services(hass) == [{"id": np_entry.entry_id, "title": "Nord Pool NL"}]
    assert NP.find_sensor(hass) == "sensor.nl_raw" and NP.find_sensor(hass, "other") is None
    hass.states.async_remove("sensor.nl_raw")
    assert NP.find_sensor(hass, np_entry.entry_id) == current.entity_id
    assert NP.is_builtin(hass, current.entity_id) and not NP.is_builtin(hass, "sensor.zzz")
    assert NP.cached_rows(hass, None) == []
    today = dt_util.as_local(dt_util.utcnow()).date()
    seen: list[ServiceCall] = []

    def prices(call: ServiceCall) -> dict:
        seen.append(call)
        day = dt_util.parse_date(call.data["date"])
        if day != today:
            raise RuntimeError("not published")
        start = dt_util.start_of_local_day(day)
        rows = [{"start": (start + timedelta(hours=h)).isoformat(), "end": (start + timedelta(hours=h + 1)).isoformat(), "price": 100000 + h}
                for h in range(24)]
        return {"NL": [*rows, "junk", {"start": "bad", "end": "bad", "price": 1}, {"start": rows[0]["start"], "end": rows[0]["end"], "price": "x"}]}

    hass.services.async_register("nordpool", "get_prices_for_date", prices, supports_response=SupportsResponse.ONLY)
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}])
    fetcher = NP.NordPoolPrices(hass)
    with patch("custom_components.roomcontrol.tariff.market_sensor", return_value=current.entity_id):
        fetcher._tick()  # noqa: SLF001
        await hass.async_block_till_done()
        assert NP.cached_rows(hass, current.entity_id)
        fetcher._tick()  # noqa: SLF001  (cached: nothing to do)
        rc_data(hass)["nordpool_cache"][current.entity_id]["at"] = dt_util.utcnow() - timedelta(hours=3)
        fetcher._tick()  # noqa: SLF001
        await hass.async_block_till_done()
        # nothing published at all: the call fails for today as well
        rc_data(hass)["nordpool_cache"].clear()
        hass.services.async_remove("nordpool", "get_prices_for_date")

        def broken(call: ServiceCall) -> dict:
            raise RuntimeError("offline")

        hass.services.async_register("nordpool", "get_prices_for_date", broken, supports_response=SupportsResponse.ONLY)
        fetcher._tick()  # noqa: SLF001
        await hass.async_block_till_done()
    with patch("custom_components.roomcontrol.tariff.market_sensor", return_value=None):
        fetcher._tick()  # noqa: SLF001
    fetcher.shutdown()
    assert seen
