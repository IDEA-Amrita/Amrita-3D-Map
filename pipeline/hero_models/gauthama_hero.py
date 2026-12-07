"""Gauthama Bhavanam: five-floor hostel of eight stacked east-west wings, styled from the owner's photo.

Plan read from Esri World Imagery (zoom 18, west half; the east half is assumed to mirror it) registered
onto the OSM outline (way/380829420): eight long wings stacked north to south and split by a central
north-south spine, with seven courts between them that alternate between wide planted courts, lined
with white balconies whose parapets read as a sawtooth from above, and narrow plain light courts. A
larger planted courtyard opens east of the spine near the middle, and the north-east corner is notched.

Unlike its white sister hostels, the main block is salmon pink with white balconies and trim. The
entrance (south side, middle, on the night-canteen road) is a two-storey white annex in front of the
main block, with horizontal grooves on its parapet, two salmon-pink bays (the left one holding the door,
steps and the blue "GAUTHAMA BHAVANAM" board) and a rounded white stair tower rising behind it. Per the
owner, cars park on both sides of that road: a nose-in lot between Gauthama and the road east of the
annex (west of it is the night canteen's plaza), and a row of bays along the far side facing the annex.

Local frame: u = metres east along the south face from the south-west corner, v = metres north.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

import config

from .facade_kit import Kit, Rect, color, edge_of, side_length
from .vasishta_hero import FLOOR_STEP_M, FLOORS, FOUNDATION_M, PARAPET_M, _cap, _facade, _name_board

# OSM corners (lat, lon)
_SW_LL = (10.9023923, 76.8967757)
_SE_LL = (10.9023817, 76.8975589)
_NW_LL = (10.903214, 76.8967703)
_NE_INNER_LL = (10.9031139, 76.8975535)  # east part's north edge (the notch)
_NOTCH_LL = (10.9031982, 76.8971941)  # notch corner


def _ll_xy(lat: float, lon: float) -> tuple[float, float]:
    x_east, z_south = config.latlon_to_local_xz(lat, lon)
    return (x_east, -z_south)


_ORIGIN_XY = _ll_xy(*_SW_LL)
_SE_XY = _ll_xy(*_SE_LL)
ROTATION_RAD = math.atan2(_SE_XY[1] - _ORIGIN_XY[1], _SE_XY[0] - _ORIGIN_XY[0])


def _uv(lat: float, lon: float) -> tuple[float, float]:
    x, y = _ll_xy(lat, lon)
    dx, dy = x - _ORIGIN_XY[0], y - _ORIGIN_XY[1]
    ca, sa = math.cos(ROTATION_RAD), math.sin(ROTATION_RAD)
    return (dx * ca + dy * sa, -dx * sa + dy * ca)


LENGTH_U = math.dist(_ORIGIN_XY, _SE_XY)  # ~86 m
DEPTH_V = _uv(*_NW_LL)[1]  # ~91 m (west part)
NOTCH_U = _uv(*_NOTCH_LL)[0]  # ~46 m: east of this the north edge steps back
EAST_TOP_V = _uv(*_NE_INNER_LL)[1]  # ~82 m

SPINE_U = (40.5, 44.0)
EDGE_M = 1.5  # courts stop short of the outer walls
# Courts as (distance from the west part's north face): "z" = wide planted court lined with balconies
_COURTS = (("a", 7.0, 12.5), ("z", 18.0, 26.0), ("a", 31.0, 37.0), ("z", 43.0, 53.0),
           ("a", 57.0, 63.0), ("z", 68.5, 77.0), ("a", 80.5, 85.5))
COURTYARD: Rect = (45.5, 58.5, DEPTH_V - 49.0, DEPTH_V - 30.5)  # larger planted court east of the spine
EAST_SPLIT_U = 60.0  # east of the courtyard, the two courts it replaces continue to the east wall


def _wells() -> list[tuple[str, Rect]]:
    out: list[tuple[str, Rect]] = []
    for kind, d0, d1 in _COURTS:
        v0, v1 = DEPTH_V - d1, DEPTH_V - d0
        out.append((kind, (EDGE_M, SPINE_U[0], v0, v1)))  # west half
        if v1 > EAST_TOP_V - EDGE_M:
            continue  # the notched north-east corner has no wing here
        east_u0 = EAST_SPLIT_U if v0 < COURTYARD[3] and v1 > COURTYARD[2] else SPINE_U[1] + EDGE_M
        out.append((kind, (east_u0, LENGTH_U - EDGE_M, v0, v1)))
    out.append(("z", COURTYARD))
    return out


WELLS = _wells()
ANNEX: Rect = (30.0, 55.0, -8.0, 0.0)  # two-storey entrance annex in front of the south face
ANNEX_BAYS = ((37.5, 40.5), (46.5, 49.0))  # salmon-pink entrance bays; the door is in the first
STAIR_TOWER = (27.0, 2.8, 2.6)  # (u, v, radius): rounded white stair tower behind the annex's west end
BOARD_TEXT = "GAUTHAMA BHAVANAM"
# The road south of Gauthama runs at a slight angle to it (kerbs sampled from roads_merged.json)
ROAD_SLOPE, ROAD_N0, ROAD_W = 0.16, -20.1, 4.75
LOT_NEAR_U = (57.0, 80.0)  # Gauthama side, east of the annex
LOT_FAR_U = (27.5, 58.0)  # across the road, centred on the entrance annex (half-length row, per the owner)
BAY_W, BAY_D = 2.6, 5.0
_CARS_NEAR = {1: "#2D3E5C", 4: "#B0302A"}  # kept few: GLB size budget
_CARS_FAR = {3: "#2B2B2B", 6: "#E3E3E0"}


def _road_n(u: float) -> float:
    return ROAD_N0 + ROAD_SLOPE * u


def _lot_outlines() -> list[list[tuple[float, float]]]:
    """Paved lots (local u, v, counter-clockwise): near side up to the wall, far side 6.5 m deep."""
    n0, n1 = LOT_NEAR_U
    near = [(n0, _road_n(n0) + 0.5), (n1, _road_n(n1) + 0.5), (n1, 0.0), (n0, 0.0)]
    f0, f1 = LOT_FAR_U
    s = lambda u: _road_n(u) - ROAD_W  # noqa: E731
    far = [(f0, s(f0) - 6.9), (f1, s(f1) - 6.9), (f1, s(f1) - 0.4), (f0, s(f0) - 0.4)]
    return [near, far]


def parking_rings() -> list[list[tuple[float, float]]]:
    """Lots in Blender XY, registered as solid colliders so trees are not scattered on them."""
    return [[to_xy(u, v) for u, v in ring] for ring in _lot_outlines()]


def to_xy(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(ROTATION_RAD), math.sin(ROTATION_RAD)
    return (_ORIGIN_XY[0] + u * ca - v * sa, _ORIGIN_XY[1] + u * sa + v * ca)


def _outline() -> list[tuple[float, float]]:
    return [(0.0, 0.0), (LENGTH_U, 0.0), (LENGTH_U, EAST_TOP_V), (NOTCH_U, EAST_TOP_V), (NOTCH_U, DEPTH_V),
            (0.0, DEPTH_V)]


def normalize_gauthama_footprint_rings() -> list[list[tuple[float, float]]]:
    """Notched outline with the entrance annex (CCW); courts as clockwise holes."""
    a0, a1, av0, _ = ANNEX
    outer = [(0.0, 0.0), (a0, 0.0), (a0, av0), (a1, av0), (a1, 0.0)] + _outline()[1:]
    holes = [[(u0, v0), (u0, v1), (u1, v1), (u1, v0)] for _, (u0, u1, v0, v1) in WELLS]
    return [[to_xy(*p) for p in outer]] + [[to_xy(*p) for p in hole] for hole in holes]


def build_gauthama(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Pink main block, courts, flat roof with tile skirt, entrance annex and stair tower. Returns world verts."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    zs = [terrain.sample(*to_xy(LENGTH_U * i / 6.0, DEPTH_V * j / 6.0)) for i in range(7) for j in range(7)]
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + 0.2
    z_roof = z_floor + FLOORS * FLOOR_STEP_M + 0.3
    z_top = z_roof + PARAPET_M
    pal = {"wall": "gauthama_pink", "trim": "gauthama_white"}

    west: Rect = (0.0, NOTCH_U, 0.0, DEPTH_V)
    east: Rect = (NOTCH_U, LENGTH_U, 0.0, EAST_TOP_V)
    body: Rect = (0.0, LENGTH_U, 0.0, EAST_TOP_V)
    _facade(kit, body, "s", 0.0, LENGTH_U, z_bottom, z_floor, z_top, **pal)
    _facade(kit, body, "e", 0.0, EAST_TOP_V, z_bottom, z_floor, z_top, pilasters=False, **pal)
    _facade(kit, east, "n", NOTCH_U, LENGTH_U, z_bottom, z_floor, z_top, **pal)
    _facade(kit, west, "e", EAST_TOP_V, DEPTH_V, z_bottom, z_floor, z_top, pilasters=False, **pal)
    _facade(kit, west, "n", 0.0, NOTCH_U, z_bottom, z_floor, z_top, **pal)
    _facade(kit, west, "w", 0.0, DEPTH_V, z_bottom, z_floor, z_top, pilasters=False, **pal)

    for kind, well in WELLS:
        _court(kit, well, kind, z_floor, z_top)
    holes = [[(w[0], w[2]), (w[0], w[3]), (w[1], w[3]), (w[1], w[2])] for _, w in WELLS]
    kit.polygon(_outline(), holes, z_roof, color("vasishta_roof"))
    tile = color("vasishta_tile")
    for rect, side in ((body, "s"), (body, "e"), (east, "n"), (west, "n"), (west, "w")):
        kit.shade(rect, side, z_top - 0.55, z_top + 0.45, 1.1, tile)

    _annex(kit, z_bottom, z_floor)
    _stair_tower(kit, z_floor, z_top)
    _parking(kit, terrain)
    return kit.world_pts


def _parking(kit: Kit, terrain: Any) -> None:
    """Two paved lots with white bay lines (lifted clear of height quantisation) and a few parked cars.

    Each lot is built in level sections of a few bays that step with the ground, so none is buried.
    """
    from .agasthya_hero import _car

    stone, line, kerb = color("forecourt_stone"), color("stucco_white"), color("sandstone_plinth")
    sections = 4  # bays per level section

    def section(ring: list[tuple[float, float]]) -> float:
        us, vs = [p[0] for p in ring], [p[1] for p in ring]
        samples = [terrain.sample(*to_xy(min(us) + (max(us) - min(us)) * i / 3, min(vs) + (max(vs) - min(vs)) * j / 3))
                   for i in range(4) for j in range(4)]
        z = max(samples) + 0.1
        kit.polygon(ring, [], z, stone)
        for a, b in zip(ring, ring[1:] + ring[:1]):  # skirt down to the ground all round
            kit.quad([(a[0], a[1], min(samples) - 0.6), (b[0], b[1], min(samples) - 0.6), (b[0], b[1], z),
                      (a[0], a[1], z)], kerb)
        return z

    # near side: nose-in toward Gauthama, from the kerb up to the wall
    u0, u1 = LOT_NEAR_U
    n = int((u1 - u0 - 1.0) // BAY_W)
    v_back, v_front = -1.0 - BAY_D, -1.0
    for k0 in range(0, n, sections):
        k1 = min(n, k0 + sections)
        ua, ub = u0 + 0.5 + k0 * BAY_W - (0.5 if k0 == 0 else 0.0), u0 + 0.5 + k1 * BAY_W + (0.5 if k1 == n else 0.0)
        z = section([(ua, _road_n(ua) + 0.5), (ub, _road_n(ub) + 0.5), (ub, 0.0), (ua, 0.0)])
        for k in range(k0, k1 + 1):
            u = u0 + 0.5 + k * BAY_W
            kit.flat((u - 0.06, u + 0.06, v_back, v_front), z + 0.18, line)
        kit.flat((u0 + 0.5 + k0 * BAY_W, u0 + 0.5 + k1 * BAY_W, v_back - 0.12, v_back), z + 0.18, line)
        for k in range(k0, k1):
            if k in _CARS_NEAR:
                _car(kit, u0 + 0.5 + (k + 0.5) * BAY_W, (v_back + v_front) / 2, z, _CARS_NEAR[k])

    # far side: bays perpendicular to the frame, stepping with the kerb and the ground
    u0, u1 = LOT_FAR_U
    n = int((u1 - u0 - 1.0) // BAY_W)
    s_ = lambda u: _road_n(u) - ROAD_W  # noqa: E731
    for k0 in range(0, n, sections):
        k1 = min(n, k0 + sections)
        ua, ub = u0 + 0.5 + k0 * BAY_W - (0.5 if k0 == 0 else 0.0), u0 + 0.5 + k1 * BAY_W + (0.5 if k1 == n else 0.0)
        z = section([(ua, s_(ua) - 6.9), (ub, s_(ub) - 6.9), (ub, s_(ub) - 0.4), (ua, s_(ua) - 0.4)])
        for k in range(k0, k1 + 1):
            u = u0 + 0.5 + k * BAY_W
            top = s_(u) - 0.9
            kit.flat((u - 0.06, u + 0.06, top - BAY_D, top), z + 0.18, line)
        for k in range(k0, k1):
            if k in _CARS_FAR:
                u = u0 + 0.5 + (k + 0.5) * BAY_W
                _car(kit, u, s_(u) - 0.9 - BAY_D / 2, z, _CARS_FAR[k])


def _court(kit: Kit, well: Rect, kind: str, z_floor: float, z_top: float) -> None:
    """Inward-facing pink court walls; wide courts add white balcony parapets and a sawtooth roof edge."""
    u0, u1, v0, v1 = well
    pink, white = color("gauthama_pink"), color("gauthama_white")
    for face, wall in (("e", (u0 - 1.0, u0, v0, v1)), ("w", (u1, u1 + 1.0, v0, v1)),
                       ("n", (u0, u1, v0 - 1.0, v0)), ("s", (u0, u1, v1, v1 + 1.0))):
        length = side_length(wall, face)
        kit.panel(wall, face, 0.0, length, z_floor - 0.6, z_top, pink)
        _cap(kit, wall, face, 0.0, length, z_top)
        if face not in ("n", "s"):
            continue
        # GLB size budget: court walls carry no window glass (barely visible from the map camera);
        # the wide courts keep their white balcony parapets on every upper floor
        for level in range(1, FLOORS):
            if kind == "z":
                za = z_floor + level * FLOOR_STEP_M
                kit.panel(wall, face, 0.0, length, za, za + 1.0, white, proud=1.0)
        if kind == "z":
            _sawtooth(kit, wall, face, length, z_top + 0.01)
    kit.flat(well, z_floor - 0.6, color("lawn_green") if kind == "z" else color("vasishta_earth"))


def _sawtooth(kit: Kit, wall: Rect, face: str, length: float, z: float, step: float = 3.0) -> None:
    """White parapet teeth stepping in and out along a court edge (the zig-zag seen from above)."""
    (au, av), (bu, bv) = edge_of(wall, face)
    nu, nv = {"n": (0.0, 1.0), "s": (0.0, -1.0), "e": (1.0, 0.0), "w": (-1.0, 0.0)}[face]  # outward, into court
    white = color("gauthama_white")
    n = max(1, int(length // step))
    for k in range(0, n, 2):
        d0, d1 = k * step, min(length, (k + 1) * step)
        p0 = (au + (bu - au) * d0 / length, av + (bv - av) * d0 / length)
        p1 = (au + (bu - au) * d1 / length, av + (bv - av) * d1 / length)
        kit.quad([(p0[0], p0[1], z), (p1[0], p1[1], z),
                  (p1[0] + nu * 1.1, p1[1] + nv * 1.1, z), (p0[0] + nu * 1.1, p0[1] + nv * 1.1, z)], white)


def _annex(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Two-storey white entrance annex: grooved parapet, dark-framed windows, two salmon-pink bays, board."""
    u0, u1, v0, v1 = ANNEX
    white, pink = color("gauthama_white"), color("gauthama_pink")
    dark = (0.16, 0.17, 0.19, 1.0)
    z_eave = z_floor + 2 * FLOOR_STEP_M + 0.9
    for side in ("s", "e", "w"):
        length = side_length(ANNEX, side)
        kit.panel(ANNEX, side, 0.0, length, z_bottom, z_floor, color("sandstone_plinth"))
        kit.panel(ANNEX, side, 0.0, length, z_floor, z_eave, white)
        for g in range(3):  # the three horizontal grooves on the parapet
            zg = z_eave - 0.25 - g * 0.22
            kit.panel(ANNEX, side, 0.0, length, zg - 0.05, zg, dark, proud=0.02)
        kit.panel(ANNEX, side, 0.0, length, z_floor + FLOOR_STEP_M - 0.2, z_floor + FLOOR_STEP_M, dark, proud=0.25)
        for level in range(2):
            za = z_floor + level * FLOOR_STEP_M
            kit.window_row(ANNEX, side, za + 0.8, za + 2.3, 3.4, 1.5, margin=1.2)
    kit.flat(ANNEX, z_eave, white)
    for b0, b1 in ANNEX_BAYS:  # pink bays stand proud and rise above the parapet
        kit.box((b0, b1, v0 - 0.35, v0 + 0.6), z_floor, z_eave + 0.35, pink)
    d0, d1 = ANNEX_BAYS[0]
    mid = (d0 + d1) / 2
    door = (mid - 0.7, mid + 0.7, v0 - 0.37, v0 - 0.35)
    kit.panel(door, "s", 0.0, 1.4, z_floor, z_floor + 2.3, dark, proud=0.01)
    for k in range(3):  # entrance steps
        kit.box((mid - 1.4, mid + 1.4, v0 - 0.35 - 1.2 + k * 0.35, v0 - 0.35), z_floor - 0.45 + k * 0.15,
                z_floor - 0.3 + k * 0.15, color("sandstone_plinth"))
    _name_board(kit, mid, v0 - 0.35, z_floor + 2.5, z_floor + 2.86, BOARD_TEXT, side="s")  # ~3.4 m: fits the bay


def _stair_tower(kit: Kit, z_floor: float, z_top: float, segs: int = 10) -> None:
    """Rounded white stair tower with dark vertical slats on its road side, rising above the roof."""
    cu, cv, r = STAIR_TOWER
    white = color("gauthama_white")
    slat = (0.30, 0.31, 0.33, 1.0)
    z1 = z_top + 2.2
    pts = [(cu + r * math.cos(2 * math.pi * k / segs), cv + r * math.sin(2 * math.pi * k / segs)) for k in range(segs)]
    for k in range(segs):
        a, b = pts[k], pts[(k + 1) % segs]
        mid_ang = math.atan2((a[1] + b[1]) / 2 - cv, (a[0] + b[0]) / 2 - cu)
        rgba = slat if -2.6 < mid_ang < -0.5 and k % 2 == 0 else white  # slatted strips facing the road
        kit.quad([(a[0], a[1], z_floor), (b[0], b[1], z_floor), (b[0], b[1], z1), (a[0], a[1], z1)], rgba)
    centre = (cu, cv, z1 + 0.6)
    for k in range(segs):
        a, b = pts[k], pts[(k + 1) % segs]
        kit.tri([(a[0], a[1], z1), (b[0], b[1], z1), centre], white)
