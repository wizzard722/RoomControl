"""The house from the BAG (Dutch register of buildings), fetched at PDOK.

Only on request (a button in the Indeling): the home location (zone.home)
goes to PDOK once, and the buildings ("panden", BAG), the roads and street
names (BGT) and the parcels (BRK, the whole lot with front and back
garden) around it come back. RoomControl works out per building its outer walls: length, the
compass direction each wall faces, and whether a neighbour is built against
it. It also guesses the front facade (the free wall nearest the address
point of the home, else the longest free wall) and how far to turn the plan
so the walls run square on the screen. Nothing is stored here: the panel
shows the result, the user checks it, and the panel saves the chosen house
as the general setting "house":
 {"source": "bag", "bag_id": BAG id (redacted in diagnostics), "year": bouwjaar, "front": degrees the
  front facade faces, "front_edge": wall index, "rotate": degrees north is
  turned (the compass direction of "up" on the plan), "outline": [[x, y], …]
  in metres on the plan (y down), "edges": [{"facing", "len", "shared"}],
  "x", "y": where the outline sits in the Indeling (px)}.
Outside the Netherlands there is no BAG: the screens keep their own
direction.
"""
from __future__ import annotations

import asyncio
import math
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .data import rc_data

SETTING_HOUSE = "house"
BAG_URL = "https://api.pdok.nl/kadaster/bag/ogc/v2/collections"
BGT_URL = "https://api.pdok.nl/kadaster/bgt/ogc/v1/collections"
BRK_URL = "https://api.pdok.nl/kadaster/brk-kadastrale-kaart/ogc/v1/collections"
# BGT wegdeel "functie" → what we draw; the front looks at a road first
ROAD_KINDS = (("rijbaan", "road"), ("woonerf", "road"), ("ov-baan", "road"), ("inrit", "drive"),
              ("fietspad", "bike"), ("voetgangersgebied", "foot"), ("voetpad", "foot"), ("trap", "foot"),
              ("parkeervlak", "park"))
STREET_M = 25.0
# about 45 m around the home (latitude / longitude degrees)
BOX_LAT = 0.0004
BOX_LON = 0.00065
GONE = ("gesloopt", "niet gerealiseerd", "ten onrechte")
TOUCH_M = 0.6

Point = tuple[float, float]


class HouseError(Exception):
    """The house could not be fetched ("network" | "not_found")."""


def house_cfg(hass: HomeAssistant) -> dict[str, Any]:
    """The general setting "house" ({} when not set)."""
    cfg = rc_data(hass).get("settings", {}).get(SETTING_HOUSE)
    return cfg if isinstance(cfg, dict) else {}


def house_front(cfg: dict[str, Any]) -> float | None:
    """The direction the front of the house faces (degrees), or None."""
    front = cfg.get("front")
    return float(front) % 360.0 if isinstance(front, (int, float)) and not isinstance(front, bool) else None


def to_local(lon: float, lat: float, lon0: float, lat0: float) -> Point:
    """Longitude / latitude to metres east and north of (lon0, lat0)."""
    return ((lon - lon0) * 111_320.0 * math.cos(math.radians(lat0)), (lat - lat0) * 110_540.0)


def rings(geometry: Any) -> list[list[list[float]]]:
    """The outer rings of a GeoJSON Polygon / MultiPolygon."""
    if not isinstance(geometry, dict):
        return []
    coords = geometry.get("coordinates")
    if geometry.get("type") == "Polygon" and isinstance(coords, list) and coords:
        return [coords[0]]
    if geometry.get("type") == "MultiPolygon" and isinstance(coords, list):
        return [p[0] for p in coords if isinstance(p, list) and p]
    return []


def area(ring: list[Point]) -> float:
    """Signed area (positive = counter-clockwise, x east / y north)."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1], strict=True)) / 2.0


def inside(p: Point, ring: list[Point]) -> bool:
    """Point in polygon (even-odd)."""
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def seg_dist(p: Point, a: Point, b: Point) -> float:
    """Distance from p to the segment a–b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def ring_dist(p: Point, ring: list[Point]) -> float:
    """Distance from p to the boundary of a ring."""
    return min(seg_dist(p, a, b) for a, b in zip(ring, ring[1:] + ring[:1], strict=True))


