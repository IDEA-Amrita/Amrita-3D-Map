"""CIR's south grounds: entrance court, divided drive, rubble walls and raised lawns (owner's walk, 21 Dec 2026).

Sources: photos 152112-152136, video 3:11-4:28. CIR frame: u east, v north; the entrance wall stands on v = -17, its wings
on v = -20.7 and Circle Rd's north edge near v = -48.7. Trees hide the drive from the satellite, so its line is read off the video.
"""

from __future__ import annotations

import math
import random
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from campus_frame import cir_to_xy
from hero_models.site_extras import (
    BARK, BARK_LIGHT, bin_green, coped_edge, crooked_tree, handrail, litter, motorbike, pot, rubble_wall, shrub, with_ground,
)
from hero_models.site_kit import ASPHALT, Site, seen

LAWN, RED, RED_DARK = seen("#8CA650"), seen("#AD7565"), seen("#7E4A42")
MARBLE, MARBLE_SIDE, PLASTER, PLASTER_CAP = seen("#D3D0C6"), seen("#D2C5A4"), seen("#D5C8AC"), seen("#C4BBA6")
STEEL, SOIL, WALK = seen("#A9ADAF"), seen("#8D6B4C"), seen("#BDB6A8")
DRY = [seen(c) for c in ("#D9C79A", "#C4AB78", "#B08E5E", "#CFC2A6")]
CROTON = [seen(c) for c in ("#96704F", "#7F8B45", "#AC8258", "#6B7A3B", "#8A5D48")]
CROTON_GOLD = [seen(c) for c in ("#B9B24E", "#C28C4C", "#8FA046", "#A8A84A")]
GREENS = [seen(c) for c in ("#6B8B3C", "#7E9E48", "#5B7B35")]

COURT = ((-7.8, -17.0), (-7.8, -24.4), (2.4, -24.4), (0.4, -29.6), (15.2, -29.6), (13.0, -24.4), (19.7, -24.4), (19.7, -17.0))
APRON = ((-22.0, -21.0), (-22.0, -30.8), (-14.0, -33.2), (0.0, -35.9), (3.0, -41.0), (3.0, -46.5), (2.4, -48.5),
         (17.6, -48.2), (16.5, -46.0), (16.3, -40.0), (18.7, -34.8), (34.0, -31.2), (34.0, -21.0))
# Rubble walls, stones facing right of the line: along the road, round the mouth and up the drive
WEST_WALL = ((-46.5, -49.4), (-20.0, -48.82), (0.6, -48.4), (2.3, -47.8), (3.1, -46.3), (3.1, -41.0), (0.1, -35.8), (-14.0, -33.1), (-22.2, -30.7))
EAST_WALL = ((34.2, -31.1), (18.6, -34.7), (16.2, -40.0), (16.4, -45.8), (17.3, -47.5), (19.2, -48.0), (36.0, -47.6))
WEST_LAWN = ((-48.6, -49.2), (-20.0, -48.7), (0.6, -48.3), (2.3, -47.7), (3.0, -46.3), (3.0, -41.0), (0.0, -35.7), (-14.0, -33.0), (-22.3, -30.6),
             (-23.3, -20.7), (-26.0, -20.7), (-36.0, -21.6), (-43.0, -25.2), (-48.6, -28.6))
EAST_LAWN = ((36.0, -47.5), (19.2, -47.9), (17.3, -47.4), (16.5, -45.8), (16.3, -40.0), (18.7, -34.6), (34.3, -31.0), (36.3, -20.0), (44.0, -20.0), (44.0, -47.4))
WALL_M = 0.92


def road_edge(u: float) -> float:
    """North edge of Circle Rd."""
    return -48.9 + (u + 12.0) * 0.0215


