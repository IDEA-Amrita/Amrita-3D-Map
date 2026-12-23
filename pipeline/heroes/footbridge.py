"""Raised green steel footbridges with stairs (`overrides.json` -> `footbridges`).

The AB-2 <-> IT Canteen bridge follows the owner's photos (Drive "Ab2 IT bridge", 21 Dec 2026):
  - A straight covered deck: N-pattern side trusses (every diagonal leans the same way), flat cross beams, a barrel
    roof of corrugated sheet on purlins, twin pipe rails over chain-link mesh, and a smooth grey deck.
  - An open stair at each end in two flights with a landing half-way: stone treads with open risers between green
    channel stringers, pipe handrails, upright bars round the landings.
  - A level catwalk from the AB-2 landing to its first-floor corridor.
  - Steel towers with two tiers of X bracing on big tapered concrete blocks.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

import campus_frame
import footbridges
from hero_models.geom_helpers import HERO_PALETTE, add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba

Point = tuple[float, float]

RISER_M = 0.165
TREAD_DEPTH_M = 0.29
STRINGER_M = 0.32
RAIL_M = 1.05
BAR_SPACING_M = 0.26
MESH_SPACING_M = 0.42
TRUSS_BAY_M = 2.85
POST_TOP_M = 2.6        # cross beams, above the deck
ROOF_ARCH_M = 0.72
ROOF_OUT_M = 0.42
ROOF_SEGMENTS = 8
SHEET_M = 0.95          # width of one roof sheet, in alternating shades
OLD_FOOT_UV = (-6.5, 51.2)     # where the AB-2 garden path arrives
CANTEEN_WALK_UV = (-30.5, 86.0)  # where the canteen's granite walk starts


def build_hero(context: dict[str, Any]) -> None:
    """Build all covered/open footbridges declared in overrides.json."""
    for bridge in footbridges.load_footbridges(context["overrides"]):
        _BridgeBuilder(context, bridge).build()


class _BridgeBuilder:
    def __init__(self, context: dict[str, Any], bridge: footbridges.Footbridge) -> None:
        self.context, self.bridge = context, bridge
        self.terrain = context["terrain"]
        self.half = bridge.width / 2.0
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")
        cx, cy, _, _ = bridge.point_at(0.5)
        self.offset = (cx, cy, bridge.deck_height(0.5, self.terrain.sample))

        c = srgb_hex_to_linear_rgba
        self.green, self.green_dark, self.pipe = c("#5FA584"), c("#477C68"), c("#74B297")
        self.deck, self.tread, self.tread_edge = c("#BFC1C2"), c("#B9AEA0"), c("#8F867B")
        self.under, self.mesh = c("#4A524E"), c("#8FA79A")
        self.roof, self.roof_alt, self.soffit = c("#A5A6A3"), c("#ADAEAB"), c("#A29D98")
        self.concrete, self.concrete_top = c("#B3A898"), c("#C4BAAB")
        self.brick, self.stone, self.stone_alt = c("#B46E5B"), c("#B8B0A4"), c("#AFA79B")
        self.bin_green, self.bin_dark = c("#4F9A67"), c("#23302A")

    # -- primitives --------------------------------------------------------
    def quad(self, pts: list[tuple[float, float, float]], rgba) -> None:
        ox, oy, oz = self.offset
        verts = [self.bm.verts.new((x - ox, y - oy, z - oz)) for x, y, z in pts]
        add_quad_vc(self.bm, self.col, verts[0], verts[1], verts[2], verts[3], rgba)

    def both(self, pts: list[tuple[float, float, float]], rgba) -> None:
        """Quad seen from either side."""
        self.quad(pts, rgba)
        self.quad(pts[::-1], rgba)

    def post(self, p: Point, z0: float, z1: float, half: float, rgba, rot: float = 0.0) -> None:
        add_box_vc(self.bm, self.col, p[0], p[1], z0, z1, half, half, rgba, rot_rad=rot, offset_xyz=self.offset)

    def beam(self, a: Point, za: float, b: Point, zb: float, w: float, h: float, rgba) -> None:
        """Bar between two points: half-width `w` sideways, half-height `h` up and down."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = max(1e-4, math.hypot(dx, dy))
        nx, ny = -dy / length * w, dx / length * w
        al, ar = (a[0] + nx, a[1] + ny), (a[0] - nx, a[1] - ny)
        bl, br = (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny)
        self.quad([(*bl, zb - h), (*al, za - h), (*al, za + h), (*bl, zb + h)], rgba)
        self.quad([(*ar, za - h), (*br, zb - h), (*br, zb + h), (*ar, za + h)], rgba)
        self.quad([(*ar, za + h), (*br, zb + h), (*bl, zb + h), (*al, za + h)], rgba)
        self.quad([(*al, za - h), (*bl, zb - h), (*br, zb - h), (*ar, za - h)], rgba)

    @staticmethod
    def sides(p: Point, tx: float, ty: float, half: float) -> tuple[Point, Point]:
        """(right, left) points either side of the centre line."""
        return (p[0] + ty * half, p[1] - tx * half), (p[0] - ty * half, p[1] + tx * half)

    @staticmethod
    def lerp(a: Point, b: Point, f: float) -> Point:
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def frustum(self, p: Point, half0: float, half1: float, z0: float, z1: float, rot: float) -> None:
        """Tapered concrete footing."""
        ca, sa = math.cos(rot), math.sin(rot)

        def ring(h: float, z: float) -> list[tuple[float, float, float]]:
            return [(p[0] + x * ca - y * sa, p[1] + x * sa + y * ca, z) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]

        low, high = ring(half0, z0), ring(half1, z1)
        for i in range(4):
            j = (i + 1) % 4
            self.quad([low[i], low[j], high[j], high[i]], self.concrete)
        self.quad(high, self.concrete_top)

    # -- decks and rails ---------------------------------------------------
    def plate(self, a: Point, b: Point, z: float, half: float, side_rgba=None, joists: bool = True) -> None:
        """Level grey deck on green edge channels, with cross joists underneath."""
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        (r0, l0), (r1, l1) = self.sides(a, tx, ty, half), self.sides(b, tx, ty, half)
        low = z - 0.07
        self.quad([(*r0, z), (*r1, z), (*l1, z), (*l0, z)], self.deck)
        self.quad([(*l0, low), (*l1, low), (*r1, low), (*r0, low)], self.under)
        for p, q in ((r0, r1), (r1, l1), (l1, l0), (l0, r0)):
            self.quad([(*p, low), (*q, low), (*q, z), (*p, z)], self.tread)
        for p, q in zip(self.sides(a, tx, ty, half - 0.1), self.sides(b, tx, ty, half - 0.1)):
            self.beam(p, low - 0.13, q, low - 0.13, 0.05, 0.13, side_rgba or self.green)
        if joists:
            count = max(1, round(length / 1.4))
            for i in range(count + 1):
                p = self.lerp(a, b, min(0.98, max(0.02, i / count)))
                r, l = self.sides(p, tx, ty, half - 0.12)
                self.beam(r, low - 0.1, l, low - 0.1, 0.04, 0.08, self.green_dark)

    def pipes(self, a: Point, za: float, b: Point, zb: float, heights: tuple[float, ...], post_gap: float) -> None:
        """Pipe rails on posts."""
        for h in heights:
            w = 0.036 if h == max(heights) else 0.022
            self.beam(a, za + h, b, zb + h, w, w, self.pipe)
        count = max(1, round(math.dist(a, b) / post_gap))
        for i in range(count + 1):
            f = i / count
            z = za + (zb - za) * f
            self.post(self.lerp(a, b, f), z - 0.06, z + max(heights), 0.028, self.green)

    def barred(self, a: Point, b: Point, z: float) -> None:
        """Railing with upright bars, as round the landings and along the catwalk."""
        length = math.dist(a, b)
        if length < 0.3:
            return
        self.pipes(a, z, b, z, (0.12, 0.62, RAIL_M), 1.4)
        ux, uy = (b[0] - a[0]) / length * 0.016, (b[1] - a[1]) / length * 0.016
        count = max(1, round(length / BAR_SPACING_M))
        for i in range(1, count):
            x, y = self.lerp(a, b, i / count)
            self.both([(x - ux, y - uy, z + 0.12), (x + ux, y + uy, z + 0.12), (x + ux, y + uy, z + RAIL_M),
                       (x - ux, y - uy, z + RAIL_M)], self.green)

    def chain_link(self, a: Point, b: Point, z: float) -> None:
        """Twin pipes over a diamond lattice standing in for the chain-link mesh."""
        length = math.dist(a, b)
        self.pipes(a, z, b, z, (0.08, 0.92, RAIL_M), 1.45)
        z0, z1 = z + 0.1, z + 0.9
        rise, w = z1 - z0, 0.012
        for direction in (1.0, -1.0):
            start = -rise if direction > 0 else 0.0
            for i in range(int((length + rise) / MESH_SPACING_M) + 1):
                d0 = start + i * MESH_SPACING_M
                d1 = d0 + direction * rise
                lo, hi = max(0.0, min(d0, d1)), min(length, max(d0, d1))
                if hi - lo < 0.1:
                    continue
                za, zb = (z0 + (d - d0) * direction for d in (lo, hi))
                p, q = self.lerp(a, b, lo / length), self.lerp(a, b, hi / length)
                self.both([(*p, za - w), (*q, zb - w), (*q, zb + w), (*p, za + w)], self.mesh)

    # -- stairs ------------------------------------------------------------
    def flight(self, a: Point, za: float, b: Point, zb: float) -> None:
        """Open-riser flight climbing from a to b."""
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        half, rise = self.half, zb - za
        for p, q in zip(self.sides(a, tx, ty, half - 0.05), self.sides(b, tx, ty, half - 0.05)):
            self.beam(p, za - 0.1, q, zb - 0.1, 0.05, STRINGER_M / 2.0, self.green)
        steps = max(2, round(rise / RISER_M))
        reach = TREAD_DEPTH_M / 2.0
        for i in range(1, steps):  # the last riser lands on the deck
            p, z = self.lerp(a, b, (i - 0.5) / (steps - 0.5)), za + rise * i / steps
            front, back = (p[0] - tx * reach, p[1] - ty * reach), (p[0] + tx * reach, p[1] + ty * reach)
            (r0, l0), (r1, l1) = self.sides(front, tx, ty, half - 0.1), self.sides(back, tx, ty, half - 0.1)
            low = z - 0.055
            self.quad([(*r0, z), (*r1, z), (*l1, z), (*l0, z)], self.tread)
            self.quad([(*l0, low), (*l1, low), (*r1, low), (*r0, low)], self.tread_edge)
            self.quad([(*l0, low), (*r0, low), (*r0, z), (*l0, z)], self.tread_edge)
            self.quad([(*r1, low), (*l1, low), (*l1, z), (*r1, z)], self.tread_edge)
        for p, q in zip(self.sides(a, tx, ty, half), self.sides(b, tx, ty, half)):
            self.pipes(p, za, q, zb, (0.55, 1.0), 1.05)

    def stair(self, foot: Point, top: Point, levels: list[tuple[float, float]], open_right: bool) -> tuple[Point, float]:
        """Two flights and their landing. `levels` = (distance from the foot, height). Returns the landing's centre."""
        span = math.dist(foot, top)
        (_, z0), (d1, z1), (d2, _), (_, z3) = levels
        a, b = self.lerp(foot, top, d1 / span), self.lerp(foot, top, d2 / span)
        tx, ty = (top[0] - foot[0]) / span, (top[1] - foot[1]) / span
        self.flight(foot, z0, a, z1)
        self.flight(b, z1, top, z3)
        self.plate(a, b, z1, self.half + 0.06)
        (r0, l0), (r1, l1) = self.sides(a, tx, ty, self.half), self.sides(b, tx, ty, self.half)
        self.barred(l0, l1, z1)
        if not open_right:
            self.barred(r0, r1, z1)
        self.tower(self.lerp(a, b, 0.5), tx, ty, z1 - 0.33, footbridges.MID_LANDING_M - 0.3)
        return self.lerp(a, b, 0.5), z1

    def catwalk(self, start: Point, z: float) -> None:
        """Level walkway from the AB-2 stair landing into the building's first-floor corridor."""
        u, v = campus_frame.xy_to_uv(*start)
        a = campus_frame.uv_to_xy(u + self.half + 0.02, v)
        b = campus_frame.uv_to_xy(2.6, v)
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        half = footbridges.MID_LANDING_M / 2.0
        self.plate(a, b, z, half)
        for p, q in zip(self.sides(a, tx, ty, half), self.sides(b, tx, ty, half)):
            self.barred(p, q, z)
        gate = campus_frame.uv_to_xy(2.5 - 0.16, v)  # opening in the corridor's parapet where the catwalk arrives
        g0, g1 = self.sides(gate, tx, ty, half - 0.12)
        self.quad([(*g1, z), (*g0, z), (*g0, z + 1.12), (*g1, z + 1.12)], srgb_hex_to_linear_rgba(HERO_PALETTE["ab2_recess"]))
        bx, by = self.sides(self.lerp(a, b, 0.72), tx, ty, -half + 0.32)[0]  # green bin against the north rail
        self.post((bx, by), z, z + 0.72, 0.2, self.bin_green)
        self.post((bx, by), z + 0.72, z + 0.95, 0.23, self.bin_green)
        self.post((bx, by), z + 0.95, z + 1.02, 0.12, self.bin_green)

    # -- covered span ------------------------------------------------------
    def covered_span(self, a: Point, b: Point, z: float) -> None:
        """Straight trussed deck from the AB-2 end (a) to the canteen end (b). The canteen stair joins the left side
        beside b, so the first bay there is open on that side."""
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        rot = math.atan2(ty, tx)
        self.plate(a, b, z, self.half + 0.08)
        mouth = 2.0 * self.half + 0.16
        bays = max(2, round((length - mouth) / TRUSS_BAY_M))
        stations = [length] + [(length - mouth) * (1.0 - i / bays) for i in range(bays + 1)]
        top = z + POST_TOP_M
        frames = [self.sides(self.lerp(a, b, d / length), tx, ty, self.half) for d in stations]
        for right, left in frames:
            for p in (right, left):
                self.post(p, z - 0.3, top, 0.06, self.green, rot=rot)
            self.beam(right, top - 0.08, left, top - 0.08, 0.05, 0.09, self.green)
        for side in (0, 1):
            self.beam(frames[0][side], top, frames[-1][side], top, 0.05, 0.07, self.green)
            for i, (near, far) in enumerate(zip(frames, frames[1:])):
                p, q = near[side], far[side]
                if i == 0:
                    if side == 0:
                        self.chain_link(p, q, z)
                    continue
                self.beam(p, top - 0.12, q, z + 0.06, 0.045, 0.055, self.green)  # every diagonal falls towards AB-2
                self.chain_link(p, q, z)
        self.barred(*frames[0], z)
        self.barrel_roof(a, b, top + 0.08)
        for f in (0.06, 0.5, 0.92):
            self.tower(self.lerp(a, b, f), tx, ty, z - 0.33, 1.7)

    def barrel_roof(self, a: Point, b: Point, z: float) -> None:
        """Corrugated barrel roof in alternating sheets, with a pale soffit and purlins."""
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        a, b = (a[0] - tx * 0.7, a[1] - ty * 0.7), (b[0] + tx * 0.5, b[1] + ty * 0.5)
        reach = self.half + ROOF_OUT_M
        arc = []
        for i in range(ROOF_SEGMENTS + 1):
            x = -1.0 + 2.0 * i / ROOF_SEGMENTS
            arc.append((x * reach, z - 0.16 + ROOF_ARCH_M * (1.0 - x * x)))
        sheets = max(1, round(math.dist(a, b) / SHEET_M))
        for (o0, z0), (o1, z1) in zip(arc, arc[1:]):  # from the right eave over to the left
            for i in range(sheets):
                p, q = self.lerp(a, b, i / sheets), self.lerp(a, b, (i + 1) / sheets)
                p0, p1 = self.sides(p, tx, ty, -o0)[0], self.sides(p, tx, ty, -o1)[0]
                q0, q1 = self.sides(q, tx, ty, -o0)[0], self.sides(q, tx, ty, -o1)[0]
                self.quad([(*p0, z0), (*q0, z0), (*q1, z1), (*p1, z1)], self.roof_alt if i % 2 else self.roof)
            p0, p1 = self.sides(a, tx, ty, -o0)[0], self.sides(a, tx, ty, -o1)[0]
            q0, q1 = self.sides(b, tx, ty, -o0)[0], self.sides(b, tx, ty, -o1)[0]
            self.quad([(*p1, z1 - 0.05), (*q1, z1 - 0.05), (*q0, z0 - 0.05), (*p0, z0 - 0.05)], self.soffit)
            self.both([(*p0, z0 - 0.05), (*p1, z1 - 0.05), (*p1, z1), (*p0, z0)], self.roof)
            self.both([(*q1, z1 - 0.05), (*q0, z0 - 0.05), (*q0, z0), (*q1, z1)], self.roof)
        for o, h in arc[::2]:
            p, q = self.sides(a, tx, ty, -o)[0], self.sides(b, tx, ty, -o)[0]
            self.beam(p, h - 0.1, q, h - 0.1, 0.03, 0.04, self.green_dark)

    # -- supports ----------------------------------------------------------
    def tower(self, p: Point, tx: float, ty: float, z_top: float, depth: float) -> None:
        """Four steel legs on concrete blocks, tied by two tiers of X bracing on every face."""
        rot = math.atan2(ty, tx)
        legs: list[Point] = []
        for along, side in ((-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)):
            c = (p[0] + tx * depth * along, p[1] + ty * depth * along)
            legs.append(self.sides(c, tx, ty, self.half - 0.12)[side])
        grounds = [self.terrain.sample(*leg) for leg in legs]
        base = max(grounds) + 0.75
        if z_top - base < 0.4:
            return
        for leg, ground in zip(legs, grounds):
            self.frustum(leg, 0.34, 0.25, ground - 0.4, ground + 0.7, rot)
            self.post(leg, ground + 0.65, z_top, 0.075, self.green, rot=rot)
        tiers = 2 if z_top - base > 1.8 else 1
        for i, leg in enumerate(legs):
            other = legs[(i + 1) % 4]
            for tier in range(tiers):
                z0 = base + (z_top - base) * tier / tiers
                z1 = base + (z_top - base) * (tier + 1) / tiers
                self.beam(leg, z0 + 0.05, other, z1 - 0.05, 0.028, 0.035, self.green)
                self.beam(other, z0 + 0.05, leg, z1 - 0.05, 0.028, 0.035, self.green)
                self.beam(leg, z1 - 0.04, other, z1 - 0.04, 0.03, 0.04, self.green)

    # -- ground at the two ends --------------------------------------------
    def paving(self, points: list[Point], half: float, lift: float) -> None:
        """Stone path following the ground, laid in slabs of two close shades."""
        for a, b in zip(points, points[1:]):
            length = math.dist(a, b)
            tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            count = max(1, round(length / 1.2))
            for i in range(count):
                p, q = self.lerp(a, b, i / count), self.lerp(a, b, (i + 1) / count)
                zp, zq = self.terrain.sample(*p) + lift, self.terrain.sample(*q) + lift
                (r0, l0), (r1, l1) = self.sides(p, tx, ty, half), self.sides(q, tx, ty, half)
                for k, (c0, c1, d0, d1) in enumerate(((r0, p, r1, q), (p, l0, q, l1))):
                    self.quad([(*c0, zp), (*d0, zq), (*d1, zq), (*c1, zp)], self.stone_alt if (i + k) % 2 else self.stone)
                self.quad([(*r0, zp - 0.5), (*r1, zq - 0.5), (*r1, zq), (*r0, zp)], self.stone_alt)
                self.quad([(*l1, zq - 0.5), (*l0, zp - 0.5), (*l0, zp), (*l1, zq)], self.stone_alt)

    def plinth(self, foot: Point, top: Point, z: float, rgba) -> None:
        """Low block that the bottom step stands on."""
        length = math.dist(foot, top)
        tx, ty = (top[0] - foot[0]) / length, (top[1] - foot[1]) / length
        c = (foot[0] - tx * 0.35, foot[1] - ty * 0.35)
        add_box_vc(self.bm, self.col, *c, self.terrain.sample(*c) - 0.4, z, 0.95, self.half + 0.35, rgba, self.stone,
                   rot_rad=math.atan2(ty, tx), offset_xyz=self.offset)

    def barrel_bin(self, c: Point, tx: float, ty: float) -> None:
        """Green half-barrel litter bin lying beside the canteen stair, open towards the walk."""
        z, r, n = self.terrain.sample(*c) + 0.02, 0.42, 8
        ends = [(c[0] - tx * 0.6, c[1] - ty * 0.6), (c[0] + tx * 0.6, c[1] + ty * 0.6)]
        ring = [(r * math.cos(math.pi * i / n), z + 0.15 + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
        ring = [(r, z - 0.2), *ring, (-r, z - 0.2)]
        for (o0, h0), (o1, h1) in zip(ring, ring[1:]):
            p0, q0 = (self.sides(e, tx, ty, o0)[0] for e in ends)
            p1, q1 = (self.sides(e, tx, ty, o1)[0] for e in ends)
            self.quad([(*p0, h0), (*q0, h0), (*q1, h1), (*p1, h1)], self.bin_green)
        for (o0, h0), (o1, h1) in zip(ring, ring[1:]):
            for e, rgba, flip in ((ends[0], self.bin_dark, True), (ends[1], self.bin_green, False)):
                pts = [(*self.sides(e, tx, ty, o0)[0], h0), (*self.sides(e, tx, ty, o1)[0], h1),
                       (*self.sides(e, tx, ty, o1)[0], z - 0.2), (*self.sides(e, tx, ty, o0)[0], z - 0.2)]
                self.quad(pts[::-1] if flip else pts, rgba)

    def build(self) -> None:
        points = self.bridge.points
        ground = self.terrain.sample
        level = self.bridge.deck_level(ground)
        profile = self.bridge.profile(ground)
        first = profile[:4]
        last = [(self.bridge.length - d, z) for d, z in reversed(profile[4:])]
        is_ab2 = self.bridge.id == "footbridge/ab2-it-canteen"

        landing, z_landing = self.stair(points[0], points[1], first, open_right=is_ab2)
        self.stair(points[-1], points[-2], last, open_right=False)
        a, b = points[1], points[2]
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        end = (b[0] + tx * (self.half + 0.08), b[1] + ty * (self.half + 0.08))  # past the canteen stair
        self.covered_span(a, end, level)
        self.plinth(points[0], points[1], first[0][1], self.brick)
        self.plinth(points[-1], points[-2], last[0][1], self.concrete)
        if is_ab2:
            self.catwalk(landing, z_landing)
            old_foot = campus_frame.uv_to_xy(*OLD_FOOT_UV)
            self.paving([points[0], old_foot], 1.2, 0.2)
            self.paving([old_foot, campus_frame.uv_to_xy(2.6, OLD_FOOT_UV[1])], 1.15, 0.18)
            self.paving([points[-1], campus_frame.uv_to_xy(*CANTEEN_WALK_UV)], 1.15, 0.24)
            foot, top = points[-1], points[-2]
            span = math.dist(foot, top)
            sx, sy = (top[0] - foot[0]) / span, (top[1] - foot[1]) / span
            self.barrel_bin(self.sides((foot[0] + sx * 0.5, foot[1] + sy * 0.5), sx, sy, self.half + 1.1)[1], sx, sy)
        self._register(level)

    def _register(self, level: float) -> None:
        bridge, config = self.bridge, self.context["config"]
        self.bm.normal_update()
        mesh_name = "BRIDGE_" + bridge.id.replace("/", "_").replace("-", "_")
        mesh = bpy.data.meshes.new(mesh_name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(self.context["mat_body"])
        obj = bpy.data.objects.new(mesh_name, mesh)
        obj.location = self.offset
        bpy.context.scene.collection.objects.link(obj)

        edges = [bridge.vertex_sides(i, self.half) for i in range(len(bridge.points))]
        ring = [r for r, _ in edges] + [l for _, l in edges][::-1]
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        self.context["solid_colliders"].append(
            ((min(xs) - 2.6, min(ys) - 2.6, max(xs) + 2.6, max(ys) + 2.6), [ring])
        )
        cx, cy, cz = self.offset
        self.context["inspectables"].append({
            "id": bridge.id,
            "meshName": mesh_name,
            "kind": "bridge",
            "name": bridge.name,
            "subtitle": "Covered green steel bridge with stairs",
            "isNamed": True,
            "category": "landmark",
            "floors": 1,
            "heightM": round(level - self.terrain.sample(*bridge.points[0]), 2),
            "center": [round(cx, 3), round(cz, 3), round(-cy, 3)],
            "latLon": list(config.local_xz_to_latlon(cx, -cy)),
            "boundsXZ": [round(min(xs), 1), round(-max(ys), 1), round(max(xs), 1), round(-min(ys), 1)],
            "footprintXZ": [[round(x, 1), round(-y, 1)] for x, y in ring],
            "rawTags": {"bridge": "yes", "highway": "footway"},
            "tags": ["bridge", "footbridge", "shortcut", "it canteen", "stairs"],
            "departments": [],
            "boundingRadius": round(bridge.length / 2.0 + 1.0, 2),
        })