def simplify(ring: list[Point], turn: float = 8.0, short: float = 0.3) -> list[Point]:
    """Drop the closing point, points on a straight line and tiny steps."""
    pts = list(ring)
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-6:
        pts.pop()
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if math.dist(a, b) < short:
                del pts[i]
                changed = True
                break
            h1 = math.atan2(b[1] - a[1], b[0] - a[0])
            h2 = math.atan2(c[1] - b[1], c[0] - b[0])
            bend = abs((math.degrees(h2 - h1) + 180.0) % 360.0 - 180.0)
            if bend < turn:
                del pts[i]
                changed = True
                break
    return pts


def bearing(dx: float, dy: float) -> float:
    """Compass direction of a vector (east, north), 0 = N, 90 = E."""
    return round(math.degrees(math.atan2(dx, dy)) % 360.0, 1)


def walls(ring: list[Point], others: list[list[Point]]) -> list[dict[str, Any]]:
    """Per wall: start / end, length, the direction it faces, and the share
    of it that a neighbouring building is built against."""
    ccw = area(ring) > 0
    out: list[dict[str, Any]] = []
    for a, b in zip(ring, ring[1:] + ring[:1], strict=True):
        dx, dy = b[0] - a[0], b[1] - a[1]
        nx, ny = (dy, -dx) if ccw else (-dy, dx)
        samples = [(a[0] + dx * t, a[1] + dy * t) for t in (0.2, 0.35, 0.5, 0.65, 0.8)]
        near = min(TOUCH_M, 0.15 * math.hypot(dx, dy))  # a neighbour's corner is not "against" the wall
        touch = sum(1 for p in samples if others and min(ring_dist(p, o) for o in others) < near)
        out.append({"a": a, "b": b, "len": round(math.hypot(dx, dy), 2), "facing": bearing(nx, ny),
                    "shared": round(touch / len(samples), 2)})
    return out


def turn_of(edges: list[dict[str, Any]]) -> float:
    """How far north is turned on the plan: the compass direction of "up",
    chosen so the longest wall runs square (between −45 and 45 degrees)."""
    if not edges:
        return 0.0
    longest = max(edges, key=lambda e: float(e["len"]))
    r = float(longest["facing"]) % 90.0
    return round(r - 90.0 if r > 45.0 else r, 1)


def road_kind(functie: Any) -> str | None:
    """BGT wegdeel functie → road | drive | bike | foot | park (None: not drawn)."""
    f = str(functie or "").lower()
    return next((kind for key, kind in ROAD_KINDS if key in f), None)


def street_dist(edge: dict[str, Any], ccw: bool, roads: list[tuple[str, list[Point]]]) -> float | None:
    """How far in front of a wall (along its outward normal from the middle)
    the first road or path starts; a road counts 8 m nearer than a path."""
    (ax, ay), (bx, by) = edge["a"], edge["b"]
    dx, dy = bx - ax, by - ay
    n = math.hypot(dx, dy) or 1.0
    nx, ny = ((dy, -dx) if ccw else (-dy, dx))
    nx, ny = nx / n, ny / n
    mx, my = (ax + bx) / 2, (ay + by) / 2
    best: float | None = None
    for kind, ring in roads:
        if kind == "park":
            continue
        for step in range(1, int(STREET_M) + 1):
            if inside((mx + nx * step, my + ny * step), ring):
                d = step - (8.0 if kind == "road" else 0.0)
                best = d if best is None or d < best else best
                break
    return best


def front_of(edges: list[dict[str, Any]], points: list[Point],
             street: list[float | None] | None = None) -> int:
    """The front facade: the free wall (no neighbour against it, ≥ 2 m) that
    looks at the nearest road (BGT), else the one nearest the address
    point(s), else the longest free wall."""
    free = [i for i, e in enumerate(edges) if e["shared"] < 0.5 and e["len"] >= 2.0] or list(range(len(edges)))
    if not free:
        return 0
    seen = [i for i in free if street and street[i] is not None]
    if seen and street:
        return min(seen, key=lambda i: float(street[i] or 0.0))
    if points:
        return min(free, key=lambda i: min(seg_dist(p, edges[i]["a"], edges[i]["b"]) for p in points))
    return max(free, key=lambda i: edges[i]["len"])


