"""Red and grey interlocking paving on the Central Library's drop-off loop, with lamp posts and the red tactile tiles
at the foot of the entrance stair, and the planted lawn inside the loop: neem and mango shade, araucaria pines,
palms by the porch, stone tables, boulders, flowering borders and the flagged footpath along the front road
(site photos and videos of 21 Dec 2026)."""

from __future__ import annotations

import json
from typing import Any

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from campus_frame import uv_to_xy, xy_to_uv
from heroes.guest_house_garden import _araucaria_pine  # noqa: PLC2701
from hero_models.garden_kit import PALM, TREE, Garden, union
from hero_models.library_hero import PORCH, SIGN_UV, STEPS_END_V
from hero_models.site_kit import Site, seen

LOOP_ID = "road/central-library-dropoff-link"
LAMP_OFFSET_M = 3.9
# Both legs of the loop from the front road up to the porch; the lane to the west stays asphalt
LOOP_AREA = Polygon([(18.0, -18.0), (88.0, -18.0), (88.0, -61.6), (24.6, -61.6), (18.0, -52.0)])

# The mango lawn inside the loop: (area, shade trees, palms); plus narrow strips by the walls and east of the loop
LAWN = [(24.3, -60.3), (79.3, -60.3), (78.6, -29.6), (24.3, -30.4)]
NORTH_STRIPS = ([(18.8, -21.6), (40.6, -21.6), (40.6, -18.6), (18.8, -18.6)],
                [(59.4, -21.6), (85.0, -21.6), (85.0, -18.6), (59.4, -18.6)])
EAST_SIDE = [(86.0, -61.0), (99.0, -61.0), (99.0, -22.0), (86.0, -22.0)]
LANE_TREE = [(13.6, 45.4), (15.4, 45.4), (15.4, 47.2), (13.6, 47.2)]
FOOTPATH = (18.0, 88.0, -63.7, -61.6)  # stone flags along the front road
PATH = (48.3, 51.7, -62.5, -35.6)      # the walk from the road to the porch


