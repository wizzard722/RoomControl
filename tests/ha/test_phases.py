"""Energy → Fasen: use per phase now and per hour today (phases.py)."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from homeassistant.core import HomeAssistant

from custom_components.roomcontrol import phases as P
from custom_components.roomcontrol.data import rc_data

from .conftest import setup_rc

NOW = datetime(2026, 12, 15, 20, 14, tzinfo=timezone.utc)


def _status() -> dict:
    return {
        "three": True,
        "phases": {"L1": 4820.0, "L2": 1960.0, "L3": None},
        "rooms": {
            "woonkamer": {"phase": "L1", "watts": 207.0, "parts": [
                {"key": "switch:switch.tv", "kind": "switch", "name": "TV", "watts": 145.0},
                {"key": "bundle:g1", "kind": "bundle", "name": "Lampen", "watts": 62.0},
                {"key": "meter:sensor.x", "kind": "meter", "name": "X", "watts": None}]},
            "slaapkamer": {"phase": "L1", "watts": 600.0, "parts": [
                {"key": "ac:climate.slaap", "kind": "ac", "name": "Airco", "watts": 600.0, "source": "estimate", "unit": "Buiten"}]},
            "keuken": {"phase": "L2", "watts": 1480.0, "parts": [
                {"key": "switch:switch.vw", "kind": "switch", "name": "Vaatwasser", "watts": 1480.0}]},
            "garage": {"phase": None, "watts": 12.0, "parts": [
                {"key": "meter:sensor.g", "kind": "meter", "name": "Vriezer", "watts": 12.0}]},
        },
        "outdoor": [{"name": "Buiten", "phase": "L2"}, {"name": "Zonder", "phase": None}],
        "car": {"charging": True, "phase": "L1", "kw": 3.68, "room": "oprit", "name": "Auto"},
    }


def test_live_items_and_no_phase() -> None:
    items = P.live_items(_status())
    assert [i["name"] for i in items["L1"]] == ["TV", "Lampen", "Auto"]
    assert items["L1"][2] == {"key": "oprit|car", "area": "oprit", "name": "Auto", "kind": "car", "watts": 3680.0, "est": True}
    # the air conditioner's share counts on its outdoor unit's phase
    assert sorted((i["name"], i["est"]) for i in items["L2"]) == [("Airco", True), ("Vaatwasser", False)]
    assert items["L3"] == []
    assert P.no_phase(_status()) == [{"area": "garage", "watts": 12.0}]


def test_add_and_view() -> None:
    day: dict = {}
    st = _status()
    P.add(day, st, 20, 0.5, NOW)
    P.add(day, st, 20, 0.5, NOW)
    l1 = day["phase"]["L1"]
    assert l1["total"][20] == 4.82
    assert round(l1["rest"][20], 3) == round((4820 - 145 - 62 - 3680) / 1000, 3)
    assert l1["items"]["oprit|car"][20] == 3.68
    assert l1["peak_w"] == 4820.0 and l1["peak_at"] == NOW.isoformat()
    assert "L3" not in day["phase"]
    # something that ran earlier today but is off now still shows, with its kWh
    st2 = _status()
    st2["car"]["charging"] = False
    st2["phases"]["L1"] = 1000.0
    P.add(day, st2, 21, 0.5, NOW)
    v = P.view(st2, day, 25.0, NOW)
    assert v["three"] is True and v["fuse_a"] == 25.0 and v["hour"] == 20
    r1 = v["phases"][0]
    assert (r1["phase"], r1["watts"], r1["amps"]) == ("L1", 1000, 4.3)
    assert r1["rest_w"] == 1000 - 207
    assert [i["name"] for i in r1["items"]] == ["TV", "Lampen", "Auto"]
    car = r1["items"][2]
    assert (car["watts"], car["kwh"], car["kind"], car["est"]) == (0.0, 3.68, "car", True)
    assert r1["kwh"] == round(4.82 + 0.5, 2) and r1["peak_a"] == 21.0
    assert "oprit|car" in r1["item_hours"]
    assert v["phases"][2]["watts"] is None and v["phases"][2]["items"] == []
    assert v["no_phase"] == [{"area": "garage", "watts": 12.0}]
    # a name that was never seen falls back to the key
    day["phase"]["L2"]["items"]["keuken|switch:switch.old"] = [0.1] + [0.0] * 23
    v = P.view(st2, day, 25.0, NOW)
    assert any(i["name"] == "switch:switch.old" and i["kind"] == "switch" for i in v["phases"][1]["items"])


def test_one_phase_and_broken_store() -> None:
    day: dict = {}
    P.add(day, {"three": False}, 1, 0.1, NOW)
    assert day == {}
    assert P.view({"three": False}, {}, 25.0, NOW) == {"three": False}
    day = {"phase": {"L1": {"total": "x", "rest": [1.0], "items": {"a|b": "bad"}}}}
    P.add(day, _status(), 3, 1.0, NOW)
    assert len(day["phase"]["L1"]["total"]) == 24 and day["phase"]["L1"]["items"]["a|b"] == "bad"
    assert day["phase"]["L1"]["items"]["woonkamer|switch:switch.tv"][3] == 0.145


async def test_meter_phases(hass: HomeAssistant, entry, area) -> None:
    await setup_rc(hass, entry, rooms=[{"area_id": area.id, "lights": [], "motion_sensors": ["binary_sensor.m"]}],
                   settings={"energy": {"fuse_a": 35}})
    meter = rc_data(hass)["meter"]
    st = _status()
    rc_data(hass)["energy"] = SimpleNamespace(last_status=st, status=lambda: st)
    out = meter.phases()
    assert out["three"] is True and out["fuse_a"] == 35.0 and len(out["phases"]) == 3
    rc_data(hass)["energy"] = None
    assert meter.phases() == {"three": False}


def test_first_minutes_after_start() -> None:
    """Right after counting starts every device has only a few Wh: they still
    count, in the rows and in the chart, and "since" tells when it began."""
    day: dict = {}
    st = {"three": True, "phases": {"L1": 176.0, "L2": None, "L3": None}, "outdoor": [], "car": {},
          "rooms": {"kast": {"phase": "L1", "watts": 176.0, "parts": [
              {"key": "meter:a", "kind": "meter", "name": "Server", "watts": 82.0},
              {"key": "meter:b", "kind": "meter", "name": "Switch", "watts": 47.0},
              {"key": "meter:c", "kind": "meter", "name": "UDM", "watts": 47.0}]}}}
    for _ in range(8):  # four minutes of 30-second ticks
        P.add(day, st, 21, 30 / 3600, NOW)
    v = P.view(st, day, 25.0, NOW)
    l1 = v["phases"][0]
    assert v["since"] == NOW.isoformat()
    assert len(l1["item_hours"]) == 3  # each below 5 Wh, still in the chart
    assert abs(sum(h[21] for h in l1["item_hours"].values()) - l1["hours"][21]) < 0.0002 and l1["hours"][21] > 0
    assert abs(l1["kwh"] - 176 * 4 / 60 / 1000) < 0.0002
    assert [i["name"] for i in l1["items"]] == ["Server", "Switch", "UDM"] and all(i["kwh"] > 0.003 for i in l1["items"])
    assert P.view(st, {}, 25.0, NOW)["since"] is None
