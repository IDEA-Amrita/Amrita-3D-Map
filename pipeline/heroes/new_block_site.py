"""The unfinished concrete block between AB-4 and the Aerospace Hangar.

Seen in the owner's photos of 21 Dec 2026 (152951, 153241, 153300): bare grey columns and slabs, stair heads still in
scaffolding and blue sheets along Play Ground Rd. Footprint from satellite view. Update or remove once it is finished.
"""

from __future__ import annotations

import math
from typing import Any

from hero_models.geom_helpers import local_to_world_2d
from hero_models.site_kit import Site, seen

ORIGIN = (408.5, 67.0)
ROT = math.radians(4.5)
HALF_U, HALF_V = 22.5, 12.0
FLOORS, STEP_M = 5, 3.5

C = {k: seen(v) for k, v in {
    "slab": "#8F8D86", "column": "#7F7D77", "inside": "#3B3B3A", "block": "#B9B5AA", "prop": "#7A6550",
    "sheet": "#2F5FA8", "sheet_b": "#28539A", "earth": "#B08E6A", "deck": "#A7A49A",
}.items()}


def build_hero(context: dict[str, Any]) -> None:
    def to_xy(u: float, v: float) -> tuple[float, float]:
        return local_to_world_2d(*ORIGIN, u, v, ROT)

    site = Site(context["terrain"], to_xy)
    k = site.kit
    z = max(site.ground(u, v) for u in (-HALF_U, HALF_U) for v in (-HALF_V, HALF_V)) + 0.3
    site.box(0, 0, HALF_U, HALF_V, z - 2.2, z, C["slab"])
    for f in range(1, FLOORS + 1):
        site.box(0, 0, HALF_U + 0.3, HALF_V + 0.3, z + f * STEP_M - 0.32, z + f * STEP_M, C["slab"], C["deck"])
    for f in range(FLOORS):
        site.box(0, 0, HALF_U - 4.0, HALF_V - 4.0, z + f * STEP_M, z + (f + 1) * STEP_M - 0.32, C["inside"])
        if f in (0, 2):  # first infill blockwork
            site.box(-6.0, -HALF_V + 0.25, 7.0, 0.12, z + f * STEP_M, z + f * STEP_M + 2.2, C["block"])
    top = z + FLOORS * STEP_M
    for i in range(8):
        u = -HALF_U + 0.4 + i * (2 * HALF_U - 0.8) / 7
        for v in (-HALF_V + 0.4, HALF_V - 0.4):
            site.box(u, v, 0.25, 0.25, z, top, C["column"])
    for v in (-HALF_V / 3, HALF_V / 3):
        for u in (-HALF_U + 0.4, HALF_U - 0.4):
            site.box(u, v, 0.25, 0.25, z, top, C["column"])
    k.box((-HALF_U + 5, HALF_U - 5, -HALF_V, -HALF_V + 0.2), top, top + 1.0, C["block"])
    for u, v in ((-HALF_U + 3.4, HALF_V - 2.4), (HALF_U - 6.0, HALF_V - 2.4), (HALF_U - 6.0, -HALF_V + 3.0), (-HALF_U + 3.4, -HALF_V + 3.0)):
        site.box(u, v, 3.2, 2.2, top + 2.9, top + 3.15, C["slab"], C["deck"])
        for du in (-3.0, -1.0, 1.0, 3.0):
            for dv in (-2.0, 2.0):
                site.box(u + du, v + dv, 0.08, 0.08, top, top + 2.9, C["prop"])
    # Blue sheet hoarding on the road side and along Y.B. Annex Rd
    for a, b in (((-27.0, -15.6), (-27.0, 15.0)), ((-27.0, -15.6), (12.0, -15.6))):
        count = 13
        for i in range(count):
            p, q = ([a[j] + (b[j] - a[j]) * t / count for j in (0, 1)] for t in (i, i + 1))
            site.wall(p, q, -0.3, 2.5, 0.04, C["sheet" if i % 2 else "sheet_b"])

    pts = [to_xy(u, v) for u in (-28.0, HALF_U + 3.0) for v in (-16.5, 16.0)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    context["tree_clear_rects"].append((min(xs), min(ys), max(xs), max(ys)))
    print(f"  Unfinished block: {site.finish('STATIC_Build_NewBlockSite', context['mat_hero_accents'])} faces")
