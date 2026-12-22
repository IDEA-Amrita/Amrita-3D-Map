"""AB-3's entrance forecourt, from the owner's photos of 21 Dec 2026.

The asphalt opens off the road in front of both porches. A stone-walled island with two lamp posts splits it, the
maroon "Academic Block - III" directory stands beside the School of Law porch, and a planting bed behind a hedge and
a black-and-white kerb runs between the porches. Local frame: `ab3_hero` (lx south -> north, ly west), so negative
ly is towards the road.
"""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import LineString, Polygon

from hero_models import ab3_hero
from hero_models.site_kit import ASPHALT as ASPHALT_RGBA
from hero_models.site_kit import LIFT_M, Site, seen

C = {k: seen(v) for k, v in {
    "white": "#E4E1D8", "stone": "#6A665F", "coping": "#B9B4A6", "lawn": "#74A03C", "hedge": "#7E9C33",
    "hedge_top": "#A3BC4A", "soil": "#6B5138", "sign": "#8A2C4A", "sign_head": "#E6E6E8", "post": "#3A3A40",
}.items()}

ISLAND = ((-12.0, -15.4), (0.5, -11.7))  # centre line of the island, parallel to the road
ISLAND_HALF_W = 1.75
BED = ((-8.4, 2.8), (-8.4, -4.4), (-6.6, -5.9), (-2.5, -6.7), (2.5, -6.7), (6.6, -5.9), (8.4, -4.4), (8.4, 2.8))
# Asphalt outline: along the porches and the lawn kerb, then a little way onto the road
ASPHALT = (
    (28.6, -4.6), (27.8, -11.6), (13.0, -16.2), (0.0, -20.2), (-12.0, -23.8), (-21.6, -26.6),
    (-20.6, -17.0), (-18.6, -11.6), (-16.2, -7.6), (-16.2, -3.6), (16.2, -3.6), (17.2, -4.6),
)
LAWN_KERB = ((-21.4, -23.0), (-20.6, -17.0), (-18.6, -11.6), (-16.2, -7.6))


def _island(court: Site) -> None:
    outline = LineString(ISLAND).buffer(ISLAND_HALF_W, quad_segs=5)
    ring = list(outline.exterior.coords)
    if outline.exterior.is_ccw:
        ring.reverse()
    for a, b in zip(ring, ring[1:]):
        court.wall(b, a, -0.4, 0.78, 0.16, C["stone"])
        court.wall(b, a, 0.78, 0.9, 0.3, C["coping"])
    court.sheet(outline.buffer(-0.1), 0.84, C["lawn"], cell=4.0)
    line = LineString(ISLAND)
    for t in (0.14, 0.86):
        u, v = line.interpolate(line.length * t).coords[0]
        court.lamp(u, v, court.ground(u, v) + 0.86)


def _bed(court: Site) -> None:
    bed = Polygon(BED)
    court.sheet(bed, 0.42, C["soil"], cell=4.0)
    front = BED[1:-1]
    court.kerb(front, height=0.56)
    hedge = LineString(front).parallel_offset(0.95, "left").coords
    path = LineString(hedge if hedge[0][0] < hedge[-1][0] else list(hedge)[::-1])
    count = max(1, round(path.length / 1.7))
    for i in range(count):
        a, b = (path.interpolate(path.length * t).coords[0] for t in (i / count, (i + 1) / count))
        court.wall(a, b, 0.3, 1.25 + 0.1 * math.sin(i * 2.3), 0.55, C["hedge"], C["hedge_top"])


def _directory(court: Site) -> None:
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
    ab3_hero.wall_lettering(k, (u - 0.85, v), (u + 0.85, v), "board", 0.85, z + 3.86, 0.16, 1.5, C["sign_head"], proud=0.07)


def build_hero(context: dict[str, Any]) -> None:
    court = Site(context["terrain"], ab3_hero._ab3_world)
    paving = Polygon(ASPHALT)
    court.sheet(paving.difference(Polygon(BED)), LIFT_M, ASPHALT_RGBA)
    court.kerb(LAWN_KERB, height=0.5)
    _island(court)
    _bed(court)
    _directory(court)
    count = court.finish("GROUND_Ab3Forecourt", context["mat_hero_accents"])
    print(f"  AB-3 forecourt: {count} triangles")
