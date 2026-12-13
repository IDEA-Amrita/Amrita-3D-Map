"""Real-life courtyards & divided avenue around AB-2 and Central Library.

Rebuilds the three user-annotated open corridors to match on-campus photography:
  1. Gap 1 (AB-2 south gap): wall-to-wall grey interlocking pavers with terracotta-rose
     brick stripe/chevron accents and centerline shade trees in square soil pits.
  2. Gap 2 (AB-2 north-middle gap): interlocking grey paver court meeting the east road
     flush (road stub trimmed in config/roads), centerline curbed soil tree pits with shade
     trees, and the north-side cream-and-terracotta crenelated planter wall with trees behind.
  3. Gap 3 (AB-2 north wing <-> Central Library backside): full-width divided asphalt
     avenue with a rounded-end stone-curbed green median planter island, tall canopy
     trees, end bollard lamps, Library north paver apron, and AB-2 veranda steps & palms.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from campus_frame import FRAME_ROT_RAD, rect_uv, ring_to_xy, uv_to_xy
from hero_models.geom_helpers import (
    add_box_vc,
    add_quad_vc,
    add_tri_vc,
    srgb_hex_to_linear_rgba,
)

# Ground & architectural colors matched from IRL site photos + campus road palette
PAVER_LIGHT_HEX = "#BDBAB4"
PAVER_COURT_HEX = "#B5B2AC"
PAVER_BORDER_HEX = "#8C8982"
BRICK_STRIPE_HEX = "#B86862"
SOIL_HEX = "#6E5844"
CURB_STONE_HEX = "#8A8780"
CURB_TOP_HEX = "#AEABA3"
RETAIN_WALL_HEX = "#EFE8DC"
RETAIN_CAP_HEX = "#B8593B"
AVENUE_ASPHALT_HEX = "#9EA4AB"
MEDIAN_STONE_HEX = "#78736D"
MEDIAN_COPING_HEX = "#C8C3BA"
MEDIAN_GRASS_HEX = "#5F8F40"
STEP_RISER_HEX = "#C4C0B8"
STEP_TREAD_HEX = "#D6D2CA"
LAMP_POST_HEX = "#34383E"
LAMP_GLOBE_HEX = "#F4ECD8"


class _CourtyardBuilder:
    """Terrain-conforming UV mesh builder in `campus_frame` coordinates."""

    def __init__(self, context: dict[str, Any]) -> None:
        self.terrain = context["terrain"]
        self.colliders = context["solid_colliders"]
        self.hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")

    def _rgba(self, hex_col: str) -> tuple[float, float, float, float]:
        return srgb_hex_to_linear_rgba(hex_col)

    def _z(self, u: float, v: float) -> float:
        x, y = uv_to_xy(u, v)
        return self.terrain.sample(x, y)

    def _vert_uv(self, u: float, v: float, lift: float, fixed_z: float | None = None) -> bmesh.types.BMVert:
        x, y = uv_to_xy(u, v)
        z = fixed_z if fixed_z is not None else self.terrain.sample(x, y) + lift
        return self.bm.verts.new((x, y, z))

    def quad_uv(
        self,
        pts_uv: tuple[tuple[float, float], ...],
        lift: float,
        hex_col: str,
        fixed_z: float | None = None,
    ) -> None:
        verts = [self._vert_uv(u, v, lift, fixed_z) for u, v in pts_uv]
        add_quad_vc(self.bm, self.col, verts[0], verts[1], verts[2], verts[3], self._rgba(hex_col))

    def draped_grid(
        self,
        u_stops: tuple[float, ...] | list[float],
        v_stops: tuple[float, ...] | list[float],
        lift: float,
        hex_col: str,
        u_lift_fn: Any = None,
    ) -> None:
        rgba = self._rgba(hex_col)
        grid: list[list[bmesh.types.BMVert]] = []
        for u in u_stops:
            z_off = u_lift_fn(u) if u_lift_fn is not None else lift
            row = [self._vert_uv(u, v, z_off) for v in v_stops]
            grid.append(row)
        for i in range(len(u_stops) - 1):
            for j in range(len(v_stops) - 1):
                add_quad_vc(self.bm, self.col, grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1], rgba)

    def strip_u(
        self,
        u_stops: tuple[float, ...] | list[float],
        v0: float,
        v1: float,
        lift: float,
        hex_col: str,
    ) -> None:
        self.draped_grid(u_stops, (v0, v1), lift, hex_col)

    def strip_v(
        self,
        u0: float,
        u1: float,
        v_stops: tuple[float, ...] | list[float],
        lift: float,
        hex_col: str,
    ) -> None:
        self.draped_grid((u0, u1), v_stops, lift, hex_col)

    def box_uv(
        self,
        u0: float,
        u1: float,
        v0: float,
        v1: float,
        z0: float,
        z1: float,
        wall_hex: str,
        cap_hex: str | None = None,
    ) -> None:
        cx, cy = uv_to_xy(0.5 * (u0 + u1), 0.5 * (v0 + v1))
        add_box_vc(
            self.bm,
            self.col,
            cx,
            cy,
            z0,
            z1,
            0.5 * abs(u1 - u0),
            0.5 * abs(v1 - v0),
            self._rgba(wall_hex),
            self._rgba(cap_hex or wall_hex),
            rot_rad=FRAME_ROT_RAD,
        )

    def add_tree(self, u: float, v: float, ttype: int, scale_rng: tuple[float, float], shade: int) -> None:
        x, y = uv_to_xy(u, v)
        self.hand_trees.append((x, y, ttype, scale_rng, shade))

    def keep_clear_uv(self, u0: float, u1: float, v0: float, v1: float, margin: float = 0.8) -> None:
        ring = ring_to_xy(rect_uv(u0, u1, v0, v1))
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        self.colliders.append(((min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin), [ring]))

    def build_gap1_south_court(self) -> None:
        """Gap 1: grey pavers + terracotta-rose brick stripes/chevrons + large centerline shade trees."""
        u_stops = (-30.2, -24.0, -18.0, -12.0, -6.0, 0.0, 5.0, 9.4, 10.8, 11.7)
        v_stops = (-34.6, -31.8, -29.25, -26.7, -23.9)

        def _g1_lift(u: float) -> float:
            # Tuck outer east edge cleanly underneath the +0.23m N-S asphalt seam (zero raised lip)
            if u <= 9.8:
                return 0.252
            if u <= 10.8:
                return 0.252 - 0.016 * ((u - 9.8) / 1.0)
            return 0.236 - 0.031 * min(1.0, (u - 10.8) / 0.9)

        self.draped_grid(u_stops, v_stops, 0.252, PAVER_LIGHT_HEX, u_lift_fn=_g1_lift)

        # Two continuous W-E rose-brick runner bands ending cleanly at u=10.5 inside the N-S seam
        u_stripes = (-29.2, -24.0, -18.0, -12.0, -6.0, 0.0, 5.0, 9.4, 10.5)
        self.strip_u(u_stripes, -32.45, -32.02, 0.262, BRICK_STRIPE_HEX)
        self.strip_u(u_stripes, -26.48, -26.05, 0.262, BRICK_STRIPE_HEX)

        # Interior transverse brick bands dividing bays (kept inside u <= 5.5 so road mouth stays open)
        for u_mid in (-23.0, -14.5, -6.0, 2.5):
            self.strip_v(u_mid - 0.22, u_mid + 0.22, (-34.0, -31.5, -29.25, -27.0, -24.5), 0.263, BRICK_STRIPE_HEX)

        # Clean single-angle V-chevron brick arms at east entrance bay (no overlapping X spikes)
        for v_wall, v_apex in ((-33.75, -32.45), (-24.75, -26.05)):
            self.quad_uv(((5.0, v_wall), (5.45, v_wall), (7.95, v_apex), (7.50, v_apex)), 0.264, BRICK_STRIPE_HEX)
            self.quad_uv(((7.50, v_apex), (7.95, v_apex), (10.35, v_wall), (9.90, v_wall)), 0.264, BRICK_STRIPE_HEX)

        # Flush square tree pits + 4 lush wide-canopy shade trees down centerline
        for idx, u_tree in enumerate((-21.0, -13.0, -5.0, 3.0)):
            self.draped_grid((u_tree - 0.85, u_tree + 0.85), (-30.10, -28.40), 0.262, PAVER_BORDER_HEX)
            self.draped_grid((u_tree - 0.65, u_tree + 0.65), (-29.90, -28.60), 0.270, SOIL_HEX)
            self.add_tree(u_tree, -29.25, 1, (1.00, 1.14), (0, 1, 2, 1)[idx])

        self.keep_clear_uv(-30.2, 11.7, -34.6, -23.9, margin=0.8)

    def build_gap2_middle_court(self) -> None:
        """Gap 2: full grey paver court (no dead-end road), centerline curbed pits, north planter wall."""
        u_stops = (-32.1, -26.0, -20.0, -14.0, -6.0, 0.0, 5.0, 8.0, 9.4, 10.3)
        v_stops = (12.0, 12.9, 15.0, 19.0, 23.0, 27.0, 29.0, 31.0, 32.0, 33.0)

        def _g2_lift(u: float) -> float:
            if u > 9.4:
                return 0.240 - 0.012 * min(1.0, (u - 9.4) / 0.9)
            return 0.240

        self.draped_grid(u_stops, (12.9, 15.0, 19.0, 23.0, 27.0, 29.0, 31.0), 0.240, PAVER_COURT_HEX, u_lift_fn=_g2_lift)
        # NE pocket south of EAST_CORRIDOR & SE pocket east of east-courtyard wing (aligned to same break stops)
        self.draped_grid((2.4, 5.0, 8.0, 9.4, 10.3), (31.0, 32.0, 33.0), 0.240, PAVER_COURT_HEX, u_lift_fn=_g2_lift)
        self.draped_grid((2.9, 6.2, 8.0, 9.4, 10.6), (2.0, 7.5, 12.0, 12.95), 0.240, PAVER_COURT_HEX, u_lift_fn=_g2_lift)

        # Subtle darker grey plinth apron along south building wall
        self.strip_u((-31.6, -24.0, -16.0, -6.0, 0.0, 2.9), 12.95, 13.55, 0.250, PAVER_BORDER_HEX)

        # 5 centerline rectangular curbed soil beds + lush canopy trees sized cleanly for 7m spacing
        for idx, u_center in enumerate((-24.5, -17.5, -10.5, -3.5, 3.5)):
            zc = self._z(u_center, 21.7)
            u0, u1 = u_center - 2.1, u_center + 2.1
            v0, v1 = 20.3, 23.1
            rim = 0.24
            for bu0, bu1, bv0, bv1 in (
                (u0, u1, v0, v0 + rim),
                (u0, u1, v1 - rim, v1),
                (u0, u0 + rim, v0 + rim, v1 - rim),
                (u1 - rim, u1, v0 + rim, v1 - rim),
            ):
                self.box_uv(bu0, bu1, bv0, bv1, zc + 0.14, zc + 0.48, CURB_STONE_HEX, CURB_TOP_HEX)
            self.draped_grid((u0 + rim, u1 - rim), (v0 + rim, v1 - rim), 0.30, SOIL_HEX)
            self.add_tree(u_center, 21.7, 1, (1.00, 1.14), (1, 0, 2, 1, 0)[idx])

        # North-side stepped cream-and-terracotta crenelated retaining planter wall (IRL Photo 2 right side)
        wall_u = (-30.0, -25.5, -21.0, -16.5, -12.0, -7.5, -3.0, 2.4)
        for ua, ub in zip(wall_u[:-1], wall_u[1:]):
            um = 0.5 * (ua + ub)
            zm = self._z(um, 29.3)
            # Lower terracotta skirting + upper cream stucco face + terracotta coping
            self.box_uv(ua, ub, 29.18, 29.58, zm + 0.12, zm + 0.38, RETAIN_CAP_HEX, RETAIN_CAP_HEX)
            self.box_uv(ua, ub, 29.18, 29.58, zm + 0.38, zm + 0.88, RETAIN_WALL_HEX, RETAIN_CAP_HEX)
            self.box_uv(ua, ub, 29.58, 30.95, zm + 0.12, zm + 0.72, SOIL_HEX, SOIL_HEX)

        # Evenly spaced square crenelated piers along the planter coping
        u_pier = -28.8
        while u_pier <= 1.6:
            zp = self._z(u_pier, 29.3)
            self.box_uv(u_pier - 0.24, u_pier + 0.24, 29.14, 29.62, zp + 0.88, zp + 1.24, RETAIN_WALL_HEX, RETAIN_CAP_HEX)
            u_pier += 2.5

        for idx, u_t in enumerate((-21.0, -11.5, -2.5)):
            self.add_tree(u_t, 29.75, 1, (0.36, 0.42), (0, 2, 1)[idx])

        self.keep_clear_uv(-32.1, 10.6, 2.0, 33.0, margin=0.8)

    def build_gap3_divided_avenue(self) -> None:
        """Gap 3: wide divided asphalt avenue, Library north paver apron, AB-2 veranda steps & stone median."""
        u_stops = (12.2, 15.0, 18.0, 22.0, 26.0, 32.0, 38.0, 44.0, 50.0, 56.0, 62.0, 68.0, 74.0, 80.0, 85.0)
        v_stops = (58.0, 60.5, 62.95, 65.25, 67.8, 70.1)

        def _ave_lift(u: float) -> float:
            # +0.325 clears underlying ROADS_Network (+0.23m) chord bow across v=56..72; tuck flush at west seam
            if u < 17.5:
                return 0.205 + 0.120 * max(0.0, (u - 12.2) / 5.3)
            return 0.325

        self.draped_grid(u_stops, v_stops, 0.325, AVENUE_ASPHALT_HEX, u_lift_fn=_ave_lift)

        # Gentle east transition funnel tapering from u=85.0 (+0.325) down flush under way/555808665 (+0.205 at u=91.5)
        for v_row_a, v_row_b in ((58.0, 61.5), (61.5, 64.1), (64.1, 67.2), (67.2, 70.1)):
            va_end = max(62.8, min(68.0, 65.4 + (v_row_a - 64.1) * 0.42))
            vb_end = max(62.8, min(68.0, 65.4 + (v_row_b - 64.1) * 0.42))
            verts = [
                self._vert_uv(85.0, v_row_a, 0.325),
                self._vert_uv(91.5, va_end, 0.205),
                self._vert_uv(91.5, vb_end, 0.205),
                self._vert_uv(85.0, v_row_b, 0.325),
            ]
            add_quad_vc(self.bm, self.col, verts[0], verts[1], verts[2], verts[3], self._rgba(AVENUE_ASPHALT_HEX))

        # Library north interlocking grey paver sidewalk apron + deep north lightwell slots (N-center recessed to v=48.5)
        lib_u = (15.5, 22.0, 30.0, 36.4, 40.9, 48.0, 56.4, 61.0, 68.0, 76.0, 85.2)
        self.draped_grid(lib_u, (54.5, 56.4, 58.1), 0.350, PAVER_LIGHT_HEX)
        self.draped_grid((40.9, 48.0, 56.4), (48.5, 51.5, 54.6), 0.350, PAVER_LIGHT_HEX)
        self.draped_grid((36.3, 41.0), (40.0, 48.0, 54.6), 0.340, PAVER_BORDER_HEX)
        self.draped_grid((56.3, 61.1), (40.0, 48.0, 54.6), 0.340, PAVER_BORDER_HEX)
        self.strip_u(lib_u, 57.95, 58.22, 0.356, PAVER_BORDER_HEX)
        for u_band in range(18, 85, 6):
            self.strip_v(u_band - 0.18, u_band + 0.18, (54.6, 56.4, 57.95), 0.360, BRICK_STRIPE_HEX)

        # AB-2 North Wing prominent sunlit 2-step concrete veranda apron (left side of IRL Photo 3)
        step_u = (9.3, 16.0, 24.0, 32.0, 40.0, 48.0, 56.0, 64.0, 72.0, 80.0, 85.5)
        self.strip_u(step_u, 70.05, 71.55, 0.46, STEP_TREAD_HEX)
        self.strip_u(step_u, 71.55, 73.05, 0.68, STEP_TREAD_HEX)
        for i in range(len(step_u) - 1):
            ua, ub = step_u[i], step_u[i + 1]
            za, zb = self._z(ua, 70.8), self._z(ub, 70.8)
            for v_edge, z_lo, z_hi in ((70.05, 0.30, 0.46), (71.55, 0.46, 0.68)):
                vf0 = self.bm.verts.new((*uv_to_xy(ua, v_edge), za + z_lo))
                vf1 = self.bm.verts.new((*uv_to_xy(ub, v_edge), zb + z_lo))
                vt1 = self.bm.verts.new((*uv_to_xy(ub, v_edge), zb + z_hi))
                vt0 = self.bm.verts.new((*uv_to_xy(ua, v_edge), za + z_hi))
                add_quad_vc(self.bm, self.col, vf0, vf1, vt1, vt0, self._rgba(STEP_RISER_HEX))

        # Central raised stone-curbed median planter island with semicircular ends (centered v=64.1)
        self._build_median_island(u0=19.5, u1=82.5, v_mid=64.1, half_w=1.15)

        # 8 tall spreading avenue rain trees along the central median island (clean clearance on 8m spacing)
        for idx, u_tree in enumerate((22.5, 30.5, 38.5, 46.5, 54.5, 62.5, 70.5, 78.5)):
            self.add_tree(u_tree, 64.1, 1, (1.20, 1.36), (0, 1, 2, 1, 0, 2, 1, 0)[idx])

        # 8 ornamental 1st-floor-height fan palms lining the outer step edge (clear of wall at v=73.0)
        for idx, u_palm in enumerate((16.5, 25.0, 33.5, 42.0, 50.5, 59.0, 67.5, 76.0)):
            self.add_tree(u_palm, 70.25, 0, (0.48, 0.56), idx % 3)

        self.keep_clear_uv(12.2, 87.5, 54.5, 73.1, margin=0.8)

    def _build_median_island(self, u0: float, u1: float, v_mid: float, half_w: float) -> None:
        """Build rounded-end stone-masonry median planter, top coping, green turf & end bollards."""
        n_arc = 7
        outer_uv: list[tuple[float, float]] = []
        inner_uv: list[tuple[float, float]] = []
        rim_in = max(0.25, half_w - 0.22)

        for i in range(n_arc + 1):
            ang = 0.5 * math.pi + math.pi * i / n_arc
            outer_uv.append((u0 + half_w * math.cos(ang), v_mid + half_w * math.sin(ang)))
            inner_uv.append((u0 + rim_in * math.cos(ang), v_mid + rim_in * math.sin(ang)))
        for u in range(int(u0) + 4, int(u1), 4):
            outer_uv.append((float(u), v_mid - half_w))
            inner_uv.append((float(u), v_mid - rim_in))
        for i in range(n_arc + 1):
            ang = -0.5 * math.pi + math.pi * i / n_arc
            outer_uv.append((u1 + half_w * math.cos(ang), v_mid + half_w * math.sin(ang)))
            inner_uv.append((u1 + rim_in * math.cos(ang), v_mid + rim_in * math.sin(ang)))
        for u in range(int(u1) - 4, int(u0), -4):
            outer_uv.append((float(u), v_mid + half_w))
            inner_uv.append((float(u), v_mid + rim_in))

        m = len(outer_uv)
        z_bases = [self._z(u, v) for u, v in outer_uv]
        v_out_bot = [self._vert_uv(u, v, 0.24, fixed_z=z + 0.24) for (u, v), z in zip(outer_uv, z_bases)]
        v_out_mid = [self._vert_uv(u, v, 0.72, fixed_z=z + 0.72) for (u, v), z in zip(outer_uv, z_bases)]
        v_out_top = [self._vert_uv(u, v, 0.82, fixed_z=z + 0.82) for (u, v), z in zip(outer_uv, z_bases)]
        v_in_top = [self._vert_uv(u, v, 0.82, fixed_z=z + 0.82) for (u, v), z in zip(inner_uv, z_bases)]
        v_in_turf = [self._vert_uv(u, v, 0.75, fixed_z=z + 0.75) for (u, v), z in zip(inner_uv, z_bases)]

        stone_col = self._rgba(MEDIAN_STONE_HEX)
        coping_col = self._rgba(MEDIAN_COPING_HEX)
        grass_col = self._rgba(MEDIAN_GRASS_HEX)

        for i in range(m):
            j = (i + 1) % m
            add_quad_vc(self.bm, self.col, v_out_bot[i], v_out_bot[j], v_out_mid[j], v_out_mid[i], stone_col)
            add_quad_vc(self.bm, self.col, v_out_mid[i], v_out_mid[j], v_out_top[j], v_out_top[i], coping_col)
            add_quad_vc(self.bm, self.col, v_out_top[i], v_out_top[j], v_in_top[j], v_in_top[i], coping_col)

        c_west = self._vert_uv(u0, v_mid, 0.75, fixed_z=self._z(u0, v_mid) + 0.75)
        c_east = self._vert_uv(u1, v_mid, 0.75, fixed_z=self._z(u1, v_mid) + 0.75)
        for i in range(n_arc):
            add_tri_vc(self.bm, self.col, (v_in_turf[i], v_in_turf[i + 1], c_west), grass_col)
        east_start = n_arc + 1 + len(range(int(u0) + 4, int(u1), 4))
        for i in range(east_start, east_start + n_arc):
            add_tri_vc(self.bm, self.col, (v_in_turf[i], v_in_turf[i + 1], c_east), grass_col)
        grass_u = [float(u0)] + [float(u) for u in range(int(u0) + 4, int(u1), 4)] + [float(u1)]
        self.draped_grid(grass_u, (v_mid - rim_in, v_mid + rim_in), 0.75, MEDIAN_GRASS_HEX)

        # Cream-and-terracotta end bollard lamps inside both rounded ends
        for u_lamp in (u0 - 0.15, u1 + 0.15):
            zl = self._z(u_lamp, v_mid) + 0.75
            self.box_uv(u_lamp - 0.22, u_lamp + 0.22, v_mid - 0.22, v_mid + 0.22, zl - 0.05, zl + 0.65, RETAIN_WALL_HEX, RETAIN_CAP_HEX)
            self.box_uv(u_lamp - 0.27, u_lamp + 0.27, v_mid - 0.27, v_mid + 0.27, zl + 0.65, zl + 0.79, RETAIN_CAP_HEX, RETAIN_CAP_HEX)
            self.box_uv(u_lamp - 0.05, u_lamp + 0.05, v_mid - 0.05, v_mid + 0.05, zl + 0.79, zl + 2.95, LAMP_POST_HEX, LAMP_POST_HEX)
            self.box_uv(u_lamp - 0.14, u_lamp + 0.14, v_mid - 0.14, v_mid + 0.14, zl + 2.95, zl + 3.22, LAMP_GLOBE_HEX, LAMP_POST_HEX)

    def finish(self, context: dict[str, Any]) -> bpy.types.Object:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("STATIC_AB2Courtyards")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mat = context.get("mat_road_network") or context["mat_body"]
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def build_hero(context: dict[str, Any]) -> None:
    """Build AB-2 courtyard paving/walls and Central Library backside divided avenue."""
    builder = _CourtyardBuilder(context)
    builder.build_gap1_south_court()
    builder.build_gap2_middle_court()
    builder.build_gap3_divided_avenue()
    builder.finish(context)
