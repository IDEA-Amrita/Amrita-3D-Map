"""West Car Park, Delivery/Cycle Area, Gazebo Terrace & Anokha Plaza (west of AB-1).

Replaces the inaccurate brown parking slab, fake twin east driveways, dark-green shed, and
phantom Cycle Repair cottage with verified Amrita Coimbatore (Ettimadai) ground-truth geometry:
  1. Southern flared asphalt Y-entry off Amrita Univ main Rd / Maitheyi loop + dead-end N-S
     Car Park lane separated from the main road by a tree-shaded earth verge & concrete benches.
  2. Long curved / barrel-vaulted pale mint-white covered parking shed with front drop awning.
  3. Mid-block paved pedestrian walkway with teal hooded bin -> 1-storey cream/white-roofed
     Delivery / Parcel Pickup & Cycle Repair building with grid windows & bicycle yard.
  4. Raised rough-stone retained terrace + dark-roofed semi-enclosed utility gazebo with white
     metal lattice gate opposite Hall Rd.
  5. Anokha Hub East granite slab plaza + low stone planter/retaining wall + south stone alley.
  6. Curated `tree_zones` entry (`0` GLB tris; zero `solid_colliders` changes so scatter stays stable).
"""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import (
    add_box_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)
from hero_models.road_mask import inside
from heroes.ab1_water_garden import BANYAN_SEAT_M, _banyan, _Draw

# Ground & architectural palette (sRGB hex) — matched to campus road network & Ettimadai stone
ASPHALT_LANE_HEX = "#969CA3"
CONCRETE_PAD_HEX = "#A6A39B"
CURB_CONCRETE_HEX = "#B8B4AC"
WALKWAY_PAVER_HEX = "#B8B4AC"
GRANITE_PLAZA_HEX = "#B5B1A8"
GRANITE_JOINT_HEX = "#A39F96"
BAY_LINE_HEX = "#E6E4DC"

SHED_ROOF_MINT_HEX = "#D4E2DC"
SHED_SOFFIT_HEX = "#C1CECA"
SHED_AWNING_HEX = "#E4ECE8"
STEEL_DARK_HEX = "#3D4248"
FOOTING_HEX = "#9B9790"

DELIVERY_WALL_HEX = "#ECE4D6"
DELIVERY_PLINTH_HEX = "#8E8377"
DELIVERY_EAVE_HEX = "#D5CFC4"
DELIVERY_ROOF_HEX = "#EAECE8"
WINDOW_FRAME_HEX = "#F0EEE8"
GLASS_DARK_HEX = "#2B3540"

STONE_WALL_HEX = "#6F6D68"
STONE_COPING_HEX = "#B8B4AC"
TERRACE_LAWN_HEX = "#588542"
HEDGE_GREEN_HEX = "#386234"
GAZEBO_ROOF_HEX = "#434548"
GAZEBO_SOFFIT_HEX = "#35383C"
GAZEBO_BOOTH_HEX = "#C9C6BE"
GRILLE_WHITE_HEX = "#E6E8E4"

BIN_GREEN_HEX = "#2C7A3F"
BIN_TEAL_HEX = "#1698A0"
SIGN_WHITE_HEX = "#F3F1EA"

CAR_WHITE_HEX = "#EFECE4"
CAR_SILVER_HEX = "#B4BAC0"
CAR_NAVY_HEX = "#33465E"
TYRE_HEX = "#23262A"

# Two paved lots west of the main road, as the owner marked them on a top view: (x0, x1, y0, y1)
LOT_NORTH = (124.5, 157.0, -255.0, -195.0)
LOT_SOUTH = (139.6, 160.5, -328.0, -268.0)
# Twin curved sheds side by side in the north lot, with the drive aisle between them: (centre x, awning side)
SHEDS = ((133.5, 1.0), (146.5, -1.0))
SHED_Y, SHED_HALF_L = -219.0, 18.0
# Single-storey service building between Maitreyi hostel and the north lot: (centre x, centre y, half width, half length)
SERVICE_BLOCKS = ((117.5, -241.0, 5.2, 13.0),)
# Open-fronted sheds facing the lot, walled on the other three sides, as the owner marked them (same layout):
# the parcel area to the north and the cycle workshop below it
OPEN_SHEDS = ((117.0, -199.0, 6.0, 6.8), (117.0, -216.0, 6.0, 6.8))
# The owner's tree marks around the two lots (2026-12-24), and the walled banyan they circled in the south lot
MARKED_TREES = (
    (131.3, -190.3), (139.9, -190.9), (154.2, -198.5), (156.7, -213.3), (155.4, -220.7), (160.5, -238.5),
    (157.9, -248.7), (158.7, -256.7), (149.4, -256.5), (130.4, -256.0), (115.0, -255.5), (106.8, -255.8),
    (97.8, -253.2), (91.6, -251.6), (91.4, -259.6), (108.5, -271.2), (115.3, -272.3), (123.5, -274.0),
    (128.5, -267.6), (132.4, -273.4), (161.6, -274.7), (162.0, -289.1), (161.8, -307.6), (161.1, -315.9),
    (166.0, -320.1), (154.5, -333.1), (149.6, -329.3), (141.3, -326.3), (126.0, -321.9), (118.7, -321.0),
)
BANYAN_XY = (152.5, -319.0)
BUS_YELLOW_HEX = "#F8CB2E"

# Main N-S road (`way/128964700`) axis alignment (+ly = NNW, +lx = ENE)
ROAD_ROT = 0.082


def x_road_center(y: float) -> float:
    """Center X of `Amrita Univ main Rd` (`way/128964700`) between y=-320.54 and -119.91."""
    t = (y + 320.54) / (-119.91 + 320.54)
    return 171.51 + t * (155.01 - 171.51)


def x_west_curb(y: float) -> float:
    """Outer west curb edge X of `Amrita Univ main Rd` (half_w=3.5 + curb_w=0.42)."""
    return x_road_center(y) - 3.92


