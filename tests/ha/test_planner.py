"""The planner: cheap or clean hours for the car and the switches, switching, sun mode and failures."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import planner as PL
from custom_components.roomcontrol import rooms as RM
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc


class Learner:
    def __init__(self, d: dict[str, Any]) -> None:
        self.data = d


class Learning:
    def __init__(self) -> None:
        self.learners = {"keuken|switch:switch.boiler": Learner({"run_w": 2000, "cycles": [{"min": 40, "kwh": 1.3}] * 10}),
                         "keuken|switch:switch.vaat": Learner({"run_w": 900, "cycles": [{"min": 150, "kwh": 1.1}] * 6}),
                         "keuken|switch:switch.pomp": Learner({"run_w": 300, "cycles": [{"min": 20, "kwh": 0.1}] * 6})}
        self.names = {k: k.split(":")[1] for k in self.learners}


class Offpay:
    def __init__(self) -> None:
        self.learning = Learning()

    def switches(self) -> dict[str, str]:
        return {"keuken|switch:switch.boiler": "switch.boiler", "keuken|switch:switch.vaat": "switch.vaat",
                "keuken|switch:switch.pomp": "switch.pomp"}

    def kind(self, key: str) -> tuple[str, bool]:
        return ("warm" if "boiler" in key else "timer" if "pomp" in key else "task"), False


class Energy:
    sun: list = []
    sessions = [{"kwh": 4.0}, {"kwh": 5.0}, {"kwh": 4.5}]
    last_status: dict[str, Any] = {"car": {"charging": False, "soc_est": 40}, "phase_detail": {"L1": {"consumed": 300, "produced": 0}}}


async def test_planner_day(hass: HomeAssistant, entry, area) -> None:
    calls: list[tuple[str, str]] = []
    fail: list[str] = []

    def handler(service: str):
        def inner(call: ServiceCall) -> None:
            ids = call.data["entity_id"]
            if ids in fail:
                raise RuntimeError("device offline")
            calls.append((service, ids))
            hass.states.async_set(ids, "on" if service == "turn_on" else "off")
        return inner

    def set_value(call: ServiceCall) -> None:
        calls.append(("set_value", call.data["entity_id"]))
        hass.states.async_set(call.data["entity_id"], str(call.data["value"]), {"min": 0, "max": 16})

    hass.services.async_register("number", "set_value", set_value)
    for entity in ("switch.lader", "switch.boiler", "switch.vaat", "switch.pomp"):
        hass.states.async_set(entity, "on")
    hass.states.async_set("number.amps", "0", {"min": 0, "max": 16})
    now = dt_util.utcnow().replace(second=0, microsecond=0)
    base = now.replace(minute=0)
    prices = [0.30] * 30
    prices[3], prices[4], prices[10] = 0.10, 0.12, 0.28
    forecast = [{"datetime": (base + timedelta(hours=i)).isoformat(), "electricity_price": int(p * 1e7)} for i, p in enumerate(prices)]
    hass.states.async_set("sensor.zp", "3000000", {"forecast": forecast})
    co2 = [{"datetime": (base + timedelta(hours=i)).isoformat(), "carbon_intensity": 80 if i in (10, 11) else 400} for i in range(30)]
    co2.append({"datetime": "bad", "carbon_intensity": 1})
    co2.append("junk")  # type: ignore[arg-type]
    hass.states.async_set("sensor.co2", "350", {"forecast": co2, "unit_of_measurement": "gCO2eq/kWh"})
    ready = dt_util.as_local(base + timedelta(hours=20)).strftime("%H:%M")
    energy = {"price_sensor": "sensor.zp", "charger_room": "tuin", "charger_entity": "switch.lader", "charger_max_kw": 3.7, "co2_sensor": "sensor.co2",
              "plan": {"car": {"mode": "cheap", "ready": ready},
                       "sw:switch.boiler": {"planned": True, "kind": "warm", "mode": "cheap", "ready": ready, "hours": 2, "need_ok": [ready] * 7},
                       "sw:switch.vaat": {"planned": True, "kind": "task", "need_ok": [ready] * 7},
                       "sw:switch.pomp": {"planned": True, "kind": "timer", "ready": "bad", "need_ok": [ready] * 7}}}
    rooms = [{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"], "switches": [{"entity_id": "switch.boiler"}]}]
    await setup_rc(hass, entry, rooms=rooms, settings={"energy": energy})
    for service in ("turn_on", "turn_off"):
        hass.services.async_register("switch", service, handler(service))

    data = rc_data(hass)
    energy = data["settings"]["energy"]
    data["rooms"] = [{"area_id": "keuken", "switches": [{"entity_id": "switch.boiler"}, {"entity_id": "switch.vaat"}, {"entity_id": "switch.pomp"},
                                                      {"entity_id": "switch.tv"}, {"entity_id": "switch.koel", "may_off": False}]}]
    data["offpay"], data["energy"] = Offpay(), Energy()
    with patch.object(RM, "managed_areas", lambda h: {"keuken"}):
        planner = PL.Planner(hass)
        await planner.async_load()
        planner.plan()
        assert planner.plans["car"]["device"]["kwh"] > 0
        for mode in ("co2", "both", "price"):
            energy["plan_on"] = mode
            planner.plan()
        energy["plan_on"] = "co2"
        energy.pop("co2_sensor")
        planner.plan()
        energy["co2_sensor"] = "sensor.co2"
        energy["plan_on"] = "price"
        planner.plan()
        planner._tick()  # noqa: SLF001
        await hass.async_block_till_done()
        t_in = base + timedelta(hours=3, minutes=20)
        with patch.object(PL.dt_util, "utcnow", return_value=t_in):
            planner._tick()  # noqa: SLF001
            await hass.async_block_till_done()
        # a device that cannot be switched: logged, not fatal
        fail.append("switch.boiler")
        hass.states.async_set("switch.boiler", "off")
        planner._switched.clear()  # noqa: SLF001
        with patch.object(PL.dt_util, "utcnow", return_value=t_in + timedelta(minutes=40)):
            planner._tick()  # noqa: SLF001
            await hass.async_block_till_done()
        fail.clear()
        # the car is still charging at the end of the block
        data["energy"].last_status = {"car": {"charging": True}, "phase_detail": {}}
        with patch.object(PL.dt_util, "utcnow", return_value=base + timedelta(hours=6)):
            planner._tick()  # noqa: SLF001
            await hass.async_block_till_done()
        data["energy"].last_status = {"car": {"charging": False}, "phase_detail": {}}
        with patch.object(PL.dt_util, "utcnow", return_value=base + timedelta(hours=6, minutes=5)):
            planner._tick()  # noqa: SLF001
            await hass.async_block_till_done()
        status = planner.status()
        assert status["rows"] and status["devices"]
        # sun mode: the boiler follows the surplus
        energy["plan"]["sw:switch.boiler"] = {"planned": True, "kind": "warm", "mode": "sun", "need_ok": [ready] * 7}
        planner.done.clear()
        planner._running.clear()  # noqa: SLF001
        planner._want.clear()  # noqa: SLF001
        planner._switched.clear()  # noqa: SLF001
        planner.plan()
        data["energy"].last_status = {"car": {}, "phase_detail": {"L1": {"consumed": 200, "produced": 1500}}}
        hass.states.async_set("switch.boiler", "off")
        planner._tick()  # noqa: SLF001
        for minute in range(16):
            with patch.object(PL.dt_util, "utcnow", return_value=now + timedelta(minutes=minute)):
                planner._tick()  # noqa: SLF001
        await hass.async_block_till_done()
        # a number entity as the charger, then everything released
        energy["charger_entity"] = "number.amps"
        planner.plan()
        planner._tick()  # noqa: SLF001
        await hass.async_block_till_done()
        planner._release()  # noqa: SLF001
        planner.shutdown()
    assert calls
