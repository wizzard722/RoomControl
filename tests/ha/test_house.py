"""The house from the BAG: walls, neighbours, front facade, plan turn; the PDOK fetch."""
from __future__ import annotations

import math
from typing import Any

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.core import HomeAssistant

from custom_components.roomcontrol import house as H

LAT, LON = 52.1, 5.18


def _ll(x: float, y: float) -> list[float]:
    """Metres east / north of the home → [lon, lat]."""
    return [LON + x / (111_320.0 * math.cos(math.radians(LAT))), LAT + y / 110_540.0]


def _rot(x: float, y: float, deg: float) -> tuple[float, float]:
    """Turn a point clockwise (compass sense) by deg."""
    r = math.radians(deg)
    return (x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r))


def _row(turn: float = 3.0) -> list[dict[str, Any]]:
    """Five terraced houses 5.4 m wide, 10.2 m deep, street on the east; the
    home (the middle one) is around 0, 0; plus a shed in the garden."""
    feats: list[dict[str, Any]] = []
    for i in range(5):
        y0 = (i - 2) * 5.4 - 2.7
        box = [(-5.1, y0), (5.1, y0), (5.1, y0 + 5.4), (-5.1, y0 + 5.4), (-5.1, y0)]
        if i == 2:  # a few extra points on the walls, a tiny step: simplify drops them
            box = [(-5.1, y0), (0.0, y0), (5.1, y0), (5.1, y0 + 2.0), (5.1, y0 + 5.4),
                   (-5.1, y0 + 5.4), (-5.1, y0 + 5.45), (-5.15, y0 + 5.4), (-5.1, y0)]
        ring = [_ll(*_rot(x, y, turn)) for x, y in box]
        feats.append({"type": "Feature", "properties": {"identificatie": f"p{i}", "bouwjaar": 1978,
                                                        "status": "Pand in gebruik"},
                      "geometry": {"type": "Polygon", "coordinates": [ring]}})
    shed = [_ll(*_rot(x, y, turn)) for x, y in [(-12, -1), (-10, -1), (-10, 2), (-12, 2), (-12, -1)]]
    feats.append({"properties": {"identificatie": "shed", "bouwjaar": "?"},
                  "geometry": {"type": "MultiPolygon", "coordinates": [[shed]]}})
    feats.append({"properties": {"identificatie": "gone", "status": "Pand gesloopt"},
                  "geometry": {"type": "Polygon", "coordinates": [[_ll(0, 0), _ll(1, 0), _ll(1, 1)]]}})
    feats.append({"properties": {"identificatie": "tiny"},
                  "geometry": {"type": "Polygon", "coordinates": [[_ll(30, 30), _ll(31, 30), _ll(31, 31)]]}})
    feats.append({"geometry": {"type": "Point", "coordinates": _ll(0, 0)}})
    feats.append("bad")  # type: ignore[arg-type]
    return feats


def _bgt(mock: AiohttpClientMocker) -> None:
    mock.get(f"{H.BRK_URL}/perceel/items", json={"features": []})
    mock.get(f"{H.BGT_URL}/wegdeel/items", json={"features": []})
    mock.get(f"{H.BGT_URL}/openbareruimtelabel/items", json={"features": []})


def test_pure_helpers() -> None:
    assert H.rings(None) == [] and H.rings({"type": "Point", "coordinates": [1, 2]}) == []
    sq = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert H.area(sq) == 4.0 and H.area(sq[::-1]) == -4.0
    assert H.inside((1, 1), sq) and not H.inside((3, 1), sq)
    assert H.seg_dist((1, 1), (0, 0), (0, 0)) == pytest.approx(math.sqrt(2))
    assert H.bearing(1, 0) == 90 and H.bearing(0, -1) == 180
    assert H.turn_of([]) == 0 and H.front_of([], []) == 0
    edges = [{"len": 5.0, "facing": 80.0}]
    assert H.turn_of(edges) == -10
    assert H.house_front({"front": "x"}) is None


