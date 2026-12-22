"""Raised, covered dark-green steel footbridges with stair flights (`overrides.json` -> `footbridges`).

Matches the real AB-2 <-> IT Canteen footbridge photography:
  - Terracotta-red brick bottom entrance steps transitioning into open-riser green steel stairs.
  - Dark forest-green steel frame, diagonal side truss struts, rails, and slender H-post piers.
  - Arched corrugated dark-grey metal canopy roof with pale steel soffit & smooth light-grey tile deck.
  - Horizontal 1st-floor side catwalk branching east from AB-2's stair landing into AB-2's colonnade.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

import campus_frame
import footbridges
from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba

DECK_THICKNESS_M = 0.28
RAIL_HEIGHTS_M = (0.55, 1.08)
RAIL_DEPTH_M = 0.10
STEP_RUN_M = 0.55
ROOF_POST_SPACING_M = 4.6
ROOF_HEIGHT_M = 2.50
ROOF_ARCH_M = 0.62
PIER_SPACING_M = 9.0
BALUSTER_SPACING_M = 0.34
TOWER_DEPTH_M = 1.7  # between the two braced frames of a trestle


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

        self.deck = srgb_hex_to_linear_rgba("#C2C2BC")
        self.tile_step = srgb_hex_to_linear_rgba("#CCCCC6")
        self.edge = srgb_hex_to_linear_rgba("#90928E")
        self.green = srgb_hex_to_linear_rgba("#2F6B48")
        self.green_dark = srgb_hex_to_linear_rgba("#224E34")
        self.metal_roof = srgb_hex_to_linear_rgba("#858D92")
        self.metal_soffit = srgb_hex_to_linear_rgba("#A2A8AC")
        self.brick = srgb_hex_to_linear_rgba("#9C4A3B")
        self.brick_top = srgb_hex_to_linear_rgba("#AD5A49")
        self.bin_green = srgb_hex_to_linear_rgba("#2C7A3F")
        self.bin_dark = srgb_hex_to_linear_rgba("#1C4727")

    def quad(self, pts: list[tuple[float, float, float]], rgba) -> None:
        ox, oy, oz = self.offset
        verts = [self.bm.verts.new((x - ox, y - oy, z - oz)) for x, y, z in pts]
        add_quad_vc(self.bm, self.col, verts[0], verts[1], verts[2], verts[3], rgba)

    def post(self, x: float, y: float, z0: float, z1: float, half: float, rgba, rot: float = 0.0) -> None:
        add_box_vc(self.bm, self.col, x, y, z0, z1, half, half, rgba, rot_rad=rot, offset_xyz=self.offset)

    def strut(
        self,
        ax: float, ay: float, az: float,
        bx: float, by: float, bz: float,
        w: float, rgba,
    ) -> None:
        """Thin angled steel strut bar between two 3D points."""
        dx, dy = bx - ax, by - ay
        hlen = max(1e-4, math.hypot(dx, dy))
        nx, ny = -dy / hlen * w, dx / hlen * w
        hw = w
        self.quad([(ax + nx, ay + ny, az - hw), (bx + nx, by + ny, bz - hw), (bx + nx, by + ny, bz + hw), (ax + nx, ay + ny, az + hw)], rgba)
        self.quad([(bx - nx, by - ny, bz - hw), (ax - nx, ay - ny, az - hw), (ax - nx, ay - ny, az + hw), (bx - nx, by - ny, bz + hw)], rgba)
        self.quad([(ax - nx, ay - ny, az + hw), (ax + nx, ay + ny, az + hw), (bx + nx, by + ny, bz + hw), (bx - nx, by - ny, bz + hw)], rgba)
        self.quad([(ax + nx, ay + ny, az - hw), (ax - nx, ay - ny, az - hw), (bx - nx, by - ny, bz - hw), (bx + nx, by + ny, bz - hw)], rgba)

    @staticmethod
    def sides(p: tuple[float, float], tx: float, ty: float, half: float):
        """(right edge, left edge) points either side of the centre line."""
        return (p[0] + ty * half, p[1] - tx * half), (p[0] - ty * half, p[1] + tx * half)

    def slab(self, ea, eb, za: float, zb: float, side_rgba=None) -> None:
        """Deck or stringer slab between two (right, left) edge pairs."""
        (r0, l0), (r1, l1) = ea, eb
        ba, bb = za - DECK_THICKNESS_M, zb - DECK_THICKNESS_M
        sr = side_rgba if side_rgba is not None else self.green_dark
        self.quad([(*r0, za), (*r1, zb), (*l1, zb), (*l0, za)], self.deck)
        self.quad([(*l0, ba), (*l1, bb), (*r1, bb), (*r0, ba)], self.green_dark)
        self.quad([(*r0, ba), (*r1, bb), (*r1, zb), (*r0, za)], sr)
        self.quad([(*l1, bb), (*l0, ba), (*l0, za), (*l1, zb)], sr)

    def _rail_span(self, p0, p1, za: float, zb: float) -> None:
        for h in RAIL_HEIGHTS_M:
            lo0, lo1 = za + h - RAIL_DEPTH_M, zb + h - RAIL_DEPTH_M
            self.quad([(*p0, lo0), (*p1, lo1), (*p1, zb + h), (*p0, za + h)], self.green)
            self.quad([(*p1, lo1), (*p0, lo0), (*p0, za + h), (*p1, zb + h)], self.green)
        span = math.dist(p0, p1)
        bars = int(span // BALUSTER_SPACING_M)
        if bars > 0:
            ux, uy = (p1[0] - p0[0]) / span * 0.022, (p1[1] - p0[1]) / span * 0.022
        for i in range(1, bars):  # upright rail bars, seen from both sides
            f = i / bars
            x, y = p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f
            z = za + (zb - za) * f
            bar = [(x - ux, y - uy, z + 0.06), (x + ux, y + uy, z + 0.06),
                   (x + ux, y + uy, z + RAIL_HEIGHTS_M[-1]), (x - ux, y - uy, z + RAIL_HEIGHTS_M[-1])]
            self.quad(bar, self.green)
            self.quad(bar[::-1], self.green)
        posts = max(1, int(span // 2.2))
        for i in range(posts + 1):
            f = i / posts
            z = za + (zb - za) * f
            self.post(p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f,
                      z - 0.05, z + RAIL_HEIGHTS_M[-1], 0.055, self.green)

    def railings(self, ea, eb, za: float, zb: float, right_gap: tuple[float, float] | None = None) -> None:
        for side_idx, (p0, p1) in enumerate(zip(ea, eb)):
            if side_idx == 0 and right_gap is not None:
                g0, g1 = max(0.05, right_gap[0]), min(0.95, right_gap[1])
                if g0 < g1:
                    q0 = (p0[0] + (p1[0] - p0[0]) * g0, p0[1] + (p1[1] - p0[1]) * g0)
                    q1 = (p0[0] + (p1[0] - p0[0]) * g1, p0[1] + (p1[1] - p0[1]) * g1)
                    self._rail_span(p0, q0, za, za + (zb - za) * g0)
                    self._rail_span(q1, p1, za + (zb - za) * g1, zb)
                    continue
            self._rail_span(p0, p1, za, zb)

    def stairs(
        self, a, b, za: float, zb: float, brick_head_m: float = 0.0, right_gap: tuple[float, float] | None = None,
    ) -> None:
        """Flight of steps from a to b with optional terracotta-brick lower flight & green steel rails."""
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        count = max(2, int(round(length / STEP_RUN_M)))
        ea, eb = self.sides(a, tx, ty, self.half), self.sides(b, tx, ty, self.half)
        self.slab(ea, eb, za - 0.10, zb - 0.10, side_rgba=self.green)
        brick_steps = int(round(brick_head_m / STEP_RUN_M)) if brick_head_m > 0 else 0
        for i in range(count):
            f0, f1 = i / count, (i + 1) / count
            p0 = (a[0] + (b[0] - a[0]) * f0, a[1] + (b[1] - a[1]) * f0)
            p1 = (a[0] + (b[0] - a[0]) * f1, a[1] + (b[1] - a[1]) * f1)
            z = za + (zb - za) * (f1 if zb > za else f0)
            r0, l0 = self.sides(p0, tx, ty, self.half - 0.08)
            r1, l1 = self.sides(p1, tx, ty, self.half - 0.08)
            is_brick = i < brick_steps
            tread_col = self.brick_top if is_brick else self.tile_step
            riser_col = self.brick if is_brick else self.edge
            self.quad([(*r0, z), (*r1, z), (*l1, z), (*l0, z)], tread_col)
            low = z - abs(zb - za) / count
            edge_r, edge_l = (r0, l0) if zb > za else (r1, l1)
            if zb > za:
                self.quad([(*edge_l, low), (*edge_r, low), (*edge_r, z), (*edge_l, z)], riser_col)
            else:
                self.quad([(*edge_r, low), (*edge_l, low), (*edge_l, z), (*edge_r, z)], riser_col)
        self.railings(ea, eb, za, zb, right_gap=right_gap)
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        self.pier(mid, tx, ty, (za + zb) / 2.0 - DECK_THICKNESS_M - 0.08, slope=(zb - za) / length)

    def ab2_side_catwalk(self, level: float, z_start: float) -> None:
        """Horizontal 1st-floor green steel walkway linking AB-2 stair landing east into AB-2 colonnade."""
        a, b = self.bridge.points[0], self.bridge.points[1]
        mlen = max(1e-4, math.dist(a, b))
        mtx, mty = (b[0] - a[0]) / mlen, (b[1] - a[1]) / mlen
        z_target = z_start + 3.65
        frac = max(0.25, min(0.75, (z_target - z_start) / max(0.5, level - z_start)))
        # Start cleanly at the right (east) outer edge of the main stair so railings never intersect
        sx = a[0] + (b[0] - a[0]) * frac + mty * (self.half - 0.04)
        sy = a[1] + (b[1] - a[1]) * frac - mtx * (self.half - 0.04)
        # Run east along +u into AB-2 EAST_CORRIDOR west face (u = 2.5)
        su, sv = campus_frame.xy_to_uv(sx, sy)
        ex, ey = campus_frame.uv_to_xy(2.6, sv)
        dx, dy = ex - sx, ey - sy
        slen = math.hypot(dx, dy)
        if slen < 1.2:
            return
        tx, ty = dx / slen, dy / slen
        ea = self.sides((sx, sy), tx, ty, 0.90)
        eb = self.sides((ex, ey), tx, ty, 0.90)
        self.slab(ea, eb, z_target, z_target, side_rgba=self.green)
        self.railings(ea, eb, z_target, z_target)

    def level_span(self, index: int, z: float) -> None:
        """Flat deck from points[index] to the next point, mitred into its neighbours at turns."""
        ea = self.bridge.vertex_sides(index, self.half)
        eb = self.bridge.vertex_sides(index + 1, self.half)
        self.slab(ea, eb, z, z, side_rgba=self.green)
        self.railings(ea, eb, z, z)
        if self.bridge.roof:
            self.arched_roof(index, z)

    def arched_roof(self, index: int, z: float) -> None:
        """Arched corrugated metal canopy on dark-green steel posts & diagonal V-trusses."""
        a, b = self.bridge.points[index], self.bridge.points[index + 1]
        length = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        first, last = index == 1, index + 1 == len(self.bridge.points) - 2
        bays = max(1, int(round(length / ROOF_POST_SPACING_M)))
        eave = z + ROOF_HEIGHT_M

        post_stations: list[tuple[tuple[float, float], tuple[float, float]]] = []
        for i in range(bays + 1):
            f = i / bays
            p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            if i in (0, bays):
                sides = self.bridge.vertex_sides(index + (i == bays), self.half - 0.05)
            else:
                sides = self.sides(p, tx, ty, self.half - 0.05)
            post_stations.append(sides)
            if i > 0 or first:
                for side in sides:
                    self.post(*side, z, eave, 0.075, self.green, rot=math.atan2(ty, tx))
                # Overhead transverse green steel tie beam
                self.strut(*sides[0], eave - 0.06, *sides[1], eave - 0.06, 0.06, self.green)

        # Diagonal side truss braces matching IRL Photo 2 interior
        for (r0, l0), (r1, l1) in zip(post_stations[:-1], post_stations[1:]):
            rm = (0.5 * (r0[0] + r1[0]), 0.5 * (r0[1] + r1[1]))
            lm = (0.5 * (l0[0] + l1[0]), 0.5 * (l0[1] + l1[1]))
            self.strut(*r0, z + 0.10, *rm, eave - 0.08, 0.045, self.green)
            self.strut(*rm, eave - 0.08, *r1, z + 0.10, 0.045, self.green)
            self.strut(*l0, z + 0.10, *lm, eave - 0.08, 0.045, self.green)
            self.strut(*lm, eave - 0.08, *l1, z + 0.10, 0.045, self.green)

        # Curved 3-panel barrel-vault metal roof canopy + inner soffit
        eave_half = self.half + 0.42
        crown_half = self.half * 0.48
        if first:
            a = (a[0] - tx * 0.45, a[1] - ty * 0.45)
            r0, l0 = self.sides(a, tx, ty, eave_half)
            rc0, lc0 = self.sides(a, tx, ty, crown_half)
        else:
            r0, l0 = self.bridge.vertex_sides(index, eave_half)
            rc0, lc0 = self.bridge.vertex_sides(index, crown_half)
        if last:
            b = (b[0] + tx * 0.45, b[1] + ty * 0.45)
            r1, l1 = self.sides(b, tx, ty, eave_half)
            rc1, lc1 = self.sides(b, tx, ty, crown_half)
        else:
            r1, l1 = self.bridge.vertex_sides(index + 1, eave_half)
            rc1, lc1 = self.bridge.vertex_sides(index + 1, crown_half)

        z_arch = eave + ROOF_ARCH_M
        panels = (
            ((r0, eave), (r1, eave), (rc1, z_arch), (rc0, z_arch)),
            ((rc0, z_arch), (rc1, z_arch), (lc1, z_arch), (lc0, z_arch)),
            ((lc0, z_arch), (lc1, z_arch), (l1, eave), (l0, eave)),
        )
        for (p0, z0), (p1, z1), (p2, z2), (p3, z3) in panels:
            self.quad([(*p0, z0), (*p1, z1), (*p2, z2), (*p3, z3)], self.metal_roof)
            self.quad([(*p3, z3 - 0.05), (*p2, z2 - 0.05), (*p1, z1 - 0.05), (*p0, z0 - 0.05)], self.metal_soffit)

    def pier(self, p: tuple[float, float], tx: float, ty: float, z_top: float, slope: float = 0.0) -> None:
        """Braced steel trestle on concrete footing blocks. `slope` follows a stair flight's pitch."""
        if z_top - (self.terrain.sample(*p) - 1.0) < 1.6:
            return
        rot = math.atan2(ty, tx)
        frames = []
        for offset in (-TOWER_DEPTH_M / 2.0, TOWER_DEPTH_M / 2.0):
            centre = (p[0] + tx * offset, p[1] + ty * offset)
            top = z_top + slope * offset
            legs = []
            for leg in self.sides(centre, tx, ty, self.half * 0.82):
                ground = self.terrain.sample(*leg)
                self.post(*leg, ground - 0.4, ground + 0.55, 0.27, self.edge, rot=rot)  # concrete block
                self.post(*leg, ground + 0.5, top, 0.085, self.green, rot=rot)
                legs.append((leg, ground + 0.6))
            (r, zr), (l, zl) = legs
            self.strut(*r, top - 0.15, *l, top - 0.15, 0.09, self.green_dark)
            if top - zr > 1.0:
                self.strut(*r, zr, *l, top - 0.3, 0.05, self.green)
                self.strut(*l, zl, *r, top - 0.3, 0.05, self.green)
            frames.append((legs, top))
        (front, top_a), (back, top_b) = frames
        for (a, za), (b, zb) in zip(front, back):  # side bracing between the two frames
            if min(top_a - za, top_b - zb) > 1.0:
                self.strut(*a, za, *b, top_b - 0.3, 0.045, self.green)
                self.strut(*b, zb, *a, top_a - 0.3, 0.045, self.green)

    def raised_piers(self, level: float) -> None:
        fractions = self.bridge.vertex_fractions()
        start, end = fractions[1] * self.bridge.length, fractions[-2] * self.bridge.length
        bays = max(1, int(math.ceil((end - start) / PIER_SPACING_M)))
        for i in range(bays + 1):
            s = start + (end - start) * i / bays
            x, y, tx, ty = self.bridge.point_at(s / self.bridge.length)
            self.pier((x, y), tx, ty, level - DECK_THICKNESS_M)

    def _add_trash_bin(self, x: float, y: float) -> None:
        z = self.terrain.sample(x, y)
        add_box_vc(self.bm, self.col, x, y, z, z + 0.78, 0.24, 0.24, self.bin_green, self.bin_dark, offset_xyz=self.offset)
        add_box_vc(self.bm, self.col, x, y, z + 0.78, z + 1.02, 0.24, 0.24, self.bin_green, self.bin_green, offset_xyz=self.offset)

    def build(self) -> None:
        bridge, points = self.bridge, self.bridge.points
        level = bridge.deck_level(self.terrain.sample)
        z_start = bridge.deck_height(0.0, self.terrain.sample)
        z_end = bridge.deck_height(1.0, self.terrain.sample)
        has_catwalk = bridge.id == "footbridge/ab2-it-canteen"
        cat_frac = max(0.25, min(0.75, 3.65 / max(0.5, level - z_start)))
        cat_gap = (cat_frac - 0.09, cat_frac + 0.09) if has_catwalk else None
        self.stairs(points[0], points[1], z_start, level, brick_head_m=1.65, right_gap=cat_gap)
        if has_catwalk:
            self.ab2_side_catwalk(level, z_start)
            # Grounded stone landing pad strictly south of P0 (flush at f=0, zero step overlap) -> AB-2 colonnade
            a0, b0 = points[0], points[1]
            mlen = max(1e-4, math.dist(a0, b0))
            mtx, mty = (b0[0] - a0[0]) / mlen, (b0[1] - a0[1]) / mlen
            ax = a0[0] - mtx * 1.15
            ay = a0[1] - mty * 1.15
            bx, by = campus_frame.uv_to_xy(2.6, campus_frame.xy_to_uv(ax, ay)[1])
            slen = max(1.0, math.hypot(bx - ax, by - ay))
            tx, ty = (bx - ax) / slen, (by - ay) / slen
            pad_start = (ax - tx * 1.25, ay - ty * 1.25)
            ea = self.sides(pad_start, tx, ty, 1.15)
            eb = self.sides((bx, by), tx, ty, 1.15)
            za = z_start
            zb = max(z_start - 0.05, self.terrain.sample(bx, by) + 0.14)
            self.slab(ea, eb, za, zb, side_rgba=self.edge)
        for index in range(1, len(points) - 2):
            self.level_span(index, level)
        z_end_flush = max(z_end, self.terrain.sample(*points[-1]) + 0.25)
        self.stairs(points[-2], points[-1], level, z_end_flush)
        self.raised_piers(level)
        # Green hooded trash bin beside canteen stair foot (clear of AB-3 path landing)
        self._add_trash_bin(points[-1][0] - 0.6, points[-1][1] - 1.95)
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
