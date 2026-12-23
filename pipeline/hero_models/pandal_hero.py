"""Amrita Pandal: a long open-sided convocation shed (previously mapped as a courtyard "Auditorium").

West side and south porch follow the owner's photos and videos (Dec 2026): a two-storey verandah range faces the
lamp-post plaza. Roof plan from the Google z20 satellite, west to east: a red lean-to crossed by 1.5 m white stripes every
5.8 m (u 23..33.7), a grey metal slope (to u 41) and the white gabled main roof (ridge near u 50, east
edge u 58.6), with a small entrance block at the south end. Inside (Maps photos, Aug 2017) it is a steel-truss
shed with white columns and a red-draped stage. Elsewhere the walls follow the campus-tour video: cream gridded low walls,
orange-red column bases and pale pillars around a shaded interior.
Local frame: `campus_frame.south_to_xy`.
"""

from __future__ import annotations

from typing import Any

import bmesh

from campus_frame import south_to_xy

from .facade_kit import Kit, Rect, color
from .geom_helpers import add_cylinder_vc

WEST_U, LEAN_U, HALL_U, EAST_U = 23.0, 33.7, 41.0, 58.6
SOUTH_V, NORTH_V = -45.0, 45.0
ENTRANCE: Rect = (36.0, 50.0, -50.0, -45.0)
PORCH_V = -48.5  # front of the south-west verandah porch
FOOTPRINT: tuple[tuple[float, float], ...] = (
    (WEST_U, PORCH_V), (36.0, PORCH_V), (36.0, -50.0), (50.0, -50.0), (50.0, SOUTH_V), (EAST_U, SOUTH_V),
    (EAST_U, NORTH_V), (WEST_U, NORTH_V),
)
# Heights above the floor
LEAN_EAVE_M, METAL_LOW_M, HALL_EAVE_M, RIDGE_M = 6.6, 7.2, 7.8, 10.4
ROOF_OVERHANG_M = 0.8
BAY_M = 5.0
STRIPE_PITCH_M, STRIPE_WIDTH_M = 5.8, 1.5
WALL_GRID_M = 1.25
PILLAR_M = 0.34
# Two-storey verandah range along the west side, facing the lamp-post plaza (owner's photos and videos, Dec 2026)
RANGE_V_N = 6.0          # it runs from the south end to about here; north of it the shed wall stays open
ROOM_U = 25.6            # front wall of the rooms, set back behind the verandah
VERANDAH_FLOOR_M = 0.45
RANGE_BAY_M = 3.64
DOOR_AXIS_V = -24.0      # centre line of the plaza


def normalize_pandal_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[south_to_xy(*p) for p in FOOTPRINT]]


def build_pandal(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build walls, the three roof strips, the south entrance and the west ramp. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=south_to_xy)
    zs = [terrain.sample(*south_to_xy(*p)) for p in (*FOOTPRINT, (40.0, 0.0))]
    z_bottom, z_floor = min(zs) - 1.5, max(zs) + 0.25

    _long_walls(kit, z_bottom, z_floor)
    _end_walls(kit, z_bottom, z_floor)
    _roofs(kit, z_floor)
    _south_entrance(kit, z_bottom, z_floor)
    _verandah_range(kit, z_bottom, z_floor)
    _south_porch(kit, z_bottom, z_floor)
    kit.flat((WEST_U - 2.0, EAST_U + 0.5, NORTH_V, NORTH_V + 3.0), z_floor - 0.1, color("pandal_paving"))
    return kit.world_pts


def _bay_edges(a: float, b: float) -> list[float]:
    count = max(1, round((b - a) / BAY_M))
    return [a + (b - a) * i / count for i in range(count + 1)]


