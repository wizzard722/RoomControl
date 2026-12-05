"""Energy rules (Energie › Regels): rules the user makes for flexible devices.

Release R1: every rule runs in **advice** mode. RoomControl works out what
each rule wants and which layer would win for each device, logs it and
shows it in the panel, but it never switches anything for a rule yet.

Inside the general setting "energy":
 "rules": [{"id": "r_8f2c", "name": "Boiler op zon", "template": <template>,
            "mode": "off" | "advice",          # "auto" comes later; read as advice
            "params": {...per template...}}],  # list order = priority (first wins)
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
"Advice" = the winner is a rule whose wish differs from the device's state.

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

from .const import DOMAIN, SIGNAL_CONFIG_UPDATED

_LOGGER = logging.getLogger(__name__)

TEMPLATES: dict[str, dict[str, Any]] = {
    "sun_surplus": {"entity": None, "on_kw": 1.5, "off_kw": 0.6, "for_min": 5, "max_h": 3.0, "kw": None},
    "delay": {"entity": None, "hours": 2.0, "ready": "17:00"},
    "negative_price": {"entities": [], "below": 0.0},
    "car_cheap": {"hours": 3.0, "ready": "07:00", "notify": False},
}
MODES = ("off", "advice")
LAYERS = ("safety", "hand", "limits", "rules", "planning")
DEFAULT_HOLD_MIN = 60
KEEP_DAYS = 90
TICK = timedelta(minutes=1)


def _num(value: Any, default: float | None) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _cfg(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.get(DOMAIN, {}).get("settings", {}).get("energy") or {}


def new_id() -> str:
    return "r_" + uuid.uuid4().hex[:6]


def clean_rule(raw: Any) -> dict[str, Any] | None:
    """A rule with every param filled in (None: not a rule)."""
    if not isinstance(raw, dict) or raw.get("template") not in TEMPLATES:
        return None
    tpl = raw["template"]
    given = raw.get("params") if isinstance(raw.get("params"), dict) else {}
    params = {**TEMPLATES[tpl], **{k: v for k, v in given.items() if k in TEMPLATES[tpl]}}
    if tpl == "negative_price":
        params["entities"] = [e for e in params.get("entities") or [] if isinstance(e, str) and e]
    mode = raw.get("mode")
    return {"id": str(raw.get("id") or new_id()), "name": str(raw.get("name") or tpl),
            "template": tpl, "mode": "advice" if mode == "auto" else (mode if mode in MODES else "advice"),
            "params": params}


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
        if end is not None and end <= now:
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
        if start <= now < end:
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
        self._unsubs: list[CALLBACK_TYPE] = []
        self._dirty = 0

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.state = data.get("state") if isinstance(data.get("state"), dict) else {}
        self.stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"state": self.state, "stats": self.stats}, 30)

    def start(self) -> None:
        self._unsubs.append(async_track_time_interval(self.hass, self._tick, TICK))
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._tick))

    def shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    # --- what the house knows now -------------------------------------------------
    def _surplus_kw(self) -> float | None:
        planner = self.hass.data.get(DOMAIN, {}).get("planner")
        if planner is not None and hasattr(planner, "_surplus_w"):
            w = planner._surplus_w()  # noqa: SLF001 - the same reading Planning uses
            return None if w is None else w / 1000
        return None

    def _is_on(self, entity: str) -> bool | None:
        if entity == "car":
            energy = self.hass.data.get(DOMAIN, {}).get("energy")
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

    def _may_not_off(self, entity: str) -> bool:
        for room in self.hass.data.get(DOMAIN, {}).get("rooms") or []:
            for sw in room.get("switches") or []:
                if isinstance(sw, dict) and sw.get("entity_id") == entity and sw.get("may_off") is False:
                    return True
        return False

    def _hand(self, entity: str, now: datetime, hold_min: float) -> dict[str, Any] | None:
        if entity == "car":
            return None
        st = self.hass.states.get(entity)
        if st is None or not st.context or not st.context.user_id:
            return None
        if now - st.last_changed < timedelta(minutes=hold_min):
            until = st.last_changed + timedelta(minutes=hold_min)
            return {"want": st.state != "off", "why": "hand", "until": until.isoformat()}
        return None

    def _planning(self, entity: str) -> dict[str, Any] | None:
        planner = self.hass.data.get(DOMAIN, {}).get("planner")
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
            layers = {"safety": safety, "hand": self._hand(entity, now, hold), "limits": None,
                      "rules": entries, "planning": self._planning(entity)}
            win = arbitrate(entity, layers)
            win.update({"name": self._name(entity), "on": on})
            out_devices.append(win)
            if win.get("layer") == "rules" and win.get("want") is not None and win["want"] != on:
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
        start = dt_util.as_local(dt_util.parse_datetime(res["start"])).strftime("%H:%M")
        end = dt_util.as_local(dt_util.parse_datetime(res["end"])).strftime("%H:%M")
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
        offpay = self.hass.data.get(DOMAIN, {}).get("offpay")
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
        for room in self.hass.data.get(DOMAIN, {}).get("rooms") or []:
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
        planner = self.hass.data.get(DOMAIN, {}).get("planner")
        now = dt_util.utcnow()
        rows = planner.quarters(now + timedelta(hours=24)) if planner is not None else []
        meter = self.hass.data.get(DOMAIN, {}).get("meter")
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