def _planting(context: dict[str, Any], road: Any, loop: Any) -> None:
    u0, u1, v0, v1 = FOOTPATH
    path = box(PATH[0], PATH[2], PATH[1], PATH[3])
    keep_off = union([road, loop, box(PORCH[0], PORCH[2] - 0.6, PORCH[1], STEPS_END_V), path, box(u0, v0, u1, v1),
                      Point(*SIGN_UV).buffer(2.6)])
    garden = Garden(context, "library-front", keep_off)

    # stone footpath with a canna border, and the walk up to the porch in the loop's own pavers
    flags = box(u0, v0, u1, v1).difference(road)
    garden.chequer(flags, 0.33, seen("#B7B6B0"), seen("#A3A29D"), cell=1.1)
    garden.row([(u0 + 1.0, v1 + 1.0), (PATH[0] - 1.2, v1 + 1.0)], 2.3, 0.75, (5, 1, 2), clear=0.6)
    garden.row([(PATH[1] + 1.2, v1 + 1.0), (u1 - 8.0, v1 + 1.0)], 2.3, 0.75, (6, 1, 2), clear=0.6)
    garden.chequer(path.difference(loop), 0.31, seen("#978B86"), seen("#A47B6E"), cell=1.7)
    for u in (PATH[0] - 0.7, PATH[1] + 0.7):
        garden.row([(u - 0.5 if u < 50.0 else u + 0.5, -57.0), (u - 0.5 if u < 50.0 else u + 0.5, -39.0)], 3.0, 0.75, (0, 4, 1), clear=-1.0)

    # the lawn: royal palms by the porch, araucaria pines, then neem and mango shade over the rest
    lawn = Polygon(LAWN)
    for u, v in ((38.6, -33.4), (35.4, -35.8), (39.6, -38.6), (61.4, -33.4), (64.6, -36.2), (60.4, -38.8)):
        garden.plant(u, v, PALM, (0.95, 1.2), (0, 2), spacing=2.4, clear=0.8)
    for u, v in ((45.6, -59.2), (54.4, -59.2)):  # a palm either side where the walk meets the road
        garden.plant(u, v, PALM, (1.0, 1.15), (1, 2), spacing=2.4, clear=0.6)
    pines = ((73.5, -52.0, 12.0), (76.0, -44.5, 14.0), (70.0, -57.0, 10.5), (30.0, -56.5, 11.0), (75.0, -35.0, 9.5))
    for u, v, height in pines:
        if garden.free(u, v, 1.2):
            x, y = uv_to_xy(u, v)
            _araucaria_pine(garden.bm, garden.kit.col, x, y, garden.ground(u, v), height)
    for u, v in ((30.5, -50.0), (44.0, -53.0), (57.0, -47.0), (68.0, -46.0)):
        garden.stone_table(u, v)
    for u, v, size in ((34.0, -42.0, 1.1), (43.5, -44.5, 0.7), (62.0, -55.0, 1.3), (66.5, -33.5, 0.8), (45.0, -33.5, 0.6)):
        if garden.free(u, v, 0.5):
            garden.boulder(u, v, size)
    taken = union([Point(u, v).buffer(2.4) for u, v, _ in pines]
                  + [Point(u, v).buffer(2.2) for u, v in ((30.5, -50.0), (44.0, -53.0), (57.0, -47.0), (68.0, -46.0))])
    open_lawn = lawn.difference(taken)
    garden.scatter(open_lawn, 24, TREE, (0.72, 1.0), (0, 1, 3, 3), spacing=6.0, clear=1.5)
    for _ in range(22):  # big bushes under the trees
        u, v = garden.rng.uniform(26.0, 77.0), garden.rng.uniform(-58.0, -32.0)
        if garden.free(u, v, 0.8):
            garden.bush(u, v, garden.rng.uniform(0.75, 1.15), garden.rng.choice((0, 1, 3)), clear=1.2)

    # a bank of flowering bushes along the inner edge of the loop
    inner = lawn.difference(keep_off.buffer(0.9))
    for part in getattr(inner, "geoms", [inner]):
        if part.area < 30.0:
            continue
        edge = list(part.exterior.coords)
        garden.row(edge, 2.3, 0.85, (1, 4, 0, 3, 5), clear=0.6)
    garden.zone(LAWN)

    for ring in NORTH_STRIPS:
        area = Polygon(ring)
        garden.scatter(area, 4, TREE, (0.75, 1.0), (1, 3), spacing=4.5, clear=0.8)
        a, b = ring[0], ring[1]
        garden.row([(a[0] + 0.8, -19.2), (b[0] - 0.8, -19.2)], 2.0, 0.95, (0, 6, 3), clear=0.4)
        garden.zone(ring)
    garden.scatter(Polygon(EAST_SIDE), 22, TREE, (0.9, 1.25), (0, 3), spacing=4.6)
    garden.scatter(Polygon(EAST_SIDE), 8, PALM, (0.95, 1.15), (0, 2), spacing=3.0)
    garden.zone(EAST_SIDE)
    garden.plant(14.6, 46.3, TREE, (1.25, 1.25), (1,), clear=0.0)  # big shade tree in the lane
    garden.zone(LANE_TREE)
    print(f"  Library garden: {garden.finish('GROUND_LibraryGarden', context['mat_hero_accents'])} faces")


def build_hero(context: dict[str, Any]) -> None:
    config = context["config"]
    road = next(r for r in context["overrides"]["custom_roads"] if r["id"] == LOOP_ID)
    line = LineString([(x, -z) for x, z in (config.latlon_to_local_xz(lat, lon) for lat, lon in road["points"])])
    asphalt = json.loads(config.ROADS_MERGED_PATH.read_text(encoding="utf-8"))["asphaltPolygons"]
    rings = [[[xy_to_uv(*p[:2]) for p in ring] for ring in poly] for poly in asphalt]
    loop = unary_union([Polygon(r[0], r[1:]).buffer(0).intersection(LOOP_AREA) for r in rings])
    porch = box(PORCH[0], PORCH[2] - 0.2, PORCH[1], STEPS_END_V)
    tiles = box(44.4, STEPS_END_V - 3.2, 55.6, STEPS_END_V)

    site = Site(context["terrain"], uv_to_xy)
    site.chequer(loop.union(porch).difference(tiles), 0.29, seen("#978B86"), seen("#A47B6E"), cell=1.7)
    site.sheet(tiles, 0.30, seen("#B4553F"))
    xy_site = site.at(lambda x, y: (x, y))
    for side in ("left", "right"):
        path = line.parallel_offset(LAMP_OFFSET_M, side)
        for t in (0.12, 0.36, 0.64, 0.88):
            x, y = path.interpolate(path.length * t).coords[0]
            xy_site.lamp(x, y, xy_site.ground(x, y))
    print(f"  Library forecourt: {site.finish('GROUND_LibraryForecourt', context['mat_hero_accents'])} faces")
    _planting(context, unary_union([Polygon(r[0], r[1:]).buffer(0) for r in rings]), loop.union(porch))
