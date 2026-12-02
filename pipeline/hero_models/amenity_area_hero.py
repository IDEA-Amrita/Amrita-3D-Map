"""Modular hero builder for West-of-Main-Road Amenities Precinct (Amrita Coimbatore).

Covers the 2026 verified structures around the Amenity Complex / Store Junction / Guest House Rd:
  - `way/380702842`: Amenity Complex, General Store & Amrita Clinic (24h Pharmacy / Medical Aid):
      2-storey L-shaped cream block with dark east flat roof + pale concrete south flat roof inside white
      parapet copings, terracotta-red street plinth & shopfront steps facing Amrita Univ main Rd /
      Guest House Rd, overhanging terracotta awning, glazed pharmacy/store openings, & medical cross sign.
  - `way/380926301`: Anokha Hub (Festival Hall):
      Tall single-storey hall with weathered warm-tan corrugated gable roof (N-S ridge), clerestory
      glazing, and projecting north terracotta entrance portico facing Guest House Rd.
  - `way/380702809`: Central Kitchen (North Hall):
      2-storey hall with wide tan/sand pitched central metal roof flanked by flat concrete side terraces.
  - `way/380702810`: Central Kitchen (South Cooking Wing):
      Tall 1-storey hall with weathered brick-terracotta gable roof and 5 pairs of rooftop kitchen vents.
  - `way/531088134` & `way/531088132`: Department of Physical Education & Amrita Boys Gym (South + North):
      Cream fitness halls with pale concrete flat parapet roofs, skylight bands & gym clerestory glazing.
  - `overture/b9043db6-633`: Central Kitchen Utility Annex (1-storey pale grey-green metal roof shed).

Note: `overture/92ed51bd-ee0` (Stores Parking / Ambulance Yard shed) is built by `gargi_area_hero.py`.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_gabled_roof_vc,
    add_glass_panel,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

HERO_AMENITY_COMPLEX_ID = "way/380702842"
HERO_ANOKHA_HUB_ID = "way/380926301"
HERO_CENTRAL_KITCHEN_NORTH_ID = "way/380702809"
HERO_CENTRAL_KITCHEN_SOUTH_ID = "way/380702810"
HERO_BOYS_GYM_SOUTH_ID = "way/531088134"
HERO_BOYS_GYM_NORTH_ID = "way/531088132"
HERO_KITCHEN_ANNEX_ID = "overture/b9043db6-633"

AMENITY_HERO_IDS: frozenset[str] = frozenset({
    HERO_AMENITY_COMPLEX_ID,
    HERO_ANOKHA_HUB_ID,
    HERO_CENTRAL_KITCHEN_NORTH_ID,
    HERO_CENTRAL_KITCHEN_SOUTH_ID,
    HERO_BOYS_GYM_SOUTH_ID,
    HERO_BOYS_GYM_NORTH_ID,
    HERO_KITCHEN_ANNEX_ID,
})

ROOF_HEX_OVERRIDES: dict[str, str] = {
    HERO_AMENITY_COMPLEX_ID: "#6B5F55",
    HERO_ANOKHA_HUB_ID: "#C7BCA8",
    HERO_CENTRAL_KITCHEN_NORTH_ID: "#C2A487",
    HERO_CENTRAL_KITCHEN_SOUTH_ID: "#B06046",
    HERO_BOYS_GYM_SOUTH_ID: "#CCC6BA",
    HERO_BOYS_GYM_NORTH_ID: "#CCC6BA",
    HERO_KITCHEN_ANNEX_ID: "#9DA8A1",
}


def builds(fid: str) -> bool:
    return fid in AMENITY_HERO_IDS


def get_roof_hex(fid: str) -> str | None:
    return ROOF_HEX_OVERRIDES.get(fid)


def _oriented_bbox(ring: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """Return (cx, cy, hx, hy, rot_rad) aligned to the polygon's longest edge."""
    if len(ring) < 3:
        return 0.0, 0.0, 4.0, 4.0, 0.0
    best_len = -1.0
    best_ang = 0.0
    n = len(ring)
    for i in range(n):
        ax, ay = ring[i]
        bx, by = ring[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        if ln > best_len:
            best_len = ln
            best_ang = math.atan2(dy, dx)
    # Normalise angle into (-pi/4, pi/4] so +local_x ~ East and +local_y ~ North
    while best_ang > math.pi / 4.0:
        best_ang -= math.pi / 2.0
    while best_ang <= -math.pi / 4.0:
        best_ang += math.pi / 2.0
    ca, sa = math.cos(-best_ang), math.sin(-best_ang)
    lpts = [(x * ca - y * sa, x * sa + y * ca) for x, y in ring]
    u0, u1 = min(p[0] for p in lpts), max(p[0] for p in lpts)
    v0, v1 = min(p[1] for p in lpts), max(p[1] for p in lpts)
    lcx, lcy = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    cx = lcx * math.cos(best_ang) - lcy * math.sin(best_ang)
    cy = lcx * math.sin(best_ang) + lcy * math.cos(best_ang)
    return cx, cy, 0.5 * (u1 - u0), 0.5 * (v1 - v0), best_ang


def _window_strip(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    cx: float,
    cy: float,
    rot: float,
    offset_xyz: tuple[float, float, float],
    face: str,
    face_offset: float,
    along_span: float,
    z0: float,
    z1: float,
    n_bays: int,
    bay_hw: float,
    frame_rgba: Any,
    lit: bool = True,
) -> None:
    """Emit crisp low-poly window bays along 'E'/'W'/'N'/'S' wall as 2-tri frame quads."""
    ox, oy, oz = offset_xyz
    win_bm = win_lit_bm if lit else win_dark_bm
    for i in range(n_bays):
        pos = -0.5 * along_span + (along_span * (i + 0.5)) / max(1, n_bays)
        if face in ("E", "W"):
            sgn = 1.0 if face == "E" else -1.0
            a0, a1 = (local_to_world_2d(cx, cy, sgn * (face_offset + 0.02), pos - bay_hw, rot),
                      local_to_world_2d(cx, cy, sgn * (face_offset + 0.02), pos + bay_hw, rot))
            if sgn < 0:
                a0, a1 = a1, a0
            w0, w1 = (local_to_world_2d(cx, cy, sgn * (face_offset + 0.05), pos - bay_hw, rot),
                      local_to_world_2d(cx, cy, sgn * (face_offset + 0.05), pos + bay_hw, rot))
            if sgn < 0:
                w0, w1 = w1, w0
        else:
            sgn = 1.0 if face == "N" else -1.0
            a0, a1 = (local_to_world_2d(cx, cy, pos - bay_hw, sgn * (face_offset + 0.02), rot),
                      local_to_world_2d(cx, cy, pos + bay_hw, sgn * (face_offset + 0.02), rot))
            if sgn > 0:
                a0, a1 = a1, a0
            w0, w1 = (local_to_world_2d(cx, cy, pos - bay_hw, sgn * (face_offset + 0.05), rot),
                      local_to_world_2d(cx, cy, pos + bay_hw, sgn * (face_offset + 0.05), rot))
            if sgn > 0:
                w0, w1 = w1, w0
        add_quad_vc(
            bm, col_layer,
            bm.verts.new((a0[0] - ox, a0[1] - oy, z0 - oz)),
            bm.verts.new((a1[0] - ox, a1[1] - oy, z0 - oz)),
            bm.verts.new((a1[0] - ox, a1[1] - oy, z1 - oz)),
            bm.verts.new((a0[0] - ox, a0[1] - oy, z1 - oz)),
            frame_rgba,
        )
        if win_bm is not None:
            v0 = win_bm.verts.new((w0[0] - ox, w0[1] - oy, z0 + 0.04 - oz))
            v1 = win_bm.verts.new((w1[0] - ox, w1[1] - oy, z0 + 0.04 - oz))
            v2 = win_bm.verts.new((w1[0] - ox, w1[1] - oy, z1 - 0.04 - oz))
            v3 = win_bm.verts.new((w0[0] - ox, w0[1] - oy, z1 - 0.04 - oz))
            try:
                f = win_bm.faces.new((v0, v1, v2, v3))
                f.smooth = False
            except ValueError:
                pass


def build_amenity_building(
    fid: str,
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build custom 2026-accurate structure in the West-of-Main-Road Amenities Precinct."""
    outer = rings[0]
    zs = [terrain.sample(px, py) for px, py in outer]
    z_bot = min(zs) - 1.2
    z_gnd = max(zs) + 0.15

    c_wall = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_white = srgb_hex_to_linear_rgba("#EAE5DC")
    c_coping = srgb_hex_to_linear_rgba("#DCD6CA")
    c_terra = srgb_hex_to_linear_rgba("#B66346")
    c_terra_band = srgb_hex_to_linear_rgba("#B85E3E")
    c_awning = srgb_hex_to_linear_rgba("#C27856")
    c_frame = srgb_hex_to_linear_rgba("#2D3640")
    c_roof_dark = srgb_hex_to_linear_rgba("#6B5F55")
    c_roof_pale = srgb_hex_to_linear_rgba("#C8C2B7")
    c_roof_tan = srgb_hex_to_linear_rgba("#C7BCA8")
    c_roof_kitchen_mid = srgb_hex_to_linear_rgba("#C2A487")
    c_roof_kitchen_south = srgb_hex_to_linear_rgba("#B06046")
    c_roof_gym = srgb_hex_to_linear_rgba("#CCC6BA")
    c_skylight = srgb_hex_to_linear_rgba("#7E90A0")
    c_roof_annex = srgb_hex_to_linear_rgba("#9DA8A1")
    c_vent = srgb_hex_to_linear_rgba("#8A857C")
    c_vent_cap = srgb_hex_to_linear_rgba("#55595E")
    c_med_red = srgb_hex_to_linear_rgba("#C63B32")
    c_sign_white = srgb_hex_to_linear_rgba("#F4F2EC")

    ox, oy, oz = offset_xyz

    def add_b(cx: float, cy: float, z0: float, z1: float, hx: float, hy: float, wcol: Any, rcol: Any = None, rot: float = 0.0) -> None:
        add_box_vc(bm, col_layer, cx, cy, z0, z1, hx, hy, wcol, rcol or wcol, rot_rad=rot, emit_bottom=False, offset_xyz=offset_xyz)

    def parapet_box(
        cx: float, cy: float, hx: float, hy: float, rot: float, z_top: float, roof_col: Any,
        rim_h: float = 0.36, skip_east_rim: bool = False,
    ) -> None:
        east_inset = 0.0 if skip_east_rim else 0.35
        add_b(cx, cy, z_top, z_top + 0.05, hx - 0.175 - 0.5 * east_inset, hy - 0.35, roof_col, roof_col, rot)
        for sx in ((-1.0,) if skip_east_rim else (-1.0, 1.0)):
            px, py = local_to_world_2d(cx, cy, sx * (hx - 0.20), 0.0, rot)
            add_b(px, py, z_top, z_top + rim_h, 0.20, hy, c_white, c_coping, rot)
        ew_rim_hx = hx - (0.20 if skip_east_rim else 0.40)
        ew_rim_cx = -0.10 if not skip_east_rim else 0.10
        for sy in (-1.0, 1.0):
            px, py = local_to_world_2d(cx, cy, ew_rim_cx, sy * (hy - 0.20), rot)
            add_b(px, py, z_top, z_top + rim_h, ew_rim_hx, 0.20, c_white, c_coping, rot)

    world_verts: list[tuple[float, float, float]] = [(px, py, z_bot) for px, py in outer]

    if fid == HERO_AMENITY_COMPLEX_ID:
        # 2-storey L-shaped Amenity Complex, General Store & Amrita Clinic / 24h Pharmacy
        rot = -0.055  # aligned with Amrita Univ main Rd & Guest House Rd
        # East N-S wing (Pharmacy / Medical Aid / Clinic + General Store frontage)
        ec_x, ec_y, e_hx, e_hy = 138.1, -100.8, 5.4, 14.8
        z_top_e = z_gnd + 7.2
        add_b(ec_x, ec_y, z_bot, z_gnd + 0.45, e_hx + 0.2, e_hy + 0.2, c_terra_band, c_coping, rot)
        add_b(ec_x, ec_y, z_gnd + 0.45, z_top_e, e_hx, e_hy, c_wall, c_wall, rot)
        parapet_box(ec_x, ec_y, e_hx, e_hy, rot, z_top_e, c_roof_dark)

        # South E-W wing butt-joined flush to East wing west wall (zero parapet overlap)
        s_hx, s_hy = 10.8, 4.9
        sc_x, sc_y = local_to_world_2d(ec_x, ec_y, -(e_hx + s_hx), -11.36, rot)
        z_top_s = z_gnd + 6.9
        add_b(sc_x, sc_y, z_bot, z_gnd + 0.45, s_hx, s_hy + 0.2, c_terra_band, c_coping, rot)
        add_b(sc_x, sc_y, z_gnd + 0.45, z_top_s, s_hx, s_hy, c_wall, c_wall, rot)
        parapet_box(sc_x, sc_y, s_hx, s_hy, rot, z_top_s, c_roof_pale, skip_east_rim=True)

        # Terracotta awnings + roadside shopfront steps along East (main rd) & South (Guest House Rd)
        ax_e, ay_e = local_to_world_2d(ec_x, ec_y, e_hx + 0.75, 0.0, rot)
        add_b(ax_e, ay_e, z_gnd + 3.25, z_gnd + 3.55, 0.80, e_hy - 0.6, c_awning, c_terra, rot)
        sx_e, sy_e = local_to_world_2d(ec_x, ec_y, e_hx + 0.55, 0.0, rot)
        add_b(sx_e, sy_e, z_bot, z_gnd + 0.22, 0.45, e_hy - 1.2, c_terra_band, c_coping, rot)

        ax_s, ay_s = local_to_world_2d(sc_x, sc_y, 0.0, -(s_hy + 0.75), rot)
        add_b(ax_s, ay_s, z_gnd + 3.25, z_gnd + 3.55, s_hx - 1.0, 0.80, c_awning, c_terra, rot)

        # Windows / shopfront glazing + upper-floor clinic windows + red medical cross placard on East facade
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, ec_x, ec_y, rot, offset_xyz, "E", e_hx, 23.0, z_gnd + 0.65, z_gnd + 2.85, 5, 1.35, c_frame, True)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, ec_x, ec_y, rot, offset_xyz, "E", e_hx, 23.0, z_gnd + 4.35, z_gnd + 6.05, 6, 1.05, c_frame, False)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, ec_x, ec_y, rot, offset_xyz, "W", e_hx, 14.0, z_gnd + 4.35, z_gnd + 6.05, 3, 1.0, c_frame, False)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, sc_x, sc_y, rot, offset_xyz, "S", s_hy, 17.5, z_gnd + 0.65, z_gnd + 2.85, 4, 1.30, c_frame, True)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, sc_x, sc_y, rot, offset_xyz, "S", s_hy, 17.5, z_gnd + 4.25, z_gnd + 5.90, 4, 1.05, c_frame, False)

        # Subtle Medical Cross clinic signboard on East facade facing Amrita Univ main Rd
        mx, my = local_to_world_2d(ec_x, ec_y, e_hx + 0.08, -2.0, rot)
        add_b(mx, my, z_gnd + 3.72, z_gnd + 4.38, 0.05, 0.55, c_sign_white, c_sign_white, rot)
        cx_m, cy_m = local_to_world_2d(ec_x, ec_y, e_hx + 0.12, -2.0, rot)
        add_b(cx_m, cy_m, z_gnd + 3.84, z_gnd + 4.26, 0.02, 0.08, c_med_red, c_med_red, rot)
        add_b(cx_m, cy_m, z_gnd + 3.98, z_gnd + 4.12, 0.02, 0.22, c_med_red, c_med_red, rot)

        world_verts.append((ec_x, ec_y, z_top_e + 0.4))
        return world_verts

    cx, cy, hx, hy, rot = _oriented_bbox(outer)

    if fid == HERO_ANOKHA_HUB_ID:
        z_eave = z_gnd + 5.2
        z_peak = z_eave + 2.1
        add_b(cx, cy, z_bot, z_gnd + 0.45, hx + 0.15, hy + 0.15, c_terra_band, c_coping, rot)
        add_b(cx, cy, z_gnd + 0.45, z_eave, hx, hy, c_wall, c_wall, rot)
        add_gabled_roof_vc(
            bm, col_layer, cx, cy, z_eave, z_peak, hx + 0.45, hy + 0.45, c_roof_tan, c_wall,
            rot_rad=rot, ridge_along_x=False, soffit_rgba=c_coping, offset_xyz=offset_xyz,
        )
        # Projecting terracotta pitched entrance portico facing North (Guest House Rd)
        px, py = local_to_world_2d(cx, cy, 0.0, hy + 1.35, rot)
        add_b(px, py, z_bot, z_gnd + 3.35, 3.6, 1.35, c_wall, c_wall, rot)
        add_gabled_roof_vc(
            bm, col_layer, px, py, z_gnd + 3.35, z_gnd + 4.45, 3.9, 1.55, c_terra, c_wall,
            rot_rad=rot, ridge_along_x=False, soffit_rgba=c_coping, offset_xyz=offset_xyz,
        )
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx, 24.0, z_gnd + 1.3, z_gnd + 3.8, 5, 1.45, c_frame, True)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "W", hx, 24.0, z_gnd + 1.3, z_gnd + 3.8, 5, 1.45, c_frame, False)
        world_verts.append((cx, cy, z_peak))
        return world_verts

    if fid == HERO_CENTRAL_KITCHEN_NORTH_ID:
        # Wide tan/sand central pitched metal hall flanked by flat concrete side terraces
        z_eave = z_gnd + 7.2
        z_mid_top = z_eave + 1.85
        add_b(cx, cy, z_bot, z_gnd + 0.45, hx + 0.15, hy + 0.15, c_terra_band, c_coping, rot)
        add_b(cx, cy, z_gnd + 0.45, z_eave, hx, hy, c_wall, c_wall, rot)
        # Central pitched tan metal span (~34 m wide, ridge E-W)
        mid_hx = max(10.0, hx - 7.0)
        add_gabled_roof_vc(
            bm, col_layer, cx, cy, z_eave, z_mid_top, mid_hx + 0.25, hy + 0.45, c_roof_kitchen_mid, c_wall,
            rot_rad=rot, ridge_along_x=True, soffit_rgba=c_coping, offset_xyz=offset_xyz,
        )
        # Flat concrete East & West terrace roofs with white parapet rims
        side_hx = 0.5 * (hx - mid_hx)
        if side_hx > 1.0:
            for s in (-1.0, 1.0):
                sx, sy = local_to_world_2d(cx, cy, s * (mid_hx + side_hx), 0.0, rot)
                parapet_box(sx, sy, side_hx, hy, rot, z_eave, c_roof_pale, rim_h=0.45)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "N", hy, 38.0, z_gnd + 4.3, z_gnd + 6.1, 7, 1.4, c_frame, False)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "N", hy, 38.0, z_gnd + 1.3, z_gnd + 3.1, 7, 1.4, c_frame, True)
        # East courtyard facade: clerestory ventilation windows + ground-floor loading dock awning & bays
        ax_e, ay_e = local_to_world_2d(cx, cy, hx + 0.85, 0.0, rot)
        add_b(ax_e, ay_e, z_gnd + 3.15, z_gnd + 3.45, 0.85, 5.5, c_roof_kitchen_mid, c_vent, rot)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx, 16.0, z_gnd + 4.3, z_gnd + 5.9, 4, 1.4, c_frame, False)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx, 9.0, z_gnd + 0.7, z_gnd + 2.8, 2, 1.5, c_frame, True)
        world_verts.append((cx, cy, z_mid_top))
        return world_verts

    if fid == HERO_CENTRAL_KITCHEN_SOUTH_ID:
        # Brick-terracotta cooking hall with 5 pairs of rooftop kitchen exhaust vents
        z_eave = z_gnd + 5.2
        z_peak = z_eave + 2.0
        add_b(cx, cy, z_bot, z_gnd + 0.45, hx + 0.15, hy + 0.15, c_terra_band, c_coping, rot)
        add_b(cx, cy, z_gnd + 0.45, z_eave, hx, hy, c_wall, c_wall, rot)
        add_gabled_roof_vc(
            bm, col_layer, cx, cy, z_eave, z_peak, hx + 0.45, hy + 0.45, c_roof_kitchen_south, c_wall,
            rot_rad=rot, ridge_along_x=True, soffit_rgba=c_coping, offset_xyz=offset_xyz,
        )
        # 5 pairs of low-poly kitchen exhaust vents flanking the ridge
        for k in range(5):
            lu = -0.68 * hx + (1.36 * hx * k) / 4.0
            for sy_v in (-2.4, 2.4):
                vx, vy = local_to_world_2d(cx, cy, lu, sy_v, rot)
                z_roof_at = z_eave + (z_peak - z_eave) * max(0.2, 1.0 - abs(sy_v) / max(hy, 1.0))
                add_b(vx, vy, z_roof_at - 0.15, z_roof_at + 0.55, 0.55, 0.48, c_vent, c_vent_cap, rot)
        # East service bay awning
        ax_e, ay_e = local_to_world_2d(cx, cy, hx + 0.85, 0.0, rot)
        add_b(ax_e, ay_e, z_gnd + 3.1, z_gnd + 3.38, 0.90, 4.5, c_roof_kitchen_mid, c_vent, rot)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx, 11.0, z_gnd + 3.6, z_gnd + 4.7, 3, 1.2, c_frame, False)
        world_verts.append((cx, cy, z_peak + 0.6))
        return world_verts

    if fid in (HERO_BOYS_GYM_SOUTH_ID, HERO_BOYS_GYM_NORTH_ID):
        # Pale concrete flat parapet roof with central skylight band & gym clerestory windows
        z_top = z_gnd + 5.6
        add_b(cx, cy, z_bot, z_gnd + 0.45, hx + 0.15, hy + 0.15, c_terra_band, c_coping, rot)
        add_b(cx, cy, z_gnd + 0.45, z_top, hx, hy, c_wall, c_wall, rot)
        parapet_box(cx, cy, hx, hy, rot, z_top, c_roof_gym, rim_h=0.40)
        add_b(cx, cy, z_top + 0.04, z_top + 0.16, min(1.5, 0.25 * hx), 0.72 * hy, c_coping, c_skylight, rot)
        n_bays = 5 if fid == HERO_BOYS_GYM_SOUTH_ID else 7
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "W", hx, 1.65 * hy, z_gnd + 1.5, z_gnd + 4.3, n_bays, 1.3, c_frame, True)
        _window_strip(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx, 1.65 * hy, z_gnd + 1.5, z_gnd + 4.3, n_bays, 1.3, c_frame, False)
        world_verts.append((cx, cy, z_top + 0.5))
        return world_verts

    # HERO_KITCHEN_ANNEX_ID (overture/b9043db6-633): compact 1-storey cream shed shifted slightly west clear of Anokha Hub
    cx_eff = cx - 0.70
    hx_eff = max(2.0, hx - 0.70)
    z_eave = z_gnd + 3.4
    z_peak = z_eave + 0.9
    add_b(cx_eff, cy, z_bot, z_eave, hx_eff, hy, c_wall, c_wall, rot)
    add_gabled_roof_vc(
        bm, col_layer, cx_eff, cy, z_eave, z_peak, hx_eff + 0.35, hy + 0.35, c_roof_annex, c_wall,
        rot_rad=rot, ridge_along_x=True, soffit_rgba=c_coping, offset_xyz=offset_xyz,
    )
    world_verts.append((cx, cy, z_peak))
    return world_verts
