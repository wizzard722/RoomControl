"""WashData (HACS integration ``ha_washdata``) as a source for washing machines,
dryers and dishwashers.

WashData watches an appliance through the power sensor of its plug, recognises
the program and says how long is left. RoomControl reads it, it does not
control it (no pause/resume):

- a WashData device is linked to the RoomControl device (metered switch or
  meter) with the same power sensor, so nothing has to be set up;
- ``status()`` gives per device its state, program, minutes left, progress,
  phase and when it is done, for the home page, the room and Planning;
- the planner plans a "task" with the program's real duration and kWh (median
  of the last runs WashData reported, else its "last cycle" sensors) and keeps
  the plug on while WashData says a program is running;
- at the end of a program (event ``ha_washdata_cycle_ended``) the room's "What
  happened" gets the program, kWh and cost, and the "done" message is sent
  once: by WashData when it has its own finish notification, else by
  RoomControl (device_watch), with the program's name.

Runs per WashData device are kept in .storage/roomcontrol.washdata.
"""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .data import rc_data

_LOGGER = logging.getLogger(__name__)

WD_DOMAIN = "ha_washdata"
EVENT_STARTED = "ha_washdata_cycle_started"
EVENT_ENDED = "ha_washdata_cycle_ended"
STORAGE_KEY = "roomcontrol.washdata"
MAX_RUNS = 20

# State sensor values (sensor.<name>_state).
RUNNING = frozenset({"starting", "running", "paused", "user_paused", "ending", "anti_wrinkle"})
WAITING = frozenset({"delay_wait"})  # loaded, waits for its own delayed start
DONE = frozenset({"finished", "clean"})  # "clean": done, the load is still inside
NO_PROGRAM = frozenset({"", "off", "unknown", "unavailable", "none", "detecting...", "starting"})

# Entity unique ids are "<entry id>_<key>".
KEYS = {
    "state": "washer_state",
    "running": "running",
    "program": "washer_program",
    "remaining": "time_remaining",
    "progress": "cycle_progress",
    "phase": "current_phase",
    "last_min": "last_cycle_duration",
    "last_kwh": "last_cycle_energy",
}


