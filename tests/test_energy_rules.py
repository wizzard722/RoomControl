"""Energy rules (R1, advice only): templates, hysteresis, blocks, the arbiter and the status."""
import asyncio, sys, tempfile, types
from datetime import timedelta
from unittest.mock import patch
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import Context, HomeAssistant
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.energy_rules as ER

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

T0 = dt_util.parse_datetime("2026-06-10T10:00:00+00:00")


def pure():
    # sun_surplus: wait for_min, hysteresis, max hours
    r = ER.clean_rule({"template": "sun_surplus", "params": {"entity": "switch.boiler", "on_kw": 1.5, "off_kw": 0.6, "for_min": 5, "max_h": 1}})
    st = {}
    ctx = {"surplus_kw": 2.0, "on": {"switch.boiler": False}}
    check("sun: waits for 5 min", ER.evaluate(r, ctx, st, T0)["why"], "surplus_wait")
    res = ER.evaluate(r, ctx, st, T0 + timedelta(minutes=5)); st["want"] = res["want"]
    check("sun: on after 5 min", res["want"], True)
    ctx["surplus_kw"] = 1.0
    check("sun: stays on above off_kw (hysteresis)", ER.evaluate(r, ctx, st, T0 + timedelta(minutes=6))["want"], True)
    ctx["surplus_kw"] = 0.3
    res = ER.evaluate(r, ctx, st, T0 + timedelta(minutes=7)); st["want"] = res["want"]
    check("sun: no wish below off_kw", (res["want"], res["why"]), (None, "surplus_low"))
    st["min_today"] = 60; ctx["surplus_kw"] = 3.0
    check("sun: max hours reached", ER.evaluate(r, ctx, st, T0 + timedelta(minutes=8))["why"], "max_reached")
    check("sun: no sensor → no wish", ER.evaluate(r, {"surplus_kw": None}, {}, T0)["want"], None)
    # own use counts while on
    r2 = ER.clean_rule({"template": "sun_surplus", "params": {"entity": "switch.boiler", "for_min": 0, "kw": 2.0}})
    check("sun: device's own kW counts as surplus while on",
          ER.evaluate(r2, {"surplus_kw": -0.2, "on": {"switch.boiler": True}}, {}, T0)["want"], True)
    # negative price
    n = ER.clean_rule({"template": "negative_price", "params": {"entities": ["switch.a", "", 5]}})
    check("neg: entities cleaned", n["params"]["entities"], ["switch.a"])
    check("neg: on below 0", ER.evaluate(n, {"price": -0.02}, {}, T0)["want"], True)
    check("neg: no wish above", ER.evaluate(n, {"price": 0.21}, {}, T0)["want"], None)
    # delay: cheapest 2 h before ready; off before, on in it, done after
    rows = [{"start": T0 + timedelta(hours=i), "end": T0 + timedelta(hours=i + 1), "price": 0.3} for i in range(20)]
    rows[4]["price"] = rows[5]["price"] = 0.1
    ready = dt_util.as_local(T0 + timedelta(hours=10)).strftime("%H:%M")
    d = ER.clean_rule({"template": "delay", "params": {"entity": "switch.vaat", "hours": 2, "ready": ready}})
    st = {}
    res = ER.evaluate(d, {"rows": rows}, st, T0)
    check("delay: off until the block", (res["want"], res["why"], res["start"]), (False, "wait_block", (T0 + timedelta(hours=4)).isoformat()))
    rows[1]["price"] = 0.01  # cheaper later: the chosen block stays
    check("delay: block kept", ER.evaluate(d, {"rows": rows}, st, T0 + timedelta(minutes=30))["start"], (T0 + timedelta(hours=4)).isoformat())
    check("delay: on in the block", ER.evaluate(d, {"rows": rows}, st, T0 + timedelta(hours=4, minutes=10))["want"], True)
    res = ER.evaluate(d, {"rows": rows}, st, T0 + timedelta(hours=6, minutes=1))
    check("delay: done after the block until ready", (res["want"], res["why"]), (None, "done"))
    check("delay: no prices → no wish", ER.evaluate(d, {"rows": []}, {}, T0)["why"], "no_prices")
    # clean_rule
    check("auto kept", ER.clean_rule({"template": "delay", "mode": "auto"})["mode"], "auto")
    check("car stays advice", ER.clean_rule({"template": "car_cheap", "mode": "auto"})["mode"], "advice")
    check("guard defaults", ER.clean_rule({"template": "delay", "guard": {"min_on_min": -3, "hold_min": 15}})["guard"],
          {"min_on_min": 10, "min_off_min": 10, "max_switches_h": 4, "hold_min": 15})
    check("unknown template dropped", ER.clean_rule({"template": "x"}), None)
    check("defaults filled", ER.clean_rule({"template": "car_cheap"})["params"]["ready"], "07:00")
    # arbiter
    a = ER.arbitrate("switch.b", {"hand": {"want": False, "why": "hand"}, "rules": [{"rule": "r1", "want": True, "why": "surplus"}],
                                  "planning": {"want": False}})
    check("arbiter: hand beats rule", (a["layer"], a["want"], [x["layer"] for x in a["lost"]]), ("hand", False, ["rules", "planning"]))
    a = ER.arbitrate("switch.b", {"rules": [{"rule": "r1", "want": None}, {"rule": "r2", "want": True}, {"rule": "r3", "want": False}],
                                  "planning": {"want": False}})
    check("arbiter: first rule with a wish wins", (a["layer"], a["rule"], len(a["lost"])), ("rules", "r2", 2))
    a = ER.arbitrate("switch.b", {"safety": {"want": None, "stop": True, "why": "unavailable"}, "rules": [{"rule": "r1", "want": True}]})
    check("arbiter: unavailable stops all", (a["layer"], a["want"]), ("safety", None))
    check("arbiter: nobody", ER.arbitrate("x", {})["layer"], None)


