"""AB-3's entrance forecourt, from the owner's photos of 21 Dec 2026.

The asphalt opens off the road in front of both porches. A stone-walled island with two lamp posts splits it, the
maroon "Academic Block - III" directory stands beside the School of Law porch, and a planting bed behind a hedge and
a black-and-white kerb runs between the porches. Local frame: `ab3_hero` (lx south -> north, ly west), so negative
ly is towards the road.
"""

from __future__ import annotations

import json
import math
from typing import Any

import bmesh
import bpy
from shapely.geometry import LineString, Polygon, box

from hero_models import ab3_hero
from hero_models.facade_kit import Kit, along_segment
from hero_models.geom_helpers import as_seen, srgb_hex_to_linear_rgba

LIFT_M = 0.29          # just above the road's kerbs, so the forecourt opens onto the road
ROAD_ASPHALT = "#9EA4AB"  # same as build_scene's roads
C = {k: srgb_hex_to_linear_rgba(as_seen(v)) for k, v in {
    "black": "#33353A", "white": "#E4E1D8", "stone": "#6A665F", "coping": "#B9B4A6", "lawn": "#74A03C",
    "hedge": "#7E9C33", "hedge_top": "#A3BC4A", "soil": "#6B5138", "gold": "#8A6B3A", "salmon": "#C98A72",
    "lantern": "#EFE6CC", "sign": "#8A2C4A", "sign_head": "#E6E6E8", "post": "#3A3A40", "paver": "#A8A297",
    "trunk": "#8B8078", "leaf": "#5D7F35",
}.items()}
C["asphalt"] = srgb_hex_to_linear_rgba(ROAD_ASPHALT)

ISLAND = ((-12.0, -15.4), (0.5, -11.7))  # centre line of the island, parallel to the road
ISLAND_HALF_W = 1.75
BED = ((-8.4, 2.8), (-8.4, -4.4), (-6.6, -5.9), (-2.5, -6.7), (2.5, -6.7), (6.6, -5.9), (8.4, -4.4), (8.4, 2.8))
# Asphalt outline: along the porches and the lawn kerb, then a little way onto the road
ASPHALT = (
    (28.6, -4.6), (27.8, -11.6), (13.0, -16.2), (0.0, -20.2), (-12.0, -23.8), (-21.6, -26.6),
    (-20.6, -17.0), (-18.6, -11.6), (-16.2, -7.6), (-16.2, -3.6), (16.2, -3.6), (17.2, -4.6),
)
LAWN_KERB = ((-21.4, -23.0), (-20.6, -17.0), (-18.6, -11.6), (-16.2, -7.6))


class _Court:
    def __init__(self, bm: bmesh.types.BMesh, col: Any, terrain: Any) -> None:
        self.kit = Kit(bm, col, None, None, to_xy=ab3_hero._ab3_world)
        self.terrain = terrain

    def ground(self, u: float, v: float) -> float:
        return self.terrain.sample(*ab3_hero._ab3_world(u, v))

    def sheet(self, outline: Polygon, lift: float, key: str, cell: float = 3.0) -> None:
        """Flat-shaded surface that follows the ground, cut into `cell` squares."""
        u0, v0, u1, v1 = outline.bounds
        for i in range(math.ceil((u1 - u0) / cell)):
            for j in range(math.ceil((v1 - v0) / cell)):
                piece = outline.intersection(box(u0 + i * cell, v0 + j * cell, u0 + (i + 1) * cell, v0 + (j + 1) * cell))
                for part in getattr(piece, "geoms", [piece]):
                    if part.geom_type != "Polygon" or part.area < 0.02:
                        continue
                    ring = list(part.exterior.coords)[:-1]
                    if not part.exterior.is_ccw:
                        ring.reverse()
                    self._fan(ring, lift, C[key])

    def _fan(self, ring: list, lift: float, rgba: Any) -> None:
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon

        for tri in tessellate_polygon([[Vector((u, v, 0.0)) for u, v in ring]]):
            a, b, c = (ring[i] for i in tri)
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
                b, c = c, b
            self.kit.tri([(u, v, self.ground(u, v) + lift) for u, v in (a, b, c)], rgba)

    def kerb(self, line: tuple, base: float = 0.02, height: float = 0.5, block: float = 1.5) -> None:
        """Low black-and-white kerb stones along a line."""
        path = LineString(line)
        count = max(1, round(path.length / block))
        for i in range(count):
            (a, b) = (path.interpolate(path.length * t).coords[0] for t in (i / count, (i + 1) / count))
            self.wall(a, b, base, height, 0.15, C["black" if i % 2 else "white"])

    def wall(self, a: Any, b: Any, base: float, height: float, half: float, rgba: Any, top: Any = None) -> None:
        """Straight low wall a->b between `base` and `height` above the ground."""
        length = math.dist(a, b)
        right = [along_segment(a, b, d, half) for d in (0.0, length)]
        left = [along_segment(a, b, d, -half) for d in (0.0, length)]
        g = [self.ground(*a), self.ground(*b)]
        lo, hi = [z + base for z in g], [z + height for z in g]
        k = self.kit
        k.quad([(*right[0], lo[0]), (*right[1], lo[1]), (*right[1], hi[1]), (*right[0], hi[0])], rgba)
        k.quad([(*left[1], lo[1]), (*left[0], lo[0]), (*left[0], hi[0]), (*left[1], hi[1])], rgba)
        k.quad([(*right[0], hi[0]), (*right[1], hi[1]), (*left[1], hi[1]), (*left[0], hi[0])], top or rgba)
        for p, q, i in ((left[0], right[0], 0), (right[1], left[1], 1)):
            k.quad([(*p, lo[i]), (*q, lo[i]), (*q, hi[i]), (*p, hi[i])], rgba)

    def lamp(self, u: float, v: float, z: float) -> None:
        """Bronze post with a flared white lantern on a salmon and white pedestal."""
        k = self.kit
        def block(h: float, z0: float, z1: float, key: str) -> None:
            k.box((u - h, u + h, v - h, v + h), z + z0, z + z1, C[key])
        block(0.36, -0.3, 0.7, "white")
        block(0.42, 0.7, 0.8, "white")
        block(0.27, 0.8, 1.05, "salmon")
        block(0.08, 1.05, 3.9, "gold")
        block(0.13, 2.2, 2.32, "gold")
        k.frustum_roof((u - 0.12, u + 0.12, v - 0.12, v + 0.12), (u - 0.34, u + 0.34, v - 0.34, v + 0.34),
                       z + 3.9, z + 4.35, C["lantern"])
        k.pyramid((u - 0.38, u + 0.38, v - 0.38, v + 0.38), z + 4.35, z + 4.62, C["post"])


