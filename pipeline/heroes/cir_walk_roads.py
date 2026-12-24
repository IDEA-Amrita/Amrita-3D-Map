"""The roads of the owner's walk round CIR (video, 21 Dec 2026): slab footpaths, centre dashes, parking bays, signs, trees.

South road (0:00-1:03), main road past the School of Business and the Kalari (1:29-2:58), Circle Rd (3:11-5:06) and the main
road past CIR's front (5:08-6:28). Edge lines are read off `data/roads_merged.json` in the CIR frame (u east, v north).
"""

from __future__ import annotations

import math
import random
from typing import Any

from shapely.geometry import Polygon

from campus_frame import cir_to_xy
from hero_models.facade_kit import along_segment
from hero_models.geom_helpers import local_to_world_2d
from hero_models.site_extras import (
    SLABS, WHITE, bin_green, car, dashes, hedge, kerb_stones, rubble_wall, slab_lane, smooth, speed_sign,
)
from hero_models.site_kit import Site, seen

BAY, MAROON = seen("#B8B09F"), seen("#8B2A45")
PATH_HALF, KERB_M = 1.1, 0.22
SOUTH_ROAD = ((27.4, 136.8), (99.4, 150.1))  # north edge, world XY
BAYS = ((-25.6, -1.0), (-112.0, -84.0))  # along the main road's west side: opposite the plaza, and below the Kalari


def main_east(v: float) -> float:
    return -53.2 + (v + 49.6) * 0.02 if v > -52.0 else -53.2 + (v + 54.4) * 0.0205


def main_west(v: float) -> float:
    return -55.9 - (56.1 - v) * 0.0194


def circle_south(u: float) -> float:
    return -54.4 + (u + 53.2) * 0.0155


def _footpath(site: Site, points: tuple, rng: random.Random) -> None:
    slab_lane(site, smooth(tuple((u, v, PATH_HALF) for u, v in points), 1.7), 2, 0.39, SLABS, rng, skirt=True)


def _paths(site: Site, rng: random.Random) -> None:
    off = KERB_M + PATH_HALF
    for v0, v1 in ((-131.0, -57.6), (-46.5, -27.0), (-11.0, 21.9), (32.4, 55.0)):
        _footpath(site, ((main_east(v0) + off, v0), (main_east(v1) + off, v1)), rng)
        kerb_stones(site, ((main_east(v1) + 0.1, v1), (main_east(v0) + 0.1, v0)))
    for v0, v1 in ((-132.0, -112.2), (-83.8, -25.8), (-0.8, 55.0)):
        _footpath(site, ((main_west(v0) - off, v0), (main_west(v1) - off, v1)), rng)
        kerb_stones(site, ((main_west(v0) - 0.1, v0), (main_west(v1) - 0.1, v1)))
    # Circle Rd's south side, swinging round the corner into the main road
    _footpath(site, ((main_east(-57.6) + off, -57.6), (-50.2, -56.5), (-48.4, circle_south(-48.4) - off), (8.4, circle_south(8.4) - off)), rng)
    kerb_stones(site, ((8.4, circle_south(8.4) - 0.1), (-47.6, circle_south(-47.6) - 0.1), (-50.6, -54.9), (main_east(-57.6) + 0.1, -57.6)))
    dashes(site, ((-57.1, -129.0), (-55.6, -57.0)))
    dashes(site, ((-55.5, -46.0), (-53.6, 54.0)))
    dashes(site, ((-49.0, -51.8), (11.0, -50.9)))
    dashes(site, ((20.0, -50.6), (92.0, -49.6)))
    hedge(site, ((-46.0, circle_south(-46.0) - 3.3), (6.0, circle_south(6.0) - 3.3)), 0.75, 0.5, rng, piece=1.8)
    hedge(site, ((main_east(-98.0) + 3.5, -98.0), (main_east(-128.0) + 3.5, -128.0)), 0.85, 0.55, rng, piece=1.8)
    rubble_wall(site, ((main_east(-61.0) + 3.0, -61.0), (main_east(-77.0) + 3.0, -77.0)), rng, height=0.95)


def _south_road(site: Site, rng: random.Random) -> None:
    a, b = SOUTH_ROAD
    road = site.at(lambda u, v: (u, v))
    length = math.dist(a, b)
    _footpath(road, tuple(along_segment(a, b, d, -(KERB_M + PATH_HALF)) for d in (3.0, length - 6.0)), rng)
    kerb_stones(road, tuple(along_segment(a, b, d, -0.1) for d in (3.0, length - 6.0)))
    dashes(road, tuple(along_segment(a, b, d, 2.45) for d in (1.0, length - 5.0)))
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    spot = along_segment(a, b, 47.0, -(KERB_M + 0.35))
    speed_sign(site.at(lambda u, v: local_to_world_2d(*spot, u, v, angle - math.pi / 2)), 0.0, 0.0)