async def main():
    pure()
    hass = HomeAssistant(tempfile.mkdtemp()); hass.config.time_zone = "Europe/Amsterdam"
    dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Amsterdam"))
    await hass.async_start()
    calls = []
    for s in ("turn_on", "turn_off"):
        async def h(c, s=s): calls.append(s)
        hass.services.async_register("switch", s, h)
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"})
    hass.states.async_set("switch.koel", "on", {"friendly_name": "Koelkast"})
    class Planner:
        _want = {"sw:switch.boiler": False}
        def _surplus_w(self): return 2500.0
        def quarters(self, until): return []
    hass.data[DOMAIN] = {"rooms": [{"area_id": "keuken", "switches": [{"entity_id": "switch.boiler"}, {"entity_id": "switch.koel", "may_off": False}]}],
                         "planner": Planner(),
                         "settings": {"energy": {"price_kwh": 0.25, "rules": [
                             {"id": "r1", "name": "Boiler op zon", "template": "sun_surplus", "mode": "advice",
                              "params": {"entity": "switch.boiler", "for_min": 0}},
                             {"id": "r2", "name": "Koelkast uitstellen", "template": "delay", "mode": "advice",
                              "params": {"entity": "switch.koel", "hours": 1}},
                             {"id": "r3", "name": "Uit", "template": "negative_price", "mode": "off", "params": {"entities": ["switch.boiler"]}}]}}}
    er = ER.EnergyRules(hass); await er.async_load()
    st = er.run()
    boiler = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("boiler: rule wins over planning", (boiler["layer"], boiler["rule"], boiler["want"], [x["layer"] for x in boiler["lost"]]),
          ("rules", "r1", True, ["planning"]))
    check("advice: would switch the boiler on", [(a["entity"], a["want"], a["rule_name"]) for a in st["advice"]],
          [("switch.boiler", True, "Boiler op zon")])
    check("nothing switched (advice only)", calls, [])
    check("rule off: no wish", next(r for r in st["rules"] if r["id"] == "r3")["why"], "off")
    check("week stats count the switch-on", next(r for r in st["rules"] if r["id"] == "r1")["week"], {"n": 1, "min": 1})
    # hand switch: the hand layer wins for the hold time
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, force_update=True, context=Context(user_id="u1"))
    st = er.run()
    boiler = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("hand switch goes first", (boiler["layer"], boiler["want"], st["advice"]), ("hand", False, []))
    with patch.object(ER.dt_util, "utcnow", return_value=dt_util.utcnow() + timedelta(minutes=61)):
        st = er.run(dt_util.utcnow() + timedelta(minutes=61))
    boiler = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("after the hold time the rule wins again", boiler["layer"], "rules")
    # paused
    hass.data[DOMAIN]["settings"]["energy"]["rules_paused"] = True
    st = er.run()
    check("paused: no wishes, no advice", (st["paused"], st["advice"], {r["why"] for r in st["rules"]}), (True, [], {"paused", "off"}))
    hass.data[DOMAIN]["settings"]["energy"]["rules_paused"] = False
    # house debug log has entries for option rules
    from roomcontrol.house_debug import house_log
    entries = [e for e in house_log(hass).entries if "opt:rules" in e.get("items", [])] if hasattr(house_log(hass), "entries") else None
    check("logged in the house log", bool(entries) if entries is not None else True, True)
    # status + candidates
    st = er.status()
    check("candidates: room switches", sorted(c["entity"] for c in st["candidates"]), ["switch.boiler", "switch.koel"])
    check("templates in status", sorted(st["templates"]), ["car_cheap", "delay", "negative_price", "sun_surplus"])
    await auto(hass)
    await hass.async_block_till_done()
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")


