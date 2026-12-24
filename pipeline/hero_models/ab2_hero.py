"""Academic Block 2 (AB-2) & covered portal skybridge Blender generators.

The plan is traced as rectangles in the `campus_frame` (u, v) frame from Esri and
Google satellite views (see `pipeline/refs/ab2_library_sources.md`). The entrance hall, porch, verandahs and wall
finishes follow the owner's site photos of 21 Dec 2026.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import bmesh

from campus_frame import ring_to_xy, uv_to_xy

from .facade_kit import SIDES, Kit, Rect, color, edge_of, side_length, slice_rect
from .lettering import draw_text
from .geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    as_seen,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

FLOOR_STEP_M = 3.6
SKIRT_RISE_M = 1.2
FOUNDATION_M = 1.5
PORTAL_EXTRA_M = 0.8  # the central block stands this much taller than the wings
# Ground floor above the ground beside it: the corridors sit on a coral plinth, reached by steps
PLINTH_M: dict[str, float] = {"south": 1.35, "link": 1.0, "north": 0.15}
HALL_RISE_M = 0.75  # the entrance hall is half-way up


@dataclass(frozen=True)
class Volume:
    """One rectangular wing.

    `faces` maps side -> "o" (cream wall, hooded windows), "c" (coral wall), "v" (verandah with a parapet) or
    "x" (corridor with metal railings, see heroes/ab2_details). `bays` overrides stretches (d0, d1, style) of a side.
    """

    rect: Rect
    group: str
    faces: dict[str, str]
    roof: str = "none"  # "skirt" | "hip" | "none"
    skirt: dict[str, float] = field(default_factory=dict)
    solar: tuple[Rect, ...] = ()
    eave_extra: float = 0.0
    rise: float = 2.4
    post: str | None = None  # palette name for verandah columns
    bays: dict[str, tuple[tuple[float, float, str], ...]] = field(default_factory=dict)


EAST_CORRIDOR: Rect = (2.5, 9.2, 33.0, 73.0)
SE_PAVILION: Rect = (-3.5, 6.5, -49.5, -34.0)

GROUP_FLOORS: dict[str, int] = {"south": 4, "link": 3, "north": 3}

VOLUMES: tuple[Volume, ...] = (
    # South (front) wing: cream colonnade verandahs flanked by 2026 coral-terracotta end pavilions
    Volume((-89.8, -79.5, -50.0, -34.0), "south", {"s": "c", "w": "c", "n": "v"}, "skirt",
           {"s": 3.6, "n": 2.2, "w": 2.8}, ((-86.0, -80.5, -45.6, -37.0),)),
    Volume((-79.5, -50.5, -50.0, -34.0), "south", {"s": "v", "n": "v"}, "skirt",
           {"s": 3.6, "n": 2.2}, ((-78.5, -52.0, -45.6, -37.0),), bays={"s": ((25.0, 29.0, "c"),)}),
    Volume((-27.0, -3.5, -49.5, -34.0), "south", {"s": "v", "n": "v"}, "skirt",
           {"s": 3.6, "n": 2.2}, ((-25.5, -4.5, -45.2, -37.0),), bays={"s": ((0.0, 4.0, "c"),)}),
    Volume(SE_PAVILION, "south", {"s": "c", "e": "c", "n": "v"}, "skirt",
           {"s": 3.6, "n": 2.2, "e": 2.8}, ((-2.5, 4.0, -45.2, -37.0),)),
    # central block over the open entrance hall (walls from _build_entrance_hall)
    Volume((-50.5, -27.0, -56.0, -34.0), "south", {}, "skirt",
           {"s": 3.6, "w": 2.2, "e": 2.2}, ((-46.5, -31.0, -50.5, -41.5),), eave_extra=PORTAL_EXTRA_M),
    # West courtyard block
    Volume((-89.0, -49.5, -1.0, 13.0), "south", {"n": "o", "w": "o", "s": "v"}, "skirt",
           {"s": 3.2, "n": 1.0, "w": 1.6}),
    Volume((-89.0, -49.5, -24.5, -10.0), "south", {"s": "o", "w": "o", "n": "v"}, "skirt",
           {"s": 3.2, "n": 1.4, "w": 1.6}),
    Volume((-89.0, -80.0, -10.0, -1.0), "south", {"w": "o", "e": "v"}, "skirt", {"w": 1.6, "e": 2.0}),
    Volume((-56.0, -49.5, -10.0, -1.0), "south", {"w": "v"}, "skirt", {"w": 1.6}),
    # Central spine around the water-channel courtyard
    Volume((-49.5, -43.0, -32.0, 12.0), "south", {"e": "x"}, "hip", rise=2.2, post="ab2_post"),
    Volume((-36.0, -29.5, -32.0, 12.0), "south", {"w": "x"}, "hip", rise=2.2, post="ab2_post"),
    Volume((-49.5, -43.0, -32.0, -24.5), "south", {"w": "o"}),
    Volume((-36.0, -29.5, -32.0, -24.5), "south", {"e": "o"}),
    Volume((-43.0, -36.0, 2.0, 12.0), "south", {"s": "x", "n": "o"}, "hip", rise=2.0, post="ab2_post"),
    # East courtyard block (solar roofs)
    Volume((-29.5, 3.0, 0.0, 13.0), "south", {"n": "o", "e": "o", "s": "v"}, "skirt",
           {"s": 3.2, "n": 1.0, "e": 1.4}, ((-19.0, 0.0, 4.2, 10.6),)),
    Volume((-29.5, 3.0, -24.5, -10.0), "south", {"s": "o", "n": "v"}, "skirt",
           {"s": 3.2, "n": 1.4}, ((-27.0, -5.0, -20.2, -12.0),)),
    Volume((3.0, 9.3, -24.5, 2.0), "south", {"s": "o", "e": "x", "n": "o", "w": "v"}, "skirt",
           {"s": 1.6, "e": 2.4, "n": 1.4, "w": 1.4}, post="ab2_post"),
    Volume((-29.5, -22.0, -10.0, 0.0), "south", {"e": "v"}, "skirt", {"e": 0.8}),
    # Corridor wing climbing north to the Mass Communication block
    Volume((-39.0, -32.0, 12.0, 31.0), "link", {"w": "o", "e": "v"}, "hip"),
    Volume((-39.0, 2.5, 31.0, 38.8), "link", {"s": "v", "e": "o"}, "hip"),
    Volume((-49.0, 2.5, 38.8, 51.0), "link", {"n": "v", "w": "o", "e": "o"}, "skirt",
           {"n": 1.0, "w": 1.4, "e": 1.4}, post="ab2_white"),
    Volume((-49.0, -39.0, 24.0, 38.8), "link", {"s": "o", "w": "o"}, "skirt", {"s": 0.8, "w": 0.8}),
    # East corridor and the long north wing behind the Central Library
    Volume(EAST_CORRIDOR, "north", {"e": "v", "w": "v", "s": "o"}, "hip", rise=2.0, post="ab2_white",
           bays={"e": ((0.0, 6.5, "o"),)}),
    Volume((2.5, 85.5, 73.0, 86.5), "north", {"n": "o", "s": "v", "e": "o", "w": "o"}, "skirt",
           {"s": 4.2, "n": 0.8, "e": 1.6, "w": 1.6}, post="ab2_white"),
    Volume((46.0, 54.0, 86.5, 94.0), "north", {"n": "o", "e": "o", "w": "o"}, "skirt",
           {"n": 0.6, "e": 0.6, "w": 0.6}),
)

# Four square stair towers with gabled white faces and pyramidal tile caps
TOWERS: tuple[Rect, ...] = (
    (-50.5, -43.0, -40.0, -32.0),
    (-36.0, -28.5, -40.0, -32.0),
    (-50.0, -43.0, 6.0, 13.5),
    (-36.0, -29.0, 6.0, 13.5),
)

SOUTH_PORCH: Rect = (-46.0, -29.5, -71.0, -56.0)  # porte-cochere: the front road runs underneath
PORCH_COLUMN_ROWS: tuple[float, float] = (-70.4, -62.9)  # either side of the carriageway
STATUE_UV: tuple[float, float] = (-37.3, -83.5)

_OUTLINE_UV: list[tuple[float, float]] = [
    (-89.8, -50.0), (-50.5, -50.0), (-50.5, -56.0), (-46.0, -56.0), (-46.0, -71.0), (-29.5, -71.0),
    (-29.5, -56.0), (-27.0, -56.0), (-27.0, -49.5), (6.5, -49.5), (6.5, -34.0), (-28.5, -34.0),
    (-28.5, -32.0), (-29.5, -32.0), (-29.5, -24.5), (9.3, -24.5), (9.3, 2.0), (3.0, 2.0),
    (3.0, 13.0), (-29.0, 13.0), (-29.0, 13.5), (-32.0, 13.5), (-32.0, 31.0), (2.5, 31.0),
    (2.5, 33.0), (9.2, 33.0), (9.2, 73.0), (85.5, 73.0), (85.5, 86.5), (54.0, 86.5),
    (54.0, 94.0), (46.0, 94.0), (46.0, 86.5), (2.5, 86.5), (2.5, 51.0), (-49.0, 51.0),
    (-49.0, 24.0), (-39.0, 24.0), (-39.0, 13.5), (-50.0, 13.5), (-50.0, 13.0), (-89.0, 13.0),
    (-89.0, -24.5), (-49.5, -24.5), (-49.5, -32.0), (-50.5, -32.0), (-50.5, -34.0), (-89.8, -34.0),
]

# Courtyard voids, spine first: (u0, u1, v0, v1)
COURTYARDS: tuple[Rect, ...] = (
    (-43.0, -36.0, -34.0, 2.0),
    (-80.0, -56.0, -10.0, -1.0),
    (-22.0, 3.0, -10.0, 0.0),
)


def normalize_ab2_footprint_rings() -> list[list[tuple[float, float]]]:
    """Traced outline (CCW) plus courtyard holes (CW) in world Blender XY."""
    rings = [ring_to_xy(_OUTLINE_UV)]
    for u0, u1, v0, v1 in COURTYARDS:
        rings.append(ring_to_xy([(u0, v0), (u0, v1), (u1, v1), (u1, v0)]))
    return rings


def _group_levels(terrain: Any) -> dict[str, tuple[float, float]]:
    """(foundation bottom, ground floor level) per wing group, sampled from the terrain under it."""
    levels: dict[str, tuple[float, float]] = {}
    for group in GROUP_FLOORS:
        zs: list[float] = []
        for vol in VOLUMES:
            if vol.group != group:
                continue
            u0, u1, v0, v1 = vol.rect
            for i in range(5):
                for j in range(3):
                    zs.append(terrain.sample(*uv_to_xy(u0 + (u1 - u0) * i / 4.0, v0 + (v1 - v0) * j / 2.0)))
        levels[group] = (min(zs) - FOUNDATION_M, max(zs) + PLINTH_M[group])
    return levels


def south_ground(terrain: Any) -> float:
    """Level of the courtyards and of the ground around the south wings."""
    return _group_levels(terrain)["south"][1] - PLINTH_M["south"] + 0.15


def _exposed(vol: Volume, side: str) -> list[tuple[float, float]]:
    """Stretches of a side that no other wing of the same height covers."""
    length = side_length(vol.rect, side)
    spans = [(0.0, length)]
    for other in VOLUMES:
        if other is vol or other.group != vol.group:
            continue
        u0, u1, v0, v1 = vol.rect
        a0, a1, b0, b1 = other.rect
        along_u = side in ("s", "n")
        line = {"s": v0 - 0.05, "n": v1 + 0.05, "e": u1 + 0.05, "w": u0 - 0.05}[side]
        lo, hi = (b0, b1) if along_u else (a0, a1)
        if not lo < line < hi:
            continue
        c0, c1 = (a0 - u0, a1 - u0) if along_u else (b0 - v0, b1 - v0)
        if side in ("n", "w"):
            c0, c1 = length - c1, length - c0
        spans = [piece for d0, d1 in spans for piece in ((d0, min(d1, c0)), (max(d0, c1), d1)) if piece[1] - piece[0] > 0.3]
    return spans


def _styled(vol: Volume, side: str) -> list[tuple[float, float, str]]:
    """Visible stretches of a side with the wall style of each."""
    out: list[tuple[float, float, str]] = []
    for d0, d1 in _exposed(vol, side):
        cursor = d0
        for b0, b1, style in vol.bays.get(side, ()):
            if b0 > cursor + 0.3:
                out.append((cursor, min(b0, d1), vol.faces[side]))
            out.append((max(b0, d0), min(b1, d1), style))
            cursor = b1
        if d1 > cursor + 0.3:
            out.append((cursor, d1, vol.faces[side]))
    return out


def build_ab2_complex(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build every AB-2 wing, tower, courtyard floor and the south porch. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz)
    levels = _group_levels(terrain)
    for vol in VOLUMES:
        _build_volume(kit, vol, *levels[vol.group])
    bottom, floor = levels["south"]
    for tower in TOWERS:
        _build_tower(kit, tower, floor)
    _build_entrance_hall(kit, floor)
    _build_south_porch(kit, south_ground(terrain), terrain)
    _build_courtyards(kit, south_ground(terrain))
    _build_footbridge_passage(kit, terrain)
    _build_skylight_vault(kit, levels["link"][1])
    return kit.world_pts


def _build_volume(kit: Kit, vol: Volume, z_bottom: float, z_floor: float) -> None:
    floors = GROUP_FLOORS[vol.group]
    step = FLOOR_STEP_M + vol.eave_extra / floors
    z_eave = z_floor + floors * step
    cream, coral, white = color("ab2_cream"), color("ab2_coral"), color("ab2_white")
    posts, stone = color(vol.post) if vol.post else white, color("path_stone")
    for side in vol.faces:
        for d0, d1, style in _styled(vol, side):
            rect = slice_rect(vol.rect, side, d0, d1)
            if style in ("v", "x"):
                kit.deep_verandah(rect, side, z_bottom, z_floor, floors, step, post_rgba=posts, open_rail=style == "x",
                                  open_ground=vol.group == "north", plinth=stone if vol.group == "north" else None)
            elif style == "c":
                kit.banded_facade(rect, side, z_bottom, z_floor, floors, step, coral, white, "frame", 3.6, 1.5,
                                  pilasters=False)
                if d1 - d0 > 6.0:
                    _paint_coral_grid(kit, rect, side, z_floor, z_eave)
            else:
                kit.banded_facade(rect, side, z_bottom, z_floor, floors, step, cream, coral)
    if vol.rect == SE_PAVILION:
        _build_se_mural(kit, vol.rect, z_floor, z_eave)
    if vol.roof == "skirt":
        z_cap = kit.skirt_roof(vol.rect, z_eave, vol.skirt, SKIRT_RISE_M, color("roof_concrete"))
        for rows in vol.solar:
            kit.solar_rows(rows, z_cap)
    elif vol.roof == "hip":
        kit.hip_roof(vol.rect, z_eave, vol.rise, color("ab2_tile"))


def _paint_coral_grid(kit: Kit, rect: Rect, side: str, z_floor: float, z_eave: float) -> None:
    """Crisp white plaster vertical grid scoring on 2026 repainted coral-terracotta bays."""
    length = side_length(rect, side)
    white = color("ab2_white")
    for frac in (0.34, 0.67):
        d = length * frac
        kit.panel(rect, side, d - 0.08, d + 0.08, z_floor, z_eave, white, proud=0.04)


def _build_se_mural(kit: Kit, rect: Rect, z_floor: float, z_eave: float) -> None:
    """2026 3-story vertical blue Tree-and-Earth mural centered on the SE end wall (`Jul 2026` Photo 18)."""
    length = side_length(rect, "e")
    mid = length * 0.5
    kit.panel(rect, "e", mid - 2.3, mid + 2.3, z_floor + 0.5, z_eave - 1.1, color("ab2_mural_blue"), proud=0.12)
    kit.panel(rect, "e", mid - 1.8, mid + 1.8, z_floor + 0.9, z_floor + 5.0, color("ab2_mural_earth"), proud=0.15)
    kit.panel(rect, "e", mid - 1.9, mid + 1.9, z_floor + 6.5, z_eave - 2.2, color("ab2_mural_green"), proud=0.15)


def _build_tower(kit: Kit, rect: Rect, z_floor: float) -> None:
    z_roofline = z_floor + 4 * FLOOR_STEP_M
    z_top = z_roofline + 3.8
    white, tile = color("ab2_white"), color("ab2_tile")
    for side in SIDES:
        length = side_length(rect, side)
        kit.panel(rect, side, 0.0, length, z_roofline, z_top, color("ab2_cream"), proud=0.05)
        kit.window_row(rect, side, z_roofline + 1.6, z_top - 0.7, 2.4, 1.1, margin=1.0, proud=0.12)
        (au, av), (bu, bv) = edge_of(rect, side)
        nu, nv = {"s": (0.0, -0.18), "e": (0.18, 0.0), "n": (0.0, 0.18), "w": (-0.18, 0.0)}[side]
        mu, mv = (au + bu) / 2.0 + nu, (av + bv) / 2.0 + nv
        kit.tri(
            [(au + (bu - au) * 0.2 + nu, av + (bv - av) * 0.2 + nv, z_top - 0.1),
             (au + (bu - au) * 0.8 + nu, av + (bv - av) * 0.8 + nv, z_top - 0.1),
             (mu, mv, z_top + 1.7)],
            white,
        )
    kit.hip_roof(rect, z_top, 3.4, tile, overhang=0.9)
    uc, vc = (rect[0] + rect[1]) / 2.0, (rect[2] + rect[3]) / 2.0
    kit.pyramid((uc - 0.35, uc + 0.35, vc - 0.35, vc + 0.35), z_top + 3.1, z_top + 5.0, color("bronze_gold"))


HALL_U: tuple[float, float] = (-45.0, -32.5)  # clear opening of the entrance hall
HALL_V: tuple[float, float] = (-56.0, -34.0)


def _build_entrance_hall(kit: Kit, z_floor: float) -> None:
    """Central block: a three-storey open hall between two cream stair blocks, with a closed top floor above it.

    You look through the hall from the porch to the spine courtyard, past the shrine and the upper galleries.
    """
    rect: Rect = (-50.5, -27.0, *HALL_V)
    (h0, h1), (v0, v1) = HALL_U, HALL_V
    step = FLOOR_STEP_M + PORTAL_EXTRA_M / 4.0
    z_hall = z_floor - PLINTH_M["south"] + HALL_RISE_M
    z_ceil = z_floor + 3 * step
    z_top = z_floor + 4 * step
    z_base = z_floor - PLINTH_M["south"] - FOUNDATION_M
    cream, white, coral = color("ab2_cream"), color("ab2_white"), color("ab2_coral")
    marble, soffit, scored = color("ab2_marble"), color("ab2_soffit"), color("ab2_score")

    # outside: scored cream walls whose windows sit in coral reveals
    d0, d1 = h0 - rect[0], h1 - rect[0]
    length = side_length(rect, "s")
    exposed = -49.75 - v0  # the wings hide the rest of the east and west faces
    faces = [("s", 0.0, d0, z_floor, 3), ("s", d1, length, z_floor, 3), ("s", 0.0, length, z_ceil, 1),
             ("e", 0.0, exposed, z_floor, 4), ("w", side_length(rect, "w") - exposed, side_length(rect, "w"), z_floor, 4)]
    for side, a, b, z0, floors in faces:
        part = slice_rect(rect, side, a, b)
        kit.banded_facade(part, side, z_base if z0 == z_floor else z0, z0, floors, step, cream, scored, "reveal", 4.7, 1.6,
                          pilasters=False)
        for t in (0.5,) if b - a < 8.0 else (0.12, 0.25, 0.42, 0.58, 0.75, 0.88):
            d = (b - a) * t + (1.45 if b - a < 8.0 else 0.0)
            kit.panel(part, side, d - 0.04, d + 0.04, z0, z0 + floors * step, scored, proud=0.03)

    # hall floor, ceiling, side walls and the beam over the opening
    kit.flat((h0, h1, v0, v1), z_hall, marble)
    kit.quad([(h0, v1, z_ceil - 0.35), (h1, v1, z_ceil - 0.35), (h1, v0, z_ceil - 0.35), (h0, v0, z_ceil - 0.35)], soffit)
    kit.panel(rect, "s", d0, d1, z_ceil - 0.35, z_ceil + 0.02, white, proud=0.06)
    for u, side in ((h0, "e"), (h1, "w")):
        wall: Rect = (u - 1.0, u, v0, v1) if side == "e" else (u, u + 1.0, v0, v1)
        kit.panel(wall, side, 0.0, v1 - v0, z_hall, z_ceil - 0.35, white)
        for floor in range(3):
            for d in ((3.2, 8.4) if side == "e" else (v1 - v0 - 8.4, v1 - v0 - 3.2)):
                z0 = z_hall + 0.9 + floor * step
                kit.panel(wall, side, d - 1.15, d + 1.15, z0 - 0.1, z0 + 1.9, color("ab2_door"), proud=0.03)
                kit.window(wall, side, d - 1.05, d + 1.05, z0, z0 + 1.8, proud=0.07)

    # upper galleries across the back of the hall, open to the courtyard behind
    gallery = v1 - 4.2
    for floor in (1, 2):
        z = z_floor + floor * step
        kit.flat((h0, h1, gallery, v1), z, color("ab2_floor"))
        kit.quad([(h0, v1, z - 0.45), (h1, v1, z - 0.45), (h1, gallery, z - 0.45), (h0, gallery, z - 0.45)], soffit)
        kit.box((h0, h1, gallery - 0.12, gallery + 0.12), z - 0.45, z + 1.0, white)

    # back wall: solid either side of the courtyard, open corridors in between
    back: Rect = (h0, h1, v1 - 0.3, v1)
    for a, b in ((0.0, -43.0 - h0), (h1 - h0 - (h1 + 36.0), h1 - h0)):
        kit.panel(back, "s", a, b, z_hall, z_ceil - 0.35, white)
    court: Rect = (-43.0, -36.0, v0 + 6.0, v1)
    for floor in range(1, 4):
        z = z_floor + floor * step
        kit.panel(court, "n", 0.0, 7.0, z - 0.45, z, coral)
        kit.shade(court, "n", z - 0.45, z + 0.12, 0.9, color("ab2_tile"))
    kit.deep_verandah(court, "n", z_ceil, z_ceil, 1, step, depth=2.5, post_rgba=color("ab2_post"), open_rail=True)
    kit.panel(court, "n", 0.0, 7.0, z_base, z_floor, color("ab2_plinth"))
    for u in (-42.75, -40.7, -38.3, -36.25):
        _column(kit, u, v1 - 0.25, z_floor, z_ceil, 0.2, 8, color("ab2_post"))

    # second flight up to the corridor, with the shrine at its head
    rise, stairs = z_floor - z_hall, 5
    for i in range(stairs):
        v, z = v1 - 5.6 + i * 0.36, z_hall + rise * (i + 1) / stairs
        kit.quad([(h0, v, z - rise / stairs), (h1, v, z - rise / stairs), (h1, v, z), (h0, v, z)], color("ab2_step"))
        kit.flat((h0, h1, v, v + 0.36 if i < stairs - 1 else v1), z, marble)
    kit.box((-41.0, -38.0, v1 - 1.5, v1 - 1.1), z_floor, z_floor + 3.0, color("ab2_shrine"))
    kit.box((-40.4, -38.6, v1 - 1.75, v1 - 1.5), z_floor, z_floor + 2.5, color("ab2_door"))
    kit.box((-40.0, -39.0, v1 - 2.0, v1 - 1.75), z_floor + 0.7, z_floor + 1.9, white)

    for u in (h0 + 2.3, h1 - 2.3):  # tall round columns
        for v in (v0 + 1.6, v0 + 10.0):
            _column(kit, u, v, z_hall, z_ceil - 0.35, 0.45, 10, white)


def _column(kit: Kit, u: float, v: float, z0: float, z1: float, r: float, sides: int, rgba: tuple) -> None:
    ring = [(u + r * math.cos(math.tau * i / sides), v + r * math.sin(math.tau * i / sides)) for i in range(sides)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        kit.quad([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], rgba)


def _build_south_porch(kit: Kit, z_ground: float, terrain: Any) -> None:
    """Porte-cochere: pier walls with planters under square openings, coral beams, and a lantern room open to its roof."""
    u0, u1, v0, v1 = SOUTH_PORCH
    z_beam = z_ground + 4.3
    z_gal0 = z_beam + 0.95
    z_gal1 = z_gal0 + 2.55
    coral, cream, white = color("ab2_coral"), color("ab2_cream"), color("ab2_white")
    planter, leaves = color("ab2_plinth"), srgb_hex_to_linear_rgba(as_seen("#5C8A3C"))
    for v in PORCH_COLUMN_ROWS:
        z_foot = terrain.sample(*uv_to_xy((u0 + u1) / 2.0, v)) - 0.6
        # each side is a coral pier and a cream one, both with a tall opening above a planter
        for sign, edge in ((1.0, u0), (-1.0, u1)):
            for d0, d1, rgba in ((0.0, 3.1, coral), (3.1, 6.0, cream)):
                for a, b in ((d0, d0 + 0.75), (d1 - 0.75, d1)):
                    ua, ub = sorted((edge + sign * a, edge + sign * b))
                    kit.box((ua, ub, v - 0.42, v + 0.42), z_foot, z_beam, rgba)
                ua, ub = sorted((edge + sign * d0, edge + sign * d1))
                kit.box((ua, ub, v - 0.42, v + 0.42), z_beam - 0.9, z_beam, rgba)
                kit.quad([(ua, v + 0.42, z_beam - 0.9), (ub, v + 0.42, z_beam - 0.9),
                          (ub, v - 0.42, z_beam - 0.9), (ua, v - 0.42, z_beam - 0.9)], rgba)
                kit.box((ua + 0.75, ub - 0.75, v - 0.38, v + 0.38), z_foot, z_ground + 0.95, planter, leaves)
    # coral ring beam seen from every side, and the open lantern room above it
    t = 0.5
    inner: Rect = (u0 + t, u1 - t, v0 + t, v1 - t)
    for side in SIDES:
        kit.panel(SOUTH_PORCH, side, 0.0, side_length(SOUTH_PORCH, side), z_beam, z_gal0, coral)
        a, b = edge_of(inner, side)
        kit.quad([(*b, z_beam), (*a, z_beam), (*a, z_gal0), (*b, z_gal0)], coral)
        kit.quad([(*b, z_gal0), (*a, z_gal0), (*a, z_gal1), (*b, z_gal1)], cream)
        oa, ob = edge_of(SOUTH_PORCH, side)
        kit.quad([(*a, z_beam), (*b, z_beam), (*ob, z_beam), (*oa, z_beam)], coral)
    for v in (PORCH_COLUMN_ROWS[1], v1 - 0.4):  # cross beams over the drive and the foot of the steps
        kit.box((u0 + t, u1 - t, v - 0.3, v + 0.3), z_beam, z_gal0, coral)
        kit.quad([(u0 + t, v + 0.3, z_beam), (u1 - t, v + 0.3, z_beam), (u1 - t, v - 0.3, z_beam), (u0 + t, v - 0.3, z_beam)], coral)
    kit.quad([(u0, v1, z_gal1), (u1, v1, z_gal1), (u1, v0, z_gal1), (u0, v0, z_gal1)], color("ab2_soffit"))
    # White name plaque on the lintel, facing out and towards the hall
    mid_len = side_length(SOUTH_PORCH, "s") * 0.5
    for face_side in ("s", "n"):
        kit.panel(SOUTH_PORCH, face_side, mid_len - 3.4, mid_len + 3.4, z_beam + 0.08, z_gal0 - 0.06, white, proud=0.07)
        a, b = edge_of(SOUTH_PORCH, face_side)
        draw_text(kit, a, b, "ab2_name", mid_len, z_beam + 0.24, 0.5, 6.4, color("sign_red"))
    upper: Rect = (u0 + 0.15, u1 - 0.15, v0 + 0.15, v1 - 0.15)
    for side in SIDES:
        kit.panel(upper, side, 0.0, side_length(upper, side), z_gal0, z_gal1, cream)
        for d in _porch_windows(side_length(upper, side)):
            kit.panel(upper, side, d - 1.0, d + 1.0, z_gal0 + 0.45, z_gal1 - 0.45, color("ab2_door"), proud=0.05)
            kit.window(upper, side, d - 0.92, d - 0.04, z_gal0 + 0.53, z_gal1 - 0.53, proud=0.1)
            kit.window(upper, side, d + 0.04, d + 0.92, z_gal0 + 0.53, z_gal1 - 0.53, proud=0.1)
    kit.hip_roof(upper, z_gal1, 2.6, color("porch_tile"), overhang=0.9)

    # granite flight from the porch floor up to the hall, with steel handrails
    count, run = 5, 0.42
    z_hall, z_foot = z_ground - 0.15 + HALL_RISE_M, z_ground - 0.15 + 0.3
    h0, h1 = HALL_U
    for i in range(count):
        v, z = v1 - (count - i) * run, z_foot + (z_hall - z_foot) * (i + 1) / count
        z_prev = z - (z_hall - z_foot) / count
        kit.quad([(h0, v, z_prev), (h1, v, z_prev), (h1, v, z), (h0, v, z)], color("ab2_step"))
        kit.flat((h0, h1, v, v + run), z, color("ab2_marble"))
    for u in (h0 + 3.6, h1 - 3.6):
        handrail(kit, u, v1 - count * run, z_foot, v1 + 0.3, z_hall, color("ab2_steel"))


def handrail(kit: Kit, u: float, v0: float, z0: float, v1: float, z1: float, rgba: tuple, posts: int = 4) -> None:
    """Steel stair rail in the plane `u`, climbing from (v0, z0) to (v1, z1)."""
    def bar(low: float, high: float) -> None:
        pts = [(u, v0, z0 + low), (u, v1, z1 + low), (u, v1, z1 + high), (u, v0, z0 + high)]
        kit.quad(pts, rgba)
        kit.quad([(u - 0.03, v, z) for _, v, z in pts[::-1]], rgba)
    for low in (0.35, 0.6, 0.88):
        bar(low, low + 0.06)
    for i in range(posts):
        t = i / (posts - 1)
        v, z = v0 + (v1 - v0) * t, z0 + (z1 - z0) * t
        kit.box((u - 0.035, u + 0.035, v - 0.035, v + 0.035), z - 0.1, z + 0.92, rgba)


def _porch_windows(length: float) -> tuple[float, ...]:
    return (length * 0.3, length * 0.7)


def _build_courtyards(kit: Kit, z_floor: float) -> None:
    """Spine courtyard: lawn, red tile walkways and the dry stone channel; plain lawns elsewhere."""
    lawn, walk, water = color("lawn_green"), color("ab2_walk"), color("ab2_channel")
    for rect in COURTYARDS:
        kit.flat(rect, z_floor + 0.05, lawn)
    for u0, u1 in ((-41.6, -40.2), (-38.8, -37.4)):
        kit.flat((u0, u1, -32.4, 2.0), z_floor + 0.12, walk)
    kit.flat((-40.2, -38.8, -32.4, 2.0), z_floor + 0.08, water)
    kit.flat((-43.0, -36.0, -17.2, -15.6), z_floor + 0.18, walk)


def _build_footbridge_passage(kit: Kit, terrain: Any) -> None:
    """Open doorways on both sides of the east corridor where the walk to the footbridge passes under it."""
    u0, u1, v0, v1 = EAST_CORRIDOR
    for side, v_mid in (("e", 63.9), ("w", 66.6)):
        d_mid = v_mid - v0 if side == "e" else v1 - v_mid
        z = terrain.sample(*uv_to_xy(u1 if side == "e" else u0, v_mid))
        kit.panel(EAST_CORRIDOR, side, d_mid - 2.4, d_mid + 2.4, z - 0.3, z + 3.7, color("ab2_white"), proud=0.12)
        kit.panel(EAST_CORRIDOR, side, d_mid - 1.8, d_mid + 1.8, z - 0.3, z + 3.2, color("recess_shadow"), proud=0.18)


def _build_skylight_vault(kit: Kit, z_floor: float) -> None:
    """Silver curved N-S barrel-vault skylight on the East edge of the Mass Communication block."""
    z_cap = z_floor + 3 * FLOOR_STEP_M + SKIRT_RISE_M + 0.15
    u0, u1, v0, v1 = (-8.5, -1.5, 39.5, 50.5)
    um = 0.5 * (u0 + u1)
    half_u = 0.5 * (u1 - u0)
    rise = 2.4
    vault_col, end_col = color("skylight_vault"), color("ab2_white")
    segs = 6
    pts = [
        (um - half_u * math.cos(math.pi * i / segs), z_cap + rise * math.sin(math.pi * i / segs))
        for i in range(segs + 1)
    ]
    for (ua, za), (ub, zb) in zip(pts[:-1], pts[1:]):
        kit.quad([(ua, v0, za), (ub, v0, zb), (ub, v1, zb), (ua, v1, za)], vault_col)
    for i in range(segs):
        ua, za = pts[i]
        ub, zb = pts[i + 1]
        kit.tri([(um, v0, z_cap), (ua, v0, za), (ub, v0, zb)], end_col)
        kit.tri([(um, v1, z_cap), (ub, v1, zb), (ua, v1, za)], end_col)


def ab2_statue_xy() -> tuple[float, float]:
    return uv_to_xy(*STATUE_UV)


def ab2_front_tree_spots() -> list[tuple[float, float, int, tuple[float, float]]]:
    """Hand-placed palms: lining the front garden, ringing the statue and inside the spine courtyard."""
    spots: list[tuple[float, float, int, tuple[float, float]]] = []
    for u in (-66.0, -60.5, -55.0, -49.5, -25.5, -20.0, -14.5, -9.0):
        spots.append((*uv_to_xy(u, -58.5), 0, (0.78, 0.94)))
    su, sv = STATUE_UV
    for deg in (20.0, 55.0, 125.0, 160.0, 200.0, 235.0, 305.0, 340.0):
        a = math.radians(deg)
        spots.append((*uv_to_xy(su + 15.5 * math.cos(a), sv + 15.5 * math.sin(a)), 0, (0.80, 1.0)))
    for v in (-29.0, -23.0, -9.5, -3.5):
        for u in (-41.8, -37.2):
            spots.append((*uv_to_xy(u, v), 0, (0.46, 0.56)))
    return spots


def ab2_ground_rings() -> list[tuple[list[tuple[float, float]], float, int]]:
    """(ring, z offset, ground material index) for the circular granite plaza under the statue."""
    cx, cy = ab2_statue_xy()
    ring = [(cx + 10.0 * math.cos(math.tau * i / 24), cy + 10.0 * math.sin(math.tau * i / 24)) for i in range(24)]
    return [(ring, 0.14, 8)]


def append_nataraja_fountain(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Stepped circular granite fountain carrying the bronze Mahadev Nataraja, facing the front road."""
    cx, cy = ab2_statue_xy()
    z = terrain.sample(cx, cy)
    granite, granite_top = color("ab2_granite_side"), color("ab2_granite_top")
    for tier, radius in enumerate((9.2, 7.6, 6.0)):
        add_cylinder_vc(
            bm, col_layer, cx, cy, z - 0.6 + tier * 0.45 if tier == 0 else z + tier * 0.45 - 0.05,
            z + (tier + 1) * 0.45, radius, radius, 24, granite, granite_top,
        )
    water_z = z + 1.38
    add_cylinder_vc(bm, col_layer, cx, cy, water_z - 0.05, water_z, 5.5, 5.5, 24,
                    color("channel_water"), color("channel_water"))
    pebbles = color("ab2_white")  # ring of white stones round the pedestal
    add_cylinder_vc(bm, col_layer, cx, cy, water_z, water_z + 0.16, 2.6, 2.3, 14, pebbles, pebbles)
    bronze = color("ab2_bronze")
    # double-lotus pedestal: a flared foot, a narrow waist and an opening bowl
    for z0, z1, r0, r1 in ((0.0, 0.2, 1.75, 1.7), (0.2, 0.72, 1.6, 0.95), (0.72, 0.92, 0.85, 0.85), (0.92, 1.4, 0.95, 1.5),
                           (1.4, 1.5, 1.5, 1.45)):
        add_cylinder_vc(bm, col_layer, cx, cy, water_z + z0, water_z + z1, r0, r1, 14, bronze, bronze)
    _append_nataraja_figure(bm, col_layer, cx, cy, water_z + 1.45, bronze)