def _float(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out else None  # not NaN


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


def entries(hass: HomeAssistant) -> list[Any]:
    """WashData's config entries that are not disabled."""
    return [e for e in hass.config_entries.async_entries(WD_DOMAIN) if not e.disabled_by]


def _entities(hass: HomeAssistant, entry_id: str) -> dict[str, str]:
    """name in KEYS → entity id of one WashData device."""
    reg = er.async_get(hass)
    by_uid = {ent.unique_id: ent.entity_id for ent in er.async_entries_for_config_entry(reg, entry_id)}
    return {name: eid for name, key in KEYS.items() if (eid := by_uid.get(f"{entry_id}_{key}"))}


def _area(hass: HomeAssistant, entry_id: str, sensor: str | None) -> str | None:
    """Area of the WashData device, else of its power sensor."""
    dev = dr.async_get(hass).async_get_device(identifiers={(WD_DOMAIN, entry_id)})
    if dev is not None and dev.area_id:
        return dev.area_id
    if sensor and (ent := er.async_get(hass).async_get(sensor)) is not None:
        if ent.area_id:
            return ent.area_id
        if ent.device_id and (d := dr.async_get(hass).async_get(ent.device_id)) is not None:
            return d.area_id
    return None


def _links(hass: HomeAssistant) -> dict[str, str]:
    """power sensor → RoomControl device key ("<area>|<part key>")."""
    learning = rc_data(hass).get("device_learning")
    sensors: dict[str, str] = getattr(learning, "sensors", None) or {}
    out: dict[str, str] = {}
    for key, sensor in sorted(sensors.items()):
        out.setdefault(sensor, key)
    return out


class WashData:
    """Reads WashData's devices and remembers their finished runs."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORAGE_KEY)
        self.runs: dict[str, list[dict[str, Any]]] = {}  # entry id → last runs
        self._unsubs: list[CALLBACK_TYPE] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        runs = data.get("runs")
        if isinstance(runs, dict):
            self.runs = {k: [r for r in v if isinstance(r, dict)] for k, v in runs.items() if isinstance(v, list)}

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"runs": self.runs}, 30)

    @callback
    def start(self) -> None:
        self._unsubs.append(self.hass.bus.async_listen(EVENT_ENDED, self._on_ended))
        self._unsubs.append(self.hass.bus.async_listen(EVENT_STARTED, self._on_started))

    @callback
    def shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []

    # ── devices ────────────────────────────────────────────────────────────

    def devices(self) -> list[dict[str, Any]]:
        """Every WashData device with what it shows now."""
        hass = self.hass
        links = _links(hass)
        now = dt_util.utcnow()
        out: list[dict[str, Any]] = []
        for entry in entries(hass):
            conf = {**entry.data, **entry.options}
            sensor = conf.get("power_sensor") if isinstance(conf.get("power_sensor"), str) else None
            ents = _entities(hass, entry.entry_id)

            def val(name: str, ents: dict[str, str] = ents) -> str | None:
                st = hass.states.get(ents[name]) if name in ents else None
                return None if st is None else st.state

            state = (val("state") or "unknown").lower()
            running = state in RUNNING or val("running") == "on"
            program = val("program")
            if program is None or program.strip().lower() in NO_PROGRAM:
                program = None
            remaining = _float(val("remaining"))
            progress = _float(val("progress"))
            phase = val("phase")
            if phase is None or phase.strip().lower() in NO_PROGRAM:
                phase = None
            key = links.get(sensor) if sensor else None
            fig = self.figures(entry.entry_id)
            out.append({
                "entry_id": entry.entry_id, "name": entry.title, "type": conf.get("device_type") or "other",
                "sensor": sensor, "key": key,
                "area": key.partition("|")[0] if key else _area(hass, entry.entry_id, sensor),
                "entity": ents.get("state"), "state": state, "running": running, "waiting": state in WAITING,
                "done": state in DONE, "program": program,
                "remaining_min": None if remaining is None or not running else round(remaining),
                "progress": None if progress is None or not running else round(progress),
                "phase": phase if running else None,
                "ends_at": (now + timedelta(minutes=remaining)).isoformat() if running and remaining is not None else None,
                "notifies": bool(conf.get("notify_finish_services") or conf.get("notify_actions")),
                "hours": fig["hours"], "kwh": fig["kwh"],
                "last": (self.runs.get(entry.entry_id) or [{}])[-1] or None,
            })
        return out

    def figures(self, entry_id: str) -> dict[str, float | None]:
        """A program's usual duration (h) and kWh: the median of the last runs,
        else WashData's "last cycle" sensors."""
        runs = self.runs.get(entry_id) or []
        hours = _median([r["min"] / 60 for r in runs if _float(r.get("min"))])
        kwh = _median([r["kwh"] for r in runs if _float(r.get("kwh"))])
        if hours is None or kwh is None:
            ents = _entities(self.hass, entry_id)
            if hours is None and "last_min" in ents and (st := self.hass.states.get(ents["last_min"])) is not None:
                minutes = _float(st.state)
                hours = minutes / 60 if minutes else None
            if kwh is None and "last_kwh" in ents and (st := self.hass.states.get(ents["last_kwh"])) is not None:
                kwh = _float(st.state) or None
        return {"hours": None if hours is None else round(hours, 2), "kwh": None if kwh is None else round(kwh, 3)}

    def for_key(self, key: str | None) -> dict[str, Any] | None:
        """The WashData device linked to a RoomControl device key."""
        if not key:
            return None
        return next((d for d in self.devices() if d["key"] == key), None)

    def keys(self) -> set[str]:
        """RoomControl device keys that WashData follows."""
        links = _links(self.hass)
        out: set[str] = set()
        for entry in entries(self.hass):
            sensor = {**entry.data, **entry.options}.get("power_sensor")
            if isinstance(sensor, str) and sensor in links:
                out.add(links[sensor])
        return out

    def running(self, key: str | None) -> bool:
        dev = self.for_key(key)
        return bool(dev and dev["running"])

    def status(self) -> list[dict[str, Any]]:
        return self.devices()

    # ── events ─────────────────────────────────────────────────────────────

    def _device(self, entry_id: Any) -> dict[str, Any] | None:
        return next((d for d in self.devices() if d["entry_id"] == entry_id), None)

    @callback
    def _on_started(self, event: Event[dict[str, Any]]) -> None:
        dev = self._device(event.data.get("entry_id"))
        if dev is None:
            return
        program = event.data.get("program")
        self._note(dev, "washdata_start", [str(program)] if program and str(program).lower() not in NO_PROGRAM else [])

    @callback
    def _on_ended(self, event: Event[dict[str, Any]]) -> None:
        data = event.data
        entry_id = data.get("entry_id")
        dev = self._device(entry_id)
        if dev is None:
            return
        raw = data.get("cycle_data")
        cycle: dict[str, Any] = raw if isinstance(raw, dict) else {}
        seconds = _float(data.get("duration")) or _float(cycle.get("duration")) or 0.0
        wh = _float(cycle.get("energy_wh"))
        program = data.get("program")
        program = None if program is None or str(program).strip().lower() in NO_PROGRAM else str(program)
        run = {"at": dt_util.utcnow().isoformat(), "min": round(seconds / 60, 1),
               "kwh": None if wh is None else round(wh / 1000, 3), "program": program}
        if seconds >= 60:
            self.runs[str(entry_id)] = [*self.runs.get(str(entry_id), []), run][-MAX_RUNS:]
            self._save()
        self._note(dev, "washdata_done", [program] if program else [])
        watch = rc_data(self.hass).get("device_watch")
        if watch is not None and dev["key"] and not dev["notifies"]:
            watch.washdata_done(dev["key"], run)

    def _note(self, dev: dict[str, Any], reason: str, items: list[str]) -> None:
        """In the room's "What happened" and the house debug log."""
        from .house_debug import hlog  # noqa: PLC0415

        hlog(self.hass, "devices", "info", reason, names=[dev["name"]], text=" · ".join(items), area=dev["area"])
        light = rc_data(self.hass).get("entities", {}).get(dev["area"] or "")
        if light is not None and hasattr(light, "_debug"):
            light._debug.append({"at": dt_util.utcnow().isoformat(), "kind": "info", "reason": reason,
                                 "bundles": [dev["name"]], "items": items or [dev["name"]]})


def get(hass: HomeAssistant) -> WashData | None:
    return rc_data(hass).get("washdata")

