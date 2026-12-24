"""Garden dressing shared by the AB-2 and Central Library fronts: big bushes, boulders, stone tables, and
planting that keeps off the roads. Positions are in the `campus_frame` (u east, v north).
"""

from __future__ import annotations

import json
import math
import random
from typing import Any, Iterable

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from campus_frame import uv_to_xy, xy_to_uv
from hero_models.site_kit import Site, seen

PALM, TREE, BUSH = 0, 1, 2


def asphalt_uv(config: Any) -> Any:
    """Every road surface as one shape in the campus frame."""
    polys = json.loads(config.ROADS_MERGED_PATH.read_text(encoding="utf-8"))["asphaltPolygons"]
    rings = [[[xy_to_uv(*p[:2]) for p in ring] for ring in poly] for poly in polys]
    return unary_union([Polygon(r[0], r[1:]).buffer(0) for r in rings])


class Garden(Site):
    """A `Site` that knows where not to plant (`blocked`) and collects the trees and bushes it places."""

    def __init__(self, context: dict[str, Any], seed: str, blocked: Any) -> None:
        super().__init__(context["terrain"], uv_to_xy)
        self.context, self.blocked = context, blocked
        self.rng = random.Random(seed)
        self.trees: list[tuple[float, float, int, float, int]] = []  # (u, v, type, scale, shade)
        self.bushes: list[tuple[float, float, int, float, int]] = []

    def free(self, u: float, v: float, clear: float) -> bool:
        return self.blocked.distance(Point(u, v)) >= clear

    # -- trees ---------------------------------------------------------------------
    def plant(self, u: float, v: float, kind: int, scale: tuple[float, float], shades: tuple[int, ...],
              spacing: float = 3.2, clear: float | None = None) -> bool:
        if not self.free(u, v, (1.0 if kind == PALM else 2.0) if clear is None else clear):
            return False
        if any(math.hypot(u - a, v - b) < spacing for a, b, *_ in self.trees):
            return False
        self.trees.append((u, v, kind, round(self.rng.uniform(*scale), 2), self.rng.choice(shades)))
        return True

    def scatter(self, area: Any, count: int, kind: int, scale: tuple[float, float], shades: tuple[int, ...],
                spacing: float, clear: float | None = None) -> int:
        """Up to `count` trees at random spots inside `area`."""
        u0, v0, u1, v1 = area.bounds
        placed = 0
        for _ in range(count * 60):
            if placed >= count:
                break
            u, v = self.rng.uniform(u0, u1), self.rng.uniform(v0, v1)
            if area.contains(Point(u, v)) and self.plant(u, v, kind, scale, shades, spacing, clear):
                placed += 1
        return placed

    def zone(self, ring: Iterable[tuple[float, float]]) -> None:
        """Hand the collected plants to the tree builder; they replace whatever stood inside `ring`."""
        self.context.setdefault("tree_zones", []).append({
            "ring": [uv_to_xy(*p) for p in ring],
            "trees": [(*uv_to_xy(u, v), kind, scale, shade) for u, v, kind, scale, shade in self.trees + self.bushes],
        })
        self.trees, self.bushes = [], []

    # -- bushes ----------------------------------------------------------------------
    def bush(self, u: float, v: float, scale: float = 1.0, shade: int = 0, clear: float | None = None) -> None:
        """A big leafy bush (about 2.4 m across at scale 1, planted 1.3 times that), drawn like the trees.
        Shades 0-3 are greens; 4, 5, 6 carry red, orange and yellow flowers."""
        if not self.free(u, v, 0.9 * scale if clear is None else clear):
            return
        if any(math.hypot(u - a, v - b) < 1.1 for a, b, *_ in self.bushes + self.trees):
            return
        self.bushes.append((u, v, BUSH, round(1.3 * scale * self.rng.uniform(0.9, 1.1), 2), shade))

    def row(self, line: Iterable[tuple[float, float]], step: float, scale: float,
            shades: tuple[int, ...] = (0,), clear: float | None = None) -> None:
        """Bushes packed along a line, leaving out any that would stand on a road or path."""
        path = LineString(list(line))
        for i in range(int(path.length / step) + 1):
            self.bush(*path.interpolate(i * step).coords[0], scale, shades[i % len(shades)], clear)

    # -- furniture -----------------------------------------------------------------
    def boulder(self, u: float, v: float, size: float) -> None:
        z, n = self.ground(u, v), 7
        turn = self.rng.uniform(0.0, math.tau)

        def ring(scale: float, height: float) -> list[tuple[float, float, float]]:
            out = []
            for i in range(n):
                a, r = turn + math.tau * i / n, size * scale * self.rng.uniform(0.75, 1.15)
                out.append((u + r * math.cos(a), v + r * 0.7 * math.sin(a), z + height * size))
            return out
        low, high = ring(1.0, -0.05), ring(0.65, 0.6)
        for i in range(n):
            j = (i + 1) % n
            self.kit.quad([low[i], low[j], high[j], high[i]], seen("#8E877B" if i % 2 else "#7D766B"))
            self.kit.tri([high[i], high[j], (u, v, z + 0.75 * size)], seen("#A29B8E"))

    def stone_table(self, u: float, v: float) -> None:
        """Round red-topped table with four curved stools, as beside the front road."""
        z = self.ground(u, v)
        self.drum(u, v, z - 0.1, z + 0.68, 0.22, 0.18, 8, seen("#CFC6B4"))
        self.drum(u, v, z + 0.68, z + 0.82, 0.8, 0.8, 10, seen("#A4523F"), seen("#B5644E"))
        for k in range(4):
            su, sv = u + 1.35 * math.cos(math.tau * k / 4 + 0.4), v + 1.35 * math.sin(math.tau * k / 4 + 0.4)
            self.drum(su, sv, z - 0.1, z + 0.4, 0.2, 0.18, 6, seen("#CFC6B4"))
            self.drum(su, sv, z + 0.4, z + 0.5, 0.42, 0.42, 8, seen("#A4523F"), seen("#B5644E"))

    def bench(self, u: float, v: float, facing: float) -> None:
        """Stone bench whose long side looks along `facing` (radians, 0 = east)."""
        z = self.ground(u, v)
        du, dv = -math.sin(facing), math.cos(facing)
        for s in (-0.6, 0.6):
            self.drum(u + du * s, v + dv * s, z - 0.1, z + 0.42, 0.17, 0.15, 6, seen("#8D877D"))
        a, b = (u - du * 0.9, v - dv * 0.9), (u + du * 0.9, v + dv * 0.9)
        self.wall(a, b, 0.42, 0.56, 0.24, seen("#B9B3A8"), seen("#CBC6BB"))


def union(shapes: list[Any]) -> Any:
    return unary_union(shapes)
