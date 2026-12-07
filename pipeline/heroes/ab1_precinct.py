"""AB-1 Precinct, Staff Parking Lot, SBI ATM, Viruksa Garden, Amriteshwari Forecourt & Shankaracharya Park.

Complements (and strictly stays clear of) `hero_models/ab1_hero.py` & `heroes/ab1_garden.py`:
  1. Staff Parking Lot (west of AB-1 NW wing): twin open-sided terracotta-roofed covered
     bike sheds over the real Overture positions (`(184.2, -209.8)` & `(192.3, -210.8)`),
     draped central lane, west entry apron to Amrita Univ main Rd, and N/S footpaths.
  2. West Car Park & Cycle Repair Shop across Amrita Univ main Rd (`x = 136..153`).
  3. SBI ATM kiosk + Hall Rd turnout + AB-1 North Courtyard V-hub & NW/NE wing aprons.
  4. Viruksa Garden inter-shed E-W + N-S paver walkways across the workshop zone.
  5. Amriteshwari Hall <-> Hall Rd <-> Main Canteen connected stone forecourt & East AB-1 walk.
  6. Shankaracharya Park SW shaded grove footpaths, Shankaracharya Statue plinth, & park benches.
  7. Collision-checked Ettimadai shade & palm canopy spots (`0` triangles in `campus.glb`).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# Grounded paving & architectural tones (Ettimadai sandstone/stucco/terracotta palette)
PAVER_HEX = "#B6B2AA"
PAVER_TRIM_HEX = "#C27856"
PAVER_LANE_HEX = "#A4A098"
GRAVEL_LOT_HEX = "#9C9486"
CURB_STONE_HEX = "#8C8881"
RED_EARTH_HEX = "#A87458"
EARTH_EDGE_HEX = "#D4CDC0"
WALL_CREAM_HEX = "#EFE8DC"
PLINTH_HEX = "#9B8678"
ROOF_TERRACOTTA_HEX = "#B6694C"
SOFFIT_HEX = "#DDD6CA"
STEEL_DARK_HEX = "#454B52"
SBI_BLUE_HEX = "#1E4D8C"
GLASS_DARK_HEX = "#2B3744"
MARBLE_HEX = "#F2EFE8"
MARBLE_SHADE_HEX = "#DBD6CC"
SOIL_HEX = "#6E5844"
BENCH_WOOD_HEX = "#7A563E"

# Twin terracotta-roofed Staff Parking Lot sheds (over real Overture coords)
STAFF_SHED_ROT = 0.5 * math.pi + 0.076  # NNW-SSE parallel to Amrita Univ main Rd
STAFF_SHED_SPECS: tuple[tuple[float, float, float, float], ...] = (
    (184.18, -209.82, 11.75, 2.90),  # West shed (23.5m x 5.8m)
    (192.28, -210.80, 9.00, 2.90),   # East shed (18.0m x 5.8m)
)


class _PrecinctBuilder:
    """Terrain-draped low-poly precinct geometry & collider builder."""

    def __init__(self, context: dict[str, Any]) -> None:
        self.terrain = context["terrain"]
        self.colliders: list[tuple[tuple[float, float, float, float], list[list[tuple[float, float]]]]] = context[
            "solid_colliders"
        ]
        self.hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")
        self.paved_aabbs: list[tuple[float, float, float, float]] = []
        self.walk_segs: list[tuple[float, float, float, float, float]] = []

    def _rgba(self, hex_col: str) -> tuple[float, float, float, float]:
        return srgb_hex_to_linear_rgba(hex_col)

    def _add_rect_collider(self, cx: float, cy: float, hx: float, hy: float, rot: float = 0.0) -> None:
        ring = [
            local_to_world_2d(cx, cy, lx, ly, rot)
            for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        self.colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))

    def _record_paved_box(self, cx: float, cy: float, hx: float, hy: float, pad: float = 1.4) -> None:
        self.paved_aabbs.append((cx - hx - pad, cy - hy - pad, cx + hx + pad, cy + hy + pad))

    def _add_strip_collider(self, pts: list[tuple[float, float]], half_w: float) -> None:
        """Register thin polygon strips on `solid_colliders` so build_scene random scatter clears new paths."""
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            if ln < 0.05:
                continue
            nx, ny = -dy / ln, dx / ln
            ring = [
                (ax + nx * half_w, ay + ny * half_w),
                (bx + nx * half_w, by + ny * half_w),
                (bx - nx * half_w, by - ny * half_w),
                (ax - nx * half_w, ay - ny * half_w),
            ]
            xs = [p[0] for p in ring]
            ys = [p[1] for p in ring]
            self.colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))

    def draped_strip(
        self,
        pts: list[tuple[float, float]],
        half_w: float,
        lift: float,
        hex_col: str,
        step_m: float = 5.2,
        trim_w: float = 0.0,
        trim_hex: str = PAVER_TRIM_HEX,
    ) -> None:
        """Draped flat-normal ribbon following `pts` closely above terrain."""
        if len(pts) < 2:
            return
        self._add_strip_collider(pts, max(0.25, half_w + trim_w - 1.0))
        # Resample to follow subtle terrain undulations cleanly within minimal triangles
        dense: list[tuple[float, float]] = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            if seg < 0.05:
                continue
            n_sub = max(1, int(math.ceil(seg / step_m)))
            for k in range(1, n_sub + 1):
                t = k / n_sub
                dense.append((ax + t * (bx - ax), ay + t * (by - ay)))
            self.walk_segs.append((ax, ay, bx, by, half_w + trim_w + 1.6))
            self.paved_aabbs.append(
                (
                    min(ax, bx) - half_w - 1.5,
                    min(ay, by) - half_w - 1.5,
                    max(ax, bx) + half_w + 1.5,
                    max(ay, by) + half_w + 1.5,
                )
            )
        if len(dense) < 2:
            return

        # Vertex normals (left-hand perpendicular to tangent)
        normals: list[tuple[float, float]] = []
        n = len(dense)
        for i in range(n):
            p_prev = dense[max(0, i - 1)]
            p_next = dense[min(n - 1, i + 1)]
            dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
            ln = math.hypot(dx, dy) or 1.0
            normals.append((-dy / ln, dx / ln))

        rgba_main = self._rgba(hex_col)
        rgba_trim = self._rgba(trim_hex)
        left_v: list[bmesh.types.BMVert] = []
        right_v: list[bmesh.types.BMVert] = []
        left_out: list[bmesh.types.BMVert] = []
        right_out: list[bmesh.types.BMVert] = []

        for (px, py), (nx, ny) in zip(dense, normals):
            lx0, ly0 = px + nx * half_w, py + ny * half_w
            rx0, ry0 = px - nx * half_w, py - ny * half_w
            left_v.append(self.bm.verts.new((lx0, ly0, self.terrain.sample(lx0, ly0) + lift)))
            right_v.append(self.bm.verts.new((rx0, ry0, self.terrain.sample(rx0, ry0) + lift)))
            if trim_w > 0.0:
                lx1, ly1 = px + nx * (half_w + trim_w), py + ny * (half_w + trim_w)
                rx1, ry1 = px - nx * (half_w + trim_w), py - ny * (half_w + trim_w)
                left_out.append(self.bm.verts.new((lx1, ly1, self.terrain.sample(lx1, ly1) + lift - 0.02)))
                right_out.append(self.bm.verts.new((rx1, ry1, self.terrain.sample(rx1, ry1) + lift - 0.02)))

        for i in range(n - 1):
            add_quad_vc(self.bm, self.col, right_v[i], right_v[i + 1], left_v[i + 1], left_v[i], rgba_main)
            if trim_w > 0.0:
                add_quad_vc(self.bm, self.col, left_v[i], left_v[i + 1], left_out[i + 1], left_out[i], rgba_trim)
                add_quad_vc(self.bm, self.col, right_out[i], right_out[i + 1], right_v[i + 1], right_v[i], rgba_trim)

    def draped_rect(
        self,
        cx: float,
        cy: float,
        hx: float,
        hy: float,
        rot: float,
        lift: float,
        hex_col: str,
        nx: int = 3,
        ny: int = 3,
        record_clear: bool = True,
    ) -> None:
        """Draped rotated grid quad conforming to terrain."""
        if record_clear:
            pad_x = abs(hx * math.cos(rot)) + abs(hy * math.sin(rot)) + 1.4
            pad_y = abs(hx * math.sin(rot)) + abs(hy * math.cos(rot)) + 1.4
            self.paved_aabbs.append((cx - pad_x, cy - pad_y, cx + pad_x, cy + pad_y))
        rgba = self._rgba(hex_col)
        grid: list[list[bmesh.types.BMVert]] = []
        for iy in range(ny + 1):
            ly = -hy + (2.0 * hy * iy) / ny
            row: list[bmesh.types.BMVert] = []
            for ix in range(nx + 1):
                lx = -hx + (2.0 * hx * ix) / nx
                wx, wy = local_to_world_2d(cx, cy, lx, ly, rot)
                row.append(self.bm.verts.new((wx, wy, self.terrain.sample(wx, wy) + lift)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                add_quad_vc(
                    self.bm,
                    self.col,
                    grid[iy][ix],
                    grid[iy][ix + 1],
                    grid[iy + 1][ix + 1],
                    grid[iy + 1][ix],
                    rgba,
                )

    def draped_poly_fan(
        self,
        pts: list[tuple[float, float]],
        lift: float,
        hex_col: str,
    ) -> None:
        """Draped convex/star polygon with centroid vertex sampled directly on terrain."""
        if len(pts) < 3:
            return
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.paved_aabbs.append((min(xs) - 1.2, min(ys) - 1.2, max(xs) + 1.2, max(ys) + 1.2))
        rgba = self._rgba(hex_col)
        v_center = self.bm.verts.new((cx, cy, self.terrain.sample(cx, cy) + lift))
        ring_v = [self.bm.verts.new((px, py, self.terrain.sample(px, py) + lift)) for px, py in pts]
        for i in range(len(ring_v)):
            j = (i + 1) % len(ring_v)
            add_tri_vc(self.bm, self.col, (ring_v[i], ring_v[j], v_center), rgba)

    def build_staff_parking_sheds(self) -> None:
        """Twin terracotta-roofed covered two-wheeler sheds + central lane (replaces fake black parking lot)."""
        c_roof = self._rgba(ROOF_TERRACOTTA_HEX)
        c_gable = self._rgba(WALL_CREAM_HEX)
        c_soffit = self._rgba(SOFFIT_HEX)
        c_post = self._rgba(STEEL_DARK_HEX)

        # Draped parking apron spanning under both sheds + central lane + west driveway to Amrita Univ main Rd
        self.draped_rect(188.2, -210.3, 8.8, 13.8, 0.076, 0.19, PAVER_LANE_HEX, nx=3, ny=4)
        self._add_rect_collider(188.2, -210.3, 8.8, 13.8, rot=0.076)
        self.draped_strip([(161.2, -206.8), (179.5, -208.8)], half_w=4.4, lift=0.19, hex_col=PAVER_HEX, step_m=3.8)
        self._add_strip_collider([(161.2, -206.8), (179.5, -208.8)], 3.8)
        # N/S footpaths connecting Staff Parking Lot <-> Hall Rd and AB-1 West arm
        self.draped_strip([(188.0, -176.2), (187.5, -196.5)], half_w=1.35, lift=0.18, hex_col=PAVER_HEX)
        self.draped_strip([(191.5, -222.5), (195.5, -238.5), (199.5, -242.0)], half_w=1.35, lift=0.18, hex_col=PAVER_HEX)

        for sx, sy, half_len, half_wid in STAFF_SHED_SPECS:
            corners = [
                local_to_world_2d(sx, sy, lx, ly, STAFF_SHED_ROT)
                for lx, ly in ((-half_len, -half_wid), (half_len, -half_wid), (half_len, half_wid), (-half_len, half_wid))
            ]
            zs = [self.terrain.sample(wx, wy) for wx, wy in corners]
            z_eave = max(zs) + 2.55
            z_peak = z_eave + 1.05
            # Open-sided gabled terracotta canopy + light soffit
            add_gabled_roof_vc(
                self.bm,
                self.col,
                sx,
                sy,
                z_eave,
                z_peak,
                half_len + 0.35,
                half_wid + 0.35,
                c_roof,
                c_gable,
                rot_rad=STAFF_SHED_ROT,
                ridge_along_x=True,
                soffit_rgba=c_soffit,
            )
            # Slender steel support columns (4-5 pairs along outer edges)
            n_bays = 5 if half_len > 10.0 else 4
            for bi in range(n_bays):
                lx = -half_len + 0.9 + (2.0 * (half_len - 0.9) * bi) / max(1, n_bays - 1)
                for side_y in (-(half_wid - 0.35), half_wid - 0.35):
                    px, py = local_to_world_2d(sx, sy, lx, side_y, STAFF_SHED_ROT)
                    gz = self.terrain.sample(px, py)
                    add_box_vc(self.bm, self.col, px, py, gz - 0.5, z_eave + 0.05, 0.11, 0.11, c_post, c_post, rot_rad=STAFF_SHED_ROT)
            self._add_rect_collider(sx, sy, half_len + 1.1, half_wid + 1.0, rot=STAFF_SHED_ROT)

    def build_west_car_park_and_cycle_shop(self) -> None:
        """West Car Park gravel bays + Cycle Repair Shop across Amrita Univ main Rd."""
        # Open shaded Car Park strip west of Amrita Univ main Rd (x = 136..153, y = -224..-188)
        self.draped_rect(144.8, -206.5, 8.2, 17.0, 0.08, 0.19, GRAVEL_LOT_HEX, nx=3, ny=6)
        self._add_rect_collider(144.8, -206.5, 8.2, 17.0, rot=0.08)
        # Driveway aprons reaching cleanly into Amrita Univ main Rd asphalt (`lift=0.19` under `+0.23` road)
        self.draped_strip([(151.0, -193.5), (162.5, -194.2)], half_w=3.2, lift=0.19, hex_col=GRAVEL_LOT_HEX, step_m=3.8)
        self.draped_strip([(151.0, -218.5), (163.5, -219.2)], half_w=3.2, lift=0.19, hex_col=GRAVEL_LOT_HEX, step_m=3.8)
        self._add_strip_collider([(151.0, -193.5), (162.5, -194.2)], 2.8)
        self._add_strip_collider([(151.0, -218.5), (163.5, -219.2)], 2.8)

        # Cycle Repair Shop small terracotta pavilion at (144.5, -180.5)
        cx, cy, rot = 144.5, -180.5, 0.08
        hx, hy = 2.8, 1.9
        gz = self.terrain.sample(cx, cy)
        c_plinth = self._rgba(PLINTH_HEX)
        c_wall = self._rgba(WALL_CREAM_HEX)
        c_roof = self._rgba(ROOF_TERRACOTTA_HEX)
        c_open = self._rgba(GLASS_DARK_HEX)
        add_box_vc(self.bm, self.col, cx, cy, gz - 1.2, gz + 0.35, hx + 0.15, hy + 0.15, c_plinth, c_plinth, rot_rad=rot)
        add_box_vc(self.bm, self.col, cx, cy, gz + 0.35, gz + 2.85, hx, hy, c_wall, c_wall, rot_rad=rot)
        # Dark service bay opening facing East toward road
        ox, oy = local_to_world_2d(cx, cy, hx + 0.03, 0.0, rot)
        add_box_vc(self.bm, self.col, ox, oy, gz + 0.45, gz + 2.40, 0.05, 1.25, c_open, c_open, rot_rad=rot)
        add_gabled_roof_vc(
            self.bm,
            self.col,
            cx,
            cy,
            gz + 2.85,
            gz + 3.85,
            hx + 0.45,
            hy + 0.45,
            c_roof,
            c_wall,
            rot_rad=rot,
            ridge_along_x=True,
            soffit_rgba=self._rgba(SOFFIT_HEX),
        )
        self._add_rect_collider(cx, cy, hx + 1.2, hy + 1.2, rot=rot)

    def build_sbi_atm_and_ab1_north_courtyard(self) -> None:
        """SBI ATM kiosk + Hall Rd turnout + AB-1 North Courtyard V-hub & NW/W/NE perimeter aprons."""
        # 1. SBI ATM kiosk facing north to Hall Rd at (235.5, -181.5)
        ax, ay, arot = 235.5, -181.5, 0.115
        hx, hy = 2.2, 1.7
        gz = min(
            self.terrain.sample(ax - hx, ay - hy),
            self.terrain.sample(ax + hx, ay + hy),
            self.terrain.sample(ax, ay),
        )
        z_top = self.terrain.sample(ax, ay) + 3.15
        add_box_vc(self.bm, self.col, ax, ay, gz - 1.2, z_top, hx, hy, self._rgba(WALL_CREAM_HEX), self._rgba("#B7B5AE"), rot_rad=arot)
        # Signature SBI blue fascia band around top
        add_box_vc(self.bm, self.col, ax, ay, z_top - 0.55, z_top - 0.05, hx + 0.06, hy + 0.06, self._rgba(SBI_BLUE_HEX), None, rot_rad=arot)
        # Glazed front ATM entry facing north to Hall Rd
        fx, fy = local_to_world_2d(ax, ay, 0.0, hy + 0.05, arot)
        add_box_vc(self.bm, self.col, fx, fy, gz + 0.25, z_top - 0.70, 1.15, 0.06, self._rgba(GLASS_DARK_HEX), None, rot_rad=arot)
        self._add_rect_collider(ax, ay, hx + 1.4, hy + 1.4, rot=arot)

        # 2. Curved Hall Rd -> SBI ATM paver pocket & North Courtyard spine into AB-1 North V-hub (y ~ -212..-172)
        self.draped_rect(235.5, -177.8, 6.5, 4.6, 0.115, 0.18, PAVER_HEX, nx=4, ny=3)
        self._add_rect_collider(235.5, -177.8, 6.5, 4.6, rot=0.115)
        # Central courtyard plaza inside the V between AB-1 NW and NE arms (strictly clear of AB1_OUTER walls!)
        vhub_ring = [(224.0, -193.0), (242.0, -191.5), (259.5, -190.5), (254.0, -203.0), (240.0, -211.0), (226.0, -203.0)]
        self.draped_poly_fan(
            vhub_ring,
            lift=0.18,
            hex_col=PAVER_HEX,
        )
        v_xs = [p[0] for p in vhub_ring]
        v_ys = [p[1] for p in vhub_ring]
        self.colliders.append(((min(v_xs), min(v_ys), max(v_xs), max(v_ys)), [vhub_ring]))
        # Main spine from SBI ATM pocket south into AB-1 North V-hub & branching to NW / NE arms and Hall Rd
        self.draped_strip([(234.5, -171.2), (235.5, -184.0), (239.5, -204.5)], half_w=2.0, lift=0.18, hex_col=PAVER_HEX)
        self.draped_strip([(239.5, -204.5), (221.5, -195.5), (211.0, -202.0)], half_w=1.4, lift=0.17, hex_col=PAVER_HEX)
        self.draped_strip([(239.5, -204.5), (261.0, -193.0), (271.0, -200.5)], half_w=1.4, lift=0.17, hex_col=PAVER_HEX)
        # North-East corridor from NE hub to N-S Hall Rd (`way/528938320`)
        self.draped_strip([(269.5, -199.5), (288.0, -197.5), (308.5, -195.8)], half_w=1.4, lift=0.17, hex_col=PAVER_HEX)

        # 3. Clean perimeter stone walkways hugging AB-1 NW/W & NE/E wings (strictly north of y = -266!)
        self.draped_strip(
            [(177.5, -241.0), (200.0, -241.0), (218.5, -216.0), (209.0, -205.5)],
            half_w=1.25,
            lift=0.17,
            hex_col=PAVER_HEX,
        )
        self.draped_strip(
            [(260.0, -213.5), (284.5, -229.5), (311.5, -229.5)],
            half_w=1.25,
            lift=0.17,
            hex_col=PAVER_HEX,
        )

    def build_viruksa_and_workshop_walks(self) -> None:
        """Viruksa Garden spine & workshop inter-shed paver aprons."""
        # E-W south workshop apron spine running just north of Hall Rd
        self.draped_strip(
            [(162.0, -175.0), (205.0, -170.2), (233.0, -167.0), (270.0, -162.8), (306.0, -158.6)],
            half_w=1.35,
            lift=0.17,
            hex_col=PAVER_HEX,
        )
        # N-S Viruksa Garden central walkway running cleanly along lx=-1.8 between W2/W2b (west) and W3 (east)
        self.draped_strip(
            [(235.8, -167.2), (232.9, -142.9), (230.1, -119.1), (228.9, -108.5)],
            half_w=1.40,
            lift=0.17,
            hex_col=PAVER_HEX,
        )
        # West boundary walk alongside East Workshops (`way/380926300`) just east of Hall Rd
        self.draped_strip(
            [(307.5, -187.5), (305.0, -161.0), (302.5, -135.0), (300.5, -114.0)],
            half_w=1.25,
            lift=0.17,
            hex_col=PAVER_HEX,
        )
        # Two low stone-curbed tree planter boxes flanking Viruksa Garden south courtyard edge
        for px, py in ((224.2, -155.5), (241.0, -161.2)):
            gz = self.terrain.sample(px, py)
            add_box_vc(self.bm, self.col, px, py, gz - 0.3, gz + 0.38, 1.35, 1.35, self._rgba(CURB_STONE_HEX), self._rgba(SOIL_HEX), rot_rad=0.12)
            self._add_rect_collider(px, py, 1.4, 1.4, rot=0.12)

    def build_amriteshwari_canteen_plaza(self) -> None:
        """Real Amriteshwari curved lawn island, colonnade walk, Hall Rd East sidewalk/benches & boundary wall."""
        # 1. Amriteshwari Hall West vestibule apron + South Ganga Mess colonnade walkway (+5.1 deg axis)
        amh_rot = math.radians(5.1)
        ca, sa = math.cos(amh_rot), math.sin(amh_rot)
        def _amh_w(lx: float, ly: float) -> tuple[float, float]:
            return (347.8 + lx * ca - ly * sa, -246.9 + lx * sa + ly * ca)

        # Curved/corner-linked entrance apron along West vestibule connecting cleanly into Hall Rd at NW & SW
        self.draped_strip(
            [(313.8, -238.5), _amh_w(-22.2, 9.6), _amh_w(-23.0, 0.0), _amh_w(-22.2, -9.8), (316.2, -259.6)],
            half_w=1.45,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=3.6,
        )
        # Tight colonnade walkway under South columns (clear north of way/528938321)
        self.draped_strip(
            [_amh_w(-20.0, -11.3), _amh_w(0.0, -11.3), _amh_w(21.2, -11.3)],
            half_w=1.40,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=4.5,
        )

        # 2. Raised curved lush-green lawn island with dark charcoal stone retaining wall + light coping
        lawn_poly = [
            (317.8, -239.8), (321.5, -240.0), (322.2, -248.0),
            (321.8, -257.4), (318.4, -257.6), (317.6, -248.8),
        ]
        self.draped_poly_fan(lawn_poly, lift=0.56, hex_col="#4F8C42")
        c_ret = self._rgba("#42484F")
        c_cop = self._rgba("#D4D2CC")
        n_l = len(lawn_poly)
        for i in range(n_l):
            ax, ay = lawn_poly[i]
            bx, by = lawn_poly[(i + 1) % n_l]
            dx, dy = bx - ax, by - ay
            seg = math.hypot(dx, dy)
            if seg < 0.2:
                continue
            mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
            gz = min(self.terrain.sample(ax, ay), self.terrain.sample(bx, by))
            top_z = 0.5 * (self.terrain.sample(ax, ay) + self.terrain.sample(bx, by)) + 0.58
            ang = math.atan2(dy, dx)
            add_box_vc(self.bm, self.col, mx, my, gz - 0.3, top_z - 0.08, 0.5 * seg + 0.06, 0.16, c_ret, c_ret, rot_rad=ang)
            add_box_vc(self.bm, self.col, mx, my, top_z - 0.08, top_z + 0.02, 0.5 * seg + 0.08, 0.21, c_cop, c_cop, rot_rad=ang)

        # 3. Main Canteen Hall Rd East Concrete Sidewalk, Benches, Plinth Lamps & Direct Entry Walk
        self.draped_strip(
            [(319.1, -267.5), (320.2, -279.0), (321.5, -292.0), (323.0, -308.5)],
            half_w=1.05,
            lift=0.20,
            hex_col="#C8C4BC",
            step_m=2.5,
        )
        # Direct unblocked paver entry connecting Hall Rd + sidewalk flush into Main Canteen West forecourt
        self.draped_strip(
            [(318.2, -286.6), (322.0, -286.3), (325.4, -286.0)],
            half_w=3.2,
            lift=0.19,
            hex_col=PAVER_HEX,
            step_m=3.5,
        )
        # Three precast white concrete campus benches & two square lamp plinths along Hall Rd sidewalk
        c_bench = self._rgba("#ECEAE2")
        c_leg = self._rgba("#9C9A94")
        c_plinth = self._rgba("#8F8D88")
        for bx, by in ((320.7, -274.5), (322.2, -295.8), (323.0, -302.5)):
            gz = self.terrain.sample(bx, by) + 0.20
            add_box_vc(self.bm, self.col, bx, by, gz + 0.38, gz + 0.50, 0.26, 0.95, c_bench, c_bench, rot_rad=0.09)
            for dy_l in (-0.65, 0.65):
                add_box_vc(self.bm, self.col, bx, by + dy_l, gz - 0.05, gz + 0.38, 0.20, 0.10, c_leg, c_leg, rot_rad=0.09)
        for lx, ly in ((321.1, -278.5), (321.9, -291.8)):
            gz = self.terrain.sample(lx, ly) + 0.20
            add_box_vc(self.bm, self.col, lx, ly, gz - 0.05, gz + 0.58, 0.22, 0.22, c_plinth, c_bench, rot_rad=0.09)

        # 4. Main Canteen North two-wheeler parking bay & low decorative boundary wall along way/528938321
        self.draped_strip(
            [(322.5, -267.9), (345.0, -267.6), (365.5, -267.3)],
            half_w=1.05,
            lift=0.17,
            hex_col=PAVER_LANE_HEX,
            step_m=5.5,
        )
        c_bwall = self._rgba(WALL_CREAM_HEX)
        c_bcap = self._rgba(PAVER_TRIM_HEX)
        c_bretain = self._rgba("#C8C2B6")
        wall_ang = math.atan2(0.5, 42.0)
        for si in range(6):
            x0, x1 = 323.5 + si * 7.0, 330.5 + si * 7.0
            ym = -268.7 + (si + 0.5) * (0.5 / 6.0)
            gz = min(self.terrain.sample(x0, ym), self.terrain.sample(x1, ym))
            add_box_vc(self.bm, self.col, 0.5 * (x0 + x1), ym, gz - 2.1, gz, 3.52, 0.16, c_bretain, c_bretain, rot_rad=wall_ang)
            add_box_vc(self.bm, self.col, 0.5 * (x0 + x1), ym, gz, gz + 0.72, 3.52, 0.14, c_bwall, c_bcap, rot_rad=wall_ang)
            add_box_vc(self.bm, self.col, x0, ym, gz - 2.1, gz + 1.05, 0.24, 0.24, c_bwall, c_bcap, rot_rad=wall_ang)
        gz_end = self.terrain.sample(365.5, -268.2)
        add_box_vc(self.bm, self.col, 365.5, -268.2, gz_end - 2.1, gz_end + 1.05, 0.24, 0.24, c_bwall, c_bcap, rot_rad=wall_ang)

        # 5. East AB-1 walkway -> AB-1 SE wing & cleanly crossing into Hall Rd West curb opening `(314.2, -278.0)`
        self.draped_strip(
            [(299.5, -278.0), (297.5, -263.5), (285.0, -251.5)],
            half_w=1.20,
            lift=0.19,
            hex_col=PAVER_HEX,
            step_m=3.8,
        )
        self.draped_strip(
            [(299.5, -278.0), (307.0, -278.0), (314.2, -278.0)],
            half_w=1.25,
            lift=0.19,
            hex_col=PAVER_HEX,
            step_m=3.8,
        )

    def build_shankaracharya_park(self) -> None:
        """Shaded Shankaracharya Park red-earth paths, Shankaracharya Statue plinth, and benches SW of AB-1.

        All elements sit strictly West of `ab1_garden.LAWN_WEST_X = 203.0` and clear of `BELT_SPOTS`.
        """
        # Curving red-earth park paths routed through clearings between AB1_GARDEN BELT_SPOTS
        self.draped_strip(
            [(171.8, -323.5), (180.5, -320.0), (190.2, -316.2), (199.5, -308.0), (202.2, -298.5)],
            half_w=1.10,
            lift=0.18,
            hex_col=RED_EARTH_HEX,
            step_m=3.8,
            trim_w=0.18,
            trim_hex=EARTH_EDGE_HEX,
        )
        self.draped_strip(
            [(177.8, -321.0), (178.5, -295.0), (178.5, -270.0), (180.0, -256.5)],
            half_w=1.05,
            lift=0.18,
            hex_col=RED_EARTH_HEX,
            step_m=3.8,
            trim_w=0.16,
            trim_hex=EARTH_EDGE_HEX,
        )
        self.draped_strip(
            [(178.5, -321.0), (179.0, -334.5), (175.0, -349.5), (171.8, -354.5)],
            half_w=1.05,
            lift=0.18,
            hex_col=RED_EARTH_HEX,
            step_m=3.8,
            trim_w=0.16,
            trim_hex=EARTH_EDGE_HEX,
        )
        # Short spur terminating cleanly at the west edge of the Shankaracharya Statue plinth (`r=2.35`)
        self.draped_strip(
            [(179.0, -334.5), (188.6, -340.5)],
            half_w=1.05,
            lift=0.18,
            hex_col=RED_EARTH_HEX,
            step_m=3.8,
            trim_w=0.16,
            trim_hex=EARTH_EDGE_HEX,
        )

        # Low-poly Shankaracharya Statue circular white-marble plinth & seated figure at (191.0, -340.5)
        sx, sy = 191.0, -340.5
        gz = self.terrain.sample(sx, sy)
        c_m = self._rgba(MARBLE_HEX)
        c_ms = self._rgba(MARBLE_SHADE_HEX)
        add_cylinder_vc(self.bm, self.col, sx, sy, gz - 0.4, gz + 0.35, 2.35, 2.30, 10, c_ms, c_m)
        add_cylinder_vc(self.bm, self.col, sx, sy, gz + 0.35, gz + 1.05, 1.35, 1.25, 8, c_m, c_m)
        add_box_vc(self.bm, self.col, sx, sy, gz + 1.05, gz + 1.42, 0.72, 0.56, c_ms, c_m, rot_rad=0.4)
        add_box_vc(self.bm, self.col, sx, sy, gz + 1.42, gz + 2.15, 0.38, 0.30, c_m, c_m, rot_rad=0.4)
        add_cylinder_vc(self.bm, self.col, sx, sy, gz + 2.15, gz + 2.52, 0.21, 0.16, 6, c_m, c_m)
        self._add_rect_collider(sx, sy, 2.9, 2.9)

        # Three low-poly park benches cleanly alongside the paths (facing toward the paths)
        c_wood = self._rgba(BENCH_WOOD_HEX)
        c_leg = self._rgba(STEEL_DARK_HEX)
        for bx, by, brot in ((181.8, -304.5, 1.57), (182.2, -329.0, 1.45), (183.0, -343.5, 0.25)):
            bgz = self.terrain.sample(bx, by)
            add_box_vc(self.bm, self.col, bx, by, bgz, bgz + 0.44, 0.85, 0.28, c_leg, c_wood, rot_rad=brot)
            rx, ry = local_to_world_2d(bx, by, 0.0, -0.22, brot)
            add_box_vc(self.bm, self.col, rx, ry, bgz + 0.44, bgz + 0.86, 0.85, 0.06, c_wood, c_wood, rot_rad=brot)
            self._add_rect_collider(bx, by, 1.1, 0.6, rot=brot)

    def build_se_canteen_precinct(self) -> None:
        """SE Main Canteen Perimeter: detailed `way/546394565` terracotta hall, slim `9f77c37c-c6e` utility shed,
        paved access walk to Hall Rd, and draped service apron (`ab1_top_google.webp` & `se_canteen_sat.jpg`).
        """
        c_plinth = self._rgba(PLINTH_HEX)
        c_wall = self._rgba(WALL_CREAM_HEX)
        c_roof = self._rgba("#B85B40")
        c_soffit = self._rgba(SOFFIT_HEX)
        c_glass = self._rgba(GLASS_DARK_HEX)
        c_metal = self._rgba("#B9BFC4")
        c_steel = self._rgba(STEEL_DARK_HEX)

        # 1. Rebuild `way/546394565` (349.2, -330.6, 27.4m x 8.1m) with stepped plinth, veranda bays & hipped terracotta roof
        sx, sy, srot = 349.2, -330.6, 0.015
        hx, hy = 13.7, 4.05
        zs = [self.terrain.sample(*local_to_world_2d(sx, sy, lx, ly, srot)) for lx in (-hx, 0.0, hx) for ly in (-hy, hy)]
        z_bot = min(zs) - 1.8
        z_base = max(zs) + 0.35
        z_eave = z_base + 3.45
        z_peak = z_eave + 1.45
        add_box_vc(self.bm, self.col, sx, sy, z_bot, z_base, hx + 0.35, hy + 0.35, c_plinth, c_wall, rot_rad=srot)
        add_box_vc(self.bm, self.col, sx, sy, z_base, z_eave, hx, hy, c_wall, c_wall, rot_rad=srot)
        # Spaced dark window/veranda bays along North & South facades
        for side_y in (-hy - 0.04, hy + 0.04):
            for lx in (-10.2, -5.2, 0.0, 5.2, 10.2):
                wx, wy = local_to_world_2d(sx, sy, lx, side_y, srot)
                add_box_vc(self.bm, self.col, wx, wy, z_base + 0.95, z_base + 2.35, 1.35, 0.05, c_glass, c_wall, rot_rad=srot)
        add_hipped_roof_vc(
            self.bm, self.col, sx, sy, z_eave, z_peak,
            hx + 0.65, hy + 0.65, c_roof, rot_rad=srot, soffit_rgba=c_soffit,
        )
        # Draped north entry apron & connecting footpath to Hall Rd South
        self.draped_rect(344.5, -324.8, 9.5, 2.2, srot, 0.17, PAVER_HEX, nx=3, ny=1)
        self._add_rect_collider(344.5, -324.8, 10.0, 2.8, rot=srot)
        self.draped_strip(
            [(336.5, -324.8), (326.5, -321.5), (321.0, -320.5)],
            half_w=1.25, lift=0.17, hex_col=PAVER_HEX, step_m=4.0, trim_w=0.16, trim_hex=PAVER_TRIM_HEX,
        )
        self._add_rect_collider(sx, sy, hx + 1.5, hy + 1.5, rot=srot)

        # 2. Rebuild `overture/9f77c37c-c6e` true slender diagonal shed (375.5, -355.0, 19.0m x 5.2m, ~24 deg)
        ux, uy, urot = 375.6, -355.0, math.radians(24.5)
        uhx, uhy = 9.5, 2.6
        uzs = [self.terrain.sample(*local_to_world_2d(ux, uy, lx, ly, urot)) for lx in (-uhx, uhx) for ly in (-uhy, uhy)]
        uz_bot = min(uzs) - 1.5
        uz_base = max(uzs) + 0.25
        uz_eave = uz_base + 2.85
        uz_peak = uz_eave + 0.95
        add_box_vc(self.bm, self.col, ux, uy, uz_bot, uz_base, uhx + 0.2, uhy + 0.2, c_plinth, c_metal, rot_rad=urot)
        add_box_vc(self.bm, self.col, ux, uy, uz_base, uz_eave, uhx, uhy, c_wall, c_wall, rot_rad=urot)
        add_gabled_roof_vc(
            self.bm, self.col, ux, uy, uz_eave, uz_peak,
            uhx + 0.4, uhy + 0.4, c_metal, c_wall, rot_rad=urot, ridge_along_x=True, soffit_rgba=c_steel,
        )
        self._add_rect_collider(ux, uy, uhx + 1.2, uhy + 1.2, rot=urot)
        # Subtle red-earth boundary track north of railway & past `9f77c37c-c6e` (matches `se_canteen_sat.jpg`)
        self.draped_strip(
            [(320.0, -378.0), (355.0, -376.5), (392.0, -374.5), (418.0, -372.5)],
            half_w=1.8, lift=0.14, hex_col=RED_EARTH_HEX, step_m=8.0,
        )
        # Keep `way/546394564` collider clean
        self._add_rect_collider(401.8, -281.7, 6.8, 6.6)

        # 3. Flowering red gulmohar / flame trees (`shade=6`) immediately south/SE of `way/546394565` (`ab1_top_google.webp`)
        for gx, gy, gsc in (
            (338.8, -339.8, 1.18),
            (346.2, -342.0, 1.26),
            (354.5, -340.5, 1.22),
            (366.8, -336.5, 1.16),
            (367.4, -327.0, 1.12),
            (356.0, -346.5, 1.15),
        ):
            self.hand_trees.append((gx, gy, 1, (gsc, gsc), 6))

    def populate_precinct_trees(self) -> None:
        """Restore lush Ettimadai workshop, Hall Rd, Staff Parking & Amriteshwari canopy (`0` GLB tris)."""
        # Import AB-1 garden fixed tree spots lazily to keep clear of south garden trees
        from heroes import ab1_garden as hero_ab1_garden

        existing_xy: list[tuple[float, float]] = [
            (t[0], t[1]) for t in hero_ab1_garden.TREE_SPOTS
        ] + list(hero_ab1_garden.BELT_SPOTS) + [(t[0], t[1]) for t in self.hand_trees]

        def _point_in_ring(px: float, py: float, ring: list[tuple[float, float]]) -> bool:
            inside = False
            n = len(ring)
            for i in range(n):
                x1, y1 = ring[i]
                x2, y2 = ring[(i + 1) % n]
                if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / ((y2 - y1) or 1e-12) + x1):
                    inside = not inside
            return inside

        def _dist_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 <= 1e-8:
                return math.hypot(px - ax, py - ay)
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

        # Major asphalt/footpath lines in this precinct to keep tree trunks clear of
        road_lines: list[tuple[float, float, float, float, float]] = [
            # Amrita Univ main Rd (way/128964700)
            (171.5, -320.5, 155.0, -119.9, 4.6),
            # Hall Rd N-S (way/528938320, south & north segments)
            (323.6, -356.6, 316.0, -277.9, 5.4),
            (316.0, -277.9, 314.6, -264.3, 4.6),
            (314.6, -264.3, 311.1, -227.9, 4.6),
            (311.1, -227.9, 298.4, -96.1, 4.6),
            # Hall Rd E-W (`road/halls-road`)
            (159.5, -180.0, 305.4, -163.5, 4.4),
            # Play Ground Rd (way/528938315)
            (155.0, -119.9, 298.4, -96.1, 4.5),
            # Yagnavalkya Bhavanam Rd (way/528938978) & South path (way/528938321)
            (311.1, -227.9, 358.4, -220.1, 4.2),
            (314.6, -264.3, 385.0, -263.3, 3.6),
            # AB1 precinct paths (auto-recorded draped_strip corridors)
            *self.walk_segs,
        ]

        # AB-1 inner courtyards & South front plaza zone excluded from here (owned by `ab1_garden.py`)
        def _tree_ok(tx: float, ty: float, min_sep: float) -> bool:
            if 200.0 <= tx <= 295.0 and ty <= -269.5:
                return False
            # Keep trees strictly off ALL building/shed solid colliders
            for (x0, y0, x1, y1), rings in self.colliders:
                if (x0 - 2.2) <= tx <= (x1 + 2.2) and (y0 - 2.2) <= ty <= (y1 + 2.2):
                    if _point_in_ring(tx, ty, rings[0]):
                        return False
                    r0 = rings[0]
                    for i in range(len(r0)):
                        if _dist_seg(tx, ty, r0[i][0], r0[i][1], r0[(i + 1) % len(r0)][0], r0[(i + 1) % len(r0)][1]) < 2.2:
                            return False
            # Keep off roads & all precinct paved connectors
            for ax, ay, bx, by, pad in road_lines:
                if _dist_seg(tx, ty, ax, ay, bx, by) < pad:
                    return False
            # Keep off SBI ATM pocket, AB-1 North V-hub plaza, Staff Parking sheds/apron, West Car Park, Sports courts & exact Amriteshwari/Canteen structures
            if 228.0 <= tx <= 243.5 and -185.0 <= ty <= -171.0:
                return False
            if 221.0 <= tx <= 262.0 and -212.5 <= ty <= -189.0:
                return False
            if 160.0 <= tx <= 198.5 and -225.5 <= ty <= -195.5:
                return False
            if 135.0 <= tx <= 161.5 and -225.5 <= ty <= -187.0:
                return False
            if 360.0 <= tx <= 395.0 and -236.0 <= ty <= -195.0:
                return False
            # Tight clearings only around Main Canteen octagonal hall, forecourt/entry, kiosks & kitchen
            if 323.0 <= tx <= 372.5 and -298.5 <= ty <= -273.5:
                # Allow natural shade canopy around NW/SW lawn kiosks unless directly overlapping kiosk or walk
                if math.hypot(tx - 346.5, ty + 285.2) < 14.5:
                    return False
                if 323.0 <= tx <= 337.0 and -290.5 <= ty <= -281.5:
                    return False
                if 353.0 <= tx <= 372.5 and -294.5 <= ty <= -276.0:
                    return False
            for kx, ky in ((331.5, -277.0), (333.3, -296.3), (340.7, -300.6), (346.1, -300.5), (356.8, -275.0)):
                if math.hypot(tx - kx, ty - ky) < 3.6:
                    return False
            if 325.0 <= tx <= 370.5 and -259.5 <= ty <= -234.5:
                return False
            # Spacing check vs previously placed precinct + AB1 garden trees
            s2 = min_sep * min_sep
            for ex, ey in existing_xy:
                if (tx - ex) ** 2 + (ty - ey) ** 2 < s2:
                    return False
            return True

        # Hand-curated dense groves directly matching 2026 Google Satellite canopy patterns
        # Format: (x, y, type [0=palm, 1=canopy], scale_range, shade)
        candidates: list[tuple[float, float, int, tuple[float, float], int]] = []

        def add_grid(
            x0: float,
            y0: float,
            x1: float,
            y1: float,
            step_x: float,
            step_y: float,
            palm_mod: int = 7,
            scale: tuple[float, float] = (0.78, 1.08),
        ) -> None:
            idx = 0
            y = y0
            while y <= y1 + 0.01:
                x = x0 + (1.4 if (idx % 2) else 0.0)
                while x <= x1 + 0.01:
                    ttype = 0 if (palm_mod > 0 and idx % palm_mod == 2) else 1
                    candidates.append((round(x, 1), round(y, 1), ttype, scale, idx % 4))
                    x += step_x
                    idx += 1
                y += step_y

        # 1. West Workshops W1 wooded grove, W2 south yard, Viruksa alleys & Play Ground Rd belt
        add_grid(171.0, -172.0, 297.0, -112.0, step_x=6.8, step_y=6.8, palm_mod=9, scale=(0.82, 1.15))
        # Extra lush cluster in the opened W1 central-west grove (x=188..214, y=-150..-118)
        add_grid(188.0, -152.0, 214.0, -118.0, step_x=5.6, step_y=5.6, palm_mod=0, scale=(0.88, 1.22))

        # 2. East Workshops perimeter & inter-shed alleys (x=301..348, y=-196..-110)
        add_grid(301.0, -196.0, 348.0, -110.0, step_x=6.4, step_y=6.4, palm_mod=8, scale=(0.80, 1.12))

        # 3. Hall Rd south verge, SBI ATM shade grove, Staff Parking Lot & AB-1 North/NW/NE Courts
        add_grid(166.0, -236.0, 308.0, -174.0, step_x=6.8, step_y=6.6, palm_mod=5, scale=(0.80, 1.15))

        # 4. Amriteshwari Hall curved front lawn, South lane verge, Main Canteen shaded lawn & Hall Rd East trees
        add_grid(324.5, -308.0, 384.0, -228.0, step_x=6.8, step_y=6.8, palm_mod=6, scale=(0.88, 1.24))
        for tx, ty, ttype, sc, sh in (
            (320.2, -245.5, 1, (1.15, 1.35), 1),  # Mature shade tree inside Amriteshwari raised curved lawn island
            (320.0, -252.8, 1, (1.05, 1.25), 2),  # Second tree inside Amriteshwari curved lawn island
            (325.4, -279.6, 1, (1.05, 1.25), 0),  # Flanking North tree beside Main Canteen West portal
            (326.8, -292.2, 1, (1.10, 1.30), 3),  # Flanking South tree beside Main Canteen West portal
            (328.6, -297.2, 1, (1.00, 1.22), 1),  # Tree beside Main Canteen SW kiosk & sidewalk bench
            (336.5, -293.0, 1, (0.98, 1.18), 2),  # SW lawn shade tree between kiosks & Hall Rd
            (336.5, -273.8, 1, (0.98, 1.18), 0),  # NW lawn shade tree inside north boundary wall
        ):
            if _tree_ok(tx, ty, min_sep=4.2):
                self.hand_trees.append((tx, ty, ttype, sc, sh))
                existing_xy.append((tx, ty))

        # 5. West Car Park & Cycle Repair Shop shade edge (west across Amrita Univ main Rd)
        add_grid(131.0, -230.0, 155.0, -170.0, step_x=6.6, step_y=7.0, palm_mod=5, scale=(0.86, 1.18))

        # 6. Shankaracharya Park SW shade canopy enrichment (x=172..200, y=-354..-256)
        add_grid(173.0, -352.0, 199.0, -258.0, step_x=7.0, step_y=7.0, palm_mod=6, scale=(0.90, 1.24))

        # 7. SE Main Canteen Perimeter, `way/546394565`, `way/546394564` & woodland border (x=325..428, y=-375..-250)
        add_grid(326.0, -374.0, 428.0, -250.0, step_x=6.4, step_y=6.4, palm_mod=7, scale=(0.88, 1.25))

        for tx, ty, ttype, sc_rng, shade in candidates:
            if _tree_ok(tx, ty, min_sep=5.2):
                self.hand_trees.append((tx, ty, ttype, sc_rng, shade))
                existing_xy.append((tx, ty))

    def finish(self, context: dict[str, Any]) -> bpy.types.Object:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("SITE_ab1_precinct")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mat = context.get("mat_road_network") or context["mat_body"]
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def build_hero(context: dict[str, Any]) -> None:
    """Build AB-1 North/West/East precinct pathways, Staff Parking sheds, SBI ATM, Shankaracharya Park & canopy."""
    builder = _PrecinctBuilder(context)
    builder.build_staff_parking_sheds()
    builder.build_west_car_park_and_cycle_shop()
    builder.build_sbi_atm_and_ab1_north_courtyard()
    builder.build_viruksa_and_workshop_walks()
    builder.build_amriteshwari_canteen_plaza()
    builder.build_shankaracharya_park()
    builder.build_se_canteen_precinct()
    builder.populate_precinct_trees()
    builder.finish(context)
