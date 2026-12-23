"""The ground between the School of Business, the MBA canteen and the Pandal (owner's photos and videos, Dec 2026).

A paver plaza with low white walls and lantern posts runs from the canteen road to the Pandal's verandah side;
round picnic tables and parked cars sit under the trees north of it, the canteen has an asphalt forecourt, and a
paved court at the Pandal's south end continues as a kerbed walkway down to the road by the sports ground, with red
zigzag bands across it. In front of the School of Business are thick clipped hedges along the drive and a large
island mounded with purple flowers with a round topiary bush behind it. A belt of trees over bare earth, edged with
stone benches, separates its east wall from the canteen road. The trees replace the bare lawn the map had here.
Local frame: `campus_frame.south_to_xy` (u east, v north).
"""

from __future__ import annotations

import json
import math
import random
from typing import Any

import bmesh

from campus_frame import south_to_xy
from hero_models import asb_hero
from hero_models.facade_kit import Kit, Rect
from hero_models.geom_helpers import srgb_hex_to_linear_rgba

from .yagnavalkya_courts import _make_vcol_material

ASPHALT, GRAVEL, PAVER, PAVER_RED, PAVER_DARK = "#9EA4AB", "#ABA294", "#CBC7BF", "#D9B0A3", "#B0ADA6"
WHITE, SALMON, BRONZE, LANTERN, DARK = "#F1EDE3", "#D9A184", "#6E5A33", "#F7F1DD", "#33363B"
KERB_BLACK, LAWN, HEDGE, PURPLE, PURPLE_DARK, LEAF = "#3A3C40", "#5FA548", "#6F9C45", "#A4578F", "#7E3F72", "#6B9B4A"
PINK, EARTH, STONE, BIN = "#EBC9B8", "#BFA48C", "#C3B6A4", "#2F7F4C"
BELT: Rect = (-22.4, -11.9, -22.5, 29.0)  # trees between the School of Business and the canteen road
HEDGE_SIDE, HEDGE_TOP, TOPIARY, SHRUB = "#6A9A4C", "#8CB357", "#A3C264", "#5E8C3E"
# The School of Business front garden, between the drive along the building and the south road
FLOWERS_UV = (-49.0, -37.8, 7.2, 4.3)  # centre u, v and radii of the flower island
CAR_COLOURS = ("#EDEDEB", "#B9BEC4", "#E9E9E6", "#8E959D")

# Walkway from the Pandal's south court to the road, traced from the owner's sketch on the map
WALK_U0, WALK_U1 = 22.9, 36.0
WALK_V_ROAD = -90.3
COURT_V = -56.5
EAST_PAVING = ((36.0, COURT_V), (56.5, -54.0), (58.6, -51.5), (58.6, -49.8), (36.0, -49.8))
PAVING_LIFT_M = 0.285  # just above the road kerb, so the walkway opens onto the road

PLAZA: Rect = (-6.2, 23.0, -31.5, -16.5)
AXIS_V = -24.0
LAMP_US, LAMP_VS = (3.0, 13.5), (-27.0, -21.0)
TREE_RING_UV: Rect = (-84.0, 66.0, -68.0, 46.0)
# No scattered trees inside these (building footprints and the open paved areas)
NO_TREE_UV: tuple[Rect, ...] = (
    (-69.0, -21.0, -28.5, 31.5),   # School of Business
    (-35.5, -21.0, -38.0, -24.0),  # its porch
    (-7.0, 18.0, -8.5, 33.0),      # canteen, annex and forecourt
    (21.0, 61.0, -53.0, 48.0),     # Pandal
    (-8.0, 23.0, -31.0, -17.0),    # plaza paving
    (-7.0, 21.5, -12.8, -7.0),     # parked cars
    (4.0, 36.0, -57.5, -45.0),     # south court
    (WALK_U0 - 1.0, WALK_U1 + 1.0, -92.0, COURT_V),  # walkway to the road
    (36.0, 60.0, -57.5, -44.0),    # paving round the Pandal's south-east corner
    (-58.0, -41.0, -43.5, -31.5),  # flower island
)
# Where to scatter trees, then how far apart
TREE_FILL_UV: tuple[tuple[Rect, float], ...] = (
    ((-6.0, 22.0, -45.0, -31.8), 5.4),    # behind the plaza's south wall
    ((-80.0, -8.0, -62.0, -46.5), 7.6),   # south of the drive
    ((-24.0, 22.0, -68.0, -58.5), 7.2),   # beyond the south court
    ((39.0, 64.0, -76.0, -58.0), 6.5),    # east of the walkway
    ((-66.0, -24.0, 33.0, 45.0), 8.5),    # north of the School of Business
    ((-4.0, 19.0, 34.0, 45.0), 6.5),      # behind the canteen
    ((-83.0, -70.0, -20.0, 40.0), 9.0),   # along the west road
)
MAX_SCATTERED = 70


