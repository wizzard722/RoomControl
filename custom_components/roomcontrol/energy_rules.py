"""Energy rules (Energie › Regels): rules the user makes for flexible devices.

Every rule has a mode: "off", "advice" (RoomControl shows and logs what
it would do, it does not switch) or "auto" (RoomControl switches the device
when the rule wins). The car's rule is advice only: the charging station
cannot be switched.

Inside the general setting "energy":
 "rules": [{"id": "r_8f2c", "name": "Boiler op zon", "template": <template>,
            "mode": "off" | "advice" | "auto",
            "params": {...per template...},    # list order = priority (first wins)
            "guard": {"min_on_min": 10, "min_off_min": 10,  # careful switching
                      "max_switches_h": 4, "hold_min": None}}],  # None: rules_hold_min
 "rules_hold_min": 60                          # a hand switch goes first this long

Templates and their params:
- "sun_surplus": {"entity", "on_kw": 1.5, "off_kw": 0.6, "for_min": 5,
                  "max_h": 3, "kw": device power (optional, counted as
                  surplus while it is on)} → on while the own surplus is at
  least on_kw for for_min minutes, until it drops below off_kw or the
  device was wanted on max_h hours today.
- "delay": {"entity", "hours": 2, "ready": "17:00"} → off until the cheapest
  unbroken stretch of `hours` before `ready`, on during it.
- "negative_price": {"entities": [...], "below": 0.0} → on while the price
  you pay is below `below` (€/kWh).
- "car_cheap": {"hours": 3, "ready": "07:00", "notify": bool} → the cheapest
  stretch for the car (the charger cannot be switched: advice and an
  optional melding in Home Assistant when the stretch starts).

A rule's wish per device is True (on), False (off) or None (no wish). Per
device the layers decide in this order; the first with a wish wins:
 1. safety   – the device is unavailable, or may never go off (room switch
               "may_off": false) while something wants it off;
 2. hand     – switched by a person (a user context) less than the hold
               time ago: what they chose stays;
 3. limits   – (none yet; the fuse guard comes in a later release);
 4. rules    – in list order;
 5. planning – what Energie › Planning wants for it.
"Advice" = the winner is an advice rule whose wish differs from the device's state.

Switching ("auto"): when an auto rule wins, RoomControl takes the device
over ("held": the state it had before is kept) and switches it to the
rule's wish, unless a guard holds it back (minimum time on / off since
RoomControl's last switch, at most max_switches_h switches an hour). While a
rule holds a device, Planning leaves it alone. When no auto rule wins any
more the device goes back to what Planning wants, else to the state it had
before. A person switching it (a user context, or any change RoomControl did
not make while it holds the device) goes first for the hold time; the hold
is then dropped and nothing is put back.

Store "roomcontrol.energy_rules": per rule the stretch chosen ("block"),
the minutes wanted on per local day ("min") and how often it went from no
wish / off to on ("n"), the last 90 days.
"""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any
import uuid

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .data import rc_data
from .const import DOMAIN, SIGNAL_CONFIG_UPDATED

_LOGGER = logging.getLogger(__name__)

TEMPLATES: dict[str, dict[str, Any]] = {
    "sun_surplus": {"entity": None, "on_kw": 1.5, "off_kw": 0.6, "for_min": 5, "max_h": 3.0, "kw": None},
    "delay": {"entity": None, "hours": 2.0, "ready": "17:00"},
    "negative_price": {"entities": [], "below": 0.0},
    "car_cheap": {"hours": 3.0, "ready": "07:00", "notify": False},
}
MODES = ("off", "advice", "auto")
GUARD: dict[str, Any] = {"min_on_min": 10, "min_off_min": 10, "max_switches_h": 4, "hold_min": None}
OWN_GRACE = timedelta(seconds=30)  # a state change this soon after RoomControl's switch is its own
LAYERS = ("safety", "hand", "limits", "rules", "planning")
DEFAULT_HOLD_MIN = 60
KEEP_DAYS = 90
TICK = timedelta(minutes=1)


