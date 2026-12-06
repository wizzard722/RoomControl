"""Using your own sun (solar_use.py): good moments, sun stretches, start and plug-in advice, daily message."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol import planner as PL
from custom_components.roomcontrol import solar_use as SU
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

T0 = datetime(2027, 1, 4, 8, 0, tzinfo=dt_util.UTC)


def _rows(sun: list[float], buy: list[float | None] | None = None, sell: float | None = 0.05) -> list[dict[str, Any]]:
    """Quarters from T0 like planner.quarters()."""
    out = []
    for i, kw in enumerate(sun):
        start = T0 + timedelta(minutes=15 * i)
        out.append({"start": start, "end": start + timedelta(minutes=15), "sun_kw": kw,
                    "buy": 0.30 if buy is None else buy[i], "sell": sell, "co2": None})
    return out


def test_pure_helpers() -> None:
    assert SU.use_kw_at(None, T0, 0.4) == 0.4
    prof = {"kw": [0.5] * 24}
    assert SU.use_kw_at(prof, T0, 0.4) == 0.5
    assert SU.use_kw_at({"kw": [None] * 24}, T0, 0.4) == 0.4
    rows = SU.with_surplus(_rows([0.0, 1.0, 2.0, 0.6, 2.0, 0.0]), prof, 0.4)
    assert [round(r["surplus_kw"], 3) for r in rows] == [0.0, 0.5, 1.5, 0.1, 1.5, 0.0]
    wins = SU.windows(rows, 0.3)
    assert len(wins) == 2 and wins[0]["start"] == rows[1]["start"] and wins[0]["end"] == rows[2]["end"]
    assert wins[0]["avg_kw"] == 1.0 and wins[0]["max_kw"] == 1.5 and wins[0]["kwh"] == 0.5
    assert len(SU.windows(rows, 0)) == 1  # 0: any surplus counts
    # A gap in the quarters splits a stretch.
    gap = [rows[1], {**rows[2], "start": rows[2]["start"] + timedelta(hours=1), "end": rows[2]["end"] + timedelta(hours=1)}]
    assert len(SU.windows(gap, 0.3)) == 2
    assert SU.cheap_level(_rows([0.0] * 3)) is None  # too few
    assert SU.cheap_level(_rows([0.0] * 4)) is None  # flat
    assert SU.cheap_level(_rows([0.0] * 4, [0.1, 0.2, 0.3, 0.4])) == 0.2
    assert SU.cheap_level(_rows([0.0] * 4, [0.1, 0.3, 0.3, 0.3])) is None


def test_run_cost_and_best_start() -> None:
    prof = {"kw": [0.0] * 24}
    rows = SU.with_surplus(_rows([0, 0, 0, 0, 2, 2, 2, 2], sell=0.05), prof, 0.0)
    now = SU.run_cost(rows, 1.0, 1.0)
    assert round(now["cost"], 3) == 0.30 and now["sun_kwh"] == 0
    best = SU.best_start(rows, 1.0, 1.0)
    assert best is not None and best["index"] == 4 and best["sun_pct"] == 100
    assert round(best["cost"], 3) == 0.05 and round(best["saving"], 3) == 0.25
    assert SU.advise(best) == {"wait": True, "reason": "sun"}
    # Ready before the sun: the best before then is now.
    early = SU.best_start(rows, 1.0, 1.0, T0 + timedelta(hours=1))
    assert early is not None and early["index"] == 0 and SU.advise(early) == {"wait": False, "reason": "now"}
    assert SU.best_start(rows, 0, 1.0) is None and SU.best_start(rows[:2], 1.0, 1.0) is None
    # Unknown prices: by sun.
    unpriced = SU.with_surplus(_rows([0, 0, 2, 2], buy=[None] * 4), prof, 0.0)
    assert SU.run_cost(unpriced, 1.0, 0.5)["cost"] is None
    b2 = SU.best_start(unpriced, 1.0, 0.5)
    assert b2 is not None and b2["index"] == 2 and b2["saving"] is None and SU.advise(b2)["wait"]
    # Negative price later.
    neg = SU.with_surplus(_rows([0, 0, 0, 0], buy=[0.3, 0.3, -0.1, -0.1]), prof, 0.0)
    b3 = SU.best_start(neg, 1.0, 0.5)
    assert b3 is not None and SU.advise(b3) == {"wait": True, "reason": "negative"}
    cheap = SU.with_surplus(_rows([0, 0, 0, 0], buy=[0.3, 0.3, 0.1, 0.1]), prof, 0.0)
    b4 = SU.best_start(cheap, 1.0, 0.5)
    assert b4 is not None and SU.advise(b4) == {"wait": True, "reason": "cheap"}


class FakePlanner:
    def __init__(self, rows: list[dict[str, Any]], surplus: float | None = None) -> None:
        self._rows = rows
        self._surplus = surplus
        self.plans: dict[str, Any] = {}
        self.saved = 0
        self.solar = None

    def quarters(self, until: datetime) -> list[dict[str, Any]]:
        return self._rows

    def _surplus_w(self) -> float | None:
        return self._surplus

    def _car_kwh(self, cfg: dict[str, Any]) -> float:
        return 3.7

    def _save(self) -> None:
        self.saved += 1


def _learner(n: int = 4, run: Any = None, last_start: str | None = None) -> SimpleNamespace:
    start = last_start or (T0 - timedelta(days=1)).isoformat()
    return SimpleNamespace(run=run, data={"programs": {"p1": {"n": n, "min": 60, "kwh": 1.0}, "p0": {"n": 1, "min": 5, "kwh": 0.1}},
                                          "cycles": [{"start": start, "min": 60}]})


async def test_status_advice_and_message(hass: HomeAssistant) -> None:
    hass.config.language = "nl"
    data = rc_data(hass)
    data["settings"] = {"energy": {"base_load_w": 0, "car_name": "Audi", "solar_use": {"min_w": 500, "notify": True}},  # type: ignore[typeddict-item]
                        "device_notify": {"ha": True, "phone": True, "persons": ["person.paul"], "nspanel": "all"}}
    data["rooms"] = [{"area_id": "keuken", "power": {"switch:switch.vaat": {"programs": {"p1": "Eco"}}}}]  # type: ignore[typeddict-item]
    data["meter"] = SimpleNamespace(use_profile=lambda: {"kw": [0.0] * 24})  # type: ignore[typeddict-item]
    data["energy"] = SimpleNamespace(last_status={"car": {"plugged": False, "charging": False}})  # type: ignore[typeddict-item]
    wd_dev = {"key": None, "entry_id": "e1", "name": "Wasmachine", "type": "washing_machine", "running": False,
              "hours": 1.0, "kwh": 1.0, "area": "bijkeuken", "last": {"at": (T0 - timedelta(days=1)).isoformat(), "program": "Katoen"}}
    others = [{**wd_dev, "entry_id": "e2", "running": True},  # running: no advice
              {**wd_dev, "entry_id": "e3", "last": {"at": (T0 - timedelta(hours=1)).isoformat()}},  # just ran
              {**wd_dev, "entry_id": "e4", "key": "keuken|switch:switch.koffie", "hours": None}]  # unknown duration
    data["washdata"] = SimpleNamespace(devices=lambda: [wd_dev, *others])  # type: ignore[typeddict-item]
    learners = {"keuken|switch:switch.vaat": _learner(),
                "keuken|switch:switch.koffie": _learner(),  # WashData follows it
                "keuken|switch:switch.boiler": _learner(),  # not a task
                "keuken|switch:switch.busy": _learner(run={"start": 0}),
                "keuken|switch:switch.new": _learner(n=2),
                "keuken|switch:switch.recent": _learner(last_start=(T0 - timedelta(minutes=90)).isoformat())}
    kinds = {"keuken|switch:switch.boiler": "warm"}
    data["offpay"] = SimpleNamespace(  # type: ignore[typeddict-item]
        learning=SimpleNamespace(learners=learners, names={"keuken|switch:switch.vaat": "Vaatwasser"}),
        kind=lambda key: (kinds.get(key, "task"), False))
    # Sun from 10:00 (quarter 8) to 13:00, 2 kW; prices flat-ish with a cheap night.
    sun = [0.0] * 8 + [2.0] * 12 + [0.0] * 76
    buy: list[float | None] = [0.30] * 96
    buy[90:96] = [0.10] * 6
    planner = FakePlanner(SU.with_surplus(_rows(sun, buy), None, 0.0))  # status() adds the surplus itself
    planner.plans = {"car": {"need": {"at": (T0 + timedelta(hours=20)).isoformat()}, "device": {}},
                     "sw:x": {"mode_used": "cheap", "controllable": True, "device": {"learn_key": "keuken|switch:other"}}}
    solar = SU.SolarUse(hass, planner)  # type: ignore[arg-type]
    with patch.object(SU.dt_util, "utcnow", return_value=T0):
        st = solar.status(T0)
    assert st["on"] is False and st["reason"] is None and st["surplus_w"] == 0 and not st["measured"]
    assert st["next"]["start"] == (T0 + timedelta(hours=2)).isoformat() and st["next"]["now"] is False
    assert st["sun_kwh"] == 6.0 and st["min_w"] == 500 and st["notify"] is True and st["sun_known"]
    names = [a.get("name") for a in st["advice"]]
    assert names == ["Wasmachine", "Vaatwasser", "Audi"], names
    vaat = st["advice"][1]
    assert vaat["program"] == "Eco" and vaat["wait"] and vaat["reason"] == "sun" and vaat["sun_pct"] == 100
    car = st["advice"][2]
    assert car["kind"] == "car" and car["wait"] and car["need_at"] and car["hours"] == 1.0
    assert solar.status(T0 + timedelta(seconds=10)) is st  # cached
    solar.tick(T0)  # not a sun moment yet: nothing
    assert solar.sent is None

    # 10:00: the sun is there (measured), the stretch is on: one message.
    t1 = T0 + timedelta(hours=2)
    planner._rows = SU.with_surplus(_rows(sun[8:] + [0.0] * 8, buy[8:] + [0.3] * 8), None, 0.0)
    planner._rows = [{**r, "start": r["start"] + timedelta(hours=2), "end": r["end"] + timedelta(hours=2)} for r in planner._rows]
    planner._surplus = 1800.0
    solar.invalidate()
    calls: list[Any] = []
    hass.services.async_register("notify", "mobile_paul", lambda call: calls.append(call))
    with patch.object(SU.dt_util, "utcnow", return_value=t1), \
            patch("custom_components.roomcontrol.person_notify.person_notify_service", return_value="notify.mobile_paul"), \
            patch("custom_components.roomcontrol.nspanel.nspanel_message") as nsp, \
            patch("custom_components.roomcontrol.rooms.anyone_home", return_value=True):
        st = solar.status(t1)
        assert st["on"] and st["reason"] == "sun" and st["measured"] and st["next"]["now"]
        assert all(not a["wait"] for a in st["advice"])
        solar.tick(t1)
        await hass.async_block_till_done()
        assert solar.sent == "2027-01-04" and planner.saved == 1 and nsp.called
        solar.tick(t1)  # once a day
        assert planner.saved == 1
    assert calls and "1,8 kW" in calls[0].data["message"] and "Vaatwasser (Eco, ~1,0 kWh)" in calls[0].data["message"]
    assert "Steek Audi nu in." in calls[0].data["message"]

    # Off: nothing; nobody home: nothing.
    solar.sent = None
    data["settings"]["energy"]["solar_use"]["notify"] = False  # type: ignore[typeddict-item]
    solar.tick(t1)
    data["settings"]["energy"]["solar_use"]["notify"] = True  # type: ignore[typeddict-item]
    with patch("custom_components.roomcontrol.rooms.anyone_home", return_value=False):
        solar.tick(t1)
    assert solar.sent is None


async def test_reasons_and_car_cases(hass: HomeAssistant) -> None:
    hass.config.language = "en"
    data = rc_data(hass)
    data["settings"] = {"energy": {"solar_use": {"min_w": -5}}}  # type: ignore[typeddict-item]
    assert SU.settings(hass) == {"min_w": 0.0, "notify": False}
    data["settings"] = {"energy": {"solar_use": "x"}}  # type: ignore[typeddict-item]
    assert SU.settings(hass)["min_w"] == SU.DEFAULT_MIN_W
    planner = FakePlanner(_rows([0.0] * 8, [-0.05] + [0.3] * 7))
    solar = SU.SolarUse(hass, planner)  # type: ignore[arg-type]
    st = solar.status(T0)
    assert st["reason"] == "negative" and st["next"] is None and st["advice"] == [] and not st["sun_known"]
    planner._rows = _rows([0.0] * 8, [0.1, 0.1, 0.1, 0.3, 0.3, 0.4, 0.4, 0.4])
    solar.invalidate()
    assert solar.status(T0)["reason"] == "cheap"
    planner._rows = []
    solar.invalidate()
    st = solar.status(T0)
    assert st["reason"] is None and st["surplus_w"] is None and st["price"] is None
    # The car: charging, plugged in or no kWh needed: no advice.
    for car in ({"charging": True, "plugged": True}, {"plugged": True}, {}):
        data["energy"] = SimpleNamespace(last_status={"car": car})  # type: ignore[typeddict-item]
        assert solar._car(_rows([0.0] * 8), T0) is None  # noqa: SLF001
    data["energy"] = SimpleNamespace(last_status={"car": {"plugged": False}})  # type: ignore[typeddict-item]
    planner._car_kwh = lambda cfg: 0.1  # type: ignore[method-assign]
    assert solar._car(_rows([0.0] * 8), T0) is None  # noqa: SLF001
    planner._car_kwh = lambda cfg: 40.0  # type: ignore[method-assign]
    assert solar._car(_rows([0.0] * 8), T0) is None  # noqa: SLF001  # does not fit in the rows
    # English message with watts and without programs.
    msg = solar._message({"next": {"end": T0.isoformat()}, "surplus_w": 600}, [{"kind": "car"}])  # noqa: SLF001
    assert msg.startswith("There is 600 W") and "Plug in the car now." in msg


async def test_planner_status_and_sensor(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await setup_rc(hass, entry, settings={"energy_enabled": True, "energy": {}})
    planner = rc_data(hass)["planner"]
    assert isinstance(planner, PL.Planner)
    st = planner.status()
    assert "solar_use" in st and st["solar_use"]["advice"] == []
    await planner._store.async_save({"solar_sent": "2027-01-01"})  # noqa: SLF001
    await planner.async_load()
    assert planner.solar.sent == "2027-01-01"
    planner._replan()  # noqa: SLF001
    ent = next(e for e in hass.states.async_all("binary_sensor") if e.entity_id.endswith("goed_moment_voor_stroom"))
    assert ent.state in ("on", "off", "unavailable")
    with patch("custom_components.roomcontrol.const.energy_enabled", return_value=True):
        from homeassistant.helpers.dispatcher import async_dispatcher_send

        from custom_components.roomcontrol.energy import SIGNAL_ENERGY

        async_dispatcher_send(hass, SIGNAL_ENERGY)
        await hass.async_block_till_done()
    st2 = hass.states.get(ent.entity_id)
    assert st2 is not None and st2.state == "off" and st2.attributes["reason"] == "none"
    with patch("custom_components.roomcontrol.const.energy_enabled", return_value=False):
        async_dispatcher_send(hass, SIGNAL_ENERGY)
        await hass.async_block_till_done()
    st3 = hass.states.get(ent.entity_id)
    assert st3 is not None and st3.state == "unavailable"
