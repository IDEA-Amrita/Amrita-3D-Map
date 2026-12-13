"""IT Canteen courtyard, Y-fork granite footpath & AB-3 <-> IT Canteen road + parallel path.

Matches Photos 5, 6, and 7:
  - Compacted red-earth front yard & triangular Y-fork island framed cleanly by green lawn flanks.
  - Non-crossing Y-fork curbed granite-slab paths enclosing the boulder & linking AB-2 footbridge.
  - Clean filleted AB-3 <-> IT Canteen grey stone east curb, zebra crossing, parallel granite footpath
    joining cleanly at the pool-connector south edge, lamp poles with arms, and spaced Ashoka cones.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models import HERO_IT_CANTEEN_ID
from hero_models.geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_quad_vc,
    add_tri_vc,
    srgb_hex_to_linear_rgba,
)
from hero_models.it_canteen_hero import frame_from_hall_ring

RED_EARTH_HEX = "#B4846A"
GRANITE_SLAB_HEX = "#B4B0A8"
STONE_CURB_HEX = "#7F7B75"
STONE_COPING_HEX = "#9C9890"
BOULDER_HEX = "#4B4742"
BOULDER_TOP_HEX = "#5E5952"
TABLE_WOOD_HEX = "#A06852"
SIGN_WHITE_HEX = "#F0EDE6"
SIGN_POST_HEX = "#2B3036"
BENCH_WOOD_HEX = "#8F593D"
BIN_GREEN_HEX = "#2C7A3F"
ZEBRA_WHITE_HEX = "#ECEAE4"
POLE_GREY_HEX = "#B8BCBF"
ASHOKA_DARK_HEX = "#2F5931"
ASHOKA_LIGHT_HEX = "#3B683A"
TRUNK_HEX = "#5C4938"

# Courtyard tree spots in Canteen UV frame (kept open across center Y-fork island & clear of bridge)
COURTYARD_TREES_UV: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    (9.5, -18.5, 0, (0.95, 1.08)),    # Signature Bismarck/fan palm behind SW tables (Photo 5)
    (21.5, -20.5, 1, (0.70, 0.84)),   # Outer south lawn edge (clear of bridge stairs)
    (20.5, -3.2, 1, (0.24, 0.30)),    # Small 1.2m sapling inside triangular island (Photo 6)
    (24.0, 14.5, 1, (0.74, 0.88)),    # North-right perimeter shade
    (16.0, 17.5, 1, (0.72, 0.86)),
    (-13.5, 12.0, 1, (0.85, 1.05)),   # West back perimeter
    (-14.0, -4.0, 1, (0.85, 1.05)),
    (-13.5, -16.0, 1, (0.85, 1.05)),
    (0.0, -23.0, 1, (0.82, 0.98)),
)

# AB-3 <-> IT Canteen road spine (`way/380702781`) in world Blender XY (south -> north)
AB3_ROAD_XY: tuple[tuple[float, float], ...] = (
    (-262.6, 263.6),
    (-257.0, 265.0),
    (-245.0, 258.3),
    (-219.7, 294.7),
    (-234.7, 357.4),
)  # north of here the road is the re-drawn straight run of `config.PATH_FILLET` (black/yellow dashed curbs)


class _SiteBuilder:
    def __init__(self, context: dict[str, Any], frame: Any) -> None:
        self.terrain = context["terrain"]
        self.colliders = context["solid_colliders"]
        self.hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
        self.frame = frame
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")

    def _rgba(self, hex_col: str):
        return srgb_hex_to_linear_rgba(hex_col)

    def _v_xy(self, x: float, y: float, lift: float) -> bmesh.types.BMVert:
        return self.bm.verts.new((x, y, self.terrain.sample(x, y) + lift))

    def _v_uv(self, u: float, v: float, lift: float) -> bmesh.types.BMVert:
        return self._v_xy(*self.frame.to_xy(u, v), lift)

    def draped_poly_uv(self, ring_uv: list[tuple[float, float]], lift: float, hex_col: str) -> None:
        """Emit a flat fan-subdivided terrain-draped polygon around its centroid."""
        cu = sum(p[0] for p in ring_uv) / len(ring_uv)
        cv = sum(p[1] for p in ring_uv) / len(ring_uv)
        vc = self._v_uv(cu, cv, lift)
        ring_v = [self._v_uv(u, v, lift) for u, v in ring_uv]
        rgba = self._rgba(hex_col)
        n = len(ring_v)
        for i in range(n):
            j = (i + 1) % n
            add_tri_vc(self.bm, self.col, (ring_v[i], ring_v[j], vc), rgba)

    def draped_grid_uv(self, u_stops: list[float], v_stops: list[float], lift: float, hex_col: str) -> None:
        rgba = self._rgba(hex_col)
        grid = [[self._v_uv(u, v, lift) for v in v_stops] for u in u_stops]
        for i in range(len(u_stops) - 1):
            for j in range(len(v_stops) - 1):
                add_quad_vc(self.bm, self.col, grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1], rgba)

    def keep_clear_ring(self, ring_xy: list[tuple[float, float]], margin: float = 1.4) -> None:
        xs, ys = [p[0] for p in ring_xy], [p[1] for p in ring_xy]
        self.colliders.append(((min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin), [ring_xy]))

    def curb_chain_xy(self, pts_xy: list[tuple[float, float]], lift: float, curb_h: float, closed: bool = False) -> None:
        """Emit a crisp stone curb strip along an open or closed 2D centerline (zero overlapping stubs)."""
        rgba_curb = self._rgba(STONE_CURB_HEX)
        rgba_top = self._rgba(STONE_COPING_HEX)
        half_w = 0.11
        n = len(pts_xy)
        segs = n if closed else n - 1
        norms = [_miter_normal_xy(pts_xy, i, closed=closed) for i in range(n)]
        for i in range(segs):
            j = (i + 1) % n
            ax, ay = pts_xy[i]
            bx, by = pts_xy[j]
            anx, any_ = norms[i]
            bnx, bny_ = norms[j]
            r0 = (ax + anx * half_w, ay + any_ * half_w)
            l0 = (ax - anx * half_w, ay - any_ * half_w)
            r1 = (bx + bnx * half_w, by + bny_ * half_w)
            l1 = (bx - bnx * half_w, by - bny_ * half_w)
            tr0, tr1 = self._v_xy(*r0, lift + curb_h), self._v_xy(*r1, lift + curb_h)
            tl0, tl1 = self._v_xy(*l0, lift + curb_h), self._v_xy(*l1, lift + curb_h)
            br0, br1 = self._v_xy(*r0, lift - 0.05), self._v_xy(*r1, lift - 0.05)
            bl0, bl1 = self._v_xy(*l0, lift - 0.05), self._v_xy(*l1, lift - 0.05)
            add_quad_vc(self.bm, self.col, tr0, tr1, tl1, tl0, rgba_top)
            add_quad_vc(self.bm, self.col, br0, br1, tr1, tr0, rgba_curb)
            add_quad_vc(self.bm, self.col, tl0, tl1, bl1, bl0, rgba_curb)

    def path_ribbon_xy(
        self,
        pts_xy: list[tuple[float, float]],
        half_w: float,
        slab_lift: float,
        curb_h: float | None = None,
        add_curbs: bool = True,
    ) -> None:
        """Emit a smooth mitered granite paving ribbon, with optional left/right non-crossing curbs."""
        resampled = _resample_xy(pts_xy, step_m=3.0)
        rgba_slab = self._rgba(GRANITE_SLAB_HEX)
        norms = [_miter_normal_xy(resampled, i, closed=False) for i in range(len(resampled))]
        left_pts: list[tuple[float, float]] = []
        right_pts: list[tuple[float, float]] = []
        for (px, py), (nx, ny) in zip(resampled, norms):
            right_pts.append((px + nx * half_w, py + ny * half_w))
            left_pts.append((px - nx * half_w, py - ny * half_w))

        for i in range(len(resampled) - 1):
            vr0, vrb = self._v_xy(*right_pts[i], slab_lift), self._v_xy(*right_pts[i + 1], slab_lift)
            vlb, vl0 = self._v_xy(*left_pts[i + 1], slab_lift), self._v_xy(*left_pts[i], slab_lift)
            add_quad_vc(self.bm, self.col, vr0, vrb, vlb, vl0, rgba_slab)

        if add_curbs and curb_h is not None:
            self.curb_chain_xy(right_pts, slab_lift, curb_h, closed=False)
            self.curb_chain_xy(left_pts, slab_lift, curb_h, closed=False)

        wide = [(p[0] + n[0] * (half_w + 1.0), p[1] + n[1] * (half_w + 1.0)) for p, n in zip(resampled, norms)] + [
            (p[0] - n[0] * (half_w + 1.0), p[1] - n[1] * (half_w + 1.0)) for p, n in zip(resampled[::-1], norms[::-1])
        ]
        self.keep_clear_ring(wide, margin=0.2)

    def build_canteen_courtyard(self) -> None:
        """Build red-earth apron & Y-fork island, granite Y-fork paths, boulder, tables, sign & steps."""
        # 1. Compacted red-earth front yard (south-west table court + interior Y-fork triangle, grass outside)
        self.draped_grid_uv([8.0, 12.5, 17.5, 22.8], [-16.0, -10.5, -5.0, 0.5, 6.0, 11.5], 0.14, RED_EARTH_HEX)
        self.draped_poly_uv([(22.5, -14.8), (32.8, -4.0), (22.5, 5.2), (18.0, 0.0)], 0.14, RED_EARTH_HEX)
        yard_ring = self.frame.ring([(8.0, -18.5), (38.0, -18.5), (38.0, 16.5), (8.0, 16.5)])
        self.keep_clear_ring(yard_ring, margin=1.2)

        # 2. Granite-slab Y-fork paving ribbons (no overlapping curbs inside junctions!)
        # Stem from way/380702781 to fork apex (33.5, -4.0) + octagonal granite cap completely covering road terminal
        stem_xy = [self.frame.to_xy(*uv) for uv in ((42.6, -4.0), (33.5, -4.0))]
        self.path_ribbon_xy(stem_xy, half_w=1.22, slab_lift=0.25, add_curbs=False)
        cap_cx, cap_cy = -262.55, 263.57
        cap_ring = [(cap_cx + 2.75 * math.cos(math.tau * k / 10), cap_cy + 2.75 * math.sin(math.tau * k / 10)) for k in range(10)]
        vc_cap = self._v_xy(cap_cx, cap_cy, 0.245)
        cap_v = [self._v_xy(px, py, 0.245) for px, py in cap_ring]
        for k in range(10):
            add_tri_vc(self.bm, self.col, (cap_v[k], cap_v[(k + 1) % 10], vc_cap), self._rgba(GRANITE_SLAB_HEX))
        # Central Y-fork triangular paving flare connecting stem cleanly into both arms
        flare_uv = [(34.2, -5.22), (34.2, -2.78), (29.8, -1.6), (30.6, -4.0), (29.6, -6.4)]
        self.draped_poly_uv(flare_uv, 0.25, GRANITE_SLAB_HEX)

        # Left (south) arm curving smoothly from fork apex -> canteen front apron
        south_uv = [(32.2, -4.4), (30.8, -10.5), (27.8, -15.4), (21.5, -16.4), (11.2, -14.8), (11.2, 11.8)]
        north_uv = [(32.2, -3.6), (24.5, 3.6), (16.5, 7.6), (11.2, 8.8)]
        self.path_ribbon_xy([self.frame.to_xy(*uv) for uv in south_uv], half_w=1.15, slab_lift=0.25, add_curbs=False)
        self.path_ribbon_xy([self.frame.to_xy(*uv) for uv in north_uv], half_w=1.15, slab_lift=0.25, add_curbs=False)

        # Straight curbed granite connector walk from AB-2 footbridge stair foot (-252.5, 248.0) -> Y-fork south arm
        foot_xy = (-252.5, 248.0)
        join_xy = self.frame.to_xy(27.8, -15.4)
        self.path_ribbon_xy([foot_xy, join_xy], half_w=1.15, slab_lift=0.25, add_curbs=False)
        landing_ring = [
            (foot_xy[0] - 1.8, foot_xy[1] - 1.4),
            (foot_xy[0] + 1.8, foot_xy[1] - 1.4),
            (foot_xy[0] + 1.8, foot_xy[1] + 1.4),
            (foot_xy[0] - 1.8, foot_xy[1] + 1.4),
        ]
        vc_pad = self._v_xy(*foot_xy, 0.25)
        pad_v = [self._v_xy(px, py, 0.25) for px, py in landing_ring]
        for k in range(4):
            add_tri_vc(self.bm, self.col, (pad_v[k], pad_v[(k + 1) % 4], vc_pad), self._rgba(GRANITE_SLAB_HEX))
        cdx, cdy = join_xy[0] - foot_xy[0], join_xy[1] - foot_xy[1]
        clen = max(1e-4, math.hypot(cdx, cdy))
        # Left normal (-cdy, cdx) points SOUTH (-Y); right normal (cdy, -cdx) points NORTH (+Y)
        nx_n, ny_n = cdy / clen * 1.15, -cdx / clen * 1.15

        # Clean non-crossing curbs hugging exact edges of foot_xy -> join_xy with zero triangular slivers
        outer_south_hi = [
            self.frame.to_xy(40.9, -5.22),
            self.frame.to_xy(34.2, -5.22),
            self.frame.to_xy(32.1, -10.8),
            self.frame.to_xy(30.2, -14.2),
            (join_xy[0] + nx_n, join_xy[1] + ny_n),
            (foot_xy[0] - 1.6 + nx_n, foot_xy[1] + ny_n),
        ]
        outer_south_lo = [
            (foot_xy[0] - nx_n, foot_xy[1] - ny_n),
            (join_xy[0] - nx_n, join_xy[1] - ny_n),
        ] + [self.frame.to_xy(*uv) for uv in ((26.4, -17.0), (21.5, -17.6), (10.0, -15.8), (10.0, 12.0))]
        outer_north_curb = [self.frame.to_xy(*uv) for uv in ((40.9, -2.78), (33.5, -2.78), (25.4, 4.6), (17.2, 8.8), (11.2, 10.0))]
        inner_triangle_curb = [self.frame.to_xy(*uv) for uv in ((30.4, -4.0), (23.4, 2.5), (16.2, 6.4), (12.4, 7.3), (12.4, -13.6), (21.4, -15.2), (26.8, -14.3), (29.5, -10.2))]
        self.curb_chain_xy(outer_south_hi, 0.25, 0.14, closed=False)
        self.curb_chain_xy(outer_south_lo, 0.25, 0.14, closed=False)
        self.curb_chain_xy(outer_north_curb, 0.25, 0.14, closed=False)
        self.curb_chain_xy(inner_triangle_curb, 0.25, 0.14, closed=True)

        # 3. Standing dark weathered boulder inside triangular red-earth island (Photo 6)
        self._boulder(*self.frame.to_xy(15.2, 0.2), self.terrain.sample(*self.frame.to_xy(15.2, 0.2)) + 0.12)

        # 4. Outdoor round picnic tables on south red-earth seating zone (Photo 5)
        for u, v in ((14.2, -11.5), (19.5, -11.8), (15.8, -5.8)):
            self._round_table(u, v)

        # 5. White SAMUDRA IT CANTEEN sign board on twin posts beside north arm (Photo 5)
        sx, sy = self.frame.to_xy(15.0, 4.4)
        sz = self.terrain.sample(sx, sy) + 0.14
        rot_hall = math.atan2(self.frame.north[1], self.frame.north[0]) - 0.5 * math.pi
        for dv in (-0.55, 0.55):
            px, py = self.frame.to_xy(15.0, 4.4 + dv)
            add_box_vc(self.bm, self.col, px, py, sz - 0.1, sz + 1.35, 0.04, 0.04, self._rgba(SIGN_POST_HEX), rot_rad=rot_hall)
        add_box_vc(self.bm, self.col, sx, sy, sz + 1.05, sz + 1.72, 0.05, 0.78, self._rgba(SIGN_WHITE_HEX), rot_rad=rot_hall)

        # 6. Park bench & green bin on north bank + concrete steps climbing the hillside (Photo 5 right)
        bx, by = self.frame.to_xy(24.0, 11.8)
        bz = self.terrain.sample(bx, by) + 0.14
        add_box_vc(self.bm, self.col, bx, by, bz, bz + 0.48, 0.85, 0.28, self._rgba(BENCH_WOOD_HEX), rot_rad=rot_hall)
        gx, gy = self.frame.to_xy(21.8, 1.5)
        gz = self.terrain.sample(gx, gy) + 0.14
        add_box_vc(self.bm, self.col, gx, gy, gz, gz + 0.92, 0.22, 0.22, self._rgba(BIN_GREEN_HEX), rot_rad=rot_hall)
        for s in range(5):
            v_step = 18.2 + s * 0.72
            xs, ys = self.frame.to_xy(12.2, v_step)
            zs = self.terrain.sample(xs, ys)
            add_box_vc(self.bm, self.col, xs, ys, zs - 0.3, zs + 0.22 + s * 0.16, 1.4, 0.36, self._rgba(STONE_CURB_HEX), self._rgba(GRANITE_SLAB_HEX), rot_rad=rot_hall)

        # 7. Clash-free courtyard palms & trees
        for idx, (u, v, ttype, sc) in enumerate(COURTYARD_TREES_UV):
            self.hand_trees.append((*self.frame.to_xy(u, v), ttype, sc, idx % 4))

    def build_ab3_corridor(self) -> None:
        """Build smooth filleted grey east curb, zebra crossing, parallel footpath, lamps & Ashoka row (Photo 7)."""
        smooth_road = _fillet_polyline_xy(list(AB3_ROAD_XY), radius=2.2, arc_steps=5)
        dense_road = _resample_xy(smooth_road, step_m=3.0)

        # Split north-bound road stations monotonically so curbs/footpath never skip bend vertices or cross asphalt
        road_norms = [_miter_normal_xy(dense_road, i, closed=False) for i in range(len(dense_road))]
        bend_idx = min(range(len(dense_road)), key=lambda i: dense_road[i][1])
        # Exact outer SE curb hugging way/380702781 asphalt boundary from granite cap -> north corridor
        bend_curb_exact = _resample_xy([
            (-257.32, 262.46),
            (-246.13, 256.20),
            (-245.59, 255.97),
            (-245.01, 255.89),
            (-244.42, 255.95),
            (-243.87, 256.15),
            (-243.38, 256.48),
            (-242.99, 256.92),
            (-217.78, 293.28),
        ], step_m=3.0)
        south_curb: list[tuple[float, float]] = list(bend_curb_exact)
        north_curb: list[tuple[float, float]] = []
        foot_pts: list[tuple[float, float]] = []
        for idx, ((px, py), (nx, ny)) in enumerate(zip(dense_road, road_norms)):
            cx, cy = px + nx * 2.46, py + ny * 2.46
            fx, fy = px + nx * 5.0, py + ny * 5.0
            if 294.5 <= py <= 363.2:
                south_curb.append((cx, cy))
            if 273.5 <= py <= 355.0:
                foot_pts.append((fx, fy))
            elif py >= 370.5:
                north_curb.append((cx, cy))

        if len(south_curb) >= 2:
            self.curb_chain_xy(south_curb, 0.22, 0.14, closed=False)
        if len(north_curb) >= 2:
            self.curb_chain_xy(north_curb, 0.22, 0.14, closed=False)

        # Split node at (-242.2, 253.4) sits well clear (>= 1.8m SE) of the road curb
        split_xy = (-242.2, 253.4)
        # Smooth approach from split_xy up into parallel foot_pts (maintaining clear green verge outside curb)
        foot_chain = [split_xy, (-238.2, 257.5), (-234.5, 263.0), (-231.0, 268.6)] + foot_pts

        # Branch 1: Connect parallel AB-3 granite footpath cleanly down into AB-2 footbridge landing (-252.5, 248.0)
        bridge_walk = [(-252.5, 248.0), (-248.6, 249.4), (-245.2, 251.2)] + foot_chain
        self.path_ribbon_xy(bridge_walk, half_w=0.95, slab_lift=0.25, add_curbs=False)

        # Non-crossing outer East curb (from landing south-east edge -> foot_chain east edge)
        fc_norms = [_miter_normal_xy(foot_chain, i, closed=False) for i in range(len(foot_chain))]
        east_curb = [(-251.5, 247.1), (-248.2, 248.5), (-244.8, 250.3)] + [
            (px + nx * 0.95, py + ny * 0.95) for (px, py), (nx, ny) in zip(foot_chain, fc_norms)
        ]
        self.curb_chain_xy(east_curb, 0.25, 0.13, closed=False)

        # Branch 2: Connect split_xy smoothly west (strictly south of road curb) into IT Canteen octagonal apron
        canteen_spur = [
            split_xy,
            (-245.2, 253.5),
            (-249.5, 255.2),
            (-254.0, 257.6),
            (-258.5, 260.2),
            (-262.55, 263.57),
        ]
        self.path_ribbon_xy(canteen_spur, half_w=0.95, slab_lift=0.25, add_curbs=False)

        # Continuous west/road-side curb coming down foot_chain -> rounding into canteen_spur north edge -> granite cap
        west_curb = [
            (px - nx * 0.95, py - ny * 0.95) for (px, py), (nx, ny) in zip(foot_chain[:0:-1], fc_norms[:0:-1])
        ] + [
            (-242.6, 254.3),
            (-245.5, 254.4),
            (-249.8, 256.1),
            (-254.4, 258.5),
            (-258.9, 261.1),
        ]
        self.curb_chain_xy(west_curb, 0.25, 0.13, closed=False)

        spur_south_curb = [
            (-246.4, 252.5),
            (-249.2, 254.3),
            (-253.6, 256.7),
            (-258.1, 259.4),
            self.frame.to_xy(40.9, -5.22),
        ]
        self.curb_chain_xy(spur_south_curb, 0.25, 0.13, closed=False)
        self.keep_clear_ring([(-265.0, 266.5), (-241.0, 256.5), (-241.0, 249.0), (-254.5, 245.5), (-265.0, 258.5)], margin=1.2)

        # White painted zebra crossing stripes just north-east of bottom curve
        zc_x, zc_y = -233.5, 274.8
        dx, dy = AB3_ROAD_XY[3][0] - AB3_ROAD_XY[2][0], AB3_ROAD_XY[3][1] - AB3_ROAD_XY[2][1]
        ang = math.atan2(dy, dx)
        tx, ty = math.cos(ang), math.sin(ang)
        nx, ny = -ty, tx
        for k in range(-2, 3):
            off = k * 0.72
            cx, cy = zc_x + nx * off, zc_y + ny * off
            z_stripe = self.terrain.sample(cx, cy)
            add_box_vc(self.bm, self.col, cx, cy, z_stripe + 0.22, z_stripe + 0.255,
                       1.35, 0.22, self._rgba(ZEBRA_WHITE_HEX), self._rgba(ZEBRA_WHITE_HEX), rot_rad=ang)

        # Lamp poles + luminaire arms, east-verge shade trees, and west-verge tall conical Ashoka trees
        # Only placed strictly north of y = 282 (completely clear of zebra bend AND far clear of footbridge!)
        corridor_samples = _resample_xy([(x, y) for x, y in dense_road if 282.0 <= y <= 350.0], step_m=9.5)
        for idx, pt in enumerate(corridor_samples):
            n = _edge_normals_xy(corridor_samples, idx)
            if idx % 2 == 0:
                lx, ly = pt[0] + n[0] * 3.4, pt[1] + n[1] * 3.4
                lz = self.terrain.sample(lx, ly)
                add_box_vc(self.bm, self.col, lx, ly, lz - 0.1, lz + 4.4, 0.06, 0.06, self._rgba(POLE_GREY_HEX))
                hx, hy = lx - n[0] * 0.45, ly - n[1] * 0.45
                add_box_vc(self.bm, self.col, hx, hy, lz + 4.32, lz + 4.44, 0.48, 0.10, self._rgba(POLE_GREY_HEX), rot_rad=math.atan2(n[1], n[0]))
                # East-verge shade tree outside the parallel footpath
                self.hand_trees.append((pt[0] + n[0] * 8.2, pt[1] + n[1] * 8.2, 1, (0.72, 0.88), idx % 4))
            # Tall conical Ashoka tree along west roadside verge (`>= 9.5m` spacing -> ZERO crown overlaps)
            ax, ay = pt[0] - n[0] * 5.2, pt[1] - n[1] * 5.2
            self._ashoka_tree(ax, ay, height_m=10.6 + (idx % 3) * 0.9, col_hex=ASHOKA_DARK_HEX if idx % 2 == 0 else ASHOKA_LIGHT_HEX)

    def _ashoka_tree(self, cx: float, cy: float, height_m: float, col_hex: str) -> None:
        z = self.terrain.sample(cx, cy)
        add_cylinder_vc(self.bm, self.col, cx, cy, z - 0.2, z + 2.0, 0.22, 0.16, 5, self._rgba(TRUNK_HEX))
        add_cylinder_vc(self.bm, self.col, cx, cy, z + 1.6, z + height_m * 0.62, 1.25, 0.66, 6, self._rgba(col_hex))
        add_cylinder_vc(self.bm, self.col, cx, cy, z + height_m * 0.54, z + height_m, 0.85, 0.08, 6, self._rgba(col_hex))

    def _boulder(self, cx: float, cy: float, z: float) -> None:
        rock, rock_top = self._rgba(BOULDER_HEX), self._rgba(BOULDER_TOP_HEX)
        rings = []
        for height, radii in ((0.0, (1.15, 0.95, 1.05, 1.2, 0.9, 1.0)), (1.25, (0.9, 0.75, 0.95, 0.8, 0.7, 0.85))):
            rings.append([
                self.bm.verts.new((cx + r * math.cos(math.tau * k / 6), cy + r * 0.78 * math.sin(math.tau * k / 6), z + height))
                for k, r in enumerate(radii)
            ])
        tip = self.bm.verts.new((cx + 0.18, cy - 0.08, z + 2.3))
        low, high = rings
        for k in range(6):
            j = (k + 1) % 6
            add_tri_vc(self.bm, self.col, (low[k], low[j], high[j]), rock)
            add_tri_vc(self.bm, self.col, (low[k], high[j], high[k]), rock)
            add_tri_vc(self.bm, self.col, (high[k], high[j], tip), rock_top)

    def _round_table(self, u: float, v: float) -> None:
        cx, cy = self.frame.to_xy(u, v)
        z = self.terrain.sample(cx, cy) + 0.14
        col_top = self._rgba(TABLE_WOOD_HEX)
        col_ped = self._rgba(STONE_CURB_HEX)
        add_cylinder_vc(self.bm, self.col, cx, cy, z, z + 0.68, 0.24, 0.24, 6, col_ped)
        add_cylinder_vc(self.bm, self.col, cx, cy, z + 0.68, z + 0.82, 0.88, 0.88, 8, col_top, col_top)
        for ang in (0.0, 2.094, 4.188):
            bx, by = self.frame.to_xy(u + 1.25 * math.cos(ang), v + 1.25 * math.sin(ang))
            add_box_vc(self.bm, self.col, bx, by, z, z + 0.44, 0.42, 0.20, col_top, col_top, rot_rad=ang)

    def finish(self, context: dict[str, Any]) -> None:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("GROUND_ITCanteen")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(context["mat_hero_accents"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))


def _fillet_polyline_xy(pts: list[tuple[float, float]], radius: float = 5.0, arc_steps: int = 5) -> list[tuple[float, float]]:
    """Round interior corners of a polyline with tangent arcs so curbs follow road fillets cleanly."""
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        dab, dbc = math.dist(a, b), math.dist(b, c)
        if dab < 1e-3 or dbc < 1e-3:
            out.append(b)
            continue
        trim = min(radius, dab * 0.42, dbc * 0.42)
        p_in = (b[0] + (a[0] - b[0]) * trim / dab, b[1] + (a[1] - b[1]) * trim / dab)
        p_out = (b[0] + (c[0] - b[0]) * trim / dbc, b[1] + (c[1] - b[1]) * trim / dbc)
        for s in range(arc_steps + 1):
            t = s / arc_steps
            # Quadratic Bezier arc smoothly hugging the corner
            u = 1.0 - t
            out.append((u * u * p_in[0] + 2 * u * t * b[0] + t * t * p_out[0], u * u * p_in[1] + 2 * u * t * b[1] + t * t * p_out[1]))
    out.append(pts[-1])
    return out


def _resample_xy(pts: list[tuple[float, float]], step_m: float) -> list[tuple[float, float]]:
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(math.dist(a, b) / step_m)))
        for i in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n))
    return out


def _edge_normals_xy(pts: list[tuple[float, float]], i: int) -> tuple[float, float]:
    a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
    d = max(1e-4, math.hypot(b[0] - a[0], b[1] - a[1]))
    return ((b[1] - a[1]) / d, (a[0] - b[0]) / d)


def _miter_normal_xy(pts: list[tuple[float, float]], i: int, closed: bool = False) -> tuple[float, float]:
    n = len(pts)
    prev_i = (i - 1) % n if closed else max(0, i - 1)
    next_i = (i + 1) % n if closed else min(n - 1, i + 1)
    if not closed and (i == 0 or i == n - 1):
        return _edge_normals_xy(pts, i)
    a, b, c = pts[prev_i], pts[i], pts[next_i]
    d1, d2 = max(1e-4, math.dist(a, b)), max(1e-4, math.dist(b, c))
    n1 = ((b[1] - a[1]) / d1, (a[0] - b[0]) / d1)
    n2 = ((c[1] - b[1]) / d2, (b[0] - c[0]) / d2)
    mx, my = n1[0] + n2[0], n1[1] + n2[1]
    ml = math.hypot(mx, my)
    if ml < 1e-4:
        return n1
    mx, my = mx / ml, my / ml
    scale = min(1.4, 1.0 / max(0.5, mx * n1[0] + my * n1[1]))
    return (mx * scale, my * scale)


def build_hero(context: dict[str, Any]) -> None:
    """Build Samudra IT Canteen red-earth plaza, Y-fork paths, and AB-3 <-> IT Canteen corridor."""
    item = next((i for i in context["inspectables"] if i["id"] == HERO_IT_CANTEEN_ID), None)
    if item is None:
        raise RuntimeError(f"IT Canteen {HERO_IT_CANTEEN_ID} missing from scene")
    frame = frame_from_hall_ring([(x, -z) for x, z in item["footprintXZ"]])
    builder = _SiteBuilder(context, frame)
    builder.build_canteen_courtyard()
    builder.build_ab3_corridor()
    builder.finish(context)