def _island(court: _Court) -> None:
    outline = LineString(ISLAND).buffer(ISLAND_HALF_W, quad_segs=5)
    ring = list(outline.exterior.coords)
    if outline.exterior.is_ccw:
        ring.reverse()
    for a, b in zip(ring, ring[1:]):
        court.wall(b, a, -0.4, 0.78, 0.16, C["stone"])
        court.wall(b, a, 0.78, 0.9, 0.3, C["coping"])
    court.sheet(outline.buffer(-0.1), 0.84, "lawn", cell=4.0)
    line = LineString(ISLAND)
    for t in (0.14, 0.86):
        u, v = line.interpolate(line.length * t).coords[0]
        court.lamp(u, v, court.ground(u, v) + 0.86)


def _bed(court: _Court) -> None:
    bed = Polygon(BED)
    court.sheet(bed, 0.42, "soil", cell=4.0)
    front = BED[1:-1]
    court.kerb(front, height=0.56)
    hedge = LineString(front).parallel_offset(0.95, "left").coords
    path = LineString(hedge if hedge[0][0] < hedge[-1][0] else list(hedge)[::-1])
    count = max(1, round(path.length / 1.7))
    for i in range(count):
        a, b = (path.interpolate(path.length * t).coords[0] for t in (i / count, (i + 1) / count))
        court.wall(a, b, 0.3, 1.25 + 0.1 * math.sin(i * 2.3), 0.55, C["hedge"], C["hedge_top"])


def _directory(court: _Court) -> None:
    """Two-column floor directory on three posts, facing the road."""
    k, u, v = court.kit, -17.9, -6.6
    z = court.ground(u, v)
    for du in (-1.45, 0.0, 1.45):
        k.box((u + du - 0.05, u + du + 0.05, v - 0.05, v + 0.05), z - 0.3, z + 1.2, C["post"])
        k.box((u + du - 0.24, u + du + 0.24, v - 0.2, v + 0.2), z - 0.3, z + 0.38, C["white"])
    for side in (-1, 1):
        a, b = sorted((u + side * 0.08, u + side * 1.5))
        k.box((a, b, v - 0.04, v + 0.04), z + 1.15, z + 3.75, C["sign"])
        for z0 in (3.52, 2.36 if side < 0 else 1.98):
            k.strip((a, v), (b, v), 0.0, b - a, z + z0, z + z0 + 0.2, C["sign_head"], proud=0.06)
        for i in range(9):  # room numbers down the left edge and a rule under each line
            z0 = z + 1.24 + i * 0.255
            k.strip((a, v), (b, v), 0.04, 0.2, z0, z0 + 0.15, C["sign_head"], proud=0.06)
            k.strip((a, v), (b, v), 0.3, b - a - 0.12, z0 + 0.05, z0 + 0.09, C["sign_head"], proud=0.055)
    k.box((u - 0.85, u + 0.85, v - 0.05, v + 0.05), z + 3.78, z + 4.1, C["sign"])
    front = ab3_hero._Front(k.bm, k.col, court.terrain, (0.0, 0.0, 0.0), 0.0, 1.0, 0.0)
    signs = json.loads(ab3_hero.LETTERING_PATH.read_text(encoding="utf-8"))
    front.letters(signs, "board", u, v - 0.07, z + 3.86, 0.16, 1.5)


def build_hero(context: dict[str, Any]) -> None:
    bm = bmesh.new()
    court = _Court(bm, bm.loops.layers.color.new("Color"), context["terrain"])
    paving = Polygon(ASPHALT)
    court.sheet(paving.difference(Polygon(BED)), LIFT_M, "asphalt")
    court.kerb(LAWN_KERB, height=0.5)
    _island(court)
    _bed(court)
    _directory(court)
    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_Ab3Forecourt")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_Ab3Forecourt", mesh))
    print(f"  AB-3 forecourt: {len(mesh.polygons)} triangles")
