"""Agasthya Bhavanam: five-floor hostel of four stacked east-west wings around narrow light courts.

Plan traced from Esri World Imagery (zoom 18) registered onto the OSM outline (way/380829421): four
long wings stacked north to south, separated by three narrow planted light courts, all tied together
by a central north-south spine. Per the owner's ground photo the entrance is on the SOUTH side, facing
the road: a projecting entrance block with open balcony verandahs above a wide porch (salmon-pink
square columns, white slab with the blue "AGASTHYA BHAVANAM" board, terracotta hip roof), pink
sunshades over the ground-floor windows, and a paved stone forecourt between the hostel and the road
with marked car-parking bays west of the porch and a covered cycle stand east of it. A plain stair tower faces the Agastya/Gautama Mess on the north. Styling follows its sister hostel Vasishta Bhavanam (white stucco,
salmon-pink pilasters and floor bands, flat roofs with white parapets and a Mangalore-tile skirt),
reusing that module's facade, light-well and porch builders so the two read as one campus family.

Local frame: u = metres east along the north/south faces from the south-west corner, v = metres north.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

import config

from .facade_kit import Kit, Rect, color
from .vasishta_hero import BAND_M, FLOOR_STEP_M, FLOORS, FOUNDATION_M, PARAPET_M, _facade, _light_well, _porch

# OSM corners (lat, lon): south-west, south-east, north-west
_SW_LL = (10.9023238, 76.8958798)
_SE_LL = (10.902308, 76.8965557)
_NW_LL = (10.9027347, 76.8958691)


def _ll_xy(lat: float, lon: float) -> tuple[float, float]:
    x_east, z_south = config.latlon_to_local_xz(lat, lon)
    return (x_east, -z_south)


_ORIGIN_XY = _ll_xy(*_SW_LL)
_SE_XY = _ll_xy(*_SE_LL)
_NW_XY = _ll_xy(*_NW_LL)
ROTATION_RAD = math.atan2(_SE_XY[1] - _ORIGIN_XY[1], _SE_XY[0] - _ORIGIN_XY[0])
LENGTH_U = math.dist(_ORIGIN_XY, _SE_XY)  # ~74 m
DEPTH_V = math.dist(_ORIGIN_XY, _NW_XY)  # ~45 m

SPINE_U = (33.7, 37.4)  # central north-south spine (slightly west of centre, as imaged)
END_WALL_M = 1.5  # courts stop short of the east and west faces
# Light courts between the wings, as (distance from north face) ranges
_COURTS = ((10.5, 13.5), (20.0, 23.5), (30.0, 34.0))
WELLS: tuple[Rect, ...] = tuple(
    rect
    for d0, d1 in _COURTS
    for rect in (
        (END_WALL_M, SPINE_U[0], DEPTH_V - d1, DEPTH_V - d0),
        (SPINE_U[1], LENGTH_U - END_WALL_M, DEPTH_V - d1, DEPTH_V - d0),
    )
)
NORTH_TOWER: Rect = (27.8, 33.7, DEPTH_V - 7.0, DEPTH_V + 1.0)  # stair tower facing the Mess
ENTRANCE_BLOCK: Rect = (35.0, 43.0, -2.0, 6.0)  # lobby + stair with balcony verandahs, projects 2 m south
PORCH: Rect = (33.0, 45.0, -9.0, -2.0)  # 12 x 7 m, faces the road
BOARD_TEXT = "AGASTHYA BHAVANAM"
# Forecourt: paved from the south face to ~1.5 m short of the road kerb (road edge v at sample u's)
_ROAD_EDGE_V = ((-3.0, -26.0), (10.0, -24.0), (20.0, -20.7), (30.0, -20.0), (40.0, -18.8), (50.0, -17.5),
                (60.0, -16.3), (70.0, -14.4), (77.0, -13.0))
PARKING_DEPTH = 5.0
PARKING_BAY_W = 2.6
PARKING_ROWS = ((2.0, 31.0),)  # car bays west of the porch (u range)
_PARKED = {1: "#B0302A", 6: "#2D3E5C"}  # bay -> car colour (kept few: GLB size budget)
CYCLE_STAND: Rect = (47.0, 72.0, -6.8, -1.2)  # east of the porch, per the owner
CYCLE_Z_LOW, CYCLE_Z_HIGH = 2.3, 2.9  # mono-pitch sheet roof: low at the road side, high at the building
_BIKE_FRAMES = ("#B33A2E", "#2E5FA3", "#2B2B2B", "#3C8A4A", "#C9A227")


def to_xy(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(ROTATION_RAD), math.sin(ROTATION_RAD)
    return (_ORIGIN_XY[0] + u * ca - v * sa, _ORIGIN_XY[1] + u * sa + v * ca)


def normalize_agasthya_footprint_rings() -> list[list[tuple[float, float]]]:
    """Outline (CCW) with the south entrance block and north stair tower, light courts as clockwise holes."""
    tu0, tu1, _, tv1 = NORTH_TOWER
    su0, su1, sv0, _ = ENTRANCE_BLOCK
    outer = [(0.0, 0.0), (su0, 0.0), (su0, sv0), (su1, sv0), (su1, 0.0), (LENGTH_U, 0.0), (LENGTH_U, DEPTH_V),
             (tu1, DEPTH_V), (tu1, tv1), (tu0, tv1), (tu0, DEPTH_V), (0.0, DEPTH_V)]
    holes = [[(u0, v0), (u0, v1), (u1, v1), (u1, v0)] for u0, u1, v0, v1 in WELLS]
    return [[to_xy(*p) for p in outer]] + [[to_xy(*p) for p in hole] for hole in holes]


def build_agasthya(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Walls, light courts, flat roofs with tile skirts, entrance and stair towers, porch. Returns world verts."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    zs = [terrain.sample(*to_xy(LENGTH_U * i / 6.0, DEPTH_V * j / 4.0)) for i in range(7) for j in range(5)]
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + 0.2
    z_roof = z_floor + FLOORS * FLOOR_STEP_M + 0.3
    z_top = z_roof + PARAPET_M

    body: Rect = (0.0, LENGTH_U, 0.0, DEPTH_V)
    tu0, tu1 = NORTH_TOWER[0], NORTH_TOWER[1]
    eu0, eu1 = ENTRANCE_BLOCK[0], ENTRANCE_BLOCK[1]
    for a, b in ((0.0, tu0), (tu1, LENGTH_U)):
        _facade(kit, body, "n", a, b, z_bottom, z_floor, z_top)
    for a, b in ((0.0, eu0), (eu1, LENGTH_U)):
        _facade(kit, body, "s", a, b, z_bottom, z_floor, z_top)
    _facade(kit, body, "w", 0.0, DEPTH_V, z_bottom, z_floor, z_top, pilasters=False)
    _facade(kit, body, "e", 0.0, DEPTH_V, z_bottom, z_floor, z_top, pilasters=False)
    pink, tile = color("vasishta_pink"), color("vasishta_tile")
    kit.shade(body, "s", z_floor + 2.35, z_floor + 2.6, 0.6, pink)  # sunshades over the ground-floor windows

    for well in WELLS:
        _light_well(kit, well, z_floor, z_roof, z_top)
    holes = [[(w[0], w[2]), (w[0], w[3]), (w[1], w[3]), (w[1], w[2])] for w in WELLS]
    kit.polygon([(0.0, 0.0), (LENGTH_U, 0.0), (LENGTH_U, DEPTH_V), (0.0, DEPTH_V)], holes, z_roof,
                color("vasishta_roof"))
    for side in ("n", "s", "e", "w"):
        kit.shade(body, side, z_top - 0.55, z_top + 0.45, 1.1, tile)

    _tower(kit, NORTH_TOWER, "n", z_bottom, z_floor, z_top)
    _entrance_block(kit, z_bottom, z_floor, z_top)
    _porch(kit, PORCH, z_bottom, z_floor, BOARD_TEXT, front="s", column_rgba=pink)
    _forecourt(kit, terrain, z_floor)
    return kit.world_pts


def _entrance_block(kit: Kit, z_bottom: float, z_floor: float, z_top: float) -> None:
    """South entrance block: open balcony verandahs (dark recess + white railing) on every upper floor."""
    u0, u1, v0, v1 = ENTRANCE_BLOCK
    z_eave = z_top + FLOOR_STEP_M * 0.6
    _facade(kit, ENTRANCE_BLOCK, "e", v0, v1, z_bottom, z_floor, z_eave, pilasters=False)
    _facade(kit, ENTRANCE_BLOCK, "w", v0, v1, z_bottom, z_floor, z_eave, pilasters=False)
    white, pink = color("stucco_white"), color("vasishta_pink")
    shadow = (0.16, 0.17, 0.19, 1.0)  # shaded verandah recess
    kit.panel(ENTRANCE_BLOCK, "s", 0.0, u1 - u0, z_bottom, z_floor, color("sandstone_plinth"))
    kit.panel(ENTRANCE_BLOCK, "s", 0.0, u1 - u0, z_floor, z_eave, white)
    for level in range(1, FLOORS):  # verandahs above the porch
        za = z_floor + level * FLOOR_STEP_M
        kit.panel(ENTRANCE_BLOCK, "s", 0.6, u1 - u0 - 0.6, za + 0.15, za + FLOOR_STEP_M - 0.35, shadow, proud=0.02)
        kit.panel(ENTRANCE_BLOCK, "s", 0.6, u1 - u0 - 0.6, za + 0.15, za + 1.05, white, proud=0.25)
        kit.panel(ENTRANCE_BLOCK, "s", 0.0, u1 - u0, za - BAND_M, za, pink, proud=0.3)
    for d in (0.0, u1 - u0 - 0.45):  # pink corner piers, as in the photo
        kit.panel(ENTRANCE_BLOCK, "s", d, d + 0.45, z_floor, z_eave, pink, proud=0.32)
    kit.hip_roof(ENTRANCE_BLOCK, z_eave, 2.4, color("vasishta_tile"), overhang=0.7)


def _road_v(u: float) -> float:
    pts = _ROAD_EDGE_V
    for (ua, va), (ub, vb) in zip(pts, pts[1:]):
        if ua <= u <= ub:
            return va + (vb - va) * (u - ua) / (ub - ua)
    return pts[0][1] if u < pts[0][0] else pts[-1][1]


def _forecourt_outline() -> list[tuple[float, float]]:
    """Forecourt polygon (local u, v, counter-clockwise): south face to 1.5 m short of the road kerb."""
    us = [p[0] for p in _ROAD_EDGE_V]
    outline = [(us[0], 0.0)] + [(u, _road_v(u) + 1.5) for u in us] + [(us[-1], 0.0)]
    return outline[::-1] if _signed_area(outline) < 0 else outline


def forecourt_ring() -> list[tuple[float, float]]:
    """Forecourt in Blender XY, registered as a solid collider so trees are not scattered on the paving."""
    return [to_xy(u, v) for u, v in _forecourt_outline()]


def _forecourt(kit: Kit, terrain: Any, z_floor: float) -> None:
    """Paved stone forecourt to the road, marked parking bays along the facade, a few parked cars."""
    z = z_floor - 0.15
    us = [p[0] for p in _ROAD_EDGE_V]
    edge = [(u, _road_v(u) + 1.5) for u in us]
    kit.polygon(_forecourt_outline(), [], z, color("forecourt_stone"))
    zs = [terrain.sample(*to_xy(u, v)) for u, v in edge]
    for (ua, va), (ub, vb) in zip(edge, edge[1:]):  # low kerb/skirt down to the ground along the road side
        kit.quad([(ua, va, min(zs) - 0.6), (ub, vb, min(zs) - 0.6), (ub, vb, z), (ua, va, z)],
                 color("sandstone_plinth"))
    line = color("stucco_white")
    zl = z + 0.18  # clear of the GLB's ~9 cm height quantisation
    bay = 0
    for u0, u1 in PARKING_ROWS:
        n = int((u1 - u0) // PARKING_BAY_W)
        for k in range(n + 1):
            u = u0 + k * PARKING_BAY_W
            kit.flat((u - 0.06, u + 0.06, -1.0 - PARKING_DEPTH, -1.0), zl, line)
        kit.flat((u0, u0 + n * PARKING_BAY_W, -1.0 - PARKING_DEPTH - 0.12, -1.0 - PARKING_DEPTH), zl, line)
        for k in range(n):
            bay += 1
            if bay in _PARKED:
                _car(kit, u0 + (k + 0.5) * PARKING_BAY_W, -1.0 - PARKING_DEPTH / 2, z, _PARKED[bay])
    _cycle_stand(kit, z)


def _cycle_stand(kit: Kit, z: float) -> None:
    """Covered cycle stand: slim posts, blue sheet roof, a rack rail and bicycles parked across it."""
    from .geom_helpers import add_tri_vc, srgb_hex_to_linear_rgba

    u0, u1, v0, v1 = CYCLE_STAND
    post = srgb_hex_to_linear_rgba("#5E656B")
    roof = srgb_hex_to_linear_rgba("#4F7FA6")
    tyre = srgb_hex_to_linear_rgba("#1F2226")
    n_bays = 4
    for k in range(n_bays + 1):
        u = u0 + 0.2 + k * (u1 - u0 - 0.4) / n_bays
        for v, h in ((v0 + 0.2, CYCLE_Z_LOW), (v1 - 0.2, CYCLE_Z_HIGH)):
            kit.box((u - 0.05, u + 0.05, v - 0.05, v + 0.05), z, z + h, post)
    top = [(u0 - 0.4, v0 - 0.4, z + CYCLE_Z_LOW), (u1 + 0.4, v0 - 0.4, z + CYCLE_Z_LOW),
           (u1 + 0.4, v1 + 0.4, z + CYCLE_Z_HIGH), (u0 - 0.4, v1 + 0.4, z + CYCLE_Z_HIGH)]
    kit.quad(top, roof)
    kit.quad(top[::-1], tuple(c * 0.7 for c in roof[:3]) + (1.0,))  # underside
    vm = (v0 + v1) / 2.0
    kit.box((u0 + 0.6, u1 - 0.6, vm - 0.03, vm + 0.03), z + 0.45, z + 0.55, post)

    def tri(a: tuple[float, float, float], b: tuple[float, float, float], c: tuple[float, float, float], rgba) -> None:
        va, vb, vc = kit.vert(*a), kit.vert(*b), kit.vert(*c)
        add_tri_vc(kit.bm, kit.col, (va, vb, vc), rgba)
        add_tri_vc(kit.bm, kit.col, (va, vc, vb), rgba)  # double-sided

    n = int((u1 - u0 - 1.0) // 1.3)
    for i in range(n):
        if (i * 7) % 10 < 3:
            continue  # about a third of the slots empty
        u = u0 + 0.8 + i * 1.3
        frame = srgb_hex_to_linear_rgba(_BIKE_FRAMES[i % len(_BIKE_FRAMES)])
        for dv in (-0.55, 0.55):  # wheels as double-sided diamonds in the bike's plane (GLB size budget)
            w = vm + dv
            dia = [(u, w - 0.34, z + 0.34), (u, w, z), (u, w + 0.34, z + 0.34), (u, w, z + 0.68)]
            kit.quad(dia, tyre)
            kit.quad(dia[::-1], tyre)
        tri((u, vm - 0.55, z + 0.34), (u, vm + 0.55, z + 0.34), (u, vm - 0.2, z + 0.92), frame)
        bar = [(u - 0.25, vm + 0.45, z + 0.34), (u + 0.25, vm + 0.45, z + 0.34),
               (u + 0.25, vm + 0.45, z + 1.0), (u - 0.25, vm + 0.45, z + 1.0)]
        kit.quad(bar, tyre)  # handlebar post as a double-sided plane (GLB size budget)
        kit.quad(bar[::-1], tyre)


def _signed_area(pts: list[tuple[float, float]]) -> float:
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))


def _car(kit: Kit, u: float, v: float, z: float, hex_color: str) -> None:
    """Low-poly hatchback parked nose-in toward the building (dark tyre band, body, glass cabin)."""
    from .geom_helpers import srgb_hex_to_linear_rgba

    body = srgb_hex_to_linear_rgba(hex_color)
    dark = (0.03, 0.03, 0.035, 1.0)
    kit.box((u - 0.82, u + 0.82, v - 1.95, v + 1.95), z, z + 0.42, dark)
    kit.box((u - 0.85, u + 0.85, v - 2.0, v + 2.0), z + 0.42, z + 0.95, body)
    kit.box((u - 0.72, u + 0.72, v - 1.1, v + 1.2), z + 0.95, z + 1.45, (0.12, 0.15, 0.18, 1.0))


def _tower(kit: Kit, rect: Rect, front: str, z_bottom: float, z_floor: float, z_top: float) -> None:
    """Stair/entrance block one storey above the roofline with a tile sunshade and a hip roof."""
    u0, u1, v0, v1 = rect
    z_eave = z_top + FLOOR_STEP_M * 0.6
    _facade(kit, rect, front, u0, u1, z_bottom, z_floor, z_eave, pitch=3.0)
    _facade(kit, rect, "e", v0, v1, z_bottom, z_floor, z_eave, pilasters=False)
    _facade(kit, rect, "w", v0, v1, z_bottom, z_floor, z_eave, pilasters=False)
    tile = color("vasishta_tile")
    z_mid = z_floor + 3 * FLOOR_STEP_M
    kit.shade(rect, front, z_mid - 0.55, z_mid + 0.05, 1.0, tile)
    kit.hip_roof(rect, z_eave, 2.4, tile, overhang=0.7)