def _append_nataraja_figure(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    cx: float,
    cy: float,
    z_base: float,
    bronze: tuple[float, float, float, float],
) -> None:
    """Flame ring and dancing silhouette drawn in the vertical plane that faces south."""
    ux, uy = math.cos(0.118), math.sin(0.118)
    nx, ny = uy, -ux  # outward (south) normal of the statue plane
    zc = z_base + 3.05

    def pt(a: float, h: float, depth: float) -> bmesh.types.BMVert:
        return bm.verts.new((cx + ux * a + nx * depth, cy + uy * a + ny * depth, h))

    def tri(p0, p1, p2) -> None:
        face = bm.faces.new((p0, p1, p2))
        face.smooth = False
        for loop in face.loops:
            loop[col_layer] = bronze

    def bar(a0: float, h0: float, a1: float, h1: float, half: float) -> None:
        """Flat slab limb with front and back faces plus its four edges."""
        length = max(1e-4, math.hypot(a1 - a0, h1 - h0))
        pa, ph = -(h1 - h0) / length * half, (a1 - a0) / length * half
        corners = ((a0 - pa, h0 - ph), (a1 - pa, h1 - ph), (a1 + pa, h1 + ph), (a0 + pa, h0 + ph))
        front = [pt(a, h, 0.22) for a, h in corners]
        back = [pt(a, h, -0.22) for a, h in corners]
        tri(front[0], front[1], front[2])
        tri(front[0], front[2], front[3])
        tri(back[2], back[1], back[0])
        tri(back[3], back[2], back[0])
        for i in range(4):
            j = (i + 1) % 4
            tri(front[j], front[i], back[i])
            tri(front[j], back[i], back[j])

    segments, outer, inner = 32, 3.0, 2.72
    for i in range(segments):
        a0, a1 = math.tau * i / segments, math.tau * (i + 1) / segments
        bar(
            0.5 * (outer + inner) * math.cos(a0), zc + 0.5 * (outer + inner) * math.sin(a0),
            0.5 * (outer + inner) * math.cos(a1), zc + 0.5 * (outer + inner) * math.sin(a1),
            0.5 * (outer - inner),
        )
        am = 0.5 * (a0 + a1)
        if math.sin(am) > -0.75:  # flame tongues around the ring, none under the pedestal
            base = [(outer * math.cos(a), zc + outer * math.sin(a)) for a in (am - 0.06, am + 0.06)]
            tip = ((outer + 0.32) * math.cos(am), zc + (outer + 0.32) * math.sin(am))
            tri(pt(base[0][0], base[0][1], 0.0), pt(tip[0], tip[1], 0.0), pt(base[1][0], base[1][1], 0.0))
            tri(pt(base[1][0], base[1][1], 0.0), pt(tip[0], tip[1], 0.0), pt(base[0][0], base[0][1], 0.0))
    limbs = (
        (0.42, -2.75, 0.62, -1.65, 0.15), (0.62, -1.65, 0.12, -0.62, 0.22),  # standing leg, knee bent outwards
        (0.05, -0.55, -0.85, -0.42, 0.21), (-0.85, -0.42, -1.45, -1.15, 0.14), (-1.45, -1.15, -1.75, -1.1, 0.09),  # raised leg
        (0.05, -0.75, 0.0, -0.3, 0.36), (0.0, -0.3, 0.0, 0.25, 0.25), (0.0, 0.25, 0.0, 0.8, 0.36),  # hips, waist, chest
        (0.0, 0.85, 0.0, 1.0, 0.13), (0.0, 1.0, 0.0, 1.45, 0.21), (0.0, 1.45, 0.0, 1.95, 0.15), (0.0, 1.95, 0.0, 2.2, 0.07),
        (0.3, 0.68, 1.05, 0.62, 0.11), (1.05, 0.62, 1.85, 1.25, 0.09),  # raised arms
        (-0.3, 0.68, -1.05, 0.62, 0.11), (-1.05, 0.62, -1.85, 1.25, 0.09),
        (0.3, 0.55, 0.75, 0.05, 0.1), (0.75, 0.05, 0.3, 0.28, 0.08),  # front arms: blessing hand and the crossing arm
        (0.25, 0.5, -0.55, 0.2, 0.1), (-0.55, 0.2, -1.15, -0.12, 0.08),
    )
    for side in (-1.0, 1.0):  # flying locks of hair fan out from the head to the ring
        for k in range(5):
            bar(side * 0.2, zc + 1.25 - 0.1 * k, side * (1.75 - 0.05 * k), zc + 1.05 - 0.24 * k, 0.025)
    bar(-0.75, zc - 2.72, 0.95, zc - 2.72, 0.12)  # the dwarf under the foot
    for a0, h0, a1, h1, half in limbs:
        bar(a0, zc + h0, a1, zc + h1, half)


