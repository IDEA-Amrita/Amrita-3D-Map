"""North Residential Quarters, Adithi perimeter walls/utility sheds, NW foothill hall, and AB-3 front props.

Strictly covers structures inside the highlighted North-West campus precinct polygon:
  - 6 residential duplexes/villas + carport annex in the North Quarters (way/385666026..036)
  - 3 small utility/guard structures replacing coarse generic boxes (overture/0f2011a5-761,
    overture/329a4fcf-9ef, overture/967c7faf-d82)
  - 1 narrow utility shed east of Adithi (overture/01738cea-bb8)
  - Missing dark-green-roofed NW foothill hall (~(-391.5, 617.5))
  - Minor AB-3 perimeter sheds/tank pads (overture/dc9ea57a-2db, overture/f1e06e5f-d91,
    sunken tank pad south of AB-3, pale-teal shed NE of AB-3)
  - Adithi Bhavanam N/E/S/W compound retaining walls with piers and gate openings
  - AB-3 East front details visible in ab3_maps_2026_distance.jpg: seated Gautama Buddha statue,
    blue campus signboard, and low roadside hedges (zero duplication with ab3_hero.py).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .ab3_hero import AB3_EAST_CX, AB3_EAST_CY, AB3_EAST_ROT
from .geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    add_quad_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# IDs whose coarse default extruded boxes are replaced by detailed geometry in this module.
REPLACED_NW_IDS: tuple[str, ...] = (
    "way/385666026",
    "way/385666027",
    "way/385666032",
    "way/385666033",
    "way/385666034",
    "way/385666035",
    "way/385666036",
    "overture/0f2011a5-761",
    "overture/329a4fcf-9ef",
    "overture/967c7faf-d82",
)

# North Quarters exact measured OBBs: (id, cx, cy, length_x, depth_y, rot_deg, kind, roof_hex)
NORTH_HOUSES: tuple[tuple[str, float, float, float, float, float, str, str], ...] = (
    ("way/385666026", -243.87, 617.47, 28.30, 15.41, 5.94, "duplex", "#945C46"),
    ("way/385666032", -241.03, 588.70, 28.57, 15.95, 7.11, "duplex", "#8E5742"),
    ("way/385666027", -197.32, 620.39, 21.18, 14.17, 5.00, "villa", "#9B614A"),
    ("way/385666033", -169.23, 623.31, 20.02, 14.17, 5.04, "villa", "#945D47"),
    ("way/385666034", -138.66, 625.71, 19.48, 13.73, 6.93, "villa", "#9D624B"),
    ("way/385666035", -136.67, 601.30, 20.15, 15.34, 6.72, "villa", "#8B5541"),
)

# Minor sheds & annexes: (cx, cy, lx, ly, rot_deg, height_m, roof_hex, style)
NW_SHEDS: tuple[tuple[float, float, float, float, float, float, str, str], ...] = (
    # Villa 4 east carport / service annex
    (-120.24, 602.19, 5.94, 21.27, 4.90, 3.1, "#8F877C", "carport"),
    # Pale-blue sheet-roofed shed between SW duplex and Villa 1
    (-215.76, 599.10, 5.97, 10.43, 3.85, 2.9, "#6B89A8", "gable_y"),
    # NE road corner guard / substation cottage (cleanly clear of East road curb & north laterite track)
    (-109.50, 565.50, 8.60, 7.60, 5.95, 3.2, "#9C715E", "hipped"),
    # Adithi SE utility / pump block
    (-123.55, 487.57, 12.53, 6.45, -9.85, 3.5, "#C8C3B8", "utility_flat"),
    # Narrow shed oriented N-S neatly outside Adithi East compound wall & clear of road
    (-104.80, 515.50, 2.95, 11.20, 2.00, 2.7, "#5C8375", "gable_y"),
    # Missing dark-green-roofed upper-NW foothill hall
    (-391.50, 617.50, 27.00, 14.50, 0.0, 4.8, "#3B6850", "hall_green"),
    # Long green/slate shed SE of AB-3 (overture/dc9ea57a-2db)
    (-260.09, 356.02, 13.92, 3.30, 1.04, 2.7, "#667F76", "gable_x"),
    # Small pump kiosk adjacent to the SE AB-3 shed (visible in pool_ab3_sat.jpg)
    (-250.40, 357.00, 3.10, 3.00, 1.0, 2.5, "#CBC7BE", "flat"),
    # Small SW pump hut south-west of AB-3 (overture/f1e06e5f-d91)
    (-312.89, 352.49, 4.36, 4.99, 2.18, 2.6, "#B9B3A8", "utility_flat"),
    # Pale-teal/mint sheet-roofed shed NE of AB-3 (shifted clear of AB-3 road curb)
    (-284.00, 449.50, 13.00, 7.40, 4.0, 3.1, "#79A598", "gable_x"),
)

# Adithi Bhavanam perimeter retaining wall segments (keeps clear of building & adjacent roads).
ADITHI_WALL_RUNS: tuple[list[tuple[float, float]], ...] = (
    # West -> North -> NE corner (stops north-west of East road)
    [(-252.0, 468.5), (-252.0, 550.0), (-142.0, 559.5), (-113.0, 557.0), (-110.5, 529.0)],
    # East wall south of East gate -> bends SW past Adithi SE utility block -> stops at footpath gate
    [(-112.0, 520.5), (-113.5, 504.0), (-115.5, 478.0), (-123.5, 475.6)],
    # South wall between Pool footpath gate (-129..-123.5) and central walkway gap (-184.5..-176)
    [(-129.0, 473.9), (-132.0, 473.0), (-176.0, 470.0)],
    # South wall West half (leaves central walkway gap -184.5..-176)
    [(-184.5, 469.2), (-252.0, 468.5)],
)

# Gate pillars at East road entry, SE Pool footpath gate, & South central walkway gap
ADITHI_GATE_PILLARS: tuple[tuple[float, float], ...] = (
    (-110.5, 529.0),
    (-112.0, 520.5),
    (-123.5, 475.6),
    (-129.0, 473.9),
    (-176.0, 470.0),
    (-184.5, 469.2),
)


def _sample_min_max(terrain: Any, cx: float, cy: float, hx: float, hy: float, rot: float) -> tuple[float, float]:
    zs = [
        terrain.sample(*local_to_world_2d(cx, cy, lx, ly, rot))
        for lx in (-hx, 0.0, hx)
        for ly in (-hy, 0.0, hy)
    ]
    return min(zs), max(zs)


def _build_house(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    cx: float,
    cy: float,
    lx: float,
    ly: float,
    rot_deg: float,
    kind: str,
    roof_hex: str,
) -> list[tuple[float, float]]:
    rot = math.radians(rot_deg)
    hx, hy = lx * 0.5, ly * 0.5
    z_min, z_max = _sample_min_max(terrain, cx, cy, hx, hy, rot)
    z_bot = z_min - 2.2
    z_plinth = z_max + 0.35
    wall_h = 6.0 if kind == "duplex" else 5.8
    z_eave = z_plinth + wall_h
    z_peak = z_eave + (2.55 if kind == "duplex" else 2.45)

    c_wall = srgb_hex_to_linear_rgba("#F1EADF")
    c_trim = srgb_hex_to_linear_rgba("#FAF7F1")
    c_plinth = srgb_hex_to_linear_rgba("#ABA092")
    c_roof = srgb_hex_to_linear_rgba(roof_hex)
    c_soffit = srgb_hex_to_linear_rgba("#DDD5C8")
    c_win = srgb_hex_to_linear_rgba("#2B343E")
    c_door = srgb_hex_to_linear_rgba("#6E432C")
    c_tank = srgb_hex_to_linear_rgba("#304968")

    # Plinth + main stucco volume
    add_box_vc(bm, col, cx, cy, z_bot, z_plinth, hx + 0.25, hy + 0.25, c_plinth, c_plinth, rot_rad=rot)
    add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_trim, rot_rad=rot)

    # Mid-floor stringcourse band & crisp eave fascia
    add_box_vc(bm, col, cx, cy, z_plinth + 2.9, z_plinth + 3.12, hx + 0.14, hy + 0.14, c_trim, c_trim, rot_rad=rot)
    add_box_vc(bm, col, cx, cy, z_eave - 0.18, z_eave + 0.08, hx + 0.28, hy + 0.28, c_trim, c_trim, rot_rad=rot)

    # Hipped Mangalore-tile roof with overhanging eaves
    add_hipped_roof_vc(
        bm, col, cx, cy, z_eave + 0.04, z_peak, hx + 0.85, hy + 0.85,
        c_roof, rot_rad=rot, soffit_rgba=c_soffit,
    )

    # Twin-bay party-wall crest & porches for duplexes, single front porch for villas
    porch_xs = (-hx * 0.45, hx * 0.45) if kind == "duplex" else (0.0,)
    if kind == "duplex":
        # Clean flush cream party-wall pilaster on front/back facades + subtle ridge cap (no protruding fin)
        for sgn_f in (-1.0, 1.0):
            fx, fy = local_to_world_2d(cx, cy, 0.0, sgn_f * (hy + 0.05), rot)
            add_box_vc(bm, col, fx, fy, z_plinth, z_eave + 0.05, 0.24, 0.14, c_trim, c_trim, rot_rad=rot)
        add_box_vc(bm, col, cx, cy, z_peak - 0.06, z_peak + 0.14, 0.28, 0.65, c_trim, c_trim, rot_rad=rot)

    for px in porch_xs:
        pwx, pwy = local_to_world_2d(cx, cy, px, -hy - 0.9, rot)
        add_box_vc(bm, col, pwx, pwy, z_bot, z_plinth - 0.05, 1.9, 1.05, c_plinth, c_trim, rot_rad=rot)
        add_box_vc(bm, col, pwx, pwy, z_plinth + 2.6, z_plinth + 2.92, 2.05, 1.15, c_trim, c_roof, rot_rad=rot)
        dwx, dwy = local_to_world_2d(cx, cy, px, -hy - 0.04, rot)
        add_box_vc(bm, col, dwx, dwy, z_plinth + 0.05, z_plinth + 2.15, 0.65, 0.06, c_door, c_door, rot_rad=rot)
        for side_p in (-1.65, 1.65):
            cxp, cyp = local_to_world_2d(cx, cy, px + side_p, -hy - 1.7, rot)
            add_box_vc(bm, col, cxp, cyp, z_plinth - 0.05, z_plinth + 2.62, 0.16, 0.16, c_trim, c_trim, rot_rad=rot)

    # Recessed dark window bays on South & North facades (two storeys)
    n_cols = 4 if kind == "duplex" else 3
    span = lx - 4.2
    xs = [-span * 0.5 + span * i / max(1, n_cols - 1) for i in range(n_cols)]
    for fl_z in (z_plinth + 1.05, z_plinth + 3.85):
        for wx_l in xs:
            for sgn in (-1.0, 1.0):
                # Skip ground-floor center directly behind porch door
                if fl_z < z_plinth + 2.0 and sgn < 0 and any(abs(wx_l - px) < 1.3 for px in porch_xs):
                    continue
                wwx, wwy = local_to_world_2d(cx, cy, wx_l, sgn * (hy + 0.04), rot)
                add_box_vc(bm, col, wwx, wwy, fl_z, fl_z + 1.25, 0.92, 0.06, c_win, c_win, rot_rad=rot)
                # Subtle white sunshade chajja above each window
                swx, swy = local_to_world_2d(cx, cy, wx_l, sgn * (hy + 0.22), rot)
                add_box_vc(bm, col, swx, swy, fl_z + 1.25, fl_z + 1.38, 1.08, 0.22, c_trim, c_trim, rot_rad=rot)

    # End-wall windows (East & West)
    for sgn in (-1.0, 1.0):
        for fl_z in (z_plinth + 1.15, z_plinth + 3.95):
            wwx, wwy = local_to_world_2d(cx, cy, sgn * (hx + 0.04), 0.0, rot)
            add_box_vc(bm, col, wwx, wwy, fl_z, fl_z + 1.2, 0.06, 1.25, c_win, c_win, rot_rad=rot)

    # Small rooftop white stair-head / water-tank turret visible in satellite views
    tx, ty = local_to_world_2d(cx, cy, -hx * 0.25 if kind == "villa" else 0.0, hy * 0.15, rot)
    add_box_vc(bm, col, tx, ty, z_eave + 1.1, z_peak + 0.85, 1.45, 1.45, c_trim, c_trim, rot_rad=rot)
    add_cylinder_vc(bm, col, tx + 0.4, ty, z_peak + 0.85, z_peak + 1.55, 0.48, 0.48, 6, c_tank, c_tank)

    return [local_to_world_2d(cx, cy, lx_, ly_, rot) for lx_, ly_ in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def _build_shed(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    cx: float,
    cy: float,
    lx: float,
    ly: float,
    rot_deg: float,
    height_m: float,
    roof_hex: str,
    style: str,
) -> list[tuple[float, float]]:
    rot = math.radians(rot_deg)
    hx, hy = lx * 0.5, ly * 0.5
    z_min, z_max = _sample_min_max(terrain, cx, cy, hx, hy, rot)
    z_bot = z_min - 2.0
    z_plinth = z_max + 0.2
    z_eave = z_plinth + height_m

    c_wall = srgb_hex_to_linear_rgba("#EAE4D8" if style != "hall_green" else "#E2DDD2")
    c_trim = srgb_hex_to_linear_rgba("#F4F1EA")
    c_plinth = srgb_hex_to_linear_rgba("#9F9689")
    c_roof = srgb_hex_to_linear_rgba(roof_hex)
    c_dark = srgb_hex_to_linear_rgba("#2B3238")
    c_tank = srgb_hex_to_linear_rgba("#2C4866")

    add_box_vc(bm, col, cx, cy, z_bot, z_plinth, hx + 0.18, hy + 0.18, c_plinth, c_plinth, rot_rad=rot)

    if style == "carport":
        # Open-feel dark recessed bays framed by cream masonry piers + low-sloped warm-grey roof
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave - 0.15, hx - 0.25, hy - 0.25, c_dark, c_roof, rot_rad=rot)
        for py_l in (-hy + 0.35, -hy * 0.35, hy * 0.35, hy - 0.35):
            for px_l in (-hx + 0.25, hx - 0.25):
                px, py = local_to_world_2d(cx, cy, px_l, py_l, rot)
                add_box_vc(bm, col, px, py, z_plinth, z_eave, 0.26, 0.28, c_wall, c_trim, rot_rad=rot)
        add_box_vc(bm, col, cx, cy, z_eave - 0.12, z_eave + 0.25, hx + 0.45, hy + 0.45, c_trim, c_roof, rot_rad=rot)
    elif style == "hall_green":
        # Missing upper-NW foothill building: tall cream masonry hall + dark green corrugated gable roof
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_trim, rot_rad=rot)
        add_gabled_roof_vc(
            bm, col, cx, cy, z_eave - 0.05, z_eave + 2.1, hx + 0.75, hy + 0.75,
            c_roof, c_wall, rot_rad=rot, ridge_along_x=True, soffit_rgba=c_trim,
        )
        # Cleanly spaced clerestory / bay windows along south & north walls (clear of front doorway)
        for sgn in (-1.0, 1.0):
            for wx_l in (-9.6, -4.8, 4.8, 9.6):
                wx, wy = local_to_world_2d(cx, cy, wx_l, sgn * (hy + 0.05), rot)
                add_box_vc(bm, col, wx, wy, z_plinth + 2.15, z_plinth + 3.35, 1.25, 0.06, c_dark, c_dark, rot_rad=rot)
        dx, dy = local_to_world_2d(cx, cy, 0.0, -hy - 0.05, rot)
        add_box_vc(bm, col, dx, dy, z_plinth + 0.05, z_plinth + 2.55, 1.75, 0.08, c_dark, c_dark, rot_rad=rot)
    elif style == "hipped":
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_trim, rot_rad=rot)
        add_hipped_roof_vc(
            bm, col, cx, cy, z_eave, z_eave + 1.55, hx + 0.55, hy + 0.55,
            c_roof, rot_rad=rot, soffit_rgba=c_trim,
        )
        dx, dy = local_to_world_2d(cx, cy, 0.0, hy + 0.05, rot)
        add_box_vc(bm, col, dx, dy, z_plinth + 0.05, z_plinth + 2.1, 0.9, 0.06, c_dark, c_dark, rot_rad=rot)
    elif style in ("gable_x", "gable_y"):
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_trim, rot_rad=rot)
        add_gabled_roof_vc(
            bm, col, cx, cy, z_eave - 0.04, z_eave + 1.15, hx + 0.45, hy + 0.45,
            c_roof, c_wall, rot_rad=rot, ridge_along_x=(style == "gable_x"), soffit_rgba=c_trim,
        )
        dx, dy = local_to_world_2d(cx, cy, hx + 0.04, 0.0, rot)
        add_box_vc(bm, col, dx, dy, z_plinth + 0.05, z_plinth + 2.0, 0.06, 0.75, c_dark, c_dark, rot_rad=rot)
    elif style == "utility_flat":
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_roof, rot_rad=rot)
        add_box_vc(bm, col, cx, cy, z_eave, z_eave + 0.35, hx + 0.12, hy + 0.12, c_trim, c_roof, rot_rad=rot)
        # Louver vents + roof water tank
        for sgn in (-1.0, 1.0):
            vx, vy = local_to_world_2d(cx, cy, 0.0, sgn * (hy + 0.05), rot)
            add_box_vc(bm, col, vx, vy, z_plinth + 1.3, z_plinth + 2.4, min(1.8, hx * 0.55), 0.06, c_dark, c_dark, rot_rad=rot)
        tx, ty = local_to_world_2d(cx, cy, -hx * 0.4, 0.0, rot)
        add_cylinder_vc(bm, col, tx, ty, z_eave + 0.3, z_eave + 1.35, 0.55, 0.55, 6, c_tank, c_tank)
    else:
        add_box_vc(bm, col, cx, cy, z_plinth, z_eave, hx, hy, c_wall, c_roof, rot_rad=rot)
        add_box_vc(bm, col, cx, cy, z_eave, z_eave + 0.2, hx + 0.18, hy + 0.18, c_trim, c_roof, rot_rad=rot)

    return [local_to_world_2d(cx, cy, lx_, ly_, rot) for lx_, ly_ in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def _build_ab3_sunken_tank_pad(bm: bmesh.types.BMesh, col: Any, terrain: Any) -> list[tuple[float, float]]:
    """Small rimmed grey concrete water/sump pad south of AB-3 visible in pool_ab3_sat.jpg."""
    cx, cy = -286.0, 353.0
    hx, hy = 5.6, 4.6
    z_min, z_max = _sample_min_max(terrain, cx, cy, hx, hy, 0.0)
    c_rim = srgb_hex_to_linear_rgba("#A29D94")
    c_top = srgb_hex_to_linear_rgba("#C2BDB4")
    c_inner = srgb_hex_to_linear_rgba("#38434A")
    add_box_vc(bm, col, cx, cy, z_min - 1.2, z_max + 0.25, hx, hy, c_rim, c_inner)
    t = 0.55
    for wx, wy, whx, why in (
        (cx, cy - hy + t * 0.5, hx, t * 0.5),
        (cx, cy + hy - t * 0.5, hx, t * 0.5),
        (cx - hx + t * 0.5, cy, t * 0.5, hy),
        (cx + hx - t * 0.5, cy, t * 0.5, hy),
    ):
        add_box_vc(bm, col, wx, wy, z_max + 0.22, z_max + 0.92, whx, why, c_rim, c_top)
    return [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)]


def _build_wall_run(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    pts: list[tuple[float, float]],
    height_m: float = 1.65,
    half_t: float = 0.22,
) -> None:
    c_wall = srgb_hex_to_linear_rgba("#DDD5C6")
    c_coping = srgb_hex_to_linear_rgba("#A89E8E")
    c_pier = srgb_hex_to_linear_rgba("#C9BFA9")
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dist = math.hypot(bx - ax, by - ay)
        segs = max(1, int(math.ceil(dist / 10.0)))
        ang = math.atan2(by - ay, bx - ax)
        for k in range(segs):
            t0, t1 = k / segs, (k + 1) / segs
            p0 = (ax + (bx - ax) * t0, ay + (by - ay) * t0)
            p1 = (ax + (bx - ax) * t1, ay + (by - ay) * t1)
            mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            seg_h = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 0.5 + 0.08
            z0 = min(terrain.sample(*p0), terrain.sample(*p1)) - 1.0
            z1 = max(terrain.sample(*p0), terrain.sample(*p1)) + height_m
            add_box_vc(bm, col, mx, my, z0, z1, seg_h, half_t, c_wall, c_coping, rot_rad=ang)
            add_box_vc(bm, col, mx, my, z1, z1 + 0.14, seg_h + 0.04, half_t + 0.07, c_coping, c_coping, rot_rad=ang)
            if k > 0:
                zp = terrain.sample(*p0)
                add_box_vc(bm, col, p0[0], p0[1], zp - 1.0, zp + height_m + 0.28, 0.34, 0.34, c_pier, c_coping, rot_rad=ang)


def _build_ab3_east_props(bm: bmesh.types.BMesh, col: Any, terrain: Any) -> None:
    """Seated Gautama Buddha statue, blue signboard, and low hedges from ab3_maps_2026_distance.jpg."""
    rot = AB3_EAST_ROT
    c_stone = srgb_hex_to_linear_rgba("#C8C5BE")
    c_plinth = srgb_hex_to_linear_rgba("#525458")
    c_sign_blue = srgb_hex_to_linear_rgba("#1F5FA8")
    c_sign_white = srgb_hex_to_linear_rgba("#F2F4F7")
    c_post = srgb_hex_to_linear_rgba("#383E46")
    c_hedge = srgb_hex_to_linear_rgba(HERO_PALETTE["ab3_hedge_green"])

    # 1. Seated Gautama Buddha statue on the south-east lawn edge (clear cross-legged silhouette + back halo stele)
    bx, by = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, -22.2, -7.2, rot)
    bz = terrain.sample(bx, by)
    c_halo = srgb_hex_to_linear_rgba("#D8CEB8")
    add_box_vc(bm, col, bx, by, bz - 0.5, bz + 0.48, 0.96, 0.96, c_plinth, c_stone, rot_rad=rot)
    # Lotus cushion + wide folded lap/knees
    add_cylinder_vc(bm, col, bx, by, bz + 0.48, bz + 0.72, 0.78, 0.72, 8, c_stone, c_stone)
    add_box_vc(bm, col, bx, by, bz + 0.72, bz + 1.02, 0.64, 0.44, c_stone, c_stone, rot_rad=rot)
    # Tapered torso + broad shoulders + round head + ushnisha
    add_box_vc(bm, col, bx, by, bz + 1.02, bz + 1.56, 0.34, 0.22, c_stone, c_stone, rot_rad=rot)
    add_box_vc(bm, col, bx, by, bz + 1.44, bz + 1.66, 0.44, 0.20, c_stone, c_stone, rot_rad=rot)
    add_cylinder_vc(bm, col, bx, by, bz + 1.70, bz + 2.04, 0.19, 0.18, 10, c_stone, c_stone)
    add_cylinder_vc(bm, col, bx, by, bz + 2.02, bz + 2.18, 0.10, 0.04, 8, c_stone, c_stone)
    # Subtle stone prabhamandala / back stele behind the seated figure (faces East)
    hx_s, hy_s = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, -22.2, -6.82, rot)
    add_box_vc(bm, col, hx_s, hy_s, bz + 0.74, bz + 2.12, 0.48, 0.06, c_halo, c_halo, rot_rad=rot)
    add_box_vc(bm, col, hx_s, hy_s, bz + 2.12, bz + 2.34, 0.32, 0.06, c_halo, c_halo, rot_rad=rot)

    # 2. Blue campus signboard beside AB-3 front garden island
    sx, sy = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, -10.5, -7.3, rot)
    sz = terrain.sample(sx, sy)
    for dx in (-0.82, 0.82):
        px, py = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, -10.5 + dx, -7.3, rot)
        add_box_vc(bm, col, px, py, sz - 0.4, sz + 2.35, 0.07, 0.07, c_post, c_post, rot_rad=rot)
    add_box_vc(bm, col, sx, sy, sz + 0.95, sz + 2.28, 0.96, 0.08, c_sign_blue, c_sign_blue, rot_rad=rot)
    hx_face, hy_face = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, -10.5, -7.39, rot)
    add_box_vc(bm, col, hx_face, hy_face, sz + 1.95, sz + 2.20, 0.82, 0.02, c_sign_white, c_sign_white, rot_rad=rot)

    # 3. Low trimmed hedges running in front of Buddha statue & signboard (clear of porches & trees)
    for lx0, lx1, ly_h in ((-24.2, -12.0, -8.45), (6.5, 11.8, -8.2)):
        mid = (lx0 + lx1) * 0.5
        hx_h = (lx1 - lx0) * 0.5
        hxw, hyw = local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, mid, ly_h, rot)
        hz = terrain.sample(hxw, hyw)
        add_box_vc(bm, col, hxw, hyw, hz - 0.25, hz + 0.62, hx_h, 0.34, c_hedge, c_hedge, rot_rad=rot)


def build_nw_structures(bm: bmesh.types.BMesh, col: Any, terrain: Any) -> list[list[tuple[float, float]]]:
    """Emit all North Quarters, foothill, Adithi-wall, minor-shed & AB-3-front geometries.

    Returns world 2D collider rings for tree scatter exclusion.
    """
    collider_rings: list[list[tuple[float, float]]] = []
    for _oid, cx, cy, lx, ly, rot_deg, kind, roof_hex in NORTH_HOUSES:
        collider_rings.append(_build_house(bm, col, terrain, cx, cy, lx, ly, rot_deg, kind, roof_hex))
    for cx, cy, lx, ly, rot_deg, h_m, roof_hex, style in NW_SHEDS:
        collider_rings.append(_build_shed(bm, col, terrain, cx, cy, lx, ly, rot_deg, h_m, roof_hex, style))
    collider_rings.append(_build_ab3_sunken_tank_pad(bm, col, terrain))

    for run in ADITHI_WALL_RUNS:
        _build_wall_run(bm, col, terrain, run)
    c_pillar = srgb_hex_to_linear_rgba("#CFC6B6")
    c_cap = srgb_hex_to_linear_rgba("#9E9382")
    for px, py in ADITHI_GATE_PILLARS:
        pz = terrain.sample(px, py)
        add_box_vc(bm, col, px, py, pz - 0.9, pz + 2.25, 0.44, 0.44, c_pillar, c_cap)
        add_box_vc(bm, col, px, py, pz + 2.25, pz + 2.45, 0.54, 0.54, c_cap, c_cap)

    _build_ab3_east_props(bm, col, terrain)
    return collider_rings
