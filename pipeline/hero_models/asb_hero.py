"""Amrita School of Business (ASB): a four-storey white block round an open, tree-filled courtyard.

Plan traced from Google satellite (roof outlines moved back to the ground for the camera tilt): a deep
south block on ASB Road, narrower west, east and north wings, solar panels on the south and east roofs.
Walls follow the owner's photos (refs/asb_irl_right.png = east side, refs/asb_irl_left.png = west side):
white plaster; orange brick pilasters on every corner; the corner blocks stand forward of the middle of
the east and west faces; a continuous orange sunshade (chajja) over each floor's windows; thin orange
floor lines and an orange parapet coping; the red "AMRITA School of Business" board on the west face.
Three tiers of open verandahs with orange columns and white railings run round the courtyard lawn. The
porch at the south-east corner is a Kerala-style porte-cochere: an orange tiled hip roof with a deep white
fascia on paired dark columns, spanning the drive. Local frame: `campus_frame.south_to_xy` (u east, v north).
"""

from __future__ import annotations

import json
import math
from typing import Any

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from campus_frame import south_to_xy
from gate_signage import LETTERING_PATH, _shapes

from .facade_kit import Kit, Rect, along_segment, bay_centres, color
from .geom_helpers import (
    HERO_PALETTE,
    add_cylinder_vc,
    srgb_hex_to_linear_rgba,
)

FLOORS = 4
FLOOR_STEP_M = 3.6
PARAPET_M = 1.0
FOUNDATION_M = 1.2

OUTER: Rect = (-66.8, -22.8, -24.5, 29.5)
COURT: Rect = (-57.1, -36.5, -9.0, 20.4)
# Middle of the west and east faces sits back from the corner blocks (photo 2: deep shadowed return wall)
WEST_RECESS_U = -63.8
EAST_RECESS_U = -26.0
RECESS_V: tuple[float, float] = (-11.8, 17.5)  # south and north ends of the set-back stretch
EAST_RECESS_V_N = 18.5
SW_BLOCK_U = -54.0  # the south-west block stands forward of the sign wall (owner's photos, Dec 2026)
SW_BLOCK_OUT_M = 1.5
PORCH: Rect = (-31.5, -22.5, -35.0, -24.5)
PORCH_EAVE_M = 5.0
PORCH_RISE_M = 2.7
PORCH_OVERHANG_M = 0.9
# Main entrance: glazed double doors in the south wall under the porch (official tour + Maps photos)
ENTRANCE_D = 39.6  # door centre, metres along the south wall from its west end
ENTRANCE_BAYS: tuple[float, float] = (36.0, 43.2)  # window bays removed from the ground floor
ENTRANCE_STEP_RISE_M = 0.17
WINDOW_PITCH_M = 3.4
WINDOW_W_M = 1.8
CORNER_PILASTER_M = 0.75
ROOF_BOX: Rect = (-31.0, -24.5, 22.0, 28.0)
SOLAR: tuple[Rect, ...] = ((-35.6, -27.2, -8.2, 19.6), (-52.5, -38.5, -21.8, -10.5))
CORNER_ROOFS: tuple[Rect, ...] = ((-66.8, -54.0, -22.8, -9.0), (-37.5, -24.5, -22.8, -9.0))
SIGN_ON_WEST_D: tuple[float, float] = (1.6, 7.4)  # metres south of the NW block's return wall
COURT_BED_RADIUS_M = 2.6

# Satellite: the courtyard is full of trees, with one big tree in the round central bed
_COURT_TREES_UV: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    (-46.8, 5.7, 1, (1.15, 1.3)),
    (-53.5, 16.5, 1, (0.8, 0.95)), (-40.0, 16.8, 1, (0.8, 0.95)),
    (-53.8, -5.5, 1, (0.75, 0.9)), (-40.2, -5.2, 1, (0.75, 0.9)),
    (-54.2, 5.5, 0, (0.8, 0.95)), (-39.6, 6.0, 0, (0.8, 0.95)),
)


def _ring(rect: Rect, clockwise: bool = False) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = rect
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return ring[::-1] if clockwise else ring


