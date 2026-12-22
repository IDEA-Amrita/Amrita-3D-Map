"""Point tests against the merged road polygons, so paths, hedges and planting can keep off the asphalt."""

from __future__ import annotations

import json
import math
from typing import Any

Ring = list[tuple[float, float]]


def inside(x: float, y: float, ring: Ring) -> bool:
    odd = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            odd = not odd
    return odd


class RoadMask:
    def __init__(self, config: Any) -> None:
        data = json.loads(config.ROADS_MERGED_PATH.read_text(encoding="utf-8"))
        self.polys = []
        for rings in data.get("asphaltPolygons", []):
            outer = [(float(p[0]), float(p[1])) for p in rings[0]]
            holes = [[(float(p[0]), float(p[1])) for p in r] for r in rings[1:]]
            self.polys.append((outer, holes))
        self.edges: dict[tuple[int, int], list[tuple[float, float, float, float]]] = {}
        for outer, holes in self.polys:
            for ring in (outer, *holes):
                for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                    for cx in range(int(min(ax, bx) // 20), int(max(ax, bx) // 20) + 1):
                        for cy in range(int(min(ay, by) // 20), int(max(ay, by) // 20) + 1):
                            self.edges.setdefault((cx, cy), []).append((ax, ay, bx, by))

    def contains(self, x: float, y: float) -> bool:
        return any(inside(x, y, outer) and not any(inside(x, y, h) for h in holes) for outer, holes in self.polys)

    def near(self, x: float, y: float, margin: float) -> bool:
        if self.contains(x, y):
            return True
        cx, cy = int(x // 20), int(y // 20)
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for ax, ay, bx, by in self.edges.get((i, j), ()):
                    dx, dy = bx - ax, by - ay
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0)))
                    if math.hypot(x - ax - t * dx, y - ay - t * dy) < margin:
                        return True
        return False