def _lawn(site: Site) -> Site:
    """The lawns are level with the top of the road wall and rise gently to the building."""
    walls = ((LineString(WEST_WALL), WALL_M, 0.6), (LineString(EAST_WALL), 0.6, WALL_M))

    def height(u: float, v: float) -> float:
        g = site.ground(u, v) + 0.1
        if not -50.5 < v < -32.0:
            return g
        t = min(1.0, max(0.0, (v + 48.6) / 16.6))
        full = min(1.0, max(0.0, (u + 48.0) / 3.0)) * min(1.0, max(0.0, (44.0 - u) / 6.0))
        top = site.ground(u, road_edge(u)) + WALL_M * full - 0.04
        level = max(g, top + (site.ground(u, -32.0) + 0.1 - top) * t)
        for path, h0, h1 in walls:  # flush with the wall top beside the drive as well
            d = path.project(Point(u, v))
            foot = path.interpolate(d)
            near = 1.0 - math.dist((u, v), (foot.x, foot.y)) / 5.0
            if near > 0.0 and full > 0.5:
                lip = site.ground(foot.x, foot.y) + h0 + (h1 - h0) * d / path.length - 0.05
                level = max(level, level + (lip - level) * min(1.0, near * 1.25))
        return level
    return with_ground(site, height)


def _island(site: Site, rng: random.Random) -> None:
    """Long lawn between the two lanes, narrow at the road and round at the top, edged in marble."""
    shape = Point(9.7, -45.7).buffer(0.95, quad_segs=4).union(Point(8.6, -34.9).buffer(1.9, quad_segs=5)).convex_hull
    ring = list(shape.exterior.coords)
    coped_edge(site, ring, -0.4, 0.98, MARBLE_SIDE, MARBLE, half=0.18, lip=0.04)
    coped_edge(site, ring, 0.72, 0.84, MARBLE_SIDE, MARBLE, half=0.2, lip=0.03)
    site.sheet(shape.buffer(-0.15), 0.86, LAWN, cell=3.0)
    litter(site, shape.buffer(-0.4), 26, 0.9, DRY, rng, size=0.13)
    # the leaning tree at the road end (152112), then the forked one halfway up (4:13)
    crooked_tree(site, 9.6, -44.6, [((0, 0, 0.3), (1.6, -0.3, 2.6), 0.24, 0.18), ((1.6, -0.3, 2.6), (3.9, -0.8, 5.4), 0.18, 0.12),
                                    ((3.9, -0.8, 5.4), (4.7, -0.2, 7.6), 0.11, 0.05), ((3.4, -0.7, 4.8), (5.6, -1.7, 6.4), 0.09, 0.05)],
                 [(4.8, -0.3, 7.9, 1.6, 1.0), (6.0, -1.8, 6.8, 1.4, 0.8), (3.5, 0.6, 7.0, 1.2, 0.7)], rng, BARK_LIGHT)
    crooked_tree(site, 9.0, -38.4, [((0, 0, 0.3), (0.05, 0.1, 1.5), 0.24, 0.2), ((0.05, 0.1, 1.5), (-0.8, 0.5, 4.2), 0.16, 0.1),
                                    ((0.05, 0.1, 1.5), (0.8, -0.2, 4.4), 0.17, 0.1)],
                 [(-1.2, 0.8, 5.0, 1.9, 1.2), (1.3, -0.4, 5.3, 2.0, 1.3), (0.0, 0.3, 6.5, 1.6, 1.0)], rng, BARK_LIGHT)


