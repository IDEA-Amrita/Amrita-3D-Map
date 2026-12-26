"""Central Library: sunken basement lightwell moat, three-storey corner pavilions, covered entrance stair and atrium skylight.

The plan follows `pipeline/refs/ab2_library_sources.md`; the fronts, colours, stair and porch follow the owner's photos of
21 Dec 2026:
  - Full sunken basement floor exposed along the South, SW, West-court & SE perimeter moat
  - Peach ground floor with a recessed mint panel, mint above, grey-white corner bays, brown timber windows
  - A tile skirt under the third storey of every corner pavilion, with red gutters along the eaves
  - A marble stair between stepped planters, under a flat canopy with slatted timber eaves and tile lean-tos
  - A tiled drive-through porch, and two deep north lightwell slots between the three north bays
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import ring_to_xy, uv_to_xy

from .ab2_hero import handrail
from .facade_kit import SIDES, Kit, Rect, along_segment, bay_centres, color, edge_of, side_length

FLOORS = 2
FLOOR_STEP_M = 3.55
MOAT_DEPTH_M = 1.75
BASEMENT_H = 3.25
CLERESTORY_H = 3.05

# (rect, visible wall sides, roof rise, eave drop below the main eave, moat_exposed)
PAVILIONS: tuple[tuple[Rect, str, float, float, bool], ...] = (
    ((16.8, 36.4, 32.0, 53.7), "enw", 5.0, 0.0, False),  # north-west (e faces north-west lightwell)
    ((40.9, 56.4, 38.0, 48.5), "enw", 4.0, 0.25, False),  # north centre (recessed south for deeper lightwells)
    ((61.0, 84.4, 31.7, 54.8), "enw", 5.2, 0.05, False),  # north-east (w faces north-east lightwell)
    ((16.8, 37.8, -14.4, 8.0), "sw", 4.8, 0.1, True),  # south-west (exposed to moat)
    ((61.7, 85.5, -13.3, 9.0), "se", 4.9, 0.0, True),  # south-east (exposed to moat)
    ((37.8, 61.7, -7.8, 0.5), "s", 0.0, 0.1, True),  # south centre behind the canopy, under a lean-to
    ((18.0, 28.0, 17.0, 31.5), "sw", 2.4, 1.6, True),  # west bay (exposed to west sunken court)
    ((70.0, 82.8, 23.0, 32.0), "se", 2.4, 1.6, True),  # east bay
)

# Pavilions (u0, v0) that carry a third storey above a tile skirt
THIRD_STOREY = {(16.8, -14.4), (61.7, -13.3), (16.8, 32.0), (61.0, 31.7), (40.9, 38.0)}
SOUTH_CENTRE = (37.8, -7.8)
CORNER_BAY_M = 3.9

# Open recessed 3D basement entrance doorways: (rect_u0, rect_v0, side) -> ((d0, d1), ...)
_BASEMENT_DOORS: dict[tuple[float, float, str], tuple[tuple[float, float], ...]] = {
    (37.8, -7.8, "s"): ((10.2, 14.2),),  # Centered directly under the Entrance Bridge / stairs (u=48.0..52.0)
    (26.5, 8.0, "w"): ((3.0, 6.4),),  # Accessible West Ramp courtyard basement entry into BODY
}

BODY: Rect = (26.5, 71.5, -2.5, 40.0)
SKYLIGHT: Rect = (40.5, 55.5, 14.4, 29.4)
BODY_RISE_M = 4.1
SKYLIGHT_RISE_M = 3.3

ENTRANCE: Rect = (43.0, 57.0, -16.8, -7.8)
PORCH: Rect = (41.6, 58.4, -36.2, -22.3)  # drive-through porch over the drop-off loop
STEPS_END_V = -21.6
CANOPY_EAVE_M = 2.6  # how far the tile lean-tos reach out either side of the stair
PATH_END_V = -62.5
SIGN_UV: tuple[float, float] = (44.0, -59.0)

_OUTLINE_UV: list[tuple[float, float]] = [
    (16.8, -14.4), (37.8, -14.4), (37.8, -7.8), (43.0, -7.8), (43.0, -16.8), (57.0, -16.8),
    (57.0, -7.8), (61.7, -7.8), (61.7, -13.3), (85.5, -13.3), (85.5, 9.0), (70.0, 9.0),
    (70.0, 23.0), (82.8, 23.0), (82.8, 31.7), (84.4, 31.7), (84.4, 54.8), (61.0, 54.8),
    (61.0, 40.0), (56.4, 40.0), (56.4, 48.5), (40.9, 48.5), (40.9, 40.0), (36.4, 40.0),
    (36.4, 53.7), (16.8, 53.7), (16.8, 32.0), (18.0, 31.5), (18.0, 17.0), (27.8, 17.0),
    (27.8, 8.0), (16.8, 8.0),
]


def normalize_library_footprint_rings() -> list[list[tuple[float, float]]]:
    """Traced outline (CCW) in world Blender XY."""
    return [ring_to_xy(_OUTLINE_UV)]


def _levels(terrain: Any) -> tuple[float, float, float]:
    """Return (z_terrace_rim, z_moat_floor, z_ground_floor)."""
    zs = [terrain.sample(*uv_to_xy(u, v)) for u, v in _OUTLINE_UV]
    z_terrace = max(zs)
    z_moat = min(zs) - MOAT_DEPTH_M
    z_floor = z_moat + BASEMENT_H
    return z_terrace, z_moat, z_floor


def build_central_library(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build Library basement moat, 4-tier pavilions, setback clerestory, skylight & entrance bridge."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz)
    z_terrace, z_moat, z_floor = _levels(terrain)
    z_eave = z_floor + FLOORS * FLOOR_STEP_M
    z_upper = z_eave + CLERESTORY_H
    tile = color("library_tile")

    _build_moat_perimeter(kit, z_terrace, z_moat)

    for rect, sides, rise, drop, moat_exposed in PAVILIONS:
        _walls(kit, rect, sides, z_terrace, z_moat, z_floor, z_eave - drop, moat_exposed)
        if (rect[0], rect[2]) in THIRD_STOREY:
            _third_storey(kit, rect, sides, z_eave - drop, z_upper)
        elif (rect[0], rect[2]) == SOUTH_CENTRE:
            u0, u1, v0, _ = rect
            low, high = z_eave - drop, z_eave + 0.45
            kit.quad([(u0, v0 - 0.9, low), (u1, v0 - 0.9, low), (u1, BODY[2], high), (u0, BODY[2], high)], tile)
            kit.quad([(u0, v0, low - 0.03), (u1, v0, low - 0.03), (u1, v0 - 0.9, low - 0.03), (u0, v0 - 0.9, low - 0.03)], color("lib_porch"))
            _gutter(kit, (u0, u1, v0 - 0.9, 0.0), "s", low)
        else:
            kit.hip_roof(rect, z_eave - drop, rise, tile, overhang=0.9)

    # South-central moat & West basement-ramp courtyard returns
    _walls(kit, (37.7, 37.8, -14.4, -7.8), "e", z_terrace, z_moat, z_floor, z_eave - 0.1, True)
    _walls(kit, (61.7, 61.8, -13.3, -7.8), "w", z_terrace, z_moat, z_floor, z_eave, True)
    _walls(kit, (16.8, 26.5, 7.9, 8.0), "n", z_terrace, z_moat, z_floor, z_eave - 0.1, True)
    _walls(kit, (26.5, 26.6, 8.0, 17.0), "w", z_terrace, z_moat, z_floor, z_eave, True)

    _build_clerestory_body(kit, z_eave, z_upper)
    z_ring = z_upper + BODY_RISE_M
    outer = (BODY[0] - 0.9, BODY[1] + 0.9, BODY[2] - 2.0, BODY[3] + 0.9)
    kit.frustum_roof(outer, SKYLIGHT, z_upper + 0.05, z_ring, tile)
    kit.quad([(outer[0], BODY[2], z_upper), (outer[1], BODY[2], z_upper), (outer[1], outer[2], z_upper + 0.02),
              (outer[0], outer[2], z_upper + 0.02)], color("lib_porch"))
    _gutter(kit, outer, "s", z_upper)
    for u in bay_centres(BODY[1] - BODY[0] - 1.0, 1.5, 0.1, 0.4):  # rafters under the deep south eave
        kit.box((BODY[0] + 0.5 + u - 0.06, BODY[0] + 0.5 + u + 0.06, outer[2] + 0.1, BODY[2]), z_upper - 0.16, z_upper, color("lib_band"))
    kit.pyramid(SKYLIGHT, z_ring, z_ring + SKYLIGHT_RISE_M, color("skylight_glass"))
    _skylight_ribs(kit, z_ring)
    _east_roof_monitors(kit, z_upper, z_ring)

    _entrance(kit, terrain, z_terrace, z_moat, z_floor)
    return kit.world_pts


def _gutter(kit: Kit, roof: Rect, sides: str, z: float) -> None:
    """Red gutter board along the eaves of a roof outline."""
    for side in sides:
        length = side_length(roof, side)
        kit.panel(roof, side, 0.0, length, z - 0.06, z + 0.16, color("lib_fascia"), proud=0.03)


def _build_moat_perimeter(kit: Kit, z_terrace: float, z_moat: float) -> None:
    """Sunken lightwell moat floor, outer retaining curb, trimmed hedges, stairs & accessible SW ramp."""
    z_curb = z_terrace + 0.28
    z_hedge = z_curb + 0.52
    stone, top, hedge, dark = (
        color("stone_masonry"),
        color("sandstone_plinth"),
        color("lib_hedge"),
        color("lib_moat_floor"),
    )

    # Sunken dark stone moat floors matching LIBRARY_MOAT_HOLE_UV
    kit.flat((17.0, 88.0, -17.0, 32.5), z_moat, dark)
    kit.flat((16.0, 17.0, 8.0, 32.5), z_moat, dark)

    # Outer retaining walls & coping curbs enclosing the moat (with open entries at bridge, South stairs beside stairs, and West ramp)
    for rect in (
        (17.0, 38.8, -17.35, -16.95),
        (42.2, 43.0, -17.35, -16.95),
        (57.0, 57.8, -17.35, -16.95),
        (61.2, 88.0, -17.35, -16.95),
        (87.95, 88.40, -17.0, 32.5),
        (15.60, 16.05, 8.0, 32.5),
        (16.60, 17.05, -17.35, 7.6),
    ):
        kit.box(rect, z_moat, z_curb, stone, top)

    # Solid retaining closures where the moat ends northward into the higher north terrace (v=32.5)
    kit.box((15.6, 17.0, 31.8, 32.6), z_moat, z_curb, stone, top)
    kit.box((84.2, 88.4, 31.8, 32.6), z_moat, z_curb, stone, top)

    # Trimmed perimeter garden hedges bordering the South & West/East lightwells
    for rect in (
        (17.4, 38.6, -18.0, -17.35),
        (42.2, 42.7, -18.0, -17.35),
        (57.3, 57.8, -18.0, -17.35),
        (61.4, 87.8, -18.0, -17.35),
        (88.40, 89.0, -17.0, 31.8),
        (15.05, 15.60, 14.5, 31.8),
    ):
        kit.box(rect, z_terrace - 0.1, z_hedge - 0.15, hedge, hedge)
        if rect[2] == -18.0:
            continue  # the front hedge has big bushes before it (heroes/library_forecourt.py)
        long_u = rect[1] - rect[0] > rect[3] - rect[2]
        span = rect[1] - rect[0] if long_u else rect[3] - rect[2]
        for k in range(round(span / 1.5)):
            d = (k + 0.5) * span / round(span / 1.5)
            u, v = (rect[0] + d, (rect[2] + rect[3]) / 2.0) if long_u else ((rect[0] + rect[1]) / 2.0, rect[2] + d)
            _bush(kit, u, v, z_hedge - 0.45, 0.62 + 0.12 * (k % 3), hedge if k % 3 else color("lib_shrub"))

    # Open access steps beside the main entrance stairs leading down and under the bridge to the centered basement door
    path_col = color("path_stone")
    for su0, su1 in ((38.8, 42.2), (57.8, 61.2)):
        for i in range(4):
            sv0 = -17.35 + i * 1.15
            sv1 = sv0 + 1.15
            sz = z_terrace - (z_terrace - z_moat) * (i + 1) / 4.5
            sz_prev = z_terrace if i == 0 else z_terrace - (z_terrace - z_moat) * i / 4.5
            kit.quad([(su1, sv0, sz), (su0, sv0, sz), (su0, sv0, sz_prev), (su1, sv0, sz_prev)], stone)
            kit.flat((su0, su1, sv0, sv1), sz, path_col)

    # Open West Accessible Ramp + top threshold apron descending from v=7.2..15.6 to West Basement door
    u0, u1, v0, v1 = 16.2, 18.2, 7.8, 15.6
    kit.flat((16.0, 18.4, 7.2, 7.8), z_terrace + 0.03, top)
    kit.quad([(u0, v0, z_terrace), (u1, v0, z_terrace), (u1, v1, z_moat + 0.06), (u0, v1, z_moat + 0.06)], top)
    kit.quad([(u0, v0, z_terrace + 0.85), (u0, v1, z_moat + 0.95), (u0 + 0.08, v1, z_moat + 0.95), (u0 + 0.08, v0, z_terrace + 0.85)], color("portico_dark"))
    # Stone undercroft walkway connecting left & right moat stairs under the bridge right to the centered basement door
    kit.flat((16.8, 26.5, 8.2, 17.0), z_moat + 0.02, path_col)
    kit.flat((38.0, 61.6, -17.0, -7.8), z_moat + 0.02, path_col)


def _build_basement_doorway(
    kit: Kit,
    rect: Rect,
    side: str,
    d0: float,
    d1: float,
    z_moat: float,
    z_floor: float,
) -> None:
    """Cut an open 2.8m-deep recessed basement foyer alcove with stone trim, ajar doors & inner rooms."""
    depth = 2.8
    z_door = z_floor - 0.50
    a, b = edge_of(rect, side)
    length = side_length(rect, side)
    tu, tv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    inw_u, inw_v = -tv * depth, tu * depth  # inward vector into the building

    p0 = along_segment(a, b, d0, 0.0)
    p1 = along_segment(a, b, d1, 0.0)
    q0 = (p0[0] + inw_u, p0[1] + inw_v)
    q1 = (p1[0] + inw_u, p1[1] + inw_v)

    jamb, trim_col, ceil_col, hall_floor = (
        color("lib_band"),
        color("stucco_white"),
        color("stucco_cream"),
        color("path_stone"),
    )
    inner_wall, inner_door, leaf_col = color("stucco_white"), color("portico_dark"), color("lib_wood")

    # Crisp exterior stone surround framing the opening cleanly under the bridge shadow
    kit.panel(rect, side, max(0.0, d0 - 0.28), d0, z_moat, z_door + 0.22, trim_col, proud=0.07)
    kit.panel(rect, side, d1, min(length, d1 + 0.28), z_moat, z_door + 0.22, trim_col, proud=0.07)
    kit.panel(rect, side, max(0.0, d0 - 0.28), min(length, d1 + 0.28), z_door, min(z_floor - 0.22, z_door + 0.25), trim_col, proud=0.07)

    # Left & right reveal jambs, floor, ceiling, and deep interior corridor wall with multiple room doors
    kit.quad([(*q0, z_moat), (*p0, z_moat), (*p0, z_door), (*q0, z_door)], jamb)
    kit.quad([(*p1, z_moat), (*q1, z_moat), (*q1, z_door), (*p1, z_door)], jamb)
    kit.quad([(*p0, z_moat + 0.03), (*p1, z_moat + 0.03), (*q1, z_moat + 0.03), (*q0, z_moat + 0.03)], hall_floor)
    kit.quad([(*p1, z_door), (*p0, z_door), (*q0, z_door), (*q1, z_door)], ceil_col)
    kit.quad([(*q0, z_moat), (*q1, z_moat), (*q1, z_door), (*q0, z_door)], inner_wall)

    # Interior room doors & threshold trim visible inside the open vestibule
    span = d1 - d0
    for f0, f1 in ((0.14, 0.44), (0.56, 0.86)):
        iq0 = along_segment(q0, q1, span * f0, 0.04)
        iq1 = along_segment(q0, q1, span * f1, 0.04)
        kit.quad([(*iq0, z_moat + 0.03), (*iq1, z_moat + 0.03), (*iq1, z_door - 0.35), (*iq0, z_door - 0.35)], inner_door)

    # Pair of open double doors swung inward so the entrance visibly invites passage inside
    hinge_in = 0.25
    swing = 0.85
    for edge_pt, dir_sign in ((p0, 1.0), (p1, -1.0)):
        h = (edge_pt[0] - tv * hinge_in, edge_pt[1] + tu * hinge_in)
        tip = (h[0] + dir_sign * tu * 0.45 - tv * swing, h[1] + dir_sign * tv * 0.45 + tu * swing)
        kit.quad([(*h, z_moat + 0.03), (*tip, z_moat + 0.03), (*tip, z_door - 0.15), (*h, z_door - 0.15)], leaf_col)
        kit.quad([(*tip, z_moat + 0.03), (*h, z_moat + 0.03), (*h, z_door - 0.15), (*tip, z_door - 0.15)], leaf_col)


def _walls(
    kit: Kit,
    rect: Rect,
    sides: str,
    z_terrace: float,
    z_moat: float,
    z_floor: float,
    z_eave: float,
    moat_exposed: bool,
) -> None:
    """Pale ice-blue facade panels with cream-beige bands and sunken basement walls with open doors."""
    blue, band, basement = color("lib_blue"), color("lib_band"), color("lib_basement")
    base_z = z_moat if moat_exposed else (z_terrace - 0.8)

    for side in SIDES:
        if side not in sides:
            continue
        length = side_length(rect, side)
        doors = _BASEMENT_DOORS.get((rect[0], rect[2], side), ()) if moat_exposed else ()
        if moat_exposed:
            if not doors:
                kit.panel(rect, side, 0.0, length, base_z, z_floor - 0.25, basement)
            else:
                cursor = 0.0
                z_door = z_floor - 0.55
                for d0, d1 in doors:
                    if d0 > cursor + 0.05:
                        kit.panel(rect, side, cursor, d0, base_z, z_floor - 0.25, basement)
                    kit.panel(rect, side, d0, d1, z_door, z_floor - 0.25, basement)
                    _build_basement_doorway(kit, rect, side, d0, d1, z_moat, z_floor)
                    cursor = d1
                if cursor < length - 0.05:
                    kit.panel(rect, side, cursor, length, base_z, z_floor - 0.25, basement)
            kit.panel(rect, side, 0.0, length, z_floor - 0.25, z_floor + 0.55, band, proud=0.06)
            # Basement windows placed outside doorway voids and hidden bridge center
            blocked = list(doors)
            if rect[0] == 37.8 and side == "s":
                blocked.append((5.0, 19.0))
            win_spans = []
            c_win = 0.0
            for b0, b1 in sorted(blocked):
                if b0 > c_win + 2.4:
                    win_spans.append((c_win, b0))
                c_win = max(c_win, b1)
            if length - c_win > 2.4:
                win_spans.append((c_win, length))
            for ws0, ws1 in win_spans:
                span_rect = {
                    "s": (rect[0] + ws0, rect[0] + ws1, rect[2], rect[3]),
                    "n": (rect[1] - ws1, rect[1] - ws0, rect[2], rect[3]),
                    "e": (rect[0], rect[1], rect[2] + ws0, rect[2] + ws1),
                    "w": (rect[0], rect[1], rect[3] - ws1, rect[3] - ws0),
                }[side]
                kit.window_row(span_rect, side, z_moat + 0.95, z_floor - 0.45, 3.8, 1.75, margin=1.0, proud=0.08)
        else:
            kit.panel(rect, side, 0.0, length, base_z, z_floor, color("sandstone_plinth"))

        # Peach ground floor and mint first floor; long fronts add a mint panel and grey-white corner bays
        z_split = z_floor + FLOOR_STEP_M + 0.35
        kit.panel(rect, side, 0.0, length, z_floor, z_split, band)
        kit.panel(rect, side, 0.0, length, z_split, z_eave, blue)
        rows = ((z_floor + 0.95, z_floor + 2.6), (z_floor + FLOOR_STEP_M + 0.95, min(z_floor + FLOOR_STEP_M + 2.6, z_eave - 0.6)))
        if length >= 14.0 and (rect[0], rect[2]) != SOUTH_CENTRE:
            mid = length - 2.0 * CORNER_BAY_M
            p0, p1 = CORNER_BAY_M + 0.27 * mid, CORNER_BAY_M + 0.76 * mid
            kit.panel(rect, side, p0, p1, z_floor + 0.1, z_split - 0.75, blue, proud=0.04)
            kit.panel(rect, side, p0, p1, z_split - 0.75, z_split - 0.62, color("lib_joint"), proud=0.05)
            kit.panel(rect, side, p0 + 0.28 * (p1 - p0), p1 - 0.18 * (p1 - p0), z_floor + 0.1, z_floor + 0.95, band, proud=0.07)
            for d0, d1 in ((0.0, CORNER_BAY_M), (length - CORNER_BAY_M, length)):
                kit.panel(rect, side, d0, d1, base_z + 0.02, z_eave, color("lib_corner"), proud=0.1)
            corners = (CORNER_BAY_M * 0.5, length - CORNER_BAY_M * 0.5)
            ground = (*corners, CORNER_BAY_M + 0.13 * mid, p0 + 0.95, p1 - 0.95, CORNER_BAY_M + 0.88 * mid)
            upper = (*corners, *(CORNER_BAY_M + mid * t for t in (0.13, 0.38, 0.62, 0.87)))
            for z in (z_floor + 0.5, z_floor + 3.1, z_floor + 6.35):  # plaster joints
                kit.panel(rect, side, 0.0, length, z, z + 0.05, color("lib_joint"), proud=0.12)
            for spots, (z0, z1) in zip((ground, upper), rows):
                _framed_windows(kit, rect, side, z0, z1, 0.0, 1.5, 0.0, spots)
            continue
        for z0, z1 in rows:
            _framed_windows(kit, rect, side, z0, z1, 3.6, 1.5, 1.2)


def _framed_windows(kit: Kit, rect: Rect, side: str, z0: float, z1: float, pitch: float, width: float, margin: float,
                    spots: tuple[float, ...] | None = None) -> None:
    """Windows set in a white reveal, with brown timber frames: at `spots`, or spaced along the wall."""
    reveal, frame = color("lib_reveal"), color("lib_frame")
    for d in spots or bay_centres(side_length(rect, side), pitch, width, margin):
        a, b = d - width / 2.0, d + width / 2.0
        kit.panel(rect, side, a - 0.16, b + 0.16, z0 - 0.16, z1 + 0.16, reveal, proud=0.13)
        kit.panel(rect, side, a, b, z0, z1, frame, proud=0.15)
        third = width / 3.0
        for i in range(3):
            kit.window(rect, side, a + i * third + 0.07, a + (i + 1) * third - 0.07, z0 + 0.09, z1 - 0.09, proud=0.18)


def _third_storey(kit: Kit, rect: Rect, sides: str, z_eave: float, z_top: float) -> None:
    """Tile skirt, then a slightly set-back mint storey under its own low hipped roof."""
    u0, u1, v0, v1 = rect
    out, inset, z_sill = 1.0, 0.9, z_eave + 0.55
    outer = (u0 - out, u1 + out, v0 - out, v1 + out)
    inner = (u0 + inset, u1 - inset, v0 + inset, v1 - inset)
    kit.frustum_roof(outer, inner, z_eave - 0.1, z_sill, color("library_tile"))
    kit.quad([(outer[0], outer[3], z_eave - 0.1), (outer[1], outer[3], z_eave - 0.1), (outer[1], outer[2], z_eave - 0.1),
              (outer[0], outer[2], z_eave - 0.1)], color("lib_porch"))
    for side in SIDES:
        length = side_length(inner, side)
        kit.panel(inner, side, 0.0, length, z_sill - 0.1, z_top, color("lib_blue"))
        for d0, d1 in ((0.0, 3.0), (length - 3.0, length)):
            kit.panel(inner, side, d0, d1, z_sill - 0.1, z_top, color("lib_corner"), proud=0.05)
        if side in sides:
            _framed_windows(kit, inner, side, z_sill + 0.65, z_top - 0.7, 3.6, 1.4, 1.0)
    _gutter(kit, outer, "senw", z_eave - 0.1)
    kit.hip_roof(inner, z_top, 3.0, color("library_tile"), overhang=0.8)
    _gutter(kit, (inner[0] - 0.8, inner[1] + 0.8, inner[2] - 0.8, inner[3] + 0.8), "senw", z_top)


def _build_clerestory_body(kit: Kit, z_eave: float, z_upper: float) -> None:
    """Setback upper tier visible above the lower pavilion terracotta roofs (SW/South/East/West)."""
    blue, band = color("lib_blue"), color("lib_band")
    z0 = z_eave - 0.8
    for side in SIDES:
        length = side_length(BODY, side)
        kit.panel(BODY, side, 0.0, length, z0, z_upper, blue)
        kit.panel(BODY, side, 0.0, length, z0, z0 + 0.35, band, proud=0.05)
        kit.window_row(BODY, side, z_eave + 0.45, z_upper - 0.65, 4.4, 1.7, margin=2.2)


def _east_roof_monitors(kit: Kit, z_upper: float, z_ring: float) -> None:
    """Small white rooftop condenser/vent blocks clustered on the East frustum slope (`Amritanjali Hall`)."""
    col_unit = color("stucco_white")
    u_eave = BODY[1] + 0.9
    u_top = SKYLIGHT[1]
    for uc, vc in ((59.5, 19.5), (62.5, 22.5), (65.5, 18.0), (68.0, 21.5), (61.0, 26.5), (66.0, 27.5)):
        t = max(0.0, min(1.0, (u_eave - uc) / (u_eave - u_top)))
        z_slope = z_upper + 0.05 + t * (z_ring - z_upper - 0.05)
        kit.box((uc - 0.55, uc + 0.55, vc - 0.70, vc + 0.70), z_slope - 0.45, z_slope + 0.48, col_unit)


def _skylight_ribs(kit: Kit, z_ring: float) -> None:
    """Pale glazing bars along the four pyramid hips."""
    u0, u1, v0, v1 = SKYLIGHT
    apex = ((u0 + u1) / 2.0, (v0 + v1) / 2.0, z_ring + SKYLIGHT_RISE_M + 0.08)
    frame = color("skylight_vault")
    for cu, cv in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
        du = 0.35 if cu == u0 else -0.35
        kit.tri([(cu, cv, z_ring + 0.08), (cu + du, cv, z_ring + 0.1), apex], frame)
        kit.tri([(cu + du, cv, z_ring + 0.1), (cu, cv, z_ring + 0.08), apex], frame)


def _entrance(kit: Kit, terrain: Any, z_terrace: float, z_moat: float, z_floor: float) -> None:
    """Marble stair and bridge over the sunken moat, under a flat canopy with slatted eaves, behind the drive-in porch."""
    u0, u1, v0, v1 = ENTRANCE
    uc = (u0 + u1) / 2.0
    z_landing = terrain.sample(*uv_to_xy(uc, STEPS_END_V)) + 0.32
    stone, marble, white = color("sandstone_plinth"), color("lib_marble"), color("lib_porch")
    mint, slat, wood = color("lib_blue"), color("lib_slat"), color("lib_wood")

    # Bridge deck over the moat on short piers
    kit.box(ENTRANCE, z_floor - 0.42, z_floor, stone, marble)
    for pu in (u0 + 0.55, u1 - 0.55):
        for pv in (v0 + 0.7, v1 - 1.8):
            kit.box((pu - 0.24, pu + 0.24, pv - 0.24, pv + 0.24), z_moat, z_floor - 0.42, stone)

    # Ten marble steps with two dark inlaid stripes and a steel handrail
    s0, s1, count = 45.4, 54.6, 10
    run = (v0 - STEPS_END_V) / count
    for i in range(count):
        v_hi, v_lo = v0 - i * run, v0 - (i + 1) * run
        z_top = z_floor - (z_floor - z_landing) * (i + 1) / count
        z_prev = z_floor - (z_floor - z_landing) * i / count
        kit.quad([(s0, v_hi, z_top), (s1, v_hi, z_top), (s1, v_hi, z_prev), (s0, v_hi, z_prev)], color("lib_riser"))
        kit.flat((s0, s1, v_lo, v_hi), z_top, marble)
        for u in (48.6, 53.0):
            kit.quad([(u, v_hi - 0.02, z_top), (u + 0.22, v_hi - 0.02, z_top), (u + 0.22, v_hi - 0.02, z_prev + 0.02), (u, v_hi - 0.02, z_prev + 0.02)],
                     color("lib_marble_line"))
            kit.flat((u, u + 0.22, v_lo, v_hi), z_top + 0.03, color("lib_marble_line"))
    handrail(kit, 51.6, STEPS_END_V + 0.1, z_landing, v0 + 0.2, z_floor, color("ab2_steel"), posts=6)

    # Stepped white planters climbing beside the stair, then low planters along the bridge
    leaf = (color("lib_leaf"), color("lib_hedge"))
    for sign, edge in ((-1.0, s0), (1.0, s1)):
        ua, ub = sorted((edge, edge + sign * 1.5))
        stages = [(STEPS_END_V + 0.1 + k * 1.6, STEPS_END_V + 0.1 + (k + 1) * 1.6) for k in range(3)]
        for k, (va, vb) in enumerate(stages):
            z = z_landing + (z_floor - z_landing) * (k + 1) / 3.0 + 0.5
            kit.box((ua, ub, va, vb), z_moat if vb > v0 else z_landing - 0.6, z, white, color("lib_band"))
            _bush(kit, (ua + ub) / 2.0, (va + vb) / 2.0, z, 0.9, leaf[k % 2])
            _bush(kit, (ua + ub) / 2.0 + 0.3, vb - 0.3, z, 0.65, leaf[(k + 1) % 2])
        wa, wb = sorted((edge + sign * 0.6, edge + sign * 1.5))
        kit.box((wa, wb, v0, v1), z_floor, z_floor + 0.6, white, color("lib_band"))
        for k in range(4):
            _bush(kit, (wa + wb) / 2.0, v0 + 1.2 + k * 2.0, z_floor + 0.55, 0.7, leaf[k % 2])
        # mint side wall below the canopy, down to the pavement
        side = sorted((edge + sign * 2.2, edge + sign * 2.4))
        kit.box((*side, STEPS_END_V + 1.4, v1), z_landing - 1.0, z_floor + 0.75, mint, white)

    # Flat canopy: white ceiling, timber side beams, slatted eaves with a scalloped fringe, and tile lean-tos
    v_end = PORCH[3]
    z_beam = z_floor + 3.1
    c0, c1 = u0 + 0.6, u1 - 0.6
    kit.quad([(c0, v1, z_beam + 0.5), (c1, v1, z_beam + 0.5), (c1, v_end, z_beam + 0.5), (c0, v_end, z_beam + 0.5)], white)
    kit.flat((c0, c1, v_end, v1), z_beam + 1.35, color("lib_canopy"))
    for sign, cu in ((-1.0, c0), (1.0, c1)):
        out = cu + sign * CANOPY_EAVE_M
        inward = [(cu, v_end, z_beam), (cu, v1, z_beam), (cu, v1, z_beam + 0.5), (cu, v_end, z_beam + 0.5)]
        parapet = [(cu, v_end, z_beam + 0.75), (cu, v1, z_beam + 0.75), (cu, v1, z_beam + 1.4), (cu, v_end, z_beam + 1.4)]
        tiles = [(out, v_end, z_beam - 0.25), (out, v1, z_beam - 0.25), (cu, v1, z_beam + 0.8), (cu, v_end, z_beam + 0.8)]
        under = [(u, v, z - (0.06 if u == out else 0.8)) for u, v, z in tiles]
        order = 1 if sign > 0 else -1
        kit.quad(inward[::-order], slat)
        kit.quad(parapet[::order], color("lib_parapet"))
        kit.quad([(u, v, z - 0.02) for u, v, z in parapet[::-order]], color("lib_parapet"))
        kit.quad(tiles[::order], color("library_tile"))
        kit.quad(under[::-order], slat)
        for k in range(1, 5):  # dark joints between the slats
            t = k / 5.0
            u_k, z_k = out + (cu - out) * t, z_beam - 0.31 + 0.31 * t
            joint = [(u_k - 0.05, v_end, z_k - 0.02), (u_k - 0.05, v1, z_k - 0.02), (u_k + 0.05, v1, z_k - 0.02), (u_k + 0.05, v_end, z_k - 0.02)]
            kit.quad(joint, wood)
        teeth = 24
        for k in range(teeth):
            va, vb = v_end + (v1 - v_end) * k / teeth, v_end + (v1 - v_end) * (k + 1) / teeth
            tooth = [(out, va, z_beam - 0.27), (out, vb, z_beam - 0.27), (out, (va + vb) / 2.0, z_beam - 0.52)]
            kit.tri(tooth, slat)
            kit.tri([(u - 0.02, v, z) for u, v, z in tooth[::-1]], slat)
        for v in (v1 - 2.2, v0 + 0.3, v_end + 0.6):
            z_foot = z_moat if v > v0 - 0.5 else z_landing - 0.5
            kit.box((cu - 0.24, cu + 0.24, v - 0.24, v + 0.24), z_foot, z_beam + 0.02, white)

    # Drive-through porch: paired white columns, deep white beam and a big weathered tile roof
    pu0, pu1, pv0, pv1 = PORCH
    z_porch = z_floor + 2.75
    for u in (pu0 + 0.6, pu1 - 0.6):
        for v in (pv0 + 0.6, pv0 + 2.6, pv1 - 2.6, pv1 - 0.6):
            z_ground = terrain.sample(*uv_to_xy(u, v)) - 0.5
            kit.box((u - 0.32, u + 0.32, v - 0.32, v + 0.32), z_ground, z_porch, white)
    inner: Rect = (pu0 + 0.9, pu1 - 0.9, pv0 + 0.9, pv1 - 0.9)
    z_roof = z_porch + 1.35
    for side in SIDES:
        kit.panel(PORCH, side, 0.0, side_length(PORCH, side), z_porch, z_roof, white)
        (a, b), (oa, ob) = edge_of(inner, side), edge_of(PORCH, side)
        kit.quad([(*b, z_porch), (*a, z_porch), (*a, z_roof), (*b, z_roof)], white)
        kit.quad([(*a, z_porch), (*b, z_porch), (*ob, z_porch), (*oa, z_porch)], white)
    kit.hip_roof(PORCH, z_roof, 2.9, color("lib_porch_tile"), overhang=1.2)

    # Entrance doors: three dark glass bays between two white piers, under a timber lintel
    door: Rect = (u0 + 1.4, u1 - 1.4, -8.0, 0.5)
    length = side_length(door, "s")
    kit.panel(door, "s", 0.0, length, z_floor, z_floor + 2.75, color("recess_shadow"))
    kit.panel(door, "s", 0.0, length, z_floor + 2.75, z_beam + 0.5, slat, proud=0.04)
    for d0, d1 in ((0.0, 3.1), (4.0, 7.2), (8.1, length)):
        kit.window(door, "s", d0 + 0.1, (d0 + d1) / 2.0 - 0.04, z_floor + 0.1, z_floor + 2.65, proud=0.06)
        kit.window(door, "s", (d0 + d1) / 2.0 + 0.04, d1 - 0.1, z_floor + 0.1, z_floor + 2.65, proud=0.06)
    for d in (3.55, 7.65):
        kit.panel(door, "s", d - 0.42, d + 0.42, z_floor, z_floor + 2.75, white, proud=0.12)


def _bush(kit: Kit, u: float, v: float, z: float, r: float, rgba: tuple) -> None:
    """Low leafy clump: a six-sided dome."""
    ring = [(u + r * math.cos(math.tau * i / 6), v + r * math.sin(math.tau * i / 6), z + r * 0.35) for i in range(6)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        kit.tri([a, b, (u, v, z + r * 0.8)], rgba)
        kit.tri([(u, v, z - 0.1), b, a], rgba)


def library_ground_rings() -> list[tuple[list[tuple[float, float]], float, int]]:
    """(ring, z offset, ground material index) for the stone path to the front road."""
    path = ring_to_xy([(48.3, PATH_END_V), (51.7, PATH_END_V), (51.7, PORCH[2] + 1.0), (48.3, PORCH[2] + 1.0)])
    return [(path, 0.145, 6)]


def append_library_sign(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Red CENTRAL LIBRARY board on two white posts beside the path, facing the front road."""
    kit = Kit(bm, col_layer, None, None)
    u, v = SIGN_UV
    z = terrain.sample(*uv_to_xy(u, v))
    for du in (-1.5, 1.5):
        kit.box((u + du - 0.09, u + du + 0.09, v - 0.09, v + 0.09), z - 0.3, z + 1.2, color("stucco_white"))
    kit.box((u - 1.9, u + 1.9, v - 0.12, v + 0.12), z + 1.2, z + 2.5, color("sign_red"))
    board: Rect = (u - 1.9, u + 1.9, v - 0.12, v + 0.12)
    (au, av), (bu, bv) = edge_of(board, "s")
    for z0, z1 in ((z + 1.55, z + 1.72), (z + 1.95, z + 2.22)):
        kit.quad([(au + 0.5, av - 0.03, z0), (bu - 0.5, bv - 0.03, z0),
                  (bu - 0.5, bv - 0.03, z1), (au + 0.5, av - 0.03, z1)], color("stucco_white"))


def library_front_tree_spots() -> list[tuple[float, float, int, tuple[float, float]]]:
    """Hand-placed trees flanking the entrance path (0 = palm, 1 = canopy)."""
    spots: list[tuple[float, float, int, tuple[float, float]]] = []
    for v, kind, scale in ((-20.0, 1, (0.9, 1.05)), (-34.0, 0, (0.85, 1.0)), (-44.0, 1, (0.85, 1.0)),
                           (-53.0, 0, (0.8, 0.95))):
        for u in ((38.0, 62.0) if v > -40.0 else (41.8, 58.2)):  # clear of the drive-through porch
            spots.append((*uv_to_xy(u, v), kind, scale))
    return spots
