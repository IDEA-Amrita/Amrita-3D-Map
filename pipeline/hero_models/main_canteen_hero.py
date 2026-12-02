"""Main Canteen (way/546394562): octagonal Kerala-style dining hall with a tall terracotta pyramid roof.

References (all in `pipeline/refs/`):
  - `maincanteen_sat.jpg` (Esri): plan. The OSM outline sits ~7.5 m west / 2 m north of the real
    roof (see `shift_footprints`); the eight hip lines meet near (346.5, -281) in the north-leaning
    image, so the hall is centred on (348, -285.8) on the ground. East of the hall: a long N-S
    kitchen wing under a paler roof, then a flat-roofed grey service block (replaces OSM
    way/546394563).
  - `ab1_irl_aerial_far.png` (bottom-right): steep eight-sided pyramid with a separate small
    pyramid cap on a dark neck and a white finial.
  - `maincanteen_yt_*.png` (YouTube 6qP6Tq49I8Q, 8:02-8:22, walking north on the road west of
    the canteen): white walls with plain dark openings on a rust plinth, white fascia boards; a
    wide open West entrance between two thick rust piers under a deep white band, the dining hall
    visible straight through; rust-edged planters on the forecourt; small square kiosks with rust
    half-walls, corner posts, dark window bands and tiled pyramid roofs standing in front of the
    West faces.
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
    srgb_hex_to_linear_rgba,
)

HALL_C: tuple[float, float] = (348.0, -285.8)
HALL_WALL_R = 11.6        # circumradius of the octagonal hall walls
ROOF_EAVE_R = 13.3        # circumradius of the roof at the eave (~1.6 m overhang)
ROT = math.pi / 8.0       # flat faces N/S/E/W, matching the OSM outline
WALL_H = 4.6
FASCIA_H = 0.45
ROOF_RISE = 7.9          # ~40 deg pitch, as steep as the aerial
ROOF_TOP_R = 2.9
NECK_H = 1.0
CAP_EAVE_R = 4.5
CAP_RISE = 3.1

# West entrance block (the OSM stub / pale roof triangle in the satellite image)
ENTRY_X0 = 331.4          # West face
ENTRY_X1 = 338.6          # runs into the hall
ENTRY_HALF_Y = 4.2
ENTRY_WALL_H = 4.4         # low wide portico: eave just under the hall eave (photo)
ENTRY_OPEN_HALF_Y = 3.4   # clear opening between the two rust piers
ENTRY_OPEN_H = 3.1

KIOSKS: tuple[tuple[float, float], ...] = ((334.0, -277.6), (334.0, -294.0), (339.5, -299.5))  # ~2 m off the NW/SW walls
KIOSK_HALF = 2.1

KITCHEN_C: tuple[float, float] = (364.4, -287.5)
KITCHEN_HALF: tuple[float, float] = (4.0, 11.2)
KITCHEN_WALL_H = 3.6

SERVICE_C: tuple[float, float] = (374.6, -283.4)
SERVICE_HALF: tuple[float, float] = (5.6, 4.6)
SERVICE_H = 3.3

C_PLINTH = srgb_hex_to_linear_rgba("#8E4B36")
C_RUST = srgb_hex_to_linear_rgba("#9A4E36")
C_WALL = srgb_hex_to_linear_rgba("#ECE7DE")
C_WALL_SHADE = srgb_hex_to_linear_rgba("#DCD5C8")
C_ROOF = srgb_hex_to_linear_rgba("#B6694C")  # weathered clay tile (video), warmer in the satellite
C_ROOF_KIOSK = srgb_hex_to_linear_rgba("#AE7058")
C_ROOF_PALE = srgb_hex_to_linear_rgba("#CC9A80")
C_SOFFIT = srgb_hex_to_linear_rgba("#F1EDE5")
C_FASCIA = srgb_hex_to_linear_rgba("#F4F1EA")
C_LOUVRE = srgb_hex_to_linear_rgba("#2E2A27")
C_OPENING = srgb_hex_to_linear_rgba("#26282A")
C_INTERIOR = srgb_hex_to_linear_rgba("#3A3633")
C_FINIAL = srgb_hex_to_linear_rgba("#F6F4EE")
C_SLAB = srgb_hex_to_linear_rgba("#B7B5AE")
C_PAVING = srgb_hex_to_linear_rgba("#BDB4A6")
C_SOIL_GREEN = srgb_hex_to_linear_rgba("#5E8A45")


def _face_frame(i: int, r: float) -> tuple[float, float, float, float]:
    """Centre (x, y), outward angle and half-width of octagon face i for circumradius r."""
    ang = ROT + (2.0 * math.pi * (i + 0.5)) / 8.0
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
    """Flat outward panel on octagon face i between tangential offsets t0..t1 (metres from face centre)."""
    fx, fy, ang, _ = _face_frame(i, r)
    nx, ny = math.cos(ang), math.sin(ang)
    tx, ty = -ny, nx
    fx, fy = fx + nx * proud, fy + ny * proud
    ox, oy, oz = offset_xyz
    a = (fx + tx * t0 - ox, fy + ty * t0 - oy)
    b = (fx + tx * t1 - ox, fy + ty * t1 - oy)
    v0 = bm.verts.new((a[0], a[1], z0 - oz))
    v1 = bm.verts.new((b[0], b[1], z0 - oz))
    v2 = bm.verts.new((b[0], b[1], z1 - oz))
    v3 = bm.verts.new((a[0], a[1], z1 - oz))
    add_quad_vc(bm, col_layer, v0, v1, v2, v3, rgba)


def _x_panel(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    x: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
) -> None:
    """West-facing (-X) vertical quad at x spanning y0..y1 (y0 > y1 keeps the normal pointing West)."""
    ox, oy, oz = offset_xyz
    v0 = bm.verts.new((x - ox, y0 - oy, z0 - oz))
    v1 = bm.verts.new((x - ox, y1 - oy, z0 - oz))
    v2 = bm.verts.new((x - ox, y1 - oy, z1 - oz))
    v3 = bm.verts.new((x - ox, y0 - oy, z1 - oz))
    add_quad_vc(bm, col_layer, v0, v1, v2, v3, rgba)


def _kiosk(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    terrain: Any,
    x: float,
    y: float,
    offset_xyz: tuple[float, float, float],
) -> float:
    """Small square snack kiosk (video): rust half-walls, white-framed dark window band, big tiled pyramid roof."""
    h = KIOSK_HALF
    g = terrain.sample(x, y)
    z_floor = g + 0.2
    z_eave = z_floor + 2.3
    add_box_vc(bm, col_layer, x, y, g - 1.2, z_floor, h + 0.3, h + 0.3, C_PAVING, C_PAVING, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, x, y, z_floor, z_floor + 0.9, h, h, C_RUST, C_FASCIA, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, x, y, z_floor + 0.9, z_floor + 1.95, h - 0.1, h - 0.1, C_OPENING, None, offset_xyz=offset_xyz)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_vc(bm, col_layer, x + sx * (h - 0.12), y + sy * (h - 0.12), z_floor + 0.9, z_floor + 1.95,
                       0.12, 0.12, C_FASCIA, None, offset_xyz=offset_xyz)
    for k in (-1.0, 1.0):  # white mullions on each face
        add_box_vc(bm, col_layer, x + k * h * 0.33, y, z_floor + 0.9, z_floor + 1.95, 0.05, h - 0.02, C_FASCIA, None,
                   offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, x, y + k * h * 0.33, z_floor + 0.9, z_floor + 1.95, h - 0.02, 0.05, C_FASCIA, None,
                   offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, x, y, z_floor + 1.95, z_eave, h, h, C_FASCIA, None, offset_xyz=offset_xyz)
    add_hipped_roof_vc(bm, col_layer, x, y, z_eave, z_eave + 1.6, h + 0.75, h + 0.75, C_ROOF_KIOSK,
                       soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz)
    for k in range(4):
        add_glass_panel(win_lit_bm, x, y, z_floor + 0.95, z_floor + 1.9, h - 0.3, -(h + 0.02),
                        rot_rad=k * math.pi / 2.0, facing_south=True)
    return z_eave + 1.6


def build_main_canteen(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    z_bottom: float,
    z_plinth: float,
) -> list[tuple[float, float, float]]:
    cx, cy = HALL_C
    z_floor = z_plinth + 0.25
    z_eave = z_floor + WALL_H
    z_roof_top = z_eave + ROOF_RISE
    hall_bot = min(z_bottom, terrain.sample(cx, cy) - 1.5)
    ox, oy, oz = offset_xyz

    # 1. Hall: rust plinth, white octagonal walls
    add_cylinder_vc(bm, col_layer, cx, cy, hall_bot, z_floor, HALL_WALL_R + 0.5, HALL_WALL_R + 0.5, 8,
                    C_PLINTH, C_PAVING, rot_rad=ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_floor, z_eave, HALL_WALL_R, HALL_WALL_R, 8,
                    C_WALL, None, rot_rad=ROT, offset_xyz=offset_xyz)

    # Plain dark openings, two per face (photo); skip West (entrance block) and East (kitchen)
    for i in range(8):
        _, _, ang, half_w = _face_frame(i, HALL_WALL_R)
        facing_deg = round(math.degrees(ang)) % 360
        if facing_deg in (0, 180):
            continue
        for t_c in (-half_w * 0.45, half_w * 0.45):
            _face_panel(bm, col_layer, i, HALL_WALL_R, z_floor + 0.85, z_floor + 3.1, t_c - 0.85, t_c + 0.85,
                        C_OPENING, offset_xyz)
            tx, ty = -math.sin(ang), math.cos(ang)
            add_glass_panel(
                win_lit_bm, cx + tx * t_c, cy + ty * t_c, z_floor + 0.9, z_floor + 3.05, 0.8,
                -(HALL_WALL_R * math.cos(math.pi / 8.0) + 0.09),
                rot_rad=ang + math.pi / 2.0, facing_south=True,
            )
        # rust sill band under the openings
        _face_panel(bm, col_layer, i, HALL_WALL_R, z_floor, z_floor + 0.45, -half_w, half_w, C_RUST, offset_xyz, 0.03)

    # 2. Steep eight-sided pyramid roof: white fascia board, soffit, tiles
    add_cylinder_vc(bm, col_layer, cx, cy, z_eave - FASCIA_H, z_eave, ROOF_EAVE_R + 0.04, ROOF_EAVE_R + 0.04, 8,
                    C_FASCIA, None, rot_rad=ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_eave, z_roof_top, ROOF_EAVE_R, ROOF_TOP_R, 8,
                    C_ROOF, C_ROOF, rot_rad=ROT, offset_xyz=offset_xyz)
    for i in range(8):
        a0 = ROT + 2.0 * math.pi * i / 8.0
        a1 = ROT + 2.0 * math.pi * (i + 1) / 8.0
        pts = [(ROOF_EAVE_R, a1), (ROOF_EAVE_R, a0), (HALL_WALL_R, a0), (HALL_WALL_R, a1)]
        vs = [bm.verts.new((cx + r * math.cos(a) - ox, cy + r * math.sin(a) - oy, z_eave - FASCIA_H - oz)) for r, a in pts]
        add_quad_vc(bm, col_layer, vs[3], vs[2], vs[1], vs[0], C_SOFFIT)

    # 3. Louvred neck + separate small pyramid cap + white finial (aerial)
    add_cylinder_vc(bm, col_layer, cx, cy, z_roof_top - 0.3, z_roof_top + NECK_H, ROOF_TOP_R - 0.35, ROOF_TOP_R - 0.35, 8,
                    C_LOUVRE, None, rot_rad=ROT, offset_xyz=offset_xyz)
    z_cap = z_roof_top + NECK_H
    add_cylinder_vc(bm, col_layer, cx, cy, z_cap - 0.22, z_cap, CAP_EAVE_R + 0.04, CAP_EAVE_R + 0.04, 8,
                    C_FASCIA, C_SOFFIT, rot_rad=ROT, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_cap, z_cap + CAP_RISE, CAP_EAVE_R, 0.22, 8,
                    C_ROOF, C_ROOF, rot_rad=ROT, offset_xyz=offset_xyz)
    z_apex = z_cap + CAP_RISE
    add_cylinder_vc(bm, col_layer, cx, cy, z_apex - 0.1, z_apex + 0.5, 0.26, 0.2, 6, C_FINIAL, None, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z_apex + 0.5, z_apex + 1.25, 0.2, 0.03, 6, C_FINIAL, C_FINIAL, offset_xyz=offset_xyz)

    # 4. West entrance block: wide open portal between two thick rust piers under a deep white band
    ey = cy
    ex_c = (ENTRY_X0 + ENTRY_X1) / 2.0
    ex_h = (ENTRY_X1 - ENTRY_X0) / 2.0
    e_bot = min(hall_bot, terrain.sample(ENTRY_X0 - 3.0, ey) - 1.5)
    z_e_eave = z_floor + ENTRY_WALL_H
    add_box_vc(bm, col_layer, ex_c - 0.4, ey, e_bot, z_floor, ex_h + 0.4, ENTRY_HALF_Y + 0.3, C_PLINTH, C_PAVING,
               offset_xyz=offset_xyz)
    # side walls (N and S) and the band above the opening
    for sy in (-1.0, 1.0):
        add_box_vc(bm, col_layer, ex_c, ey + sy * (ENTRY_HALF_Y - 0.5), z_floor, z_e_eave, ex_h, 0.5,
                   C_WALL, None, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, ex_c, ey, z_floor + ENTRY_OPEN_H, z_e_eave, ex_h, ENTRY_HALF_Y - 0.9,
               C_WALL, C_WALL, offset_xyz=offset_xyz)
    # dark interior seen through the portal (back wall of the porch = hall interior)
    x_back = cx - HALL_WALL_R * math.cos(math.pi / 8.0) - 0.06  # the hall's West wall closes the porch
    _x_panel(bm, col_layer, x_back, ey + ENTRY_OPEN_HALF_Y + 0.3, ey - ENTRY_OPEN_HALF_Y - 0.3,
             z_floor, z_floor + ENTRY_OPEN_H, C_INTERIOR, offset_xyz)
    add_box_vc(bm, col_layer, ex_c, ey, z_floor + ENTRY_OPEN_H - 0.02, z_floor + ENTRY_OPEN_H, ex_h, ENTRY_HALF_Y - 0.9,
               C_SOFFIT, None, emit_bottom=True, offset_xyz=offset_xyz)
    add_glass_panel(win_lit_bm, x_back - 0.03, ey, z_floor + 0.1, z_floor + ENTRY_OPEN_H - 0.2, ENTRY_OPEN_HALF_Y,
                    0.0, rot_rad=-math.pi / 2.0, facing_south=True)
    # porch floor + two thick rust piers at the portal edges
    add_box_vc(bm, col_layer, ex_c, ey, z_floor - 0.02, z_floor + 0.02, ex_h, ENTRY_HALF_Y - 0.9, C_PAVING, C_PAVING,
               offset_xyz=offset_xyz)
    for sy in (-1.0, 1.0):
        add_cylinder_vc(bm, col_layer, ENTRY_X0 + 0.55, ey + sy * (ENTRY_OPEN_HALF_Y - 0.1), z_floor, z_floor + ENTRY_OPEN_H,
                        0.38, 0.38, 8, C_RUST, None, offset_xyz=offset_xyz)
    # white fascia + low hipped tile roof over the entrance block, running back under the hall eave
    add_box_vc(bm, col_layer, ex_c - 0.35, ey, z_e_eave - 0.4, z_e_eave, ex_h + 0.75, ENTRY_HALF_Y + 0.75,
               C_FASCIA, None, offset_xyz=offset_xyz)
    add_hipped_roof_vc(bm, col_layer, ex_c - 0.35, ey, z_e_eave, z_e_eave + 1.5, ex_h + 0.75, ENTRY_HALF_Y + 0.75,
                       C_ROOF, soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz)

    # 5. Forecourt: paved apron, steps, rust-edged planters
    fx0, fx1 = ENTRY_X0 - 6.5, ENTRY_X0
    f_ground = terrain.sample((fx0 + fx1) / 2.0, ey)
    z_fore = max(f_ground + 0.06, z_floor - 0.5)
    add_box_vc(bm, col_layer, (fx0 + fx1) / 2.0, ey, f_ground - 1.2, z_fore, (fx1 - fx0) / 2.0, 5.2, C_PAVING, C_PAVING,
               offset_xyz=offset_xyz)
    n_steps = 3
    for k in range(n_steps):
        z_k = z_fore + (z_floor - z_fore) * (k + 1) / (n_steps + 1)
        add_box_vc(bm, col_layer, ENTRY_X0 - 0.35 - (n_steps - 1 - k) * 0.35, ey, z_fore - 0.1, z_k,
                   0.18 + (n_steps - 1 - k) * 0.17, ENTRY_OPEN_HALF_Y + 0.4, C_PAVING, C_PAVING, offset_xyz=offset_xyz)
    for py in (-3.9, 3.9):
        add_box_vc(bm, col_layer, ENTRY_X0 - 2.6, ey + py, z_fore, z_fore + 0.55, 1.6, 0.6, C_RUST, C_SOIL_GREEN,
                   offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, fx0 + 1.2, ey, z_fore, z_fore + 0.5, 0.6, 1.8, C_RUST, C_SOIL_GREEN, offset_xyz=offset_xyz)

    # 6. Kiosks along the West front (photo)
    z_tops = [_kiosk(bm, col_layer, win_lit_bm, terrain, kx, ky, offset_xyz) for kx, ky in KIOSKS]

    # 7. East kitchen wing: long N-S block under a paler, flatter hipped roof
    kx, ky = KITCHEN_C
    khx, khy = KITCHEN_HALF
    k_ground = max(terrain.sample(kx, ky - khy), terrain.sample(kx, ky + khy), terrain.sample(kx, ky))
    k_floor = max(z_floor, k_ground + 0.2)
    k_bot = min(z_bottom, terrain.sample(kx, ky) - 1.5)
    add_box_vc(bm, col_layer, kx, ky, k_bot, k_floor, khx, khy, C_PLINTH, C_PAVING, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kx, ky, k_floor, k_floor + KITCHEN_WALL_H, khx, khy, C_WALL_SHADE, None, offset_xyz=offset_xyz)
    for sy in (-1.0, 1.0):
        for j in range(3):
            yy = ky + sy * (2.5 + j * 3.2)
            add_box_vc(bm, col_layer, kx + khx + 0.02, yy, k_floor + 1.2, k_floor + 2.6, 0.04, 0.8,
                       C_OPENING, None, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kx, ky, k_floor + KITCHEN_WALL_H - 0.35, k_floor + KITCHEN_WALL_H, khx + 0.9, khy + 0.9,
               C_FASCIA, None, offset_xyz=offset_xyz)
    add_hipped_roof_vc(bm, col_layer, kx, ky, k_floor + KITCHEN_WALL_H, k_floor + KITCHEN_WALL_H + 1.15,
                       khx + 0.9, khy + 0.9, C_ROOF_PALE, soffit_rgba=C_SOFFIT, offset_xyz=offset_xyz)

    # 8. Flat-roofed service block east of the kitchen (stores / washing area)
    sx, sy_ = SERVICE_C
    shx, shy = SERVICE_HALF
    s_ground = terrain.sample(sx, sy_)
    s_floor = max(s_ground + 0.15, k_floor - 0.3)
    s_bot = min(s_ground - 1.5, k_bot)
    add_box_vc(bm, col_layer, sx, sy_, s_bot, s_floor + SERVICE_H, shx, shy, C_WALL_SHADE, C_SLAB, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, sx, sy_, s_floor + SERVICE_H, s_floor + SERVICE_H + 0.5, shx + 0.1, shy + 0.1,
               C_WALL, C_SLAB, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, sx + 1.8, sy_ + 1.4, s_floor + SERVICE_H + 0.5, s_floor + SERVICE_H + 2.1, 1.0, 1.0,
               C_SLAB, C_SLAB, offset_xyz=offset_xyz)  # water tank stand

    x_min = min(fx0, min(k[0] for k in KIOSKS) - KIOSK_HALF - 0.7)
    x_max = sx + shx + 0.2
    y_min = min(cy - ROOF_EAVE_R, ky - khy - 1.0, min(k[1] for k in KIOSKS) - KIOSK_HALF - 0.7)
    y_max = max(cy + ROOF_EAVE_R, ky + khy + 1.0, max(k[1] for k in KIOSKS) + KIOSK_HALF + 0.7)
    z_max = max([z_apex + 1.3] + z_tops)
    return [
        (x_min, y_min, z_bottom),
        (x_max, y_min, z_bottom),
        (x_max, y_max, z_max),
        (x_min, y_max, z_max),
    ]
