"""AB-1's front grounds from the owner's Dec 2026 footage: the stream garden and footbridge east of the entrance,
every garden path and its hedges, the statues and the two walled banyans.

All lawn paths around AB-1 are laid here, so they share one look, stop at roads and at each other cleanly, and
the hedges never cross them. Runs after `ab1_garden` and `ab1_precinct` (the loader sorts by name), so it can
move their trees out of the way. Plan positions come from satellite imagery and the videos' GPS tags.
"""

from __future__ import annotations

import json
import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import ab1_scatter_layout as scatter
from gate_signage import LETTERING_PATH, _shapes
from hero_models.ab1_hero import get_ab1_plaza_ring
from hero_models.geom_helpers import add_box_vc, add_quad_vc, add_tri_vc, as_seen, srgb_hex_to_linear_rgba
from hero_models.road_mask import RoadMask, inside
from water_colours import WATER_HEX

Point = tuple[float, float]

# The lake, traced from the owner's marked map: the main pool south of the bridge, a second pool on its AB-1 side
# and the narrow neck between them that the bridge crosses.
STREAM: tuple[tuple[float, float, float], ...] = (  # x, y, half width / 1.2
    (279.2, -302.9, 0.5), (279.4, -301.9, 1.6), (280.2, -299.6, 2.75), (281.0, -296.2, 3.35), (281.4, -292.0, 3.35),
    (281.7, -288.9, 2.5), (281.9, -286.6, 1.5), (282.3, -284.2, 1.25), (283.2, -281.4, 1.45), (284.1, -278.4, 3.1),
    (284.4, -275.0, 4.1), (284.4, -271.0, 4.1), (284.6, -267.9, 2.9), (284.8, -266.4, 1.6), (284.9, -265.6, 0.5),
)
BRIDGE_ENDS: tuple[Point, Point] = ((276.2, -280.9), (287.1, -288.2))  # AB-1 end first
# Clipped bushes around the water: (x, y, radius)
BUSHES: tuple[tuple[float, float, float], ...] = (
    (274.9, -285.6, 1.25), (273.8, -289.6, 1.35), (274.9, -293.4, 1.05), (273.9, -297.6, 1.3), (275.3, -302.2, 1.0),
    (277.8, -306.4, 1.2), (282.6, -305.6, 1.1), (284.6, -312.8, 0.95), (287.2, -293.4, 0.8), (287.4, -297.4, 0.9),
    (286.3, -301.4, 1.05), (277.4, -274.6, 1.1), (278.0, -266.6, 1.0), (290.9, -270.0, 1.15), (290.6, -275.0, 0.95),
    (288.6, -264.9, 1.1),
)

# The banyan stands where the west park's paths meet
BANYANS: tuple[Point, ...] = ((199.8, -308.0), (282.5, -350.0))
BANYAN_SEAT_M = 4.4
# The great banyan in its round laterite wall, where the garden path from the drive ends (owner's mark, Dec 2026 photo)
GREAT_BANYAN: Point = (210.3, -345.7)
GREAT_BANYAN_WALL_M = 5.5
GREAT_BANYAN_WALK_M = 1.7  # red-earth walk round the wall
SEATS: tuple[tuple[float, float, float], ...] = (
    *((*p, BANYAN_SEAT_M) for p in BANYANS), (*GREAT_BANYAN, GREAT_BANYAN_WALL_M),
)

PATH_HALF_M = 0.9
# Every slab path round AB-1. Paths running into a road, the drive or a banyan seat stop at its edge.
PATHS: tuple[tuple[Point, ...], ...] = (
    # west park
    ((171.8, -323.5), (180.5, -320.0), (190.2, -316.2), (199.8, -308.0), (202.2, -298.5), (210.0, -294.5),
     (217.0, -287.5), (224.2, -283.0)),
    ((177.8, -321.0), (178.5, -295.0), (178.5, -270.0), (180.0, -256.5)),
    ((178.5, -321.0), (179.0, -334.5), (175.0, -349.5), (171.8, -354.5)),
    ((199.8, -308.0), (203.0, -324.0), (204.5, -340.5), (221.0, -345.5), (235.5, -345.5), (246.0, -346.5)),
    ((199.8, -308.0), (214.0, -306.0), (221.5, -303.0), (227.0, -297.5)),
    # east garden
    ((287.3, -288.4), (290.3, -292.6), (291.0, -300.0), (291.5, -319.5), (290.5, -340.5), (288.5, -360.8)),
    ((291.5, -319.5), (282.0, -315.5), (272.65, -312.9)),
    ((269.5, -279.0), (273.0, -279.3), (276.0, -280.8)),  # from the drive onto the bridge
    ((287.3, -288.4), (290.6, -282.0), (299.5, -278.0), (315.5, -278.0)),
    ((290.4, -321.0), (291.3, -317.0)),
    ((213.0, -329.4), (211.6, -339.0)),  # from the statue to the great banyan opposite
)
# Which of those paths have a clipped hedge along both sides
HEDGED_PATHS: tuple[int, ...] = (3, 4, 5)