def _num(value: Any, default: float | None) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _cfg(hass: HomeAssistant) -> dict[str, Any]:
    return rc_data(hass).get("settings", {}).get("energy") or {}


def new_id() -> str:
    return "r_" + uuid.uuid4().hex[:6]


def clean_rule(raw: Any) -> dict[str, Any] | None:
    """A rule with every param filled in (None: not a rule)."""
    if not isinstance(raw, dict) or raw.get("template") not in TEMPLATES:
        return None
    tpl = raw["template"]
    given: dict[str, Any] = raw["params"] if isinstance(raw.get("params"), dict) else {}
    params = {**TEMPLATES[tpl], **{k: v for k, v in given.items() if k in TEMPLATES[tpl]}}
    if tpl == "negative_price":
        params["entities"] = [e for e in params.get("entities") or [] if isinstance(e, str) and e]
    mode = raw.get("mode") if raw.get("mode") in MODES else "advice"
    if mode == "auto" and tpl == "car_cheap":
        mode = "advice"  # the charging station cannot be switched
    g: dict[str, Any] = raw["guard"] if isinstance(raw.get("guard"), dict) else {}
    guard: dict[str, Any] = {k: (_num(g.get(k), None) if k in g else v) for k, v in GUARD.items()}
    for k in ("min_on_min", "min_off_min", "max_switches_h"):
        if not isinstance(guard[k], (int, float)) or guard[k] < 0:
            guard[k] = GUARD[k]
    return {"id": str(raw.get("id") or new_id()), "name": str(raw.get("name") or tpl),
            "template": tpl, "mode": mode, "params": params, "guard": guard}


def rules_of(hass: HomeAssistant) -> list[dict[str, Any]]:
    return [r for r in (clean_rule(x) for x in _cfg(hass).get("rules") or []) if r is not None]


def targets(rule: dict[str, Any]) -> list[str]:
    """The devices a rule acts on ("car" for the car)."""
    p = rule["params"]
    if rule["template"] == "car_cheap":
        return ["car"]
    if rule["template"] == "negative_price":
        return list(p.get("entities") or [])
    return [p["entity"]] if isinstance(p.get("entity"), str) and p["entity"] else []


def ready_at(value: Any, now: datetime) -> datetime | None:
    from .ev import _ready_by  # noqa: PLC0415

    return _ready_by(value, now)


def pick_block(rows: list[dict[str, Any]], hours: float, now: datetime, ready: datetime | None) -> dict[str, Any] | None:
    """The cheapest unbroken stretch of `hours` before `ready` ({"start", "end", "avg"})."""
    from .ev import cheapest  # noqa: PLC0415

    priced = [{"start": r["start"], "end": r["end"], "price": r["price"]} for r in rows if r.get("price") is not None]
    return cheapest(priced, hours, now, ready)


