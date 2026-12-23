"""MBA (ASB) canteen: one tall storey between the Business School and the Pandal, facing south.

From the owner's photos (Drive "MBA IT pandal", 21 Dec 2026): six stone-tiled piers with four wide sliding windows and
a black doorway between them, two salmon stripes under each window, a thin salmon ledge over the piers, two more
stripes, and a deep white parapet that stands forward of the wall with a salmon coping.  In front lies an oval lawn
in a black wall, with rocks at its back.  A ramp runs up the west side and a service annex stands to the north.
Local frame: `campus_frame.south_to_xy`.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import south_to_xy

from .facade_kit import SIDES, Kit, Rect, along_segment, color, edge_of

# Google z21 satellite: the front parapet is 21 m wide (0.0733 m per pixel)
MAIN: Rect = (-4.2, 16.8, 4.0, 24.0)
FRONT_V = 11.0         # the pale front roof ends here; the hall roof behind it is weathered and full of plant
ANNEX: Rect = (-1.8, 13.3, 24.0, 30.6)
FOOTPRINT: tuple[tuple[float, float], ...] = (
    (-4.2, 4.0), (16.8, 4.0), (16.8, 24.0), (13.3, 24.0), (13.3, 30.6), (-1.8, 30.6), (-1.8, 24.0), (-4.2, 24.0),
)
# Heights above the floor, read off the photos against a 1.6 m eye level
PIER_TOP_M, LEDGE_M, FASCIA_M, COPING_M, ROOF_M, ANNEX_M = 3.2, 3.32, 4.35, 5.85, 5.3, 3.6
PARAPET_OUT_M, LEDGE_OUT_M, PIER_OUT_M = 0.34, 0.3, 0.16
SILL_M, HEAD_M = 1.12, 3.08
PIER_W, WINDOW_W, DOOR_W = 1.757, 2.02, 2.378
# Facade bays from the left end of each wall: (kind, width)
SOUTH_BAYS = (("pier", PIER_W), ("window", WINDOW_W), ("pier", PIER_W), ("window", WINDOW_W), ("pier", PIER_W),
              ("door", DOOR_W), ("pier", PIER_W), ("window", WINDOW_W), ("pier", PIER_W), ("window", WINDOW_W),
              ("pier", PIER_W))
SIDE_BAYS = (("pier", 2.0), ("window", 3.0), ("pier", 2.2), ("window", 3.0), ("pier", 2.2), ("window", 3.0),
             ("pier", 4.6))
# West (ramp) side from the north end: a side door at the top of the white ramp, as in the campus-tour video
WEST_BAYS = (("pier", 2.0), ("window", 3.0), ("pier", 2.4), ("door", 2.6), ("pier", 2.4), ("window", 3.0),
             ("pier", 4.6))
PLANTER_CENTRE = (6.0, -2.3)   # oval raised lawn in front of the door
PLANTER_RADII = (5.0, 3.3)
PLANTER_SIDES = 24
PLANTER_WALL_M = 0.6


def normalize_mba_canteen_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[south_to_xy(*p) for p in FOOTPRINT]]


def build_mba_canteen(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build the dining block, its annex, steps, ramp and front planter. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=south_to_xy)
    zs = [terrain.sample(*south_to_xy(*p)) for p in (*FOOTPRINT, PLANTER_CENTRE)]
    z_bottom, z_floor = min(zs) - 1.2, max(zs) + 0.25

    u0, u1, v0, v1 = MAIN
    walls = (((u0, v0), (u1, v0), SOUTH_BAYS), ((u1, v0), (u1, v1), SIDE_BAYS),
             ((u1, v1), (u0, v1), SOUTH_BAYS), ((u0, v1), (u0, v0), WEST_BAYS))
    for a, b, bays in walls:
        _facade(kit, a, b, bays, z_bottom, z_floor)
    _parapet(kit, z_floor)
    _roof(kit, z_floor)
    _annex(kit, z_bottom, z_floor)
    _front_steps(kit, z_bottom, z_floor)
    _west_ramp(kit, z_bottom, z_floor)
    _planter(kit, terrain)
    return kit.world_pts


def _facade(kit: Kit, a, b, bays, z_bottom: float, z_floor: float) -> None:
    length = math.dist(a, b)
    white, stripe = color("mba_white"), color("mba_stripe")
    kit.strip(a, b, 0.0, length, z_bottom, z_floor + PIER_TOP_M, white)
    d = 0.0
    for kind, width in bays:
        if kind == "pier":
            _stone_pier(kit, a, b, d, d + width, z_bottom, z_floor)
        elif kind == "window":
            for z0, z1 in ((0.22, 0.42), (0.66, 0.86)):
                kit.strip(a, b, d, d + width, z_floor + z0, z_floor + z1, stripe, proud=0.03)
            d0, d1, zs, zh = d + 0.04, d + width - 0.04, z_floor + SILL_M, z_floor + HEAD_M
            kit.strip(a, b, d0, d1, zs, zh, color("mba_white", 0.92), proud=0.05)  # white sliding frame
            mid = (d0 + d1) / 2.0
            for w0, w1 in ((d0 + 0.09, mid - 0.04), (mid + 0.04, d1 - 0.09)):
                kit.strip_window(a, b, w0, w1, zs + 0.09, zh - 0.07, proud=0.08)
        else:
            kit.strip(a, b, d, d + width, z_floor, z_floor + PIER_TOP_M, color("mba_door"), proud=0.03)
            for t in (d, d + width - 0.07):
                kit.strip(a, b, t, t + 0.07, z_floor, z_floor + PIER_TOP_M, color("pandal_grille"), proud=0.05)
        d += width
    kit.strip(a, b, 0.0, length, z_floor + LEDGE_M, z_floor + FASCIA_M, white)
    for z0, z1 in ((LEDGE_M + 0.24, LEDGE_M + 0.41), (LEDGE_M + 0.62, LEDGE_M + 0.79)):
        kit.strip(a, b, 0.0, length, z_floor + z0, z_floor + z1, stripe, proud=0.04)


def _grown(rect: Rect, m: float) -> Rect:
    return (rect[0] - m, rect[1] + m, rect[2] - m, rect[3] + m)


def _parapet(kit: Kit, z_floor: float) -> None:
    """The thin ledge over the piers and the deep white parapet, both standing forward of the wall."""
    for out, z0, z1, wall, top in (
        (LEDGE_OUT_M, PIER_TOP_M, LEDGE_M, "mba_stripe", "mba_stripe"),
        (PARAPET_OUT_M, FASCIA_M, COPING_M - 0.14, "mba_white", "mba_white"),
        (PARAPET_OUT_M + 0.06, COPING_M - 0.14, COPING_M, "mba_stripe", "mba_stripe"),
    ):
        outer = _grown(MAIN, out)
        for side in SIDES:
            a, b = edge_of(outer, side)
            ia, ib = edge_of(MAIN, side)
            kit.quad([(*a, z_floor + z0), (*b, z_floor + z0), (*b, z_floor + z1), (*a, z_floor + z1)], color(wall))
            kit.quad([(*ia, z_floor + z0), (*ib, z_floor + z0), (*b, z_floor + z0), (*a, z_floor + z0)], color(wall, 0.8))
            kit.quad([(*a, z_floor + z1), (*b, z_floor + z1), (*ib, z_floor + z1), (*ia, z_floor + z1)], color(top))
    for side in SIDES:  # inner face of the parapet
        a, b = edge_of(MAIN, side)
        kit.strip(b, a, 0.0, math.dist(a, b), z_floor + ROOF_M, z_floor + COPING_M, color("mba_white", 0.85))


def _stone_pier(kit: Kit, a, b, d0: float, d1: float, z_bottom: float, z_floor: float) -> None:
    """Pinkish stone tiles: pale blocks in staggered courses over a darker ground."""
    dark, pale = color("mba_stone_dark"), color("mba_stone")
    kit.strip(a, b, d0, d1, z_bottom, z_floor + PIER_TOP_M, dark, proud=PIER_OUT_M)
    for d, start in ((d0, True), (d1, False)):  # returns to the wall
        inner, outer = along_segment(a, b, d, 0.0), along_segment(a, b, d, PIER_OUT_M)
        p, q = (inner, outer) if start else (outer, inner)
        kit.quad([(*p, z_bottom), (*q, z_bottom), (*q, z_floor + PIER_TOP_M), (*p, z_floor + PIER_TOP_M)], dark)
    rows, columns = 10, max(2, round((d1 - d0) / 0.58))
    high, wide = PIER_TOP_M / rows, (d1 - d0) / columns
    for row in range(rows):
        z = z_floor + row * high
        for column in range(columns + row % 2):
            x0 = d0 + (column - 0.5 * (row % 2)) * wide + 0.05
            x1 = min(d1, x0 + wide - 0.1)
            if x1 - max(d0, x0) > 0.1:
                kit.strip(a, b, max(d0, x0), x1, z + 0.06, z + high - 0.02, pale, proud=PIER_OUT_M + 0.02)


def _annex(kit: Kit, z_bottom: float, z_floor: float) -> None:
    kit.box(ANNEX, z_bottom, z_floor + ANNEX_M, color("mba_white"))
    u0, u1, v0, v1 = ANNEX
    kit.quad([(u0 - 0.5, v0, z_floor + ANNEX_M + 0.7), (u0 - 0.5, v1 + 0.6, z_floor + ANNEX_M + 0.15),
              (u1 + 0.5, v1 + 0.6, z_floor + ANNEX_M + 0.15), (u1 + 0.5, v0, z_floor + ANNEX_M + 0.7)][::-1],
             color("pandal_metal"))
    kit.window_row(ANNEX, "w", z_floor + 1.5, z_floor + 2.4, 2.4, 0.8)
    kit.window_row(ANNEX, "n", z_floor + 1.5, z_floor + 2.4, 3.2, 1.0)


def _roof(kit: Kit, z_floor: float) -> None:
    """Pale concrete over the front, a weathered hall roof with ducts and condensers behind, and a roof room."""
    u0, u1, v0, v1 = MAIN
    z = z_floor + ROOF_M
    kit.flat((u0, u1, v0, FRONT_V), z + 0.12, color("asb_cream", 0.82))
    kit.quad([(u1, FRONT_V, z), (u0, FRONT_V, z), (u0, FRONT_V, z + 0.12), (u1, FRONT_V, z + 0.12)], color("mba_white", 0.8))
    kit.flat((u0, u1, FRONT_V, v1), z, color("mba_roof", 0.82))
    unit, duct = color("mba_unit"), color("pandal_metal")
    kit.box((0.0, 1.6, 12.5, 19.5), z, z + 0.45, unit, color("mba_unit", 0.92))
    kit.box((3.2, 3.7, 12.0, 20.5), z, z + 0.35, duct, color("pandal_metal", 1.1))
    kit.box((6.0, 6.5, 12.0, 20.5), z, z + 0.35, duct, color("pandal_metal", 1.1))
    kit.box((-3.6, -2.2, 12.6, 14.0), z, z + 0.9, unit, color("mba_unit", 0.92))
    kit.box((-3.6, -2.2, 15.4, 16.8), z, z + 0.9, unit, color("mba_unit", 0.92))
    kit.box((13.0, 15.0, 13.0, 18.0), z, z + 0.5, color("mba_tank"), color("mba_tank", 1.15))
    room: Rect = (8.6, 13.0, 19.6, 23.2)  # white roof room with a salmon coping, seen over the parapet
    kit.box(room, z, z + 2.0, color("mba_white"))
    kit.box(_grown(room, 0.25), z + 2.0, z + 2.18, color("mba_stripe"), color("asb_cream", 0.85))


def _front_steps(kit: Kit, z_bottom: float, z_floor: float) -> None:
    door_start = sum(width for _, width in SOUTH_BAYS[:5])
    u0 = MAIN[0] + door_start - 0.3
    for step, depth in enumerate((0.6, 0.95, 1.3)):
        kit.box((u0, u0 + DOOR_W + 0.6, MAIN[2] - depth, MAIN[2]), z_bottom, z_floor - step * 0.14,
                color("mba_granite", 0.8), color("mba_granite", 0.95))
    # potted spider plants at the foot of the piers, either side of the door
    d = MAIN[0]
    for kind, width in SOUTH_BAYS:
        if kind == "pier" and not u0 - 1.0 < d + width / 2.0 < u0 + 1.0:
            _spider_plant(kit, d + width + (0.2 if d < u0 else -width - 0.2), MAIN[2] - 0.62, z_floor - 0.24)
        d += width


def _spider_plant(kit: Kit, u: float, v: float, z: float) -> None:
    """Terracotta pot with long arching blades."""
    kit.frustum_roof((u - 0.15, u + 0.15, v - 0.15, v + 0.15), (u - 0.2, u + 0.2, v - 0.2, v + 0.2), z, z + 0.32,
                     color("asb_quoin"))
    kit.flat((u - 0.2, u + 0.2, v - 0.2, v + 0.2), z + 0.32, color("asb_verandah"))
    for i in range(12):
        angle, reach, high = i * 2.39996, (0.42, 0.64, 0.8)[i % 3], (0.95, 0.7, 0.45)[i % 3]
        du, dv = math.cos(angle), math.sin(angle)
        base = [(u - dv * 0.07, v + du * 0.07, z + 0.32), (u + dv * 0.07, v - du * 0.07, z + 0.32)]
        tip = (u + du * reach, v + dv * reach, z + 0.32 + high * 0.8)
        shade = color("mba_leaf", 1.15 if i % 2 else 0.9)
        kit.tri([base[0], base[1], tip], shade)
        kit.tri([base[1], base[0], tip], shade)


def _west_ramp(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """White ramp along the west wall with a steel rail."""
    u0, u1 = MAIN[0] - 1.4, MAIN[0] - 0.1
    low_v, high_v, z_low = 8.0, 16.8, z_floor - 0.22
    kit.quad([(u0, low_v, z_low), (u1, low_v, z_low), (u1, high_v, z_floor + 0.45), (u0, high_v, z_floor + 0.45)],
             color("mba_white"))
    kit.quad([(u0, high_v, z_bottom), (u0, low_v, z_bottom), (u0, low_v, z_low), (u0, high_v, z_floor + 0.45)],
             color("mba_white", 0.9))
    kit.quad([(u0, high_v, z_low + 1.62), (u0, low_v, z_low + 0.95), (u0, low_v, z_low + 1.02),
              (u0, high_v, z_low + 1.69)], color("pandal_metal"))
    for i in range(4):
        v = low_v + (high_v - low_v) * i / 3.0
        base = z_low + (z_floor + 0.45 - z_low) * i / 3.0
        kit.quad([(u0, v + 0.04, base), (u0, v - 0.04, base), (u0, v - 0.04, base + 0.98), (u0, v + 0.04, base + 0.98)],
                 color("pandal_metal"))


def _planter(kit: Kit, terrain: Any) -> None:
    """Round raised lawn in front of the door: black stone wall, grass top and three boulders."""
    cu, cv = PLANTER_CENTRE
    ru, rv = PLANTER_RADII
    ring = [(cu + ru * math.cos(2.0 * math.pi * i / PLANTER_SIDES), cv + rv * math.sin(2.0 * math.pi * i / PLANTER_SIDES))
            for i in range(PLANTER_SIDES)]
    ground = terrain.sample(*south_to_xy(cu, cv))
    top = ground + PLANTER_WALL_M
    edges = list(zip(ring, ring[1:] + ring[:1]))
    for a, b in edges:
        kit.quad([(*a, ground - 0.4), (*b, ground - 0.4), (*b, top), (*a, top)], color("mba_kerb_black"))
    inner = [(cu + (u - cu) * 0.9, cv + (v - cv) * 0.9) for u, v in ring]
    for (a, b), (c, d) in zip(edges, zip(inner, inner[1:] + inner[:1])):
        kit.quad([(*a, top), (*b, top), (*d, top + 0.02), (*c, top + 0.02)], color("mba_granite", 0.8))
    kit.polygon(inner, [], top + 0.05, color("lawn_green"))
    for du, dv, ru0, rv0, high, turn in ((-1.5, 1.3, 1.0, 0.75, 1.25, 0.3), (0.2, 1.7, 0.72, 0.6, 1.2, 1.1),
                                         (-2.9, 1.1, 0.7, 0.55, 0.85, 2.0)):
        _rock(kit, cu + du, cv + dv, ru0, rv0, high, turn, top)


def _rock(kit: Kit, u: float, v: float, ru: float, rv: float, high: float, turn: float, z: float) -> None:
    """Weathered boulder: three uneven seven-sided rings closed by a cap."""
    sides, rings = 7, ((1.0, 0.0), (0.98, 0.42), (0.66, 0.84), (0.16, 1.0))
    points = []
    for k, (reach, h) in enumerate(rings):
        row = []
        for i in range(sides):
            angle = turn + 2.0 * math.pi * i / sides
            f = reach * (1.0 + 0.13 * math.sin(3.1 * i + 1.7 * k + turn))
            row.append((u + ru * f * math.cos(angle), v + rv * f * math.sin(angle), z + high * h))
        points.append(row)
    for k in range(len(rings) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            kit.quad([points[k][i], points[k][j], points[k + 1][j], points[k + 1][i]],
                     color("mba_rock", 0.86 + 0.1 * k + 0.07 * ((i + k) % 2)))
    for i in range(1, sides - 1):
        kit.tri([points[-1][0], points[-1][i], points[-1][i + 1]], color("mba_rock", 1.12))
