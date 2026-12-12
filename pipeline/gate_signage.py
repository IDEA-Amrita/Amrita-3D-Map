"""Raised lettering and crest for the two walls of the main entrance (Ettimadai Railway Station Rd).

The letter outlines come from `data/gate_lettering.json` (traced by `make_gate_lettering.ps1`). Each wall is
described by its centre line, ordered left to right as seen from the road, so the lettering follows the curve.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from hero_models.geom_helpers import srgb_hex_to_linear_rgba

LETTERING_PATH = Path(__file__).resolve().parent / "data" / "gate_lettering.json"

CREST_DIAMETER_M = 1.24
CREST_GAP_M = 0.30
TEXT_WIDTH_M = 5.6
NAME_Z = (1.50, 2.36)  # heights above the wall's ground level
SUB_Z = (1.02, 1.38)
MAX_EDGE_M = 0.30  # longer outline edges are split so they bend with the wall
BACK_M, FRONT_M = 0.21, 0.31  # offsets from the wall centre line (the wall face is at 0.22)


class _WallFace:
    """Maps (distance along the wall, offset towards the road, height) to mesh coordinates."""

    def __init__(self, line: list[tuple[float, float]], z_base: float, offset_xyz: tuple[float, float, float]) -> None:
        self.line = [Vector((x, y)) for x, y in line]
        self.z_base = z_base
        self.offset = offset_xyz
        steps = [b - a for a, b in zip(self.line, self.line[1:])]
        self.lengths = [s.length for s in steps]
        self.length = sum(self.lengths)
        # Walking left to right along the wall, the road is on the right-hand side
        seg_normals = [Vector((s.y, -s.x)).normalized() for s in steps]
        self.normals = [seg_normals[0]]
        self.normals += [(a + b).normalized() for a, b in zip(seg_normals, seg_normals[1:])]
        self.normals.append(seg_normals[-1])

    def _locate(self, s: float) -> tuple[Vector, Vector]:
        s = max(0.0, min(self.length, s))
        for i, seg in enumerate(self.lengths):
            if s <= seg or i == len(self.lengths) - 1:
                t = s / seg
                point = self.line[i].lerp(self.line[i + 1], t)
                return point, self.normals[i].lerp(self.normals[i + 1], t).normalized()
            s -= seg
        raise ValueError("empty wall line")

    def at(self, s: float, off: float, z: float) -> Vector:
        point, normal = self._locate(s)
        ox, oy, oz = self.offset
        return Vector((point.x + normal.x * off - ox, point.y + normal.y * off - oy, self.z_base + z - oz))

    def outward(self, s: float) -> Vector:
        normal = self._locate(s)[1]
        return Vector((normal.x, normal.y, 0.0))


def _paint(face: Any, col_layer: Any, rgba: tuple[float, float, float, float]) -> None:
    face.smooth = False
    for loop in face.loops:
        loop[col_layer] = rgba


def _clean(contour: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for p in contour:
        if not out or math.dist(p, out[-1]) > 0.004:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 0.004:
        out.pop()
    return out


def _split_long_edges(contour: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in zip(contour, contour[1:] + contour[:1]):
        n = max(1, math.ceil(math.dist(a, b) / MAX_EDGE_M))
        out.extend((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n))
    return out


def _inside(point: tuple[float, float], loop: list[tuple[float, float]]) -> bool:
    x, y = point
    odd = False
    for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            odd = not odd
    return odd


def _shapes(loops: list[list[tuple[float, float]]]) -> list[list[list[tuple[float, float]]]]:
    """Group outlines into [outer, hole, ...] lists: the triangulator takes one outer outline at a time."""
    holders = [[j for j, other in enumerate(loops) if j != i and _inside(loop[0], other)] for i, loop in enumerate(loops)]
    groups = {i: [loops[i]] for i, held in enumerate(holders) if len(held) % 2 == 0}
    for i, held in enumerate(holders):
        if len(held) % 2 == 1:
            parent = next(j for j in held if len(holders[j]) == len(held) - 1)
            groups[parent].append(loops[i])
    return list(groups.values())


def _raised_shape(
    bm: bmesh.types.BMesh, col_layer: Any, wall: _WallFace, contours: list[list[tuple[float, float]]],
    front: float, front_rgba: tuple[float, float, float, float],
    side_rgba: tuple[float, float, float, float] | None = None,
) -> None:
    """A flat face at `front` in the shape of `contours` (holes included), with optional sides back to the wall."""
    loops = [_split_long_edges(c) for c in (_clean(c) for c in contours) if len(c) >= 3]
    for shape in _shapes(loops):
        flat = [p for loop in shape for p in loop]
        verts = [bm.verts.new(wall.at(s, front, z)) for s, z in flat]
        for tri in tessellate_polygon([[Vector((s, z, 0.0)) for s, z in loop] for loop in shape]):
            corners = [verts[i] for i in tri]
            if len(set(corners)) < 3 or bm.faces.get(corners) is not None:
                continue
            normal = (corners[1].co - corners[0].co).cross(corners[2].co - corners[0].co)
            if normal.dot(wall.outward(flat[tri[0]][0])) < 0.0:
                corners.reverse()
            _paint(bm.faces.new(corners), col_layer, front_rgba)
        if side_rgba is None:
            continue
        start = 0
        for loop in shape:
            back = [bm.verts.new(wall.at(s, BACK_M, z)) for s, z in loop]
            for i in range(len(loop)):
                j = (i + 1) % len(loop)
                _paint(bm.faces.new((back[i], back[j], verts[start + j], verts[start + i])), col_layer, side_rgba)
            start += len(loop)


def _fit(contours: list[list[list[float]]], s0: float, width: float, z0: float, z1: float) -> list[list[tuple[float, float]]]:
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    kx = width / (max(xs) - min(xs))
    kz = (z1 - z0) / (max(ys) - min(ys))
    return [[(s0 + (x - min(xs)) * kx, z0 + (y - min(ys)) * kz) for x, y in c] for c in contours]


def _circle(s: float, z: float, r: float, n: int = 20) -> list[tuple[float, float]]:
    return [(s + r * math.cos(2 * math.pi * i / n), z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _crest(bm: bmesh.types.BMesh, col_layer: Any, wall: _WallFace, s: float, z: float) -> None:
    """Round emblem: gold ring, white field, mountain over water, white scroll underneath."""
    gold = srgb_hex_to_linear_rgba("#E7BE55")
    gold_dk = srgb_hex_to_linear_rgba("#8C6A24")
    white = srgb_hex_to_linear_rgba("#F6F3EA")
    green = srgb_hex_to_linear_rgba("#3F8A55")
    blue = srgb_hex_to_linear_rgba("#3F86B5")
    r = CREST_DIAMETER_M * 0.5
    _raised_shape(bm, col_layer, wall, [_circle(s, z, r)], 0.27, gold, gold_dk)
    _raised_shape(bm, col_layer, wall, [_circle(s, z, r * 0.80)], 0.285, white)
    _raised_shape(bm, col_layer, wall, [[(s - 0.34, z - 0.10), (s + 0.34, z - 0.10), (s + 0.04, z + 0.34)]], 0.30, green)
    _raised_shape(bm, col_layer, wall, [[(s - 0.36, z - 0.24), (s + 0.36, z - 0.24),
                                          (s + 0.36, z - 0.11), (s - 0.36, z - 0.11)]], 0.30, blue)
    _raised_shape(bm, col_layer, wall, [_circle(s + 0.02, z + 0.20, 0.07, 8)], 0.315, gold)
    scroll = [(s - r, z - r + 0.02), (s - r * 0.55, z - r - 0.06), (s + r * 0.55, z - r - 0.06),
              (s + r, z - r + 0.02), (s + r * 0.55, z - r + 0.14), (s - r * 0.55, z - r + 0.14)]
    _raised_shape(bm, col_layer, wall, [scroll], 0.32, white, gold_dk)


def append_wall_sign(
    bm: bmesh.types.BMesh, col_layer: Any, line: list[tuple[float, float]], z_base: float, language: str,
    offset_xyz: tuple[float, float, float],
) -> None:
    """Crest plus two lines of gold lettering (`language` is "en" or "ta") centred on one entrance wall."""
    lettering = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))
    gold = srgb_hex_to_linear_rgba("#FFDD7A")
    gold_side = srgb_hex_to_linear_rgba("#6E5119")
    wall = _WallFace(line, z_base, offset_xyz)

    total = CREST_DIAMETER_M + CREST_GAP_M + TEXT_WIDTH_M
    start = (wall.length - total) * 0.5
    _crest(bm, col_layer, wall, start + CREST_DIAMETER_M * 0.5, 1.74)
    s0 = start + CREST_DIAMETER_M + CREST_GAP_M
    for key, (z0, z1) in ((f"{language}_name", NAME_Z), (f"{language}_sub", SUB_Z)):
        _raised_shape(bm, col_layer, wall, _fit(lettering[key], s0, TEXT_WIDTH_M, z0, z1), FRONT_M, gold, gold_side)
