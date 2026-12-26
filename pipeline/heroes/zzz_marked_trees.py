"""Trees scattered at random over the areas the owner marked on map views (`overrides.json` -> "marked_trees").

Each area is filled by dropping points anywhere inside it and keeping those at least `spacing_m` from the others,
so the planting has no rows or clumps. Runs after every other module (the loader sorts by name), so trees can be
kept off whatever was actually built. The spots go into `context["marked_tree_spots"]`, which build_scene appends
after all other planting and thinning, so no other tree moves.
"""

from __future__ import annotations

import math
import random
from typing import Any

from mathutils import Vector

from hero_models.road_mask import RoadMask
from terrain_utils import point_in_ring_2d

from .zzz_pool_greening import _built_surfaces, _segment_dist, _walk_edges

ROAD_GAP_M = 3.0
PATH_GAP_M = 3.0
OBJECT_GAP_M = 2.5
WALL_GAP_M = 4.5  # clear of the perimeter wall's line
FLAT_M = 0.35  # anything lower than this above the terrain is ground cover, not an obstacle


def build_hero(context: dict[str, Any]) -> None:
    cfg = context["overrides"].get("marked_trees") or {}
    areas = [[(float(x), float(y)) for x, y in ring] for ring in cfg.get("areas") or []]
    if not areas:
        return
    spacing = float(cfg["spacing_m"])
    wall = [(float(x), float(y)) for x, y in (context["overrides"].get("campus_perimeter") or {}).get("wall") or []]
    xs = [p[0] for ring in areas for p in ring]
    ys = [p[1] for ring in areas for p in ring]
    built = _built_surfaces((min(xs) - 6.0, min(ys) - 6.0, max(xs) + 6.0, max(ys) + 6.0))
    asphalt = RoadMask(context["config"])
    edges = _walk_edges(context)
    terrain = context["terrain"]
    offsets = [(0.0, 0.0), (OBJECT_GAP_M, 0.0), (-OBJECT_GAP_M, 0.0), (0.0, OBJECT_GAP_M), (0.0, -OBJECT_GAP_M)]

    def standing(x: float, y: float) -> bool:
        hit = built.ray_cast(Vector((x, y, 900.0)), Vector((0.0, 0.0, -1.0)))[0]
        return hit is not None and hit.z - terrain.sample(x, y) > FLAT_M

    def open_ground(x: float, y: float) -> bool:
        if asphalt.near(x, y, ROAD_GAP_M):
            return False
        if any(_segment_dist(x, y, *edge) < PATH_GAP_M for edge in edges):
            return False
        if any(_segment_dist(x, y, *a, *b) < WALL_GAP_M for a, b in zip(wall, wall[1:])):
            return False
        return not any(standing(x + dx, y + dy) for dx, dy in offsets)

    rng = random.Random(1228)
    spots: list[tuple[float, float, int, float, int]] = context["marked_tree_spots"]
    chosen: list[tuple[float, float]] = []
    for ring in areas:
        rx = [p[0] for p in ring]
        ry = [p[1] for p in ring]
        for _ in range(int((max(rx) - min(rx)) * (max(ry) - min(ry)) / spacing**2 * 30)):
            px, py = rng.uniform(min(rx), max(rx)), rng.uniform(min(ry), max(ry))
            if not point_in_ring_2d(px, py, ring):
                continue
            if any(math.hypot(px - x, py - y) < spacing for x, y in chosen) or not open_ground(px, py):
                continue
            chosen.append((px, py))
            spots.append((px, py, 1, round(rng.uniform(0.85, 1.3), 2), rng.randrange(4)))
    print(f"  Marked trees: {len(chosen)} scattered over {len(areas)} areas")