def _court(site: Site, rng: random.Random) -> None:
    court = Polygon(COURT)
    site.sheet(court, 0.34, RED, cell=2.6)
    for i in range(1, 11):  # paver joints
        u = -7.8 + i * 2.5
        v0 = -24.4 if not 2.4 < u < 13.0 else -29.5
        a, b = site.ground(u, v0) + 0.35, site.ground(u, -19.0) + 0.35
        site.kit.quad([(u, v0, a), (u + 0.04, v0, a), (u + 0.04, -19.0, b), (u, -19.0, b)], RED_DARK)
    site.wall((0.3, -29.9), (15.3, -29.9), -0.2, 0.52, 0.4, RED_DARK, seen("#8F5A50"))  # raised front edge
    # sloping cream walls either side; the west one holds the leaning tree of 152135
    coped_edge(site, [(13.2, -24.6), (15.6, -29.7)], -0.2, 0.85, PLASTER, MARBLE, half=0.16, lip=0.08)
    bed = [(-0.2, -24.6), (-2.2, -29.4), (-5.4, -29.0), (-4.0, -24.6), (-0.2, -24.6)]
    coped_edge(site, bed, -0.2, 0.78, PLASTER, PLASTER_CAP, half=0.15)
    site.sheet(Polygon(bed).buffer(-0.12), 0.62, SOIL)
    crooked_tree(site, -3.1, -27.4, [((0, 0, 0.4), (-0.6, 0.1, 2.4), 0.24, 0.19), ((-0.6, 0.1, 2.4), (-1.9, 0.2, 4.6), 0.19, 0.13),
                                     ((-1.9, 0.2, 4.6), (-3.8, -0.7, 5.9), 0.11, 0.05), ((-1.9, 0.2, 4.6), (-1.7, 1.1, 6.6), 0.11, 0.05),
                                     ((-1.4, 0.15, 3.8), (0.7, -0.8, 5.6), 0.09, 0.04)],
                 [(-4.0, -0.8, 6.3, 1.7, 0.9), (-1.8, 1.2, 7.1, 1.8, 1.1), (0.8, -0.9, 6.0, 1.4, 0.8), (-2.4, -0.7, 7.0, 1.5, 0.9)], rng, BARK)
    shrub(with_ground(site, lambda u, v: site.ground(u, v) + 0.6), -1.9, -25.8, 0.6, 1.0, GREENS, rng)
    handrail(site, ((1.9, -25.2), (0.1, -29.4)), 0.34, STEEL, posts=0.75)
    handrail(site, ((0.1, -29.4), (-1.4, -29.6)), 0.34, STEEL, posts=0.75)
    site.sheet(Polygon(((2.2, -24.5), (0.2, -29.5), (-1.9, -29.4), (0.1, -24.5))), 0.35, WALK)
    for u in (1.6, 12.0):
        bin_green(with_ground(site, lambda a, b: site.ground(a, b) + 0.3), u, -18.7, "#2FA08E")
    # stone kerb and pots along the wings
    for a, b in (((-22.8, -21.5), (-8.2, -21.5)), ((20.1, -21.5), (35.6, -21.5))):
        site.wall(a, b, -0.3, 0.56, 0.75, seen("#A79E8E"), WALK)
    for u in (-21.8, -19.6, -11.6, -9.2, 21.6, 24.0, 29.0, 31.4, 34.0):
        pot(site, u, -21.75, site.ground(u, -21.75) + 0.56, rng)


def _planting(site: Site, rng: random.Random) -> None:
    lawn = _lawn(site)
    for ring in (WEST_LAWN, EAST_LAWN):
        lawn.sheet(Polygon(ring), 0.0, LAWN, cell=3.0)
    rubble_wall(site, ((-50.2, -49.5), (-46.5, -49.4)), rng, height=0.25, tail=WALL_M)
    rubble_wall(site, WEST_WALL, rng, height=WALL_M, tail=0.6)
    rubble_wall(site, EAST_WALL, rng, height=0.6, tail=WALL_M)
    for line, d0, d1, step, inset, colours in (
        (WEST_WALL, 47.5, 73.0, 1.15, -0.95, CROTON), (EAST_WALL, 1.0, 18.0, 1.2, -0.95, CROTON), (EAST_WALL, 18.5, 29.0, 1.0, -0.95, CROTON_GOLD),
    ):
        path = LineString(line)
        d = d0
        while d < min(d1, path.length - 0.3):
            a, b = path.interpolate(d).coords[0], path.interpolate(d + 0.2).coords[0]
            tu, tv = (b[0] - a[0]) / 0.2, (b[1] - a[1]) / 0.2
            shrub(lawn, a[0] + tv * inset, a[1] - tu * inset, rng.uniform(0.62, 0.85), rng.uniform(0.8, 1.15), colours, rng)
            d += step * rng.uniform(0.85, 1.15)
    for u in (-21.0, -18.4, -15.8, -13.2):  # low shrubs where the lawn meets the parking
        shrub(site, u, -32.6 + (u + 21.0) * -0.17 - 0.9, 0.7, 0.85, GREENS, rng)
    litter(site, Polygon(APRON).difference(Polygon(COURT)), 190, 0.35, DRY, rng, size=0.09)