def evaluate(rule: dict[str, Any], ctx: dict[str, Any], state: dict[str, Any], now: datetime) -> dict[str, Any]:
    """What one rule wants now: {"want": True | False | None, "why": key, ...values}.

    `ctx`: {"surplus_kw", "price", "rows" ([{"start","end","price"}]), "on": {entity: bool | None}}.
    `state` is this rule's memory (changed in place): "since", "want", "block", "min_today".
    """
    p, tpl = rule["params"], rule["template"]
    if tpl == "sun_surplus":
        surplus = ctx.get("surplus_kw")
        if surplus is None:
            state.pop("since", None)
            return {"want": None, "why": "no_surplus_sensor"}
        ent = p.get("entity")
        own = _num(p.get("kw"), 0.0) if ctx.get("on", {}).get(ent) else 0.0
        spare = surplus + (own or 0.0)
        if (state.get("min_today") or 0) >= (_num(p.get("max_h"), 0.0) or 0.0) * 60 > 0:
            state.pop("since", None)
            return {"want": None, "why": "max_reached", "max_h": p.get("max_h"), "kw": round(spare, 2)}
        if state.get("want"):
            if spare >= (_num(p.get("off_kw"), 0.0) or 0.0):
                return {"want": True, "why": "surplus", "kw": round(spare, 2)}
            state.pop("since", None)
            return {"want": None, "why": "surplus_low", "kw": round(spare, 2)}
        if spare >= (_num(p.get("on_kw"), 1.5) or 0.0):
            since = state.get("since")
            since_at = dt_util.parse_datetime(since) if isinstance(since, str) else None
            if since_at is None:
                state["since"] = now.isoformat()
                since_at = now
            if now - since_at >= timedelta(minutes=_num(p.get("for_min"), 0.0) or 0.0):
                return {"want": True, "why": "surplus", "kw": round(spare, 2)}
            return {"want": None, "why": "surplus_wait", "kw": round(spare, 2),
                    "from": (since_at + timedelta(minutes=_num(p.get("for_min"), 0.0) or 0.0)).isoformat()}
        state.pop("since", None)
        return {"want": None, "why": "surplus_low", "kw": round(spare, 2)}
    if tpl == "negative_price":
        price = ctx.get("price")
        if price is None:
            return {"want": None, "why": "no_price"}
        below = _num(p.get("below"), 0.0) or 0.0
        if price < below:
            return {"want": True, "why": "price_below", "eur": round(price, 4)}
        return {"want": None, "why": "price_above", "eur": round(price, 4)}
    if tpl in ("delay", "car_cheap"):
        block = state.get("block")
        end = dt_util.parse_datetime(block["end"]) if isinstance(block, dict) and block.get("end") else None
        if end is not None and end <= now and isinstance(block, dict):
            state["done"] = block["ready"]  # this window is done until its ready time
            state.pop("block", None)
            block = None
        done = dt_util.parse_datetime(state["done"]) if isinstance(state.get("done"), str) else None
        if done is not None and now < done:
            return {"want": None, "why": "done", "until": state["done"]}
        state.pop("done", None)
        if block is None:
            ready = ready_at(p.get("ready"), now)
            got = pick_block(ctx.get("rows") or [], _num(p.get("hours"), 2.0) or 2.0, now, ready)
            if got is None:
                return {"want": None, "why": "no_prices"}
            block = state["block"] = {"start": got["start"].isoformat(), "end": got["end"].isoformat(),
                                      "avg": round(got["avg"], 4), "ready": (ready or got["end"]).isoformat()}
        start, end = dt_util.parse_datetime(block["start"]), dt_util.parse_datetime(block["end"])
        info = {"start": block["start"], "end": block["end"], "eur": block["avg"]}
        if start is not None and end is not None and start <= now < end:
            return {"want": True, "why": "in_block", **info}
        return {"want": False if tpl == "delay" else None, "why": "wait_block", **info}
    return {"want": None, "why": "unknown"}


def arbitrate(entity: str, layers: dict[str, Any]) -> dict[str, Any]:
    """Who decides for one device. `layers`: {"safety": {"want", "why"} | None,
    "hand": ..., "limits": ..., "rules": [{"rule", "name", "want", "why"}, ...],
    "planning": {"want"} | None}. Returns {"layer", "want", "rule"?, "why", "lost": [...]}."""
    winner: dict[str, Any] | None = None
    lost: list[dict[str, Any]] = []
    for layer in LAYERS:
        if layer == "rules":
            entries = [{**e, "layer": "rules"} for e in layers.get("rules") or [] if e.get("want") is not None]
        else:
            e = layers.get(layer)
            entries = [{**e, "layer": layer}] if isinstance(e, dict) and (e.get("want") is not None or e.get("stop")) else []
        for e in entries:
            if winner is None:
                winner = e
            else:
                lost.append(e)
    if winner is None:
        return {"entity": entity, "layer": None, "want": None, "why": "nobody", "lost": []}
    return {"entity": entity, **winner, "lost": lost}


