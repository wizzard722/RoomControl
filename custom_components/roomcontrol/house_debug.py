"""The house's debug log: what RoomControl did for the house-wide options, and why.

Like a room's log (debug_log.DebugBuffer, kept a week), saved to
.storage/roomcontrol.debug___house__. Every entry belongs to one option,
as item "opt:<option>" (alarm, presence, vacation, dim, smoke, texts,
notify, nspanel, tags, doorbell, heating, vacuum, devices, contract, plan,
rules, ev, sun). Writers call `hlog`; entries look like the room's:

 {"at", "kind": "on" | "off" | "info" | "blocked" | ..., "reason": "...",
  "items": ["opt:<option>"], "bundles": [names], "text": "free detail", ...}

`HouseWatch` logs what follows from Home Assistant states (persons, the
vacation / leave / all-dim / late-home switches); the modules log their own
actions. `house_now` gives the "Nu" chips per option for the Debug tab.
"""
from __future__ import annotations

from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .data import rc_data
from .const import DOMAIN, SIGNAL_CONFIG_UPDATED
from .debug_log import DebugBuffer

HOUSE = "__house__"

# The options per page (Debug tab on Settings, Alarm, Energy and Charging station).
PAGES: dict[str, list[str]] = {
    "settings": ["presence", "vacation", "dim", "smoke", "texts", "notify", "nspanel", "tags", "doorbell",
                 "heating", "vacuum", "devices", "departure"],
    "alarm": ["alarm"],
    "energy": ["contract", "plan", "rules", "ev", "sun"],
    "ev": ["ev"],  # the Charging station page's own Debug tab
}
OPTIONS = list(dict.fromkeys(o for opts in PAGES.values() for o in opts))
ICONS = {
    "alarm": "mdi:shield-home-outline", "presence": "mdi:home-account", "vacation": "mdi:palm-tree",
    "dim": "mdi:brightness-4", "smoke": "mdi:smoke-detector-variant", "texts": "mdi:message-text-outline",
    "notify": "mdi:bell-outline", "nspanel": "mdi:tablet-dashboard", "tags": "mdi:nfc-variant",
    "doorbell": "mdi:doorbell", "heating": "mdi:radiator", "vacuum": "mdi:robot-vacuum",
    "devices": "mdi:power-plug-outline", "contract": "mdi:currency-eur", "plan": "mdi:calendar-clock", "rules": "mdi:script-text-outline",
    "ev": "mdi:ev-station", "sun": "mdi:solar-power", "departure": "mdi:home-export-outline",
}


def house_log(hass: HomeAssistant) -> DebugBuffer:
    """The house log (made on first use; loaded from storage at setup)."""
    data = rc_data(hass)
    buf = data.get("house_debug")
    if buf is None:
        buf = data["house_debug"] = DebugBuffer(HOUSE)
    return buf


@callback
def hlog(hass: HomeAssistant, opt: str, kind: str, reason: str, text: str = "",
         names: list[str] | None = None, **details: Any) -> None:
    """One entry in the house log for option `opt`."""
    entry: dict[str, Any] = {"at": dt_util.utcnow().isoformat(), "kind": kind, "reason": reason,
                             "items": [f"opt:{opt}"], "bundles": list(names or [])}
    if text:
        entry["text"] = str(text)
    entry.update({k: v for k, v in details.items() if v is not None})
    try:
        house_log(hass).append(entry)
    except Exception:  # noqa: BLE001 - logging must never break what is logged
        pass


def area_name(hass: HomeAssistant, area_id: str | None) -> str | None:
    """The area's name for the log (the id when the registry can't tell)."""
    if not area_id:
        return None
    try:
        from homeassistant.helpers import area_registry as ar  # noqa: PLC0415

        # Only a registry that is there (async_get would make an empty one).
        area = ar.async_get(hass).async_get_area(area_id) if ar.DATA_REGISTRY in hass.data else None
    except Exception:  # noqa: BLE001 - logging must never break what is logged
        area = None
    return area.name if area else area_id


def _name(hass: HomeAssistant, entity_id: str) -> str:
    st = hass.states.get(entity_id)
    return (st.attributes.get("friendly_name") if st else None) or entity_id


def _who(event: Event[EventStateChangedData]) -> str:
    """By a person (a user in Home Assistant) or automatically."""
    ctx = getattr(event, "context", None)
    return "user" if ctx is not None and ctx.user_id else "auto"