def _trees(rng: random.Random) -> list[dict[str, Any]]:
    """Tall thin-stemmed shade trees on the lawns; everything else inside the rings is cleared first."""
    zones = []
    for ring, count in ((((-47.0, -46.6), (0.8, -45.8), (1.0, -41.5), (-2.0, -37.2), (-14.0, -35.0), (-24.0, -32.0), (-25.0, -22.6), (-35.0, -23.6), (-47.0, -30.0)), 24),
                        (((18.8, -45.8), (43.0, -45.0), (43.0, -21.5), (37.8, -21.5), (36.8, -32.5), (20.0, -36.8)), 13)):
        shape, spots = Polygon(ring), []
        u0, v0, u1, v1 = shape.bounds
        for _ in range(count * 80):
            u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
            if len(spots) < count and shape.contains(Point(u, v)) and all(math.dist((u, v), s[:2]) > 4.9 for s in spots):
                spots.append((u, v, round(rng.uniform(0.95, 1.5), 2), rng.choice((1, 2, 0, 1, 2, 3, 4, 2, 0, 1, 3, 7))))
        zones.append({"ring": [cir_to_xy(*p) for p in ring], "trees": [(*cir_to_xy(u, v), 1, scale, shade) for u, v, scale, shade in spots]})
    return zones


def build_hero(context: dict[str, Any]) -> None:
    site, rng = Site(context["terrain"], cir_to_xy), random.Random(152112)
    island = LineString(((9.7, -45.7), (8.6, -34.9))).buffer(0.6)
    site.sheet(Polygon(APRON).difference(Polygon(COURT)).difference(island), 0.32, ASPHALT, cell=3.0)
    for i in range(8):  # the drive runs over the kerb to the edge of the road
        u0, u1 = (2.0 + 2.0 * t for t in (i, i + 1))
        near, far = [(u, road_edge(u) + 0.1) for u in (u0, u1)], [(u, road_edge(u) - 0.4) for u in (u1, u0)]
        site.kit.quad([(*p, site.ground(*p) + up) for p, up in zip((*far[::-1], *near[::-1]), (0.3, 0.3, 0.32, 0.32))], ASPHALT)
    _court(site, rng)
    _island(site, rng)
    _planting(site, rng)
    for u, v, colour in ((-10.4, -25.2, "#24262B"), (-12.0, -25.4, "#2E3B52"), (-13.6, -25.1, "#5B2A2A"), (-16.9, -29.6, "#24262B"),
                         (-18.4, -29.2, "#30343C"), (-19.9, -28.9, "#7A2B2B"), (17.6, -26.6, "#24262B"), (22.4, -25.6, "#8A8F96")):
        motorbike(site, u, v, site.ground(u, v) + 0.33, colour)
    context.setdefault("tree_zones", []).extend(_trees(rng))
    for u0, u1, v0, v1 in ((2.0, 17.6, -50.0, -17.0), (-22.0, 34.0, -31.0, -17.0)):
        pts = [cir_to_xy(u, v) for u in (u0, u1) for v in (v0, v1)]
        context["tree_clear_rects"].append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    print(f"  CIR grounds: {site.finish('STATIC_Build_CirGrounds', context['mat_hero_accents'])} faces")
