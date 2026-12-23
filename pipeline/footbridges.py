"""Raised pedestrian footbridges declared in `overrides.json` (pure Python, shared by scene and routing).

The first and last points rest on the ground; every point between them is at one raised deck level,
so the end segments are stairs, each of two flights with a level landing between them. Coordinates are Blender XY (+X East, +Y North);
`ground(x, y)` returns terrain height.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Callable

import config

LANDING_LIFT_M = 0.3    # the stairs start on a low plinth
MID_LANDING_M = 1.9     # length of the level landing half-way up each stair
SAMPLES_PER_SEGMENT = 8


@dataclass(frozen=True)
class Footbridge:
    id: str
    name: str
    points: tuple[tuple[float, float], ...]
    width: float
    clearance: float
    roof: bool
    landing_rise: float | None = None  # height of the first stair's landing above its foot; half-way if not given

    @property
    def length(self) -> float:
        return sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))

    def vertex_fractions(self) -> list[float]:
        """Arc-length fraction of every point."""
        run, out = 0.0, [0.0]
        for a, b in zip(self.points, self.points[1:]):
            run += math.dist(a, b)
            out.append(run / self.length)
        return out

    def point_at(self, t: float) -> tuple[float, float, float, float]:
        """(x, y, unit tangent x, unit tangent y) at arc-length fraction t."""
        target = min(max(t, 0.0), 1.0) * self.length
        segments = list(zip(self.points, self.points[1:]))
        for index, (a, b) in enumerate(segments):
            span = math.dist(a, b)
            if target <= span or index == len(segments) - 1:
                f = target / span
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f,
                        (b[0] - a[0]) / span, (b[1] - a[1]) / span)
            target -= span
        raise ValueError(f"Footbridge {self.id} has no segments")

    def deck_level(self, ground: Callable[[float, float], float]) -> float:
        """Height of the raised span: `clearance` above the highest ground beneath it."""
        zs: list[float] = []
        for a, b in zip(self.points[1:-1], self.points[2:-1]):
            for i in range(SAMPLES_PER_SEGMENT + 1):
                f = i / SAMPLES_PER_SEGMENT
                zs.append(ground(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        return max(zs) + self.clearance

    def profile(self, ground: Callable[[float, float], float]) -> list[tuple[float, float]]:
        """(distance along the bridge, height) at the foot, landing edges and top of each stair."""
        level = self.deck_level(ground)
        spans = [math.dist(a, b) for a, b in zip(self.points, self.points[1:])]
        z0, z1 = (ground(*p) + LANDING_LIFT_M for p in (self.points[0], self.points[-1]))
        out: list[tuple[float, float]] = []
        for foot, span, rise in ((z0, spans[0], self.landing_rise), (z1, spans[-1], None)):
            total = level - foot
            rise = total / 2.0 if rise is None else min(rise, total * 0.8)
            run = (span - MID_LANDING_M) * rise / total
            stair = [(0.0, foot), (run, foot + rise), (run + MID_LANDING_M, foot + rise), (span, level)]
            out += stair if not out else [(self.length - d, z) for d, z in reversed(stair)]
        return out

    def deck_height(self, t: float, ground: Callable[[float, float], float]) -> float:
        """Walking surface at arc-length fraction t."""
        d = min(max(t, 0.0), 1.0) * self.length
        profile = self.profile(ground)
        for (d0, z0), (d1, z1) in zip(profile, profile[1:]):
            if d <= d1 + 1e-6:
                return z0 + (z1 - z0) * (d - d0) / max(1e-6, d1 - d0)
        return profile[-1][1]

    def vertex_sides(self, index: int, half: float) -> tuple[tuple[float, float], tuple[float, float]]:
        """(right, left) edge points `half` out from points[index], mitred where the bridge turns."""
        p = self.points[index]
        segments = list(zip(self.points, self.points[1:]))[max(index - 1, 0):index + 1]
        normals = [((b[1] - a[1]) / math.dist(a, b), (a[0] - b[0]) / math.dist(a, b)) for a, b in segments]
        (ax, ay), (bx, by) = normals[0], normals[-1]
        scale = half / (1.0 + ax * bx + ay * by)
        mx, my = (ax + bx) * scale, (ay + by) * scale
        return (p[0] + mx, p[1] + my), (p[0] - mx, p[1] - my)

    def project(self, x: float, y: float) -> tuple[float, float]:
        """(arc-length fraction, distance) of the closest point on the bridge centre line."""
        best_t, best_d, run = 0.0, float("inf"), 0.0
        for a, b in zip(self.points, self.points[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            span2 = dx * dx + dy * dy
            f = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / span2))
            d = math.hypot(x - (a[0] + f * dx), y - (a[1] + f * dy))
            if d < best_d:
                best_t, best_d = (run + f * math.sqrt(span2)) / self.length, d
            run += math.sqrt(span2)
        return best_t, best_d


def load_footbridges(overrides: dict[str, Any]) -> list[Footbridge]:
    bridges: list[Footbridge] = []
    for entry in overrides.get("footbridges") or []:
        pts: list[tuple[float, float]] = []
        for lat, lon in entry["points"]:
            x, z = config.latlon_to_local_xz(float(lat), float(lon))
            pts.append((x, -z))
        if len(pts) < 4:
            raise ValueError(f"Footbridge {entry.get('id')} needs two ground ends and a raised span")
        bridges.append(Footbridge(
            id=str(entry["id"]),
            name=str(entry.get("name") or entry["id"]),
            points=tuple(pts),
            width=float(entry.get("width", 2.4)),
            clearance=float(entry.get("clearance", 3.2)),
            roof=bool(entry.get("roof", False)),
            landing_rise=float(entry["landing_rise"]) if "landing_rise" in entry else None,
        ))
    return bridges


def gully_tree_spots(overrides: dict[str, Any]) -> list[tuple[float, float, int, tuple[float, float]]]:
    """Low canopy trees either side of each raised span, kept well clear of trusses and L-turn."""
    spots: list[tuple[float, float, int, tuple[float, float]]] = []
    for bridge in load_footbridges(overrides):
        first, last = bridge.vertex_fractions()[1], bridge.vertex_fractions()[-2]
        for side, fractions in ((-1.0, (0.14, 0.44)), (1.0, (0.26, 0.56))):
            for f in fractions:
                x, y, tx, ty = bridge.point_at(first + (last - first) * f)
                offset = side * (bridge.width / 2.0 + 6.0)
                spots.append((x - ty * offset, y + tx * offset, 1, (0.55, 0.72)))
    return spots


def woodland_tree_spots(overrides: dict[str, Any]) -> list[tuple[float, float, int, tuple[float, float]]]:
    """The footbridges run through woodland: jittered rows either side of every flight and span,
    far enough out that the steel stays visible. The caller drops spots on buildings, roads and paths."""
    spots: list[tuple[float, float, int, tuple[float, float]]] = []
    for bridge in load_footbridges(overrides):
        rng = random.Random(f"gully/{bridge.id}")
        steps = max(1, int(bridge.length / 2.3))
        for i in range(steps + 1):
            x, y, tx, ty = bridge.point_at(i / steps)
            for side in (-1.0, 1.0):
                for lane in (4.4, 7.6, 10.8, 14.0):
                    offset = side * (bridge.width / 2.0 + lane + rng.uniform(-1.3, 1.3))
                    run = rng.uniform(-1.8, 1.8)
                    px, py = x - ty * offset + tx * run, y + tx * offset + ty * run
                    if bridge.project(px, py)[1] >= bridge.width / 2.0 + 3.6:  # clear of the other legs too
                        spots.append((px, py, 1, (0.66, 0.98)))
    return spots
