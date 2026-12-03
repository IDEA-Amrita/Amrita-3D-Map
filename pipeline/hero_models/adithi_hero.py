"""Adithi Bhavanam: hostel of two parallel east-west blocks joined by a central link.

Traced from the Esri World Imagery tile only (refs/adithi_sat.jpg, refs/adithi_sat_grid.png); no
photos or floor counts from the owner yet, so heights are estimates from how far each roof leans
north in the imagery (about 0.36 m per metre of height, measured on Maitheyi). Roof traces were moved
south by that lean to their footings. The OSM outline (way/1256941484) is a rough U round both blocks
and is replaced.

Local frame: u = metres east along the blocks, v = metres north, origin at (-243, 501), rotated +3 deg.
  - North wing (5 floors): the long block with the green-painted roof and a row of white stair
    heads/tanks along its north parapet, with taller stair towers at both ends.
  - South wing (4 floors): a lower wing in front of it, whose pale roof is a terrace (two blue tank
    covers).
  - Tiled strip (1 floor): a single-storey range along the south face under a red Mangalore-tile
    lean-to roof, split by the link.
  - Link (2 floors): a central north-south corridor to the south block.
  - South block (3 floors): flat roof with two green turf courts and three white stair heads; a lower
    two-floor annex at its east end.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .facade_kit import Kit
from .geom_helpers import srgb_hex_to_linear_rgba
from .maitheyi_hero import C, FLOOR_STEP_M, FOUNDATION_M, PARAPET_M, _B

HERO_ADITHI_ID = "way/1256941484"
ORIGIN_XY = (-243.0, 501.0)
ROTATION_RAD = math.radians(3.0)

Rect = tuple[float, float, float, float]

N_WING: Rect = (4.5, 92.5, 21.5, 37.5)
S_WING: Rect = (0.5, 95.0, 6.5, 21.5)
TILED: Rect = (6.0, 93.0, 0.3, 6.5)
LINK: Rect = (46.0, 50.0, -6.5, 6.5)
S_BLOCK: Rect = (20.0, 79.5, -27.5, -6.5)
E_ANNEX: Rect = (79.5, 92.5, -27.5, -6.5)
NE_TOWER: Rect = (89.0, 97.5, 31.0, 40.0)
NW_TOWER: Rect = (-1.5, 5.0, 30.0, 40.0)
FLOORS = {"n": 5, "s": 4, "tiled": 1, "link": 2, "block": 3, "annex": 2}

TURF: tuple[Rect, ...] = ((27.0, 41.5, -21.0, -11.5), (49.5, 65.5, -21.0, -11.5))
BLOCK_HEADS: tuple[Rect, ...] = ((32.5, 37.5, -18.0, -14.0), (55.0, 60.0, -18.0, -14.0), (69.0, 74.0, -18.5, -13.0))

FOOTPRINT_UV: list[tuple[float, float]] = [
    (20.0, -27.5), (92.5, -27.5), (92.5, -6.5), (50.0, -6.5), (50.0, 0.3), (93.0, 0.3), (93.0, 6.5),
    (95.0, 6.5), (95.0, 21.5), (92.5, 21.5), (92.5, 31.0), (97.5, 31.0), (97.5, 40.0), (89.0, 40.0),
    (89.0, 37.5), (5.0, 37.5), (5.0, 40.0), (-1.5, 40.0), (-1.5, 30.0), (4.5, 30.0), (4.5, 21.5),
    (0.5, 21.5), (0.5, 6.5), (6.0, 6.5), (6.0, 0.3), (46.0, 0.3), (46.0, -6.5), (20.0, -6.5),
]

_HEX = {"green_roof": "#3F6A4E", "turf": "#5E9E4A", "terrace": "#CFC8B8", "tank_blue": "#3D5F8E"}
CA = {k: srgb_hex_to_linear_rgba(h) for k, h in _HEX.items()}


def to_xy(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(ROTATION_RAD), math.sin(ROTATION_RAD)
    return (ORIGIN_XY[0] + u * ca - v * sa, ORIGIN_XY[1] + u * sa + v * ca)


def _ring(r: Rect) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = r
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def normalize_adithi_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[to_xy(*p) for p in FOOTPRINT_UV]]


def _level(terrain: Any, r: Rect) -> tuple[float, float]:
    u0, u1, v0, v1 = r
    zs = [terrain.sample(*to_xy(u0 + (u1 - u0) * i / 5.0, v0 + (v1 - v0) * j / 4.0)) for i in range(6) for j in range(5)]
    return min(zs) - FOUNDATION_M, max(zs) + 0.15


def build_adithi(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    b = _B(kit)
    # The two main wings share one ground floor level; the south block sits on its own (ground falls south)
    zb_n, zf_n = _level(terrain, (0.5, 97.5, 0.3, 40.0))
    zb_s, zf_s = _level(terrain, (20.0, 92.5, -27.5, -6.5))

    # North wing: green roof, white stair heads along the north parapet
    zr = b.prism(_ring(N_WING), zb_n, zf_n, FLOORS["n"], rgba_roof=CA["green_roof"])
    u = N_WING[0] + 6.0
    while u < N_WING[1] - 6.0:
        kit.box((u - 1.1, u + 1.1, N_WING[3] - 2.6, N_WING[3] - 0.4), zr, zr + 2.2, C["cap"], C["wall"])
        u += 8.0
    # South wing: roof terrace with two blue tank covers
    zr = b.prism(_ring(S_WING), zb_n, zf_n, FLOORS["s"], rgba_roof=CA["terrace"])
    for uu, vv in ((10.0, 12.0), (82.0, 15.0)):
        kit.box((uu - 2.5, uu + 2.5, vv - 1.2, vv + 1.2), zr, zr + 1.0, CA["tank_blue"])
    for uu in (30.0, 60.0):
        b.tank(uu, 18.5, zr)
    # End stair towers, a floor above the north wing
    for r in (NE_TOWER, NW_TOWER):
        b.stair_tower(_ring(r), zb_n, zf_n, FLOORS["n"] + 1)
    _tiled_range(b, zb_n, zf_n)
    # Link and the south block with its east annex
    b.prism(_ring(LINK), min(zb_n, zb_s), min(zf_n, zf_s), FLOORS["link"])
    zr = b.prism(_ring(S_BLOCK), zb_s, zf_s, FLOORS["block"])
    for r in TURF:
        kit.flat(r, zr + 0.06, CA["turf"])
    for r in BLOCK_HEADS:
        kit.box(r, zr, zr + 2.8, C["cap"], C["wall"])
    b.prism(_ring(E_ANNEX), zb_s, zf_s, FLOORS["annex"])
    return kit.world_pts


def _tiled_range(b: _B, z_bottom: float, z_floor: float) -> None:
    """Single-storey range under a red tile lean-to roof, in two halves either side of the link."""
    kit = b.k
    u0, u1, v0, v1 = TILED
    z_eave, z_ridge = z_floor + 3.4, z_floor + 5.2
    for a, c in ((u0, LINK[0]), (LINK[1], u1)):
        r: Rect = (a, c, v0, v1)
        ring = _ring(r)
        for i in (0, 1, 3):  # south, east, west faces (north is the south wing)
            p, q = ring[i], ring[(i + 1) % 4]
            b.wall(p, q, z_bottom, z_floor, C["plinth"])
            b.wall(p, q, z_floor, z_eave, C["wall"])
            if i == 0:
                b.windows(p, q, z_floor, 1, pitch=3.2, width=1.5)
        for p, q in ((ring[1], ring[2]), (ring[3], ring[0])):  # gable triangles up to the wall plate
            hi = p if p[1] > q[1] else q
            lo = q if hi is p else p
            kit.tri([(*lo, z_eave), (*hi, z_eave), (*hi, z_ridge)] if hi is q else [(*lo, z_eave), (*hi, z_ridge), (*hi, z_eave)], C["wall"])
        o = 0.6  # eave overhang
        kit.quad([(a - 0.3, v0 - o, z_eave - 0.25), (c + 0.3, v0 - o, z_eave - 0.25), (c + 0.3, v1, z_ridge), (a - 0.3, v1, z_ridge)], C["tile"])


# -- tree scatter (see pipeline/scatter_legacy.py) --------------------------------------------------
_OUTER: list[tuple[float, float]] = []


def keep_scattered_tree(x: float, y: float) -> bool:
    """False for a scattered tree on, or within 2.6 m of, the new footprint."""
    if not (-260.0 < x < -130.0 and 460.0 < y < 560.0):
        return True
    if not _OUTER:
        _OUTER.extend(normalize_adithi_footprint_rings()[0])
    from .maitheyi_hero import _in_ring, _ring_dist

    return not (_in_ring(x, y, _OUTER) or _ring_dist(x, y, _OUTER) < 2.6)


import scatter_legacy  # noqa: E402

scatter_legacy.register(outline_ids=(HERO_ADITHI_ID,), keep=keep_scattered_tree)
