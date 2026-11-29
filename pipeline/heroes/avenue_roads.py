"""Lit, tree-lined avenue: Main Gate -> tennis courts -> AB-1 -> Main Canteen (the user's marked route, 2026-11-28).

Not a geometry hero (no `build_hero`): it supplies placements to the two generic passes.
  - `merge_roads.py` replaces the generic one-sided, 28 m curb lamps along these roads with
    `avenue_lamp_candidates()`: lamps on BOTH kerbs, every LAMP_STEP_M, staggered.
  - `build_scene.py` adds `avenue_tree_candidates()` as shade-tree rows on both verges, after the scatter pass
    and through the usual `_is_clear` checks (buildings, roads, the AB-1 entry, existing trees).

Centrelines (local metres, +x east, +y north) follow OSM:
  - way/128964701 "Amrita University main road" from just east of the Main Gate to the AB-1 junction,
  - way/528938320 east past AB-1 and north to the Main Canteen,
  - way/528944019 the AB-1 approach from the main road up to the fountain plaza (lamps only: the AB-1 garden
    already lines it with palms).
"""

from __future__ import annotations

import math

ROAD_HALF_W = 2.4  # merge_roads ROAD_HALF_WIDTH_M["residential"]

AVENUES: dict[str, dict] = {
    "main_road": {
        "pts": ((-6.0, -382.6), (1.0, -382.0), (112.0, -378.0), (162.0, -374.0), (171.0, -373.0), (250.0, -367.0),
                (321.0, -361.0), (323.5, -358.5), (324.0, -357.0), (316.0, -278.0)),
        "trees": True,
    },
    "ab1_approach": {
        "pts": ((250.0, -367.0), (249.0, -352.0)),
        "trees": False,
    },
}

LAMP_STEP_M = 18.0
LAMP_OFFSET_M = ROAD_HALF_W + 0.9    # same kerb setback as merge_roads' lamps
TREE_STEP_M = 10.0
TREE_OFFSET_M = ROAD_HALF_W + 5.0    # canopy clear of the lamp heads and the asphalt


def _walk(pts: tuple[tuple[float, float], ...], step: float, start: float) -> list[tuple[float, float, float, float]]:
    """Points every `step` m along the polyline: (x, y, left-normal x, left-normal y)."""
    out: list[tuple[float, float, float, float]] = []
    acc, next_at = 0.0, start
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, by - ay)
        if seg < 1e-6:
            continue
        dx, dy = (bx - ax) / seg, (by - ay) / seg
        while acc + seg >= next_at:
            t = (next_at - acc) / seg
            out.append((ax + dx * seg * t, ay + dy * seg * t, -dy, dx))
            next_at += step
        acc += seg
    return out


def distance_to_avenue(x: float, y: float) -> float:
    """Distance from (x, y) to the nearest avenue centreline."""
    best = float("inf")
    for spec in AVENUES.values():
        for (ax, ay), (bx, by) in zip(spec["pts"], spec["pts"][1:]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9)))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def avenue_lamp_candidates() -> list[tuple[float, float, float, float]]:
    """(x, y, out_nx, out_ny) lamp feet on both kerbs; (out_nx, out_ny) points away from the asphalt.

    The two sides are staggered by half a step, as on the real campus avenues.
    """
    out = []
    for spec in AVENUES.values():
        for side, start in ((1.0, 6.0), (-1.0, 6.0 + LAMP_STEP_M / 2)):
            for x, y, nx, ny in _walk(spec["pts"], LAMP_STEP_M, start):
                out.append((x + side * nx * LAMP_OFFSET_M, y + side * ny * LAMP_OFFSET_M, side * nx, side * ny))
    return out


def avenue_tree_candidates() -> list[tuple[float, float, int, float]]:
    """(x, y, type, scale) avenue trees on both verges (mostly broadleaf rain trees, some palms)."""
    out = []
    for name_i, spec in enumerate(AVENUES.values()):
        if not spec["trees"]:
            continue
        for side, start in ((1.0, 3.0), (-1.0, 3.0 + TREE_STEP_M / 2)):
            for k, (x, y, nx, ny) in enumerate(_walk(spec["pts"], TREE_STEP_M, start)):
                h = ((k * 2654435761) ^ (name_i * 97 + (7 if side > 0 else 13))) & 0xFFFF
                ttype = 0 if h % 5 == 0 else 1
                scale = round(1.15 + 0.35 * ((h >> 4) % 100) / 100.0, 2)
                out.append((x + side * nx * TREE_OFFSET_M, y + side * ny * TREE_OFFSET_M, ttype, scale))
    return out
