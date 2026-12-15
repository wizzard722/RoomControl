"""Energy → Fasen: the use per phase (L1, L2, L3), now and per hour today.

Only with three phases. Each room is on one phase (room option "phase");
its devices (the parts of energy.status()) count on that phase. Two
exceptions: a part of kind "ac" is the share of an air conditioner's
outdoor unit and counts on the outdoor unit's phase (general setting
"heating" → "outdoor"), and the car (charging) counts on the charger's phase.
What a phase's meter shows beyond that is "rest" (not assigned): devices
without a meter, and rooms without a phase.

Per local day the meter (energy_meter.py) keeps, under "phase":
 {"L1": {"total": [24 kWh], "rest": [24 kWh], "items": {"<area>|<key>": [24 kWh]},
         "names": {"<area>|<key>": name}, "peak_w": W, "peak_at": ISO time,
         "since": ISO time of the first tick that day}}
"since" lets the panel say "since 21:34" on the day counting began (e.g.
right after an update), when the day's kWh are still small.
for PARTS_DAYS days. "<area>|car" is the car.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

PHASES = ("L1", "L2", "L3")
VOLT = 230.0


def live_items(status: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Per phase what is known on it now: {"L1": [{"key", "area", "name", "kind", "watts", "est"}]}.

    Rooms without a phase are left out (see no_phase())."""
    out: dict[str, list[dict[str, Any]]] = {p: [] for p in PHASES}
    unit_phase = {u.get("name"): u.get("phase") for u in status.get("outdoor") or [] if u.get("phase") in PHASES}
    for area, room in (status.get("rooms") or {}).items():
        for part in room.get("parts") or []:
            w = part.get("watts")
            if w is None:
                continue
            ph = unit_phase.get(part.get("unit")) if part.get("kind") == "ac" else None
            ph = ph or room.get("phase")
            if ph not in out:
                continue
            out[ph].append({"key": f"{area}|{part.get('key')}", "area": area, "name": part.get("name") or part.get("key"),
                            "kind": part.get("kind"), "watts": round(float(w), 1), "est": part.get("source") == "estimate"})
    car = status.get("car") or {}
    if car.get("charging") and car.get("phase") in out:
        out[car["phase"]].append({"key": f"{car.get('room') or ''}|car", "area": car.get("room"), "name": car.get("name") or None,
                                  "kind": "car", "watts": round((car.get("kw") or 0.0) * 1000, 1), "est": True})
    return out


def no_phase(status: dict[str, Any]) -> list[dict[str, Any]]:
    """Rooms that have no phase set (they count as "rest" on some phase)."""
    return [{"area": a, "watts": round(r.get("watts") or 0.0, 1)}
            for a, r in (status.get("rooms") or {}).items() if not r.get("phase")]


def _hours(rec: dict[str, Any], key: str) -> list[float]:
    v = rec.get(key)
    if not isinstance(v, list) or len(v) != 24:
        v = rec[key] = [0.0] * 24
    return v


def add(day: dict[str, Any], status: dict[str, Any], hour: int, hours: float, now: datetime) -> None:
    """This tick's kWh per phase, per known item and the rest, into the day's hour."""
    if not status.get("three"):
        return
    phases = status.get("phases") or {}
    items = live_items(status)
    store = day.setdefault("phase", {})
    for ph in PHASES:
        pw = phases.get(ph)
        if pw is None:
            continue
        rec = store.setdefault(ph, {})
        known = 0.0
        per = rec.setdefault("items", {})
        names = rec.setdefault("names", {})
        for it in items[ph]:
            w = max(0.0, it["watts"])
            known += w
            if w <= 0:
                continue
            h = per.get(it["key"])
            if not isinstance(h, list) or len(h) != 24:
                h = per[it["key"]] = [0.0] * 24
            h[hour] = round(h[hour] + w / 1000 * hours, 5)
            if it["name"]:
                names[it["key"]] = it["name"]
        total = _hours(rec, "total")
        total[hour] = round(total[hour] + max(0.0, pw) / 1000 * hours, 5)
        rest = _hours(rec, "rest")
        rest[hour] = round(rest[hour] + max(0.0, pw - known) / 1000 * hours, 5)
        rec.setdefault("since", now.isoformat())
        if pw > (rec.get("peak_w") or 0.0):
            rec["peak_w"] = round(pw, 1)
            rec["peak_at"] = now.isoformat()


def view(status: dict[str, Any], day: dict[str, Any], fuse: float, now: datetime) -> dict[str, Any]:
    """Energy → Fasen: per phase now (W, A, items, rest) and today (hours, kWh per item, peak)."""
    if not status.get("three"):
        return {"three": False}
    phases = status.get("phases") or {}
    items = live_items(status)
    store = day.get("phase") or {}
    rows = []
    for ph in PHASES:
        pw = phases.get(ph)
        rec = store.get(ph) or {}
        per = rec.get("items") or {}
        names = rec.get("names") or {}
        by_key: dict[str, dict[str, Any]] = {}
        for it in items[ph]:
            by_key[it["key"]] = {**it, "kwh": 0.0}
        for key, hrs in per.items():
            kwh = round(sum(hrs), 4)
            if key in by_key:
                by_key[key]["kwh"] = kwh
            elif kwh >= 0.0005:
                area, _, part = key.partition("|")
                by_key[key] = {"key": key, "area": area or None, "name": names.get(key) or part,
                               "kind": "car" if part == "car" else part.split(":", 1)[0], "watts": 0.0, "est": part == "car", "kwh": kwh}
        shown = [x for x in by_key.values() if x["watts"] >= 1 or x["kwh"] >= 0.0005]
        shown.sort(key=lambda x: (-x["watts"], -x["kwh"]))
        known = sum(max(0.0, x["watts"]) for x in items[ph])
        total = rec.get("total") or [0.0] * 24
        rest = rec.get("rest") or [0.0] * 24
        rows.append({
            "phase": ph,
            "watts": None if pw is None else round(pw),
            "amps": None if pw is None else round(abs(pw) / VOLT, 1),
            "rest_w": None if pw is None else round(max(0.0, pw - known)),
            "items": shown,
            "hours": [round(v, 5) for v in total],
            "rest_hours": [round(v, 5) for v in rest],
            "item_hours": {k: [round(v, 5) for v in h] for k, h in per.items() if sum(h) > 0},
            "kwh": round(sum(total), 4),
            "rest_kwh": round(sum(rest), 4),
            "peak_a": round(rec["peak_w"] / VOLT, 1) if rec.get("peak_w") else None,
            "peak_at": rec.get("peak_at"),
        })
    starts = [str(r["since"]) for r in store.values() if isinstance(r, dict) and r.get("since")]
    return {"three": True, "fuse_a": fuse, "hour": now.hour, "phases": rows, "no_phase": no_phase(status),
            "since": min(starts) if starts else None}
