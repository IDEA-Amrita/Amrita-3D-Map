"""Keep the campus tree scatter unchanged when a hero model replaces an OSM building or adds a road.

`build_scene.generate_trees_data` draws every tree from one shared `random.Random(42)`, so changing any
of its inputs (a building collider, a courtyard lawn, a road) flips `_is_clear` checks and reshuffles
~2,000 trees across the whole campus. To keep a rebuild's tree diff local:

  1. The scatter runs against the inputs main had before the rebuild: for each id in
     `LEGACY_OUTLINE_IDS` the OSM outline's collider and auto lawns are swapped back in
     (`note_lawns` / `note_collider`), boxes in `SCATTER_ONLY_IDS` stay as colliders without a mesh,
     and the roads in `POST_SCATTER_ROAD_IDS` are held out.
  2. After the last `rng` draw, `keep_scattered_tree` clears trees off the new geometry: every
     registered hero filter, plus the held-out roads.

Hero modules register themselves here (see maitheyi_hero / adithi_hero).
"""

from __future__ import annotations

import math
from typing import Any, Callable

LEGACY_OUTLINE_IDS: set[str] = set()
SCATTER_ONLY_IDS: set[str] = set()
POST_SCATTER_ROAD_IDS: set[str] = set()
_FILTERS: list[Callable[[float, float], bool]] = []

_lawn_spans: list[tuple[int, int, list]] = []
_collider_swaps: list[tuple[int, Any]] = []
_post_roads: list[tuple[list[tuple[float, float]], float]] = []


def register(*, outline_ids=(), scatter_only_ids=(), road_ids=(), keep: Callable[[float, float], bool] | None = None) -> None:
    LEGACY_OUTLINE_IDS.update(outline_ids)
    SCATTER_ONLY_IDS.update(scatter_only_ids)
    POST_SCATTER_ROAD_IDS.update(road_ids)
    if keep is not None and keep not in _FILTERS:
        _FILTERS.append(keep)


def note_lawns(start: int, count: int, legacy: list) -> None:
    """courtyard_lawns[start:start+count] are this building's new lawns; the scatter uses `legacy` instead."""
    _lawn_spans.append((start, count, legacy))


def note_collider(index: int, legacy: Any) -> None:
    _collider_swaps.append((index, legacy))


def scatter_inputs(solid_colliders: list, courtyard_lawns: list, road_colliders: list, overrides: dict) -> tuple[list, list, list]:
    colliders = list(solid_colliders)
    for idx, legacy in _collider_swaps:
        colliders[idx] = legacy
    lawns = list(courtyard_lawns)
    for start, count, legacy in sorted(_lawn_spans, key=lambda s: -s[0]):
        lawns[start:start + count] = legacy
    import config

    firsts = []
    for road in overrides.get("custom_roads") or []:
        if road.get("id") in POST_SCATTER_ROAD_IDS and road.get("points"):
            x, z = config.latlon_to_local_xz(*road["points"][0])
            firsts.append((x, -z))
    roads = []
    _post_roads.clear()
    for pts, half_w, curb_w in road_colliders:
        if any(math.dist(pts[0], f) < 0.5 for f in firsts):
            _post_roads.append((pts, half_w + curb_w + 2.0))
        else:
            roads.append((pts, half_w, curb_w))
    return colliders, lawns, roads


def _seg_dist(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def keep_scattered_tree(x: float, y: float) -> bool:
    if not all(f(x, y) for f in _FILTERS):
        return False
    return all(_seg_dist(x, y, a, b) >= pad for pts, pad in _post_roads for a, b in zip(pts, pts[1:]))