def _outline() -> list[tuple[float, float]]:
    """Counter-clockwise outer wall line with the set-back middles of the west and east faces."""
    u0, v0, u1, v1 = OUTER[0], OUTER[2], OUTER[1], OUTER[3]
    rs, rn = RECESS_V
    return [
        (u0, v0 - SW_BLOCK_OUT_M), (SW_BLOCK_U, v0 - SW_BLOCK_OUT_M), (SW_BLOCK_U, v0), (u1, v0),
        (u1, rs), (EAST_RECESS_U, rs), (EAST_RECESS_U, EAST_RECESS_V_N), (u1, EAST_RECESS_V_N),
        (u1, v1), (u0, v1),
        (u0, rn), (WEST_RECESS_U, rn), (WEST_RECESS_U, rs), (u0, rs),
    ]


def normalize_asb_footprint_rings() -> list[list[tuple[float, float]]]:
    # Kept as the full rectangle: the recesses are shallow and the tree scatter must not reshuffle
    return [[south_to_xy(*p) for p in _ring(OUTER)], [south_to_xy(*p) for p in _ring(COURT, clockwise=True)]]


def asb_tree_spots() -> list[tuple[float, float, int, tuple[float, float], int]]:
    """Hand-placed courtyard trees (world XY, type, scale range, light garden shade)."""
    return [(*south_to_xy(u, v), kind, scale, 5 if kind == 0 else 4) for u, v, kind, scale in _COURT_TREES_UV]


def build_asb(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build walls, courtyard verandahs, roofs, the porch and the courtyard garden. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=south_to_xy)
    zs = [terrain.sample(*south_to_xy(*p)) for p in (*_ring(OUTER), *_ring(PORCH), (-46.8, 5.7))]
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + 0.25
    z_roof = z_floor + FLOORS * FLOOR_STEP_M

    outer = _outline()
    south_wall = ((SW_BLOCK_U, OUTER[2]), (OUTER[1], OUTER[2]))
    shift = SW_BLOCK_U - OUTER[0]  # ENTRANCE_BAYS are measured from the building's west end
    door_bays = (ENTRANCE_BAYS[0] - shift, ENTRANCE_BAYS[1] - shift)
    for a, b in zip(outer, outer[1:] + outer[:1]):
        _outer_wall(kit, a, b, z_bottom, z_floor, z_roof, door_bays if (a, b) == south_wall else None)
    kit.flat((OUTER[0], SW_BLOCK_U, OUTER[2] - SW_BLOCK_OUT_M, OUTER[2]), z_roof, color("asb_cream", 0.92))
    for u in (OUTER[0] - 0.02, OUTER[1] - 0.62):  # brick quoins up the two front corners
        v = OUTER[2] - (SW_BLOCK_OUT_M if u < SW_BLOCK_U else 0.0)
        _quoins(kit, (u, v), (u + 0.64, v), z_floor + 0.45, z_roof + PARAPET_M - 0.28)
    _entrance(kit, terrain, z_floor)
    _west_sign(kit, z_floor)
    _south_sign(kit, z_floor)
    court = _ring(COURT, clockwise=True)
    for a, b in zip(court, court[1:] + court[:1]):
        _verandah_wall(kit, a, b, z_floor, z_roof)
    _roofs(kit, z_roof)
    _porch(kit, z_bottom, z_floor)
    _court_garden(kit, terrain)
    return kit.world_pts


def _side(kit: Kit, a, b, d: float, proud: float, z0: float, z1: float, rgba, start: bool) -> None:
    """Return face of a proud strip at distance d, facing back along the wall (start) or forward."""
    inner, outer = along_segment(a, b, d, 0.0), along_segment(a, b, d, proud)
    p, q = (inner, outer) if start else (outer, inner)
    kit.quad([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], rgba)


def _pilaster(kit: Kit, a, b, d0: float, d1: float, z0: float, z1: float, proud: float, rgba) -> None:
    kit.strip(a, b, d0, d1, z0, z1, rgba, proud=proud)
    _side(kit, a, b, d0, proud, z0, z1, color("asb_coping"), start=True)
    _side(kit, a, b, d1, proud, z0, z1, color("asb_coping"), start=False)