def to_plan(ring: list[Point], rotate: float) -> list[list[float]]:
    """World metres (east, north) to plan metres (right, down) with "up" at
    compass direction `rotate`, moved so the outline starts at 0, 0."""
    r = math.radians(rotate)
    pts = [(x * math.cos(r) - y * math.sin(r), -(x * math.sin(r) + y * math.cos(r))) for x, y in ring]
    mx, my = min(p[0] for p in pts), min(p[1] for p in pts)
    return [[round(x - mx, 2), round(y - my, 2)] for x, y in pts]


def parse_roads(features: list[dict[str, Any]], lon0: float, lat0: float) -> list[tuple[str, list[Point]]]:
    """Current BGT wegdelen as (kind, ring in metres)."""
    out: list[tuple[str, list[Point]]] = []
    for f in features:
        raw_props = f.get("properties")
        props: dict[str, Any] = raw_props if isinstance(raw_props, dict) else {}
        if props.get("eind_registratie") or props.get("termination_date"):
            continue
        kind = road_kind(props.get("functie"))
        if kind is None:
            continue
        for raw in rings(f.get("geometry")):
            pts = [to_local(float(c[0]), float(c[1]), lon0, lat0) for c in raw if isinstance(c, list) and len(c) >= 2]
            if len(pts) >= 3:
                out.append((kind, pts))
    return out


def parse_lots(features: list[dict[str, Any]], lon0: float, lat0: float) -> list[dict[str, Any]]:
    """Cadastral parcels (BRK perceel): ring in metres and the registered size (m²)."""
    out: list[dict[str, Any]] = []
    for f in features:
        raw_props = f.get("properties")
        props: dict[str, Any] = raw_props if isinstance(raw_props, dict) else {}
        size = props.get("kadastrale_grootte_waarde")
        for raw in rings(f.get("geometry")):
            pts = [to_local(float(c[0]), float(c[1]), lon0, lat0) for c in raw if isinstance(c, list) and len(c) >= 2]
            if len(pts) >= 3:
                out.append({"ring": [[round(x, 2), round(y, 2)] for x, y in pts],
                            "m2": float(size) if isinstance(size, (int, float)) and not isinstance(size, bool)
                            else round(abs(area(pts)))})
    return out


def parse_labels(features: list[dict[str, Any]], lon0: float, lat0: float) -> list[dict[str, Any]]:
    """Street names (BGT openbareruimtelabel): one per name, the nearest."""
    best: dict[str, dict[str, Any]] = {}
    for f in features:
        raw_props = f.get("properties")
        props: dict[str, Any] = raw_props if isinstance(raw_props, dict) else {}
        geo = f.get("geometry")
        c = geo.get("coordinates") if isinstance(geo, dict) and geo.get("type") == "Point" else None
        name = props.get("openbareruimtenaam")
        if props.get("eind_registratie") or not isinstance(name, str) or not name or not isinstance(c, list):
            continue
        x, y = to_local(float(c[0]), float(c[1]), lon0, lat0)
        hoek = props.get("hoek")
        item = {"name": name, "at": [round(x, 1), round(y, 1)],
                "angle": float(hoek) if isinstance(hoek, (int, float)) and not isinstance(hoek, bool) else 0.0}
        if name not in best or math.hypot(x, y) < math.hypot(*best[name]["at"]):
            best[name] = item
    return list(best.values())