class HouseWatch:
    """Logs house states that change: persons home / away, Vacation, Leave,
    All dim and the "Later thuis" switches."""

    SWITCHES = {f"{DOMAIN}_vacation": ("vacation", "vacation"), f"{DOMAIN}_leave": ("vacation", "leave"),
                f"{DOMAIN}_all_dim": ("dim", "all_dim")}

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._unsubs: list[CALLBACK_TYPE] = []
        self._track: CALLBACK_TYPE | None = None
        self._home: bool | None = None

    def start(self) -> None:
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync))
        self._sync()

    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._track:
            self._track()
            self._track = None

    def _switches(self) -> dict[str, tuple[str, str]]:
        reg = er.async_get(self.hass)
        out = {}
        for unique, what in self.SWITCHES.items():
            if entity_id := reg.async_get_entity_id("switch", DOMAIN, unique):
                out[entity_id] = what
        for entry in reg.entities.values():
            if entry.platform == DOMAIN and entry.domain == "switch" and (entry.unique_id or "").startswith(f"{DOMAIN}_late_"):
                out[entry.entity_id] = ("presence", "late_home")
        return out

    @callback
    def _sync(self, *_: Any) -> None:
        from .rooms import anyone_home, household_persons  # noqa: PLC0415

        self._sw = self._switches()
        self._persons = household_persons(self.hass)
        self._home = anyone_home(self.hass)
        if self._track:
            self._track()
        watch = [*self._persons, *self._sw]
        self._track = async_track_state_change_event(self.hass, watch, self._on_change) if watch else None

    @callback
    def _on_change(self, event: Event[EventStateChangedData]) -> None:
        from .rooms import anyone_home  # noqa: PLC0415

        old, new = event.data.get("old_state"), event.data.get("new_state")
        if new is None or old is None or old.state == new.state:
            return
        entity_id = new.entity_id
        if entity_id in self._sw:
            opt, what = self._sw[entity_id]
            if new.state in ("on", "off"):
                hlog(self.hass, opt, new.state, f"{what}_{new.state}", names=[_name(self.hass, entity_id)],
                     by=_who(event))
            return
        if new.state == "home" or old.state == "home":
            hlog(self.hass, "presence", "info", "person_home" if new.state == "home" else "person_away",
                 names=[_name(self.hass, entity_id)],
                 text="" if new.state in ("home", "not_home") else new.state)  # a zone's name
        home = anyone_home(self.hass)
        if home != self._home:
            self._home = home
            hlog(self.hass, "presence", "info", "someone_home" if home else "nobody_home_now")


# ── "Nu" per option ────────────────────────────────────────────────────────


def _chip(key: str, tone: str = "", **vars_: Any) -> dict[str, Any]:
    return {"k": key, "tone": tone, "v": {k: v for k, v in vars_.items() if v is not None}}


def _switch_on(hass: HomeAssistant, unique: str) -> bool | None:
    entity_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, unique)
    st = hass.states.get(entity_id) if entity_id else None
    return None if st is None else st.state == "on"


