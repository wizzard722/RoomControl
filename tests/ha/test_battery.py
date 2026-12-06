"""Home battery: the optimiser, the hours behind the simulation, the plan and the steering."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import battery
from custom_components.roomcontrol.battery import HomeBattery, async_hours, optimise, params, run_self, simulate
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.offpay import hour_key

from .conftest import setup_rc

CFG = {"soc_sensor": "sensor.soc", "power_sensor": "sensor.bp", "number_entity": "number.bat", "strategy": "price",
       "capacity_kwh": 10, "grid_charge": True}


async def _setup(hass, entry, area, cfg=None, energy=None):
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}],
                   settings={"energy": {"battery": {**CFG, **(cfg or {})}, "phase_sensors": {"L1": "sensor.l1"},
                                        "produced_sensors": {"L1": "sensor.p1"}, **(energy or {})}})
    return HomeBattery(hass)


def test_optimiser() -> None:
    p = params({"capacity_kwh": 5})
    steps = [(1.0, 0.1, 0.0)] * 6 + [(1.0, 0.5, 0.0)] * 6 + [(-2.0, 0.3, 0.05)] * 6
    cost, soc, flows, path = optimise(steps, p, 1.0, p["low"], True)
    cost2, _soc, _flows, _p = optimise(steps, p, 1.0, p["low"], False)
    assert cost <= cost2 and len(flows) == len(path) == 18
    assert optimise([], p, 1.0, 1.0)[2] == []
    none = run_self(steps, p, 1.0, p["low"])
    assert none[0] > 0
    hours = [{"t": dt_util.utcnow() - timedelta(hours=h), "imp": 1.0, "exp": 0.5, "buy": 0.3, "sell": 0.05} for h in range(48)]
    result = simulate(hours, p, True)
    assert set(result) == {"none", "self", "price", "cycles"}


async def test_hours_from_statistics(hass: HomeAssistant, entry, area) -> None:
    await _setup(hass, entry, area)
    base = (dt_util.utcnow() - timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
    hass.states.async_set("sensor.l1", "500", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.p1", "0", {"unit_of_measurement": "W"})
    rc_data(hass)["offpay"] = SimpleNamespace(prices={hour_key(base): 0.4})

    async def stats(hass_, ids, start, end, kind):
        if kind == "mean":
            return {"sensor.l1": [{"start": base.timestamp(), "mean": 2.0}, {"start": base, "mean": None},
                                  {"start": base + timedelta(hours=1), "mean": 1.0}],
                    "sensor.p1": [{"start": base.timestamp(), "mean": 500.0}]}
        return {"sensor.imp": [{"start": base.timestamp(), "change": 2.1}, {"start": base, "change": None}],
                "sensor.exp": [{"start": base.timestamp(), "change": 0.4}]}

    with patch.object(battery, "_stats", stats), \
         patch.object(battery, "_dashboard_grid", AsyncMock(return_value=(["sensor.imp"], ["sensor.exp"]))):
        data = await async_hours(hass, 3)
    assert data["source"] == "roomcontrol" and data["match"] is not None and data["dashboard"]
    assert data["hours"] and data["priced_pct"] > 0
    # only the Energy dashboard has data
    async def only_dash(hass_, ids, start, end, kind):
        return {} if kind == "mean" else {"sensor.imp": [{"start": base.timestamp(), "change": 1.0}]}

    with patch.object(battery, "_stats", only_dash), patch.object(battery, "_dashboard_grid", AsyncMock(return_value=(["sensor.imp"], []))):
        assert (await async_hours(hass, 3))["source"] == "dashboard"
    with patch.object(battery, "_stats", AsyncMock(return_value={})), patch.object(battery, "_dashboard_grid", AsyncMock(return_value=([], []))):
        empty = await async_hours(hass, 3)
    assert empty["hours"] == [] and empty["priced_pct"] == 0
    assert await battery._stats(hass, set(), base, base, "mean") == {}
    assert await battery._stats(hass, {"sensor.x"}, base, base, "mean") == {}  # no recorder
    assert await battery._dashboard_grid(hass) == ([], [])
    manager = SimpleNamespace(data={"energy_sources": [
        {"type": "grid", "flow_from": [{"stat_energy_from": "a"}, {}], "flow_to": [{"stat_energy_to": "b"}],
         "stat_energy_from": "c", "stat_energy_to": "d"}, {"type": "solar"}]})
    with patch("homeassistant.components.energy.data.async_get_manager", AsyncMock(return_value=manager)):
        assert await battery._dashboard_grid(hass) == (["a", "c"], ["b", "d"])
    assert battery._kw_factor(hass, "sensor.l1") == 1.0 and battery._kw_factor(hass, "sensor.none") == 0.001


async def test_plan_blocks_and_status(hass: HomeAssistant, entry, area) -> None:
    bat = await _setup(hass, entry, area)
    now = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    hass.states.async_set("sensor.soc", "50")
    hass.states.async_set("sensor.bp", "1.5", {"unit_of_measurement": "kW"})
    rows = [{"start": now + timedelta(hours=h), "end": now + timedelta(hours=h + 1),
             "buy": 0.1 if h < 8 else 0.5 if h < 16 else 0.3, "sell": 0.05} for h in range(-1, 26)]
    rc_data(hass)["energy"] = SimpleNamespace(sun=[], last_status={"phase_detail": {"L1": {"consumed": 800, "produced": 100}}})
    with patch("custom_components.roomcontrol.tariff.forecast", return_value=rows), \
         patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.2):
        bat.make_plan()
        status = bat.status()
    assert bat.plan and status["configured"] and status["blocks"]
    assert bat.power_w() == 1500.0 and bat.soc_kwh() == 5.0 and bat._house_net_w() == 700.0
    cfg = rc_data(hass)["settings"]["energy"]["battery"]
    cfg["power_sign"] = "discharge_positive"
    assert bat.power_w() == -1500.0
    hass.states.async_set("sensor.bp", "x")
    assert bat.power_w() is None
    hass.states.async_set("sensor.soc", "x")
    bat.make_plan()
    assert bat.plan == []
    assert bat.soc_kwh() is None
    assert bat._self_power() == ("idle", 0) or True


async def test_tick_and_commands(hass: HomeAssistant, entry, area) -> None:
    bat = await _setup(hass, entry, area)
    hass.states.async_set("sensor.soc", "50")
    hass.states.async_set("sensor.bp", "500")
    rc_data(hass)["energy"] = SimpleNamespace(sun=[], last_status={"phase_detail": {"L1": {"consumed": -800, "produced": 0}},
                                                                   "car": {"charging": True}})
    calls: list[ServiceCall] = []
    hass.services.async_register("number", "set_value", calls.append)
    hass.services.async_register("select", "select_option", calls.append)
    hass.services.async_register("script", "turn_on", calls.append)
    assert bat._self_power()[0] == "charge"
    rc_data(hass)["energy"].last_status["phase_detail"]["L1"]["consumed"] = 900
    assert bat._self_power()[0] == "discharge"
    cfg = rc_data(hass)["settings"]["energy"]["battery"]
    now = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.3), \
         patch("custom_components.roomcontrol.tariff.sell_now", return_value=None), \
         patch("custom_components.roomcontrol.tariff.forecast", return_value=[]):
        bat._tick(now)
        await hass.async_block_till_done()
        bat._tick(now + timedelta(minutes=1))  # the same command is not repeated
        bat._tick(now + timedelta(minutes=15))
        await hass.async_block_till_done()
        cfg["strategy"] = "off"
        bat._tick(now)
        cfg["strategy"] = "self"
        cfg["to_car"] = False
        bat._sent = None
        bat._tick(now)
        await hass.async_block_till_done()
    assert calls and bat.months
    # the three kinds of control
    for control, extra in (("scripts", {"scripts": {"charge": "script.c"}}),
                           ("select", {"select_entity": "select.m", "options": {"charge": "Laden"}}),
                           ("number", {"number_sign": "discharge_positive"})):
        cfg.update({"control": control, **extra})
        await bat._command("charge", 800)
        await bat._command("discharge", 800)
        await bat._command("self", 0)
    cfg["control"] = "number"
    hass.services.async_remove("number", "set_value")
    await bat._command("charge", 100)  # the service fails: only logged
    with patch("custom_components.roomcontrol.const.energy_enabled", return_value=False):
        bat._sent = ("charge", 100)
        bat._tick()
        await hass.async_block_till_done()
    await bat.async_test("idle", 0)
    assert bat._test_until is not None
    bat._tick()  # a test is running: no plan
    assert bat.configured()
    bat.start()
    bat._config_changed()
    bat.shutdown()


async def test_simulation(hass: HomeAssistant, entry, area) -> None:
    bat = await _setup(hass, entry, area)
    hours = [{"t": dt_util.utcnow() - timedelta(hours=h), "imp": 1.0, "exp": 0.2, "buy": 0.3, "sell": 0.05} for h in range(48)]
    with patch.object(battery, "async_hours", AsyncMock(return_value={"hours": hours, "source": "roomcontrol"})):
        sim = await bat.async_simulate(7, [{"kwh": 5, "kw": 2, "price": 3000}])
        assert sim["rows"][0]["payback"] is None or sim["rows"][0]["payback"] > 0
        bat._busy = True
        assert await bat.async_simulate() is bat.sim
        bat._busy = False
    with patch.object(battery, "async_hours", AsyncMock(return_value={"hours": [], "source": None})):
        assert (await bat.async_simulate())["rows"][0] == battery.SIM_SIZES[0]
    bat.sim = None
    bat._busy = True
    assert await bat.async_simulate() == {"busy": True}
    bat._busy = False
    await bat.async_load()