class _AnokhaCarParkBuilder:
    def __init__(self, context: dict[str, Any]) -> None:
        self.terrain = context["terrain"]
        self.ground_bm = bmesh.new()
        self.ground_col = self.ground_bm.loops.layers.color.new("Color")
        self.static_bm = bmesh.new()
        self.static_col = self.static_bm.loops.layers.color.new("Color")
        self.clear_lines: list[tuple[list[tuple[float, float]], float]] = []
        self.clear_boxes: list[tuple[float, float, float, float, float]] = []

    def _rgba(self, hex_col: str) -> tuple[float, float, float, float]:
        return srgb_hex_to_linear_rgba(hex_col)

    def _ground_box(
        self, cx: float, cy: float, hx: float, hy: float, rot: float, lift: float, hex_col: str,
        nx: int = 3, ny: int = 3, clear_pad: float = 1.4,
    ) -> None:
        if clear_pad >= 0.0:
            self.clear_boxes.append((cx, cy, hx + clear_pad, hy + clear_pad, rot))
        rgba = self._rgba(hex_col)
        grid: list[list[bmesh.types.BMVert]] = []
        for iy in range(ny + 1):
            ly = -hy + (2.0 * hy * iy) / ny
            row: list[bmesh.types.BMVert] = []
            for ix in range(nx + 1):
                lx = -hx + (2.0 * hx * ix) / nx
                wx, wy = local_to_world_2d(cx, cy, lx, ly, rot)
                row.append(self.ground_bm.verts.new((wx, wy, self.terrain.sample(wx, wy) + lift)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                add_quad_vc(
                    self.ground_bm, self.ground_col,
                    grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix], rgba,
                )

    def _ground_strip(
        self, pts: list[tuple[float, float]], half_w: float, lift: float, hex_col: str,
        step_m: float = 3.5, clear_r: float | None = None,
    ) -> None:
        if len(pts) < 2:
            return
        if clear_r is not None:
            self.clear_lines.append((pts, clear_r))
        dense: list[tuple[float, float]] = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            if seg < 0.05:
                continue
            n_sub = max(1, int(math.ceil(seg / step_m)))
            for k in range(1, n_sub + 1):
                t = k / n_sub
                dense.append((ax + t * (bx - ax), ay + t * (by - ay)))
        if len(dense) < 2:
            return

        normals: list[tuple[float, float]] = []
        n = len(dense)
        for i in range(n):
            p0, p1 = dense[max(0, i - 1)], dense[min(n - 1, i + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dy) or 1.0
            normals.append((-dy / ln, dx / ln))

        rgba = self._rgba(hex_col)
        lv, rv = [], []
        for (px, py), (nx_, ny_) in zip(dense, normals):
            lx, ly = px + nx_ * half_w, py + ny_ * half_w
            rx, ry = px - nx_ * half_w, py - ny_ * half_w
            lv.append(self.ground_bm.verts.new((lx, ly, self.terrain.sample(lx, ly) + lift)))
            rv.append(self.ground_bm.verts.new((rx, ry, self.terrain.sample(rx, ry) + lift)))
        for i in range(n - 1):
            add_quad_vc(self.ground_bm, self.ground_col, rv[i], rv[i + 1], lv[i + 1], lv[i], rgba)

    def _ground_bilinear_patch(
        self, p00: tuple[float, float], p10: tuple[float, float], p11: tuple[float, float], p01: tuple[float, float],
        lift: float, hex_col: str, nx: int = 4, ny: int = 4,
    ) -> None:
        """Draped quadrilateral grid smoothly following terrain between 4 corner points."""
        rgba = self._rgba(hex_col)
        grid: list[list[bmesh.types.BMVert]] = []
        for iy in range(ny + 1):
            v = iy / ny
            row: list[bmesh.types.BMVert] = []
            for ix in range(nx + 1):
                u = ix / nx
                wx = (1 - u) * (1 - v) * p00[0] + u * (1 - v) * p10[0] + u * v * p11[0] + (1 - u) * v * p01[0]
                wy = (1 - u) * (1 - v) * p00[1] + u * (1 - v) * p10[1] + u * v * p11[1] + (1 - u) * v * p01[1]
                row.append(self.ground_bm.verts.new((wx, wy, self.terrain.sample(wx, wy) + lift)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                add_quad_vc(
                    self.ground_bm, self.ground_col,
                    grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix], rgba,
                )

    def _sbox(
        self, cx: float, cy: float, z0: float, z1: float, hx: float, hy: float,
        wcol: Any, rcol: Any = None, rot: float = ROAD_ROT, emit_bottom: bool = False,
    ) -> None:
        add_box_vc(
            self.static_bm, self.static_col, cx, cy, z0, z1, hx, hy,
            wcol, rcol or wcol, rot_rad=rot, emit_bottom=emit_bottom,
        )

    def build_grounds(self) -> None:
        """Uniform asphalt Car Park lane, concrete forecourt, roadside sidewalk, and Anokha granite plaza."""
        # 1. Clean continuous roadside concrete sidewalk along west curb of Amrita Univ main Rd
        #    from Tennis Courts (y=-362) -> Y-entry (y=-265) and north of Y-entry (y=-250..-166)
        sw_south = [(x_west_curb(y) - 1.35, y) for y in (-362.0, -335.0, -305.0, -280.0, -264.0)]
        self._ground_strip(sw_south, half_w=0.90, lift=0.16, hex_col=WALKWAY_PAVER_HEX, step_m=5.0, clear_r=1.8)
        sw_mid = [(x_west_curb(y) - 1.35, y) for y in (-250.0, -234.0, -218.0, -202.0, -189.0, -176.0, -165.0)]
        self._ground_strip(sw_mid, half_w=0.95, lift=0.175, hex_col=WALKWAY_PAVER_HEX, step_m=5.0, clear_r=1.8)

        # 2. Delivery / Cycle Repair paved forecourt (y=-188.5..-174.5), clean light-grey stone/concrete
        self._ground_box(141.6, -181.5, 9.8, 6.9, ROAD_ROT, 0.16, CONCRETE_PAD_HEX, nx=4, ny=3, clear_pad=1.2)

        # 3. The two paver parking lots, with darker joint bands, kerbs and white bay lines
        for x0, x1, y0, y1 in (LOT_NORTH, LOT_SOUTH):
            cx, cy, hx, hy = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (x1 - x0) / 2.0, (y1 - y0) / 2.0
            self._ground_box(cx, cy, hx, hy, 0.0, 0.16, CONCRETE_PAD_HEX, nx=6, ny=10, clear_pad=1.4)
            for k in range(1, int(2 * hy // 5)):
                self._ground_box(cx, y0 + 5.0 * k, hx - 0.3, 0.09, 0.0, 0.19, "#97938B", nx=6, ny=1, clear_pad=-1.0)
            for bx, by, ex, ey in ((cx, y0, hx, 0.2), (cx, y1, hx, 0.2), (x0, cy, 0.2, hy), (x1, cy, 0.2, hy)):
                self._ground_box(bx, by, ex, ey, 0.0, 0.215, CURB_CONCRETE_HEX, nx=6 if ex > 1 else 1,
                                 ny=10 if ey > 1 else 1, clear_pad=-1.0)
        x0, x1, y0, y1 = LOT_SOUTH
        for edge, inward in ((x0, 1.0), (x1, -1.0)):
            for k in range(12):
                if math.dist((edge + inward * 2.9, y0 + 4.0 + 4.0 * k), BANYAN_XY) > 7.0:
                    self._ground_box(edge + inward * 2.9, y0 + 4.0 + 4.0 * k, 2.6, 0.07, 0.0, 0.215, BAY_LINE_HEX,
                                     nx=1, ny=1, clear_pad=-1.0)
        # Drive in from the Maitreyi loop to the south lot, and up from the main road into the north lot
        self._ground_strip([(148.0, -261.5), (148.0, -269.0)], half_w=3.6, lift=0.18, hex_col=ASPHALT_LANE_HEX)
        self._ground_strip(
            [(156.2, -262.6), (151.0, -255.4)],
            half_w=3.6, lift=0.21, hex_col=ASPHALT_LANE_HEX, step_m=3.2, clear_r=5.0,
        )

        # 4. Mid-block concrete pedestrian walkway from Amrita Univ main Rd west into Car Park / Delivery
        self._ground_strip(
            [(157.8, -189.6), (146.5, -188.6), (136.5, -187.8)],
            half_w=1.35, lift=0.175, hex_col=WALKWAY_PAVER_HEX, step_m=3.2, clear_r=2.8,
        )

        # 5. Anokha Hub East continuous granite slab plaza (flush from Anokha Hub east wall to Main Rd curb)
        self._ground_box(147.2, -153.8, 9.6, 11.4, ROAD_ROT, 0.17, GRANITE_PLAZA_HEX, nx=5, ny=5, clear_pad=1.2)
        # Subtle flush stone slab joint bands (low contrast, no raised dark grid)
        for lx in (-6.0, -2.0, 2.0, 6.0):
            jx, jy = local_to_world_2d(147.2, -153.8, lx, 0.0, ROAD_ROT)
            self._ground_box(jx, jy, 0.04, 11.0, ROAD_ROT, 0.175, GRANITE_JOINT_HEX, nx=1, ny=4, clear_pad=-1.0)
        for ly in (-7.5, -2.5, 2.5, 7.5):
            jx, jy = local_to_world_2d(147.2, -153.8, 0.0, ly, ROAD_ROT)
            self._ground_box(jx, jy, 9.2, 0.04, ROAD_ROT, 0.175, GRANITE_JOINT_HEX, nx=4, ny=1, clear_pad=-1.0)
        # South alley between Anokha Hub south wall & raised gazebo terrace, plus E-W alley behind terrace
        self._ground_strip(
            [(138.8, -163.5), (138.8, -175.6), (121.0, -174.4)],
            half_w=1.25, lift=0.175, hex_col=WALKWAY_PAVER_HEX, step_m=3.0, clear_r=2.4,
        )

    def build_curved_parking_shed(self, cx: float, side: float) -> None:
        """Long open-sided barrel-vaulted pale mint-white shed with a drop awning on its aisle side."""
        cy = SHED_Y
        half_w, half_l = 2.60, SHED_HALF_L
        rot = 0.0
        self.clear_boxes.append((cx, cy, half_w + 2.4, half_l + 2.0, rot))

        zs = [
            self.terrain.sample(*local_to_world_2d(cx, cy, lx, ly, rot))
            for lx in (-half_w, half_w)
            for ly in (-half_l, 0.0, half_l)
        ]
        z_eave = max(zs) + 2.55
        arch_rise = 0.85
        arch_w = half_w + 0.25
        roof_thick = 0.07

        c_mint = self._rgba(SHED_ROOF_MINT_HEX)
        c_soffit = self._rgba(SHED_SOFFIT_HEX)
        c_awning = self._rgba(SHED_AWNING_HEX)
        c_steel = self._rgba(STEEL_DARK_HEX)
        c_foot = self._rgba(FOOTING_HEX)

        # 6-segment barrel-vaulted roof (upper + underside + arched end fascia rims)
        n_seg = 6
        ca, sa = math.cos(rot), math.sin(rot)

        def _pt(lx: float, ly: float, wz: float) -> bmesh.types.BMVert:
            return self.static_bm.verts.new((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, wz))

        top_s, top_n, bot_s, bot_n = [], [], [], []
        for i in range(n_seg + 1):
            t = -1.0 + 2.0 * i / n_seg
            lx = t * arch_w
            dz = arch_rise * (1.0 - t * t)
            top_s.append(_pt(lx, -half_l - 0.30, z_eave + dz + roof_thick))
            top_n.append(_pt(lx, +half_l + 0.30, z_eave + dz + roof_thick))
            bot_s.append(_pt(lx, -half_l - 0.30, z_eave + dz))
            bot_n.append(_pt(lx, +half_l + 0.30, z_eave + dz))

        for i in range(n_seg):
            add_quad_vc(self.static_bm, self.static_col, top_s[i], top_s[i + 1], top_n[i + 1], top_n[i], c_mint)
            add_quad_vc(self.static_bm, self.static_col, bot_n[i], bot_n[i + 1], bot_s[i + 1], bot_s[i], c_soffit)
            # South & North arched end-rims
            add_quad_vc(self.static_bm, self.static_col, bot_s[i], bot_s[i + 1], top_s[i + 1], top_s[i], c_steel)
            add_quad_vc(self.static_bm, self.static_col, top_n[i], top_n[i + 1], bot_n[i + 1], bot_n[i], c_steel)

        # Secondary sloped pale front drop awning valance, facing the aisle
        ax0 = _pt(side * (arch_w - 0.05), -half_l - 0.25, z_eave + 0.04)
        ax1 = _pt(side * (arch_w - 0.05), +half_l + 0.25, z_eave + 0.04)
        ax2 = _pt(side * (arch_w + 0.42), +half_l + 0.25, z_eave - 0.56)
        ax3 = _pt(side * (arch_w + 0.42), -half_l - 0.25, z_eave - 0.56)
        add_quad_vc(self.static_bm, self.static_col, ax3, ax2, ax1, ax0, c_awning)
        add_quad_vc(self.static_bm, self.static_col, ax0, ax1, ax2, ax3, c_soffit)

        # 6 pairs of slender dark steel columns + low concrete plinth footings
        n_bays = 6
        for bi in range(n_bays):
            ly = -half_l + 1.0 + (2.0 * (half_l - 1.0) * bi) / (n_bays - 1)
            for side_x in (-(half_w - 0.30), half_w - 0.30):
                px, py = local_to_world_2d(cx, cy, side_x, ly, rot)
                gz = self.terrain.sample(px, py)
                self._sbox(px, py, gz - 0.5, gz + 0.28, 0.16, 0.16, c_foot, c_foot, rot)
                self._sbox(px, py, gz + 0.28, z_eave + 0.06, 0.08, 0.08, c_steel, c_steel, rot)

    def build_delivery_cycle_building(self) -> None:
        """1-storey Delivery / Parcel Pickup & Cycle Repair building north of the mid-block walkway."""
        cx, cy = 134.2, -183.0
        hx, hy = 3.00, 4.90
        rot = ROAD_ROT
        self.clear_boxes.append((cx, cy, hx + 2.5, hy + 2.2, rot))

        zs = [
            self.terrain.sample(*local_to_world_2d(cx, cy, lx, ly, rot))
            for lx in (-hx, hx)
            for ly in (-hy, hy)
        ]
        z_bot = min(zs) - 0.8
        z_gnd = max(zs) + 0.15
        z_eave = z_gnd + 3.45

        c_plinth = self._rgba(DELIVERY_PLINTH_HEX)
        c_wall = self._rgba(DELIVERY_WALL_HEX)
        c_eave = self._rgba(DELIVERY_EAVE_HEX)
        c_roof = self._rgba(DELIVERY_ROOF_HEX)
        c_wframe = self._rgba(WINDOW_FRAME_HEX)
        c_glass = self._rgba(GLASS_DARK_HEX)
        c_steel = self._rgba(STEEL_DARK_HEX)
        c_sign = self._rgba(SIGN_WHITE_HEX)

        # Masonry plinth + main cream walls + projecting concrete chajja eave
        self._sbox(cx, cy, z_bot, z_gnd + 0.30, hx + 0.14, hy + 0.14, c_plinth, c_plinth, rot)
        self._sbox(cx, cy, z_gnd + 0.30, z_eave, hx, hy, c_wall, c_wall, rot)
        self._sbox(cx, cy, z_eave - 0.15, z_eave + 0.04, hx + 0.36, hy + 0.34, c_eave, c_eave, rot)

        # Bright off-white low-slope corrugated metal over-roof (gabled N-S ridge)
        add_gabled_roof_vc(
            self.static_bm, self.static_col, cx, cy, z_eave + 0.08, z_eave + 0.48,
            hx + 0.48, hy + 0.45, c_roof, c_wframe, rot_rad=rot, ridge_along_x=False, soffit_rgba=c_eave,
        )

        # East road-facing facade: 3 crisp white-framed 2x3 grid windows + shaded parcel pickup doorway bay
        for ly_w in (-0.30, 1.85, 3.65):
            wx, wy = local_to_world_2d(cx, cy, hx + 0.03, ly_w, rot)
            self._sbox(wx, wy, z_gnd + 1.05, z_gnd + 2.65, 0.03, 0.72, c_wframe, c_wframe, rot)
            wx_g, wy_g = local_to_world_2d(cx, cy, hx + 0.05, ly_w, rot)
            self._sbox(wx_g, wy_g, z_gnd + 1.13, z_gnd + 2.57, 0.02, 0.64, c_glass, c_glass, rot)
            self._sbox(wx_g, wy_g, z_gnd + 1.82, z_gnd + 1.88, 0.03, 0.66, c_wframe, c_wframe, rot)
            self._sbox(wx_g, wy_g, z_gnd + 1.13, z_gnd + 2.57, 0.03, 0.04, c_wframe, c_wframe, rot)
        # Shaded parcel pickup counter doorway on south half of East wall
        dx, dy = local_to_world_2d(cx, cy, hx + 0.04, -2.85, rot)
        self._sbox(dx, dy, z_gnd + 0.30, z_gnd + 2.45, 0.04, 0.85, c_glass, c_glass, rot)
        ax, ay = local_to_world_2d(cx, cy, hx + 0.55, -2.85, rot)
        self._sbox(ax, ay, z_gnd + 2.55, z_gnd + 2.68, 0.55, 1.25, c_eave, c_eave, rot)

        # White campus signboard on two dark steel posts in dirt forecourt
        sx, sy = 141.5, -179.0
        sgz = self.terrain.sample(sx, sy)
        for dy_p in (-0.32, 0.32):
            px, py = local_to_world_2d(sx, sy, 0.0, dy_p, rot)
            self._sbox(px, py, sgz - 0.4, sgz + 1.75, 0.04, 0.04, c_steel, c_steel, rot)
        self._sbox(sx, sy, sgz + 1.10, sgz + 1.75, 0.04, 0.45, c_sign, c_sign, rot)

        # 4 low-poly parked bicycles / two-wheelers along the Cycle Repair / Delivery yard
        for bx, by, brot in (
            (138.9, -180.5, 0.15),
            (139.2, -181.6, 0.08),
            (139.5, -182.8, 0.12),
            (139.1, -184.4, 0.22),
        ):
            self._add_two_wheeler(bx, by, brot, c_steel, self._rgba(CAR_SILVER_HEX))

    def build_gazebo_and_raised_terrace(self) -> None:
        """Raised stone-retained terrace + dark-roofed semi-enclosed utility gazebo opposite Hall Rd."""
        tcx, tcy = 145.6, -170.0
        thx, thy = 5.60, 4.90
        rot = ROAD_ROT
        self.clear_boxes.append((tcx, tcy, thx + 1.8, thy + 1.8, rot))

        zs = [
            self.terrain.sample(*local_to_world_2d(tcx, tcy, lx, ly, rot))
            for lx in (-thx, thx)
            for ly in (-thy, thy)
        ]
        z_bot = min(zs) - 0.8
        z_terr = max(zs) + 0.80

        c_stone = self._rgba(STONE_WALL_HEX)
        c_coping = self._rgba(STONE_COPING_HEX)
        c_lawn = self._rgba(TERRACE_LAWN_HEX)
        c_hedge = self._rgba(HEDGE_GREEN_HEX)
        c_roof = self._rgba(GAZEBO_ROOF_HEX)
        c_soffit = self._rgba(GAZEBO_SOFFIT_HEX)
        c_booth = self._rgba(GAZEBO_BOOTH_HEX)
        c_steel = self._rgba(STEEL_DARK_HEX)
        c_grille = self._rgba(GRILLE_WHITE_HEX)

        # Raised terrace stone core + flat granite coping lip + grass top
        self._sbox(tcx, tcy, z_bot, z_terr - 0.08, thx, thy, c_stone, c_lawn, rot)
        self._sbox(tcx, tcy, z_terr - 0.08, z_terr + 0.02, thx + 0.14, thy + 0.14, c_coping, c_coping, rot)
        self._sbox(tcx, tcy, z_terr + 0.02, z_terr + 0.05, thx - 0.28, thy - 0.28, c_lawn, c_lawn, rot)

        # Concrete access steps on North edge (toward Anokha Hub East granite plaza)
        for si in range(3):
            step_x, step_y = local_to_world_2d(tcx, tcy, 2.8, thy + 0.30 + si * 0.32, rot)
            step_top = z_terr - 0.18 * (si + 1)
            self._sbox(step_x, step_y, z_bot, step_top, 1.15, 0.22, c_coping, c_coping, rot)

        # Clipped dark-green border hedges along North-West & East terrace coping
        for hx_l, hy_l, h_hx, h_hy in (
            (-2.1, thy - 0.45, 2.6, 0.35),
            (thx - 0.45, -1.6, 0.35, 2.8),
        ):
            hx_w, hy_w = local_to_world_2d(tcx, tcy, hx_l, hy_l, rot)
            self._sbox(hx_w, hy_w, z_terr + 0.02, z_terr + 0.56, h_hx, h_hy, c_hedge, c_hedge, rot)

        # Dark-roofed semi-enclosed utility gazebo on terrace
        gcx, gcy = local_to_world_2d(tcx, tcy, 0.0, -0.20, rot)
        ghx, ghy = 2.60, 2.80
        z_eave = z_terr + 3.15
        z_peak = z_eave + 0.85

        # 6 slender dark steel support posts
        for lx_p in (-ghx + 0.25, ghx - 0.25):
            for ly_p in (-ghy + 0.25, 0.0, ghy - 0.25):
                px, py = local_to_world_2d(gcx, gcy, lx_p, ly_p, rot)
                self._sbox(px, py, z_terr, z_eave + 0.04, 0.07, 0.07, c_steel, c_steel, rot)

        # Dark charcoal-brown hipped corrugated metal roof
        add_hipped_roof_vc(
            self.static_bm, self.static_col, gcx, gcy, z_eave, z_peak,
            ghx + 0.50, ghy + 0.50, c_roof, rot_rad=rot, soffit_rgba=c_soffit,
        )

        # Light-grey plastered concrete utility booth sheltered under the canopy
        bx, by = local_to_world_2d(gcx, gcy, -0.55, 0.0, rot)
        self._sbox(bx, by, z_terr + 0.02, z_terr + 2.45, 1.45, 1.75, c_booth, c_booth, rot)

        # White-painted metal lattice/grille gate enclosing the East (road-facing) bay
        gx_e, gy_e = local_to_world_2d(gcx, gcy, ghx - 0.25, 0.0, rot)
        self._sbox(gx_e, gy_e, z_terr + 2.18, z_terr + 2.25, 0.04, ghy - 0.30, c_grille, c_grille, rot)
        self._sbox(gx_e, gy_e, z_terr + 1.15, z_terr + 1.22, 0.04, ghy - 0.30, c_grille, c_grille, rot)
        self._sbox(gx_e, gy_e, z_terr + 0.12, z_terr + 0.19, 0.04, ghy - 0.30, c_grille, c_grille, rot)
        for ly_b in (-1.75, -0.90, 0.0, 0.90, 1.75):
            bx_g, by_g = local_to_world_2d(gcx, gcy, ghx - 0.25, ly_b, rot)
            self._sbox(bx_g, by_g, z_terr + 0.12, z_terr + 2.25, 0.035, 0.035, c_grille, c_grille, rot)

    def build_plaza_wall_and_street_furniture(self) -> None:
        """Anokha plaza stone planter wall, hooded bins and parked vehicles."""
        c_stone = self._rgba(STONE_WALL_HEX)
        c_coping = self._rgba(STONE_COPING_HEX)
        c_steel = self._rgba(STEEL_DARK_HEX)
        c_green_bin = self._rgba(BIN_GREEN_HEX)
        c_teal_bin = self._rgba(BIN_TEAL_HEX)

        # 1. Anokha Hub East plaza low rough-stone retaining/planter wall along Main Rd (split for wide entry gap)
        for wx, wy, hy_w in ((155.8, -160.2, 3.2), (154.7, -147.8, 2.8)):
            gz = self.terrain.sample(wx, wy)
            self._sbox(wx, wy, gz - 0.6, gz + 0.62, 0.26, hy_w, c_stone, c_stone, ROAD_ROT)
            self._sbox(wx, wy, gz + 0.62, gz + 0.70, 0.32, hy_w + 0.06, c_coping, c_coping, ROAD_ROT)

        # 3. Hooded plastic trash bins on dark steel frames
        def _bin(tx: float, ty: float, bin_rgba: Any) -> None:
            gz = self.terrain.sample(tx, ty)
            self._sbox(tx, ty, gz - 0.3, gz + 0.28, 0.20, 0.20, c_steel, c_steel, ROAD_ROT)
            self._sbox(tx, ty, gz + 0.28, gz + 0.88, 0.22, 0.22, bin_rgba, bin_rgba, ROAD_ROT)
            self._sbox(tx, ty, gz + 0.88, gz + 1.04, 0.24, 0.24, bin_rgba, bin_rgba, ROAD_ROT)

        _bin(x_west_curb(-210.5) - 1.75, -210.5, c_green_bin)
        _bin(152.2, -187.0, c_teal_bin)
        _bin(138.3, -173.8, c_teal_bin)

        # 4. Two-wheelers under both sheds, a few cars in the north lot, cars, scooters and buses in the south lot
        silver, navy, white = (self._rgba(h) for h in (CAR_SILVER_HEX, CAR_NAVY_HEX, CAR_WHITE_HEX))
        for sx, _ in SHEDS:
            for k in range(18):
                if k % 7 != 5:
                    self._add_two_wheeler(sx, SHED_Y - SHED_HALF_L + 2.0 + 1.75 * k, 0.0, c_steel,
                                          (silver, navy)[k % 2])
        self._add_car(140.0, -198.0, 0.5 * math.pi, white, tall_van=True)
        self._add_car(153.5, -243.0, 0.0, silver)
        self._add_car(127.5, -243.0, 0.0, navy)
        x0, x1, _, _ = LOT_SOUTH
        for k, body in ((1, white), (2, silver), (5, navy), (8, white)):
            self._add_car(x0 + 3.0, -322.0 + 4.0 * k, 0.5 * math.pi, body)
        for k in range(10):
            self._add_two_wheeler(x1 - 2.4, -306.0 + 1.6 * k, 0.0, c_steel, (navy, silver)[k % 2])
        for bx, by in ((x1 - 3.4, -283.0), (x1 - 7.6, -285.0)):
            self._add_bus(bx, by)

    def _add_bus(self, cx: float, cy: float) -> None:
        """Yellow college bus, nose to the north."""
        gz = self.terrain.sample(cx, cy) + 0.18
        yellow, glass = self._rgba(BUS_YELLOW_HEX), self._rgba(GLASS_DARK_HEX)
        self._sbox(cx, cy, gz + 0.45, gz + 1.55, 1.25, 4.6, yellow, yellow, 0.0)
        self._sbox(cx, cy, gz + 1.55, gz + 2.45, 1.22, 4.45, glass, glass, 0.0)
        self._sbox(cx, cy, gz + 2.45, gz + 2.95, 1.25, 4.6, yellow, yellow, 0.0)
        for k in (-3.0, 0.0, 3.0):
            self._sbox(cx, cy + k, gz + 1.55, gz + 2.45, 1.26, 0.09, yellow, yellow, 0.0)
        for k in (-3.1, 3.1):
            self._sbox(cx, cy + k, gz, gz + 0.62, 1.29, 0.48, self._rgba(TYRE_HEX), self._rgba(TYRE_HEX), 0.0)

    def build_service_blocks(self) -> None:
        """Single-storey cream buildings with low white roofs: parcel pickup and other campus services."""
        wall, plinth, eave = (self._rgba(h) for h in (DELIVERY_WALL_HEX, DELIVERY_PLINTH_HEX, DELIVERY_EAVE_HEX))
        roof, frame = self._rgba(DELIVERY_ROOF_HEX), self._rgba(WINDOW_FRAME_HEX)
        glass, steel = self._rgba(GLASS_DARK_HEX), self._rgba(STEEL_DARK_HEX)
        for cx, cy, hx, hy in SERVICE_BLOCKS:
            self.clear_boxes.append((cx, cy, hx + 1.6, hy + 1.4, 0.0))
            zs = [self.terrain.sample(cx + sx * hx, cy + sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
            z0 = max(zs) + 0.2
            top = z0 + 3.3
            self._sbox(cx, cy, min(zs) - 0.8, z0 + 0.3, hx + 0.14, hy + 0.14, plinth, plinth, 0.0)
            self._sbox(cx, cy, z0 + 0.3, top, hx, hy, wall, wall, 0.0)
            self._sbox(cx, cy, top - 0.15, top + 0.05, hx + 0.4, hy + 0.35, eave, eave, 0.0)
            add_gabled_roof_vc(
                self.static_bm, self.static_col, cx, cy, top + 0.08, top + 0.75, hx + 0.55, hy + 0.5, roof, frame,
                rot_rad=0.0, ridge_along_x=False, soffit_rgba=eave,
            )
            face = cx + hx + 0.04
            bays = int(2 * hy // 3.4)
            for k in range(bays):
                y = cy - hy + (k + 0.5) * 2 * hy / bays
                if k % 3 == 1:  # counter doorway under its own small canopy
                    self._sbox(face, y, z0 + 0.3, z0 + 2.45, 0.04, 0.85, glass, glass, 0.0)
                    self._sbox(face + 0.55, y, z0 + 2.55, z0 + 2.68, 0.55, 1.2, eave, eave, 0.0)
                else:
                    self._sbox(face, y, z0 + 1.0, z0 + 2.5, 0.03, 0.9, frame, frame, 0.0)
                    self._sbox(face + 0.03, y, z0 + 1.08, z0 + 2.42, 0.02, 0.8, glass, glass, 0.0)
                    self._sbox(face + 0.05, y, z0 + 1.08, z0 + 2.42, 0.02, 0.04, frame, frame, 0.0)
    def build_open_sheds(self) -> None:
        """Big sheds with a back wall, two side walls and a gabled metal roof; the front is left open."""
        wall, plinth, eave = (self._rgba(h) for h in (DELIVERY_WALL_HEX, DELIVERY_PLINTH_HEX, DELIVERY_EAVE_HEX))
        roof, frame = self._rgba(DELIVERY_ROOF_HEX), self._rgba(WINDOW_FRAME_HEX)
        steel, inside = self._rgba(STEEL_DARK_HEX), self._rgba("#8F8A80")
        for cx, cy, hx, hy in OPEN_SHEDS:
            self.clear_boxes.append((cx, cy, hx + 1.6, hy + 1.2, 0.0))
            zs = [self.terrain.sample(cx + sx * hx, cy + sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
            z0 = max(zs) + 0.2
            top = z0 + 3.9
            self._sbox(cx, cy, min(zs) - 0.8, z0, hx, hy, plinth, inside, 0.0)  # floor slab
            self._sbox(cx - hx + 0.14, cy, z0, top, 0.14, hy, wall, wall, 0.0)  # back
            for side in (-1.0, 1.0):
                self._sbox(cx, cy + side * (hy - 0.14), z0, top, hx, 0.14, wall, wall, 0.0)
            self._sbox(cx + hx - 0.14, cy, z0, top - 0.05, 0.09, 0.09, steel, steel, 0.0)  # middle front post
            self._sbox(cx + hx - 0.14, cy, top - 0.35, top, 0.12, hy, steel, steel, 0.0)  # front beam
            add_gabled_roof_vc(
                self.static_bm, self.static_col, cx, cy, top, top + 1.0, hx + 0.55, hy + 0.35, roof, frame,
                rot_rad=0.0, ridge_along_x=False, soffit_rgba=eave,
            )

    def build_banyan(self, context: dict[str, Any]) -> None:
        """Banyan in its round stone seat, on a disc of bare earth: the same tree as the ones by AB-1."""
        x, y = BANYAN_XY
        earth = self._rgba("#8A6A4B")
        rim = [(x + BANYAN_SEAT_M * math.cos(math.tau * k / 16), y + BANYAN_SEAT_M * math.sin(math.tau * k / 16))
               for k in range(16)]
        for a, b in zip(rim, rim[1:] + rim[:1]):
            verts = [self.ground_bm.verts.new((px, py, self.terrain.sample(px, py) + 0.24)) for px, py in ((x, y), a, b)]
            add_tri_vc(self.ground_bm, self.ground_col, tuple(verts), earth)
        trunk = _Draw(self.terrain)
        _banyan(trunk, x, y, random.Random(319))
        trunk.finish("STATIC_HeroAccents_AnokhaBanyan", context["mat_hero_accents"])

    def _add_car(self, cx: float, cy: float, rot: float, body_rgba: Any, tall_van: bool = False) -> None:
        gz = self.terrain.sample(cx, cy) + 0.18
        c_glass = self._rgba(GLASS_DARK_HEX)
        c_tyre = self._rgba(TYRE_HEX)
        top_z = gz + (1.68 if tall_van else 1.38)
        # Body aligned with +ly along lane (hx=0.92 width, hy=2.15 length)
        self._sbox(cx, cy, gz + 0.22, gz + 0.92, 0.92, 2.15, body_rgba, body_rgba, rot)
        cab_y = 0.0 if tall_van else -0.18
        cab_hy = 1.65 if tall_van else 1.10
        cx_c, cy_c = local_to_world_2d(cx, cy, 0.0, cab_y, rot)
        self._sbox(cx_c, cy_c, gz + 0.92, top_z, 0.84, cab_hy, c_glass, body_rgba, rot)
        for sy in (-1.30, 1.30):
            wx, wy = local_to_world_2d(cx, cy, 0.0, sy, rot)
            self._sbox(wx, wy, gz, gz + 0.28, 0.95, 0.30, c_tyre, c_tyre, rot)

    def _add_two_wheeler(self, cx: float, cy: float, rot: float, frame_rgba: Any, body_rgba: Any) -> None:
        gz = self.terrain.sample(cx, cy) + 0.11
        self._sbox(cx, cy, gz, gz + 0.36, 0.68, 0.08, frame_rgba, frame_rgba, rot)
        self._sbox(cx, cy, gz + 0.36, gz + 0.62, 0.42, 0.09, body_rgba, body_rgba, rot)

    def build_tree_zone(self, context: dict[str, Any]) -> None:
        """Curated Ettimadai shade & palm canopy across the entire corridor (Tennis Courts -> Anokha Hub, `0` GLB tris)."""
        ring = [
            (113.0, -364.0),
            (x_west_curb(-364.0) - 0.5, -364.0),
            (x_west_curb(-310.0) - 0.5, -310.0),
            (x_west_curb(-262.0) - 0.5, -262.0),
            (x_west_curb(-230.0) - 0.5, -230.0),
            (x_west_curb(-190.0) - 0.5, -190.0),
            (x_west_curb(-142.0) - 0.5, -142.0),
            (113.0, -142.0),
            (113.0, -190.0),
            (107.0, -193.0),
            (107.0, -256.0),
            (113.0, -259.0),
        ]

        # Build curated tree spots clear of all pads, lanes, sheds, terrace, plaza, tennis courts & garden
        trees: list[tuple[float, float, int, float, int]] = []

        def _clear(tx: float, ty: float) -> bool:
            # Exclude inside Anokha Hub OSM bounds (115.5..138.8, -176.2..-144.8)
            if 114.5 <= tx <= 139.5 and -177.2 <= ty <= -144.2:
                return False
            # Exclude Tennis Courts & Maitheyi Hostel Garden footprint (x < 144, y in -366..-276)
            if tx < 144.5 and -366.0 <= ty <= -275.0:
                return False
            for cx, cy, hx, hy, rot in self.clear_boxes:
                dx, dy = tx - cx, ty - cy
                ca, sa = math.cos(-rot), math.sin(-rot)
                lx = dx * ca - dy * sa
                ly = dx * sa + dy * ca
                if abs(lx) < hx + 1.2 and abs(ly) < hy + 1.2:
                    return False
            for pts, cr in self.clear_lines:
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    dx, dy = bx - ax, by - ay
                    l2 = dx * dx + dy * dy
                    t = max(0.0, min(1.0, ((tx - ax) * dx + (ty - ay) * dy) / max(l2, 1e-8)))
                    if math.hypot(tx - (ax + t * dx), ty - (ay + t * dy)) < cr:
                        return False
            return True

        # 1. A few shade trees along the lot edges, as they stand in the owner's photos
        for k, (tx, ty) in enumerate(((126.5, -258.0), (127.0, -192.0), (155.5, -193.0), (109.0, -226.0),
                                      (135.0, -331.0), (162.0, -330.0), (163.0, -265.5), (135.0, -300.0))):
            trees.append((tx, ty, 1, 0.9 + 0.08 * (k % 3), k % 4))

        # 2. Uniform green belt between Tennis Courts / Maitheyi Garden and Amrita Univ main Rd (y=-358..-268)
        s_idx = 0
        for sy in (-356.0, -346.0, -336.0, -326.0, -316.0, -306.0, -296.0, -286.0, -276.0, -268.0):
            curb_x = x_west_curb(sy)
            for off_x in (4.2, 11.5, 18.8):
                tx = curb_x - off_x + (1.0 if s_idx % 2 else -0.9)
                ty = sy + (0.8 if (s_idx // 2) % 2 else -0.8)
                if _clear(tx, ty):
                    ttype = 0 if (s_idx % 5 == 2) else 1
                    trees.append((round(tx, 1), round(ty, 1), ttype, 0.90 + 0.08 * (s_idx % 3), s_idx % 4))
                s_idx += 1

        # 3. Roadside verge canopy between Car Park lane / Delivery / Gazebo and Amrita Univ main Rd
        for ri, ry in enumerate((-241.0, -228.0, -215.0, -201.0, -184.5, -177.2)):
            rx = x_west_curb(ry) - 3.9
            if _clear(rx, ry):
                trees.append((round(rx, 1), round(ry, 1), 1, 0.96 + 0.06 * (ri % 3), ri % 4))

        # 4. Framing shade trees north of Anokha Hub plaza & south of Y-entry
        for fx, fy, ft, fsc, fsh in (
            (143.5, -143.2, 1, 1.05, 1),
            (150.5, -143.6, 1, 0.98, 2),
            (136.5, -252.5, 1, 1.04, 0),
            (142.8, -254.0, 0, 0.95, 2),
            (126.5, -253.0, 1, 1.00, 3),
        ):
            if _clear(fx, fy):
                trees.append((fx, fy, ft, fsc, fsh))

        outlines = [[(px, -pz) for px, pz in item["footprintXZ"]] for item in context["inspectables"]
                    if len(item.get("footprintXZ", [])) > 2]
        marked = [(x, y, 1, 0.88 + 0.07 * (i % 4), (0, 1, 2, 4)[i % 4]) for i, (x, y) in enumerate(MARKED_TREES)]
        # the banyan's wide crown is instanced, so it costs the model nothing
        marked += [(BANYAN_XY[0], BANYAN_XY[1], 1, 2.0, 1), (BANYAN_XY[0] + 1.6, BANYAN_XY[1] + 1.0, 1, 1.9, 0),
                   (BANYAN_XY[0] - 1.8, BANYAN_XY[1] - 0.6, 1, 1.9, 2)]
        for x, y, kind, scale, shade in marked:
            while any(inside(x, y, outline) for outline in outlines):  # a mark on a wall moves just clear of it
                y -= 2.0
            trees[:] = [t for t in trees if math.dist((t[0], t[1]), (x, y)) > 2.5 or math.dist((x, y), BANYAN_XY) < 3.0]
            if inside(x, y, ring):
                trees.append((round(x, 1), round(y, 1), kind, scale, shade))
            else:
                context["hand_tree_spots"].append((round(x, 1), round(y, 1), kind, (scale, scale), shade))

        context.setdefault("tree_zones", []).append(
            {
                "ring": ring,
                "trees": trees,
                "clear_lines": self.clear_lines,
            }
        )

    def finish(self, context: dict[str, Any]) -> None:
        mat = context["mat_hero_accents"]
        for mesh_name, bm in (
            ("GROUND_AnokhaCarPark", self.ground_bm),
            ("STATIC_HeroAccents_AnokhaCarPark", self.static_bm),
        ):
            bm.normal_update()
            mesh = bpy.data.meshes.new(mesh_name)
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(mesh_name, mesh)
            bpy.context.scene.collection.objects.link(obj)


def build_hero(context: dict[str, Any]) -> None:
    """Build West Car Park, Curved Shed, Delivery/Cycle Building, Gazebo Terrace & Anokha Plaza."""
    builder = _AnokhaCarParkBuilder(context)
    builder.build_grounds()
    for cx, side in SHEDS:
        builder.build_curved_parking_shed(cx, side)
    builder.build_service_blocks()
    builder.build_open_sheds()
    builder.build_banyan(context)
    builder.build_delivery_cycle_building()
    builder.build_gazebo_and_raised_terrace()
    builder.build_plaza_wall_and_street_furniture()
    builder.build_tree_zone(context)
    builder.finish(context)