def _now_for(hass: HomeAssistant, opt: str) -> list[dict[str, Any]]:  # noqa: C901, PLR0912
    data = rc_data(hass)
    out: list[dict[str, Any]] = []
    if opt == "alarm" and (alarm := data.get("alarm")) is not None:
        state = alarm.state()
        out.append(_chip("hdbg.n_alarm", "alarm" if state and state.startswith("armed") else "", state=state or "—"))
        if alarm.timer():
            out.append(_chip("hdbg.n_alarm_timer", "info"))
        if up := alarm.upcoming(24):
            out.append(_chip("hdbg.n_next", "", at=up[0].get("at"), what=up[0].get("name") or up[0].get("kind")))
    elif opt == "presence":
        from .rooms import anyone_home, household_persons  # noqa: PLC0415

        persons = household_persons(hass)
        home = [_name(hass, p) for p in persons if (st := hass.states.get(p)) is not None and st.state == "home"]
        out.append(_chip("hdbg.n_home" if anyone_home(hass) else "hdbg.n_nobody", "green" if home else "",
                         n=len(home), total=len(persons), names=", ".join(home)))
    elif opt == "vacation":
        for unique, key in ((f"{DOMAIN}_vacation", "hdbg.n_vacation"), (f"{DOMAIN}_leave", "hdbg.n_leave")):
            if (on := _switch_on(hass, unique)) is not None:
                out.append(_chip(key + ("_on" if on else "_off"), "on" if on else ""))
    elif opt == "dim":
        if (on := _switch_on(hass, f"{DOMAIN}_all_dim")) is not None:
            out.append(_chip("hdbg.n_dim_on" if on else "hdbg.n_dim_off", "on" if on else ""))
    elif opt == "smoke" and (smoke := data.get("smoke")) is not None:
        smoke_st = smoke.status()
        out.append(_chip("hdbg.n_smoke_on" if smoke_st.get("active") else "hdbg.n_smoke_off",
                         "alarm" if smoke_st.get("active") else "green", since=smoke_st.get("since")))
    elif opt == "heating":
        from .heating import general_cfg, schedule_name, selector_value  # noqa: PLC0415

        ctl = data.get("heating_ctl")
        sel = general_cfg(hass).get("selector")
        if ctl is not None:
            sit = ctl.situations()
            rule = next((r for r in ("armed_away", "armed_vacation", "armed_home", "armed_night", "disarmed") if sit.get(r)), None)
            out.append(_chip("hdbg.n_heat_rule", "", rule=rule or "—"))
            if sit.get("holiday"):
                out.append(_chip("hdbg.n_holiday", "info"))
        if sel and (value := selector_value(hass, sel)) is not None:
            out.append(_chip("hdbg.n_schedule", "on", name=schedule_name(hass, None, value)))
    elif opt == "vacuum" and (vac := data.get("vacuums")) is not None:
        waiting = [k for k, s in getattr(vac, "states", {}).items() if getattr(s, "waiting_until", None)]
        nexts = [s.next for s in getattr(vac, "states", {}).values() if getattr(s, "next", None)]
        if waiting:
            out.append(_chip("hdbg.n_vac_waiting", "info", n=len(waiting)))
        if nexts:
            out.append(_chip("hdbg.n_vac_next", "", at=min(nexts).isoformat()))
    elif opt == "ev" and (energy := data.get("energy")) is not None:
        try:
            ev_st: dict[str, Any] = energy.status()
        except Exception:  # noqa: BLE001
            ev_st = {}
        ev = ev_st.get("car") if isinstance(ev_st.get("car"), dict) else {}
        if not ev:
            return out
        charging = bool(ev.get("charging"))
        out.append(_chip("hdbg.n_ev_on" if charging else "hdbg.n_ev_off", "on" if charging else "",
                         kw=ev.get("kw"), soc=ev.get("soc_est")))
    elif opt == "contract":
        from .tariff import buy_now  # noqa: PLC0415

        try:
            price = buy_now(hass)
        except Exception:  # noqa: BLE001
            price = None
        if isinstance(price, (int, float)):
            out.append(_chip("hdbg.n_price", "", eur=round(price, 3)))
    elif opt == "plan" and (planner := data.get("planner")) is not None:
        try:
            plan_st: dict[str, Any] = planner.status()
        except Exception:  # noqa: BLE001
            plan_st = {}
        running = [d for d in (plan_st.get("devices") or []) if isinstance(d, dict) and d.get("on")]
        out.append(_chip("hdbg.n_plan_on" if running else "hdbg.n_plan_idle", "on" if running else "", n=len(running)))
    elif opt == "rules" and (rules := data.get("energy_rules")) is not None:
        last = rules.last or {}
        active = [r for r in last.get("rules") or [] if r.get("want") is True]
        advice = last.get("advice") or []
        out.append(_chip("hdbg.n_rules_on" if active else "hdbg.n_rules_idle", "on" if active else "",
                         n=len(active), a=len(advice)))
    return out


def house_now(hass: HomeAssistant, opts: list[str]) -> dict[str, Any]:
    chips: list[dict[str, Any]] = []
    for opt in opts:
        try:
            chips += [{**c, "opt": opt} for c in _now_for(hass, opt)]
        except Exception:  # noqa: BLE001 - "Nu" must never break the Debug tab
            continue
    return {"house": True, "chips": chips}


def house_items(opts: list[str]) -> list[dict[str, Any]]:
    return [{"key": f"opt:{o}", "opt": o, "name": o, "kind": "opt", "icon": ICONS.get(o), "entities": []} for o in opts]


def house_debug(hass: HomeAssistant, page: str | None, day: int | None, item: str | None,
                limit: int = 300) -> dict[str, Any]:
    """WS get_debug for area "__house__": like a room's, for the options of `page`."""
    opts = PAGES.get(page or "", OPTIONS)
    keys = {f"opt:{o}" for o in opts}
    buf = house_log(hass)
    def mine(e: dict[str, Any]) -> bool:
        return bool(keys & set(e.get("items") or []))

    result: dict[str, Any] = {"now": house_now(hass, opts if not item else [item.split(":", 1)[-1]]), "upcoming": []}
    if day is None:
        result["entries"] = [e for e in buf.newest(0) if mine(e)][:limit]
        return result
    if item:
        entries = buf.day(day, item)
        counts = buf.counts(item)
    else:
        entries = [e for e in buf.day(day) if mine(e)]
        start_counts = [0] * len(buf.counts())
        for d in range(len(start_counts)):
            start_counts[d] = sum(1 for e in buf.day(d) if mine(e))
        counts = start_counts
    result.update({"entries": entries, "counts": counts, "items": house_items(opts)})
    return result


@callback
def sent(hass: HomeAssistant, source: str, message: str, to: list[str] | None = None) -> None:
    """A message went out (melding in Home Assistant, a device, NSPanel): Meldingen."""
    hlog(hass, "notify", "info", f"sent_{source}", text=message, to=", ".join(t for t in (to or []) if t) or None)
