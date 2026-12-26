"""The one wall that marks out the campus (owner's request).

A single white wall of the same height and look all the way round, so the map shows where the campus is. It is a
wayfinding line, not a survey of the real fences. The route in `overrides.json` -> "campus_perimeter" follows the
OSM campus boundary (way/128964693), pulled in to the edge of the terrain and pushed out round Bhrigu Bhavanam;
the main gate's own wall along the railway closes the ring. It opens, with a pier either side, wherever a road or
path goes through. Its corners are rounded and it is drawn much chunkier than the real walls, as the owner drew it.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.road_mask import RoadMask

from .village_road_walls import SINK_M, _Kit, _length, _offset, _resample, _road_lines, _slice, _stations
from .zzz_pool_greening import _segment_dist

STEP_M = 9.0
PIER_EVERY_M = 27.0

C_BODY = "#E4E1D8"
C_COPING = "#FBFAF5"

BODY_HALF = 0.9
BODY_TOP = 3.3
COPING_HALF = 1.35  # wide and pale on top: that is what shows from the map's usual height
COPING_TOP = 3.8
PIER_HALF = 1.7
PIER_TOP = 4.3
GATE_PIER_TOP = 5.1
CORNER_M = 14.0  # how far before a corner the curve starts

ASPHALT_GAP_M = 2.2
PATH_GAP_M = 3.0

Point = tuple[float, float]


def build_hero(context: dict[str, Any]) -> None:
    cfg = context["overrides"].get("campus_perimeter")
    if not cfg:
        return
    route = _round_corners([(float(x), float(y)) for x, y in cfg["wall"]])
    asphalt = RoadMask(context["config"])
    pieces = _open_pieces(route, asphalt, _road_lines(context))
    _build_wall(context, pieces)


def _round_corners(route: list[Point]) -> list[Point]:
    """Replace each corner with a short curve; the two ends stay where they are."""
    out = [route[0]]
    for a, b, c in zip(route, route[1:], route[2:]):
        ab, bc = math.dist(a, b), math.dist(b, c)
        r0, r1 = min(CORNER_M, ab / 2.0) / (ab or 1.0), min(CORNER_M, bc / 2.0) / (bc or 1.0)
        p0 = (b[0] + (a[0] - b[0]) * r0, b[1] + (a[1] - b[1]) * r0)
        p1 = (b[0] + (c[0] - b[0]) * r1, b[1] + (c[1] - b[1]) * r1)
        for k in range(5):
            t = k / 4.0
            q = tuple((1 - t) ** 2 * p0[i] + 2 * t * (1 - t) * b[i] + t * t * p1[i] for i in (0, 1))
            if math.dist(out[-1], q) > 0.5:
                out.append(q)
    out.append(route[-1])
    return out


def _open_pieces(route: list[Point], asphalt: RoadMask, lines: list[tuple[list[Point], float]]) -> list[list[Point]]:
    """The route minus every metre that stands on asphalt or a mapped path."""
    total = _length(route)

    def blocked(p: Point) -> bool:
        if asphalt.near(p[0], p[1], ASPHALT_GAP_M):
            return True
        return any(
            _segment_dist(*p, *a, *b) < PATH_GAP_M for line, _ in lines for a, b in zip(line, line[1:])
        )

    pieces: list[list[Point]] = []
    start: float | None = None
    for k in range(int(total) + 1):
        s = float(k)
        if blocked(_slice(route, s, min(total, s + 0.01))[0]):
            if start is not None and s - 1.0 - start > 2.0:
                pieces.append(_slice(route, start, s - 1.0))
            start = None
        elif start is None:
            start = s
    if start is not None and total - start > 2.0:
        pieces.append(_slice(route, start, total))
    return pieces


def _build_wall(context: dict[str, Any], pieces: list[list[Point]]) -> None:
    host = bpy.data.objects.get("STATIC_HeroAccents")
    if host is None:
        print("  WARNING: no STATIC_HeroAccents; campus perimeter wall skipped")
        return
    bm = bmesh.new()
    bm.from_mesh(host.data)
    kit = _Kit(bm, bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color"), context["terrain"])

    for path in pieces:
        nodes = _resample(path, STEP_M)
        g = [kit.ground(p) for p in nodes]
        for side in (1.0, -1.0):
            edge = _offset(nodes, side * BODY_HALF)
            for i in range(len(nodes) - 1):
                j = i + 1
                a, b = (edge[i], edge[j]) if side > 0 else (edge[j], edge[i])
                za, zb = (g[i], g[j]) if side > 0 else (g[j], g[i])
                kit.quad([(*b, zb - SINK_M), (*a, za - SINK_M), (*a, za + BODY_TOP), (*b, zb + BODY_TOP)], C_BODY)
        kit.solid(nodes, COPING_HALF, lambda i: g[i] + BODY_TOP, lambda i: g[i] + COPING_TOP, (C_COPING,), C_COPING)
        stations = _stations(path, PIER_EVERY_M)
        for k, (p, angle) in enumerate(stations):
            end = k in (0, len(stations) - 1)
            z = kit.ground(p)
            top = GATE_PIER_TOP if end else PIER_TOP
            half = PIER_HALF + (0.2 if end else 0.0)
            kit.block(p, angle, half, half, z - SINK_M, z + top, C_BODY, C_COPING)

    bm.normal_update()
    bm.to_mesh(host.data)
    host.data.update()
    bm.free()

    far = -1.0e5  # an empty zone far off the map: only its clear lines matter
    context["tree_zones"].append({"ring": [(far, far), (far + 1.0, far), (far, far + 1.0)], "trees": [],
                                  "clear_lines": [(path, 3.5) for path in pieces]})
    print(f"  Campus perimeter wall: {sum(_length(p) for p in pieces):.0f} m in {len(pieces)} runs")
