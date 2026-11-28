"""Swimming Pool Complex (open-air 50m Olympic + north toddler pools, 3-side compound walls,
front-only south entrance pavilion with W-W-W zigzag canopy & steel-truss roof, widened side-parking
forecourt & palm-ringed triangular island) and AB-3 <-> Pool small arched bridge & vine pergola.

Photo-verified against owner site photos + Esri satellite `pool_ab3_sat.jpg`.
Enforces a wide tree-free corridor over the small arched bridge and pergola so it reads cleanly.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models import HERO_POOL_DECK_ID, HERO_POOL_WATER_ID
from hero_models.geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_quad_vc,
    add_tri_vc,
    srgb_hex_to_linear_rgba,
)
from terrain_utils import latlon_to_blender_xy

# Swimming Pool entrance & roof palette (sampled from site photos + `pool_ab3_sat.jpg`)
STUCCO_CREAM_HEX = "#EAE7DC"
PLINTH_BRICK_HEX = "#A64F3D"
TERRACOTTA_PILASTER_HEX = "#C97053"
TERRACOTTA_ROOF_HEX = "#C86747"
ZIGZAG_TOP_HEX = "#F3F1EC"
ZIGZAG_UNDER_HEX = "#D6D2C9"
STEEL_COL_HEX = "#3D464E"
STEEL_TRUSS_HEX = "#46515B"
SHED_ROOF_TOP_HEX = "#7292B8"      # Weathered steel-blue corrugated roof over front pavilion (matches sat ref)
SHED_ROOF_UNDER_HEX = "#4F5D6B"
SHED_FASCIA_HEX = "#D5DDE6"
WINDOW_DARK_HEX = "#292F32"
WOOD_DOOR_HEX = "#6B3A24"
SIGN_DARK_HEX = "#242B30"
SIGN_TEXT_HEX = "#ECEAE4"
STEP_GRANITE_HEX = "#C2BEB6"
STEP_BLUE_STRIP_HEX = "#2D6DA3"
STONE_WALL_HEX = "#8C7766"
STONE_COPING_HEX = "#D6CFC2"
LAWN_ISLAND_HEX = "#5B9B3E"
LAWN_BED_HEX = "#58933C"
PARKING_LINE_HEX = "#E0E2E6"
BIN_GREEN_HEX = "#2C7A3F"
GATE_PILLAR_HEX = "#9C9488"
GATE_PILLAR_TRIM_HEX = "#CFC8BC"
BISMARCK_CROWN_HEX = "#92B0A2"
BISMARCK_LIGHT_HEX = "#A8C3B6"
TRUNK_HEX = "#7E6449"
HIBISCUS_LEAF_HEX = "#3A7D32"
HIBISCUS_BLOOM_HEX = "#D9423B"

# AB-3 <-> Pool bridge & pergola palette (sampled from site photos 1, 2, 6)
GRANITE_WALK_HEX = "#B4B0A8"
WALK_CURB_HEX = "#847E76"
PERGOLA_HOOP_HEX = "#3B4248"
VINE_OUTER_HEX = "#45843D"
VINE_MID_HEX = "#559646"
VINE_INNER_HEX = "#34682E"
VINE_BLOOM_HEX = "#8C76C9"
BRIDGE_DECK_HEX = "#C8C3BA"
BRIDGE_SIDE_HEX = "#807C75"
BRIDGE_RAIL_HEX = "#444B50"
CULVERT_WALL_HEX = "#6B5B4B"
CULVERT_BED_HEX = "#38322C"
LAMP_SILVER_HEX = "#C6CACF"
LAMP_HEAD_HEX = "#ECEFF2"

# Pedestrian route centerline from Pool SW forecourt -> Pergola -> Small Bridge -> AB-3 east road
P0_FORECOURT = (-202.2, 357.8)
P1_PERGOLA_E = (-208.5, 360.8)
P2_BRIDGE_E = (-221.0, 366.0)
P3_BRIDGE_W = (-229.0, 369.0)
P4_WALK_APEX = (-235.5, 369.0)
P5_AB3_ROAD = (-241.0, 367.8)

# Triangular palm-ringed raised island vertices (inset cleanly inside `way/380702788` loop)
PALM_ISLAND_CORNERS: tuple[tuple[float, float], ...] = (
    (-191.2, 350.0),
    (-188.8, 332.0),
    (-182.6, 325.2),
    (-159.5, 353.8),
)

# Outer stone edge curb along widened west-south-east parking apron (stops cleanly clear of NE entry & SW pergola)
OUTER_PARKING_CURB_XY: tuple[tuple[float, float], ...] = (
    (-203.2, 354.5),
    (-200.8, 345.0),
    (-198.2, 333.5),
    (-194.8, 324.0),
    (-190.2, 319.0),
    (-183.5, 316.8),
    (-177.2, 318.8),
    (-171.8, 324.8),
    (-164.5, 336.5),
    (-157.5, 348.5),
    (-151.0, 355.8),
)


def _fillet_closed_poly(pts: list[tuple[float, float]], radius: float = 2.8, steps: int = 4) -> list[tuple[float, float]]:
    n = len(pts)
    out: list[tuple[float, float]] = []
    for i in range(n):
        a, b, c = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        dab, dbc = math.dist(a, b), math.dist(b, c)
        if dab < 1e-3 or dbc < 1e-3:
            out.append(b)
            continue
        trim = min(radius, dab * 0.38, dbc * 0.38)
        p_in = (b[0] + (a[0] - b[0]) * trim / dab, b[1] + (a[1] - b[1]) * trim / dab)
        p_out = (b[0] + (c[0] - b[0]) * trim / dbc, b[1] + (c[1] - b[1]) * trim / dbc)
        for s in range(steps + 1):
            t = s / steps
            u = 1.0 - t
            out.append((u * u * p_in[0] + 2 * u * t * b[0] + t * t * p_out[0],
                        u * u * p_in[1] + 2 * u * t * b[1] + t * t * p_out[1]))
    return out


def _resample_ring(pts: list[tuple[float, float]], step_m: float, closed: bool) -> list[tuple[float, float]]:
    if len(pts) < 2:
        return pts
    pairs = list(zip(pts, pts[1:] + ([pts[0]] if closed else [])))
    out: list[tuple[float, float]] = [pts[0]]
    for a, b in pairs:
        n = max(1, int(math.ceil(math.dist(a, b) / step_m)))
        for k in range(1, n + 1):
            if closed and b is pts[0] and k == n:
                continue
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def _miter_norm(pts: list[tuple[float, float]], i: int, closed: bool) -> tuple[float, float]:
    n = len(pts)
    pi = (i - 1) % n if closed else max(0, i - 1)
    ni = (i + 1) % n if closed else min(n - 1, i + 1)
    if not closed and (i == 0 or i == n - 1):
        a, b = pts[pi], pts[ni]
        d = max(1e-4, math.hypot(b[0] - a[0], b[1] - a[1]))
        return ((b[1] - a[1]) / d, (a[0] - b[0]) / d)
    a, b, c = pts[pi], pts[i], pts[ni]
    d1, d2 = max(1e-4, math.dist(a, b)), max(1e-4, math.dist(b, c))
    n1 = ((b[1] - a[1]) / d1, (a[0] - b[0]) / d1)
    n2 = ((c[1] - b[1]) / d2, (b[0] - c[0]) / d2)
    mx, my = n1[0] + n2[0], n1[1] + n2[1]
    ml = math.hypot(mx, my)
    if ml < 1e-4:
        return n1
    mx, my = mx / ml, my / ml
    scale = min(1.35, 1.0 / max(0.5, mx * n1[0] + my * n1[1]))
    return (mx * scale, my * scale)


class _PoolSiteBuilder:
    def __init__(self, context: dict[str, Any], pcx: float, pcy: float, long_ang: float,
                 half_len: float, half_wid: float, z_deck: float,
                 deck_bounds_uv: tuple[float, float, float, float]) -> None:
        self.terrain = context["terrain"]
        self.colliders = context["solid_colliders"]
        self.hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
        self.pcx, self.pcy = pcx, pcy
        self.long_ang = long_ang
        self.ca, self.sa = math.cos(long_ang), math.sin(long_ang)  # +v = North along pool
        self.ea_x, self.ea_y = self.sa, -self.ca                   # +u = East across pool
        self.half_len = half_len
        self.half_wid = half_wid
        self.z_deck = z_deck
        self.u_deck_min, self.u_deck_max, self.v_deck_min, self.v_deck_max = deck_bounds_uv
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")

    def _rgba(self, hex_col: str):
        return srgb_hex_to_linear_rgba(hex_col)

    def to_xy(self, u: float, v: float) -> tuple[float, float]:
        return (self.pcx + self.ea_x * u + self.ca * v, self.pcy + self.ea_y * u + self.sa * v)

    def box_uv(self, u0: float, u1: float, v0: float, v1: float, z0: float, z1: float,
               wall_hex: str, cap_hex: str | None = None, emit_bottom: bool = False) -> None:
        cx, cy = self.to_xy(0.5 * (u0 + u1), 0.5 * (v0 + v1))
        add_box_vc(
            self.bm, self.col, cx, cy, z0, z1,
            0.5 * abs(v1 - v0), 0.5 * abs(u1 - u0),
            self._rgba(wall_hex), self._rgba(cap_hex or wall_hex),
            rot_rad=self.long_ang, emit_bottom=emit_bottom,
        )

    def quad_uv_up(self, u0: float, u1: float, v_front: float, z_front: float,
                   v_back: float, z_back: float, hex_col: str) -> None:
        """Emit a single quad facing +Z (outward top) spanning u0..u1 East and v_front..v_back North."""
        p0 = self.bm.verts.new((*self.to_xy(u0, v_front), z_front))
        p1 = self.bm.verts.new((*self.to_xy(u1, v_front), z_front))
        p2 = self.bm.verts.new((*self.to_xy(u1, v_back), z_back))
        p3 = self.bm.verts.new((*self.to_xy(u0, v_back), z_back))
        add_quad_vc(self.bm, self.col, p0, p1, p2, p3, self._rgba(hex_col))

    def quad_uv_down(self, u0: float, u1: float, v_front: float, z_front: float,
                     v_back: float, z_back: float, hex_col: str) -> None:
        """Emit an underside quad facing -Z."""
        p0 = self.bm.verts.new((*self.to_xy(u0, v_front), z_front))
        p1 = self.bm.verts.new((*self.to_xy(u1, v_front), z_front))
        p2 = self.bm.verts.new((*self.to_xy(u1, v_back), z_back))
        p3 = self.bm.verts.new((*self.to_xy(u0, v_back), z_back))
        add_quad_vc(self.bm, self.col, p3, p2, p1, p0, self._rgba(hex_col))

    def beam_3d(self, a_xyz: tuple[float, float, float], b_xyz: tuple[float, float, float],
                half_r: float, hex_col: str) -> None:
        """Emit a square-section steel beam or post between two 3D world points."""
        dx, dy, dz = b_xyz[0] - a_xyz[0], b_xyz[1] - a_xyz[1], b_xyz[2] - a_xyz[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length < 1e-3:
            return
        tx, ty, tz = dx / length, dy / length, dz / length
        if abs(tz) < 0.92:
            ux, uy, uz = -ty, tx, 0.0
        else:
            ux, uy, uz = 1.0, 0.0, 0.0
        ulen = math.hypot(ux, uy)
        ux, uy = ux / ulen, uy / ulen
        vx = ty * uz - tz * uy
        vy = tz * ux - tx * uz
        vz = tx * uy - ty * ux
        rgba = self._rgba(hex_col)
        ring_a = []
        ring_b = []
        for su, sv in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
            ox = (su * ux + sv * vx) * half_r
            oy = (su * uy + sv * vy) * half_r
            oz = (su * uz + sv * vz) * half_r
            ring_a.append(self.bm.verts.new((a_xyz[0] + ox, a_xyz[1] + oy, a_xyz[2] + oz)))
            ring_b.append(self.bm.verts.new((b_xyz[0] + ox, b_xyz[1] + oy, b_xyz[2] + oz)))
        for i in range(4):
            j = (i + 1) % 4
            add_quad_vc(self.bm, self.col, ring_a[i], ring_a[j], ring_b[j], ring_b[i], rgba)

    def add_tree(self, x: float, y: float, ttype: int, sc: tuple[float, float], shade: int) -> None:
        self.hand_trees.append((x, y, ttype, sc, shade))

    def keep_clear_box(self, x0: float, y0: float, x1: float, y1: float) -> None:
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.colliders.append(((x0, y0, x1, y1), [ring]))

    # ------------------------------------------------------------------
    # 1. SOUTH ENTRANCE PAVILION + W-W-W ZIGZAG CANOPY
    # ------------------------------------------------------------------
    def build_south_pavilion(self) -> float:
        v_pav = -(self.half_len + 10.0)
        v_s = v_pav - 2.90
        v_n = v_pav + 2.90
        zd = self.z_deck

        # Terracotta rubble-brick plinth grounded deep into slope
        self.box_uv(-22.1, 22.1, v_s - 0.08, v_n + 0.02, zd - 1.45, zd + 0.55, PLINTH_BRICK_HEX)

        # Cream stucco walls flanking central doorway alcove
        self.box_uv(-22.0, -2.4, v_s, v_n, zd + 0.55, zd + 3.45, STUCCO_CREAM_HEX)
        self.box_uv(2.4, 22.0, v_s, v_n, zd + 0.55, zd + 3.45, STUCCO_CREAM_HEX)
        self.box_uv(-2.4, 2.4, v_s, v_n, zd + 2.85, zd + 3.45, STUCCO_CREAM_HEX)
        self.box_uv(-2.4, 2.4, v_s + 0.55, v_n, zd + 0.55, zd + 2.85, STUCCO_CREAM_HEX)
        self.box_uv(-1.75, 1.75, v_s + 0.45, v_s + 0.56, zd + 0.55, zd + 2.75, WOOD_DOOR_HEX)
        self.box_uv(-1.45, -0.15, v_s + 0.42, v_s + 0.48, zd + 1.45, zd + 2.55, WINDOW_DARK_HEX)
        self.box_uv(0.15, 1.45, v_s + 0.42, v_s + 0.48, zd + 1.45, zd + 2.55, WINDOW_DARK_HEX)

        # Slim terracotta pilasters, dark windows & outer clerestory bands
        for up in (-21.8, -14.6, -7.4, -2.5, 2.5, 7.4, 14.6, 21.8):
            self.box_uv(up - 0.14, up + 0.14, v_s - 0.12, v_s + 0.02, zd + 0.55, zd + 3.45, TERRACOTTA_PILASTER_HEX)
        for uw in (-11.0, -4.8, 4.8, 11.0):
            self.box_uv(uw - 0.95, uw + 0.95, v_s - 0.06, v_s + 0.02, zd + 1.55, zd + 2.55, WINDOW_DARK_HEX)
        for uw0, uw1 in ((-21.2, -15.2), (15.2, 21.2)):
            self.box_uv(uw0, uw1, v_s - 0.05, v_s + 0.02, zd + 2.85, zd + 3.22, WINDOW_DARK_HEX)

        # Dark SWIMMING POOL signboard plaque to left of doors
        self.box_uv(-5.45, -3.55, v_s - 0.09, v_s - 0.01, zd + 2.48, zd + 2.76, SIGN_DARK_HEX)
        self.box_uv(-5.30, -3.70, v_s - 0.10, v_s - 0.08, zd + 2.58, zd + 2.66, SIGN_TEXT_HEX)

        # Sloped warm TERRACOTTA veranda roof skirt
        z_r_hi, z_r_lo = zd + 4.35, zd + 3.18
        v_r_hi, v_r_lo = v_pav - 0.65, v_s - 0.72
        for u0, u1 in ((-22.4, -3.95), (-3.95, 3.95), (3.95, 22.4)):
            v_front = v_r_lo if abs(u0) > 3.9 else v_s - 0.08
            z_front = z_r_lo if abs(u0) > 3.9 else zd + 3.60
            self.quad_uv_up(u0, u1, v_front, z_front, v_r_hi, z_r_hi, TERRACOTTA_ROOF_HEX)
            self.quad_uv_down(u0, u1, v_front, z_front - 0.12, v_r_hi, z_r_hi - 0.12, ZIGZAG_UNDER_HEX)
            p0 = self.bm.verts.new((*self.to_xy(u0, v_front), z_front - 0.12))
            p1 = self.bm.verts.new((*self.to_xy(u1, v_front), z_front - 0.12))
            p2 = self.bm.verts.new((*self.to_xy(u1, v_front), z_front))
            p3 = self.bm.verts.new((*self.to_xy(u0, v_front), z_front))
            add_quad_vc(self.bm, self.col, p0, p1, p2, p3, self._rgba(TERRACOTTA_PILASTER_HEX))

        # 6 square terracotta pier turrets rising along veranda roof
        for up in (-21.8, -13.2, -4.6, 4.6, 13.2, 21.8):
            self.box_uv(up - 0.28, up + 0.28, v_s - 0.24, v_s + 0.30, zd + 3.45, zd + 4.50, TERRACOTTA_PILASTER_HEX)

        # Signature 3-Peak Folded-Plate Zigzag White Concrete Canopy (W-W-W)
        zig_u = (-3.9, -2.6, -1.3, 0.0, 1.3, 2.6, 3.9)
        zig_z = (zd + 3.12, zd + 3.92, zd + 3.12, zd + 3.92, zd + 3.12, zd + 3.92, zd + 3.12)
        thick = 0.18
        v_back, v_tip = v_s + 0.25, v_s - 2.85
        top_f, bot_f, top_b, bot_b = [], [], [], []
        for uk, zk in zip(zig_u, zig_z):
            xf, yf = self.to_xy(uk, v_tip)
            xb, yb = self.to_xy(uk, v_back)
            top_f.append(self.bm.verts.new((xf, yf, zk)))
            bot_f.append(self.bm.verts.new((xf, yf, zk - thick)))
            top_b.append(self.bm.verts.new((xb, yb, zk)))
            bot_b.append(self.bm.verts.new((xb, yb, zk - thick)))
        c_top = self._rgba(ZIGZAG_TOP_HEX)
        c_und = self._rgba(ZIGZAG_UNDER_HEX)
        for k in range(len(zig_u) - 1):
            add_quad_vc(self.bm, self.col, top_f[k], top_f[k + 1], top_b[k + 1], top_b[k], c_top)
            add_quad_vc(self.bm, self.col, bot_b[k], bot_b[k + 1], bot_f[k + 1], bot_f[k], c_und)
            add_quad_vc(self.bm, self.col, bot_f[k], bot_f[k + 1], top_f[k + 1], top_f[k], c_top)
            add_quad_vc(self.bm, self.col, top_b[k], top_b[k + 1], bot_b[k + 1], bot_b[k], c_und)
        add_quad_vc(self.bm, self.col, bot_b[0], bot_f[0], top_f[0], top_b[0], c_top)
        add_quad_vc(self.bm, self.col, top_b[-1], top_f[-1], bot_f[-1], bot_b[-1], c_top)

        # 5 Wide Granite Entrance Steps + Blue/White Tile Top Edge + Green Hooded Bin
        z_entry = self.terrain.sample(*self.to_xy(0.0, v_s - 3.2))
        n_steps = 5
        for s in range(n_steps):
            vs0 = v_s - (s + 1) * 0.56
            vs1 = v_s - s * 0.56
            zt = zd + 0.04 - s * ((zd + 0.04 - (z_entry + 0.25)) / n_steps)
            self.box_uv(-2.75, 2.75, vs0, vs1, z_entry - 0.35, zt,
                        STEP_BLUE_STRIP_HEX if s == 0 else STEP_GRANITE_HEX,
                        STEP_BLUE_STRIP_HEX if s == 0 else STEP_GRANITE_HEX)
        self.box_uv(-3.28, -2.88, v_s - 0.55, v_s - 0.15, z_entry - 0.1, zd + 0.92, BIN_GREEN_HEX)
        return v_pav

    # ------------------------------------------------------------------
    # 2. FRONT-ONLY STEEL-TRUSS SHED ROOF (OPEN-AIR OLYMPIC & TODDLER POOLS!)
    # ------------------------------------------------------------------
    def build_front_shed_roof(self, v_pav: float) -> None:
        """Cover ONLY the South front pavilion strip so both pools stay 100% open-air (matches sat ref)."""
        zd = self.z_deck
        v_south = v_pav - 2.95
        v_north = v_pav + 6.40  # ~9.35m deep front roof strip, stops cleanly short of Olympic pool water!
        z_eave = zd + 7.25
        z_bot_truss = zd + 6.50
        z_ridge = zd + 8.75
        u_col = 21.8

        # Front 6 steel columns rising from terracotta piers + 6 rear steel columns behind pavilion
        for up in (-21.8, -13.2, -4.6, 4.6, 13.2, 21.8):
            self.box_uv(up - 0.09, up + 0.09, v_south - 0.05, v_south + 0.13, zd + 4.48, z_eave, STEEL_COL_HEX)
            self.box_uv(up - 0.09, up + 0.09, v_north - 0.18, v_north, zd - 0.10, z_eave, STEEL_COL_HEX)

        # Open side eave truss chords along West & East edges
        for side in (-1.0, 1.0):
            ax, ay = self.to_xy(side * u_col, v_south)
            bx, by = self.to_xy(side * u_col, v_north)
            self.beam_3d((ax, ay, z_bot_truss), (bx, by, z_bot_truss), 0.06, STEEL_TRUSS_HEX)
            self.beam_3d((ax, ay, z_eave - 0.06), (bx, by, z_eave - 0.06), 0.06, STEEL_TRUSS_HEX)

        # South & North transverse pitched steel trusses
        for vr in (v_south, 0.5 * (v_south + v_north), v_north):
            u_nodes = (-21.8, -14.5, -7.25, 0.0, 7.25, 14.5, 21.8)
            pts_bot = [(*self.to_xy(u, vr), z_bot_truss) for u in u_nodes]
            pts_top = [(*self.to_xy(u, vr), z_eave + (z_ridge - z_eave) * (1.0 - abs(u) / 22.8)) for u in u_nodes]
            self.beam_3d(pts_bot[0], pts_bot[-1], 0.055, STEEL_TRUSS_HEX)
            self.beam_3d(pts_top[0], pts_top[3], 0.055, STEEL_TRUSS_HEX)
            self.beam_3d(pts_top[3], pts_top[-1], 0.055, STEEL_TRUSS_HEX)
            for k in range(len(u_nodes)):
                self.beam_3d(pts_bot[k], pts_top[k], 0.042, STEEL_TRUSS_HEX)
                if k < len(u_nodes) - 1:
                    if k < 3:
                        self.beam_3d(pts_bot[k], pts_top[k + 1], 0.038, STEEL_TRUSS_HEX)
                    else:
                        self.beam_3d(pts_top[k], pts_bot[k + 1], 0.038, STEEL_TRUSS_HEX)

        # Steel-blue corrugated double-pitch roof shell strictly over front pavilion strip
        u_eave = 22.8
        v0, v1 = v_south - 0.55, v_north + 0.55
        thick = 0.14
        for s_sign in (-1.0, 1.0):
            ue = s_sign * u_eave
            if s_sign < 0:
                v_e0 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave))
                v_r0 = self.bm.verts.new((*self.to_xy(0.0, v0), z_ridge))
                v_r1 = self.bm.verts.new((*self.to_xy(0.0, v1), z_ridge))
                v_e1 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave))
                add_quad_vc(self.bm, self.col, v_e0, v_r0, v_r1, v_e1, self._rgba(SHED_ROOF_TOP_HEX))
                u_e0 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave - thick))
                u_r0 = self.bm.verts.new((*self.to_xy(0.0, v0), z_ridge - thick))
                u_r1 = self.bm.verts.new((*self.to_xy(0.0, v1), z_ridge - thick))
                u_e1 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave - thick))
                add_quad_vc(self.bm, self.col, u_e1, u_r1, u_r0, u_e0, self._rgba(SHED_ROOF_UNDER_HEX))
            else:
                v_r0 = self.bm.verts.new((*self.to_xy(0.0, v0), z_ridge))
                v_e0 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave))
                v_e1 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave))
                v_r1 = self.bm.verts.new((*self.to_xy(0.0, v1), z_ridge))
                add_quad_vc(self.bm, self.col, v_r0, v_e0, v_e1, v_r1, self._rgba(SHED_ROOF_TOP_HEX))
                u_r0 = self.bm.verts.new((*self.to_xy(0.0, v0), z_ridge - thick))
                u_e0 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave - thick))
                u_e1 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave - thick))
                u_r1 = self.bm.verts.new((*self.to_xy(0.0, v1), z_ridge - thick))
                add_quad_vc(self.bm, self.col, u_r1, u_e1, u_e0, u_r0, self._rgba(SHED_ROOF_UNDER_HEX))

            f0 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave - thick))
            f1 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave - thick))
            f2 = self.bm.verts.new((*self.to_xy(ue, v1), z_eave))
            f3 = self.bm.verts.new((*self.to_xy(ue, v0), z_eave))
            if s_sign < 0:
                add_quad_vc(self.bm, self.col, f1, f0, f3, f2, self._rgba(SHED_FASCIA_HEX))
            else:
                add_quad_vc(self.bm, self.col, f0, f1, f2, f3, self._rgba(SHED_FASCIA_HEX))

    # ------------------------------------------------------------------
    # 3. 3-SIDE LOW-TO-MEDIUM COMPOUND ENCLOSURE WALLS (W, N, E DECK SIDES)
    # ------------------------------------------------------------------
    def build_perimeter_walls(self, v_pav: float) -> None:
        """Enclose West, North, and East deck perimeter cleanly inside the trimmed pool deck and tie into pavilion."""
        zd = self.z_deck
        uw = self.u_deck_min + 0.38
        ue = self.u_deck_max - 0.38
        vn = self.half_len + 9.8  # ~4.6m past north red wet deck, flush on trimmed north deck edge
        vs_join = v_pav + 1.80  # aligns cleanly behind pavilion wall line

        def _wall_run(u0: float, u1: float, v0: float, v1: float) -> None:
            self.box_uv(u0, u1, v0, v1, zd - 0.15, zd + 0.45, PLINTH_BRICK_HEX)
            self.box_uv(u0, u1, v0, v1, zd + 0.45, zd + 2.15, STUCCO_CREAM_HEX)
            self.box_uv(u0 - 0.05, u1 + 0.05, v0 - 0.05, v1 + 0.05, zd + 2.15, zd + 2.30, TERRACOTTA_ROOF_HEX)

        # Short wing returns tying pavilion ends (+-21.9) out to outer deck corners if deck is wider
        if uw < -22.0:
            _wall_run(uw - 0.18, -21.9, vs_join - 0.18, vs_join + 0.18)
        if ue > 22.0:
            _wall_run(21.9, ue + 0.18, vs_join - 0.18, vs_join + 0.18)

        # West & East compound walls
        _wall_run(uw - 0.18, uw + 0.18, vs_join, vn + 0.18)
        _wall_run(ue - 0.18, ue + 0.18, vs_join, vn + 0.18)
        # North back compound wall
        _wall_run(uw - 0.18, ue + 0.18, vn - 0.18, vn + 0.18)

        # Spaced slim terracotta pilasters along West, East & North compound walls
        v_step = vs_join + 8.5
        while v_step < vn - 3.0:
            for u_side, out_s in ((uw, -1.0), (ue, 1.0)):
                self.box_uv(u_side - 0.24, u_side + 0.24, v_step - 0.18, v_step + 0.18,
                            zd + 0.45, zd + 2.36, TERRACOTTA_PILASTER_HEX)
            v_step += 10.5
        u_step = uw + 8.0
        while u_step < ue - 4.0:
            self.box_uv(u_step - 0.18, u_step + 0.18, vn - 0.24, vn + 0.24,
                        zd + 0.45, zd + 2.36, TERRACOTTA_PILASTER_HEX)
            u_step += 10.5

    # ------------------------------------------------------------------
    # 4. CURVED GARDEN BEDS, WIDENED PARKING CURB/BAYS & PALM ISLAND
    # ------------------------------------------------------------------
    def _draped_planter_bed(self, pts_xy: list[tuple[float, float]], wall_h: float,
                            coping_h: float, wall_hex: str, coping_hex: str, lawn_hex: str) -> None:
        ring = _resample_ring(pts_xy, step_m=2.0, closed=True)
        n = len(ring)
        norms = [_miter_norm(ring, i, closed=True) for i in range(n)]
        area = sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))
        sign = 1.0 if area > 0 else -1.0

        c_wall = self._rgba(wall_hex)
        c_cop = self._rgba(coping_hex)
        c_lawn = self._rgba(lawn_hex)

        cx = sum(p[0] for p in ring) / n
        cy = sum(p[1] for p in ring) / n
        v_center = self.bm.verts.new((cx, cy, self.terrain.sample(cx, cy) + wall_h - 0.06))

        top_in, top_out = [], []
        bot_out, cop_in, cop_out = [], [], []
        for (px, py), (nx, ny) in zip(ring, norms):
            ox, oy = nx * sign, ny * sign
            z = self.terrain.sample(px, py)
            p_in_x, p_in_y = px - ox * 0.24, py - oy * 0.24
            p_out_x, p_out_y = px + ox * 0.08, py + oy * 0.08
            bot_out.append(self.bm.verts.new((px, py, z - 0.35)))
            top_out.append(self.bm.verts.new((px, py, z + wall_h)))
            top_in.append(self.bm.verts.new((p_in_x, p_in_y, z + wall_h - 0.06)))
            cop_in.append(self.bm.verts.new((p_in_x, p_in_y, z + wall_h + coping_h)))
            cop_out.append(self.bm.verts.new((p_out_x, p_out_y, z + wall_h + coping_h)))

        for i in range(n):
            j = (i + 1) % n
            add_quad_vc(self.bm, self.col, bot_out[i], bot_out[j], top_out[j], top_out[i], c_wall)
            add_quad_vc(self.bm, self.col, top_out[i], top_out[j], cop_out[j], cop_out[i], c_cop)
            add_quad_vc(self.bm, self.col, cop_out[i], cop_out[j], cop_in[j], cop_in[i], c_cop)
            if sign > 0:
                add_tri_vc(self.bm, self.col, (top_in[i], top_in[j], v_center), c_lawn)
            else:
                add_tri_vc(self.bm, self.col, (top_in[j], top_in[i], v_center), c_lawn)

    def _curb_strip_xy(self, pts_xy: list[tuple[float, float]], half_w: float = 0.11,
                       z_top_off: float = 0.34, z_bot_off: float = 0.02) -> None:
        dense = _resample_ring(pts_xy, step_m=1.6, closed=False)
        n = len(dense)
        norms = [_miter_norm(dense, i, closed=False) for i in range(n)]
        c_top = self._rgba(WALK_CURB_HEX)
        c_side = self._rgba(STONE_WALL_HEX)
        l_top, r_top, l_bot, r_bot = [], [], [], []
        for (px, py), (nx, ny) in zip(dense, norms):
            zt = self.terrain.sample(px, py) + z_top_off
            zb = self.terrain.sample(px, py) + z_bot_off
            r_top.append(self.bm.verts.new((px + nx * half_w, py + ny * half_w, zt)))
            l_top.append(self.bm.verts.new((px - nx * half_w, py - ny * half_w, zt)))
            r_bot.append(self.bm.verts.new((px + nx * half_w, py + ny * half_w, zb)))
            l_bot.append(self.bm.verts.new((px - nx * half_w, py - ny * half_w, zb)))
        for i in range(n - 1):
            add_quad_vc(self.bm, self.col, r_top[i], r_top[i + 1], l_top[i + 1], l_top[i], c_top)
            add_quad_vc(self.bm, self.col, r_bot[i], r_bot[i + 1], r_top[i + 1], r_top[i], c_side)
            add_quad_vc(self.bm, self.col, l_top[i], l_top[i + 1], l_bot[i + 1], l_bot[i], c_side)

    def _bismarck_fan_palm(self, x: float, y: float, scale: float) -> None:
        z = self.terrain.sample(x, y)
        add_cylinder_vc(self.bm, self.col, x, y, z - 0.15, z + 3.25 * scale,
                        0.28 * scale, 0.21 * scale, 6, self._rgba(TRUNK_HEX))
        c_crown = self._rgba(BISMARCK_CROWN_HEX)
        c_hi = self._rgba(BISMARCK_LIGHT_HEX)
        cz = z + 3.35 * scale
        n_fronds = 7
        for ring_off, rad, dz_tip, rcol in (
            (0.0, 2.35 * scale, -0.35 * scale, c_crown),
            (0.45, 2.10 * scale, +0.65 * scale, c_hi),
            (0.22, 1.35 * scale, +1.45 * scale, c_hi),
        ):
            base = self.bm.verts.new((x, y, cz + 0.15 * scale))
            for k in range(n_fronds):
                a0 = ring_off + (math.tau * k) / n_fronds
                am = a0 + 0.28
                a1 = a0 + 0.56
                tip = self.bm.verts.new((x + rad * math.cos(am), y + rad * math.sin(am), cz + dz_tip))
                v1 = self.bm.verts.new((x + 0.48 * rad * math.cos(a0), y + 0.48 * rad * math.sin(a0), cz + 0.25 * scale + 0.25 * dz_tip))
                v2 = self.bm.verts.new((x + 0.48 * rad * math.cos(a1), y + 0.48 * rad * math.sin(a1), cz + 0.25 * scale + 0.25 * dz_tip))
                add_tri_vc(self.bm, self.col, (base, v1, tip), rcol)
                add_tri_vc(self.bm, self.col, (base, tip, v2), rcol)

    def build_forecourt_and_island(self, v_pav: float) -> None:
        v_s = v_pav - 2.90
        # NOTE: Asphalt surface is emitted uniformly by `ROADS_Network` (`merge_roads.py`) so forecourt +
        # widened parking loop + roads are 100% seamless with zero dark boxes or z-fighting!

        # 1. Outer stone curb edging & painted bay markings around widened west-south-east parking loop
        self._curb_strip_xy(list(OUTER_PARKING_CURB_XY), half_w=0.11, z_top_off=0.33, z_bot_off=0.02)
        c_bay = self._rgba(PARKING_LINE_HEX)
        # Outer west parking bays (`(-200.5, 350.0) -> (-195.2, 326.5)`)
        for k in range(7):
            t = k / 6.0
            bx = -200.8 + t * 5.2
            by = 349.5 - t * 22.5
            ang = math.atan2(-22.5, 5.2) + 0.5 * math.pi
            cx = bx + 1.25 * math.cos(ang)
            cy = by + 1.25 * math.sin(ang)
            cz = self.terrain.sample(cx, cy)
            add_box_vc(self.bm, self.col, cx, cy, cz + 0.22, cz + 0.255, 1.25, 0.06, c_bay, c_bay, rot_rad=ang)
        # Inner west parking ticks facing triangular palm island
        for k in range(5):
            t = k / 4.0
            bx = -191.6 + t * 2.2
            by = 347.5 - t * 14.5
            ang = math.atan2(-14.5, 2.2) - 0.5 * math.pi
            cx = bx + 1.10 * math.cos(ang)
            cy = by + 1.10 * math.sin(ang)
            cz = self.terrain.sample(cx, cy)
            add_box_vc(self.bm, self.col, cx, cy, cz + 0.22, cz + 0.255, 1.10, 0.06, c_bay, c_bay, rot_rad=ang)

        # 2. Curved rubble-stone forecourt garden beds flanking entrance driveway (Photos 3 & 5)
        left_bed = [
            self.to_xy(-22.2, v_s - 0.15),
            self.to_xy(-3.2, v_s - 0.15),
            self.to_xy(-3.5, v_s - 2.8),
            self.to_xy(-7.0, v_s - 3.9),
            self.to_xy(-14.5, v_s - 4.4),
            self.to_xy(-22.2, v_s - 4.3),
        ]
        right_bed = [
            self.to_xy(3.2, v_s - 0.15),
            self.to_xy(22.2, v_s - 0.15),
            self.to_xy(22.2, v_s - 4.3),
            self.to_xy(14.5, v_s - 4.4),
            self.to_xy(7.0, v_s - 3.9),
            self.to_xy(3.5, v_s - 2.8),
        ]
        self._draped_planter_bed(left_bed, 0.44, 0.09, STONE_WALL_HEX, STONE_COPING_HEX, LAWN_BED_HEX)
        self._draped_planter_bed(right_bed, 0.44, 0.09, STONE_WALL_HEX, STONE_COPING_HEX, LAWN_BED_HEX)

        # Carved stepped-cap grey stone gate pillar near SW corner (Photos 5 & 6)
        gx, gy = self.to_xy(-21.8, v_s - 4.5)
        gz = self.terrain.sample(gx, gy) + 0.26
        add_box_vc(self.bm, self.col, gx, gy, gz - 0.2, gz + 0.35, 0.36, 0.36,
                   self._rgba(STONE_WALL_HEX), self._rgba(GATE_PILLAR_TRIM_HEX), rot_rad=self.long_ang)
        add_box_vc(self.bm, self.col, gx, gy, gz + 0.35, gz + 1.85, 0.27, 0.27,
                   self._rgba(GATE_PILLAR_HEX), self._rgba(GATE_PILLAR_TRIM_HEX), rot_rad=self.long_ang)
        add_box_vc(self.bm, self.col, gx, gy, gz + 1.85, gz + 2.08, 0.35, 0.35,
                   self._rgba(GATE_PILLAR_TRIM_HEX), self._rgba(GATE_PILLAR_TRIM_HEX), rot_rad=self.long_ang)
        add_cylinder_vc(self.bm, self.col, gx, gy, gz + 2.08, gz + 2.34, 0.18, 0.04, 6, self._rgba(GATE_PILLAR_HEX))

        # Flowering hibiscus shrubs on right garden bed (Photo 3 right)
        for hu in (8.6, 10.2):
            hx, hy = self.to_xy(hu, v_s - 1.9)
            hz = self.terrain.sample(hx, hy) + 0.36
            add_cylinder_vc(self.bm, self.col, hx, hy, hz, hz + 1.05, 0.65, 0.78, 6, self._rgba(HIBISCUS_LEAF_HEX))
            add_box_vc(self.bm, self.col, hx + 0.2, hy - 0.25, hz + 0.72, hz + 0.92, 0.14, 0.14, self._rgba(HIBISCUS_BLOOM_HEX))

        # 2 Silvery-blue Bismarck fan palms on right SE bed (Photos 3 & 5)
        self._bismarck_fan_palm(*self.to_xy(17.8, v_s - 2.6), scale=0.95)
        self._bismarck_fan_palm(*self.to_xy(20.9, v_s - 2.3), scale=0.88)

        # Left garden bed royal palms + 1 small young palm seated inside the curved stone bed
        for idx, (pu, pv, sc) in enumerate((
            (-19.0, v_s - 2.9, (0.84, 0.94)),
            (-15.2, v_s - 3.0, (0.88, 0.98)),
            (-11.4, v_s - 2.8, (0.82, 0.92)),
            (-7.4, v_s - 2.4, (0.36, 0.42)),
        )):
            self.add_tree(*self.to_xy(pu, pv), 0, sc, idx % 4)

        # 3. Triangular Raised Stone-Walled Palm Island inside `way/380702788` (Photo 4)
        island_ring = _fillet_closed_poly(list(PALM_ISLAND_CORNERS), radius=2.8, steps=4)
        self._draped_planter_bed(island_ring, 0.56, 0.10, STONE_WALL_HEX, STONE_COPING_HEX, LAWN_ISLAND_HEX)

        icx = sum(p[0] for p in PALM_ISLAND_CORNERS) / len(PALM_ISLAND_CORNERS)
        icy = sum(p[1] for p in PALM_ISLAND_CORNERS) / len(PALM_ISLAND_CORNERS)
        dense_isl = _resample_ring(island_ring, step_m=5.8, closed=True)
        step_p = max(1, len(dense_isl) // 10)
        palm_count = 0
        for idx in range(0, len(dense_isl), step_p):
            if palm_count >= 10:
                break
            px, py = dense_isl[idx]
            vx, vy = icx - px, icy - py
            vlen = max(1e-3, math.hypot(vx, vy))
            self.add_tree(px + vx / vlen * 1.65, py + vy / vlen * 1.65, 0, (0.90, 1.06), palm_count % 4)
            palm_count += 1
        for idx, (kx, ky) in enumerate((
            (-187.5, 344.5), (-186.0, 336.5), (-178.0, 343.0), (-172.0, 348.5), (-180.5, 348.5)
        )):
            self.add_tree(kx, ky, 1, (0.24, 0.30), idx % 4)

    # ------------------------------------------------------------------
    # 5. AB-3 <-> POOL STEPS, VINE PERGOLA, SMALL ARCHED BRIDGE & WALKWAY
    # ------------------------------------------------------------------
    def _emit_curbed_walk(self, pts: list[tuple[float, float]], half_w: float,
                          lift: float = 0.20, lift_start: float | None = None) -> None:
        dense = _resample_ring(pts, step_m=0.85, closed=False)
        n = len(dense)
        norms = [_miter_norm(dense, i, closed=False) for i in range(n)]
        c_slab = self._rgba(GRANITE_WALK_HEX)
        c_curb = self._rgba(WALK_CURB_HEX)
        c_curb_side = self._rgba(STONE_WALL_HEX)
        left_i, right_i, left_o, right_o = [], [], [], []
        l0 = lift if lift_start is None else lift_start
        for idx, ((px, py), (nx, ny)) in enumerate(zip(dense, norms)):
            t_l = idx / max(1, n - 1)
            z = self.terrain.sample(px, py) + l0 + (lift - l0) * t_l
            right_i.append((px + nx * half_w, py + ny * half_w, z))
            left_i.append((px - nx * half_w, py - ny * half_w, z))
            right_o.append((px + nx * (half_w + 0.18), py + ny * (half_w + 0.18), z + 0.15))
            left_o.append((px - nx * (half_w + 0.18), py - ny * (half_w + 0.18), z + 0.15))

        for i in range(n - 1):
            vr0 = self.bm.verts.new(right_i[i])
            vr1 = self.bm.verts.new(right_i[i + 1])
            vl1 = self.bm.verts.new(left_i[i + 1])
            vl0 = self.bm.verts.new(left_i[i])
            add_quad_vc(self.bm, self.col, vr0, vr1, vl1, vl0, c_slab)

            for ci0, ci1, co1, co0 in ((right_i[i], right_i[i + 1], right_o[i + 1], right_o[i]),
                                       (left_i[i + 1], left_i[i], left_o[i], left_o[i + 1])):
                b0 = self.bm.verts.new((ci0[0], ci0[1], ci0[2] - 0.24))
                b1 = self.bm.verts.new((ci1[0], ci1[1], ci1[2] - 0.24))
                t0 = self.bm.verts.new((ci0[0], ci0[1], ci0[2] + 0.15))
                t1 = self.bm.verts.new((ci1[0], ci1[1], ci1[2] + 0.15))
                o0 = self.bm.verts.new(co0)
                o1 = self.bm.verts.new(co1)
                ob0 = self.bm.verts.new((co0[0], co0[1], ci0[2] - 0.24))
                ob1 = self.bm.verts.new((co1[0], co1[1], ci1[2] - 0.24))
                add_quad_vc(self.bm, self.col, t0, t1, o1, o0, c_curb)
                add_quad_vc(self.bm, self.col, ob0, ob1, o1, o0, c_curb_side)
                add_quad_vc(self.bm, self.col, b0, b1, t1, t0, c_curb)

    def build_ab3_bridge_passage(self) -> None:
        # A. Continuous Pool SW granite entry ramp P0 -> P1 + 3 clear SIDE steps beside green bin (Photo 6)
        self._emit_curbed_walk([P0_FORECOURT, P1_PERGOLA_E], half_w=1.30, lift=0.20, lift_start=0.255)
        dx0, dy0 = P1_PERGOLA_E[0] - P0_FORECOURT[0], P1_PERGOLA_E[1] - P0_FORECOURT[1]
        dlen0 = max(1e-3, math.hypot(dx0, dy0))
        tx0, ty0 = dx0 / dlen0, dy0 / dlen0
        nx0, ny0 = -ty0, tx0
        ang0 = math.atan2(dy0, dx0)
        z_ramp = self.terrain.sample(*P0_FORECOURT) + 0.24
        for s in range(3):
            step_off = 1.62 + s * 0.42
            sx = P0_FORECOURT[0] + tx0 * 2.8 - nx0 * step_off
            sy = P0_FORECOURT[1] + ty0 * 2.8 - ny0 * step_off
            zt = z_ramp + (s + 1) * 0.16
            add_box_vc(self.bm, self.col, sx, sy, z_ramp - 0.30, zt,
                       1.55, 0.22, self._rgba(WALK_CURB_HEX), self._rgba(GRANITE_WALK_HEX), rot_rad=ang0)
        bx, by = P0_FORECOURT[0] + tx0 * 5.2 - nx0 * 1.9, P0_FORECOURT[1] + ty0 * 5.2 - ny0 * 1.9
        bz = self.terrain.sample(bx, by) + 0.22
        add_box_vc(self.bm, self.col, bx, by, bz - 0.1, bz + 0.85, 0.24, 0.24, self._rgba(BIN_GREEN_HEX), rot_rad=ang0)

        # B. Open Arched Steel-Trellis Pergola Draped in Lush Leafy Green Vine Bands P1 -> P2 (Photos 1, 2, 6)
        self._emit_curbed_walk([P1_PERGOLA_E, P2_BRIDGE_E], half_w=1.30, lift=0.20)
        pdx, pdy = P2_BRIDGE_E[0] - P1_PERGOLA_E[0], P2_BRIDGE_E[1] - P1_PERGOLA_E[1]
        plen = math.hypot(pdx, pdy)
        ptx, pty = pdx / plen, pdy / plen
        pnx, pny = -pty, ptx
        arch_hw = 1.56
        leg_h = 1.42
        arch_angles = [math.pi * k / 6.0 for k in range(7)]

        def _arch_pt(t_along: float, theta: float | None, side: float = 1.0, z_off: float = 0.0) -> tuple[float, float, float]:
            bx = P1_PERGOLA_E[0] + pdx * t_along
            by = P1_PERGOLA_E[1] + pdy * t_along
            bz = self.terrain.sample(bx, by) + 0.20
            if theta is None:
                return (bx + pnx * side * arch_hw, by + pny * side * arch_hw, bz - 0.1)
            r = arch_hw + z_off
            u = math.cos(theta) * r
            h = leg_h + math.sin(theta) * r
            return (bx + pnx * u, by + pny * u, bz + h)

        n_hoops = 6
        for h_idx in range(n_hoops):
            t_h = h_idx / (n_hoops - 1)
            for s_side in (-1.0, 1.0):
                self.beam_3d(_arch_pt(t_h, None, s_side), _arch_pt(t_h, math.pi if s_side < 0 else 0.0), 0.042, PERGOLA_HOOP_HEX)
            pts_arc = [_arch_pt(t_h, th) for th in arch_angles]
            for k in range(len(pts_arc) - 1):
                self.beam_3d(pts_arc[k], pts_arc[k + 1], 0.042, PERGOLA_HOOP_HEX)
        for th in (0.18 * math.pi, 0.35 * math.pi, 0.50 * math.pi, 0.65 * math.pi, 0.82 * math.pi):
            self.beam_3d(_arch_pt(0.0, th), _arch_pt(1.0, th), 0.032, PERGOLA_HOOP_HEX)

        c_vine_out = self._rgba(VINE_OUTER_HEX)
        c_vine_mid = self._rgba(VINE_MID_HEX)
        c_vine_in = self._rgba(VINE_INNER_HEX)
        for t0, t1, v_col in (
            (0.04, 0.30, c_vine_out),
            (0.36, 0.64, c_vine_mid),
            (0.70, 0.96, c_vine_out),
        ):
            ro_0 = [self.bm.verts.new(_arch_pt(t0, th, z_off=0.20)) for th in arch_angles]
            ro_1 = [self.bm.verts.new(_arch_pt(t1, th, z_off=0.20)) for th in arch_angles]
            ri_0 = [self.bm.verts.new(_arch_pt(t0, th, z_off=0.04)) for th in arch_angles]
            ri_1 = [self.bm.verts.new(_arch_pt(t1, th, z_off=0.04)) for th in arch_angles]
            for k in range(len(arch_angles) - 1):
                add_quad_vc(self.bm, self.col, ro_0[k], ro_0[k + 1], ro_1[k + 1], ro_1[k], v_col)
                add_quad_vc(self.bm, self.col, ri_1[k], ri_1[k + 1], ri_0[k + 1], ri_0[k], c_vine_in)
            for k in (0, len(arch_angles) - 1):
                add_quad_vc(self.bm, self.col, ri_0[k], ri_1[k], ro_1[k], ro_0[k], c_vine_in)

        for tv, th in ((0.16, 1.32), (0.48, 1.82), (0.55, 1.25), (0.82, 1.48), (0.88, 1.92)):
            fx, fy, fz = _arch_pt(tv, th, z_off=0.23)
            add_box_vc(self.bm, self.col, fx, fy, fz, fz + 0.06, 0.16, 0.16, self._rgba(VINE_BLOOM_HEX))

        # C. Small Arched Iron-Railed Footbridge over Stone Drainage Culvert P2 -> P3 (Photos 1 & 2)
        bdx, bdy = P3_BRIDGE_W[0] - P2_BRIDGE_E[0], P3_BRIDGE_W[1] - P2_BRIDGE_E[1]
        blen = math.hypot(bdx, bdy)
        btx, bty = bdx / blen, bdy / blen
        bnx, bny = -bty, btx
        ang_br = math.atan2(bdy, bdx)

        z_e = self.terrain.sample(*P2_BRIDGE_E) + 0.20
        z_w = self.terrain.sample(*P3_BRIDGE_W) + 0.20
        c_cbed = self._rgba(CULVERT_BED_HEX)
        c_cwall = self._rgba(CULVERT_WALL_HEX)
        c_cop = self._rgba(WALK_CURB_HEX)
        n_cw, n_cl = 3, 5
        c_verts = []
        for il in range(n_cl):
            sl = -3.2 + 6.4 * (il / (n_cl - 1))
            row = []
            for iw in range(n_cw):
                t = 0.22 + 0.56 * (iw / (n_cw - 1))
                cx = P2_BRIDGE_E[0] + bdx * t + bnx * sl
                cy = P2_BRIDGE_E[1] + bdy * t + bny * sl
                row.append(self.bm.verts.new((cx, cy, self.terrain.sample(cx, cy) + 0.08)))
            c_verts.append(row)
        for il in range(n_cl - 1):
            for iw in range(n_cw - 1):
                add_quad_vc(self.bm, self.col, c_verts[il][iw], c_verts[il][iw + 1],
                            c_verts[il + 1][iw + 1], c_verts[il + 1][iw], c_cbed)

        for t_wall in (0.18, 0.82):
            for il in range(n_cl - 1):
                sl0 = -3.2 + 6.4 * (il / (n_cl - 1))
                sl1 = -3.2 + 6.4 * ((il + 1) / (n_cl - 1))
                sm = 0.5 * (sl0 + sl1)
                wx = P2_BRIDGE_E[0] + bdx * t_wall + bnx * sm
                wy = P2_BRIDGE_E[1] + bdy * t_wall + bny * sm
                wz = self.terrain.sample(wx, wy)
                add_box_vc(self.bm, self.col, wx, wy, wz - 0.35, wz + 0.26, 0.24, 0.88,
                           c_cwall, c_cop, rot_rad=ang_br)
        for ax, ay, az in ((P2_BRIDGE_E[0], P2_BRIDGE_E[1], z_e), (P3_BRIDGE_W[0], P3_BRIDGE_W[1], z_w)):
            add_box_vc(self.bm, self.col, ax, ay, az - 1.35, az - 0.02, 0.38, 1.56,
                       c_cwall, c_cop, rot_rad=ang_br)

        br_hw = 1.44
        rail_off = 1.32
        n_seg = 10
        c_deck = self._rgba(BRIDGE_DECK_HEX)
        c_bside = self._rgba(BRIDGE_SIDE_HEX)
        top_l, top_r, bot_l, bot_r = [], [], [], []
        rail_posts = {0: [], 1: []}
        for s_idx in range(n_seg + 1):
            t = s_idx / n_seg
            cx = P2_BRIDGE_E[0] + bdx * t
            cy = P2_BRIDGE_E[1] + bdy * t
            z_top = z_e + (z_w - z_e) * t + 0.78 * math.sin(math.pi * t)
            z_bot = z_top - 0.28
            top_r.append(self.bm.verts.new((cx + bnx * br_hw, cy + bny * br_hw, z_top)))
            top_l.append(self.bm.verts.new((cx - bnx * br_hw, cy - bny * br_hw, z_top)))
            bot_r.append(self.bm.verts.new((cx + bnx * br_hw, cy + bny * br_hw, z_bot)))
            bot_l.append(self.bm.verts.new((cx - bnx * br_hw, cy - bny * br_hw, z_bot)))
            rail_posts[0].append((cx - bnx * rail_off, cy - bny * rail_off, z_top))
            rail_posts[1].append((cx + bnx * rail_off, cy + bny * rail_off, z_top))

        for s_idx in range(n_seg):
            add_quad_vc(self.bm, self.col, top_r[s_idx], top_r[s_idx + 1], top_l[s_idx + 1], top_l[s_idx], c_deck)
            add_quad_vc(self.bm, self.col, bot_l[s_idx], bot_l[s_idx + 1], bot_r[s_idx + 1], bot_r[s_idx], c_bside)
            add_quad_vc(self.bm, self.col, bot_r[s_idx], bot_r[s_idx + 1], top_r[s_idx + 1], top_r[s_idx], c_bside)
            add_quad_vc(self.bm, self.col, top_l[s_idx], top_l[s_idx + 1], bot_l[s_idx + 1], bot_l[s_idx], c_bside)

        for side_idx in (0, 1):
            pts_side = rail_posts[side_idx]
            for idx_p in (0, 2, 4, 6, 8, 10):
                px, py, pz = pts_side[idx_p]
                self.beam_3d((px, py, pz - 0.04), (px, py, pz + 1.04), 0.032, BRIDGE_RAIL_HEX)
            for bar_h in (0.36, 0.68, 1.02):
                for s_idx in range(n_seg):
                    a, b = pts_side[s_idx], pts_side[s_idx + 1]
                    self.beam_3d((a[0], a[1], a[2] + bar_h), (b[0], b[1], b[2] + bar_h), 0.028, BRIDGE_RAIL_HEX)

        # Slim silver angled lamp pole on LEFT (North) bank beside AB-3 end of bridge (Photos 1 & 2)
        lx = P3_BRIDGE_W[0] - bnx * 1.95 + btx * 0.45
        ly = P3_BRIDGE_W[1] - bny * 1.95 + bty * 0.45
        lz = self.terrain.sample(lx, ly)
        self.beam_3d((lx, ly, lz - 0.1), (lx, ly, lz + 3.45), 0.045, LAMP_SILVER_HEX)
        self.beam_3d((lx, ly, lz + 3.15), (lx + bnx * 1.35, ly + bny * 1.35, lz + 4.40), 0.035, LAMP_SILVER_HEX)
        add_box_vc(self.bm, self.col, lx + bnx * 1.45, ly + bny * 1.45, lz + 4.34, lz + 4.46,
                   0.14, 0.24, self._rgba(LAMP_HEAD_HEX), rot_rad=ang_br)

        # D. Curving curbed granite walkway meeting AB-3 east road cleanly P3 -> P4 -> P5
        self._emit_curbed_walk([P3_BRIDGE_W, (-232.8, 369.6), P4_WALK_APEX, (-238.5, 368.7), P5_AB3_ROAD], half_w=1.30, lift=0.20)

        # E. STRICT TREE-EXCLUSION COLLIDERS (ZERO trees allowed over bridge, pergola, forecourt, or parking loop!)
        self.keep_clear_box(-246.0, 354.0, -198.0, 378.5)
        self.keep_clear_box(-215.0, 311.0, -142.0, 443.0)

    def finish(self, context: dict[str, Any]) -> None:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("HERO_SwimmingPoolSite")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(context["mat_hero_accents"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))


def _compute_pool_frame(context: dict[str, Any]) -> tuple[float, float, float, float, float, float, tuple[float, float, float, float]]:
    raw_osm = context["raw_osm"]
    pool_feat = next((f for f in raw_osm.get("features", []) if f.get("id") == HERO_POOL_WATER_ID), None)
    if pool_feat is None:
        raise RuntimeError(f"Swimming Pool water {HERO_POOL_WATER_ID} missing from raw_osm")
    ring = [latlon_to_blender_xy(float(pt[1]), float(pt[0])) for pt in pool_feat["geometry"]["coordinates"][0][:4]]
    edges = [(math.hypot(ring[(i + 1) % 4][0] - ring[i][0], ring[(i + 1) % 4][1] - ring[i][1]), i) for i in range(4)]
    edges.sort(reverse=True)
    i0 = edges[0][1]
    p0, p1 = ring[i0], ring[(i0 + 1) % 4]
    pcx = sum(p[0] for p in ring) / 4.0
    pcy = sum(p[1] for p in ring) / 4.0
    long_ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    if math.sin(long_ang) < 0:
        long_ang += math.pi
    ca, sa = math.cos(long_ang), math.sin(long_ang)
    ea_x, ea_y = sa, -ca
    half_len = edges[0][0] * 0.5
    half_wid = edges[-1][0] * 0.5
    terrain = context["terrain"]
    z_deck = context["flat_pad_heights"].get(HERO_POOL_DECK_ID, terrain.sample(pcx, pcy) + 0.32)

    # Project pool deck (`way/1210976885`) corners into pool (u East, v North) frame
    deck_feat = next((f for f in raw_osm.get("features", []) if f.get("id") == HERO_POOL_DECK_ID), None)
    if deck_feat is not None:
        dring = [latlon_to_blender_xy(float(pt[1]), float(pt[0])) for pt in deck_feat["geometry"]["coordinates"][0][:-1]]
        us = [(x - pcx) * ea_x + (y - pcy) * ea_y for x, y in dring]
        vs = [(x - pcx) * ca + (y - pcy) * sa for x, y in dring]
        deck_bounds_uv = (min(us), max(us), min(vs), max(vs))
    else:
        deck_bounds_uv = (-25.0, 25.0, -40.0, 48.0)

    return pcx, pcy, long_ang, half_len, half_wid, z_deck, deck_bounds_uv


def build_hero(context: dict[str, Any]) -> None:
    """Build open-air Swimming Pool complex, 3-side compound walls, front-only roof, parking loop & AB-3 bridge."""
    pcx, pcy, long_ang, half_len, half_wid, z_deck, deck_bounds_uv = _compute_pool_frame(context)
    builder = _PoolSiteBuilder(context, pcx, pcy, long_ang, half_len, half_wid, z_deck, deck_bounds_uv)
    v_pav = builder.build_south_pavilion()
    builder.build_front_shed_roof(v_pav)
    builder.build_perimeter_walls(v_pav)
    builder.build_forecourt_and_island(v_pav)
    builder.build_ab3_bridge_passage()
    builder.finish(context)