def build_ab2_skybridge_hero(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    terrain: Any,
    z_bottom: float,
    z_top: float,
    bridge_width: float,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """AB-2 <-> Central Library walkway as photographed: a white parapet and open screen under a light
    roof, carried high over the lane on a blue steel truss. `z_bottom` is its floor."""
    length = max(2.0, math.hypot(bx - ax, by - ay))
    rot = math.atan2(by - ay, bx - ax)
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    half_l, half_w = length * 0.5, max(1.2, bridge_width * 0.5)
    white, cream = color("stucco_white"), color("stucco_cream")
    steel = srgb_hex_to_linear_rgba("#3F5278")
    frame = srgb_hex_to_linear_rgba("#B9BCBA")
    roof = srgb_hex_to_linear_rgba("#D9D6CC")
    ox, oy, oz = offset_xyz

    def box(lx: float, ly: float, z0: float, z1: float, hx: float, hy: float, rgba, top=None) -> None:
        wx, wy = local_to_world_2d(mx, my, lx, ly, rot)
        add_box_vc(bm, col_layer, wx, wy, z0, z1, hx, hy, rgba, top or rgba,
                   rot_rad=rot, emit_bottom=True, offset_xyz=offset_xyz)

    def brace(x0: float, z0: float, x1: float, z1: float, ly: float) -> None:
        """Truss diagonal in the side plane at local y = ly, visible from both sides."""
        pts = []
        for lx, z in ((x0 - 0.07, z0), (x0 + 0.07, z0), (x1 + 0.07, z1), (x1 - 0.07, z1)):
            wx, wy = local_to_world_2d(mx, my, lx, ly, rot)
            pts.append((wx - ox, wy - oy, z - oz))
        for order in ((0, 1, 2, 3), (3, 2, 1, 0)):
            face = bm.faces.new([bm.verts.new(pts[k]) for k in order])
            face.smooth = False
            for loop in face.loops:
                loop[col_layer] = steel

    box(0.0, 0.0, z_bottom - 0.25, z_bottom, half_l, half_w, cream)
    bays = max(4, int(round(length / 1.1)))
    for side in (-1.0, 1.0):
        ly = side * (half_w - 0.12)
        box(0.0, ly, z_bottom - 1.35, z_bottom - 1.2, half_l, 0.09, steel)
        box(0.0, ly, z_bottom - 0.37, z_bottom - 0.25, half_l, 0.09, steel)
        for i in range(bays):
            x0, x1 = -half_l + length * i / bays, -half_l + length * (i + 1) / bays
            xm = (x0 + x1) / 2.0
            brace(x0, z_bottom - 1.28, xm, z_bottom - 0.31, ly)
            brace(xm, z_bottom - 0.31, x1, z_bottom - 1.28, ly)
        box(0.0, side * half_w, z_bottom, z_bottom + 1.15, half_l, 0.08, white)  # parapet
        box(0.0, side * half_w, z_bottom + 1.85, z_bottom + 1.93, half_l, 0.05, frame)
        for i in range(bays + 1):
            box(-half_l + length * i / bays, side * half_w, z_bottom + 1.15, z_top - 0.15, 0.045, 0.045, frame)
    for i in range(0, bays + 1, 2):
        box(-half_l + length * i / bays, 0.0, z_bottom - 1.3, z_bottom - 1.22, 0.05, half_w - 0.12, steel)
    box(0.0, 0.0, z_top - 0.15, z_top, half_l + 0.1, half_w + 0.25, roof)

    return [(ax, ay, z_bottom - 1.35), (bx, by, z_bottom - 1.35), (ax, ay, z_top), (bx, by, z_top)]
