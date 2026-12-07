"""Amriteshwari Hall (way/380925370): auditorium block over Ganga Mess (ground floor), Amrita Coimbatore.

References (all in `pipeline/refs/`):
  - `amriteshwari_aerial_user.webp` & `amriteshwari_sat.png` (2026 satellite): +5.1 deg CCW-rotated G+3 axis,
    full-width tilted solar array over East ~2/3 of flat roof, integrated L-shaped NW/North stair-lift core,
    terracotta hipped rooftop room at SW parapet, NE blue water tank, rounded NW/SW West corners.
  - `ab1_irl_aerial_far.png`: G+3 crisp white facade, subtle warm-peach cornice trims, Ganga Mess colonnade
    along the South face, clean rhythmic punched windows.
  - `amriteshwari_yt_corner_wide.png`, `amriteshwari_yt_stair_hall.png`, `amriteshwari_yt_side.png`
    (YouTube ptMO2l2Tn2o @ 8:16-8:24): recessed open West vestibule behind square piers with twin stair
    flights + green/gold mural underneath, curved West bay + rounded SW glass curtain ribbon with crisp
    silver mullions & transom on Floor 2, Floor 3 recessed SW veranda balcony under cantilevered roof slab.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_glass_panel,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# Ground footprint centered at (347.8, -246.9), rotated +5.1 deg CCW matching Hall Rd & OSM way/380925370
AMH_CX = 347.8
AMH_CY = -246.9
AMH_ROT = math.radians(5.1)
AMH_HX = 21.3
AMH_HY = 10.2
AMH_CORNER_R = 3.4
AMH_X0 = AMH_CX - AMH_HX  # compat export

AMH_WHITE = "#F3F0E8"
AMH_CREAM = "#EAE4D8"
AMH_PEACH = "#DF8B5E"
AMH_ROOF = "#B7B2A8"
AMH_TILE = "#C26B4A"
AMH_RECESS = "#2B323B"
AMH_GLASS = "#1F2933"
AMH_FRAME = "#CDD2D6"
AMH_RAIL = "#26282C"
AMH_MURAL = "#4D9A45"
AMH_MURAL_FIG = "#E0B43A"
AMH_SOLAR = "#243854"
AMH_SOLAR_RACK = "#8A929A"
AMH_TANK = "#2D64A6"


def _local_pt(lx: float, ly: float) -> tuple[float, float]:
    return local_to_world_2d(AMH_CX, AMH_CY, lx, ly, AMH_ROT)


def _outer_perimeter_local(include_bay: bool = True) -> list[tuple[float, float]]:
    """CCW outer wall polyline in building-local XY with rounded NW/SW corners and subtle curved West bay."""
    hx, hy, r = AMH_HX, AMH_HY, AMH_CORNER_R
    pts: list[tuple[float, float]] = [(hx, -hy), (hx, hy)]
    # NW rounded corner (90 -> 180 deg)
    nw_cx, nw_cy = -hx + r, hy - r
    for i in range(4):
        a = math.radians(90.0 + i * 30.0)
        pts.append((nw_cx + r * math.cos(a), nw_cy + r * math.sin(a)))
    pts.append((-hx, hy - r))
    if include_bay:
        # Gentle 2.0 m central curved bay on West front (ly in [+3.8 .. -3.8])
        bay_hw, bay_d = 3.8, 2.0
        bay_r = (bay_hw ** 2 + bay_d ** 2) / (2.0 * bay_d)
        bay_cx = -hx - bay_d + bay_r
        half_a = math.asin(bay_hw / bay_r)
        for k in range(5):
            a = math.pi - half_a + k * (2.0 * half_a / 4.0)
            pts.append((bay_cx + bay_r * math.cos(a), bay_r * math.sin(a)))
    # SW rounded corner (180 -> 270 deg)
    sw_cx, sw_cy = -hx + r, -hy + r
    pts.append((-hx, -hy + r))
    for i in range(1, 4):
        a = math.radians(180.0 + i * 30.0)
        pts.append((sw_cx + r * math.cos(a), sw_cy + r * math.sin(a)))
    pts.append((-hx + r, -hy))
    return pts


def normalize_amriteshwari_rings() -> list[list[tuple[float, float]]]:
    """CCW outer world footprint ring aligned to the true +5.1 deg Amriteshwari Hall axis."""
    return [[(round(wx, 2), round(wy, 2)) for wx, wy in (_local_pt(lx, ly) for lx, ly in _outer_perimeter_local(include_bay=True))]]


def _offset_ring_world(
    ring_local: list[tuple[float, float]],
    out_offset: float = 0.0,
) -> list[tuple[float, float]]:
    pts_w = [_local_pt(lx, ly) for lx, ly in ring_local]
    n = len(pts_w)
    if abs(out_offset) > 1e-4:
        norm_pts: list[tuple[float, float]] = []
        edge_n: list[tuple[float, float]] = []
        for i in range(n):
            ax, ay = pts_w[i]
            bx, by = pts_w[(i + 1) % n]
            d = math.hypot(bx - ax, by - ay) or 1.0
            edge_n.append(((by - ay) / d, -(bx - ax) / d))
        for i in range(n):
            n0, n1 = edge_n[(i - 1) % n], edge_n[i]
            mx, my = n0[0] + n1[0], n0[1] + n1[1]
            ln = math.hypot(mx, my) or 1.0
            scale = min(1.3, 1.0 / max(0.55, (mx * n1[0] + my * n1[1]) / ln))
            norm_pts.append((pts_w[i][0] + mx / ln * out_offset * scale, pts_w[i][1] + my / ln * out_offset * scale))
        pts_w = norm_pts
    return pts_w


def _extrude_ring_band(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    ring_local: list[tuple[float, float]],
    za: float,
    zb: float,
    rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
    out_offset: float = 0.0,
) -> None:
    ox, oy, oz = offset_xyz
    pts_w = _offset_ring_world(ring_local, out_offset=out_offset)
    n = len(pts_w)

    bot_v = [bm.verts.new((wx - ox, wy - oy, za - oz)) for wx, wy in pts_w]
    top_v = [bm.verts.new((wx - ox, wy - oy, zb - oz)) for wx, wy in pts_w]
    for i in range(n):
        j = (i + 1) % n
        add_quad_vc(bm, col_layer, bot_v[i], bot_v[j], top_v[j], top_v[i], rgba)


def build_amriteshwari(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    z_bottom: float,
    z_plinth: float,
    z_top: float,
) -> list[tuple[float, float, float]]:
    """Self-contained rotated G+3 hero model for Amriteshwari Hall & Ganga Mess."""
    ox, oy, oz = offset_xyz
    c_white = srgb_hex_to_linear_rgba(AMH_WHITE)
    c_cream = srgb_hex_to_linear_rgba(AMH_CREAM)
    c_peach = srgb_hex_to_linear_rgba(AMH_PEACH)
    c_roof = srgb_hex_to_linear_rgba(AMH_ROOF)
    c_tile = srgb_hex_to_linear_rgba(AMH_TILE)
    c_recess = srgb_hex_to_linear_rgba(AMH_RECESS)
    c_glass = srgb_hex_to_linear_rgba(AMH_GLASS)
    c_frame = srgb_hex_to_linear_rgba(AMH_FRAME)
    c_rail = srgb_hex_to_linear_rgba(AMH_RAIL)
    c_mural = srgb_hex_to_linear_rgba(AMH_MURAL)
    c_mural_fig = srgb_hex_to_linear_rgba(AMH_MURAL_FIG)
    c_solar = srgb_hex_to_linear_rgba(AMH_SOLAR)
    c_rack = srgb_hex_to_linear_rgba(AMH_SOLAR_RACK)
    c_tank = srgb_hex_to_linear_rgba(AMH_TANK)

    z_ground_min = min(
        terrain.sample(*_local_pt(lx, ly))
        for lx in (-AMH_HX, 0.0, AMH_HX)
        for ly in (-AMH_HY, AMH_HY)
    )
    z_bot = min(z_bottom, z_ground_min - 1.2)
    z_eave = z_top - 0.35
    step = (z_eave - z_plinth) / 4.0

    def fl(k: int) -> float:
        return z_plinth + k * step

    def lv(lx: float, ly: float, wz: float) -> bmesh.types.BMVert:
        wx, wy = _local_pt(lx, ly)
        return bm.verts.new((wx - ox, wy - oy, wz - oz))

    def lbox(lx: float, ly: float, za: float, zb: float, hx: float, hy: float, wall: Any, cap: Any = None, bottom: bool = False) -> None:
        wx, wy = _local_pt(lx, ly)
        add_box_vc(bm, col_layer, wx, wy, za, zb, hx, hy, wall, cap, rot_rad=AMH_ROT, emit_bottom=bottom, offset_xyz=offset_xyz)

    # 1. Ground floor recessed core (creates shaded open West stair hall & South colonnade overhang)
    gf_hx, gf_hy = AMH_HX - 1.45, AMH_HY - 0.55
    lbox(1.45, 0.55, z_bot, fl(0) + 0.38, gf_hx, gf_hy, c_peach, c_white)
    lbox(1.45, 0.55, fl(0) + 0.38, fl(1) - 0.28, gf_hx, gf_hy, c_white)
    # Recessed dark shade along the West vestibule back & open South-West doorway
    lbox(-AMH_HX + 2.86, 0.0, fl(0) + 0.1, fl(1) - 0.30, 0.05, AMH_HY - AMH_CORNER_R - 0.4, c_recess)

    # West ground open vestibule piers, twin open stairs with railings, & green/gold painted mural
    west_pier_ys = (-6.2, -2.1, 2.1, 6.2)
    for py in west_pier_ys:
        lbox(-AMH_HX + 0.45, py, z_bot, fl(1) - 0.25, 0.26, 0.26, c_white)
    # Twin central piers slightly projecting under the curved bay
    for py in (-2.4, 2.4):
        lbox(-AMH_HX - 1.25, py, z_bot, fl(1) - 0.25, 0.24, 0.24, c_white)
    # Stair flights rising toward North & South from central entry + green mural wall on north half
    for sgn in (-1.0, 1.0):
        st_v0 = lv(-AMH_HX + 2.70, sgn * 0.4, fl(0) + 0.15)
        st_v1 = lv(-AMH_HX + 2.70, sgn * 5.6, fl(1) - 0.45)
        st_v2 = lv(-AMH_HX + 2.70, sgn * 5.6, fl(1) - 0.18)
        st_v3 = lv(-AMH_HX + 2.70, sgn * 0.4, fl(0) + 0.52)
        verts_s = (st_v0, st_v1, st_v2, st_v3) if sgn > 0 else (st_v1, st_v0, st_v3, st_v2)
        add_quad_vc(bm, col_layer, *verts_s, c_cream)
        # Dark stair balustrade handrail parallel to stringer
        rl_v0 = lv(-AMH_HX + 2.58, sgn * 0.4, fl(0) + 1.05)
        rl_v1 = lv(-AMH_HX + 2.58, sgn * 5.6, fl(1) + 0.25)
        rl_v2 = lv(-AMH_HX + 2.58, sgn * 5.6, fl(1) + 0.40)
        rl_v3 = lv(-AMH_HX + 2.58, sgn * 0.4, fl(0) + 1.20)
        verts_r = (rl_v0, rl_v1, rl_v2, rl_v3) if sgn > 0 else (rl_v1, rl_v0, rl_v3, rl_v2)
        add_quad_vc(bm, col_layer, *verts_r, c_rail)
        # Green painted mural triangle/panel under stair flight
        m_v0 = lv(-AMH_HX + 2.66, sgn * 1.4, fl(0) + 0.12)
        m_v1 = lv(-AMH_HX + 2.66, sgn * 5.8, fl(0) + 0.12)
        m_v2 = lv(-AMH_HX + 2.66, sgn * 5.8, fl(1) - 0.72)
        m_v3 = lv(-AMH_HX + 2.66, sgn * 1.4, fl(0) + 0.85)
        verts_m = (m_v0, m_v1, m_v2, m_v3) if sgn < 0 else (m_v1, m_v0, m_v3, m_v2)
        add_quad_vc(bm, col_layer, *verts_m, c_mural)
        lbox(-AMH_HX + 2.60, sgn * 4.4, fl(0) + 0.55, fl(0) + 1.45, 0.04, 0.48, c_mural_fig)

    # South colonnade round white columns (Ganga Mess shaded walkway)
    n_cols = 9
    for i in range(n_cols):
        lx = -AMH_HX + AMH_CORNER_R + 1.8 + i * (2.0 * AMH_HX - AMH_CORNER_R - 4.0) / (n_cols - 1)
        wx, wy = _local_pt(lx, -AMH_HY + 0.45)
        gz = terrain.sample(wx, wy)
        add_cylinder_vc(bm, col_layer, wx, wy, gz - 1.0, fl(1) - 0.25, 0.27, 0.25, 8, c_white, None, offset_xyz=offset_xyz)

    # 2. Floors 1..3 unified outer perimeter shell + Floor-1 cantilevered soffit
    outer_pts = _outer_perimeter_local(include_bay=True)
    # Cap underside of Floor-1 cantilever cleanly
    soffit_v = [lv(lx, ly, fl(1) - 0.28) for lx, ly in outer_pts]
    c_bot_v = lv(0.0, 0.0, fl(1) - 0.28)
    for i in range(len(soffit_v)):
        j = (i + 1) % len(soffit_v)
        add_tri_vc(bm, col_layer, (soffit_v[j], soffit_v[i], c_bot_v), c_white)

    # Floor 1 solid crisp white spandrel + peach soffit edge & top stringcourse
    _extrude_ring_band(bm, col_layer, outer_pts, fl(1) - 0.28, fl(1) - 0.06, c_peach, offset_xyz)
    _extrude_ring_band(bm, col_layer, outer_pts, fl(1) - 0.06, fl(2) - 0.18, c_white, offset_xyz)
    _extrude_ring_band(bm, col_layer, outer_pts, fl(2) - 0.18, fl(2) - 0.02, c_peach, offset_xyz, out_offset=0.10)

    # Floor 2: dark glass curtain ribbon on West curve + SW/NW wraps (~9 m along South), white stucco elsewhere
    gz0, gz1 = fl(2) + 0.22, fl(3) - 0.20
    _extrude_ring_band(bm, col_layer, outer_pts, fl(2) - 0.02, gz0, c_white, offset_xyz)
    _extrude_ring_band(bm, col_layer, outer_pts, gz0, gz1, c_white, offset_xyz)
    # Build continuous wrap-around glass curtain quad strip from NW curve round West bay onto South colonnade
    glass_arc: list[tuple[float, float]] = [p for p in outer_pts if p[0] <= -AMH_HX + AMH_CORNER_R + 0.05]
    glass_arc.append((-AMH_HX + AMH_CORNER_R + 9.2, -AMH_HY))
    for k in range(len(glass_arc) - 1):
        ax, ay = glass_arc[k]
        bx, by = glass_arc[k + 1]
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy) or 1.0
        # Local CCW -> outward normal is (-dy/ln, dx/ln)? Wait: NW(-18,10)->West->SW(-18,-10)->South(-9,-10):
        # along West (-21, 5) -> (-21, 0), dx=0, dy=-5, outward (-1,0) is (dy/ln, -dx/ln)!
        onx, ony = dy / ln, -dx / ln
        px0, py0 = ax + onx * 0.07, ay + ony * 0.07
        px1, py1 = bx + onx * 0.07, by + ony * 0.07
        add_quad_vc(bm, col_layer, lv(px0, py0, gz0), lv(px1, py1, gz0), lv(px1, py1, gz1), lv(px0, py0, gz1), c_glass)
        # Silver transom bar & vertical mullions
        mx0, my0 = ax + onx * 0.10, ay + ony * 0.10
        mx1, my1 = bx + onx * 0.10, by + ony * 0.10
        add_quad_vc(bm, col_layer, lv(mx0, my0, gz1 - 0.58), lv(mx1, my1, gz1 - 0.58), lv(mx1, my1, gz1 - 0.50), lv(mx0, my0, gz1 - 0.50), c_frame)
        # Vertical mullion post at segment start (skip very ends)
        if k > 0:
            tx, ty = dx / ln * 0.05, dy / ln * 0.05
            add_quad_vc(
                bm, col_layer,
                lv(mx0 - tx, my0 - ty, gz0), lv(mx0 + tx, my0 + ty, gz0),
                lv(mx0 + tx, my0 + ty, gz1), lv(mx0 - tx, my0 - ty, gz1),
                c_frame,
            )
    _extrude_ring_band(bm, col_layer, outer_pts, gz1, fl(3) - 0.02, c_peach, offset_xyz, out_offset=0.10)

    # Floor 3: white spandrel + recessed West/SW open balcony zone under cantilevered roof slab
    fl3_recess_pts = [(p[0] + 0.9 if p[0] < -AMH_HX + 4.5 else p[0], p[1]) for p in outer_pts]
    _extrude_ring_band(bm, col_layer, fl3_recess_pts, fl(3) - 0.02, z_eave - 0.12, c_white, offset_xyz)
    # Underside white soffit closing cantilevered Floor-3 roof slab to recessed SW/perimeter wall
    soff3_in = [bm.verts.new((wx - ox, wy - oy, z_eave - 0.12 - oz)) for wx, wy in _offset_ring_world(fl3_recess_pts, 0.0)]
    soff3_out = [bm.verts.new((wx - ox, wy - oy, z_eave - 0.12 - oz)) for wx, wy in _offset_ring_world(outer_pts, 0.45)]
    for i in range(len(outer_pts)):
        j = (i + 1) % len(outer_pts)
        add_quad_vc(bm, col_layer, soff3_in[i], soff3_in[j], soff3_out[j], soff3_out[i], c_white)
    # Recessed shaded veranda shadow band at SW/West Floor 3
    for lx_b in (-AMH_HX + 4.0, -AMH_HX + 7.4):
        lbox(lx_b, -AMH_HY + 0.95, fl(3) + 0.15, z_eave - 0.35, 1.35, 0.06, c_recess)

    # Continuous cantilevered white parapet + peach underside rim + concrete roof deck
    _extrude_ring_band(bm, col_layer, outer_pts, z_eave - 0.12, z_eave + 0.02, c_peach, offset_xyz, out_offset=0.45)
    _extrude_ring_band(bm, col_layer, outer_pts, z_eave + 0.02, z_top, c_white, offset_xyz, out_offset=0.45)
    roof_v = [lv(lx, ly, z_top - 0.08) for lx, ly in outer_pts]
    r_ctr = lv(0.0, 0.0, z_top - 0.08)
    for i in range(len(roof_v)):
        j = (i + 1) % len(roof_v)
        add_tri_vc(bm, col_layer, (roof_v[i], roof_v[j], r_ctr), c_roof)

    # 3. Clean punched windows on South, North & Ground facades (no overlapping with Floor-2 West/SW glass wrap)
    n_bays = 11
    start_lx = -AMH_HX + 5.6
    end_lx = AMH_HX - 1.8
    for fl_idx in range(4):
        wz0 = fl(fl_idx) + step * 0.24
        wz1 = wz0 + min(1.22, step * 0.42)
        for side_s, face_y in ((-1.0, -AMH_HY - 0.04), (1.0, AMH_HY + 0.04)):
            for bi in range(n_bays):
                lx = start_lx + bi * (end_lx - start_lx) / (n_bays - 1)
                if fl_idx == 0 and side_s < 0.0:
                    face_win_y = -AMH_HY + 0.51  # grounded inside South Ganga Mess colonnade
                else:
                    face_win_y = face_y
                if fl_idx == 2 and side_s < 0.0 and lx < -AMH_HX + AMH_CORNER_R + 9.4:
                    continue  # covered by Floor-2 continuous wrap glass curtain
                wx, wy = _local_pt(lx, face_win_y)
                add_box_vc(bm, col_layer, wx, wy, wz0, wz1, 0.65, 0.04, c_recess, c_recess, rot_rad=AMH_ROT, offset_xyz=offset_xyz)
                win_bm = win_lit_bm if (bi + fl_idx) % 5 < 3 else win_dark_bm
                add_glass_panel(
                    win_bm, wx, wy, wz0 + 0.05, wz1 - 0.05, 0.62,
                    0.05 if side_s > 0 else -0.05,
                    rot_rad=AMH_ROT, facing_south=(side_s < 0),
                )
    # Paired punched dark windows on East facade (replacing full-height black strip)
    east_rot = AMH_ROT + math.pi / 2.0
    for fl_idx in range(1, 4):
        wz0 = fl(fl_idx) + step * 0.24
        wz1 = wz0 + min(1.22, step * 0.42)
        for bi, ly_e in enumerate((-3.6, 3.6)):
            wx, wy = _local_pt(AMH_HX + 0.04, ly_e)
            add_box_vc(bm, col_layer, wx, wy, wz0, wz1, 0.68, 0.04, c_recess, c_recess, rot_rad=east_rot, offset_xyz=offset_xyz)
            win_bm = win_lit_bm if (bi + fl_idx) % 4 < 2 else win_dark_bm
            add_glass_panel(
                win_bm, wx, wy, wz0 + 0.05, wz1 - 0.05, 0.64,
                -0.05, rot_rad=east_rot, facing_south=True,
            )

    # 4. Rooftop features matching aerial/satellite (integrated L-core NW/North, SW tiled room, full-width East solar, NE tank)
    # North stair tower + integrated NW penthouse L-volume
    g_n = terrain.sample(*_local_pt(-2.5, AMH_HY + 1.4))
    lbox(-2.4, AMH_HY + 1.3, g_n - 1.2, z_top + 3.0, 3.2, 1.4, c_white, c_roof)
    lbox(-2.4, AMH_HY + 2.74, fl(0) + 0.8, z_top + 1.8, 0.65, 0.05, c_recess)
    lbox(-11.2, 7.6, z_top - 0.1, z_top + 2.9, 7.2, 2.1, c_white, c_roof)
    lbox(-11.2, 5.48, z_top + 2.55, z_top + 2.85, 7.25, 0.05, c_peach)

    # SW terracotta-tiled rooftop room hugging the SW rounded parapet
    lbox(-16.5, -5.6, z_top - 0.1, z_top + 2.1, 2.0, 2.9, c_white)
    swx, swy = _local_pt(-16.5, -5.6)
    add_hipped_roof_vc(
        bm, col_layer, swx, swy, z_top + 2.05, z_top + 3.2, 2.35, 3.25, c_tile,
        rot_rad=AMH_ROT, offset_xyz=offset_xyz,
    )

    # Full-width East two-thirds solar array (8 tilted rows)
    lbox(8.4, -0.4, z_top - 0.05, z_top + 0.18, 10.6, 7.8, c_rack, c_rack)
    for i in range(8):
        ly_s = 6.6 - i * 1.98
        add_quad_vc(
            bm, col_layer,
            lv(-2.0, ly_s - 0.68, z_top + 0.21), lv(18.8, ly_s - 0.68, z_top + 0.21),
            lv(18.8, ly_s + 0.68, z_top + 0.36), lv(-2.0, ly_s + 0.68, z_top + 0.36),
            c_solar,
        )

    # Blue water tank at NE corner
    tx, ty = _local_pt(19.2, 8.2)
    add_cylinder_vc(bm, col_layer, tx, ty, z_top - 0.05, z_top + 1.55, 0.8, 0.8, 8, c_tank, c_tank, offset_xyz=offset_xyz)

    xs_w = [p[0] for p in (_local_pt(lx, ly) for lx in (-AMH_HX - 2.3, AMH_HX + 0.6) for ly in (-AMH_HY - 1.2, AMH_HY + 2.8))]
    ys_w = [p[1] for p in (_local_pt(lx, ly) for lx in (-AMH_HX - 2.3, AMH_HX + 0.6) for ly in (-AMH_HY - 1.2, AMH_HY + 2.8))]
    return [
        (min(xs_w), min(ys_w), z_bot),
        (max(xs_w), min(ys_w), z_bot),
        (max(xs_w), max(ys_w), z_top + 3.2),
        (min(xs_w), max(ys_w), z_top + 3.2),
    ]