DAKSHINAMURTHY: Point = (290.4, -323.5)
SHANKARACHARYA: Point = (213.2, -327.3)  # on the lawn facing the great banyan (owner's mark)
MEERA: Point = (88.0, -368.0)  # by the road corner west of the courts (owner's sketch)
WEST_WALL: tuple[Point, Point] = ((173.6, -261.5), (173.6, -238.0))
# What the campus tree scatter avoids here (frozen layout, see ab1_scatter_layout)
CLEAR_DISCS: tuple[tuple[float, float, float], ...] = (
    (*scatter.STATUES[0], 7.0), (*scatter.STATUES[1], 6.0), (*MEERA, 6.0),
    (83.9, -364.7, 3.5), (92.2, -372.8, 2.5), (84.0, -372.0, 5.0),  # the corner's signs and the view to them
    *((*p, 10.5) for p in BANYANS),
    (*scatter.BRIDGE_AT, 5.0),
)
# Cleared after the scatter: the great banyan and the statue (x0, y0, x1, y1)
LATE_CLEAR_RECTS: tuple[tuple[float, float, float, float], ...] = (
    (198.8, -357.2, 221.8, -334.2), (207.7, -334.2, 218.7, -321.8),
)
# The lawn between the entrance drive and the east wing is open in real life: only clipped bushes, no trees
OPEN_LAWN: tuple[float, float, float, float] = (262.0, -314.0, 297.0, -255.0)


class _Draw:
    def __init__(self, terrain: Any) -> None:
        self.terrain = terrain
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")

    def ground(self, x: float, y: float) -> float:
        return self.terrain.sample(x, y)

    def rgb(self, value: str):
        return srgb_hex_to_linear_rgba(value)

    def quad(self, pts, value: str) -> None:
        """Quad from absolute (x, y, z) points."""
        add_quad_vc(self.bm, self.col, *(self.bm.verts.new(p) for p in pts), self.rgb(value))

    def tri(self, pts, value: str) -> None:
        add_tri_vc(self.bm, self.col, tuple(self.bm.verts.new(p) for p in pts), self.rgb(value))

    def box(self, x, y, z0, z1, hx, hy, side: str, top: str | None = None, rot: float = 0.0) -> None:
        add_box_vc(self.bm, self.col, x, y, z0, z1, hx, hy, self.rgb(side), self.rgb(top or side), rot_rad=rot)

    def limb(self, a, b, r0: float, r1: float, value: str, sides: int = 5) -> None:
        """Tapered tube between two 3D points (arms, staffs, branches)."""
        axis = [b[i] - a[i] for i in range(3)]
        length = math.sqrt(sum(c * c for c in axis)) or 1.0
        axis = [c / length for c in axis]
        ref = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = (axis[1] * ref[2] - axis[2] * ref[1], axis[2] * ref[0] - axis[0] * ref[2], axis[0] * ref[1] - axis[1] * ref[0])
        norm = math.sqrt(sum(c * c for c in u))
        u = tuple(c / norm for c in u)
        v = (axis[1] * u[2] - axis[2] * u[1], axis[2] * u[0] - axis[0] * u[2], axis[0] * u[1] - axis[1] * u[0])
        rings = []
        for centre, radius in ((a, r0), (b, r1)):
            rings.append([tuple(centre[i] + radius * (math.cos(t) * u[i] + math.sin(t) * v[i]) for i in range(3))
                          for t in (math.tau * k / sides for k in range(sides))])
        for k in range(sides):
            j = (k + 1) % sides
            self.quad((rings[0][k], rings[0][j], rings[1][j], rings[1][k]), value)

    def drum(self, x, y, z0, z1, r0, r1, sides: int, value: str, cap: str | None = None) -> None:
        low = [(x + r0 * math.cos(math.tau * k / sides), y + r0 * math.sin(math.tau * k / sides), z0) for k in range(sides)]
        high = [(x + r1 * math.cos(math.tau * k / sides), y + r1 * math.sin(math.tau * k / sides), z1) for k in range(sides)]
        for k in range(sides):
            j = (k + 1) % sides
            self.quad((low[k], low[j], high[j], high[k]), value)
            if cap:
                self.tri((high[k], high[j], (x, y, z1)), cap)

    def blob(self, x, y, z, rx, ry, rz, value: str, top: str | None = None, sides: int = 7) -> None:
        """Squashed faceted ball (bushes, rocks, heads)."""
        levels = ((-0.75, 0.66), (-0.1, 1.0), (0.6, 0.78))
        rings = [[(x + rx * w * math.cos(math.tau * k / sides), y + ry * w * math.sin(math.tau * k / sides), z + rz * h)
                  for k in range(sides)] for h, w in levels]
        for low, high, shade in ((rings[0], rings[1], value), (rings[1], rings[2], top or value)):
            for k in range(sides):
                j = (k + 1) % sides
                self.quad((low[k], low[j], high[j], high[k]), shade)
        for k in range(sides):
            j = (k + 1) % sides
            self.tri((rings[2][k], rings[2][j], (x, y, z + rz)), top or value)

    def finish(self, name: str, material: Any) -> None:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(material)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))


def _resample(points, step: float):
    """Points every `step` metres along a polyline (extra values such as widths are interpolated)."""
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        n = max(1, math.ceil(math.dist(a[:2], b[:2]) / step))
        out.extend(tuple(a[k] + (b[k] - a[k]) * i / n for k in range(len(a))) for i in range(1, n + 1))
    return out