def _wall_run(
    kit: Kit, a: tuple[float, float], b: tuple[float, float], z_bottom: float, z_floor: float, eave: float,
    drape: bool = False,
) -> None:
    """Shaded interior above a low cream wall, divided by slim white steel columns. The stage (north) end carries
    the red drape seen in the convocation footage."""
    length = abs(b[0] - a[0]) + abs(b[1] - a[1])
    kit.strip(a, b, 0.0, length, z_bottom, z_floor + 1.0, color("mba_white"))
    kit.strip(a, b, 0.0, length, z_floor + 1.0, z_floor + 1.14, color("mba_stripe"), proud=0.05)
    kit.strip(a, b, 0.0, length, z_floor + 1.14, z_floor + eave, color("pandal_drape" if drape else "pandal_shadow"))
    g = WALL_GRID_M
    while g < length:
        kit.strip(a, b, g - 0.025, g + 0.025, z_floor + 0.08, z_floor + 0.96, color("pandal_ridge", 0.8), proud=0.02)
        g += WALL_GRID_M
    for d in _bay_edges(PILLAR_M / 2.0, length - PILLAR_M / 2.0):
        d0, d1 = d - PILLAR_M / 2.0, d + PILLAR_M / 2.0
        kit.strip(a, b, d0, d1, z_floor, z_floor + eave, color("pandal_pillar"), proud=0.14)


def _long_walls(kit: Kit, z_bottom: float, z_floor: float) -> None:
    _wall_run(kit, (WEST_U, NORTH_V), (WEST_U, RANGE_V_N), z_bottom, z_floor, LEAN_EAVE_M)
    _wall_run(kit, (EAST_U, SOUTH_V), (EAST_U, NORTH_V), z_bottom, z_floor, HALL_EAVE_M)


def _roof_profile() -> list[tuple[float, float]]:
    """(u, height) across the shed, west to east."""
    return [
        (WEST_U, LEAN_EAVE_M), (LEAN_U, METAL_LOW_M), (HALL_U, HALL_EAVE_M),
        ((HALL_U + EAST_U) / 2.0, RIDGE_M), (EAST_U, HALL_EAVE_M),
    ]


