"""1-floor Engineering Workshop, Foundry, Chemical Lab & Lathe sheds behind AB-1."""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .geom_helpers import (
    add_box_vc,
    add_gabled_roof_vc,
    add_glass_panel,
    add_hipped_roof_vc,
    add_quad_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# West zone (way/380926299): 130.5m x 48.3m behind AB-1 north-west courtyard alley
WORKSHOPS_WEST_CX = 234.65
WORKSHOPS_WEST_CY = -142.71
WORKSHOPS_WEST_ROT = 0.1171  # +6.71 deg

# East zone (way/380926300): 39.0m x 83.1m behind AB-1 north-east (Lathe & Mechanical Workshops)
WORKSHOPS_EAST_CX = 325.10
WORKSHOPS_EAST_CY = -152.24
WORKSHOPS_EAST_ROT = 0.1208  # +6.92 deg

# Per-bay specs inside way/380926299: (lx, ly, half_len, half_wid, kind, roof_hex)
# Verified against 2026 Google Maps Satellite & Power House 1 photo (`gmaps_powerhouse.png`):
#   - W0: Power House 1 utility station + fenced transformer yard on SW side
#   - W1: Shorter south-tucked cabin opening the large north-central wooded grove
#   - W2: North-shifted Chemical Lab bay leaving a tree-shaded yard on Hall Rd
#   - W2b: Public Washroom terracotta utility pavilion on north edge (Play Ground Rd)
#   - W3-W5: Lab/Foundry & wider Amrita Racing (No. 5 SAE Shed) with weathered dusty-grey roofs
WEST_SHED_SPECS: tuple[tuple[float, float, float, float, str, str], ...] = (
    (-57.5, 1.5, 16.5, 4.8, "powerhouse", "#C4BEB4"),
    (-33.0, -11.5, 8.0, 4.6, "shed", "#B8B2A7"),
    (-13.5, 7.0, 10.5, 5.0, "shed", "#C0BAB0"),
    (-11.5, 22.8, 4.0, 2.6, "pavilion", "#B6694C"),
    (8.5, 2.0, 19.5, 5.6, "shed", "#BDB7AC"),
    (33.0, 1.5, 19.5, 5.8, "shed", "#B5AFA4"),
    (52.5, 2.5, 19.0, 6.6, "sae", "#C2BCB2"),
)

# Power House 1 fenced switchyard court in West-zone local coordinates
_PH_YARD_LX = -64.8
_PH_YARD_LY = -5.5
_PH_YARD_HX = 3.2
_PH_YARD_HY = 7.2

# Per-bay specs inside way/380926300 (Lathe & Mechanical Workshops)
EAST_SHED_SPECS: tuple[tuple[float, float, float, float, str, str], ...] = (
    (0.0, 30.5, 15.5, 5.6, "shed", "#BAB4A9"),
    (0.5, 11.0, 17.0, 5.8, "shed", "#C0BAB0"),
    (0.5, -10.5, 17.0, 5.8, "shed", "#B5AFA4"),
    (-2.0, -31.5, 14.5, 5.2, "shed", "#BDB7AC"),
)


def _zone_params(
    is_west: bool,
) -> tuple[float, float, float, float, tuple[tuple[float, float, float, float, str, str], ...]]:
    if is_west:
        return (
            WORKSHOPS_WEST_CX,
            WORKSHOPS_WEST_CY,
            WORKSHOPS_WEST_ROT,
            WORKSHOPS_WEST_ROT + 0.5 * math.pi,
            WEST_SHED_SPECS,
        )
    return (
        WORKSHOPS_EAST_CX,
        WORKSHOPS_EAST_CY,
        WORKSHOPS_EAST_ROT,
        WORKSHOPS_EAST_ROT,
        EAST_SHED_SPECS,
    )


def get_workshop_shed_footprints(
    is_west: bool,
    pad_m: float = 0.8,
) -> list[list[tuple[float, float]]]:
    """Return CCW 2D world-space footprints for each individual shed & switchyard (for tree/road clearance)."""
    zcx, zcy, zrot, shed_rot, specs = _zone_params(is_west)
    footprints: list[list[tuple[float, float]]] = []
    for lx, ly, half_len, half_wid, kind, _ in specs:
        sx, sy = local_to_world_2d(zcx, zcy, lx, ly, zrot)
        this_rot = zrot if kind == "pavilion" else shed_rot
        hx = half_len + pad_m
        hy = half_wid + pad_m
        corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        footprints.append([local_to_world_2d(sx, sy, px, py, this_rot) for px, py in corners])
    if is_west:
        yx, yy = local_to_world_2d(zcx, zcy, _PH_YARD_LX, _PH_YARD_LY, zrot)
        yhx, yhy = _PH_YARD_HX + pad_m, _PH_YARD_HY + pad_m
        corners = [(-yhx, -yhy), (yhx, -yhy), (yhx, yhy), (-yhx, yhy)]
        footprints.append([local_to_world_2d(yx, yy, px, py, zrot) for px, py in corners])
    return footprints


def _append_powerhouse_switchyard(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build the open fenced Power House 1 transformer yard along Amrita Univ Main Rd."""
    sx, sy = local_to_world_2d(WORKSHOPS_WEST_CX, WORKSHOPS_WEST_CY, _PH_YARD_LX, _PH_YARD_LY, WORKSHOPS_WEST_ROT)
    rot = WORKSHOPS_WEST_ROT
    hx, hy = _PH_YARD_HX, _PH_YARD_HY

    c_pad = srgb_hex_to_linear_rgba("#8B9096")
    c_curb = srgb_hex_to_linear_rgba("#9A5942")
    c_tx = srgb_hex_to_linear_rgba("#5A656B")
    c_tx_top = srgb_hex_to_linear_rgba("#768188")
    c_fence = srgb_hex_to_linear_rgba("#4E6B58")
    c_post = srgb_hex_to_linear_rgba("#6E777E")

    corners = [
        local_to_world_2d(sx, sy, px, py, rot)
        for px, py in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
    ]
    zs = [terrain.sample(wx, wy) for wx, wy in corners]
    z_bot = min(zs) - 1.5
    z_top = max(zs) + 0.16

    # Grounded switchyard pad + rust-brick roadside curb
    add_box_vc(bm, col_layer, sx, sy, z_bot, z_top, hx, hy, c_curb, c_pad, rot_rad=rot, offset_xyz=offset_xyz)

    # Two low-poly transformer cabinets
    for ly_off in (-3.2, 2.8):
        tx, ty = local_to_world_2d(sx, sy, 0.2, ly_off, rot)
        add_box_vc(
            bm, col_layer, tx, ty, z_top, z_top + 1.95, 1.3, 1.6, c_tx, c_tx_top,
            rot_rad=rot, offset_xyz=offset_xyz,
        )

    # Perimeter green chain-link fence rails (west/south/north) & corner posts
    fence_h = 2.05
    add_box_vc(bm, col_layer, *local_to_world_2d(sx, sy, -hx + 0.12, 0.0, rot), z_top, z_top + fence_h, 0.06, hy, c_fence, c_post, rot_rad=rot, offset_xyz=offset_xyz)
    for sy_sign in (-1.0, 1.0):
        add_box_vc(bm, col_layer, *local_to_world_2d(sx, sy, 0.0, sy_sign * (hy - 0.12), rot), z_top, z_top + fence_h, hx, 0.06, c_fence, c_post, rot_rad=rot, offset_xyz=offset_xyz)
    for px_c, py_c in ((-hx + 0.12, -hy + 0.12), (-hx + 0.12, hy - 0.12), (hx - 0.12, -hy + 0.12), (hx - 0.12, hy - 0.12)):
        add_box_vc(bm, col_layer, *local_to_world_2d(sx, sy, px_c, py_c, rot), z_top, z_top + fence_h + 0.2, 0.11, 0.11, c_post, c_post, rot_rad=rot, offset_xyz=offset_xyz)

    return [(wx, wy, z_bot) for wx, wy in corners] + [(wx, wy, z_top + fence_h) for wx, wy in corners]


def append_workshop_shed(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    sx: float,
    sy: float,
    half_len: float,
    half_wid: float,
    shed_rot: float,
    offset_xyz: tuple[float, float, float],
    seed_idx: int = 0,
    kind: str = "shed",
    roof_hex: str = "#BEB8AE",
) -> list[tuple[float, float, float]]:
    """Append a single 1-floor Ettimadai workshop shed, utility pavilion, or SAE hangar bay."""
    c_plinth = srgb_hex_to_linear_rgba("#9B8678")
    c_wall = srgb_hex_to_linear_rgba("#EFE8DC")
    c_roof = srgb_hex_to_linear_rgba(roof_hex)
    c_soffit = srgb_hex_to_linear_rgba("#7C8084")
    c_ridge = srgb_hex_to_linear_rgba("#D6D1C8")
    c_skylight = srgb_hex_to_linear_rgba("#9AA3A8")
    c_shutter = srgb_hex_to_linear_rgba("#4E565E")
    c_apron = srgb_hex_to_linear_rgba("#B5B0A6")

    corners_local = [
        (-half_len, -half_wid),
        (half_len, -half_wid),
        (half_len, half_wid),
        (-half_len, half_wid),
    ]
    corners_world = [local_to_world_2d(sx, sy, px, py, shed_rot) for px, py in corners_local]
    zs = [terrain.sample(wx, wy) for wx, wy in corners_world]
    z_center = terrain.sample(sx, sy)

    z_bottom = min(zs) - 2.2
    z_base = max(z_center, max(zs) - 0.35)
    is_pavilion = kind == "pavilion"
    wall_h = 2.95 if is_pavilion else (4.15 if kind == "sae" else 3.80)
    peak_rise = 1.15 if is_pavilion else 1.75
    z_plinth = z_base + 0.36
    z_eave = z_base + wall_h
    z_peak = z_eave + peak_rise

    # 1. Grounded plinth + 1-floor cream stucco body
    add_box_vc(
        bm, col_layer, sx, sy, z_bottom, z_plinth,
        half_len + 0.12, half_wid + 0.12, c_plinth, c_plinth,
        rot_rad=shed_rot, offset_xyz=offset_xyz,
    )
    add_box_vc(
        bm, col_layer, sx, sy, z_plinth, z_eave,
        half_len, half_wid, c_wall, c_wall,
        rot_rad=shed_rot, offset_xyz=offset_xyz,
    )

    # 2. Pitched gable or hipped terracotta pavilion roof
    overhang = 0.45 if is_pavilion else 0.55
    if is_pavilion:
        add_hipped_roof_vc(
            bm, col_layer, sx, sy, z_eave, z_peak,
            half_len + overhang, half_wid + overhang, c_roof,
            rot_rad=shed_rot, soffit_rgba=c_soffit, offset_xyz=offset_xyz,
        )
    else:
        add_gabled_roof_vc(
            bm, col_layer, sx, sy, z_eave, z_peak,
            half_len + overhang, half_wid + overhang, c_roof, c_wall,
            rot_rad=shed_rot, ridge_along_x=True, soffit_rgba=c_soffit, offset_xyz=offset_xyz,
        )

        # 3. Slim continuous ridge cap + subtle flush skylight bands along roof slopes (no chunky black cubes)
        ox, oy, oz = offset_xyz
        add_box_vc(
            bm, col_layer, sx, sy, z_peak - 0.06, z_peak + 0.18,
            half_len + overhang - 0.25, 0.20, c_ridge, c_ridge,
            rot_rad=shed_rot, offset_xyz=offset_xyz,
        )
        slope_w = half_wid + overhang
        u_a, u_b = 0.28 * slope_w, 0.58 * slope_w
        za = z_peak - (z_peak - z_eave) * (u_a / slope_w) + 0.045
        zb = z_peak - (z_peak - z_eave) * (u_b / slope_w) + 0.045
        sky_hx = max(3.0, half_len - 1.8)
        for sign in (-1.0, 1.0):
            p0 = local_to_world_2d(sx, sy, -sky_hx, sign * u_a, shed_rot)
            p1 = local_to_world_2d(sx, sy, sky_hx, sign * u_a, shed_rot)
            p2 = local_to_world_2d(sx, sy, sky_hx, sign * u_b, shed_rot)
            p3 = local_to_world_2d(sx, sy, -sky_hx, sign * u_b, shed_rot)
            verts = [
                bm.verts.new((p0[0] - ox, p0[1] - oy, za - oz)),
                bm.verts.new((p1[0] - ox, p1[1] - oy, za - oz)),
                bm.verts.new((p2[0] - ox, p2[1] - oy, zb - oz)),
                bm.verts.new((p3[0] - ox, p3[1] - oy, zb - oz)),
            ]
            if sign < 0:
                verts.reverse()
            add_quad_vc(bm, col_layer, verts[0], verts[1], verts[2], verts[3], c_skylight)

    # 4. Clerestory industrial glass bays along both long walls
    bay_count = 2 if is_pavilion else (3 if half_len < 12.0 else 5)
    bay_span = max(3.5, 2.0 * half_len - 5.5)
    for side_idx, (facing_south, local_y) in enumerate(((True, -(half_wid + 0.06)), (False, +(half_wid + 0.06)))):
        for bi in range(bay_count):
            bx_loc = 0.0 if bay_count == 1 else (-0.5 * bay_span + (bay_span * bi) / (bay_count - 1))
            bx, by = local_to_world_2d(sx, sy, bx_loc, 0.0, shed_rot)
            target_bm = win_lit_bm if ((seed_idx * 17 + side_idx * 7 + bi * 13) % 10) < 5 else win_dark_bm
            add_glass_panel(
                target_bm, bx, by, z_base + (1.75 if is_pavilion else 2.05),
                z_base + (2.50 if is_pavilion else 3.10),
                1.4 if is_pavilion else 1.85, local_y, rot_rad=shed_rot, facing_south=facing_south,
            )

    # 5. Industrial roll-up shutter doors at gable ends (omit on small washroom pavilion)
    if not is_pavilion:
        for end_sign in (-1.0, 1.0):
            # 4 cm proud of the plinth face below, so the two never share a plane
            gx, gy = local_to_world_2d(sx, sy, end_sign * (half_len + 0.08), 0.0, shed_rot)
            add_box_vc(
                bm, col_layer, gx, gy, z_base, z_base + 2.85,
                0.08, 1.85, c_shutter, c_shutter,
                rot_rad=shed_rot, offset_xyz=offset_xyz,
            )

    # 6. Concrete front apron pad on the Amrita Racing / SAE Shed bay facing Hall Rd
    if kind == "sae":
        ap_x, ap_y = local_to_world_2d(sx, sy, -(half_len + 2.4), 0.0, shed_rot)
        ap_z = terrain.sample(ap_x, ap_y)
        add_box_vc(
            bm, col_layer, ap_x, ap_y, ap_z - 0.4, ap_z + 0.14,
            2.4, half_wid + 0.4, c_plinth, c_apron,
            rot_rad=shed_rot, offset_xyz=offset_xyz,
        )

    world_verts: list[tuple[float, float, float]] = []
    for wx, wy in corners_world:
        world_verts.append((wx, wy, z_bottom))
        world_verts.append((wx, wy, z_peak))
    return world_verts


def append_workshop_shed_compound(
    is_west: bool,
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build all differentiated 1-floor sheds in the West (Power House / Foundry / SAE) or East (Lathe) compound."""
    zcx, zcy, zrot, shed_rot, specs = _zone_params(is_west)
    world_verts: list[tuple[float, float, float]] = []
    for idx, (lx, ly, half_len, half_wid, kind, roof_hex) in enumerate(specs):
        sx, sy = local_to_world_2d(zcx, zcy, lx, ly, zrot)
        this_rot = zrot if kind == "pavilion" else shed_rot
        world_verts.extend(
            append_workshop_shed(
                bm=bm,
                col_layer=col_layer,
                win_lit_bm=win_lit_bm,
                win_dark_bm=win_dark_bm,
                terrain=terrain,
                sx=sx,
                sy=sy,
                half_len=half_len,
                half_wid=half_wid,
                shed_rot=this_rot,
                offset_xyz=offset_xyz,
                seed_idx=(10 if is_west else 30) + idx,
                kind=kind,
                roof_hex=roof_hex,
            )
        )
    if is_west:
        world_verts.extend(_append_powerhouse_switchyard(bm, col_layer, terrain, offset_xyz))
    return world_verts