def _smooth(points, per_leg: int = 6):
    """Catmull-Rom curve through the points, for soft banks."""
    pts = [points[0], *points, points[-1]]
    out = []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i in range(per_leg):
            t = i / per_leg
            out.append(tuple(
                0.5 * (2 * p1[k] + (p2[k] - p0[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t * t * t)
                for k in range(len(p1))))
    out.append(points[-1])
    return out


def _normal(line, i: int) -> Point:
    """Unit left normal of a polyline at vertex i."""
    a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1.0
    return (-dy / length, dx / length)


def _segment_distance(x: float, y: float, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def _stream(d: _Draw, water: _Draw) -> None:
    line = _smooth([(x, y, w * 1.2) for x, y, w in STREAM], 5)
    banks: list[list[Point]] = [[], []]
    # water: strips across, deeper in the middle, draped so the lawn never shows through
    across = (-1.0, -0.72, -0.4, 0.0, 0.4, 0.72, 1.0)
    shades = tuple(WATER_HEX[k] for k in ("shallow", "stream", "pond", "pond", "stream", "shallow"))  # soft blue, lighter at the edges
    rows = []
    for i, (x, y, w) in enumerate(line):
        nx, ny = _normal(line, i)
        rows.append([(x + nx * w * f, y + ny * w * f) for f in across])
        banks[0].append((x + nx * w, y + ny * w))
        banks[1].append((x - nx * w, y - ny * w))
    for near, far in zip(rows, rows[1:]):
        for k, shade in enumerate(shades):
            water.quad([(p[0], p[1], water.ground(*p) + 0.24) for p in (near[k], far[k], far[k + 1], near[k + 1])], as_seen(shade))

    # one continuous rim of laid stone along each bank
    for side, bank in ((1.0, banks[0]), (-1.0, banks[1])):
        rail = _resample(bank, 1.0)
        sections = []
        for i, (x, y) in enumerate(rail):
            nx, ny = _normal(rail, i)
            section = []
            for out, lift in ((-0.05, 0.16), (0.12, 0.46), (0.48, 0.42), (0.66, 0.08)):
                px, py = x + nx * side * out, y + ny * side * out
                section.append((px, py, d.ground(px, py) + lift))
            sections.append(section)
        for i, (a, b) in enumerate(zip(sections, sections[1:])):
            tone = "#B9A88F" if i % 2 else "#A6957C"
            for k in range(3):
                quad = (a[k], b[k], b[k + 1], a[k + 1])
                d.quad(quad if side > 0 else quad[::-1], tone if k == 1 else "#94836C")
    for x, y, r in (
        (277.6, -300.6, 0.8), (276.6, -295.4, 0.75), (277.4, -290.2, 0.8), (285.7, -290.4, 0.8), (284.4, -300.0, 0.8),
        (279.9, -286.9, 0.75), (284.0, -286.4, 0.7), (281.2, -282.0, 0.7), (285.6, -281.0, 0.75), (279.6, -273.0, 0.8),
        (289.4, -272.4, 0.8), (281.6, -267.4, 0.75),
    ):
        d.blob(x, y, d.ground(x, y) + 0.35, r, r * 0.8, r * 0.7, "#8E7F6B", "#AD9D86")

    # lily pads with a few lotus flowers on the wider pools
    rng = random.Random(1922)
    for k, (x, y) in enumerate(((280.4, -293.0), (282.6, -291.6), (279.8, -290.8), (281.4, -298.6), (282.8, -297.0),
                                (279.6, -299.4), (283.0, -274.0), (286.0, -271.6), (283.6, -269.4))):
        r, z, turn = rng.uniform(0.34, 0.48), water.ground(x, y) + 0.27, rng.uniform(0, math.tau)
        rim = [(x + r * math.cos(turn + math.tau * i / 8), y + r * math.sin(turn + math.tau * i / 8), z) for i in range(8)]
        for i in range(6):
            d.tri(((x, y, z), rim[i], rim[i + 1]), "#6DA548")
        if k % 3 == 0:
            d.blob(x, y, z + 0.14, 0.17, 0.17, 0.14, "#F2A7C3", "#FBD3E2", sides=6)


def _bridge(d: _Draw) -> None:
    """White arched footbridge across the neck of the lake, walking towards the AB-1 porch."""
    (ax, ay), (bx, by) = BRIDGE_ENDS
    span = math.dist((ax, ay), (bx, by))
    ux, uy = (bx - ax) / span, (by - ay) / span
    za, zb = d.ground(ax, ay) + 0.33, d.ground(bx, by) + 0.33
    half_w, rise = 1.25, 1.35

    def point(t: float, side: float, lift: float) -> tuple[float, float, float]:
        along = t * span
        return (ax + ux * along - uy * side, ay + uy * along + ux * side,
                za + (zb - za) * t + rise * math.sin(math.pi * t) + lift)

    steps = 12
    for i in range(steps):
        a, b = i / steps, (i + 1) / steps
        d.quad((point(a, -half_w, 0.0), point(b, -half_w, 0.0), point(b, half_w, 0.0), point(a, half_w, 0.0)), "#C9AE98")
        d.quad((point(a, half_w, -0.4), point(b, half_w, -0.4), point(b, -half_w, -0.4), point(a, -half_w, -0.4)), "#D9D5CA")
        for side in (-half_w, half_w):
            face = (point(a, side, -0.4), point(b, side, -0.4), point(b, side, 0.1), point(a, side, 0.1))
            d.quad(face if side < 0 else face[::-1], "#F3F1EA")
            d.limb(point(a, side, 0.95), point(b, side, 0.95), 0.1, 0.1, "#FAF8F3", sides=4)
    for i in range(0, steps + 1, 2):
        for side in (-half_w, half_w):
            d.limb(point(i / steps, side, -0.3), point(i / steps, side, 0.95), 0.09, 0.09, "#FAF8F3", sides=4)


class _Ground:
    """What a path or hedge must not cover."""

    def __init__(self, roads: RoadMask) -> None:
        self.roads = roads
        self.plaza = get_ab1_plaza_ring()
        self.water = _resample([(x, y, w * 1.2) for x, y, w in STREAM], 1.0)

    def paved(self, x: float, y: float, margin: float) -> bool:
        return (self.roads.near(x, y, margin) or inside(x, y, self.plaza)
                or any(_segment_distance(x, y, a, b) < margin for a, b in zip(self.plaza, self.plaza[1:] + self.plaza[:1])))

    def seat(self, x: float, y: float, radius: float) -> bool:
        """Within `radius` of a banyan's wall."""
        return any(math.hypot(x - bx, y - by) < wall + radius for bx, by, wall in SEATS)

    def wet(self, x: float, y: float) -> bool:
        return any(math.hypot(x - px, y - py) < w + 0.5 for px, py, w in self.water)


def _paths(d: _Draw, ground: _Ground) -> None:
    """Grey stone slabs in one shade, so crossings and junctions join without a seam."""
    for points in PATHS:
        line = _resample(points, 0.8)
        for i, (a, b) in enumerate(zip(line, line[1:])):
            na, nb = _normal(line, i), _normal(line, i + 1)
            corners = [(a[0] - na[0] * PATH_HALF_M, a[1] - na[1] * PATH_HALF_M),
                       (b[0] - nb[0] * PATH_HALF_M, b[1] - nb[1] * PATH_HALF_M),
                       (b[0] + nb[0] * PATH_HALF_M, b[1] + nb[1] * PATH_HALF_M),
                       (a[0] + na[0] * PATH_HALF_M, a[1] + na[1] * PATH_HALF_M)]
            mid = (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]))
            if ground.seat(*mid, 0.0) or ground.wet(*mid) or any(ground.paved(x, y, 0.15) for x, y in corners):
                continue
            d.quad([(x, y, d.ground(x, y) + 0.31) for x, y in corners], "#BCB7AC")


def _hedges(d: _Draw, ground: _Ground) -> None:
    """One continuous clipped hedge profile, broken only where a path, road, seat or statue needs the gap."""
    profile = ((-0.34, -0.15), (-0.34, 0.5), (-0.2, 0.68), (0.2, 0.68), (0.34, 0.5), (0.34, -0.15))
    shades = ("#5E9433", "#73AC3D", "#8CC44A", "#73AC3D", "#5E9433")
    statues = (DAKSHINAMURTHY, SHANKARACHARYA, MEERA)

    def blocked(x: float, y: float, own: int) -> bool:
        if ground.paved(x, y, 0.7) or ground.wet(x, y) or ground.seat(x, y, 1.0) or math.dist((x, y), GREAT_BANYAN) < GREAT_BANYAN_WALL_M + GREAT_BANYAN_WALK_M + 0.4:
            return True
        if any(math.hypot(x - sx, y - sy) < 3.2 for sx, sy in statues):
            return True
        return any(_segment_distance(x, y, a, b) < PATH_HALF_M + 0.45
                   for k, path in enumerate(PATHS) if k != own for a, b in zip(path, path[1:]))

    for index in HEDGED_PATHS:
        line = _resample(PATHS[index], 1.5)
        for sign in (-1.0, 1.0):
            rail = []
            for i, p in enumerate(line):
                nx, ny = _normal(line, i)
                rail.append((p[0] + nx * (PATH_HALF_M + 0.55) * sign, p[1] + ny * (PATH_HALF_M + 0.55) * sign))
            runs: list[list[int]] = [[]]
            for i, (x, y) in enumerate(rail):
                if blocked(x, y, index):
                    runs.append([])
                else:
                    runs[-1].append(i)
            for run in (r for r in runs if len(r) > 1):
                sections = []
                for i in run:
                    nx, ny = _normal(rail, i)
                    x, y = rail[i]
                    z = d.ground(x, y)
                    sections.append([(x + nx * off, y + ny * off, z + lift) for off, lift in profile])
                for a, b in zip(sections, sections[1:]):
                    for k, shade in enumerate(shades):
                        d.quad((a[k], a[k + 1], b[k + 1], b[k]), shade)
                for end, flip in ((sections[0], False), (sections[-1], True)):
                    cap = end[::-1] if flip else end
                    for k in range(1, len(cap) - 1):
                        d.tri((cap[0], cap[k + 1], cap[k]), "#659C36")


def _plinth(d: _Draw, x: float, y: float, half: float, height: float, stone: str, cap: str) -> float:
    g = d.ground(x, y)
    d.box(x, y, g - 0.6, g + 0.3, half + 0.55, half + 0.55, stone, cap)
    d.box(x, y, g + 0.3, g + height, half, half, stone, cap)
    d.box(x, y, g + height - 0.16, g + height + 0.06, half + 0.14, half + 0.14, cap, cap)
    return g + height + 0.06


def _seated(d: _Draw, x: float, y: float, z: float, tone: str, shine: str, facing: float, *,
            crown: bool = False, arms: int = 2) -> None:
    """A cross-legged figure facing `facing` (radians); about 2.2 m from seat to head."""
    fx, fy = math.cos(facing), math.sin(facing)
    sx, sy = -fy, fx  # the figure's left

    def at(forward: float, left: float, up: float) -> tuple[float, float, float]:
        return (x + fx * forward + sx * left, y + fy * forward + sy * left, z + up)

    for side in (-1.0, 1.0):  # folded legs
        d.limb(at(-0.05, side * 0.2, 0.24), at(0.42, side * 0.82, 0.2), 0.26, 0.2, tone, sides=6)
        d.limb(at(0.42, side * 0.82, 0.2), at(0.62, -side * 0.15, 0.16), 0.18, 0.12, tone, sides=6)
    d.drum(x, y, z, z + 0.42, 0.55, 0.42, 8, tone, shine)
    d.limb(at(0.0, 0.0, 0.3), at(-0.02, 0.0, 1.28), 0.33, 0.44, tone, sides=8)
    d.limb(at(-0.02, 0.0, 1.28), at(0.0, 0.0, 1.5), 0.44, 0.14, shine, sides=8)
    d.blob(*at(0.02, 0.0, 1.78), 0.25, 0.25, 0.3, tone, shine)
    for side in (-1.0, 1.0):
        shoulder, elbow = at(0.0, side * 0.43, 1.3), at(0.12, side * 0.62, 0.78)
        hand = at(0.45, side * 0.3, 0.95 if side > 0 else 0.55)
        d.limb(shoulder, elbow, 0.13, 0.1, tone)
        d.limb(elbow, hand, 0.1, 0.07, tone)
        if arms == 4:  # the raised rear pair
            high = at(-0.12, side * 0.78, 1.12)
            d.limb(shoulder, high, 0.11, 0.08, tone)
            d.limb(high, at(-0.05, side * 0.84, 1.68), 0.08, 0.06, tone)
            d.blob(*at(-0.05, side * 0.84, 1.8), 0.13, 0.13, 0.14, shine, sides=5)
    if crown:
        d.limb(at(0.0, 0.0, 2.02), at(0.0, 0.0, 2.55), 0.22, 0.08, shine, sides=8)
        d.blob(*at(0.0, 0.0, 2.62), 0.1, 0.1, 0.13, shine, sides=5)


def _statues(d: _Draw) -> None:
    south = -math.pi / 2.0
    top = _plinth(d, *DAKSHINAMURTHY, 0.95, 1.55, "#8B7D6D", "#A59684")
    _seated(d, *DAKSHINAMURTHY, top, "#7A6448", "#A2875F", south, crown=True, arms=4)

    _shankaracharya(d)
    _meera(d)


def _shankaracharya(d: _Draw) -> None:
    """Black Adi Shankaracharya (owner's photo): cloth over the head, right hand raised at the chest, the staff
    leaning from the lap over the right shoulder, on a dark granite plinth among clipped yellow-green bushes."""
    x, y = SHANKARACHARYA
    facing = math.atan2(GREAT_BANYAN[1] - y, GREAT_BANYAN[0] - x)
    fx, fy = math.cos(facing), math.sin(facing)
    sx, sy = -fy, fx  # the figure's left
    top = _plinth(d, x, y, 0.95, 1.4, "#4B4949", "#5F5C5B")
    tone, shine = "#2B2C2F", "#46484D"

    def at(forward: float, left: float, up: float) -> tuple[float, float, float]:
        return (x + fx * forward + sx * left, y + fy * forward + sy * left, top + up)

    d.drum(x, y, top, top + 0.4, 0.62, 0.46, 10, tone, shine)
    for side in (-1.0, 1.0):  # folded legs, knees wide
        d.limb(at(-0.05, side * 0.22, 0.26), at(0.4, side * 0.86, 0.21), 0.27, 0.21, tone, sides=8)
        d.blob(*at(0.42, side * 0.86, 0.21), 0.23, 0.23, 0.2, tone, shine, sides=8)
        d.limb(at(0.42, side * 0.84, 0.2), at(0.64, -side * 0.16, 0.16), 0.19, 0.12, shine, sides=8)
    d.limb(at(0.0, 0.0, 0.3), at(-0.02, 0.0, 0.85), 0.33, 0.34, tone, sides=10)  # waist, chest, shoulders
    d.limb(at(-0.02, 0.0, 0.85), at(-0.02, 0.0, 1.28), 0.34, 0.45, tone, sides=10)
    d.limb(at(-0.02, 0.0, 1.28), at(0.0, 0.0, 1.5), 0.45, 0.13, shine, sides=10)
    d.limb(at(0.0, 0.0, 1.42), at(0.02, 0.0, 1.64), 0.13, 0.12, tone, sides=8)
    d.blob(*at(0.06, 0.0, 1.82), 0.23, 0.23, 0.29, tone, shine, sides=9)  # face
    d.blob(*at(-0.08, 0.0, 1.88), 0.32, 0.34, 0.38, tone, tone, sides=10)  # cloth over the head and shoulders
    for side in (-1.0, 1.0):
        d.limb(at(-0.08, side * 0.25, 1.92), at(-0.14, side * 0.43, 1.2), 0.12, 0.2, tone, sides=7)
        d.limb(at(0.36, side * 0.2, 1.24), at(0.42, 0.0, 0.82), 0.025, 0.025, "#6B6D72", sides=4)  # rosary
    d.limb(at(-0.2, 0.0, 1.95), at(-0.24, 0.0, 0.5), 0.26, 0.42, tone, sides=8)
    # right arm bent up to the chest, left hand resting on the knee
    d.limb(at(0.0, -0.45, 1.27), at(0.1, -0.64, 0.8), 0.14, 0.11, tone, sides=7)
    d.limb(at(0.1, -0.64, 0.8), at(0.46, -0.26, 1.08), 0.11, 0.07, shine, sides=7)
    d.blob(*at(0.48, -0.24, 1.17), 0.08, 0.08, 0.13, shine, sides=6)
    d.limb(at(0.0, 0.45, 1.27), at(0.1, 0.66, 0.8), 0.14, 0.11, tone, sides=7)
    d.limb(at(0.1, 0.66, 0.8), at(0.5, 0.62, 0.46), 0.11, 0.07, shine, sides=7)
    d.blob(*at(0.54, 0.62, 0.44), 0.1, 0.1, 0.07, shine, sides=6)
    # staff with its knot of cloth near the tip
    d.limb(at(0.66, 0.22, 0.1), at(0.12, -0.74, 2.05), 0.035, 0.03, shine, sides=5)
    d.limb(at(0.2, -0.6, 1.76), at(0.12, -0.86, 1.6), 0.09, 0.03, shine, sides=5)

    # bushes: two arms open towards the visitor, taller yellow ones behind
    for forward, left, rx, rz, side_tone, top_tone in (
        (1.9, 1.75, 1.05, 0.62, "#7FA636", "#A9C94C"), (3.0, 2.6, 1.15, 0.6, "#76A034", "#A0C348"),
        (1.9, -1.75, 1.05, 0.62, "#7FA636", "#A9C94C"), (3.0, -2.6, 1.15, 0.6, "#76A034", "#A0C348"),
        (0.2, 2.35, 1.05, 0.6, "#95AE36", "#C6D04A"), (0.2, -2.35, 1.05, 0.6, "#95AE36", "#C6D04A"),
        (-1.6, 1.7, 1.15, 0.72, "#A3B437", "#D2D650"), (-1.6, -1.7, 1.15, 0.72, "#A3B437", "#D2D650"),
        (-2.3, 0.0, 1.2, 0.85, "#5C8A34", "#83AF46"),
    ):
        px, py, _ = at(forward, left, 0.0)
        d.blob(px, py, d.ground(px, py) + rz * 0.72, rx, rx * 0.92, rz, side_tone, top_tone, sides=8)


def _great_banyan(d: _Draw) -> None:
    """The huge banyan (owner's photo): one broad trunk of fused stems on a grass mound inside a round laterite
    wall, heavy limbs springing low, hanging roots and a wide dense crown."""
    x, y = GREAT_BANYAN
    g = d.ground(x, y)
    rng = random.Random(1545)
    wall, segments = GREAT_BANYAN_WALL_M, 28

    def ring(radius: float, lift: float) -> list[tuple[float, float, float]]:
        points = ((x + radius * math.cos(math.tau * i / segments), y + radius * math.sin(math.tau * i / segments))
                  for i in range(segments))
        return [(px, py, d.ground(px, py) + lift) for px, py in points]

    walk_in, walk_out = ring(wall - 0.1, 0.27), ring(wall + GREAT_BANYAN_WALK_M, 0.27)
    mound_out, mound_in = ring(wall - 0.2, 0.66), ring(2.4, 1.0)
    for i in range(segments):
        j = (i + 1) % segments
        d.quad((walk_in[i], walk_out[i], walk_out[j], walk_in[j]), "#B98A70" if i % 2 else "#B08168")
        d.quad((mound_in[i], mound_out[i], mound_out[j], mound_in[j]), "#7DB03C")
        d.tri(((x, y, g + 1.1), mound_in[i], mound_in[j]), "#8A9A4E")
        am = math.tau * (i + 0.5) / segments
        px, py = x + wall * math.cos(am), y + wall * math.sin(am)
        low = d.ground(px, py)
        half = math.pi * wall / segments + 0.05
        for course in range(3):  # rough courses of stone
            tone = ("#8E6A55", "#A07A62", "#96715A")[(i + course * 2) % 3]
            z0 = low - 0.6 if course == 0 else low + 0.1 + course * 0.23
            d.box(px, py, z0, low + 0.33 + course * 0.23, 0.3 + 0.02 * ((i + course) % 2), half, tone, rot=am)
        d.box(px, py, low + 0.79, low + 0.9, 0.38, half, "#B79A82", "#C4AA92", rot=am)

    bark, pale = "#8A7862", "#9C8A72"
    base = g + 0.9
    d.limb((x, y, base - 0.5), (x, y, base + 3.6), 1.15, 0.85, bark, sides=10)
    for i in range(12):  # fused stems flaring into roots
        a = math.tau * i / 12 + rng.uniform(-0.12, 0.12)
        foot, neck = rng.uniform(1.35, 1.75), rng.uniform(0.7, 0.9)
        d.limb((x + foot * math.cos(a), y + foot * math.sin(a), base - 0.3),
               (x + neck * math.cos(a + 0.2), y + neck * math.sin(a + 0.2), base + 1.4), 0.4, 0.34, pale if i % 3 else bark)
        d.limb((x + neck * math.cos(a + 0.2), y + neck * math.sin(a + 0.2), base + 1.4),
               (x + 0.6 * math.cos(a + 0.4), y + 0.6 * math.sin(a + 0.4), base + 4.0), 0.34, 0.24, pale if i % 3 else bark)
    for i in range(9):  # limbs, each forking once
        a = math.tau * i / 9 + rng.uniform(-0.15, 0.15)
        reach, height = rng.uniform(4.6, 5.6), rng.uniform(6.0, 7.4)
        elbow = (x + reach * math.cos(a), y + reach * math.sin(a), base + height)
        d.limb((x + 0.6 * math.cos(a), y + 0.6 * math.sin(a), base + rng.uniform(2.0, 3.4)), elbow, 0.42, 0.22, bark, sides=6)
        for turn in (-0.32, 0.3):
            d.limb(elbow, (x + (reach + 2.6) * math.cos(a + turn), y + (reach + 2.6) * math.sin(a + turn), base + height + 1.6),
                   0.2, 0.08, bark)
    for _ in range(22):  # hanging roots
        a, radius = rng.uniform(0, math.tau), rng.uniform(1.8, 7.4)
        px, py = x + radius * math.cos(a), y + radius * math.sin(a)
        d.limb((px, py, base + 7.6), (px, py, base + rng.uniform(1.0, 3.8)), 0.05, 0.03, "#8E7B64", sides=3)

    greens = (("#4A7A34", "#699A44"), ("#42702F", "#5F903E"), ("#53843A", "#75A64C"))
    clumps = [(0.0, 0.0, 12.6, 3.6, 2.5)]
    clumps += [(4.4, math.tau * i / 8 + 0.3, 11.4 + 0.5 * (i % 2), 2.9, 2.1) for i in range(8)]
    clumps += [(7.6, math.tau * i / 14, 9.7 + 0.7 * (i % 2), 2.25, 1.6) for i in range(14)]
    clumps += [(9.3, math.tau * (i + 0.5) / 16, 8.6 + 0.6 * (i % 3), 1.6, 1.15) for i in range(16)]
    clumps += [(rng.uniform(1.0, 8.6), rng.uniform(0, math.tau), 0.0, rng.uniform(1.2, 1.8), 1.15) for _ in range(34)]
    for i, (radius, a, height, size, thick) in enumerate(clumps):
        height = height or 14.0 - 0.045 * radius * radius  # small clumps sit on the dome
        d.blob(x + radius * math.cos(a), y + radius * math.sin(a), g + height, size, size, thick, *greens[i % 3], sides=8)


def _meera(d: _Draw) -> None:
    """The road-corner Meera opposite the girls' hostel turning (campus tour video, 4:07): she faces the
    junction from a red plinth with her tanpura upright, a boulder to one side and the signs to the other."""
    x, y = MEERA
    facing = math.radians(225.0)  # south-west, at the junction
    fx, fy = math.cos(facing), math.sin(facing)
    sx, sy = -fy, fx  # the figure's left

    def at(forward: float, left: float, up: float = 0.0) -> tuple[float, float, float]:
        return (x + fx * forward + sx * left, y + fy * forward + sy * left, up)

    top = _plinth(d, x, y, 0.8, 0.95, "#A4553A", "#C0714C")
    _seated(d, x, y, top, "#EE9455", "#F8B274", facing)
    d.limb(at(-0.14, 0.0, top + 1.25), at(-0.06, 0.0, top + 2.12), 0.42, 0.14, "#EE9455", sides=8)  # veil
    d.blob(*at(0.45, -0.4, top + 0.45), 0.28, 0.28, 0.34, "#C4632F", "#E08348")  # tanpura gourd
    d.limb(at(0.45, -0.4, top + 0.6), at(0.2, -0.5, top + 2.6), 0.07, 0.045, "#C4632F", sides=5)

    bx, by, _ = at(-0.6, 3.2)
    d.blob(bx, by, d.ground(bx, by) + 0.75, 1.25, 1.0, 1.0, "#76695D", "#8D8073")
    _corner_signs(d, at)


def _corner_signs(d: _Draw, at) -> None:
    """Blue "Mythreyi Bhavanam" name board and the 30 km/h roundel, both facing the junction."""
    facing = math.radians(225.0)
    fx, fy = math.cos(facing), math.sin(facing)
    rx, ry = -fy, fx  # to the reader's right

    # hostel board on two posts, to the statue's right as the figure sees it (reader's left)
    cx, cy, _ = at(0.6, -5.2)
    g = d.ground(cx, cy)
    for side in (-1.3, 1.3):
        d.box(cx + rx * side, cy + ry * side, g - 0.3, g + 2.5, 0.06, 0.06, "#C9CCCF", rot=facing)

    def face(a0, a1, z0, z1, value, proud):
        pts = [(cx + rx * a + fx * proud, cy + ry * a + fy * proud, z) for a, z in ((a0, z0), (a1, z0), (a1, z1), (a0, z1))]
        d.quad(pts, value)

    face(-1.6, 1.6, g + 1.5, g + 2.6, "#1F4FA8", 0.09)
    face(1.6, -1.6, g + 1.5, g + 2.6, "#C9CCCF", -0.09)
    for key, z, height in (("mt_name", g + 2.14, 0.24), ("mt_sub", g + 1.72, 0.2)):
        _board_text(d, key, cx + fx * 0.11, cy + fy * 0.11, rx, ry, z, height, 2.9)

    # speed limit roundel on the other side
    px, py, _ = at(0.4, 6.4)
    g = d.ground(px, py)
    d.box(px, py, g - 0.3, g + 2.2, 0.05, 0.05, "#C9CCCF")
    for radius, value, proud in ((0.55, "#C0392B", 0.08), (0.42, "#F4F3EE", 0.1)):
        ring = [(px + rx * radius * math.cos(math.tau * k / 10) + fx * proud,
                 py + ry * radius * math.cos(math.tau * k / 10) + fy * proud,
                 g + 2.6 + radius * math.sin(math.tau * k / 10)) for k in range(10)]
        for k in range(10):
            d.tri(((px + fx * proud, py + fy * proud, g + 2.6), ring[k], ring[(k + 1) % 10]), value)
    _board_text(d, "speed30", px + fx * 0.12, py + fy * 0.12, rx, ry, g + 2.42, 0.36, 0.6, "#1E2023")


def _board_text(d: _Draw, key: str, cx: float, cy: float, rx: float, ry: float, z: float,
                height: float, max_width: float, ink: str = "#F4F3EE") -> None:
    """Traced lettering (make_gate_lettering.ps1) centred on a sign face; (rx, ry) is the reading direction."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs = [p[0] for loop in loops for p in loop]
    ys = [p[1] for loop in loops for p in loop]
    scale = min(height / (max(ys) - min(ys)), max_width / (max(xs) - min(xs)))
    mid, low = (max(xs) + min(xs)) / 2.0, min(ys)
    for shape in _shapes([[(p[0], p[1]) for p in loop] for loop in loops]):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((px, py, 0.0)) for px, py in loop] for loop in shape]):
            a, b, c = (points[i] for i in tri)
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
                b, c = c, b  # face the reader
            d.tri([(cx + rx * (p[0] - mid) * scale, cy + ry * (p[0] - mid) * scale, z + (p[1] - low) * scale)
                   for p in (a, b, c)], ink)


def _banyan(d: _Draw, x: float, y: float, rng: random.Random) -> None:
    g = d.ground(x, y)
    segments = 18
    for i in range(segments):  # round stone seat, each block following the ground under it so none sinks
        am = math.tau * (i + 0.5) / segments
        px, py = x + BANYAN_SEAT_M * math.cos(am), y + BANYAN_SEAT_M * math.sin(am)
        low = d.ground(px, py)
        d.box(px, py, low - 0.6, low + 0.72, 0.36, math.pi * BANYAN_SEAT_M / segments + 0.04,
              "#A39481" if i % 2 else "#B1A28E", "#CDC2B0", rot=am)
    for _ in range(6):  # braided trunk
        a, r = rng.uniform(0, math.tau), rng.uniform(0.15, 0.75)
        d.limb((x + r * math.cos(a), y + r * math.sin(a), g - 0.4),
               (x + r * 0.35 * math.cos(a + 0.9), y + r * 0.35 * math.sin(a + 0.9), g + 3.6), 0.42, 0.24, "#7C6A55")
    for i in range(5):  # spreading limbs
        a = math.tau * i / 5 + rng.uniform(-0.3, 0.3)
        d.limb((x, y, g + 3.0), (x + 3.4 * math.cos(a), y + 3.4 * math.sin(a), g + 5.6), 0.26, 0.1, "#7C6A55")
    for _ in range(9):  # hanging aerial roots
        a, r = rng.uniform(0, math.tau), rng.uniform(1.2, 2.8)
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        d.limb((px, py, g + 5.0), (px, py, g + rng.uniform(0.1, 1.6)), 0.05, 0.03, "#8E7B64", sides=4)


def _west_wall(d: _Draw) -> None:
    """Salmon plinth wall below the mural."""
    (x0, y0), (_, y1) = WEST_WALL
    for i in range(6):
        a, b = y0 + (y1 - y0) * i / 6, y0 + (y1 - y0) * (i + 1) / 6
        g = d.ground(x0, 0.5 * (a + b))
        d.box(x0, 0.5 * (a + b), g - 0.5, g + 1.0, 0.22, 0.5 * (b - a), "#D9936C")
        d.box(x0, 0.5 * (a + b), g + 1.0, g + 1.12, 0.28, 0.5 * (b - a), "#EFEBE0")


def _blocked_tree(x: float, y: float, water) -> bool:
    x0, y0, x1, y1 = OPEN_LAWN
    if x0 < x < x1 and y0 < y < y1:
        return True
    if any(math.hypot(x - cx, y - cy) < r for cx, cy, r in CLEAR_DISCS):
        return True
    if any(_segment_distance(x, y, a, b) < PATH_HALF_M + 1.4 for path in scatter.PATHS for a, b in zip(path, path[1:])):
        return True
    return any(math.hypot(x - px, y - py) < w + 2.6 for px, py, w in water)


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    material = context["mat_hero_accents"]
    ground = _Ground(RoadMask(context["config"]))
    rng = random.Random(1922)

    # keep existing and scattered trees off the water, paths, statues and banyan seats
    water_line = _resample(scatter.STREAM, 1.5)
    context["hand_tree_spots"][:] = [s for s in context["hand_tree_spots"] if not _blocked_tree(s[0], s[1], water_line)]
    discs = (*((x, y, w + 2.2) for x, y, w in water_line), *CLEAR_DISCS,
             *((x, y, 1.6) for path in scatter.PATHS for x, y in _resample(path, 2.5)))
    context["tree_clear_rects"].extend(LATE_CLEAR_RECTS)
    x0, y0, x1, y1 = OPEN_LAWN
    context["solid_colliders"].append((OPEN_LAWN, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]))
    for cx, cy, r in discs:
        ring = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
        context["solid_colliders"].append(((cx - r, cy - r, cx + r, cy + r), [ring]))

    flat = _Draw(terrain)
    pool = _Draw(terrain)
    _stream(flat, pool)
    _paths(flat, ground)
    flat.finish("GROUND_Ab1WaterGarden", material)
    water_material = material.copy()
    water_material.name = "MAT_Ab1Water"
    pool.finish("WATER_Ab1Stream", water_material)

    props = _Draw(terrain)
    _bridge(props)
    for x, y, r in BUSHES:
        g = props.ground(x, y)
        props.blob(x, y, g + r * 0.72, r, r, r * 0.85, "#63A236", "#86C345")
    _hedges(props, ground)
    _statues(props)
    for x, y in BANYANS:
        _banyan(props, x, y, rng)
    _great_banyan(props)
    _west_wall(props)
    props.finish("STATIC_HeroAccents_Ab1Grounds", material)

    # the banyans' wide crowns are instanced trees, so they cost the model nothing
    context["hand_tree_spots"].extend(
        (x + dx, y + dy, 1, (1.9, 2.1), shade)
        for x, y in BANYANS
        for dx, dy, shade in ((0.0, 0.0, 1), (1.8, 1.0, 0))
    )