def _chajja(kit: Kit, a, b, d0: float, d1: float, z_wall: float, depth: float = 0.6, drop: float = 0.2) -> None:
    """Sloped concrete sunshade over a run of windows: orange top, darker fascia, shaded soffit."""
    i0, i1 = along_segment(a, b, d0, 0.0), along_segment(a, b, d1, 0.0)
    o0, o1 = along_segment(a, b, d0, depth), along_segment(a, b, d1, depth)
    z_low = z_wall - drop
    kit.quad([(*o0, z_low), (*o1, z_low), (*i1, z_wall), (*i0, z_wall)], color("asb_chajja"))
    kit.quad([(*i0, z_wall - 0.12), (*i1, z_wall - 0.12), (*o1, z_low - 0.12), (*o0, z_low - 0.12)],
             color("asb_chajja_under"))
    kit.strip(a, b, d0, d1, z_low - 0.12, z_low, color("asb_chajja_edge"), proud=depth)


def _outer_wall(kit: Kit, a, b, z_bottom: float, z_floor: float, z_roof: float,
                door_bays: tuple[float, float] | None = None) -> None:
    """White wall: grey plinth, orange corner pilasters and coping, an orange chajja over every floor's
    windows, thin orange floor lines and slim orange pilasters every two bays on the long runs."""
    length = math.dist(a, b)
    z_top = z_roof + PARAPET_M
    z_base = z_floor + 0.45
    kit.strip(a, b, 0.0, length, z_bottom, z_base, color("asb_plinth"))
    kit.strip(a, b, 0.0, length, z_base, z_top - 0.28, color("asb_wall"))
    kit.strip(a, b, 0.0, length, z_top - 0.28, z_top, color("asb_coping"), proud=0.05)
    kit.strip(b, a, 0.0, length, z_roof, z_top, color("asb_cream", 0.85))  # parapet seen from the roof
    cp = min(CORNER_PILASTER_M, length / 2.0)
    for d0, d1 in ((0.0, cp), (length - cp, length)):
        _pilaster(kit, a, b, d0, d1, z_base, z_top - 0.28, 0.14, color("asb_pilaster"))
    if length < 4.0:
        return
    for level in range(1, FLOORS + 1):
        z = z_floor + level * FLOOR_STEP_M
        kit.strip(a, b, cp, length - cp, z - 0.06, z + 0.04, color("asb_chajja_edge"), proud=0.04)
    bays = bay_centres(length, WINDOW_PITCH_M, WINDOW_W_M + 0.6, 1.3)
    for i, (left, right) in enumerate(zip(bays, bays[1:])):
        if i % 2 == 1 and len(bays) >= 5:
            mid = (left + right) / 2.0
            kit.strip(a, b, mid - 0.16, mid + 0.16, z_base, z_top - 0.28, color("asb_pilaster"), proud=0.08)
    for level in range(FLOORS):
        za = z_floor + level * FLOOR_STEP_M
        gap = door_bays if level == 0 else None
        for d in bays:
            if gap and gap[0] <= d <= gap[1]:
                continue  # the entrance replaces these ground-floor windows
            kit.strip_window(a, b, d - WINDOW_W_M / 2.0, d + WINDOW_W_M / 2.0, za + 1.0, za + 2.4, proud=0.08)
        for d in bays:
            if gap and gap[0] - 0.6 <= d <= gap[1] + 0.6:
                continue
            _chajja(kit, a, b, d - WINDOW_W_M / 2.0 - 0.35, d + WINDOW_W_M / 2.0 + 0.35, za + 2.78)
            kit.strip(a, b, d - 0.3, d + 0.3, za + 3.08, za + 3.2, color("asb_verandah"), proud=0.03)


def _quoins(kit: Kit, a, b, z0: float, z1: float) -> None:
    """Alternating long and short brick blocks on a front corner."""
    step = 0.48
    for i in range(int((z1 - z0) / step)):
        inset = 0.0 if i % 2 else 0.1
        kit.strip(a, b, inset, math.dist(a, b) - inset, z0 + i * step, z0 + i * step + 0.34, color("mba_coping", 1.1),
                  proud=0.19)