class _Yard:
    def __init__(self, bm: bmesh.types.BMesh, col: Any, terrain: Any) -> None:
        self.kit = Kit(bm, col, None, None, to_xy=south_to_xy)
        self.terrain = terrain

    def ground(self, u: float, v: float) -> float:
        return self.terrain.sample(*south_to_xy(u, v))

    def sheet(self, rect: Rect, lift: float, rgb: str, cell: float = 8.0) -> None:
        """Flat paving that follows the ground."""
        u0, u1, v0, v1 = rect
        nu, nv = max(1, math.ceil((u1 - u0) / cell)), max(1, math.ceil((v1 - v0) / cell))
        for i in range(nu):
            for j in range(nv):
                a, b = u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu
                c, d = v0 + (v1 - v0) * j / nv, v0 + (v1 - v0) * (j + 1) / nv
                self.kit.quad([(u, v, self.ground(u, v) + lift) for u, v in ((a, c), (b, c), (b, d), (a, d))],
                              srgb_hex_to_linear_rgba(rgb))

    def box(self, u: float, v: float, hu: float, hv: float, z0: float, z1: float, side: str, top: str | None = None) -> None:
        self.kit.box((u - hu, u + hu, v - hv, v + hv), z0, z1, srgb_hex_to_linear_rgba(side),
                     srgb_hex_to_linear_rgba(top or side))

    def kerb(self, a: tuple[float, float], b: tuple[float, float]) -> None:
        """Raised light stone kerb along the edge a->b, following the ground."""
        length = math.dist(a, b)
        nu, nv = -(b[1] - a[1]) / length * 0.14, (b[0] - a[0]) / length * 0.14
        pieces = max(1, math.ceil(length / 8.0))
        rgb, cap = srgb_hex_to_linear_rgba(WHITE, 0.85), srgb_hex_to_linear_rgba(WHITE)
        for i in range(pieces):
            (u0, v0), (u1, v1) = ((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (i / pieces, (i + 1) / pieces))
            z0, z1 = self.ground(u0, v0) + 0.44, self.ground(u1, v1) + 0.44
            left = ((u0 + nu, v0 + nv), (u1 + nu, v1 + nv))
            right = ((u0 - nu, v0 - nv), (u1 - nu, v1 - nv))
            self.kit.quad([(*right[0], z0), (*right[1], z1), (*left[1], z1), (*left[0], z0)], cap)
            self.kit.quad([(*right[0], z0 - 0.4), (*right[1], z1 - 0.4), (*right[1], z1), (*right[0], z0)], rgb)
            self.kit.quad([(*left[1], z1 - 0.4), (*left[0], z0 - 0.4), (*left[0], z0), (*left[1], z1)], rgb)

    def zigzag(self, u0: float, u1: float, v: float, lift: float) -> None:
        """Band of red pavers zigzagging from u0 to u1."""
        steps = max(2, round((u1 - u0) / 1.6))
        points = [(u0 + (u1 - u0) * i / steps, v + (0.55 if i % 2 else -0.55)) for i in range(steps + 1)]
        for (ua, va), (ub, vb) in zip(points, points[1:]):
            self.kit.quad([(u, w, self.ground(u, w) + lift) for u, w in
                           ((ua, va - 0.35), (ub, vb - 0.35), (ub, vb + 0.35), (ua, va + 0.35))],
                          srgb_hex_to_linear_rgba(PAVER_RED))

    def hedge(self, u0: float, u1: float, v: float, rng: random.Random) -> None:
        """Thick clipped hedge running east-west, a little uneven along its top."""
        pieces = max(1, round((u1 - u0) / 2.8))
        for i in range(pieces):
            a, b = u0 + (u1 - u0) * i / pieces, u0 + (u1 - u0) * (i + 1) / pieces
            z = self.ground((a + b) / 2.0, v)
            self.box((a + b) / 2.0, v, (b - a) / 2.0, 0.55, z - 0.2, z + 0.9 + rng.uniform(-0.08, 0.08),
                     HEDGE_SIDE, HEDGE_TOP)

    def bush(self, u: float, v: float, r: float, height: float, rgb: str) -> None:
        """Rounded, clipped bush."""
        z = self.ground(u, v)
        rings = ((0.62, 0.0), (0.97, 0.3), (1.0, 0.58), (0.7, 0.88), (0.05, 1.0))
        for k, ((r0, h0), (r1, h1)) in enumerate(zip(rings, rings[1:])):
            for i in range(9):
                a0, a1 = 2 * math.pi * i / 9, 2 * math.pi * (i + 1) / 9
                self.kit.quad([(u + r * f * math.cos(a), v + r * f * math.sin(a), z + height * h)
                               for a, f, h in ((a0, r0, h0), (a1, r0, h0), (a1, r1, h1), (a0, r1, h1))],
                              srgb_hex_to_linear_rgba(rgb, 0.82 + 0.07 * k))

    def flower_mound(self, cu: float, cv: float, ru: float, rv: float, rng: random.Random) -> None:
        """Low, ragged dome of purple flowering plants, greener round the edge."""
        sides = 20
        z = self.ground(cu, cv)
        profile = ((1.0, 0.1), (0.92, 0.55), (0.68, 0.82), (0.36, 0.95), (0.03, 1.0))  # (radius, height)
        points = []
        for k, (f, h) in enumerate(profile):
            row = []
            for i in range(sides):
                angle = 2 * math.pi * (i + (rng.uniform(-0.35, 0.35) if k else 0.0)) / sides
                reach = f * (1.0 + (rng.uniform(-0.09, 0.09) if k else 0.0))
                row.append((cu + ru * reach * math.cos(angle), cv + rv * reach * math.sin(angle),
                            z + h + (rng.uniform(-0.16, 0.16) if k else 0.0)))
            points.append(row)
        for k, mix in enumerate(((LEAF, LEAF, PURPLE_DARK), (LEAF, PURPLE_DARK, PURPLE),
                                 (PURPLE, PURPLE_DARK, LEAF), (PURPLE, PURPLE_DARK, PURPLE))):
            for i in range(sides):
                j = (i + 1) % sides
                for tri in ((points[k][i], points[k][j], points[k + 1][j]), (points[k][i], points[k + 1][j], points[k + 1][i])):
                    self.kit.tri(list(tri), srgb_hex_to_linear_rgba(rng.choice(mix)))
        for n in range(84):  # sprigs standing out of the mass
            angle, reach = n * 2.39996, math.sqrt((n + 0.5) / 84) * 0.95  # evenly spread over the oval
            u, v = cu + ru * reach * math.cos(angle), cv + rv * reach * math.sin(angle)
            height = next(h0 + (h1 - h0) * (f0 - reach) / (f0 - f1)
                          for (f0, h0), (f1, h1) in zip(profile, profile[1:]) if f0 >= reach >= f1)
            size = rng.uniform(0.3, 0.52)
            rgb = rng.choice((PURPLE, PURPLE, "#B771A8", PURPLE_DARK, LEAF))
            self.kit.pyramid((u - size, u + size, v - size, v + size), z + height - 0.12,
                             z + height + rng.uniform(0.22, 0.48), srgb_hex_to_linear_rgba(rgb))
        ring = [(u, v) for u, v, _z in points[0]]
        for a, b in zip(ring, ring[1:] + ring[:1]):  # skirt down to the ground
            self.kit.quad([(*a, z - 0.3), (*b, z - 0.3), (*b, z + 0.1), (*a, z + 0.1)],
                          srgb_hex_to_linear_rgba(HEDGE_SIDE))

    def disc(self, u: float, v: float, ru: float, rv: float, sides: int, z0: float, z1: float, wall: str, top: str) -> None:
        ring = [(u + ru * math.cos(2 * math.pi * i / sides), v + rv * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            self.kit.quad([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], srgb_hex_to_linear_rgba(wall))
        self.kit.polygon(ring, [], z1, srgb_hex_to_linear_rgba(top))

    def low_wall(self, u0: float, u1: float, v: float, h0: float, h1: float) -> None:
        """White retaining wall whose top rises from h0 above the ground at u0 to h1 at u1."""
        g0, g1 = self.ground(u0, v), self.ground(u1, v)
        a, b = v - 0.18, v + 0.18
        rgb, cap = srgb_hex_to_linear_rgba(WHITE), srgb_hex_to_linear_rgba(WHITE, 0.92)
        self.kit.quad([(u0, a, g0 - 0.3), (u1, a, g1 - 0.3), (u1, a, g1 + h1), (u0, a, g0 + h0)], rgb)
        self.kit.quad([(u1, b, g1 - 0.3), (u0, b, g0 - 0.3), (u0, b, g0 + h0), (u1, b, g1 + h1)], rgb)
        self.kit.quad([(u0, a, g0 + h0), (u1, a, g1 + h1), (u1, b, g1 + h1), (u0, b, g0 + h0)], cap)
        self.kit.quad([(u0, b, g0 - 0.3), (u0, a, g0 - 0.3), (u0, a, g0 + h0), (u0, b, g0 + h0)], rgb)
        self.kit.quad([(u1, a, g1 - 0.3), (u1, b, g1 - 0.3), (u1, b, g1 + h1), (u1, a, g1 + h1)], rgb)

    def lamp(self, u: float, v: float) -> None:
        z = self.ground(u, v) + 0.25
        self.box(u, v, 0.46, 0.46, z - 0.1, z + 0.14, SALMON)
        self.box(u, v, 0.34, 0.34, z + 0.14, z + 0.92, PINK)
        self.box(u, v, 0.44, 0.44, z + 0.92, z + 1.02, PINK, SALMON)
        self.box(u, v, 0.2, 0.2, z + 1.02, z + 1.12, SALMON)
        self.disc(u, v, 0.13, 0.13, 6, z + 1.12, z + 1.75, BRONZE, BRONZE)
        self.disc(u, v, 0.07, 0.07, 6, z + 1.75, z + 2.45, BRONZE, BRONZE)
        self.kit.frustum_roof((u - 0.16, u + 0.16, v - 0.16, v + 0.16), (u - 0.36, u + 0.36, v - 0.36, v + 0.36),
                              z + 2.45, z + 2.95, srgb_hex_to_linear_rgba(LANTERN))
        self.kit.pyramid((u - 0.42, u + 0.42, v - 0.42, v + 0.42), z + 2.95, z + 3.3, srgb_hex_to_linear_rgba(DARK))

    def street_light(self, u: float, v: float) -> None:
        """Tall white pole on a salmon block that bends over the plaza entrance."""
        z = self.ground(u, v) + 0.25
        self.box(u, v, 0.42, 0.42, z - 0.1, z + 0.9, PINK, SALMON)
        path = [(0.0, 0.9), (0.0, 4.6), (0.25, 6.0), (0.85, 7.1), (1.8, 7.7)]
        for (d0, h0), (d1, h1) in zip(path, path[1:]):
            w = 0.08
            for dv in (-w, w):
                pts = [(u + d0 - w, v + dv, z + h0), (u + d0 + w, v + dv, z + h0),
                       (u + d1 + w, v + dv, z + h1), (u + d1 - w, v + dv, z + h1)]
                self.kit.quad(pts if dv < 0 else pts[::-1], srgb_hex_to_linear_rgba(WHITE))
        self.box(u + 1.95, v, 0.3, 0.16, z + 7.55, z + 7.75, LANTERN)

    def picnic_table(self, u: float, v: float) -> None:
        z = self.ground(u, v) + 0.17
        self.box(u, v, 0.2, 0.2, z, z + 0.68, STONE)
        self.disc(u, v, 0.8, 0.8, 12, z + 0.68, z + 0.77, SALMON, SALMON)
        for k in range(3):  # three curved terracotta benches on stone legs
            mid = k * 2.0 * math.pi / 3.0 + 0.4
            self.box(u + 1.3 * math.cos(mid), v + 1.3 * math.sin(mid), 0.16, 0.16, z, z + 0.4, STONE)
            for i in range(3):
                a0, a1 = mid + (i - 1.5) * 0.36, mid + (i - 0.5) * 0.36
                p, q, r, w = ((u + d * math.cos(t), v + d * math.sin(t)) for d, t in ((1.1, a0), (1.5, a0), (1.5, a1), (1.1, a1)))
                rgb, edge = srgb_hex_to_linear_rgba(SALMON), srgb_hex_to_linear_rgba(SALMON, 0.8)
                self.kit.quad([(*c, z + 0.47) for c in (p, q, r, w)], rgb)
                self.kit.quad([(*q, z + 0.4), (*r, z + 0.4), (*r, z + 0.47), (*q, z + 0.47)], edge)
                self.kit.quad([(*w, z + 0.4), (*p, z + 0.4), (*p, z + 0.47), (*w, z + 0.47)], edge)

    def bench(self, u: float, v: float) -> None:
        """Backless stone bench facing the road."""
        z = self.ground(u, v) + 0.12
        for dv in (-0.65, 0.65):
            self.box(u, v + dv, 0.2, 0.1, z, z + 0.4, STONE)
        self.box(u, v, 0.24, 0.95, z + 0.4, z + 0.49, STONE)

    def car(self, u: float, v: float, rgb: str) -> None:
        """Simple parked car, nose to the north."""
        z = self.ground(u, v) + 0.17
        for dv in (-1.35, 1.35):
            self.box(u, v + dv, 0.9, 0.34, z, z + 0.55, DARK)
        self.box(u, v, 0.85, 2.05, z + 0.3, z + 0.92, rgb)
        self.kit.frustum_roof((u - 0.82, u + 0.82, v - 1.2, v + 0.85), (u - 0.66, u + 0.66, v - 0.8, v + 0.3),
                              z + 0.92, z + 1.48, srgb_hex_to_linear_rgba(DARK))
        self.kit.flat((u - 0.66, u + 0.66, v - 0.8, v + 0.3), z + 1.48, srgb_hex_to_linear_rgba(rgb))


def _build_ground(yard: _Yard) -> None:
    pu0, pu1, pv0, pv1 = PLAZA
    yard.sheet((-6.6, 20.2, -7.6, 3.9), 0.285, ASPHALT, cell=4.0)           # canteen forecourt, over the road kerbs
    yard.sheet((-6.2, 22.9, -12.6, -7.2), 0.17, GRAVEL)                     # parking
    yard.sheet((-6.2, 22.9, pv1, -12.6), 0.19, GRAVEL)                      # table bed
    yard.sheet((-6.2, 22.9, -45.4, pv0), 0.17, GRAVEL)                      # south tree bed
    yard.sheet(PLAZA, 0.25, PAVER)
    yard.sheet((pu0, pu1, AXIS_V - 2.8, AXIS_V + 2.8), 0.28, PAVER_RED)     # salmon axis to the doorway
    for v in (AXIS_V - 4.4, AXIS_V + 4.4):
        yard.sheet((pu0, pu1, v - 0.6, v + 0.6), 0.28, PAVER_DARK)
    for u in (-1.5, 8.0, 18.0):
        yard.sheet((u - 1.1, u + 1.1, AXIS_V - 1.1, AXIS_V + 1.1), 0.31, PAVER_DARK)
    for v in (pv0, pv1):
        yard.low_wall(0.5, 8.0, v, 0.3, 0.55)
        yard.low_wall(9.8, 20.5, v, 0.55, 0.9)

    yard.sheet(BELT, 0.12, EARTH)
    _build_walkway(yard)


def _build_walkway(yard: _Yard) -> None:
    """South court, the walkway to the road and the paving round the Pandal's south-east corner."""
    lift = PAVING_LIFT_M
    yard.sheet((4.0, WALK_U0, COURT_V, -45.4), lift, PAVER, cell=2.8)
    yard.sheet((WALK_U0, WALK_U1, COURT_V, -49.2), lift, PAVER, cell=2.8)
    yard.sheet((WALK_U0, WALK_U1, WALK_V_ROAD, COURT_V), lift, PAVER, cell=2.8)
    yard.kit.polygon(list(EAST_PAVING), [], yard.ground(46.0, -53.0) + lift, srgb_hex_to_linear_rgba(PAVER))
    for v in (-52.5, -48.5):
        yard.zigzag(4.5, WALK_U0, v, lift + 0.09)
    for v in (-53.0, -59.5, -66.0, -72.5, -79.0, -85.5):
        yard.zigzag(WALK_U0 + 0.3, WALK_U1 - 0.3, v, lift + 0.09)
    for u in (WALK_U0, WALK_U1):
        yard.kerb((u, COURT_V), (u, WALK_V_ROAD + 1.6))
    for a, b in zip(EAST_PAVING[:3], EAST_PAVING[1:3]):
        yard.kerb(a, b)


def _build_props(yard: _Yard) -> None:
    for u in LAMP_US:
        for v in LAMP_VS:
            yard.lamp(u, v)
    yard.street_light(-4.6, -17.6)
    for u in (3.5, 11.0, 17.5):
        yard.picnic_table(u, -14.6)
    for i, u in enumerate((-2.6, 0.4, 8.6, 14.8)):
        yard.car(u, -9.9, CAR_COLOURS[i % len(CAR_COLOURS)])

    # benches along the canteen road, then the red seat and the green bin at the corner (owner's photos)
    for i in range(9):
        yard.bench(-12.4 - max(0.0, i - 6) * 0.35, -15.5 + i * 3.4)
    z = yard.ground(-15.2, -21.4) + 0.12
    for dv in (-0.6, 0.6):
        yard.box(-15.2, -21.4 + dv, 0.3, 0.08, z, z + 0.85, STONE)
    yard.box(-15.2, -21.4, 0.24, 0.85, z + 0.4, z + 0.47, "#C4614A")
    yard.box(-15.45, -21.4, 0.05, 0.85, z + 0.55, z + 0.95, "#C4614A")
    yard.disc(-13.5, -21.2, 0.28, 0.28, 8, z, z + 0.95, BIN, BIN)
    yard.disc(-13.5, -21.2, 0.32, 0.32, 8, z + 0.95, z + 1.15, BIN, BIN)
    _build_front_garden(yard)


def _build_front_garden(yard: _Yard) -> None:
    rng = random.Random(11)
    yard.hedge(-66.0, -38.6, -27.0, rng)       # between the building and the drive
    yard.hedge(-80.5, -57.5, -33.0, rng)       # garden side of the drive
    yard.hedge(-56.0, -42.0, -32.7, rng)       # behind the flower island
    yard.flower_mound(*FLOWERS_UV, rng)
    yard.bush(-45.4, -33.9, 1.6, 2.1, TOPIARY)
    yard.bush(-52.0, -33.9, 1.2, 1.9, SHRUB)
    yard.bush(-57.6, -36.0, 1.1, 1.4, SHRUB)
    yard.bush(-57.0, -40.8, 0.9, 1.1, SHRUB)
    # tall street lamp beside the island
    z = yard.ground(-41.6, -42.0)
    yard.box(-41.6, -42.0, 0.08, 0.08, z, z + 7.6, "#C9CCD0")
    yard.box(-41.95, -42.0, 0.45, 0.16, z + 7.5, z + 7.75, LANTERN)


class _Roads:
    """Is a point on, or close to, the asphalt?"""

    def __init__(self, path: Any) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self.polys = [[[(float(p[0]), float(p[1])) for p in ring] for ring in rings]
                      for rings in data.get("asphaltPolygons", [])]

    def near(self, x: float, y: float, margin: float) -> bool:
        probes = [(x, y)] + [(x + margin * math.cos(i * math.pi / 4), y + margin * math.sin(i * math.pi / 4)) for i in range(8)]
        for px, py in probes:
            for rings in self.polys:
                odd = False
                for ring in rings:
                    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                        if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                            odd = not odd
                if odd:
                    return True
        return False


def _tree_zone(roads: _Roads) -> dict[str, Any]:
    rng = random.Random(23)
    spots: list[tuple[float, float, float]] = []  # (u, v, scale)

    # hand-placed: the plaza beds, the canteen's leaning trees, the row between canteen and Pandal, the island
    for u in (1.5, 6.8, 12.0, 17.2, 21.0):
        spots.append((u + rng.uniform(-0.5, 0.5), -34.2 + rng.uniform(-0.6, 0.6), rng.uniform(0.85, 1.0)))
    for u in (0.5, 10.4, 15.6, 20.8):
        spots.append((u + rng.uniform(-0.5, 0.5), -13.2 + rng.uniform(-0.4, 0.4), rng.uniform(0.75, 0.9)))
    spots += [(-5.6, 0.6, 0.85), (13.8, -0.2, 0.9), (20.2, -41.0, 0.9)]
    spots += [(-16.6, -36.4, 1.05), (-14.4, -33.0, 0.85), (-21.0, -39.0, 0.8)]  # island east of the porch
    for i in range(11):  # the double row between the School of Business and the canteen road
        v = -19.0 + i * 4.6
        spots += [(-19.4 + rng.uniform(-0.4, 0.4), v, rng.uniform(0.95, 1.12)),
                  (-14.6 - max(0.0, v - 14.0) * 0.12 + rng.uniform(-0.4, 0.4), v + 2.3, rng.uniform(0.85, 1.05))]
    spots += [(18.9, v, rng.uniform(0.8, 0.95)) for v in (3.0, 9.0, 15.0, 21.0, 27.0)]

    # front garden: the trees behind the hedge, the tall one beside the flower island, the big ones at the west end
    spots += [(-77.5, -37.0, 1.05), (-73.0, -40.5, 0.9), (-68.5, -36.8, 1.1), (-63.5, -40.0, 0.95),
              (-60.0, -36.5, 0.85), (-42.2, -35.6, 0.85), (-70.5, -23.0, 1.15), (-73.5, -26.0, 1.0)]

    # trees lining the walkway on both sides
    for v in (-62.0, -71.0, -80.0):
        spots += [(WALK_U0 - 2.6, v + rng.uniform(-1.0, 1.0), rng.uniform(0.85, 1.05)),
                  (WALK_U1 + 2.6, v - 3.0 + rng.uniform(-1.0, 1.0), rng.uniform(0.85, 1.05))]

    scattered = 0
    for (u0, u1, v0, v1), gap in TREE_FILL_UV:
        for _ in range(400):
            if scattered >= MAX_SCATTERED:
                break
            u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
            if any(a <= u <= b and c <= v <= d for a, b, c, d in NO_TREE_UV):
                continue
            if any((u - su) ** 2 + (v - sv) ** 2 < gap * gap for su, sv, _s in spots):
                continue
            if roads.near(*south_to_xy(u, v), 1.8):
                continue
            spots.append((u, v, rng.uniform(0.8, 1.15)))
            scattered += 1

    shades = (5, 4, 4, 3, 2, 4, 5)
    trees = [(*south_to_xy(u, v), 1, round(scale, 2), shades[i % len(shades)]) for i, (u, v, scale) in enumerate(spots)]
    # the School of Business courtyard lies inside the ring, so its own trees are listed again
    trees += [(x, y, kind, round((lo + hi) / 2.0, 2), shade) for x, y, kind, (lo, hi), shade in asb_hero.asb_tree_spots()]
    u0, u1, v0, v1 = TREE_RING_UV
    mid = (WALK_U0 + WALK_U1) / 2.0  # nothing grows on the walkway, which runs on past the ring
    walk = [south_to_xy(mid, COURT_V), south_to_xy(mid, WALK_V_ROAD)]
    return {"ring": [south_to_xy(*p) for p in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], "trees": trees,
            "clear_lines": [(walk, (WALK_U1 - WALK_U0) / 2.0 + 1.0)]}


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    import config

    bm = bmesh.new()
    yard = _Yard(bm, bm.loops.layers.color.new("Color"), context["terrain"])
    _build_ground(yard)
    _build_props(yard)
    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_AsbPandalYard")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_AsbPandalYard"))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_AsbPandalYard", mesh))

    zone = _tree_zone(_Roads(config.ROADS_MERGED_PATH))
    context.setdefault("tree_zones", []).append(zone)
    print(f"  MBA canteen / Pandal yard built; {len(zone['trees'])} trees placed")