def test_buildings_row() -> None:
    addr = [_rot(4.0, 0.5, 3.0)]  # the address point lies near the street side
    out = H.buildings(_row(), LON, LAT, addr)
    assert out["home"] == 2
    ids = [b["id"] for b in out["buildings"]]
    assert ids == ["p0", "p1", "p2", "p3", "p4", "shed"]
    home = out["buildings"][2]
    assert len(home["edges"]) == 4 and home["year"] == 1978 and out["buildings"][5]["year"] is None
    facing = sorted(e["facing"] for e in home["edges"])
    assert [round(f / 90) * 90 + 3 for f in facing] == [3, 93, 183, 273]
    assert all(abs(f - g) < 1.5 for f, g in zip(facing, [3, 93, 183, 273], strict=True))
    shared = {round(e["facing"] / 90) % 4: e["shared"] for e in home["edges"]}
    assert shared[0] == 1.0 and shared[2] == 1.0 and shared[1] == 0 and shared[3] == 0
    front = home["edges"][home["front"]]
    assert round(front["facing"]) == 93
    assert home["rotate"] == 3.0
    assert home["size"] == [10.2, 5.4]
    # the plan outline runs square: every wall horizontal or vertical
    pts = home["outline"]
    for a, b in zip(pts, pts[1:] + pts[:1], strict=True):
        assert abs(a[0] - b[0]) < 0.1 or abs(a[1] - b[1]) < 0.1
    # without an address point: the longest free wall (both 10.2 deep row walls are shared,
    # the free walls are 5.4 long: the first one wins)
    plain = H.buildings(_row(), LON, LAT)["buildings"][2]
    assert round(plain["edges"][plain["front"]]["facing"]) in (93, 273)


def test_buildings_nearest_and_none() -> None:
    far = [f for f in _row() if isinstance(f, dict) and f.get("properties", {}).get("identificatie") == "shed"]
    # the home lies 10 m from the shed: nearest within 30 m
    assert H.buildings(far, LON, LAT)["home"] == 0
    assert H.buildings(far, LON + 0.01, LAT)["home"] is None
    assert H.buildings([], LON, LAT) == {"home": None, "buildings": [], "roads": []}
    # a turn of 50 degrees: the plan turns the other way (−40)
    assert H.buildings(_row(50.0), LON, LAT)["buildings"][2]["rotate"] == -40.0