def _letters(kit: Kit, a, b, key: str, d_left: float, width: float, z_base: float, proud: float) -> None:
    """Traced lettering (make_gate_lettering.ps1) laid flat on the wall a->b, `width` metres wide."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs = [p[0] for loop in loops for p in loop]
    k, x0 = width / (max(xs) - min(xs)), min(xs)
    y0 = min(p[1] for loop in loops for p in loop)  # outlines sit below the text box origin
    for shape in _shapes([[(p[0], p[1]) for p in loop] for loop in loops]):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in loop] for loop in shape]):
            p, q, r = (points[i] for i in tri)
            if (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0.0:
                q, r = r, q  # face the viewer
            kit.tri([(*along_segment(a, b, d_left + (s[0] - x0) * k, proud), z_base + (s[1] - y0) * k) for s in (p, q, r)],
                    color("asb_cream"))


def _west_sign(kit: Kit, z_floor: float) -> None:
    """Red "AMRITA School of Business" board on the set-back west face, just south of the NW block."""
    a, b = (WEST_RECESS_U, RECESS_V[1]), (WEST_RECESS_U, RECESS_V[0])
    d0, d1 = SIGN_ON_WEST_D
    z0 = z_floor + FLOOR_STEP_M - 0.75
    kit.strip(a, b, d0, d1, z0, z0 + 1.05, color("asb_sign"), proud=0.18)
    kit.strip(a, b, d0 + 0.35, d0 + 1.0, z0 + 0.2, z0 + 0.85, color("asb_cream"), proud=0.2)  # crest
    kit.strip(a, b, d0 + 1.3, d1 - 0.4, z0 + 0.55, z0 + 0.8, color("asb_cream"), proud=0.2)  # lettering


def _south_sign(kit: Kit, z_floor: float) -> None:
    """Red "AMRITA School of Business" board with the green accreditation tile on the south (ASB Road) face,
    first-floor band beside the stair tower, as in the official campus tour and the Maps photos."""
    a, b = (OUTER[0], OUTER[2]), (OUTER[1], OUTER[2])
    d0, d1 = 15.5, 24.5
    z0 = z_floor + FLOOR_STEP_M + 0.15
    kit.strip(a, b, d0, d1, z0, z0 + 1.35, color("asb_sign"), proud=0.2)
    kit.strip(a, b, d0 + 0.4, d0 + 1.4, z0 + 0.25, z0 + 1.1, color("asb_cream"), proud=0.22)      # crest
    _letters(kit, a, b, "en_name", d0 + 1.9, 3.8, z0 + 0.64, 0.23)
    _letters(kit, a, b, "sob_sub", d0 + 1.9, 4.5, z0 + 0.14, 0.23)
    kit.strip(a, b, d1 - 1.7, d1 - 0.5, z0 + 0.25, z0 + 1.1, color("asb_hedge"), proud=0.22)      # green tile


def _verandah_wall(kit: Kit, a, b, z_floor: float, z_roof: float) -> None:
    """Open corridor tiers: white railing, shaded corridor, white slab edge, orange columns."""
    length = math.dist(a, b)
    for level in range(FLOORS):
        za = z_floor + level * FLOOR_STEP_M
        zb = za + FLOOR_STEP_M
        rail_top = za + (0.0 if level == 0 else 1.0)
        if level:
            kit.strip(a, b, 0.0, length, za, rail_top, color("asb_cream"))
        kit.strip(a, b, 0.0, length, rail_top, zb - 0.45, color("asb_verandah"))
        kit.strip(a, b, 0.0, length, zb - 0.45, zb, color("asb_cream"))
    kit.strip(a, b, 0.0, length, z_roof, z_roof + PARAPET_M - 0.25, color("asb_cream"))
    kit.strip(a, b, 0.0, length, z_roof + PARAPET_M - 0.25, z_roof + PARAPET_M, color("asb_coping"))
    kit.strip(b, a, 0.0, length, z_roof, z_roof + PARAPET_M, color("asb_cream", 0.85))
    for d in bay_centres(length, WINDOW_PITCH_M, 0.4, 0.3):
        kit.strip(a, b, d - 0.2, d + 0.2, z_floor, z_roof - 0.45, color("asb_pilaster"), proud=0.12)


def _roofs(kit: Kit, z: float) -> None:
    """Concrete roofs per wing (west wing weathered brown, north wing cream), light corner-block roofs,
    solar rows on the middle of the south wing and along the east wing (satellite)."""
    u0, u1, v0, v1 = OUTER
    cu0, cu1, cv0, cv1 = COURT
    kit.flat((u0, u1, v0, cv0), z, color("ab4_concrete"))
    kit.flat((u0, u1, cv1, v1), z, color("asb_roof"))
    kit.flat((WEST_RECESS_U, cu0, cv0, cv1), z, color("asb_roof_old"))
    kit.flat((u0, WEST_RECESS_U, RECESS_V[1], cv1), z, color("asb_roof_old"))
    kit.flat((cu1, EAST_RECESS_U, cv0, cv1), z, color("ab4_concrete"))
    kit.flat((EAST_RECESS_U, u1, EAST_RECESS_V_N, cv1), z, color("ab4_concrete"))
    for rect in CORNER_ROOFS:
        kit.flat(rect, z + 0.02, color("asb_cream", 0.92))
    # Google z20: the east wing carries ~16 tight rows of two panel columns split by a walkway; the south block four
    # longer rows. (Rows were 2.6 m apart before.)
    east = SOLAR[0]
    mid_u = (east[0] + east[1]) / 2.0
    for rect in ((east[0], mid_u - 0.4, east[2], east[3]), (mid_u + 0.4, east[1], east[2], east[3])):
        kit.solar_rows(rect, z, pitch=1.75, depth=1.15)
    kit.solar_rows(SOLAR[1], z, pitch=2.3, depth=1.4)
    # NE stair-tower roof: its own small panel group inside the parapet
    tu0, tu1, tv0, tv1 = ROOF_BOX
    kit.solar_rows((tu0 + 1.0, tu1 - 1.0, tv0 + 1.2, tv1 - 1.2), z + 2.85, pitch=1.5, depth=1.0)
    # SW corner block: long rectangular roof skylight with a pale rim, and a grey roof tank on the west wing
    kit.box((-65.0, -57.5, -19.6, -18.2), z, z + 0.4, color("asb_cream"), color("asb_cream", 0.95))
    kit.flat((-64.6, -57.9, -19.3, -18.5), z + 0.41, color("asb_sky"))
    kit.box((-64.2, -61.4, -4.6, -2.2), z, z + 0.95, color("pandal_metal"), color("pandal_metal", 1.08))
    kit.box(ROOF_BOX, z, z + 2.6, color("asb_wall"), color("asb_cream"))
    kit.box((ROOF_BOX[0] - 0.1, ROOF_BOX[1] + 0.1, ROOF_BOX[2] - 0.1, ROOF_BOX[3] + 0.1), z + 2.6, z + 2.85,
            color("asb_coping"), color("asb_cream"))


def _entrance(kit: Kit, terrain: Any, z_floor: float) -> None:
    """Main entrance on the south face under the porch: cream portal, glazed double doors with side-lights and
    a transom, a landing and stone steps down to the drive."""
    a, b = (OUTER[0], OUTER[2]), (OUTER[1], OUTER[2])
    dc = ENTRANCE_D
    frame, glass = color("asb_cream"), color("asb_sky")
    # portal: two fluted pilasters, deep lintel and a coping cap
    for sign in (-1.0, 1.0):
        d = dc + sign * 2.55
        _pilaster(kit, a, b, d - 0.3, d + 0.3, z_floor, z_floor + 3.5, 0.34, frame)
    kit.strip(a, b, dc - 2.85, dc + 2.85, z_floor + 3.1, z_floor + 3.6, frame, proud=0.46)
    kit.strip(a, b, dc - 2.95, dc + 2.95, z_floor + 3.6, z_floor + 3.72, color("asb_coping"), proud=0.56)
    # dark recess behind the leaves, then the glass: two door leaves flanked by side-lights, transom above
    kit.strip(a, b, dc - 2.25, dc + 2.25, z_floor, z_floor + 3.1, color("asb_column"), proud=0.04)
    for lo, hi in ((-2.15, -0.06), (0.06, 2.15)):
        kit.strip(a, b, dc + lo, dc + hi, z_floor + 0.12, z_floor + 2.55, glass, proud=0.1)
    kit.strip(a, b, dc - 2.15, dc + 2.15, z_floor + 2.7, z_floor + 3.0, glass, proud=0.1)
    # white frame: outer stiles, centre meeting stile, rails and the two leaf dividers
    for d0, d1 in ((-2.25, -2.1), (-0.06, 0.06), (2.1, 2.25)):
        kit.strip(a, b, dc + d0, dc + d1, z_floor, z_floor + 3.1, frame, proud=0.14)
    for z0, z1 in ((z_floor, z_floor + 0.12), (z_floor + 2.55, z_floor + 2.7), (z_floor + 3.0, z_floor + 3.1)):
        kit.strip(a, b, dc - 2.25, dc + 2.25, z0, z1, frame, proud=0.14)
    for d in (-1.05, 1.05):
        kit.strip(a, b, dc + d - 0.04, dc + d + 0.04, z_floor + 2.7, z_floor + 3.0, frame, proud=0.14)
    for d in (-0.4, 0.4):  # door pulls
        kit.strip(a, b, dc + d - 0.03, dc + d + 0.03, z_floor + 0.95, z_floor + 1.3, color("asb_brass"), proud=0.2)
    # landing + steps from the road surface up to the finished floor
    u_c, v_wall = a[0] + dc, a[1]
    half = 2.9
    ground = terrain.sample(*south_to_xy(u_c, v_wall - 3.2)) + 0.23
    n = max(1, int(math.ceil((z_floor - ground) / ENTRANCE_STEP_RISE_M)))
    riser = (z_floor - ground) / n
    for k in range(n):
        depth = 1.3 + 0.42 * k
        kit.box((u_c - half, u_c + half, v_wall - depth, v_wall), ground - 0.3, z_floor - k * riser,
                color("asb_plinth"), color("asb_cream", 0.88))
    # low cheek walls either side of the steps
    for sign in (-1.0, 1.0):
        u = u_c + sign * (half + 0.2)
        kit.box((u - 0.2, u + 0.2, v_wall - (1.3 + 0.42 * (n - 1)) - 0.2, v_wall), ground - 0.3, z_floor + 0.75,
                color("asb_plinth"), color("asb_coping"))


def _porch(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Kerala porte-cochere over the drive: paired dark columns at each corner, a deep white fascia
    and an orange clay-tile hip roof (photo 1)."""
    u0, u1, v0, v1 = PORCH
    z_eave = z_floor + PORCH_EAVE_M
    for u, du in ((u0 + 0.6, 1.0), (u1 - 0.6, -1.0)):
        for v in (v0 + 0.6, v1 - 1.2):
            for k in (0.0, 0.95):
                x, y = south_to_xy(u + du * k, v)
                add_cylinder_vc(kit.bm, kit.col, x, y, z_bottom, z_eave - 0.55, 0.26, 0.26, 6,
                                color("asb_column"), color("asb_column"), offset_xyz=kit.offset)
                kit.world_pts.append((x, y, z_bottom))
    o = PORCH_OVERHANG_M
    eave: Rect = (u0 - o, u1 + o, v0 - o, v1 + o)
    kit.box(eave, z_eave - 0.6, z_eave, color("asb_cream"), color("asb_cream"))
    kit.quad([(u, v, z_eave - 0.6) for u, v in reversed(_ring(eave))], color("asb_cream", 0.78))  # soffit
    kit.hip_roof(eave, z_eave, PORCH_RISE_M, color("pandal_tile", 0.92), overhang=0.0)
    cx, cy = south_to_xy((u0 + u1) / 2.0, (v0 + v1) / 2.0)  # white finial on the apex
    add_cylinder_vc(kit.bm, kit.col, cx, cy, z_eave + PORCH_RISE_M - 0.15, z_eave + PORCH_RISE_M + 0.9, 0.24, 0.03, 6,
                    color("asb_cream"), color("asb_cream"), offset_xyz=kit.offset)


