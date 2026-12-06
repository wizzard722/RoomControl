"""WashData (ha_washdata) as a source: linking, status, runs, done message, planning and rules."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import planner as PL
from custom_components.roomcontrol import rooms as RM
from custom_components.roomcontrol import washdata as WD
from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.device_watch import DeviceWatch
from custom_components.roomcontrol.energy_rules import EnergyRules

KEY = "keuken|switch:switch.vaat"


def _wd_entry(hass: HomeAssistant, title: str, sensor: str, options: dict[str, Any] | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=WD.WD_DOMAIN, title=title, data={"power_sensor": sensor, "device_type": "dishwasher"},
                            options=options or {})
    entry.add_to_hass(hass)
    return entry


def _entities(hass: HomeAssistant, entry: MockConfigEntry, slug: str) -> dict[str, str]:
    reg = er.async_get(hass)
    out = {}
    for name, key in WD.KEYS.items():
        domain = "binary_sensor" if name == "running" else "sensor"
        ent = reg.async_get_or_create(domain, WD.WD_DOMAIN, f"{entry.entry_id}_{key}", config_entry=entry,
                                      suggested_object_id=f"{slug}_{key}")
        out[name] = ent.entity_id
    return out


class Learning:
    def __init__(self) -> None:
        self.sensors = {KEY: "sensor.vaat_w"}
        self.names = {KEY: "Vaatwasser"}
        self.learners: dict[str, Any] = {}


async def test_devices_status_and_runs(hass: HomeAssistant) -> None:
    data = rc_data(hass)
    data["device_learning"] = Learning()  # type: ignore[typeddict-item]
    vaat = _wd_entry(hass, "Vaatwasser", "sensor.vaat_w", {"notify_finish_services": ["notify.x"]})
    was = _wd_entry(hass, "Wasmachine", "sensor.was_w")
    _wd_entry(hass, "Kapot", 5)  # type: ignore[arg-type]  # no usable power sensor
    ev = _entities(hass, vaat, "vaat")
    ew = _entities(hass, was, "was")
    # The washing machine's area comes from its WashData device.
    area = ar.async_get(hass).async_create("Bijkeuken")
    dr.async_get(hass).async_get_or_create(config_entry_id=was.entry_id, identifiers={(WD.WD_DOMAIN, was.entry_id)})
    dev = dr.async_get(hass).async_get_device(identifiers={(WD.WD_DOMAIN, was.entry_id)})
    assert dev is not None
    dr.async_get(hass).async_update_device(dev.id, area_id=area.id)

    S = hass.states.async_set
    S(ev["state"], "running")
    S(ev["program"], "Eco 50")
    S(ev["remaining"], "35")
    S(ev["progress"], "62.4")
    S(ev["phase"], "Spoelen")
    S(ev["last_min"], "180")
    S(ev["last_kwh"], "0.9")
    S(ew["state"], "delay_wait")
    S(ew["program"], "detecting...")
    S(ew["phase"], "unknown")
    S(ew["remaining"], "nan")

    wd = WD.WashData(hass)
    await wd.async_load()
    data["washdata"] = wd
    wd.start()
    devs = {d["name"]: d for d in wd.devices()}
    v, w = devs["Vaatwasser"], devs["Wasmachine"]
    assert v["key"] == KEY and v["area"] == "keuken" and v["running"] and v["program"] == "Eco 50"
    assert v["remaining_min"] == 35 and v["progress"] == 62 and v["phase"] == "Spoelen" and v["ends_at"]
    assert v["notifies"] and v["hours"] == 3.0 and v["kwh"] == 0.9 and v["last"] is None
    assert w["key"] is None and w["area"] == area.id and w["waiting"] and not w["running"]
    assert w["program"] is None and w["phase"] is None and w["remaining_min"] is None
    assert devs["Kapot"]["sensor"] is None and devs["Kapot"]["state"] == "unknown"
    assert wd.keys() == {KEY} and wd.running(KEY) and not wd.running(None) and wd.for_key(None) is None
    assert len(wd.status()) == 3

    # A program starts and ends: noted, remembered, no RoomControl message (WashData sends one).
    sent: list[tuple[str, dict[str, Any]]] = []
    data["device_watch"] = SimpleNamespace(washdata_done=lambda k, r: sent.append((k, r)))  # type: ignore[typeddict-item]
    light = SimpleNamespace(_debug=[])
    data["entities"] = {"keuken": light}  # type: ignore[typeddict-item]
    hass.bus.async_fire(WD.EVENT_STARTED, {"entry_id": vaat.entry_id, "program": "Eco 50"})
    hass.bus.async_fire(WD.EVENT_STARTED, {"entry_id": "nope"})
    hass.bus.async_fire(WD.EVENT_ENDED, {"entry_id": vaat.entry_id, "program": "Eco 50", "duration": 9000,
                                         "cycle_data": {"energy_wh": 1100}})
    hass.bus.async_fire(WD.EVENT_ENDED, {"entry_id": "nope"})
    await hass.async_block_till_done()
    assert [e["reason"] for e in light._debug] == ["washdata_start", "washdata_done"]
    assert wd.runs[vaat.entry_id][-1]["kwh"] == 1.1 and not sent
    assert wd.figures(vaat.entry_id) == {"hours": 2.5, "kwh": 1.1}

    # Without its own notification RoomControl sends it; a too short run is not remembered.
    hass.config_entries.async_update_entry(vaat, options={})
    hass.bus.async_fire(WD.EVENT_ENDED, {"entry_id": vaat.entry_id, "program": "unknown", "cycle_data": {"duration": 30}})
    await hass.async_block_till_done()
    assert sent and sent[0][0] == KEY and sent[0][1]["program"] is None
    assert len(wd.runs[vaat.entry_id]) == 1
    # Runs come back after a restart.
    await wd._store.async_save({"runs": wd.runs})  # noqa: SLF001
    wd2 = WD.WashData(hass)
    await wd2.async_load()
    assert wd2.runs == wd.runs
    wd.shutdown()
    assert WD._median([1.0, 3.0]) == 2.0 and WD._median([]) is None  # noqa: SLF001


async def test_area_from_power_sensor(hass: HomeAssistant) -> None:
    area = ar.async_get(hass).async_create("Zolder")
    entry = _wd_entry(hass, "Droger", "sensor.droger_w")
    reg = er.async_get(hass)
    ent = reg.async_get_or_create("sensor", "test", "droger", suggested_object_id="droger_w")
    assert WD._area(hass, entry.entry_id, ent.entity_id) is None  # noqa: SLF001
    reg.async_update_entity(ent.entity_id, area_id=area.id)
    assert WD._area(hass, entry.entry_id, ent.entity_id) == area.id  # noqa: SLF001
    other = MockConfigEntry(domain="test")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("test", "d")})
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    ent2 = reg.async_get_or_create("sensor", "test", "droger2", device_id=device.id)
    assert WD._area(hass, entry.entry_id, ent2.entity_id) == area.id  # noqa: SLF001
    assert WD._area(hass, entry.entry_id, "sensor.none") is None  # noqa: SLF001


async def test_done_message_with_program(hass: HomeAssistant) -> None:
    data = rc_data(hass)
    data["rooms"] = [{"area_id": "keuken", "power": {"switch:switch.vaat": {"watch": {"done": True}}}}]  # type: ignore[typeddict-item]
    data["settings"] = {"energy_enabled": True}  # type: ignore[typeddict-item]
    learning = Learning()
    watch = DeviceWatch(hass, learning)
    sent: list[str] = []
    with patch("custom_components.roomcontrol.device_watch.anyone_home", return_value=True), \
            patch.object(DeviceWatch, "_send", lambda self, key, kind, msg: sent.append(msg)), \
            patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.25):
        watch.washdata_done(KEY, {"program": "Eco 50", "kwh": 1.2})
        watch.washdata_done(KEY, {"program": None, "kwh": None})
        # RoomControl's own end of a run is skipped for a WashData device.
        data["washdata"] = SimpleNamespace(keys=lambda: {KEY})  # type: ignore[typeddict-item]
        watch.run_done(KEY, {"kwh": 1.0})
    assert sent[0].endswith("(Eco 50 · 1.2 kWh · € 0.30).") and sent[1] == "Vaatwasser is done."
    assert len(sent) == 2


async def test_planner_and_rules_use_washdata(hass: HomeAssistant) -> None:
    data = rc_data(hass)
    data["rooms"] = [{"area_id": "keuken", "switches": [{"entity_id": "switch.vaat"}]}]  # type: ignore[typeddict-item]
    hass.states.async_set("switch.vaat", "on")
    dev = {"key": KEY, "entry_id": "e1", "running": True, "hours": 2.5, "kwh": 1.1}
    data["washdata"] = SimpleNamespace(devices=lambda: [dev, {"key": None, "running": True}],  # type: ignore[typeddict-item]
                                       status=lambda: [dev], running=lambda key: key == KEY and dev["running"])
    learners = {KEY: SimpleNamespace(data={"run_w": 900, "cycles": [{"min": 150, "kwh": 1.4}] * 3})}
    data["offpay"] = SimpleNamespace(learning=SimpleNamespace(learners=learners),  # type: ignore[typeddict-item]
                                     kind=lambda key: ("task", False))
    data["settings"] = {"energy": {"plan": {"sw:switch.vaat": {"planned": True, "kind": "task"}}}}  # type: ignore[typeddict-item]
    with patch.object(RM, "managed_areas", lambda h: {"keuken"}):
        planner = PL.Planner(hass)
        sw = planner.switches()[0]
        assert sw["washdata"] == "e1" and sw["task_hours"] == 2.5 and sw["task_kwh"] == 1.1
        assert planner.devices()[0]["washdata"] == "e1"
        data["settings"]["energy"]["plan"]["sw:switch.vaat"]["planned"] = False  # type: ignore[typeddict-item]
        assert planner._candidates()[0]["kind"] == "task"  # noqa: SLF001
        assert planner._program_running({"learn_key": KEY})  # noqa: SLF001
        # The block is over but the program still runs: the plug stays on.
        now = dt_util.utcnow()
        planner.plans = {"sw:switch.vaat": {"device": {"key": "sw:switch.vaat", "kind": "task", "entity": "switch.vaat",
                                                       "learn_key": KEY, "washdata": "e1", "kw": 0.9, "kwh": 1.1, "hours": 2.5,
                                                       "name": "Vaat"},
                                            "mode_used": "cheap", "controllable": True, "window_end": now.isoformat(),
                                            "block": {"start": (now - timedelta(hours=3)).isoformat(),
                                                      "end": (now - timedelta(hours=1)).isoformat()}}}
        planner._planned_at = now  # noqa: SLF001
        planner._want["sw:switch.vaat"] = True  # noqa: SLF001
        with patch("custom_components.roomcontrol.const.energy_enabled", return_value=True):
            planner._tick()  # noqa: SLF001
        assert planner._want["sw:switch.vaat"] is True  # noqa: SLF001
        st = planner.status()
        assert st["washdata"] == [dev]
        rules = EnergyRules(hass)
        assert rules._program_running("switch.vaat")  # noqa: SLF001
        assert not rules._program_running("switch.other")  # noqa: SLF001
        data.pop("washdata")
        assert not planner._program_running({"learn_key": KEY})  # noqa: SLF001
        assert not rules._program_running("switch.vaat")  # noqa: SLF001