def _end_walls(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """North and south walls closed up to the roof profile."""
    for v, flip in ((NORTH_V, True), (SOUTH_V, False)):
        a, b = ((EAST_U, v), (WEST_U, v)) if flip else ((WEST_U, v), (EAST_U, v))
        if flip:
            _wall_run(kit, a, b, z_bottom, z_floor, LEAN_EAVE_M, drape=True)
        else:
            width = EAST_U - WEST_U
            kit.strip(a, b, 0.0, width, z_bottom, z_floor + 4.0, color("pandal_wall"))
            kit.strip(a, b, 0.0, width, z_floor + 4.0, z_floor + LEAN_EAVE_M, color("pandal_block"))
            kit.strip(a, b, 0.0, width, z_floor + 3.85, z_floor + 4.0, color("pandal_salmon"), proud=0.12)
        profile = _roof_profile()
        for (u0, h0), (u1, h1) in zip(profile, profile[1:]):
            pts = [(u0, v, z_floor + LEAN_EAVE_M), (u1, v, z_floor + LEAN_EAVE_M),
                   (u1, v, z_floor + h1), (u0, v, z_floor + h0)]
            if flip:
                pts = [pts[1], pts[0], pts[3], pts[2]]
            kit.quad(pts, color("pandal_band" if flip else "pandal_block"))


def _slope(kit: Kit, u0: float, h0: float, u1: float, h1: float, v0: float, v1: float, z: float, key: str) -> None:
    kit.quad([(u0, v0, z + h0), (u1, v0, z + h1), (u1, v1, z + h1), (u0, v1, z + h0)], color(key))


def _roofs(kit: Kit, z_floor: float) -> None:
    v0, v1 = SOUTH_V - ROOF_OVERHANG_M, NORTH_V + ROOF_OVERHANG_M
    z = z_floor + 0.04
    count = max(1, round((v1 - v0) / STRIPE_PITCH_M))
    pitch = (v1 - v0) / count
    for i in range(count):
        lo = v0 + i * pitch
        white_lo = lo + pitch - STRIPE_WIDTH_M
        hi = lo + pitch
        for a, b, key in ((lo, white_lo, "pandal_red"), (white_lo, hi, "pandal_band")):
            # over the verandah range the lean-to starts at the rooms' wall, so the lower tiled roof shows
            for s0, s1, low_u in ((a, min(b, RANGE_V_N), ROOM_U - 0.6), (max(a, RANGE_V_N), b, WEST_U - ROOF_OVERHANG_M)):
                if s1 - s0 > 0.05:
                    _slope(kit, low_u, LEAN_EAVE_M - 0.12, LEAN_U, METAL_LOW_M, s0, s1, z, key)
    _slope(kit, LEAN_U, METAL_LOW_M, HALL_U, HALL_EAVE_M, v0, v1, z, "pandal_metal")
    ridge_u = (HALL_U + EAST_U) / 2.0
    _slope(kit, HALL_U, HALL_EAVE_M, ridge_u, RIDGE_M, v0, v1, z, "pandal_roof")
    _slope(kit, ridge_u, RIDGE_M, EAST_U + ROOF_OVERHANG_M, HALL_EAVE_M - 0.2, v0, v1, z, "pandal_roof")
    _slope(kit, ridge_u - 0.35, RIDGE_M + 0.08, ridge_u + 0.35, RIDGE_M + 0.08, v0, v1, z, "pandal_ridge")
    # translucent roof sheets between the purlins: pale strips across both gable slopes (convocation footage)
    def _h_at(u: float) -> float:
        prof = _roof_profile()
        for (ua, ha), (ub, hb) in zip(prof, prof[1:]):
            if ua <= u <= ub:
                return ha + (hb - ha) * (u - ua) / (ub - ua)
        return prof[-1][1]
    for ua in (HALL_U + 3.2, HALL_U + 6.4, ridge_u + 2.4, ridge_u + 5.2):
        ub = ua + 0.9
        _slope_pts = [(ua, v0 + 1.2), (ub, v0 + 1.2), (ub, v1 - 1.2), (ua, v1 - 1.2)]
        kit.quad([(u, v, z + _h_at(u) + 0.09) for u, v in _slope_pts], color("pandal_clear"))
    # long translucent skylight strip where the metal slope meets the gable, bright against the corrugated sheets
    _slope(kit, HALL_U - 0.25, HALL_EAVE_M + 0.03, HALL_U + 0.9, HALL_EAVE_M + 0.03 + 0.9 * (RIDGE_M - HALL_EAVE_M) / (ridge_u - HALL_U),
           v0 + 1.0, v1 - 1.0, z, "pandal_band")


def _south_entrance(kit: Kit, z_bottom: float, z_floor: float) -> None:
    u0, u1, v0, _ = ENTRANCE
    kit.box(ENTRANCE, z_bottom, z_floor + 3.2, color("pandal_pillar"), color("pandal_metal"))
    kit.panel(ENTRANCE, "s", 4.5, 9.5, z_floor, z_floor + 2.7, color("pandal_shadow"), proud=0.08)
    for d0 in (1.2, 11.0):
        kit.window(ENTRANCE, "s", d0, d0 + 1.8, z_floor + 1.0, z_floor + 2.4)
    kit.flat((u1 + 0.5, EAST_U, v0 - 1.0, SOUTH_V - 0.2), z_floor - 0.1, color("pandal_paving"))


def _verandah_range(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Rooms behind a raised verandah: white parapet with black iron panels, salmon columns, a terracotta
    tiled roof over the walkway and a low upper storey with small louvred vents."""
    v_s, v_n = SOUTH_V, RANGE_V_N
    zf = z_floor + VERANDAH_FLOOR_M
    count = round((v_n - v_s) / RANGE_BAY_M)
    bay = (v_n - v_s) / count
    door_bays = {int((DOOR_AXIS_V - v_s) / bay), 1, count - 3}
    a, b = (ROOM_U, v_n), (ROOM_U, v_s)          # rooms' wall, facing west
    fa, fb = (WEST_U, v_n), (WEST_U, v_s)        # parapet line
    length = v_n - v_s
    kit.strip(a, b, 0.0, length, z_bottom, z_floor + LEAN_EAVE_M, color("pandal_wall"))
    kit.flat((WEST_U, ROOM_U, v_s, v_n), zf, color("pandal_floor"))
    for i in range(count):
        d0, d1 = i * bay, (i + 1) * bay           # measured from the north end
        k = count - 1 - i                         # bay number from the south
        mid = (d0 + d1) / 2.0
        if k in door_bays:
            kit.strip(a, b, mid - 0.85, mid + 0.85, zf, zf + 2.45, color("pandal_timber"), proud=0.06)
            kit.strip(a, b, mid - 0.03, mid + 0.03, zf, zf + 2.45, color("pandal_grille"), proud=0.08)
            kit.strip(fa, fb, d0, d0 + 0.5, z_bottom, zf, color("pandal_wall"))
            kit.strip(fa, fb, d1 - 0.5, d1, z_bottom, zf, color("pandal_wall"))
            for step, rise in enumerate((0.15, 0.30)):
                u_front = WEST_U - 0.8 + 0.4 * step
                vc = v_n - mid
                kit.box((u_front, WEST_U + 0.05, vc - 1.3, vc + 1.3), z_bottom, z_floor + rise,
                        color("mba_granite"), color("mba_granite", 1.1))
        else:
            kit.strip(fa, fb, d0, d1, z_bottom, zf + 0.72, color("pandal_wall"))
            kit.box((WEST_U - 0.1, WEST_U + 0.36, v_n - d1, v_n - d0), zf + 0.62, zf + 0.76, color("pandal_wall"))
            kit.strip(fa, fb, mid - 0.45, mid + 0.45, zf + 0.0, zf + 0.54, color("pandal_grille"), proud=0.03)
            for dv in (-1.15, 1.15):  # salmon medallion either side of the iron panel
                low, high, half = zf - 0.1, zf + 0.56, 0.12
                kit.quad([(WEST_U - 0.04, v_n - mid - dv, low), (WEST_U - 0.04, v_n - mid - dv - half, (low + high) / 2.0),
                          (WEST_U - 0.04, v_n - mid - dv, high), (WEST_U - 0.04, v_n - mid - dv + half, (low + high) / 2.0)],
                         color("pandal_salmon"))
            kit.strip_window(a, b, mid - 0.95, mid + 0.95, zf + 0.95, zf + 2.25, proud=0.06)
        for dv in (-0.55, 0.55):                  # louvred vents upstairs
            kit.strip(a, b, mid + dv - 0.32, mid + dv + 0.32, z_floor + 5.0, z_floor + 5.6,
                      color("pandal_grille"), proud=0.05)
    for i in range(count + 1):
        d = min(length - 0.18, max(0.18, i * bay))
        v = v_n - d
        kit.strip(a, b, d - 0.18, d + 0.18, zf, z_floor + LEAN_EAVE_M - 0.1, color("pandal_salmon"), proud=0.1)
        _column(kit, WEST_U + 0.18, v, zf + 0.72, z_floor + 3.32)
    # tiled roof over the walkway (terracotta outside, grey sheet underneath) with a darker eave
    out_u, z_low, z_high = WEST_U - 0.55, z_floor + 3.32, z_floor + 4.05
    kit.quad([(out_u, v_n, z_low), (out_u, v_s, z_low), (ROOM_U, v_s, z_high), (ROOM_U, v_n, z_high)],
             color("pandal_tile"))
    kit.quad([(out_u, v_s, z_low - 0.06), (out_u, v_n, z_low - 0.06), (ROOM_U, v_n, z_high - 0.06),
              (ROOM_U, v_s, z_high - 0.06)], color("pandal_metal", 0.9))
    kit.strip((out_u, v_n), (out_u, v_s), 0.0, length, z_low - 0.14, z_low + 0.04, color("pandal_tile", 0.75))
    for v, flip in ((v_s, False), (v_n, True)):   # close the ends
        pts = [(out_u, v, z_low), (ROOM_U, v, z_low), (ROOM_U, v, z_high)]
        kit.tri(pts[::-1] if flip else pts, color("pandal_wall"))


def _column(kit: Kit, u: float, v: float, z0: float, z1: float) -> None:
    """Round salmon column on a square block, with a flared capital under the eave."""
    x, y = kit.to_xy(u, v)
    rgb = color("pandal_salmon")
    kit.box((u - 0.21, u + 0.21, v - 0.21, v + 0.21), z0 - 0.72, z0 + 0.1, color("pandal_wall"))
    add_cylinder_vc(kit.bm, kit.col, x, y, z0 + 0.1, z1 - 0.32, 0.17, 0.14, 8, rgb, rgb, offset_xyz=kit.offset)
    kit.frustum_roof((u - 0.14, u + 0.14, v - 0.14, v + 0.14), (u - 0.24, u + 0.24, v - 0.24, v + 0.24),
                     z1 - 0.34, z1 - 0.1, color("pandal_salmon", 1.1))
    kit.box((u - 0.25, u + 0.25, v - 0.25, v + 0.25), z1 - 0.1, z1 + 0.02, color("pandal_salmon", 1.1))


def _south_porch(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Single-storey verandah porch across the south-west corner, with a door and windows behind it."""
    u0, u1 = WEST_U, 36.0
    zf = z_floor + VERANDAH_FLOOR_M
    a, b = (u0, SOUTH_V), (u1, SOUTH_V)
    for d in (2.2, 9.0):
        kit.strip_window(a, b, d, d + 1.9, zf + 0.95, zf + 2.25, proud=0.16)
    kit.strip(a, b, 5.4, 7.2, zf, zf + 2.45, color("pandal_timber"), proud=0.16)
    kit.flat((u0, u1, PORCH_V, SOUTH_V), zf, color("pandal_floor"))
    pa, pb = (u0, PORCH_V), (u1, PORCH_V)
    for d0, d1 in ((0.0, 5.0), (7.6, u1 - u0)):
        kit.strip(pa, pb, d0, d1, z_bottom, zf + 0.72, color("pandal_wall"))
        mid = (d0 + d1) / 2.0
        kit.strip(pa, pb, mid - 1.6, mid - 0.2, zf + 0.04, zf + 0.54, color("pandal_grille"), proud=0.03)
        kit.strip(pa, pb, mid + 0.2, mid + 1.6, zf + 0.04, zf + 0.54, color("pandal_grille"), proud=0.03)
    for d in (0.2, 5.0, 7.6, u1 - u0 - 0.2):
        u = u0 + d
        _column(kit, u, PORCH_V + 0.18, zf + 0.72, z_floor + 3.32)
    out_v, z_low, z_high = PORCH_V - 0.55, z_floor + 3.32, z_floor + 3.85
    kit.quad([(u0 - 0.55, out_v, z_low), (u1, out_v, z_low), (u1, SOUTH_V, z_high), (u0 - 0.55, SOUTH_V, z_high)],
             color("pandal_tile"))
    kit.quad([(u1, out_v, z_low - 0.06), (u0 - 0.55, out_v, z_low - 0.06), (u0 - 0.55, SOUTH_V, z_high - 0.06),
              (u1, SOUTH_V, z_high - 0.06)], color("pandal_metal", 0.9))
    kit.strip((u0 - 0.55, out_v), (u1, out_v), 0.0, u1 - u0 + 0.55, z_low - 0.14, z_low + 0.04,
              color("pandal_tile", 0.75))
