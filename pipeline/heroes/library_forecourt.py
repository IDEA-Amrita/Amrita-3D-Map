"""Red and grey interlocking paving on the Central Library's drop-off loop, with lamp posts and the red tactile tiles
at the foot of the entrance stair (site photos and videos of 21 Dec 2026)."""

from __future__ import annotations

import json
from typing import Any

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from campus_frame import uv_to_xy, xy_to_uv
from hero_models.library_hero import PORCH, STEPS_END_V
from hero_models.site_kit import Site, seen

LOOP_ID = "road/central-library-dropoff-link"
LAMP_OFFSET_M = 3.9
# Both legs of the loop from the front road up to the porch; the lane to the west stays asphalt
LOOP_AREA = Polygon([(18.0, -18.0), (88.0, -18.0), (88.0, -61.6), (24.6, -61.6), (18.0, -52.0)])

# Curated planting (ring, trees as (u, v, 0 palm | 1 canopy, scale, shade)); replaces whatever stood inside each ring
TREE_ZONES = (
    (  # mango lawn inside the loop, thinned round the path and the name board, with palms beside the porch
        [(24.3, -60.3), (79.3, -60.3), (78.6, -29.6), (24.3, -30.4)],
        [(30.0, -37.5, 1, 0.95, 0), (36.5, -45.0, 1, 0.88, 1), (28.8, -50.0, 1, 1.0, 2), (36.5, -56.0, 1, 0.82, 0),
         (38.4, -33.4, 0, 0.85, 1), (36.0, -35.6, 0, 0.72, 2), (39.0, -38.0, 0, 0.78, 0),
         (61.8, -33.4, 0, 0.85, 2), (64.2, -36.0, 0, 0.74, 0), (62.5, -45.5, 1, 0.86, 2), (72.5, -38.0, 1, 0.95, 1),
         (70.5, -50.0, 1, 1.0, 0), (60.5, -55.5, 1, 0.8, 1)],
    ),
    ([(18.8, -21.6), (40.6, -21.6), (40.6, -18.6), (18.8, -18.6)], [(22.4, -20.2, 1, 0.78, 1), (35.6, -20.2, 1, 0.92, 3)]),
    ([(59.4, -21.6), (85.0, -21.6), (85.0, -18.6), (59.4, -18.6)], [(64.4, -20.2, 1, 0.92, 3), (77.0, -20.2, 1, 0.78, 1)]),
    ([(13.6, 45.4), (15.4, 45.4), (15.4, 47.2), (13.6, 47.2)], [(14.6, 46.3, 1, 1.25, 1)]),  # big shade tree in the lane
)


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
        for t in (0.2, 0.8):
            x, y = path.interpolate(path.length * t).coords[0]
            xy_site.lamp(x, y, xy_site.ground(x, y))
    for ring, trees in TREE_ZONES:
        context.setdefault("tree_zones", []).append({
            "ring": [uv_to_xy(*p) for p in ring],
            "trees": [(*uv_to_xy(u, v), kind, scale, shade) for u, v, kind, scale, shade in trees],
        })
    print(f"  Library forecourt: {site.finish('GROUND_LibraryForecourt', context['mat_hero_accents'])} faces")
