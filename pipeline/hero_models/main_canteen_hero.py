"""Main Canteen (way/546394562): octagonal Kerala-style dining hall with Mangalore terracotta roof.

References (all in `pipeline/refs/`):
  - `maincanteen_sat.jpg` (Esri) & `ab1_top_google.webp` (Google 2026): +5.4 deg CCW alignment facing Hall Rd,
    steep octagonal pyramid roof, tucked East kitchen wing, compact rear service yard, 3 separated West/SW
    lawn snack kiosks + low brick-red counter/wash wing, and a small NE garden gazebo.
  - `ab1_irl_aerial_far.png`: terracotta pyramid + upper dark louvred cupola cap & white finial spire.
  - `maincanteen_yt_*.png` (YouTube 6qP6Tq49I8Q): wide open West entrance between two thick rust piers under
    a crisp white band tied cleanly into the main octagonal roof, flanking left/right rust-brick planters
    leaving the central approach unobstructed from Hall Rd, and separated square lawn snack kiosks.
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
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

HALL_C: tuple[float, float] = (346.5, -285.2)
BASE_ROT = math.radians(5.4)          # matches Hall Rd (way/528938320) & Amriteshwari Hall
OCT_ROT = BASE_ROT + math.pi / 8.0    # flat octagonal faces squarely face West / North / East / South
HALL_WALL_R = 11.4
ROOF_EAVE_R = 13.0
WALL_H = 4.6
FASCIA_H = 0.36
ROOF_RISE = 7.4
ROOF_TOP_R = 2.8
NECK_H = 0.95
CAP_EAVE_R = 4.2
CAP_RISE = 2.8

# West entrance portal (local rotated coords relative to HALL_C)
ENTRY_LX0 = -16.4
ENTRY_LX1 = -9.0
ENTRY_HALF_Y = 4.35
ENTRY_WALL_H = 4.45
ENTRY_OPEN_HALF_Y = 3.55
ENTRY_OPEN_H = 3.20

# Cleanly separated lawn kiosks (local XY relative to HALL_C — zero collisions with eave or walkways)
KIOSKS_LOCAL: tuple[tuple[float, float], ...] = (
    (-14.2, 9.6),   # NW snack kiosk
    (-14.2, -9.8),  # SW snack/juice kiosk 1
    (-7.2, -14.8),  # SW snack kiosk 2
)
KIOSK_HALF = 1.9

# Low brick-red counter/wash annex east of SW kiosk 2 (maincanteen_yt_kiosks_south.png)
WASH_LOCAL = (-1.8, -15.2, 3.0, 1.55)
# Small NE garden gazebo (maincanteen_sat.jpg)
GAZEBO_LOCAL = (11.2, 9.2, 2.05)

# Snug East kitchen wing + compact walled utility yard behind
KITCHEN_LOCAL = (13.6, 0.0, 3.8, 8.6)
KITCHEN_WALL_H = 3.6
SERVICE_LOCAL = (20.8, 0.2, 3.4, 4.4)
SERVICE_H = 3.1

C_PLINTH = srgb_hex_to_linear_rgba("#94503A")
C_RUST = srgb_hex_to_linear_rgba("#A2523A")
C_WALL = srgb_hex_to_linear_rgba("#EFEAE1")
C_WALL_SHADE = srgb_hex_to_linear_rgba("#E0D9CD")
C_ROOF = srgb_hex_to_linear_rgba("#C26F4C")
C_ROOF_KIOSK = srgb_hex_to_linear_rgba("#B56849")
C_ROOF_PALE = srgb_hex_to_linear_rgba("#CC8C6E")
C_SOFFIT = srgb_hex_to_linear_rgba("#EFECE4")
C_FASCIA = srgb_hex_to_linear_rgba("#F3F0E9")
C_LOUVRE = srgb_hex_to_linear_rgba("#322E2B")
C_OPENING = srgb_hex_to_linear_rgba("#24282E")
C_INTERIOR = srgb_hex_to_linear_rgba("#383431")
C_FINIAL = srgb_hex_to_linear_rgba("#F5F3EC")
C_SLAB = srgb_hex_to_linear_rgba("#BCB9B1")
C_PAVING = srgb_hex_to_linear_rgba("#BFB6A7")
C_SOIL_GREEN = srgb_hex_to_linear_rgba("#5A8A43")


def _lpt(lx: float, ly: float) -> tuple[float, float]:
    return local_to_world_2d(HALL_C[0], HALL_C[1], lx, ly, BASE_ROT)


def _face_frame(i: int, r: float) -> tuple[float, float, float, float]:
    """Centre (x, y), world outward angle, and tangential half-width of octagon face i."""
    ang = OCT_ROT + (2.0 * math.pi * (i + 0.5)) / 8.0
    apothem = r * math.cos(math.pi / 8.0)
    half_w = r * math.sin(math.pi / 8.0)
    return (HALL_C[0] + apothem * math.cos(ang), HALL_C[1] + apothem * math.sin(ang), ang, half_w)


def _face_panel(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    i: int,
    r: float,
    z0: float,
    z1: float,
    t0: float,
    t1: float,
    rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
    proud: float = 0.05,
) -> None:
    fx, fy, ang, _ = _face_frame(i, r)
    nx, ny = math.cos(ang), math.sin(ang)
    tx, ty = -ny, nx
    fx, fy = fx + nx * proud, fy + ny * proud
    ox, oy, oz = offset_xyz
    a = (fx + tx * t0 - ox, fy + ty * t0 - oy)
    b = (fx + tx * t1 - ox, fy + ty * t1 - oy)
    add_quad_vc(
        bm, col_layer,
        bm.verts.new((a[0], a[1], z0 - oz)),
        bm.verts.new((b[0], b[1], z0 - oz)),
        bm.verts.new((b[0], b[1], z1 - oz)),
        bm.verts.new((a[0], a[1], z1 - oz)),
        rgba,
    )


def _kiosk(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    terrain: Any,
    lx: float,
    ly: float,
    offset_xyz: tuple[float, float, float],
) -> float:
    """Small rotated square snack kiosk: rust counter half-walls, dark band + mullions, clay pyramid roof."""
    kx, ky = _lpt(lx, ly)
    h = KIOSK_HALF
    g = terrain.sample(kx, ky)
    z_floor = g + 0.16
    z_eave = z_floor + 2.25
    add_box_vc(bm, col_layer, kx, ky, g - 1.2, z_floor, h + 0.32, h + 0.32, C_PAVING, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kx, ky, z_floor, z_floor + 0.88, h, h, C_RUST, C_FASCIA, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kx, ky, z_floor + 0.88, z_floor + 1.92, h - 0.1, h - 0.1, C_OPENING, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px, py = local_to_world_2d(kx, ky, sx * (h - 0.11), sy * (h - 0.11), BASE_ROT)
            add_box_vc(bm, col_layer, px, py, z_floor + 0.88, z_floor + 1.92, 0.11, 0.11, C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for m in (-0.34, 0.34):
        mx, my = local_to_world_2d(kx, ky, m * h, 0.0, BASE_ROT)
        add_box_vc(bm, col_layer, mx, my, z_floor + 0.88, z_floor + 1.92, 0.05, h - 0.02, C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
        mx2, my2 = local_to_world_2d(kx, ky, 0.0, m * h, BASE_ROT)
        add_box_vc(bm, col_layer, mx2, my2, z_floor + 0.88, z_floor + 1.92, h - 0.02, 0.05, C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kx, ky, z_floor + 1.92, z_eave, h, h, C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_hipped_roof_vc(
        bm, col_layer, kx, ky, z_eave, z_eave + 1.55, h + 0.72, h + 0.72, C_ROOF_KIOSK,
        rot_rad=BASE_ROT, soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz,
    )
    for k in range(4):
        add_glass_panel(win_lit_bm, kx, ky, z_floor + 0.94, z_floor + 1.88, h - 0.28, -(h + 0.02),
                        rot_rad=BASE_ROT + k * math.pi / 2.0, facing_south=True)
    return z_eave + 1.55


def build_main_canteen(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    z_bottom: float,
    z_plinth: float,
) -> list[tuple[float, float, float]]:
    """Build rotated octagonal Main Canteen, seamless West portal, unblocked approach, kiosks & tucked East kitchen."""
    cx, cy = HALL_C
    z_ground = terrain.sample(cx, cy)
    z_fore = z_ground + 0.16
    z_floor = z_ground + 0.44
    z_eave = z_floor + WALL_H
    z_roof_top = z_eave + ROOF_RISE
    hall_bot = min(z_bottom, z_ground - 1.5)
    ox, oy, oz = offset_xyz

    # 1. Octagonal main dining hall: rust plinth, cream/white walls, two openings per free face
    add_cylinder_vc(bm, col_layer, cx, cy, hall_bot, z_floor, HALL_WALL_R + 0.45, HALL_WALL_R + 0.45, 8,
                    C_PLINTH, C_PAVING, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_floor, z_eave, HALL_WALL_R, HALL_WALL_R, 8,
                    C_WALL, None, rot_rad=OCT_ROT, offset_xyz=offset_xyz)

    for i in range(8):
        _, _, ang, half_w = _face_frame(i, HALL_WALL_R)
        local_ang_deg = round(math.degrees(ang - BASE_ROT)) % 360
        if local_ang_deg in (0, 180):
            continue  # East -> kitchen, West -> entrance portico
        for t_c in (-half_w * 0.45, half_w * 0.45):
            _face_panel(bm, col_layer, i, HALL_WALL_R, z_floor + 0.85, z_floor + 3.1, t_c - 0.85, t_c + 0.85,
                        C_OPENING, offset_xyz)
            tx, ty = -math.sin(ang), math.cos(ang)
            add_glass_panel(
                win_lit_bm, cx + tx * t_c, cy + ty * t_c, z_floor + 0.9, z_floor + 3.05, 0.8,
                -(HALL_WALL_R * math.cos(math.pi / 8.0) + 0.09),
                rot_rad=ang + math.pi / 2.0, facing_south=True,
            )
        _face_panel(bm, col_layer, i, HALL_WALL_R, z_floor, z_floor + 0.44, -half_w, half_w, C_RUST, offset_xyz, 0.03)

    # 2. Steep Mangalore clay-tile pyramid roof + white fascia + soffit + clean louvred cupola
    add_cylinder_vc(bm, col_layer, cx, cy, z_eave - FASCIA_H, z_eave, ROOF_EAVE_R + 0.04, ROOF_EAVE_R + 0.04, 8,
                    C_FASCIA, None, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_eave, z_roof_top, ROOF_EAVE_R, ROOF_TOP_R, 8,
                    C_ROOF, C_ROOF, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    for i in range(8):
        a0 = OCT_ROT + 2.0 * math.pi * i / 8.0
        a1 = OCT_ROT + 2.0 * math.pi * (i + 1) / 8.0
        pts = [(ROOF_EAVE_R, a1), (ROOF_EAVE_R, a0), (HALL_WALL_R, a0), (HALL_WALL_R, a1)]
        vs = [bm.verts.new((cx + r * math.cos(a) - ox, cy + r * math.sin(a) - oy, z_eave - FASCIA_H - oz)) for r, a in pts]
        add_quad_vc(bm, col_layer, vs[3], vs[2], vs[1], vs[0], C_SOFFIT)

    add_cylinder_vc(bm, col_layer, cx, cy, z_roof_top - 0.3, z_roof_top + NECK_H, ROOF_TOP_R - 0.35, ROOF_TOP_R - 0.35, 8,
                    C_LOUVRE, None, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    z_cap = z_roof_top + NECK_H
    # Clean terracotta cupola cap (no bright white octagonal ring artifact in top-down view)
    add_cylinder_vc(bm, col_layer, cx, cy, z_cap - 0.12, z_cap, CAP_EAVE_R, CAP_EAVE_R, 8,
                    C_ROOF_KIOSK, C_SOFFIT, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_cap, z_cap + CAP_RISE, CAP_EAVE_R, 0.20, 8,
                    C_ROOF, C_ROOF, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    z_apex = z_cap + CAP_RISE
    add_cylinder_vc(bm, col_layer, cx, cy, z_apex - 0.1, z_apex + 1.15, 0.22, 0.03, 6, C_FINIAL, C_FINIAL, offset_xyz=offset_xyz)

    # 3. Seamless West entrance portal tied cleanly into the main octagonal roof slope
    ex_c = 0.5 * (ENTRY_LX0 + ENTRY_LX1)
    ex_h = 0.5 * (ENTRY_LX1 - ENTRY_LX0)
    wx_e, wy_e = _lpt(ex_c, 0.0)
    e_bot = min(hall_bot, terrain.sample(*_lpt(ENTRY_LX0 - 3.0, 0.0)) - 1.5)
    z_e_eave = z_floor + ENTRY_WALL_H

    wp_x, wp_y = _lpt(ex_c - 0.35, 0.0)
    add_box_vc(bm, col_layer, wp_x, wp_y, e_bot, z_floor, ex_h + 0.4, ENTRY_HALF_Y + 0.3, C_PLINTH, C_PAVING,
               rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for sy in (-1.0, 1.0):
        swx, swy = _lpt(ex_c, sy * (ENTRY_HALF_Y - 0.48))
        add_box_vc(bm, col_layer, swx, swy, z_floor, z_e_eave, ex_h, 0.48, C_WALL, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, wx_e, wy_e, z_floor + ENTRY_OPEN_H, z_e_eave, ex_h, ENTRY_HALF_Y - 0.9,
               C_WALL, C_WALL, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    # Recessed shaded portal interior + soffit + floor
    x_back_l = -HALL_WALL_R * math.cos(math.pi / 8.0) - 0.05
    b_wx, b_wy = _lpt(x_back_l, 0.0)
    add_box_vc(bm, col_layer, b_wx, b_wy, z_floor, z_floor + ENTRY_OPEN_H, 0.06, ENTRY_OPEN_HALF_Y + 0.25,
               C_INTERIOR, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, wx_e, wy_e, z_floor + ENTRY_OPEN_H - 0.02, z_floor + ENTRY_OPEN_H, ex_h, ENTRY_HALF_Y - 0.9,
               C_SOFFIT, None, emit_bottom=True, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_glass_panel(win_lit_bm, b_wx, b_wy, z_floor + 0.1, z_floor + ENTRY_OPEN_H - 0.2, ENTRY_OPEN_HALF_Y,
                    -0.08, rot_rad=BASE_ROT - math.pi / 2.0, facing_south=True)
    add_box_vc(bm, col_layer, wx_e, wy_e, z_floor - 0.02, z_floor + 0.02, ex_h, ENTRY_HALF_Y - 0.9,
               C_PAVING, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    # Two stout round rust columns framing the open entrance portal
    for sy in (-1.0, 1.0):
        px, py = _lpt(ENTRY_LX0 + 0.55, sy * (ENTRY_OPEN_HALF_Y - 0.1))
        add_cylinder_vc(bm, col_layer, px, py, z_floor, z_floor + ENTRY_OPEN_H, 0.39, 0.39, 8,
                        C_RUST, None, offset_xyz=offset_xyz)
    # Hipped terracotta roof over West portal rising right into the octagonal pyramid slope (matches photos)
    wr_x, wr_y = _lpt(ex_c - 0.20, 0.0)
    add_box_vc(bm, col_layer, wr_x, wr_y, z_e_eave - 0.32, z_e_eave, ex_h + 0.80, ENTRY_HALF_Y + 0.72,
               C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_hipped_roof_vc(
        bm, col_layer, wr_x, wr_y, z_e_eave, z_e_eave + 1.95, ex_h + 0.82, ENTRY_HALF_Y + 0.74,
        C_ROOF, rot_rad=BASE_ROT, soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz,
    )

    # 4. Unblocked sandstone forecourt apron + low 2-step rise + ONLY flanking left/right planters
    flx0, flx1 = ENTRY_LX0 - 6.2, ENTRY_LX0
    fc_wx, fc_wy = _lpt(0.5 * (flx0 + flx1), 0.0)
    f_ground = terrain.sample(fc_wx, fc_wy)
    add_box_vc(bm, col_layer, fc_wx, fc_wy, f_ground - 1.2, z_fore, 0.5 * (flx1 - flx0), 5.0,
               C_PAVING, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for k in range(2):
        z_k = z_fore + (z_floor - z_fore) * (k + 1) / 3.0
        sx_w, sy_w = _lpt(ENTRY_LX0 - 0.30 - (1 - k) * 0.35, 0.0)
        add_box_vc(bm, col_layer, sx_w, sy_w, z_fore - 0.1, z_k, 0.20 + (1 - k) * 0.18, ENTRY_OPEN_HALF_Y + 0.3,
                   C_PAVING, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for py in (-4.1, 4.1):
        plx, ply = _lpt(ENTRY_LX0 - 2.9, py)
        add_box_vc(bm, col_layer, plx, ply, z_fore, z_fore + 0.45, 2.2, 0.58, C_RUST, C_SOIL_GREEN,
                   rot_rad=BASE_ROT, offset_xyz=offset_xyz)

    # 5. Separated snack kiosks + low brick-red counter/wash wing + NE garden gazebo
    z_tops = [_kiosk(bm, col_layer, win_lit_bm, terrain, lx, ly, offset_xyz) for lx, ly in KIOSKS_LOCAL]

    wlx, wly, whx, why = WASH_LOCAL
    wwx, wwy = _lpt(wlx, wly)
    wg = terrain.sample(wwx, wwy)
    add_box_vc(bm, col_layer, wwx, wwy, wg - 1.0, wg + 1.25, whx, why, C_RUST, C_FASCIA, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, wwx, wwy, wg + 1.25, wg + 1.95, whx - 0.08, why - 0.08, C_OPENING, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, wwx, wwy, wg + 1.95, wg + 2.20, whx + 0.25, why + 0.25, C_ROOF_PALE, C_ROOF_PALE, rot_rad=BASE_ROT, offset_xyz=offset_xyz)

    glx, gly, gr = GAZEBO_LOCAL
    gwx, gwy = _lpt(glx, gly)
    gg = terrain.sample(gwx, gwy)
    add_cylinder_vc(bm, col_layer, gwx, gwy, gg - 0.8, gg + 0.3, gr + 0.2, gr + 0.2, 8, C_PLINTH, C_PAVING, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, gwx, gwy, gg + 0.3, gg + 2.3, gr * 0.72, gr * 0.72, 8, C_WALL_SHADE, None, rot_rad=OCT_ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, gwx, gwy, gg + 2.3, gg + 3.7, gr + 0.55, 0.12, 8, C_ROOF_KIOSK, C_ROOF_KIOSK, rot_rad=OCT_ROT, offset_xyz=offset_xyz)

    # 6. Snug East kitchen wing tucked cleanly inside octagon's N-S span
    klx, kly, khx, khy = KITCHEN_LOCAL
    kwx, kwy = _lpt(klx, kly)
    k_floor = z_floor
    k_bot = min(z_bottom, terrain.sample(kwx, kwy) - 1.5)
    add_box_vc(bm, col_layer, kwx, kwy, k_bot, k_floor, khx, khy, C_PLINTH, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kwx, kwy, k_floor, k_floor + KITCHEN_WALL_H, khx, khy, C_WALL_SHADE, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    for sy in (-1.0, 1.0):
        for j in range(3):
            vy_wx, vy_wy = _lpt(klx + khx + 0.02, sy * (1.8 + j * 2.5))
            add_box_vc(bm, col_layer, vy_wx, vy_wy, k_floor + 1.2, k_floor + 2.5, 0.04, 0.72,
                       C_OPENING, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kwx, kwy, k_floor + KITCHEN_WALL_H - 0.32, k_floor + KITCHEN_WALL_H, khx + 0.75, khy + 0.75,
               C_FASCIA, None, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    add_hipped_roof_vc(
        bm, col_layer, kwx, kwy, k_floor + KITCHEN_WALL_H, k_floor + KITCHEN_WALL_H + 1.25,
        khx + 0.75, khy + 0.75, C_ROOF_PALE, rot_rad=BASE_ROT, soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz,
    )

    # 7. Compact walled rear washing/service yard east of kitchen
    slx, sly, shx, shy = SERVICE_LOCAL
    swx, swy = _lpt(slx, sly)
    s_ground = terrain.sample(swx, swy)
    s_floor = z_ground + 0.18
    s_bot = min(s_ground - 1.5, k_bot)
    # Enclosed North store block + lower walled South wash court + tank stand
    nwx, nwy = _lpt(slx - 0.2, 2.0)
    add_box_vc(bm, col_layer, nwx, nwy, s_bot, s_floor + SERVICE_H, shx - 0.2, 2.3, C_WALL_SHADE, C_SLAB, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    cwx, cwy = _lpt(slx - 0.2, -2.0)
    add_box_vc(bm, col_layer, cwx, cwy, s_bot, s_floor + 1.4, shx - 0.2, 2.2, C_WALL_SHADE, C_PAVING, rot_rad=BASE_ROT, offset_xyz=offset_xyz)
    twx, twy = _lpt(slx + 1.2, 2.2)
    add_box_vc(bm, col_layer, twx, twy, s_floor + SERVICE_H, s_floor + SERVICE_H + 1.5, 0.9, 0.9, C_SLAB, C_SLAB, rot_rad=BASE_ROT, offset_xyz=offset_xyz)

    corners_w = [
        _lpt(lx, ly)
        for lx in (flx0, slx + shx + 0.2)
        for ly in (-ROOF_EAVE_R - 3.8, ROOF_EAVE_R + 1.2)
    ]
    z_max = max([z_apex + 1.2] + z_tops)
    return [
        (min(p[0] for p in corners_w), min(p[1] for p in corners_w), z_bottom),
        (max(p[0] for p in corners_w), min(p[1] for p in corners_w), z_bottom),
        (max(p[0] for p in corners_w), max(p[1] for p in corners_w), z_max),
        (min(p[0] for p in corners_w), max(p[1] for p in corners_w), z_max),
    ]