def buildings(features: list[dict[str, Any]], lon0: float, lat0: float,
              addresses: list[Point] | None = None,
              roads: list[tuple[str, list[Point]]] | None = None) -> dict[str, Any]:
    """The buildings around the home, worked out (pure; see the module doc).

    Returns {"home": index of the building on the home location (or nearest,
    None when nothing is within 30 m), "buildings": [{"id", "year", "ring"
    (world metres, home = 0, 0), "edges", "front", "rotate", "outline",
    "size"}]}."""
    shapes: list[tuple[dict[str, Any], list[Point]]] = []
    for f in features:
        props = f.get("properties") if isinstance(f, dict) else None
        props = props if isinstance(props, dict) else {}
        if any(g in str(props.get("status", "")).lower() for g in GONE):
            continue
        for raw in rings(f.get("geometry") if isinstance(f, dict) else None):
            pts = simplify([to_local(float(c[0]), float(c[1]), lon0, lat0) for c in raw
                            if isinstance(c, list) and len(c) >= 2])
            if len(pts) >= 3 and abs(area(pts)) >= 4.0:
                shapes.append((props, pts))
    out: list[dict[str, Any]] = []
    for i, (props, ring) in enumerate(shapes):
        others = [s[1] for j, s in enumerate(shapes) if j != i]
        edges = walls(ring, others)
        rotate = turn_of(edges)
        mine = [p for p in addresses or [] if inside(p, ring)]
        plan = to_plan(ring, rotate)
        ccw = area(ring) > 0
        street = [street_dist(e, ccw, roads) if e["shared"] < 0.5 else None for e in edges] if roads else None
        front = front_of(edges, mine, street)
        out.append({
            "id": str(props.get("identificatie") or props.get("id") or i),
            "year": props.get("bouwjaar") if isinstance(props.get("bouwjaar"), int) else None,
            "ring": [[round(x, 2), round(y, 2)] for x, y in ring],
            "edges": [{"facing": e["facing"], "len": e["len"], "shared": e["shared"]} for e in edges],
            "front": front, "rotate": rotate, "outline": plan,
            "size": [round(max(p[0] for p in plan), 1), round(max(p[1] for p in plan), 1)],
        })
    home: int | None = None
    for i, (_, ring) in enumerate(shapes):
        if inside((0.0, 0.0), ring):
            home = i
            break
    if home is None and shapes:
        near = min(range(len(shapes)), key=lambda i: ring_dist((0.0, 0.0), shapes[i][1]))
        if ring_dist((0.0, 0.0), shapes[near][1]) <= 30.0:
            home = near
    return {"home": home, "buildings": out,
            "roads": [{"kind": k, "ring": [[round(x, 1), round(y, 1)] for x, y in r]} for k, r in roads or []]}


async def _get(session: aiohttp.ClientSession, collection: str, lon: float, lat: float,
               base: str = BAG_URL, limit: int = 100) -> list[dict[str, Any]]:
    params = {"f": "json", "limit": str(limit),
              "bbox": f"{lon - BOX_LON:.6f},{lat - BOX_LAT:.6f},{lon + BOX_LON:.6f},{lat + BOX_LAT:.6f}"}
    async with session.get(f"{base}/{collection}/items", params=params,
                           timeout=aiohttp.ClientTimeout(total=20)) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    feats = data.get("features") if isinstance(data, dict) else None
    return [f for f in feats or [] if isinstance(f, dict)]


async def async_fetch_bag(hass: HomeAssistant) -> dict[str, Any]:
    """Fetch the buildings around the home location at PDOK (only on request)."""
    lat, lon = float(hass.config.latitude), float(hass.config.longitude)
    session = async_get_clientsession(hass)
    try:
        panden = await _get(session, "pand", lon, lat)
        vbo = await _optional(_get(session, "verblijfsobject", lon, lat))
        wegen = await _optional(_get(session, "wegdeel", lon, lat, BGT_URL, 500))
        labels = await _optional(_get(session, "openbareruimtelabel", lon, lat, BGT_URL, 100))
        lots = await _optional(_get(session, "perceel", lon, lat, BRK_URL, 100))
    except (aiohttp.ClientError, TimeoutError, asyncio.TimeoutError, ValueError) as err:
        raise HouseError("network") from err
    points: list[Point] = []
    for f in vbo:
        geo = f.get("geometry")
        c = geo.get("coordinates") if isinstance(geo, dict) and geo.get("type") == "Point" else None
        if isinstance(c, list) and len(c) >= 2:
            points.append(to_local(float(c[0]), float(c[1]), lon, lat))
    result = buildings(panden, lon, lat, points, parse_roads(wegen, lon, lat))
    if result["home"] is None:
        raise HouseError("not_found")
    result["labels"] = parse_labels(labels, lon, lat)
    result["lots"] = parse_lots(lots, lon, lat)
    return result


async def _optional(job: Any) -> list[dict[str, Any]]:
    """Extra layers (address points, roads, street names): [] when they fail."""
    try:
        out: list[dict[str, Any]] = await job
    except (aiohttp.ClientError, TimeoutError, asyncio.TimeoutError, ValueError):
        return []
    return out