async def test_fetch(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    hass.config.latitude, hass.config.longitude = LAT, LON
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", json={"features": _row()})
    aioclient_mock.get(f"{H.BAG_URL}/verblijfsobject/items",
                       json={"features": [{"geometry": {"type": "Point", "coordinates": _ll(*_rot(4.0, 0.5, 3.0))}},
                                          {"geometry": None}]})
    out = await H.async_fetch_bag(hass)
    assert out["home"] == 2 and round(out["buildings"][2]["edges"][out["buildings"][2]["front"]]["facing"]) == 93
    assert "bbox" in str(aioclient_mock.mock_calls[0][1])


async def test_fetch_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    hass.config.latitude, hass.config.longitude = LAT, LON
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", status=500)
    with pytest.raises(H.HouseError, match="network"):
        await H.async_fetch_bag(hass)
    aioclient_mock.clear_requests()
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", json={"features": []})
    aioclient_mock.get(f"{H.BAG_URL}/verblijfsobject/items", status=500)
    with pytest.raises(H.HouseError, match="not_found"):
        await H.async_fetch_bag(hass)
    aioclient_mock.clear_requests()
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", json=[1])
    aioclient_mock.get(f"{H.BAG_URL}/verblijfsobject/items", json={"features": None})
    with pytest.raises(H.HouseError, match="not_found"):
        await H.async_fetch_bag(hass)


async def test_ws(hass: HomeAssistant, entry: Any, aioclient_mock: AiohttpClientMocker) -> None:
    from unittest.mock import MagicMock  # noqa: PLC0415

    import custom_components.roomcontrol as roomcontrol  # noqa: PLC0415

    from .conftest import setup_rc  # noqa: PLC0415

    await setup_rc(hass, entry, settings={"house": {"front": 93}})
    assert H.house_front(H.house_cfg(hass)) == 93
    hass.config.latitude, hass.config.longitude = LAT, LON
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", json={"features": _row()})
    aioclient_mock.get(f"{H.BAG_URL}/verblijfsobject/items", json={"features": []})
    conn = MagicMock()
    roomcontrol.ws_house_bag(hass, conn, {"id": 1, "type": "roomcontrol/house_bag"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert conn.send_result.call_args[0][1]["home"] == 2
    aioclient_mock.clear_requests()
    _bgt(aioclient_mock)
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", status=500)
    conn = MagicMock()
    roomcontrol.ws_house_bag(hass, conn, {"id": 2, "type": "roomcontrol/house_bag"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert conn.send_error.call_args[0][1] == "network"


def _poly(pts: list[tuple[float, float]], turn: float = 3.0) -> dict[str, Any]:
    return {"type": "Polygon", "coordinates": [[_ll(*_rot(x, y, turn)) for x, y in pts + pts[:1]]]}


def _roads() -> list[dict[str, Any]]:
    """A street on the east (8–14 m), a back path on the west, a parking bay,
    an old road (ended) and a ditch (not drawn)."""
    return [
        {"properties": {"functie": "rijbaan lokale weg"}, "geometry": _poly([(8, -30), (14, -30), (14, 30), (8, 30)])},
        {"properties": {"functie": "voetpad"}, "geometry": _poly([(-14, -30), (-12.5, -30), (-12.5, 30), (-14, 30)])},
        {"properties": {"functie": "parkeervlak"}, "geometry": _poly([(5.5, -3), (7.5, -3), (7.5, 3), (5.5, 3)])},
        {"properties": {"functie": "rijbaan lokale weg", "eind_registratie": "2020-01-01"},
         "geometry": _poly([(-11, -1), (-6, -1), (-6, 1), (-11, 1)])},
        {"properties": {"functie": "berm"}, "geometry": _poly([(15, 0), (16, 0), (16, 1)])},
        {"properties": None, "geometry": None},
    ]


def test_roads_front_and_labels() -> None:
    roads = H.parse_roads(_roads(), LON, LAT)
    assert [k for k, _ in roads] == ["road", "foot", "park"]
    assert H.road_kind("Inrit") == "drive" and H.road_kind("fietspad") == "bike" and H.road_kind(None) is None
    west = [_rot(-4.0, 0.5, 3.0)]  # the address point on the west: the street on the east wins
    out = H.buildings(_row(), LON, LAT, west, roads)
    home = out["buildings"][2]
    assert round(home["edges"][home["front"]]["facing"]) == 93
    assert {r["kind"] for r in out["roads"]} == {"road", "foot", "park"}
    # only the back path: that side is the front
    out = H.buildings(_row(), LON, LAT, None, [roads[1]])
    home = out["buildings"][2]
    assert abs(home["edges"][home["front"]]["facing"] - 273) < 1.5
    # nothing within 25 m: the address point decides
    far = [("road", [(100.0, 0.0), (101.0, 0.0), (101.0, 1.0)])]
    out = H.buildings(_row(), LON, LAT, west, far)
    assert abs(out["buildings"][2]["edges"][out["buildings"][2]["front"]]["facing"] - 273) < 1.5
    labels = H.parse_labels([
        {"properties": {"openbareruimtenaam": "Dorpsstraat", "hoek": 93.5}, "geometry": {"type": "Point", "coordinates": _ll(11, 20)}},
        {"properties": {"openbareruimtenaam": "Dorpsstraat", "hoek": 90}, "geometry": {"type": "Point", "coordinates": _ll(11, 2)}},
        {"properties": {"openbareruimtenaam": "Dorpsstraat"}, "geometry": {"type": "Point", "coordinates": _ll(11, 40)}},
        {"properties": {"openbareruimtenaam": "Oud", "eind_registratie": "x"}, "geometry": {"type": "Point", "coordinates": _ll(0, 0)}},
        {"properties": {"openbareruimtenaam": "Laan", "hoek": True}, "geometry": {"type": "Point", "coordinates": _ll(-20, 0)}},
        {"properties": None, "geometry": None},
    ], LON, LAT)
    assert labels == [{"name": "Dorpsstraat", "at": [11.0, 2.0], "angle": 90.0},
                      {"name": "Laan", "at": [-20.0, 0.0], "angle": 0.0}]


async def test_fetch_roads(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    hass.config.latitude, hass.config.longitude = LAT, LON
    aioclient_mock.get(f"{H.BAG_URL}/pand/items", json={"features": _row()})
    aioclient_mock.get(f"{H.BAG_URL}/verblijfsobject/items",
                       json={"features": [{"geometry": {"type": "Point", "coordinates": _ll(*_rot(-4.0, 0.5, 3.0))}}]})
    aioclient_mock.get(f"{H.BGT_URL}/wegdeel/items", json={"features": _roads()})
    aioclient_mock.get(f"{H.BGT_URL}/openbareruimtelabel/items", status=500)
    aioclient_mock.get(f"{H.BRK_URL}/perceel/items", json={"features": [
        {"properties": {"kadastrale_grootte_waarde": 162}, "geometry": {"type": "MultiPolygon", "coordinates": [[
            [_ll(-16, -2.7), _ll(7, -2.7), _ll(7, 2.7), _ll(-16, 2.7), _ll(-16, -2.7)]]]}},
        {"properties": {}, "geometry": _poly([(-16, 2.7), (7, 2.7), (7, 8.1), (-16, 8.1)], 0)}]})
    out = await H.async_fetch_bag(hass)
    assert [lot["m2"] for lot in out["lots"]] == [162.0, 124.0]
    home = out["buildings"][out["home"]]
    assert round(home["edges"][home["front"]]["facing"]) == 93 and out["labels"] == [] and len(out["roads"]) == 3
