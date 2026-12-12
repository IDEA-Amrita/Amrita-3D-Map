"""Bhrigu Bhavanam: four-storey, four-courtyard boys' hostel with salmon-peach canted bays.

Plan traced from Esri World Imagery (zoom 19, `pipeline/refs/bhrigu_sat.jpg`): a 79 x 69 m ring turned
6.45 deg counter-clockwise from true east, cut by a north-south spine and an east-west spine into four
courtyards. Every outer and courtyard wall is scalloped by projecting bays at a ~6.6 m pitch.

The south front (the owner-marked entrance side) is styled from the owner's ground photo
(`pipeline/refs/bhrigu_irl_front.webp`): white stucco walls with salmon-peach canted bays that carry large
grey-framed grilled windows and narrow blue side lights; recessed white sections between them with a tall
narrow window, a small brown-framed window and thin peach ledges at every slab; white parapet blocks with
a lattice vent over each bay; a glazed stair core in the middle (two ribbon-window rows, a blue
"BHRIGU BHAVANAM" board on the top floor) and a white barrel-vault canopy over the glass entrance doors.

Local frame: u = metres along the south front from the south-west corner, v = metres north.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import BHRIGU_LEVEL_M, BHRIGU_ROT_RAD, bhrigu_to_xy

from .facade_kit import Kit, Rect, color, edge_of, side_length, _along  # noqa: PLC2701
from .geom_helpers import srgb_hex_to_linear_rgba

FLOORS = 4
FLOOR_STEP_M = 3.2
FOUNDATION_M = 1.5
PARAPET_M = 0.9
BAY_PITCH_M = 6.2
BAY_W = 3.8

ROTATION_RAD = BHRIGU_ROT_RAD  # the front runs 6.45 deg counter-clockwise from true east
LENGTH_U = 79.2
DEPTH_V = 69.0
TOWER_T = 6.2      # corner towers stand one bay pitch square
TOWER_H = 3.6      # and rise this far above the roof parapet (about one extra floor)

# Four courtyards (u0, u1, v0, v1); the gaps between them are the N-S and E-W spines
COURTS: tuple[Rect, ...] = (
    (7.7, 33.7, 10.0, 32.55),    # south-west
    (41.7, 69.2, 10.0, 32.55),   # south-east
    (10.0, 33.7, 40.05, 59.0),   # north-west
    (41.7, 69.2, 40.05, 59.0),   # north-east
)
# Low annex blocks standing in the western courtyards (grey slab roofs in the satellite)
ANNEXES: tuple[Rect, ...] = ((13.5, 25.5, 40.5, 53.0), (12.0, 24.0, 15.0, 32.4))
ANNEX_H = 6.6

PORCH_U = LENGTH_U / 2.0  # entrance on the centre line: both halves of the front are equal
PORCH_W = 9.6
PORCH_DEPTH = 8.4

# Photo palette (sRGB hex)
PEACH = srgb_hex_to_linear_rgba("#EBA68E")
PEACH_DARK = srgb_hex_to_linear_rgba("#D48D76")
WALL = srgb_hex_to_linear_rgba("#F1EDE3")
ROOF = srgb_hex_to_linear_rgba("#CFCBC2")
FRAME_GREY = srgb_hex_to_linear_rgba("#868A8E")
FRAME_BROWN = srgb_hex_to_linear_rgba("#8E4F38")
JALI = srgb_hex_to_linear_rgba("#CBC4BA")
JALI_DARK = srgb_hex_to_linear_rgba("#6E675F")
SIGN_BLUE = srgb_hex_to_linear_rgba("#2A55A6")
EARTH = srgb_hex_to_linear_rgba("#8E6A50")
CANOPY = srgb_hex_to_linear_rgba("#F4F2EC")


to_xy = bhrigu_to_xy


def normalize_bhrigu_footprint_rings() -> list[list[tuple[float, float]]]:
    """Outer ring (CCW) plus the four courtyards as clockwise holes."""
    outer = [(0.0, 0.0), (LENGTH_U, 0.0), (LENGTH_U, DEPTH_V), (0.0, DEPTH_V)]
    holes = [[(u0, v0), (u0, v1), (u1, v1), (u1, v0)] for u0, u1, v0, v1 in COURTS]
    return [[to_xy(*p) for p in outer]] + [[to_xy(*p) for p in hole] for hole in holes]


# -- font for the name board -------------------------------------------------------------
_FONT: dict[str, tuple[str, ...]] = {
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "G": ("01111", "10000", "10000", "10011", "10001", "10001", "01111"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    " ": ("00000",) * 7,
}
BOARD_TEXT = "BHRIGU BHAVANAM"


def build_bhrigu(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    z_ground = BHRIGU_LEVEL_M  # terrain_utils grades the whole site flat at this level
    z_bottom, z_floor = z_ground - 1.2, z_ground + 0.2
    z_roof = z_floor + FLOORS * FLOOR_STEP_M + 0.25
    z_top = z_roof + PARAPET_M
    z = (z_bottom, z_floor, z_roof, z_top)

    body: Rect = (0.0, LENGTH_U, 0.0, DEPTH_V)
    pl, pr = PORCH_U - PORCH_W / 2.0, PORCH_U + PORCH_W / 2.0
    # Outer walls: the south front is split around the glazed stair core
    _front_run(kit, body, "s", 0.0, pl, z)
    _front_run(kit, body, "s", pr, LENGTH_U, z)
    _stair_core(kit, body, pl, pr, z)
    for side in ("e", "n", "w"):
        _front_run(kit, body, side, 0.0, side_length(body, side), z)
    _corner_towers(kit, z)

    for court in COURTS:
        _court_walls(kit, court, z)
        kit.flat(court, z_ground + 0.06, EARTH)
    for annex in ANNEXES:
        kit.box(annex, z_ground + 0.06, z_ground + 0.06 + ANNEX_H, WALL, ROOF)

    kit.polygon(
        [(0.0, 0.0), (LENGTH_U, 0.0), (LENGTH_U, DEPTH_V), (0.0, DEPTH_V)],
        [[(u0, v0), (u0, v1), (u1, v1), (u1, v0)] for u0, u1, v0, v1 in COURTS],
        z_roof, ROOF,
    )
    _porch(kit, pl, pr, z)
    return kit.world_pts


def _corner_towers(kit: Kit, z: tuple[float, float, float, float]) -> None:
    """Slightly taller white corner blocks with a peach cornice, identical on all four corners (the photo's end block)."""
    z_top = z[3]
    t = TOWER_T
    for u0, v0 in ((0.0, 0.0), (LENGTH_U - t, 0.0), (0.0, DEPTH_V - t), (LENGTH_U - t, DEPTH_V - t)):
        rect: Rect = (u0, u0 + t, v0, v0 + t)
        kit.box(rect, z_top, z_top + TOWER_H - 0.3, WALL)
        kit.box((u0 - 0.15, u0 + t + 0.15, v0 - 0.15, v0 + t + 0.15), z_top + TOWER_H - 0.3, z_top + TOWER_H, PEACH, ROOF)


# -- helpers -----------------------------------------------------------------------------
def _pt(rect: Rect, side: str, d: float, proud: float) -> tuple[float, float]:
    return _along(rect, side, d, proud)


def _cap(kit: Kit, rect: Rect, side: str, d0: float, d1: float, z: float, width: float = 0.5) -> None:
    (au, av), (bu, bv) = edge_of(rect, side)
    length = max(1e-6, side_length(rect, side))
    ou, ov = {"s": (0.0, 1.0), "n": (0.0, -1.0), "e": (-1.0, 0.0), "w": (1.0, 0.0)}[side]
    p = [(au + (bu - au) * d / length, av + (bv - av) * d / length) for d in (d0, d1)]
    kit.quad([(p[0][0], p[0][1], z), (p[1][0], p[1][1], z),
              (p[1][0] + ou * width, p[1][1] + ov * width, z), (p[0][0] + ou * width, p[0][1] + ov * width, z)],
             WALL)


def _base(kit: Kit, rect: Rect, side: str, d0: float, d1: float, z: tuple[float, float, float, float]) -> None:
    z_bottom, z_floor, z_roof, z_top = z
    kit.panel(rect, side, d0, d1, z_bottom, z_floor, color("sandstone_plinth"))
    kit.panel(rect, side, d0, d1, z_floor, z_top, WALL)
    _cap(kit, rect, side, d0, d1, z_top)
    # inner face of the parapet, so it is a solid wall from the roof side too
    (au, av), (bu, bv) = edge_of(rect, side)
    length = max(1e-6, side_length(rect, side))
    ou, ov = {"s": (0.0, 1.0), "n": (0.0, -1.0), "e": (-1.0, 0.0), "w": (1.0, 0.0)}[side]
    q = [(au + (bu - au) * d / length + ou * 0.5, av + (bv - av) * d / length + ov * 0.5) for d in (d0, d1)]
    kit.quad([(*q[1], z_roof), (*q[0], z_roof), (*q[0], z_top), (*q[1], z_top)], WALL)


def _front_run(kit: Kit, rect: Rect, side: str, d0: float, d1: float, z: tuple[float, float, float, float]) -> None:
    """Outer wall run with full-detail canted peach bays and recessed white sections."""
    if d1 - d0 < 1.0:
        return
    z_bottom, z_floor, z_roof, z_top = z
    _base(kit, rect, side, d0, d1, z)
    count = max(1, round((d1 - d0) / BAY_PITCH_M))
    pitch = (d1 - d0) / count
    # thin peach ledges at every slab across the recessed sections
    for level in range(1, FLOORS + 1):
        zb = z_floor + level * FLOOR_STEP_M
        kit.panel(rect, side, d0, d1, zb - 0.28, zb, PEACH, proud=0.12)
    full = side_length(rect, side)
    for i in range(count):
        c = d0 + (i + 0.5) * pitch
        # the corner towers stand over the end bays, so those bays take no separate vent block
        under_tower = (d0 < 0.01 and c < TOWER_T) or (d1 > full - 0.01 and c > full - TOWER_T)
        _canted_bay(kit, rect, side, c, BAY_W, z, vent=not under_tower)
        gap_a, gap_b = c + BAY_W / 2.0, c + pitch - BAY_W / 2.0      # recessed white section to the right of this bay
        if i == 0:
            _white_section(kit, rect, side, d0, c - BAY_W / 2.0, z, tall=False)
        if gap_b - gap_a > 1.2:
            _white_section(kit, rect, side, gap_a, gap_b, z, tall=True)
    last_c = d0 + (count - 0.5) * pitch
    if d1 - (last_c + BAY_W / 2.0) > 0.4:
        _white_section(kit, rect, side, last_c + BAY_W / 2.0, d1, z, tall=False)


def _white_section(kit: Kit, rect: Rect, side: str, a: float, b: float, z: tuple[float, float, float, float], *, tall: bool) -> None:
    """Recessed white stucco between two bays: tall narrow blue window plus a small brown-framed one."""
    z_bottom, z_floor, z_roof, z_top = z
    width = b - a
    if not tall or width < 1.6:
        return
    for level in range(FLOORS):
        za = z_floor + level * FLOOR_STEP_M
        kit.window(rect, side, a + 0.2, a + 0.2 + 0.65, za + 0.75, za + 2.45, 0.14)
        sx = a + width - 0.22 - 0.65
        kit.panel(rect, side, sx - 0.06, sx + 0.71, za + 1.05, za + 1.95, FRAME_BROWN, proud=0.10)
        kit.window(rect, side, sx, sx + 0.65, za + 1.11, za + 1.89, 0.17)


def _canted_bay(kit: Kit, rect: Rect, side: str, c: float, width: float, z: tuple[float, float, float, float], vent: bool = True) -> None:
    """Projecting canted bay: peach shaft with big grilled window and blue side lights, white vent block on top."""
    z_bottom, z_floor, z_roof, z_top = z
    proj, cant = 1.0, 0.8
    d0, d3 = c - width / 2.0, c + width / 2.0
    d1, d2 = d0 + cant, d3 - cant
    A, B, C, D = (_pt(rect, side, d0, 0.0), _pt(rect, side, d1, proj),
                  _pt(rect, side, d2, proj), _pt(rect, side, d3, 0.0))
    for p, q in ((A, B), (B, C), (C, D)):
        kit.quad([(*p, z_floor), (*q, z_floor), (*q, z_top), (*p, z_top)], PEACH)
    # peach roof cap, then the white vent block rising above the parapet
    kit.quad([(*A, z_top), (*B, z_top), (*C, z_top), (*D, z_top)], PEACH_DARK)
    if vent:
        zv = z_top + 1.1
        for p, q in ((A, B), (B, C), (C, D)):
            kit.quad([(*p, z_top), (*q, z_top), (*q, zv), (*p, zv)], WALL)
        kit.quad([(*D, z_top), (*A, z_top), (*A, zv), (*D, zv)], WALL)   # rear face, so the block is solid from the roof
        kit.quad([(*A, zv), (*B, zv), (*C, zv), (*D, zv)], WALL)
        # lattice vent: light grille panel with a darker diamond opening
        kit.panel(rect, side, c - 0.8, c + 0.8, z_top + 0.3, z_top + 0.9, JALI, proud=proj + 0.10)
        kit.panel(rect, side, c - 0.45, c + 0.45, z_top + 0.42, z_top + 0.78, JALI_DARK, proud=proj + 0.16)
    # windows on every floor
    for level in range(FLOORS):
        za = z_floor + level * FLOOR_STEP_M
        kit.panel(rect, side, c - 0.98, c + 0.98, za + 0.7, za + 2.5, FRAME_GREY, proud=proj + 0.10)
        kit.window(rect, side, c - 0.86, c + 0.86, za + 0.8, za + 2.4, proj + 0.17)
        for sgn in (-1.0, 1.0):  # narrow blue side lights on the canted faces
            mid_d = c + sgn * (width / 2.0 - cant / 2.0)
            norm = math.hypot(cant, proj)
            tx, tp = cant / norm, -sgn * proj / norm      # along the canted face, in (d, proud) space
            nx, np_ = sgn * proj / norm, cant / norm      # outward normal
            h = 0.23
            mid_p = proj / 2.0
            p0 = _pt(rect, side, mid_d - tx * h + nx * 0.10, mid_p - tp * h + np_ * 0.10)
            p1 = _pt(rect, side, mid_d + tx * h + nx * 0.10, mid_p + tp * h + np_ * 0.10)
            kit._glass(p0, p1, za + 1.0, za + 2.4, 0.46)


def _stair_core(kit: Kit, rect: Rect, pl: float, pr: float, z: tuple[float, float, float, float]) -> None:
    """Glazed stair core above the entrance: peach flanking piers, ribbon glazing, blue name board."""
    z_bottom, z_floor, z_roof, z_top = z
    side = "s"
    _base(kit, rect, side, pl, pr, z)
    pier = 1.0
    for d0 in (pl, pr - pier):
        kit.panel(rect, side, d0, d0 + pier, z_floor, z_top, PEACH, proud=0.35)
    for d0 in (pl, pr - pier):
        kit.quad([(*_pt(rect, side, d0, 0.35), z_top), (*_pt(rect, side, d0 + pier, 0.35), z_top),
                  (*_pt(rect, side, d0 + pier, 0.0), z_top), (*_pt(rect, side, d0, 0.0), z_top)], PEACH_DARK)
    # pier side faces (west face of the left pier, east face of the right pier)
    for d_edge, flip in ((pl, False), (pr, True)):
        a_, b_ = _pt(rect, side, d_edge, 0.0), _pt(rect, side, d_edge, 0.35)
        if flip:
            a_, b_ = b_, a_
        kit.quad([(*a_, z_floor), (*b_, z_floor), (*b_, z_top), (*a_, z_top)], PEACH)
    # ground floor: glass entrance doors set in a dark frame
    kit.panel(rect, side, pl + pier + 0.2, pr - pier - 0.2, z_floor + 0.1, z_floor + 3.0, FRAME_GREY, proud=0.10)
    d = pl + pier + 0.35
    w_door = (pr - pl - 2 * pier - 0.7) / 4.0
    for k in range(4):
        kit.window(rect, side, d + k * w_door + 0.05, d + (k + 1) * w_door - 0.05, z_floor + 0.15, z_floor + 2.9, 0.18)
    # first-to-third floor ribbon windows (two bands seen in the photo plus a short one over the canopy)
    for level in (1, 2, 3):
        za = z_floor + level * FLOOR_STEP_M
        band_h = (0.9, 2.6) if level < 3 else (0.7, 2.4)
        kit.panel(rect, side, pl + pier + 0.15, pr - pier - 0.15, za + band_h[0] - 0.08, za + band_h[1] + 0.08, WALL, proud=0.16)
        n = 4
        span = pr - pl - 2 * pier - 0.5
        for k in range(n):
            a0 = pl + pier + 0.25 + k * span / n
            kit.window(rect, side, a0 + 0.05, a0 + span / n - 0.05, za + band_h[0], za + band_h[1], 0.26)
    # peach slab lines across the core
    for level in range(1, FLOORS + 1):
        zb = z_floor + level * FLOOR_STEP_M
        kit.panel(rect, side, pl, pr, zb - 0.28, zb, PEACH, proud=0.22)
    _board(kit, rect, (pl + pr) / 2.0, z_roof + 0.12, z_roof + 0.78)


def _board(kit: Kit, rect: Rect, d_mid: float, z0: float, z1: float) -> None:
    """Blue name board on the stair-core's top floor with white block letters."""
    text = BOARD_TEXT
    cols = len(text) * 6 - 1
    px = (z1 - z0 - 0.12) / 7.0
    width = cols * px + 0.3
    a = d_mid - width / 2.0
    kit.panel(rect, "s", a, a + width, z0, z1, SIGN_BLUE, proud=0.24)
    u_start, z_top = a + 0.15, z1 - 0.06
    for i, ch in enumerate(text):
        for r, row in enumerate(_FONT[ch]):
            c = 0
            while c < 5:
                if row[c] != "1":
                    c += 1
                    continue
                run = c
                while run < 5 and row[run] == "1":
                    run += 1
                ua = u_start + (i * 6 + c) * px
                ub = u_start + (i * 6 + run) * px
                za = z_top - (r + 1) * px
                kit.panel(rect, "s", ua, ub, za, za + px, WALL, proud=0.34)
                c = run


def _court_walls(kit: Kit, court: Rect, z: tuple[float, float, float, float]) -> None:
    """Courtyard-facing walls: white stucco, peach pilasters, grilled window per bay and floor."""
    u0, u1, v0, v1 = court
    for face, wall in (("n", (u0, u1, v0 - 1.0, v0)), ("s", (u0, u1, v1, v1 + 1.0)),
                       ("e", (u0 - 1.0, u0, v0, v1)), ("w", (u1, u1 + 1.0, v0, v1))):
        _court_run(kit, wall, face, z)


def _court_run(kit: Kit, rect: Rect, side: str, z: tuple[float, float, float, float]) -> None:
    z_bottom, z_floor, z_roof, z_top = z
    length = side_length(rect, side)
    _base(kit, rect, side, 0.0, length, z)
    count = max(1, round(length / BAY_PITCH_M))
    pitch = length / count
    for level in range(1, FLOORS + 1):
        zb = z_floor + level * FLOOR_STEP_M
        kit.panel(rect, side, 0.0, length, zb - 0.26, zb, PEACH, proud=0.1)
    for i in range(count):
        c = (i + 0.5) * pitch
        kit.panel(rect, side, c - 1.55, c + 1.55, z_floor, z_top, PEACH, proud=0.55)
        kit.quad([(*_pt(rect, side, c - 1.55, 0.55), z_top), (*_pt(rect, side, c + 1.55, 0.55), z_top),
                  (*_pt(rect, side, c + 1.55, 0.0), z_top), (*_pt(rect, side, c - 1.55, 0.0), z_top)], PEACH_DARK)
        for d_edge, flip in ((c - 1.55, False), (c + 1.55, True)):  # pilaster side faces
            a_, b_ = _pt(rect, side, d_edge, 0.0), _pt(rect, side, d_edge, 0.55)
            if flip:
                a_, b_ = b_, a_
            kit.quad([(*a_, z_floor), (*b_, z_floor), (*b_, z_top), (*a_, z_top)], PEACH)
        for level in range(FLOORS):
            za = z_floor + level * FLOOR_STEP_M
            kit.window(rect, side, c - 0.8, c + 0.8, za + 0.95, za + 2.35, 0.64)
            if pitch > 5.4:
                kit.window(rect, side, c + pitch / 2.0 - 0.65, c + pitch / 2.0 + 0.1, za + 0.8, za + 2.4, 0.14)


def _porch(kit: Kit, pl: float, pr: float, z: tuple[float, float, float, float]) -> None:
    """White barrel-vault canopy on slim columns over the glass entrance, with a paved apron."""
    z_bottom, z_floor, z_roof, z_top = z
    pl, pr = pl - 1.0, pr + 1.0
    z_spring, rise, segs = z_floor + 3.4, 1.15, 6
    pts = []
    for k in range(segs + 1):
        a = math.pi * (1.0 - k / segs)
        pts.append((PORCH_U + math.cos(a) * (pr - pl) / 2.0, z_spring + math.sin(a) * rise))
    v_front, v_back = -PORCH_DEPTH, 0.05
    for (u_a, z_a), (u_b, z_b) in zip(pts[:-1], pts[1:]):
        kit.quad([(u_a, v_front, z_a), (u_b, v_front, z_b), (u_b, v_back, z_b), (u_a, v_back, z_a)], CANOPY)
        kit.quad([(u_b, v_front, z_b - 0.12), (u_a, v_front, z_a - 0.12), (u_a, v_back, z_a - 0.12), (u_b, v_back, z_b - 0.12)], CANOPY)
    # front fascia ring
    kit.quad([(pl, v_front, z_spring - 0.15), (pl, v_front, z_spring), (pr, v_front, z_spring), (pr, v_front, z_spring - 0.15)], CANOPY)
    for u in (pl + 0.15, pr - 0.15):
        for v in (v_front + 0.3, v_front / 2.0):
            kit.box((u - 0.13, u + 0.13, v - 0.13, v + 0.13), z_floor, z_spring - 0.1, CANOPY)