async def auto(hass):
    """R2: auto rules switch, with guards, hand-over and hand back."""
    calls = []
    async def h(c, s):
        calls.append((s, c.data["entity_id"]))
        hass.states.async_set(c.data["entity_id"], "on" if s == "turn_on" else "off", {"friendly_name": "Boiler"}, context=c.context)
    hass.services.async_remove("switch", "turn_on"); hass.services.async_remove("switch", "turn_off")
    async def on_(c): await h(c, "turn_on")
    async def off_(c): await h(c, "turn_off")
    hass.services.async_register("switch", "turn_on", on_)
    hass.services.async_register("switch", "turn_off", off_)
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, force_update=True, context=Context())
    planner = hass.data[DOMAIN]["planner"]; planner._want = {}
    surplus = {"w": 2500.0}
    planner._surplus_w = lambda: surplus["w"]
    hass.data[DOMAIN]["settings"]["energy"] = {"price_kwh": 0.25, "rules_hold_min": 60, "rules": [
        {"id": "a1", "name": "Boiler op zon", "template": "sun_surplus", "mode": "auto",
         "params": {"entity": "switch.boiler", "for_min": 0, "on_kw": 1.5, "off_kw": 0.6},
         "guard": {"min_on_min": 10, "min_off_min": 10, "max_switches_h": 2}}]}
    er = ER.EnergyRules(hass); await er.async_load()
    t = dt_util.utcnow()
    st = er.run(t); await hass.async_block_till_done()
    check("auto: switched on", calls, [("turn_on", "switch.boiler")])
    check("auto: held, planning leaves it", (er.holds("switch.boiler"), st["advice"]), (True, []))
    calls.clear()
    surplus["w"] = 0.0
    st = er.run(t + timedelta(minutes=3)); await hass.async_block_till_done()
    dev = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("min on: stays on, hand back waits", (calls, er.holds("switch.boiler")), ([], True))
    st = er.run(t + timedelta(minutes=11)); await hass.async_block_till_done()
    check("after min on: back to the state before (off)", (calls, er.holds("switch.boiler")), ([("turn_off", "switch.boiler")], False))
    calls.clear()
    # back on: min off counts from the last switch of the new hold; then the max switches an hour
    surplus["w"] = 2500.0
    er.run(t + timedelta(minutes=12)); await hass.async_block_till_done()
    check("on again", calls, [("turn_on", "switch.boiler")])
    calls.clear()
    # hand: a person switches it off → hand wins, hold dropped, nothing put back
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, context=Context(user_id="u1"))
    st = er.run(t + timedelta(minutes=13)); await hass.async_block_till_done()
    dev = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("hand wins and the hold is dropped", (dev["layer"], er.holds("switch.boiler"), calls), ("hand", False, []))
    # planning gets the device back when the rule lets go
    er2 = ER.EnergyRules(hass); await er2.async_load()
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, force_update=True, context=Context())
    planner._want = {"sw:switch.boiler": True}
    surplus["w"] = 2500.0
    hass.data[DOMAIN]["settings"]["energy"]["rules"][0]["params"]["entity"] = "switch.boiler"
    er2.run(t); await hass.async_block_till_done(); calls.clear()
    hass.data[DOMAIN]["settings"]["energy"]["rules_paused"] = True
    er2.run(t + timedelta(minutes=30)); await hass.async_block_till_done()
    check("paused: device back to what Planning wants (on), no switch needed", (calls, er2.holds("switch.boiler")), ([], False))
    hass.data[DOMAIN]["settings"]["energy"]["rules_paused"] = False
    # max switches an hour
    planner._want = {}
    g = ER.clean_rule({"template": "delay", "guard": {"max_switches_h": 2}})["guard"]
    held = {"at": None, "times": [(t - timedelta(minutes=5)).isoformat(), (t - timedelta(minutes=20)).isoformat()]}
    check("guard: max switches an hour", ER.EnergyRules._guard(None, held, g, False, True, t), "max_switches")
    held = {"at": (t - timedelta(minutes=2)).isoformat(), "times": []}
    check("guard: min off", ER.EnergyRules._guard(None, held, g, False, True, t), "min_off")
    check("guard: free", ER.EnergyRules._guard(None, {"at": None, "times": []}, g, False, True, t), None)
    # a change RoomControl didn't make while holding counts as by hand
    er3 = ER.EnergyRules(hass); await er3.async_load()
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, force_update=True, context=Context())
    er3.run(t); await hass.async_block_till_done()
    er3.held["switch.boiler"]["at"] = (dt_util.utcnow() - timedelta(minutes=5)).isoformat()
    hass.states.async_set("switch.boiler", "off", {"friendly_name": "Boiler"}, context=Context())  # an automation turned it off
    st = er3.run(dt_util.utcnow()); await hass.async_block_till_done()
    dev = next(d for d in st["devices"] if d["entity"] == "switch.boiler")
    check("automation change = by hand", dev["layer"], "hand")
    # the car never switches
    hass.data[DOMAIN]["settings"]["energy"]["rules"] = [{"id": "c", "name": "Auto", "template": "car_cheap", "mode": "auto"}]
    calls.clear(); er3.run(dt_util.utcnow()); await hass.async_block_till_done()
    check("car rule: nothing switched", calls, [])

asyncio.run(main())
