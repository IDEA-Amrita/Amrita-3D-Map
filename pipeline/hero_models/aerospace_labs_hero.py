"""Modular Hero builders for the three East-of-Main-Ground Aerospace & Mechanical Lab Blocks.

Verified against 2026 Google Maps satellite (`Aerospace Hanger`, `LAB2 MECHANICAL
(robotics,automation,mechatronics,instrumentation)`, and South Block) + Coimbatore walkthrough
(`ptMO2l2Tn2o` 27:45-29:35, `pipeline/refs/aerospace_labs_irl.png`):
  1. `way/380925379` — **Aerospace Hangar**: tall 1-storey corrugated terracotta pitched-roof
     aircraft training hangar with dark steel west hangar doors, louvered upper industrial bays,
     terracotta plinth band, and concrete apron.
  2. `way/380925380` — **Mechanical & Robotics Lab (Lab 2)**: 3-storey cream/terracotta-brick
     U/H-block with twin west entrance bays framing a central recessed portico, integrated SE
     2-storey lab annex wing, sloped terracotta window chajjas, and weathered parapet roof.
  3. `custom/aerospace-labs-south` — **Aerospace & Mechanical Labs (South Block)**: 3-storey cream
     block with terracotta hipped main roof, pale-concrete flat North terrace slab, terracotta brick
     ground floor, sloped chajjas, wide west tiled portico, and compact SW substation room.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

HERO_AEROSPACE_HANGAR_ID = "way/380925379"
HERO_LAB2_MECHANICAL_ID = "way/380925380"
HERO_AERO_SOUTH_ID = "custom/aerospace-labs-south"

AEROSPACE_IDS = frozenset({
    HERO_AEROSPACE_HANGAR_ID,
    HERO_LAB2_MECHANICAL_ID,
    HERO_AERO_SOUTH_ID,
})


def builds(fid: str) -> bool:
    return fid in AEROSPACE_IDS


def get_roof_hex(fid: str) -> str | None:
    if fid in (HERO_AEROSPACE_HANGAR_ID, HERO_AERO_SOUTH_ID):
        return "#B85A42"
    if fid == HERO_LAB2_MECHANICAL_ID:
        return "#CFCAC0"
    return None


def _oriented_bbox(ring: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """Return (cx, cy, hx, hy, rot_rad) aligned to the long edge (+u along E-W long axis)."""
    best_len = 0.0
    best_ang = 0.0
    n = len(ring)
    for i in range(n):
        ax, ay = ring[i]
        bx, by = ring[(i + 1) % n]
        seg = math.hypot(bx - ax, by - ay)
        if seg > best_len:
            best_len = seg
            best_ang = math.atan2(by - ay, bx - ax)
    while best_ang > 0.5 * math.pi:
        best_ang -= math.pi
    while best_ang < -0.5 * math.pi:
        best_ang += math.pi
    if abs(best_ang) > 0.25 * math.pi:
        best_ang += (-0.5 * math.pi if best_ang > 0 else 0.5 * math.pi)
    ca, sa = math.cos(best_ang), math.sin(best_ang)
    us = [px * ca + py * sa for px, py in ring]
    vs = [-px * sa + py * ca for px, py in ring]
    cu = 0.5 * (min(us) + max(us))
    cv = 0.5 * (min(vs) + max(vs))
    hx = 0.5 * (max(us) - min(us))
    hy = 0.5 * (max(vs) - min(vs))
    cx = cu * ca - cv * sa
    cy = cu * sa + cv * ca
    return cx, cy, hx, hy, best_ang


def _window_quads(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    cx: float,
    cy: float,
    rot: float,
    offset_xyz: tuple[float, float, float],
    face: str,
    offset_perp: float,
    span_len: float,
    z0: float,
    z1: float,
    count: int,
    win_w: float,
    c_frame: tuple[float, float, float, float],
    lit_bias: bool = True,
) -> None:
    """Emit crisp 2-tri window quads on E/W/N/S faces (matching low-poly campus style)."""
    ox, oy, oz = offset_xyz
    if count <= 0:
        return
    step = span_len / count
    for i in range(count):
        s_off = -0.5 * span_len + (i + 0.5) * step
        hw = 0.5 * min(win_w, step * 0.72)
        if face == "E":
            p0 = local_to_world_2d(cx, cy, offset_perp + 0.03, s_off - hw, rot)
            p1 = local_to_world_2d(cx, cy, offset_perp + 0.03, s_off + hw, rot)
            w0 = local_to_world_2d(cx, cy, offset_perp + 0.055, s_off - hw, rot)
            w1 = local_to_world_2d(cx, cy, offset_perp + 0.055, s_off + hw, rot)
        elif face == "W":
            p0 = local_to_world_2d(cx, cy, -(offset_perp + 0.03), s_off + hw, rot)
            p1 = local_to_world_2d(cx, cy, -(offset_perp + 0.03), s_off - hw, rot)
            w0 = local_to_world_2d(cx, cy, -(offset_perp + 0.055), s_off + hw, rot)
            w1 = local_to_world_2d(cx, cy, -(offset_perp + 0.055), s_off - hw, rot)
        elif face == "N":
            p0 = local_to_world_2d(cx, cy, s_off + hw, offset_perp + 0.03, rot)
            p1 = local_to_world_2d(cx, cy, s_off - hw, offset_perp + 0.03, rot)
            w0 = local_to_world_2d(cx, cy, s_off + hw, offset_perp + 0.055, rot)
            w1 = local_to_world_2d(cx, cy, s_off - hw, offset_perp + 0.055, rot)
        else:
            p0 = local_to_world_2d(cx, cy, s_off - hw, -(offset_perp + 0.03), rot)
            p1 = local_to_world_2d(cx, cy, s_off + hw, -(offset_perp + 0.03), rot)
            w0 = local_to_world_2d(cx, cy, s_off - hw, -(offset_perp + 0.055), rot)
            w1 = local_to_world_2d(cx, cy, s_off + hw, -(offset_perp + 0.055), rot)

        b0 = bm.verts.new((p0[0] - ox, p0[1] - oy, z0 - oz))
        b1 = bm.verts.new((p1[0] - ox, p1[1] - oy, z0 - oz))
        b2 = bm.verts.new((p1[0] - ox, p1[1] - oy, z1 - oz))
        b3 = bm.verts.new((p0[0] - ox, p0[1] - oy, z1 - oz))
        try:
            fb = bm.faces.new((b0, b1, b2, b3))
            fb.smooth = False
            for lp in fb.loops:
                lp[col_layer] = c_frame
        except ValueError:
            pass

        win_bm = win_lit_bm if ((i % 2 == 0) == lit_bias) else win_dark_bm
        if win_bm is not None:
            v0 = win_bm.verts.new((w0[0], w0[1], z0 + 0.05))
            v1 = win_bm.verts.new((w1[0], w1[1], z0 + 0.05))
            v2 = win_bm.verts.new((w1[0], w1[1], z1 - 0.05))
            v3 = win_bm.verts.new((w0[0], w0[1], z1 - 0.05))
            try:
                f = win_bm.faces.new((v0, v1, v2, v3))
                f.smooth = False
            except ValueError:
                pass


def build_aerospace_building(
    fid: str,
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build custom 2026 Aerospace Hangar, Mechanical Lab 2, or South Lab Block."""
    outer = rings[0]
    cx, cy, hx, hy, rot = _oriented_bbox(outer)
    zs = [terrain.sample(px, py) for px, py in outer]
    west_samples = [
        terrain.sample(*local_to_world_2d(cx, cy, -hx, ly, rot))
        for ly in (-0.65 * hy, 0.0, 0.65 * hy)
    ]
    z_bot = min(min(zs), min(west_samples)) - 2.0
    # Anchor ground floor to the West Play Ground Rd forecourt elevation so doors & aprons never float on east hillslope
    z_gnd = (sum(west_samples) / len(west_samples)) + 0.08
    z_east_ref = max(zs)

    c_wall = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_white = srgb_hex_to_linear_rgba("#EAE5DC")
    c_coping = srgb_hex_to_linear_rgba("#DCD6CA")
    c_brick = srgb_hex_to_linear_rgba("#B66346")
    c_terra = srgb_hex_to_linear_rgba("#B85A42")
    c_roof_flat = srgb_hex_to_linear_rgba("#CFCAC0")
    c_chajja = srgb_hex_to_linear_rgba("#C46E4E")
    c_frame = srgb_hex_to_linear_rgba("#2D3640")
    c_door = srgb_hex_to_linear_rgba("#46505A")
    c_door_frame = srgb_hex_to_linear_rgba("#2E343B")
    c_concrete = srgb_hex_to_linear_rgba("#BEB9AE")
    c_penthouse = srgb_hex_to_linear_rgba("#DFDBD1")

    def add_b(
        bx: float, by: float, z0: float, z1: float,
        bhx: float, bhy: float, wcol: Any, rcol: Any = None, brot: float = rot,
    ) -> None:
        add_box_vc(
            bm, col_layer, bx, by, z0, z1, bhx, bhy, wcol, rcol or wcol,
            rot_rad=brot, emit_bottom=False, offset_xyz=offset_xyz,
        )

    def parapet_box(
        px_c: float, py_c: float, phx: float, phy: float,
        z_top: float, roof_col: Any, rim_h: float = 0.42,
    ) -> None:
        add_b(px_c, py_c, z_top, z_top + 0.05, phx - 0.35, phy - 0.35, roof_col, roof_col)
        for sx in (-1.0, 1.0):
            wx, wy = local_to_world_2d(px_c, py_c, sx * (phx - 0.20), 0.0, rot)
            add_b(wx, wy, z_top, z_top + rim_h, 0.20, phy, c_white, c_coping)
        for sy in (-1.0, 1.0):
            wx, wy = local_to_world_2d(px_c, py_c, 0.0, sy * (phy - 0.20), rot)
            add_b(wx, wy, z_top, z_top + rim_h, phx - 0.40, 0.20, c_white, c_coping)

    def chajja_band(
        fx: float, fy: float, fhx: float, fhy: float,
        face: str, z_hood: float, span: float, proj: float = 0.48,
    ) -> None:
        if face == "W":
            wx, wy = local_to_world_2d(fx, fy, -(fhx + 0.5 * proj), 0.0, rot)
            add_b(wx, wy, z_hood, z_hood + 0.22, 0.5 * proj, 0.5 * span, c_chajja, c_terra)
        elif face == "S":
            wx, wy = local_to_world_2d(fx, fy, 0.0, -(fhy + 0.5 * proj), rot)
            add_b(wx, wy, z_hood, z_hood + 0.22, 0.5 * span, 0.5 * proj, c_chajja, c_terra)

    world_verts: list[tuple[float, float, float]] = [(px, py, z_bot) for px, py in outer]

    if fid == HERO_AEROSPACE_HANGAR_ID:
        # Tall single-storey Aerospace Engineering Training Hangar (MiG-23 & Kamov-25)
        hx_h, hy_h = min(17.2, max(14.5, hx)), min(13.6, max(12.2, hy))
        z_eave = max(z_gnd + 6.0, z_east_ref + 4.4)
        z_peak = z_eave + 2.8
        add_b(cx, cy, z_bot, z_gnd + 1.20, hx_h + 0.15, hy_h + 0.15, c_brick, c_coping)
        add_b(cx, cy, z_gnd + 1.20, z_eave, hx_h, hy_h, c_wall, c_wall)
        add_gabled_roof_vc(
            bm, col_layer, cx, cy, z_eave, z_peak, hx_h + 0.75, hy_h + 0.75, c_terra, c_white,
            rot_rad=rot, ridge_along_x=True, soffit_rgba=c_coping, offset_xyz=offset_xyz,
        )
        # Wide dark steel aircraft hangar rolling bay doors facing West (Play Ground Rd) + low-profile concrete sill
        dx_w, dy_w = local_to_world_2d(cx, cy, -hx_h - 0.08, 0.0, rot)
        add_b(dx_w, dy_w, z_bot, z_gnd + 4.4, 0.12, 5.2, c_door, c_door_frame)
        add_b(dx_w, dy_w, z_gnd + 4.4, z_gnd + 4.75, 0.45, 6.4, c_terra, c_chajja)
        ap_x, ap_y = local_to_world_2d(cx, cy, -hx_h - 1.5, 0.0, rot)
        ap_z = terrain.sample(ap_x, ap_y)
        add_b(ap_x, ap_y, z_bot, ap_z + 0.12, 1.6, 7.5, c_concrete, c_concrete)
        # Upper industrial ventilator windows on N, S & E facades
        z_win0 = z_eave - 2.6
        z_win1 = z_eave - 0.9
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "N", hy_h, 28.0, z_win0, z_win1, 6, 2.2, c_frame, False)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "S", hy_h, 28.0, z_win0, z_win1, 6, 2.2, c_frame, True)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "E", hx_h, 18.0, z_win0, z_win1, 4, 2.0, c_frame, False)
        world_verts.append((cx, cy, z_peak))
        return world_verts

    if fid == HERO_LAB2_MECHANICAL_ID:
        # 3-storey cream + terracotta-brick LAB2 MECHANICAL (Robotics, Automation, Mechatronics, Instrumentation)
        mc_x, mc_y = local_to_world_2d(cx, cy, 0.0, 2.6, rot)
        m_hx, m_hy = 21.8, 10.6
        z_top = max(z_gnd + 10.8, z_east_ref + 8.6)
        fl_h = (z_top - z_gnd) / 3.0
        # Ground-floor terracotta brick cladding (`yt_mg2_2745.png`) + upper 2 cream storeys
        add_b(mc_x, mc_y, z_bot, z_gnd + fl_h - 0.15, m_hx + 0.14, m_hy + 0.14, c_brick, c_coping)
        add_b(mc_x, mc_y, z_gnd + fl_h - 0.15, z_top, m_hx, m_hy, c_wall, c_wall)
        parapet_box(mc_x, mc_y, m_hx, m_hy, z_top, c_roof_flat, rim_h=0.45)

        # Twin projecting West entrance wings facing Play Ground Rd (matching gmaps26_mg_east_aero.png)
        for sy_w in (-6.8, 6.8):
            wx, wy = local_to_world_2d(mc_x, mc_y, -(m_hx + 1.8), sy_w, rot)
            add_b(wx, wy, z_bot, z_gnd + fl_h - 0.15, 1.9, 3.6, c_brick, c_coping)
            add_b(wx, wy, z_gnd + fl_h - 0.15, z_top, 1.8, 3.5, c_wall, c_wall)
            parapet_box(wx, wy, 1.8, 3.5, z_top, c_roof_flat, rim_h=0.45)
            for fl in (1, 2):
                chajja_band(wx, wy, 1.8, 3.5, "W", z_gnd + fl * fl_h + 2.4, 5.2, proj=0.45)
                _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, wx, wy, rot, offset_xyz, "W", 1.8, 5.0, z_gnd + fl * fl_h + 0.8, z_gnd + fl * fl_h + 2.3, 2, 1.4, c_frame, fl == 1)
            _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, wx, wy, rot, offset_xyz, "W", 1.8, 5.0, z_gnd + 0.9, z_gnd + 2.4, 2, 1.4, c_frame, True)

        # Central ground-floor recessed portico + low concrete threshold between West wings
        px_w, py_w = local_to_world_2d(mc_x, mc_y, -(m_hx + 0.9), 0.0, rot)
        add_b(px_w, py_w, z_gnd + fl_h - 0.35, z_gnd + fl_h - 0.05, 1.0, 3.2, c_terra, c_chajja)
        pz_sill = terrain.sample(px_w, py_w)
        add_b(px_w, py_w, z_bot, pz_sill + 0.16, 1.4, 3.4, c_concrete, c_concrete)

        # Integrated 2-storey SE Lab Annex wing (absorbs excluded overture/3172f278-88b cleanly)
        ax_s, ay_s = local_to_world_2d(mc_x, mc_y, 7.2, -(m_hy + 4.4), rot)
        a_hx, a_hy = 10.6, 4.4
        z_top_a = z_gnd + 2.0 * fl_h
        add_b(ax_s, ay_s, z_bot, z_gnd + fl_h - 0.15, a_hx + 0.12, a_hy + 0.12, c_brick, c_coping)
        add_b(ax_s, ay_s, z_gnd + fl_h - 0.15, z_top_a, a_hx, a_hy, c_wall, c_wall)
        parapet_box(ax_s, ay_s, a_hx, a_hy, z_top_a, c_roof_flat, rim_h=0.38)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, ax_s, ay_s, rot, offset_xyz, "S", a_hy, 16.0, z_gnd + fl_h + 0.8, z_gnd + fl_h + 2.4, 4, 1.3, c_frame, False)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, ax_s, ay_s, rot, offset_xyz, "W", a_hx, 6.0, z_gnd + fl_h + 0.8, z_gnd + fl_h + 2.4, 2, 1.2, c_frame, True)

        # Long N & S windows + ground/upper terracotta chajjas
        for fl in (0, 1, 2):
            zw0, zw1 = z_gnd + fl * fl_h + 0.85, z_gnd + fl * fl_h + 2.45
            _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, mc_x, mc_y, rot, offset_xyz, "N", m_hy, 36.0, zw0, zw1, 8, 1.4, c_frame, fl % 2 == 0)
            _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, mc_x, mc_y, rot, offset_xyz, "E", m_hx, 16.0, zw0, zw1, 4, 1.3, c_frame, fl % 2 == 1)
            if fl in (0, 1):
                chajja_band(mc_x, mc_y, m_hx, m_hy, "S", z_gnd + (fl + 1) * fl_h - 0.15, 22.0, proj=0.45)

        for rux in (-13.5, 13.5):
            rx_c, ry_c = local_to_world_2d(mc_x, mc_y, rux, 0.0, rot)
            add_b(rx_c, ry_c, z_top, z_top + 2.1, 2.2, 2.0, c_penthouse, c_coping)

        world_verts.append((mc_x, mc_y, z_top + 2.1))
        return world_verts

    # HERO_AERO_SOUTH_ID (custom/aerospace-labs-south): 3-storey cream + hipped terracotta roof + flat north terrace
    hx_s, hy_s = min(18.0, hx), min(13.0, hy)
    mc_x, mc_y = local_to_world_2d(cx, cy, 0.0, -3.6, rot)
    m_hy = 8.6
    z_eave = max(z_gnd + 9.6, z_east_ref + 7.6)
    z_peak = z_eave + 2.3
    fl_s = (z_eave - z_gnd) / 3.0
    add_b(mc_x, mc_y, z_bot, z_gnd + fl_s - 0.15, hx_s + 0.14, m_hy + 0.14, c_brick, c_coping)
    add_b(mc_x, mc_y, z_gnd + fl_s - 0.15, z_eave, hx_s, m_hy, c_wall, c_wall)
    add_hipped_roof_vc(
        bm, col_layer, mc_x, mc_y, z_eave, z_peak, hx_s + 0.55, m_hy + 0.55, c_terra,
        rot_rad=rot, soffit_rgba=c_coping, offset_xyz=offset_xyz,
    )

    nt_x, nt_y = local_to_world_2d(cx, cy, 0.0, 9.0, rot)
    n_hy = 4.0
    add_b(nt_x, nt_y, z_bot, z_gnd + fl_s - 0.15, hx_s + 0.12, n_hy + 0.12, c_brick, c_coping)
    add_b(nt_x, nt_y, z_gnd + fl_s - 0.15, z_eave, hx_s, n_hy, c_wall, c_wall)
    parapet_box(nt_x, nt_y, hx_s, n_hy, z_eave, c_roof_flat, rim_h=0.38)

    wp_x, wp_y = local_to_world_2d(cx, cy, -(hx_s + 1.35), -1.0, rot)
    wp_z = terrain.sample(wp_x, wp_y)
    add_b(wp_x, wp_y, z_bot, wp_z + 0.16, 1.45, 4.5, c_concrete, c_concrete)
    add_b(wp_x, wp_y, z_gnd + fl_s - 0.30, z_gnd + fl_s + 0.05, 1.45, 4.8, c_terra, c_chajja)
    for fl in (0, 1, 2):
        zw0, zw1 = z_gnd + fl * fl_s + 0.75, z_gnd + fl * fl_s + 2.25
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "W", hx_s, 18.0, zw0, zw1, 4, 1.5, c_frame, fl == 0)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "S", hy_s, 28.0, zw0, zw1, 6, 1.4, c_frame, fl % 2 == 0)
        _window_quads(bm, col_layer, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, "N", hy_s, 28.0, zw0, zw1, 6, 1.4, c_frame, fl % 2 == 1)
        if fl in (1, 2):
            chajja_band(cx, cy, hx_s, hy_s, "W", zw1 + 0.15, 20.0, proj=0.45)

    # Compact 1-storey substation/utility room at SW corner with terracotta plinth & louvers
    sub_x, sub_y = local_to_world_2d(cx, cy, -(hx_s + 2.8), -(hy_s - 2.6), rot)
    sub_z = terrain.sample(sub_x, sub_y)
    add_b(sub_x, sub_y, z_bot, sub_z + 0.65, 2.2, 2.2, c_brick, c_brick)
    add_b(sub_x, sub_y, sub_z + 0.65, sub_z + 3.0, 2.15, 2.15, c_wall, c_roof_flat)

    world_verts.append((mc_x, mc_y, z_peak))
    return world_verts