class EnergyRules:
    """Evaluates the rules every minute (advice only in this release)."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.energy_rules")
        self.state: dict[str, dict[str, Any]] = {}  # per rule: since, want, block, done
        self.stats: dict[str, dict[str, dict[str, float]]] = {}  # rule → day → {"n", "min"}
        self.last: dict[str, Any] = {"rules": [], "devices": [], "advice": []}
        self._advice_keys: set[str] = set()
        self._notified: set[str] = set()
        self.held: dict[str, dict[str, Any]] = {}  # entity → {"rule", "prev", "set", "at", "times"}
        self._unsubs: list[CALLBACK_TYPE] = []
        self._dirty = 0

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.state = data["state"] if isinstance(data.get("state"), dict) else {}
        self.stats = data["stats"] if isinstance(data.get("stats"), dict) else {}
        self.held = data["held"] if isinstance(data.get("held"), dict) else {}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"state": self.state, "stats": self.stats, "held": self.held}, 30)

    def holds(self, entity: str) -> bool:
        """True while an energy rule controls this device (Planning leaves it alone)."""
        return entity in self.held

    def start(self) -> None:
        self._unsubs.append(async_track_time_interval(self.hass, self._tick, TICK))
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._tick))

    def shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    # --- what the house knows now -------------------------------------------------
    def _surplus_kw(self) -> float | None:
        planner = rc_data(self.hass).get("planner")
        if planner is not None and hasattr(planner, "_surplus_w"):
            w = planner._surplus_w()  # noqa: SLF001 - the same reading Planning uses
            return None if w is None else w / 1000
        return None

    def _is_on(self, entity: str) -> bool | None:
        if entity == "car":
            energy = rc_data(self.hass).get("energy")
            car = ((getattr(energy, "last_status", None) or {}).get("car") or {}) if energy else {}
            return bool(car.get("charging")) if car else None
        st = self.hass.states.get(entity)
        if st is None or st.state in ("unavailable", "unknown"):
            return None
        return st.state not in ("off", "idle", "standby", "0", "0.0")

    def ctx(self) -> dict[str, Any]:
        from .tariff import buy_now, buy_rows  # noqa: PLC0415

        try:
            price = buy_now(self.hass)
        except Exception:  # noqa: BLE001 - a missing price only means no price
            price = None
        try:
            rows = buy_rows(self.hass)
        except Exception:  # noqa: BLE001
            rows = []
        return {"surplus_kw": self._surplus_kw(), "price": price, "rows": rows}

    def _program_running(self, entity: str) -> bool:
        """WashData says a program is running on this switch: never cut it off."""
        from .washdata import get as washdata  # noqa: PLC0415

        wd = washdata(self.hass)
        return wd is not None and any(d["running"] and str(d["key"] or "").endswith(f"|switch:{entity}")
                                      for d in wd.devices())

    def _may_not_off(self, entity: str) -> bool:
        for room in rc_data(self.hass).get("rooms") or []:
            for sw in room.get("switches") or []:
                if isinstance(sw, dict) and sw.get("entity_id") == entity and sw.get("may_off") is False:
                    return True
        return False

    def _hand(self, entity: str, now: datetime, hold_min: float) -> dict[str, Any] | None:
        if entity == "car":
            return None
        st = self.hass.states.get(entity)
        if st is None:
            return None
        held = self.held.get(entity)
        at = dt_util.parse_datetime(held.get("at") or "") if held else None
        by_person = bool(st.context and st.context.user_id)
        if held is not None and not by_person and held.get("set") is not None and at is not None:
            # a change RoomControl did not make while it holds the device counts as by hand
            by_person = (st.state != "off") != held["set"] and st.last_changed > at + OWN_GRACE
        if not by_person:
            return None
        if now - st.last_changed < timedelta(minutes=hold_min):
            until = st.last_changed + timedelta(minutes=hold_min)
            return {"want": st.state != "off", "why": "hand", "until": until.isoformat()}
        return None

    def _planning(self, entity: str) -> dict[str, Any] | None:
        planner = rc_data(self.hass).get("planner")
        if planner is None:
            return None
        key = "car" if entity == "car" else f"sw:{entity}"
        want = getattr(planner, "_want", {}).get(key)
        return {"want": want, "why": "planning"} if isinstance(want, bool) else None

    def _name(self, entity: str) -> str:
        if entity == "car":
            return _cfg(self.hass).get("car_name") or "car"
        st = self.hass.states.get(entity)
        return (st.attributes.get("friendly_name") if st else None) or entity

    # --- the tick -------------------------------------------------------------------
    @callback
    def _tick(self, *_: Any) -> None:
        try:
            self.run()
        except Exception:  # noqa: BLE001 - a broken rule must never stop RoomControl
            _LOGGER.exception("Energy rules failed")

    def run(self, now: datetime | None = None) -> dict[str, Any]:
        from .const import energy_enabled  # noqa: PLC0415
        from .house_debug import hlog  # noqa: PLC0415

        now = now or dt_util.utcnow()
        rules = rules_of(self.hass)
        cfg = _cfg(self.hass)
        hold = _num(cfg.get("rules_hold_min"), DEFAULT_HOLD_MIN) or 0.0
        enabled = energy_enabled(self.hass) and cfg.get("rules_paused") is not True
        ctx = self.ctx()
        devices: dict[str, list[dict[str, Any]]] = {}
        out_rules = []
        ctx["on"] = {}
        for r in rules:
            for e in targets(r):
                ctx["on"][e] = self._is_on(e)
        day = dt_util.as_local(now).date().isoformat()
        for r in rules:
            st = self.state.setdefault(r["id"], {})
            if st.get("day") != day:
                st["day"], st["min_today"] = day, 0
            res: dict[str, Any]
            if r["mode"] == "off" or not enabled:
                res = {"want": None, "why": "off" if r["mode"] == "off" else "paused"}
            else:
                res = evaluate(r, ctx, st, now)
            was = st.get("want")
            if res["want"] is True:
                st["min_today"] = (st.get("min_today") or 0) + 1
                s = self.stats.setdefault(r["id"], {}).setdefault(day, {"n": 0, "min": 0})
                s["min"] += 1
                if was is not True:
                    s["n"] += 1
            if res["want"] != was:
                st["want"] = res["want"]
                self._dirty += 1
                if r["mode"] != "off" and enabled:
                    kind = {True: "on", False: "off"}.get(res["want"], "info")
                    hlog(self.hass, "rules", kind, f"rule_{res['why']}", names=[r["name"]],
                         text=", ".join(self._name(e) for e in targets(r)),
                         **{k: v for k, v in res.items() if k not in ("want", "why")})
                if r["template"] == "car_cheap" and res["want"] is True and r["params"].get("notify"):
                    self._notify_car(r, res)
            for e in targets(r):
                devices.setdefault(e, []).append({"rule": r["id"], "name": r["name"], **res})
            out_rules.append({**r, **res, "targets": [{"entity": e, "name": self._name(e)} for e in targets(r)],
                              "week": self._week(r["id"], now)})
        out_devices, advice = [], []
        for entity, entries in devices.items():
            on = ctx["on"].get(entity)
            rule_wants = [e for e in entries if e.get("want") is not None]
            safety = None
            if on is None and entity != "car":
                safety = {"want": None, "stop": True, "why": "unavailable"}
            elif self._may_not_off(entity) and any(e["want"] is False for e in rule_wants):
                safety = {"want": True, "why": "may_not_off"}
            elif any(e["want"] is False for e in rule_wants) and self._program_running(entity):
                safety = {"want": True, "why": "program_running"}
            own_hold = next((r["guard"]["hold_min"] for r in rules if entity in targets(r) and r["mode"] == "auto"
                             and isinstance(r["guard"].get("hold_min"), (int, float))), None)
            layers: dict[str, Any] = {"safety": safety, "hand": self._hand(entity, now, hold if own_hold is None else own_hold), "limits": None,
                      "rules": entries, "planning": self._planning(entity)}
            win = arbitrate(entity, layers)
            win.update({"name": self._name(entity), "on": on})
            rule = next((x for x in rules if x["id"] == win.get("rule")), None) if win.get("layer") == "rules" else None
            if entity != "car":
                self._control(entity, win, rule, on, now, enabled, layers["planning"])
            win["held"] = entity in self.held
            win["mode"] = rule["mode"] if rule else None
            out_devices.append(win)
            if rule is not None and rule["mode"] == "advice" and win.get("want") is not None and win["want"] != on:
                item = {"entity": entity, "name": win["name"], "rule": win.get("rule"),
                        "want": win["want"], "why": win.get("why")}
                rule = next((x for x in rules if x["id"] == win.get("rule")), None)
                item["rule_name"] = rule["name"] if rule else None
                for k in ("start", "end", "eur", "kw"):
                    if k in win:
                        item[k] = win[k]
                advice.append(item)
        keys = {f"{a['rule']}|{a['entity']}|{a['want']}" for a in advice}
        for a in advice:
            if f"{a['rule']}|{a['entity']}|{a['want']}" not in self._advice_keys:
                hlog(self.hass, "rules", "advice", "rule_advice_on" if a["want"] else "rule_advice_off",
                     names=[a["rule_name"] or ""], text=a["name"])
        self._advice_keys = keys
        for entity in [e for e in self.held if e not in devices]:
            self._release(entity, self.held[entity].get("prev"), now, "rule_release_gone")  # its rule is gone
        self._prune(now)
        if self._dirty or now.minute % 15 == 0:
            self._dirty = 0
            self._save()
        self.last = {"rules": out_rules, "devices": out_devices, "advice": advice, "enabled": enabled,
                     "paused": cfg.get("rules_paused") is True, "hold_min": hold,
                     "surplus_kw": None if ctx["surplus_kw"] is None else round(ctx["surplus_kw"], 2),
                     "price": None if ctx["price"] is None else round(ctx["price"], 4),
                     "prices_ahead": bool(ctx["rows"]), "at": now.isoformat()}
        return self.last

    def _control(self, entity: str, win: dict[str, Any], rule: dict[str, Any] | None, on: bool | None,
                 now: datetime, enabled: bool, planning: dict[str, Any] | None) -> None:
        """Switch one device for an auto rule that wins, or hand it back."""
        held = self.held.get(entity)
        if enabled and rule is not None and rule["mode"] == "auto" and win.get("want") is not None:
            want = bool(win["want"])
            if held is None:
                held = self.held[entity] = {"rule": rule["id"], "prev": on, "set": on, "at": None, "times": []}
                self._dirty += 1
            held["rule"] = rule["id"]
            if on == want:
                held["set"] = want
                win.pop("blocked", None)
                return
            blocked = self._guard(held, rule["guard"], on, want, now)
            if blocked:
                win["blocked"] = blocked
                if held.get("blocked") != blocked:
                    held["blocked"] = blocked
                    from .house_debug import hlog  # noqa: PLC0415

                    hlog(self.hass, "rules", "blocked", f"rule_guard_{blocked}", names=[rule["name"]], text=self._name(entity))
                return
            held.pop("blocked", None)
            self._switch(entity, want, rule["name"], "rule_switch_on" if want else "rule_switch_off", held, now)
            return
        if held is None:
            return
        if win.get("layer") in ("hand", "safety"):
            self.held.pop(entity, None)  # a person (or safety) took over: nothing is put back
            self._dirty += 1
            from .house_debug import hlog  # noqa: PLC0415

            hlog(self.hass, "rules", "info", f"rule_release_{win['layer']}", text=self._name(entity))
            return
        back = planning.get("want") if isinstance(planning, dict) and isinstance(planning.get("want"), bool) else held.get("prev")
        self._release(entity, back, now, "rule_release")

    def _guard(self, held: dict[str, Any], guard: dict[str, Any], on: bool | None, want: bool, now: datetime) -> str | None:
        """Why switching must wait (None: it may switch)."""
        at = dt_util.parse_datetime(held["at"]) if held.get("at") else None
        if at is not None and on is True and not want and now - at < timedelta(minutes=guard["min_on_min"]):
            return "min_on"
        if at is not None and on is False and want and now - at < timedelta(minutes=guard["min_off_min"]):
            return "min_off"
        times = [t for t in held.get("times") or [] if (dt_util.parse_datetime(t) or now) > now - timedelta(hours=1)]
        held["times"] = times
        if guard["max_switches_h"] and len(times) >= guard["max_switches_h"]:
            return "max_switches"
        return None

    def _release(self, entity: str, back: bool | None, now: datetime, reason: str) -> None:
        held = self.held.get(entity)
        if held is None:
            return
        on = self._is_on(entity)
        rule = next((r for r in rules_of(self.hass) if r["id"] == held.get("rule")), None)
        at = dt_util.parse_datetime(held["at"]) if held.get("at") else None
        if rule is not None and at is not None and on is True and back is False and \
                now - at < timedelta(minutes=rule["guard"]["min_on_min"]):
            return  # stays on its minimum time first
        self.held.pop(entity, None)
        self._dirty += 1
        if back is not None and on is not None and on != back:
            self._switch(entity, back, rule["name"] if rule else "", reason, None, now)
        else:
            from .house_debug import hlog  # noqa: PLC0415

            hlog(self.hass, "rules", "info", reason, names=[rule["name"]] if rule else [], text=self._name(entity))

    def _switch(self, entity: str, on: bool, rule_name: str, reason: str, held: dict[str, Any] | None,
                now: datetime) -> None:
        from homeassistant.core import Context  # noqa: PLC0415

        from .house_debug import hlog  # noqa: PLC0415

        if held is not None:
            held.update({"set": on, "at": now.isoformat(), "times": [*(held.get("times") or []), now.isoformat()][-20:]})
        self._dirty += 1
        domain = entity.split(".", 1)[0]
        rc_data(self.hass).setdefault("switch_why", {})[entity] = "rule"
        hlog(self.hass, "rules", "on" if on else "off", reason, names=[rule_name] if rule_name else [], text=self._name(entity))

        async def call() -> None:
            try:
                await self.hass.services.async_call(domain if domain in ("switch", "input_boolean") else "homeassistant",
                                                    "turn_on" if on else "turn_off", {"entity_id": entity},
                                                    blocking=True, context=Context())
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Energy rules: could not switch %s: %s", entity, err)
                hlog(self.hass, "rules", "blocked", "rule_switch_failed", names=[rule_name] if rule_name else [],
                     text=f"{self._name(entity)}: {err}")

        self.hass.async_create_task(call())

    def _week(self, rule_id: str, now: datetime) -> dict[str, float]:
        today = dt_util.as_local(now).date()
        days = {(today - timedelta(days=i)).isoformat() for i in range(7)}
        rows = [v for d, v in (self.stats.get(rule_id) or {}).items() if d in days]
        return {"n": sum(int(v.get("n", 0)) for v in rows), "min": sum(int(v.get("min", 0)) for v in rows)}

    def _prune(self, now: datetime) -> None:
        ids = {r["id"] for r in rules_of(self.hass)}
        for rid in list(self.state):
            if rid not in ids:
                self.state.pop(rid, None)
        cut = (dt_util.as_local(now).date() - timedelta(days=KEEP_DAYS)).isoformat()
        for rid in list(self.stats):
            self.stats[rid] = {d: v for d, v in self.stats[rid].items() if d >= cut}
            if not self.stats[rid]:
                self.stats.pop(rid)

    def _notify_car(self, rule: dict[str, Any], res: dict[str, Any]) -> None:
        key = f"{rule['id']}|{res.get('start')}"
        if key in self._notified:
            return
        self._notified.add(key)
        from homeassistant.components import persistent_notification  # noqa: PLC0415

        nl = (self.hass.config.language or "en").startswith("nl")
        start = dt_util.as_local(dt_util.parse_datetime(res["start"]) or dt_util.utcnow()).strftime("%H:%M")
        end = dt_util.as_local(dt_util.parse_datetime(res["end"]) or dt_util.utcnow()).strftime("%H:%M")
        eur = res.get("eur")
        msg = (f"Nu is de goedkoopste tijd om de auto te laden: {start}–{end}" if nl
               else f"Now is the cheapest time to charge the car: {start}–{end}")
        if isinstance(eur, (int, float)):
            msg += f" (€ {eur:.2f}/kWh)".replace(".", ",") if nl else f" (€{eur:.2f}/kWh)"
        persistent_notification.async_create(self.hass, msg, title=rule["name"], notification_id=f"{DOMAIN}_rule_{rule['id']}")

    # --- for the panel --------------------------------------------------------------
    def status(self) -> dict[str, Any]:
        if not self.last.get("at"):
            self.run()
        return {**self.last, "templates": TEMPLATES, "candidates": self._candidates()}

    def _candidates(self) -> list[dict[str, Any]]:
        """Devices RoomControl knows: room switches (metered first) and planned switches."""
        out: dict[str, dict[str, Any]] = {}
        offpay = rc_data(self.hass).get("offpay")
        metered = {}
        try:
            metered = offpay.switches() if offpay is not None else {}
        except Exception:  # noqa: BLE001
            metered = {}
        learning = getattr(offpay, "learning", None)
        for key, entity in metered.items():
            run_w = None
            if learning is not None and (lr := getattr(learning, "learners", {}).get(key)) is not None:
                run_w = (getattr(lr, "data", {}) or {}).get("run_w")
            out[entity] = {"entity": entity, "name": self._name(entity), "meter": True,
                           "kw": round(run_w / 1000, 2) if isinstance(run_w, (int, float)) else None}
        for room in rc_data(self.hass).get("rooms") or []:
            for sw in room.get("switches") or []:
                e = sw.get("entity_id") if isinstance(sw, dict) else None
                if e and e not in out and e.startswith("switch."):
                    out[e] = {"entity": e, "name": self._name(e), "meter": False, "kw": None}
        return sorted(out.values(), key=lambda d: (not d["meter"], d["name"].lower()))

    def preview(self, raw: dict[str, Any]) -> dict[str, Any]:
        """What a (draft) rule would want per quarter over the next 24 hours."""
        rule = clean_rule(raw)
        if rule is None:
            return {"quarters": []}
        planner = rc_data(self.hass).get("planner")
        now = dt_util.utcnow()
        rows = planner.quarters(now + timedelta(hours=24)) if planner is not None else []
        meter = rc_data(self.hass).get("meter")
        profile = (meter.use_profile() or {}).get("kw") if meter is not None else None
        p, out = rule["params"], []
        price_rows = [{"start": r["start"], "end": r["end"], "price": r["buy"]} for r in rows if r.get("buy") is not None]
        block = None
        if rule["template"] in ("delay", "car_cheap"):
            block = pick_block(price_rows, _num(p.get("hours"), 2.0) or 2.0, now, ready_at(p.get("ready"), now))
        on_min, max_min = 0, (_num(p.get("max_h"), 0.0) or 0.0) * 60
        for r in rows:
            use = profile[dt_util.as_local(r["start"]).hour] if profile else 0.0
            surplus = (r.get("sun_kw") or 0.0) - use
            want = False
            if rule["template"] == "sun_surplus":
                want = surplus >= (_num(p.get("on_kw"), 1.5) or 0.0) and (max_min <= 0 or on_min < max_min)
                on_min += 15 if want else 0
            elif rule["template"] == "negative_price":
                want = r.get("buy") is not None and r["buy"] < (_num(p.get("below"), 0.0) or 0.0)
            elif block is not None:
                want = block["start"] <= r["start"] < block["end"]
            out.append({"start": r["start"].isoformat(), "want": want, "buy": r.get("buy"),
                        "sun_kw": round(r.get("sun_kw") or 0.0, 2), "use_kw": round(use, 2)})
        return {"quarters": out, "block": None if block is None else {
            "start": block["start"].isoformat(), "end": block["end"].isoformat(), "eur": round(block["avg"], 4)}}