def _parking(site: Site) -> None:
    for v0, v1 in BAYS:
        site.sheet(Polygon(((main_west(v0) + 0.15, v0), (main_west(v1) + 0.15, v1), (main_west(v1) - 5.2, v1), (main_west(v0) - 5.2, v0))), 0.31, BAY, cell=3.0)
        for k0, k1 in (((v0, -106.4), (-102.6, v1)) if v0 < -100.0 else ((v0, v1),)):  # open at the Kalari steps
            kerb_stones(site, ((main_west(k0) - 5.3, k0), (main_west(k1) - 5.3, k1)), top=0.46)
    cars = ((-23.6, "#EDEDEB"), (-20.7, "#E4E4E2"), (-14.9, "#EDEDEB"), (-12.0, "#30343C"), (-6.2, "#B9BEC4"), (-3.2, "#8E2B2B"),
            (-109.0, "#EDEDEB"), (-99.6, "#22252B"), (-92.6, "#BDB7A8"), (-89.6, "#4C525B"), (-86.6, "#6A2C30"))
    for v, colour in cars:  # nose to the trees
        cu, cv = main_west(v) - 2.5, v
        bay = site.at(lambda p, q, cu=cu, cv=cv: cir_to_xy(cu + q, cv - p))
        car(bay, 0.0, 0.0, site.ground(cu, cv) + 0.32, colour, suv=int(-v) % 2 == 0)


def _direction_sign(site: Site, u: float, v: float) -> None:
    """Maroon CIR direction boards on two white posts, facing the road to the east."""
    z = site.ground(u, v)
    for dv in (-0.7, 0.7):
        site.box(u, v + dv, 0.05, 0.05, z - 0.2, z + 2.2, WHITE)
    for i in range(5):
        h = z + 1.15 + i * 0.24
        site.box(u + 0.07, v, 0.03, 1.1, h, h + 0.21, MAROON)
        a, b = (u + 0.1, v - 1.1), (u + 0.1, v + 1.1)
        site.kit.strip(a, b, 0.12, 1.7 - 0.25 * (i % 3), h + 0.075, h + 0.135, WHITE, proud=0.01)
        site.kit.strip(a, b, 1.9, 2.1, h + 0.03, h + 0.18, WHITE, proud=0.01)


def _trees(rng: random.Random) -> list[tuple[float, float, int, float, int]]:
    """Rows that close over the road on both sides, on top of the woods already there."""
    spots = []

    def row(points: list, scale: tuple[float, float]) -> None:
        for u, v in points:
            spots.append((*cir_to_xy(u + rng.uniform(-0.5, 0.5), v + rng.uniform(-0.9, 0.9)), 1, round(rng.uniform(*scale), 2), rng.choice((1, 2, 0, 4, 2, 1))))
    row([(main_east(v) + 4.9, v) for v in range(-126, -78, 7)], (0.9, 1.15))
    row([(main_east(v) + 4.4, v) for v in (-45.0, -40.0, -34.6, -30.0)], (0.95, 1.2))
    row([(main_east(v) + 4.4, v) for v in (35.0, 41.0, 47.0, 53.0)], (1.0, 1.25))
    row([(main_west(v) - 4.3, v) for v in range(-130, 56, 6) if not any(a - 3 < v < b + 3 for a, b in BAYS)], (1.0, 1.4))
    row([(main_west(v) - 7.4, v) for a, b in BAYS for v in range(int(a), int(b) + 1, 6)], (1.0, 1.35))
    row([(u, circle_south(u) - 5.6) for u in range(-44, 8, 7)], (0.9, 1.15))
    a, b = SOUTH_ROAD
    for d in range(6, 66, 7):
        x, y = along_segment(a, b, d + rng.uniform(-1.0, 1.0), -(4.6 + rng.uniform(-0.3, 0.6)))
        spots.append((x, y, 1, round(rng.uniform(1.0, 1.3), 2), rng.choice((1, 2, 0, 4))))
    return spots


def build_hero(context: dict[str, Any]) -> None:
    site, rng = Site(context["terrain"], cir_to_xy), random.Random(388)
    _paths(site, rng)
    _south_road(site, rng)
    _parking(site)
    _direction_sign(site, main_west(-38.0) - 3.2, -38.0)
    bin_green(site, main_east(-74.0) + 2.5, -74.0)
    bin_green(site, 10.4, circle_south(10.4) - 1.6, "#2F8F7A")
    outside = [(9000.0, 9000.0), (9001.0, 9000.0), (9001.0, 9001.0)]  # an empty ring: these rows add trees and clear none
    context.setdefault("tree_zones", []).append({"ring": outside, "trees": _trees(rng)})
    for v0, v1 in BAYS:
        pts = [cir_to_xy(main_west(v) - d, v) for v in (v0, v1) for d in (0.0, 5.4)]
        context["tree_clear_rects"].append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    print(f"  CIR walk roads: {site.finish('STATIC_Build_CirWalkRoads', context['mat_hero_accents'])} faces")
