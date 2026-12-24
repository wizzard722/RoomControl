"""Merge a panel page's save with what changed on the server in the meantime.

A room page saves all rooms, from the copy it loaded when it opened. Without
a merge it would put back old values that another page, a switch or an action
(`save_alarm_clock`) changed since. The page therefore also sends that copy
(`base`): only what differs from it was changed on the page.
"""
from __future__ import annotations

from typing import Any

_MISSING = object()


def merge_items(
    base: list[dict[str, Any]], new: list[dict[str, Any]], stored: list[dict[str, Any]], key: str
) -> list[dict[str, Any]]:
    """`stored` with the changes from `base` to `new`, item by item (`key` = its id)."""
    if not all(item.get(key) for item in (*base, *new, *stored)):
        return new
    before = {item[key]: item for item in base}
    now = {item[key]: item for item in stored}
    out: list[dict[str, Any]] = []
    for item in new:
        old, current = before.get(item[key]), now.get(item[key])
        if old is not None and current is not None:
            out.append(_merge_item(old, item, current))
        elif old != item:  # added or changed on the page; else removed elsewhere
            out.append(item)
    kept = {item[key] for item in new} | before.keys()
    return out + [item for item in stored if item[key] not in kept]  # added elsewhere


def _merge_item(old: dict[str, Any], new: dict[str, Any], stored: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field in dict.fromkeys((*stored, *new)):
        was, value, current = (d.get(field, _MISSING) for d in (old, new, stored))
        if value == was:
            value = current
        elif field == "alarm_clocks" and isinstance(value, list):
            value = merge_items(old.get(field) or [], value, stored.get(field) or [], "id")
        if value is not _MISSING:
            out[field] = value
    return out
