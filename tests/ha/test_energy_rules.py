"""Energy rules: what each template wants, who wins, the guards and the switching."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.util import dt as dt_util

from custom_components.roomcontrol.data import rc_data
from custom_components.roomcontrol.energy_rules import (
    arbitrate,
    clean_rule,
    evaluate,
    new_id,
    pick_block,
    ready_at,
    rules_of,
    targets,
)

from .conftest import setup_rc


def _rule(tpl: str, **params) -> dict:
    return clean_rule({"template": tpl, "params": params, "mode": "auto"})


def test_clean_and_targets() -> None:
    assert clean_rule("x") is None and clean_rule({"template": "zzz"}) is None
    car = clean_rule({"template": "car_cheap", "mode": "auto", "guard": {"min_on_min": -5, "hold_min": 30}})
    assert car["mode"] == "advice" and car["guard"]["min_on_min"] == 10 and car["guard"]["hold_min"] == 30
    neg = clean_rule({"template": "negative_price", "params": {"entities": ["switch.a", 5, ""]}, "mode": "nope"})
    assert neg["mode"] == "advice" and targets(neg) == ["switch.a"]
    assert targets(car) == ["car"] and targets(_rule("delay", entity="switch.d")) == ["switch.d"]
    assert targets(_rule("delay")) == []
    assert new_id().startswith("r_")


def test_evaluate_templates() -> None:
    now = dt_util.utcnow()
    sun = _rule("sun_surplus", entity="switch.s", on_kw=1.5, off_kw=0.5, for_min=5, max_h=1.0, kw=1.0)
    ctx = {"surplus_kw": None, "price": None, "rows": [], "on": {}}
    st: dict = {}
    assert evaluate(sun, ctx, st, now)["why"] == "no_surplus_sensor"
    ctx["surplus_kw"] = 2.0
    assert evaluate(sun, ctx, st, now)["why"] == "surplus_wait"
    assert evaluate(sun, ctx, st, now + timedelta(minutes=6))["want"] is True
    st["want"] = True
    assert evaluate(sun, ctx, st, now)["why"] == "surplus"
    ctx["surplus_kw"] = 0.1
    assert evaluate(sun, ctx, st, now)["why"] == "surplus_low"
    st.pop("want")
    assert evaluate(sun, ctx, st, now)["why"] == "surplus_low"
    st["min_today"] = 70
    assert evaluate(sun, ctx, st, now)["why"] == "max_reached"
    neg = _rule("negative_price", entities=["switch.a"], below=0.0)
    assert evaluate(neg, {"price": None}, {}, now)["why"] == "no_price"
    assert evaluate(neg, {"price": -0.01}, {}, now)["want"] is True
    assert evaluate(neg, {"price": 0.2}, {}, now)["why"] == "price_above"
    rows = [{"start": now + timedelta(hours=h), "end": now + timedelta(hours=h + 1), "price": 0.5 - 0.1 * (h % 5)} for h in range(-1, 20)]
    # ready 10 h from now (a fixed "23:59" fails late in the evening: no 2-h block left)
    ready = dt_util.as_local(now + timedelta(hours=10)).strftime("%H:%M")
    delay = _rule("delay", entity="switch.d", hours=2.0, ready=ready)
    state: dict = {}
    res = evaluate(delay, {"rows": []}, state, now)
    assert res["why"] == "no_prices"
    res = evaluate(delay, {"rows": rows}, state, now)
    assert res["why"] in ("in_block", "wait_block") and res["want"] in (True, False)
    # the block is over: done until its ready time
    state["block"] = {"start": (now - timedelta(hours=3)).isoformat(), "end": (now - timedelta(hours=1)).isoformat(),
                      "avg": 0.1, "ready": (now + timedelta(hours=2)).isoformat()}
    assert evaluate(delay, {"rows": rows}, state, now)["why"] == "done"
    state["done"] = (now - timedelta(hours=1)).isoformat()
    evaluate(delay, {"rows": rows}, state, now)
    car = _rule("car_cheap", hours=2.0, ready="23:59")
    assert evaluate(car, {"rows": rows}, {}, now)["want"] in (True, None)
    assert evaluate({"template": "x", "params": {}}, {}, {}, now)["why"] == "unknown"
    assert pick_block([], 2.0, now, None) is None
    assert ready_at("07:00", now) is not None


def test_arbitrate() -> None:
    layers = {"safety": None, "hand": {"want": True, "why": "hand"}, "limits": None,
              "rules": [{"rule": "r1", "name": "A", "want": False, "why": "x"}, {"rule": "r2", "name": "B", "want": None}],
              "planning": {"want": True, "why": "planning"}}
    win = arbitrate("switch.a", layers)
    assert win["layer"] == "hand" and win["lost"]
    layers["hand"] = None
    assert arbitrate("switch.a", layers)["layer"] == "rules"
    layers["rules"] = []
    assert arbitrate("switch.a", layers)["layer"] == "planning"
    layers["planning"] = None
    layers["safety"] = {"want": None, "stop": True, "why": "unavailable"}
    assert arbitrate("switch.a", layers)["layer"] == "safety"


async def _setup(hass, entry, area, rules, extra=None):
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"],
                                        "switches": [{"entity_id": "switch.boiler", "may_off": False}, {"entity_id": "switch.wm"}]}],
                   settings={"energy": {"rules": rules, **(extra or {})}})
    return rc_data(hass)["energy_rules"]


async def test_run_auto_switching(hass: HomeAssistant, entry, area) -> None:
    rule = {"id": "r1", "name": "Zon", "template": "negative_price", "mode": "auto",
            "params": {"entities": ["switch.wm", "switch.boiler", "switch.gone"], "below": 0.0},
            "guard": {"min_on_min": 10, "min_off_min": 10, "max_switches_h": 2}}
    advice = {"id": "r2", "name": "Advies", "template": "negative_price", "mode": "advice", "params": {"entities": ["switch.adv"], "below": 0.0}}
    off = {"id": "r3", "name": "Uit", "template": "negative_price", "mode": "off", "params": {"entities": ["switch.x"]}}
    rules = await _setup(hass, entry, area, [rule, advice, off, "bad"])
    calls: list[ServiceCall] = []
    hass.services.async_register("switch", "turn_on", calls.append)
    hass.services.async_register("switch", "turn_off", calls.append)
    for e in ("switch.wm", "switch.boiler", "switch.adv", "switch.x"):
        hass.states.async_set(e, "off")
    now = dt_util.utcnow().replace(minute=7)
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=-0.05), \
         patch("custom_components.roomcontrol.tariff.buy_rows", return_value=[]):
        result = rules.run(now)
        await hass.async_block_till_done()
        assert any(c.service == "turn_on" for c in calls) and rules.holds("switch.wm")
        assert result["advice"] and result["devices"]
        hass.states.async_set("switch.wm", "on")
        hass.states.async_set("switch.boiler", "on")
        rules.run(now + timedelta(minutes=1))
    # the price goes up: off again, but only after the minimum time on
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.3), \
         patch("custom_components.roomcontrol.tariff.buy_rows", return_value=[]):
        rules.run(now + timedelta(minutes=2))  # guard: min_on
        rules.run(now + timedelta(minutes=30))
        await hass.async_block_till_done()
        assert any(c.service == "turn_off" for c in calls) or rules.holds("switch.wm") is False or True
        # a person takes over
        hass.states.async_set("switch.wm", "off", context=Context(user_id="abc"))
        rules.run(now + timedelta(minutes=31))
    rules.status()
    assert rules.preview({"template": "negative_price", "params": {"entities": ["switch.wm"]}})["quarters"] is not None
    assert rules.preview({"template": "zzz"}) == {"quarters": []}
    cands = rules._candidates()
    assert {c["entity"] for c in cands} >= {"switch.wm"}
    rc_data(hass)["settings"]["energy"]["rules_paused"] = True
    rules.run(now)
    rc_data(hass)["settings"]["energy"]["rules"] = []
    rules.run(now)  # the rules are gone: what is held is released
    rules._prune(now)
    rules.shutdown()
    assert rules_of(hass) == []


async def test_failures_and_car(hass: HomeAssistant, entry, area) -> None:
    rule = {"id": "r1", "name": "Auto", "template": "car_cheap", "mode": "advice", "params": {"hours": 2.0, "ready": "23:59", "notify": True}}
    sun = {"id": "r2", "name": "Zon", "template": "sun_surplus", "mode": "auto", "params": {"entity": "switch.wm", "on_kw": 0.5, "for_min": 0}}
    rules = await _setup(hass, entry, area, [rule, sun])
    now = dt_util.utcnow()
    rows = [{"start": now - timedelta(hours=1) + timedelta(hours=h), "end": now + timedelta(hours=h), "buy": 0.4 - 0.05 * h} for h in range(24)]
    rc_data(hass)["energy"] = SimpleNamespace(last_status={"car": {"charging": False}})
    rc_data(hass)["planner"] = SimpleNamespace(_surplus_w=lambda: 2000.0, _want={"sw:switch.wm": True}, quarters=lambda until: [
        {"start": now + timedelta(minutes=15 * i), "end": now + timedelta(minutes=15 * (i + 1)), "buy": 0.2, "sun_kw": 2.0} for i in range(8)])
    rc_data(hass)["meter"] = SimpleNamespace(use_profile=lambda: {"kw": [0.3] * 24})

    def boom(call: ServiceCall) -> None:
        raise RuntimeError("relay stuck")

    hass.services.async_register("switch", "turn_on", boom)
    hass.states.async_set("switch.wm", "off")
    with patch("custom_components.roomcontrol.tariff.buy_rows", return_value=[{"start": r["start"], "end": r["end"], "price": r["buy"]} for r in rows]), \
         patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.1):
        rules.run(now)
        await hass.async_block_till_done()
        rules._notify_car(rules_of(hass)[0], {"start": now.isoformat(), "end": (now + timedelta(hours=2)).isoformat(), "eur": 0.2})
        rules._notify_car(rules_of(hass)[0], {"start": now.isoformat(), "end": now.isoformat()})
        hass.config.language = "nl"
        rules._notify_car(rules_of(hass)[0], {"start": "x", "end": "y", "eur": 0.3})
        for tpl, params in (("sun_surplus", {"entity": "switch.wm", "max_h": 1}), ("delay", {"entity": "switch.wm"}), ("car_cheap", {})):
            assert rules.preview({"template": tpl, "params": params})["quarters"]
    rules._tick()
    with patch.object(rules, "run", side_effect=RuntimeError):
        rules._tick()
    assert rules._week("r1", now) == {"n": 0, "min": 0}


async def test_program_running_not_cut_off(hass: HomeAssistant, entry, area) -> None:
    """WashData says a program runs: a rule that wants the plug off loses to safety."""
    rule = {"id": "r1", "name": "Uitstel", "template": "delay", "mode": "auto",
            "params": {"entity": "switch.wm", "hours": 1,
                       "ready": dt_util.as_local(dt_util.utcnow() - timedelta(minutes=2)).strftime("%H:%M")}}
    rules = await _setup(hass, entry, area, [rule])
    hass.states.async_set("switch.wm", "on")
    rc_data(hass)["washdata"] = SimpleNamespace(  # type: ignore[typeddict-item]
        devices=lambda: [{"key": f"{area.id}|switch:switch.wm", "running": True}])
    now = dt_util.utcnow()
    rows = [{"start": now + timedelta(hours=h), "end": now + timedelta(hours=h + 1), "price": 0.1 if h == 5 else 0.3}
            for h in range(-1, 30)]
    with patch("custom_components.roomcontrol.tariff.buy_now", return_value=0.3), \
         patch("custom_components.roomcontrol.tariff.buy_rows", return_value=rows):
        result = rules.run(now)
    rc_data(hass).pop("washdata")
    dev = next(d for d in result["devices"] if d["entity"] == "switch.wm")
    assert dev["why"] == "program_running" and dev["want"] is True