def _court_garden(kit: Kit, terrain: Any) -> None:
    """Lawn with cross paths and a round central bed (trees are placed separately)."""
    cu0, cu1, cv0, cv1 = COURT
    z = terrain.sample(*south_to_xy((cu0 + cu1) / 2.0, (cv0 + cv1) / 2.0)) + 0.06
    kit.flat(COURT, z, color("lawn_green"))
    cu, cv = -46.8, 5.7
    kit.flat((cu - 1.1, cu + 1.1, cv0, cv1), z + 0.02, color("asb_paving"))
    kit.flat((cu0, cu1, cv - 1.1, cv + 1.1), z + 0.02, color("asb_paving"))
    bed = [(cu + COURT_BED_RADIUS_M * math.cos(i * math.pi / 4.0), cv + COURT_BED_RADIUS_M * math.sin(i * math.pi / 4.0))
           for i in range(8)]
    kit.polygon(bed, [], z + 0.05, color("asb_hedge"))
    kit.frustum_roof((cu - 1.0, cu + 1.0, cv - 0.8, cv + 0.8), (cu - 0.5, cu + 0.5, cv - 0.4, cv + 0.4), z + 0.05, z + 0.95,
                     color("asb_boulder"))
    kit.flat((cu - 0.5, cu + 0.5, cv - 0.4, cv + 0.4), z + 0.95, color("asb_boulder", 1.1))
