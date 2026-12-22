"""Academic Block 3 (AB-3): top-view-traced footprint (court, light wells, notches), East front, side elevations
and roofscape, plus Amrita Playground stepped bleachers + goalposts.

The East front follows the owner's photos of 21 Dec 2026: off-white end blocks with three terracotta lattice panels
per floor, terraces that step back between them and the arched glass tower, salmon only on the tower's fluted
pilasters, and two porches: School of Computing on the north side, International School of Law on the south.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from .facade_kit import Kit, along_segment

from .geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_cylinder_vc,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# AB-3 local frame: origin = centre of the East (entrance) wall, +lx runs S->N along that wall,
# +ly runs West into the building, -ly faces outward East toward the access road.
# Traced from Esri World Imagery (pipeline/refs/ab3_sat.jpg): the OSM way/380829415 outline is ~6.2 m too far
# South, so the frame centre sits 6.2 m North of the old OSM-derived East wall centre (-275.84, 395.86).
AB3_EAST_ROT = 1.6413  # +94.04 deg
AB3_EAST_CX = -276.28
AB3_EAST_CY = 402.04

# Plan traced from the annotated Google top view (pipeline/refs/ab3_top_marked.webp / ab3_top_clean.webp), which
# agrees with Esri on overall size. East block spans lx -28.75..28.75 for ly 0..54; the central band + West block are
# ~1.85 m narrower on the South side (lx -26.9..28.75) for ly 54..121.5.
AB3_HALF_LEN = 28.75  # East facade length 57.5 m
AB3_EAST_BLOCK_DEPTH = 54.0
AB3_WEST_SOUTH_LX = -26.9
AB3_DEPTH = 121.5
# Two U-shaped notches open to the West (back) edge (red "U" marks): (lx0, lx1, ly0) running out to AB3_DEPTH
AB3_WEST_NOTCHES = ((-12.1, -5.7, 114.0), (5.7, 12.1, 114.0))
# Eight small open light wells (red dotted marks), 2x2 per block: (lx0, lx1, ly0, ly1)
AB3_LIGHT_WELLS = (
    (-13.0, -6.4, 14.7, 25.5), (6.4, 13.0, 14.7, 25.5),
    (-13.2, -6.2, 31.9, 49.1), (6.2, 13.2, 31.9, 49.1),
    (-12.6, -6.0, 77.1, 95.1), (6.0, 12.6, 77.1, 95.1),
    (-12.4, -5.8, 98.4, 107.1), (5.8, 12.4, 98.4, 107.1),
)
# Big central open court (green mark), CCW in local (lx, ly): includes the block jutting in from the North wall
# (lx 9..18, ly 61..68) and the small South-West corner block (lx -10..-4.5, ly 66..72.5)
AB3_CENTRAL_COURT = (
    (-10.0, 55.5), (18.0, 55.5), (18.0, 61.0), (9.0, 61.0), (9.0, 68.0), (18.0, 68.0),
    (18.0, 72.5), (-4.5, 72.5), (-4.5, 66.0), (-10.0, 66.0),
)
# Rooftop solar arrays read from the top view: (lx0, lx1, ly0, ly1, columns)
AB3_SOLAR_ARRAYS = (
    (-26.3, -16.0, 11.6, 50.9, 3), (15.7, 26.0, 11.4, 52.8, 3), (-3.9, 5.1, 28.8, 52.8, 3),
    (-24.5, -13.0, 73.0, 111.0, 4), (15.4, 26.9, 74.8, 111.7, 4), (-3.3, 5.1, 77.3, 95.1, 3),
    (-24.5, -13.0, 114.7, 118.4, 4), (15.4, 26.9, 114.7, 118.4, 4),
)
# Raised skylight box on the West block roof between the upper light wells: (lx0, lx1, ly0, ly1)
AB3_WEST_SKYLIGHT = (-1.5, 7.6, 104.3, 111.0)


# East front layout in local metres (lx south -> north, ly west; negative ly is towards the road)
AB3_RECESS_LX = 16.6       # the end blocks run from here to the corners
AB3_LATTICE_LX = 19.7      # their lattice-panel part, a little proud of the rest
AB3_LATTICE_LY = -1.4
AB3_TOWER_HX = 6.2
AB3_TOWER_LY = 3.2         # the tower stands about 4 m behind the end blocks
AB3_TERRACE_LY = 9.5       # wall at the back of the stepped terraces
AB3_TERRACE_STEPS = (-1.0, 1.7, 4.4)  # front of the ground, first and second floor terraces
AB3_PORCH_LX = 12.0
AB3_PORCH_HX = 3.3
AB3_BED = (-7.6, 7.6, -5.4, AB3_TOWER_LY)  # planting bed in front of the tower
LETTERING_PATH = Path(__file__).resolve().parents[1] / "data" / "ab3_lettering.json"


def _ab3_world(lx: float, ly: float) -> tuple[float, float]:
    return local_to_world_2d(AB3_EAST_CX, AB3_EAST_CY, lx, ly, AB3_EAST_ROT)


def _ab3_ring_world(local: list[tuple[float, float]], ccw: bool) -> list[tuple[float, float]]:
    ring = [_ab3_world(lx, ly) for lx, ly in local]
    area2 = sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring)))
    if (area2 > 0.0) != ccw:
        ring.reverse()
    return ring


def _ab3_outer_local() -> list[tuple[float, float]]:
    h, d, ws = AB3_HALF_LEN, AB3_DEPTH, AB3_WEST_SOUTH_LX
    r, t, back, front = AB3_RECESS_LX, AB3_TOWER_HX, AB3_TERRACE_LY, AB3_TOWER_LY
    pts: list[tuple[float, float]] = [
        (-h, 0.0), (-r, 0.0), (-r, back), (-t, back), (-t, front), (t, front), (t, back), (r, back), (r, 0.0), (h, 0.0),
        (h, d),
    ]
    for lx0, lx1, ly0 in sorted(AB3_WEST_NOTCHES, key=lambda n: -n[1]):
        pts += [(lx1, d), (lx1, ly0), (lx0, ly0), (lx0, d)]
    pts += [(ws, d), (ws, AB3_EAST_BLOCK_DEPTH), (-h, AB3_EAST_BLOCK_DEPTH)]
    return pts


def _ab3_holes_local() -> list[list[tuple[float, float]]]:
    holes = [list(AB3_CENTRAL_COURT)]
    holes += [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, x1, y0, y1 in AB3_LIGHT_WELLS]
    return holes


def normalize_ab3_footprint_rings(
    outer_ring: list[tuple[float, float]],
) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Replace the mis-registered OSM AB-3 polygon with the plan traced from the annotated top view:
    outer ring with two West notches, the big central court (rings[1]) and eight light wells (rings[2:]).
    Returns ([outer_ccw, *holes_cw], holes_ccw)."""
    del outer_ring
    outer = _ab3_ring_world(_ab3_outer_local(), ccw=True)
    holes_ccw = [_ab3_ring_world(h, ccw=True) for h in _ab3_holes_local()]
    return ([outer] + [list(reversed(h)) for h in holes_ccw], holes_ccw)


def ab3_forecourt_rect() -> tuple[float, float, float, float, float]:
    """World (cx, cy, hx, hy, rot) of the paved floor under both porches (the asphalt is `heroes/ab3_forecourt.py`)."""
    cx, cy = _ab3_world(0.0, -2.8)
    return (cx, cy, 15.6, 1.8, AB3_EAST_ROT)


def ab3_front_clear_discs() -> list[tuple[float, float, float]]:
    """World (x, y, r^2) discs keeping random scatter trees off the forecourt, the porches and the tower bed."""
    spots = ((0.0, -3.0, 8.0), (-12.0, -4.0, 6.0), (12.0, -4.0, 6.0), (-5.0, -12.0, 8.0), (-15.0, -14.5, 7.0),
             (5.0, -10.5, 7.0), (15.0, -8.0, 6.0), (23.0, -5.0, 5.0), (-23.0, -8.0, 5.0))
    return [(*_ab3_world(lx, ly), r * r) for lx, ly, r in spots]


def ab3_front_tree_spots() -> list[tuple[float, float, int, tuple[float, float]]]:
    """World (x, y, tree_type, scale_range) of the entrance planting (0 = palm, 1 = canopy): thick palm clumps in
    front of the tower and the end blocks, and the two big almond trees over the statue lawn."""
    local_spots = (
        (-5.8, 0.2, 0, (0.60, 0.70)), (-2.0, 0.6, 0, (0.66, 0.76)), (2.0, 0.6, 0, (0.66, 0.76)), (5.8, 0.2, 0, (0.60, 0.70)),
        (-4.0, -2.9, 0, (0.46, 0.54)), (0.0, -3.0, 0, (0.44, 0.52)), (4.0, -2.9, 0, (0.46, 0.54)),
        (17.4, -2.2, 0, (0.60, 0.70)), (20.6, -3.4, 0, (0.52, 0.60)),
        (-17.6, -2.2, 0, (0.60, 0.70)), (-20.8, -3.4, 0, (0.50, 0.58)),
        (-29.6, -5.4, 1, (0.95, 1.05)), (-32.5, -11.5, 1, (0.95, 1.10)),
    )
    return [(*_ab3_world(lx, ly), t, sc) for lx, ly, t, sc in local_spots]


def append_ab3_hero_details(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    z_plinth: float,
    z_eave: float,
    z_top: float,
) -> None:
    """Append the East front (owner photos) and the satellite-matched sides and roofscape."""
    del win_lit_bm, win_dark_bm
    rot = AB3_EAST_ROT
    ox, oy, oz = offset_xyz
    c_cream = srgb_hex_to_linear_rgba(HERO_PALETTE["ab3_cream"])
    c_white = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_white"])
    c_tile = srgb_hex_to_linear_rgba(HERO_PALETTE["ab3_roof_tile"])
    c_baluster = srgb_hex_to_linear_rgba(HERO_PALETTE["ab3_jali_dark"])
    c_solar = srgb_hex_to_linear_rgba(HERO_PALETTE["solar_panel"])
    c_solar_line = srgb_hex_to_linear_rgba("#7F8A98")

    n_floors = 4
    step_h = max(2.6, (z_eave - z_plinth) / n_floors)

    def _box(
        lx: float, ly: float, z0: float, z1: float, hx: float, hy: float,
        wall: tuple[float, float, float, float], cap: tuple[float, float, float, float] | None = None,
        emit_bottom: bool = False,
    ) -> None:
        wx, wy = _ab3_world(lx, ly)
        add_box_vc(bm, col_layer, wx, wy, z0, z1, hx, hy, wall, cap, rot_rad=rot, emit_bottom=emit_bottom, offset_xyz=offset_xyz)

    def _v(lx: float, ly: float, z: float) -> bmesh.types.BMVert:
        wx, wy = _ab3_world(lx, ly)
        return bm.verts.new((wx - ox, wy - oy, z - oz))

    _east_front(bm, col_layer, terrain, offset_xyz, z_plinth, step_h, z_top)

    # ---------------------------------------------------------------- Side elevations & roofscape (top view)
    def _lean_edge(
        a: tuple[float, float], b: tuple[float, float], n: tuple[float, float],
        depth: float, z_hi: float, drop: float, color: tuple[float, float, float, float] = c_tile,
    ) -> None:
        """Sloped tile sunshade leaning off the wall edge a->b toward unit normal n (local frame)."""
        (ax, ay), (bx, by) = a, b
        if (bx - ax) * n[1] - (by - ay) * n[0] > 0:
            (ax, ay), (bx, by) = (bx, by), (ax, ay)
        z_lo = z_hi - drop
        oax, oay = ax + n[0] * depth, ay + n[1] * depth
        obx, oby = bx + n[0] * depth, by + n[1] * depth
        add_quad_vc(bm, col_layer, _v(oax, oay, z_lo), _v(obx, oby, z_lo), _v(bx, by, z_hi), _v(ax, ay, z_hi), color)
        add_quad_vc(bm, col_layer, _v(oax, oay, z_lo - 0.16), _v(obx, oby, z_lo - 0.16), _v(obx, oby, z_lo), _v(oax, oay, z_lo), color)
        add_quad_vc(bm, col_layer, _v(ax, ay, z_lo - 0.16), _v(bx, by, z_lo - 0.16), _v(obx, oby, z_lo - 0.16), _v(oax, oay, z_lo - 0.16), c_white)

    def _openings(half: float) -> list[float]:
        count = max(1, int((2.0 * half - 0.6) / 3.0))
        return [(i - (count - 1) / 2.0) * (2.0 * half / count) for i in range(count)] if half > 0.9 else []

    def _parapet(a: tuple[float, float], b: tuple[float, float], n: tuple[float, float], z0: float, h: float = 1.0) -> None:
        """White roof-edge wall on an axis-aligned edge, scrollwork openings facing outward n."""
        (ax, ay), (bx, by) = a, b
        t = 0.14
        if abs(ax - bx) < 1e-6:
            half = abs(by - ay) * 0.5
            cy_ = (ay + by) * 0.5
            _box(ax - n[0] * t, cy_, z0, z0 + h, t, half, c_white)
            for off in _openings(half):
                _box(ax + n[0] * 0.02, cy_ + off, z0 + h * 0.25, z0 + h * 0.76, 0.03, 0.62, c_baluster)
        else:
            half = abs(bx - ax) * 0.5
            cx_ = (ax + bx) * 0.5
            _box(cx_, ay - n[1] * t, z0, z0 + h, half, t, c_white)
            for off in _openings(half):
                _box(cx_ + off, ay + n[1] * 0.02, z0 + h * 0.25, z0 + h * 0.76, 0.62, 0.03, c_baluster)

    # Long North & South sides and the West (back) elevation: tile sunshade per floor + eave + balustrade
    h, d, ws = AB3_HALF_LEN, AB3_DEPTH, AB3_WEST_SOUTH_LX
    side_edges: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = [
        ((h, AB3_LATTICE_LY), (h, d), (1.0, 0.0)),
        ((-h, AB3_LATTICE_LY), (-h, AB3_EAST_BLOCK_DEPTH), (-1.0, 0.0)),
        ((ws, AB3_EAST_BLOCK_DEPTH), (ws, d), (-1.0, 0.0)),
    ]
    west_breaks = sorted(x for n_ in AB3_WEST_NOTCHES for x in n_[:2])
    west_xs = [ws, *west_breaks, h]
    for i in range(0, len(west_xs) - 1, 2):
        side_edges.append(((west_xs[i], d), (west_xs[i + 1], d), (0.0, 1.0)))
    for a_, b_, n_ in side_edges:
        for fl in range(1, n_floors):
            _lean_edge(a_, b_, n_, 1.1, z_plinth + fl * step_h + 0.15, 0.5)
        _lean_edge(a_, b_, n_, 1.2, z_top + 0.15, 0.55)
        _parapet(a_, b_, n_, z_top + 0.15)
    _parapet((-h, AB3_EAST_BLOCK_DEPTH), (ws, AB3_EAST_BLOCK_DEPTH), (0.0, 1.0), z_top + 0.15)
    for lx0, lx1, ly0 in AB3_WEST_NOTCHES:
        for a_, b_, n_ in (((lx0, ly0), (lx1, ly0), (0.0, 1.0)), ((lx0, ly0), (lx0, d), (1.0, 0.0)), ((lx1, ly0), (lx1, d), (-1.0, 0.0))):
            for fl in range(1, n_floors):
                _lean_edge(a_, b_, n_, 0.8, z_plinth + fl * step_h + 0.15, 0.4)
            _lean_edge(a_, b_, n_, 0.9, z_top + 0.15, 0.45)
        _parapet((lx0, ly0), (lx1, ly0), (0.0, 1.0), z_top + 0.15)
        _parapet((lx0, ly0), (lx0, d), (1.0, 0.0), z_top + 0.15)
        _parapet((lx1, ly0), (lx1, d), (-1.0, 0.0), z_top + 0.15)

    # Light wells: the real roof shows a broad terracotta Mangalore-tile funnel (mitred hip, ~2 m per side) sloping
    # down into each dark opening (z-up from Google z20 top view: tile band ~2-3.5 m wide, opening only ~2 m).
    def _tile_funnel(x0: float, x1: float, y0: float, y1: float, dx: float, dy: float, z_hi: float, drop: float) -> None:
        z_lo = z_hi - drop
        dx = min(dx, (x1 - x0) * 0.5 - 0.9)
        dy = min(dy, (y1 - y0) * 0.5 - 0.9)
        outer = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        inner = [(x0 + dx, y0 + dy), (x1 - dx, y0 + dy), (x1 - dx, y1 - dy), (x0 + dx, y1 - dy)]
        for k in range(4):
            k2 = (k + 1) % 4
            add_quad_vc(bm, col_layer, _v(*inner[k2], z_lo), _v(*inner[k], z_lo), _v(*outer[k], z_hi), _v(*outer[k2], z_hi), c_tile)
        # thin white coping on the roof-level rim so the tile band reads against the grey slab
        for k in range(4):
            k2 = (k + 1) % 4
            (ax, ay), (bx, by) = outer[k], outer[k2]
            _box((ax + bx) * 0.5, (ay + by) * 0.5, z_hi - 0.02, z_hi + 0.12, max(0.1, abs(bx - ax) * 0.5), max(0.1, abs(by - ay) * 0.5), c_white)

    for x0, x1, y0, y1 in AB3_LIGHT_WELLS:
        _tile_funnel(x0, x1, y0, y1, 2.15, 2.3, z_top + 0.2, 1.15)

    # Central court: broad tile roofs along both long edges, narrow tile rims elsewhere
    court = AB3_CENTRAL_COURT
    for i in range(len(court)):
        (ax, ay), (bx, by) = court[i], court[(i + 1) % len(court)]
        ln = math.hypot(bx - ax, by - ay)
        n_in = (-(by - ay) / ln, (bx - ax) / ln)
        is_long = abs(ay - by) < 1e-6 and ln > 20.0
        _lean_edge((ax, ay), (bx, by), n_in, 3.8 if is_long else 1.6, z_top + 0.25, 1.4 if is_long else 0.75, c_tile)

    # Solar arrays in columns
    for x0, x1, y0, y1, cols in AB3_SOLAR_ARRAYS:
        gap = 0.7
        w = (x1 - x0 - gap * (cols - 1)) / cols
        for c in range(cols):
            cx_ = x0 + w * 0.5 + c * (w + gap)
            _box(cx_, (y0 + y1) * 0.5, z_top - 0.05, z_top + 0.5, w * 0.5, (y1 - y0) * 0.5, c_solar)
            # pale frame lines between the rows of panel tables (Google z20 shows a ~1.7 m row pitch)
            n_rows = max(2, int((y1 - y0) / 1.7))
            pitch = (y1 - y0) / n_rows
            for r in range(1, n_rows):
                yy = y0 + r * pitch
                add_quad_vc(bm, col_layer, _v(cx_ - w * 0.5, yy - 0.07, z_top + 0.515), _v(cx_ + w * 0.5, yy - 0.07, z_top + 0.515),
                            _v(cx_ + w * 0.5, yy + 0.07, z_top + 0.515), _v(cx_ - w * 0.5, yy + 0.07, z_top + 0.515), c_solar_line)

    # Raised skylight box on the West block
    sx0, sx1, sy0, sy1 = AB3_WEST_SKYLIGHT
    _box((sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, z_top - 0.1, z_top + 1.4, (sx1 - sx0) * 0.5, (sy1 - sy0) * 0.5, c_white)
    _box((sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, z_top + 1.4, z_top + 1.55, (sx1 - sx0) * 0.5 - 0.9, (sy1 - sy0) * 0.5 - 0.9, c_baluster)


class _Front:
    """The East front in local metres: u = lx (south -> north), v = ly (negative towards the road)."""

    def __init__(self, bm: bmesh.types.BMesh, col: Any, terrain: Any, offset_xyz: tuple[float, float, float],
                 z_plinth: float, step_h: float, z_top: float) -> None:
        self.kit = Kit(bm, col, None, None, offset_xyz, to_xy=_ab3_world)
        self.terrain = terrain
        self.z0, self.step, self.z_top = z_plinth, step_h, z_top
        self.c = {k: srgb_hex_to_linear_rgba(HERO_PALETTE[v]) for k, v in {
            "wall": "ab3_cream", "white": "stucco_white", "tile": "ab3_roof_tile", "salmon": "ab3_pilaster",
            "lattice": "ab3_lattice", "lattice_dark": "ab3_lattice_dark", "glass": "ab3_glass_blue",
            "mullion": "ab3_mullion", "vent": "ab3_vent", "scroll": "ab3_jali_dark", "recess": "portico_dark",
            "sign": "ab3_sign", "groove": "ab3_pilaster_groove", "soffit": "ab3_soffit",
        }.items()}

    def floor(self, n: float) -> float:
        return self.z0 + n * self.step

    def ground(self, u: float, v: float) -> float:
        return self.terrain.sample(*_ab3_world(u, v))

    def tile_skirt(self, u0: float, u1: float, v: float, z: float, depth: float, drop: float, ends: str = "") -> None:
        """Tiled sunshade sloping out of an east-facing wall; `ends` closes it round the corner on "s" / "n"."""
        k, c = self.kit, self.c
        o0, o1 = u0 - (depth if "s" in ends else 0.0), u1 + (depth if "n" in ends else 0.0)
        lo, vo = z - drop, v - depth
        k.quad([(o0, vo, lo), (o1, vo, lo), (u1, v, z), (u0, v, z)], c["tile"])
        k.quad([(o0, vo, lo - 0.16), (o1, vo, lo - 0.16), (o1, vo, lo), (o0, vo, lo)], c["white"])
        k.quad([(o0, vo, lo - 0.16), (u0, v, lo - 0.16), (u1, v, lo - 0.16), (o1, vo, lo - 0.16)], c["soffit"])

    def side_skirt(self, u: float, v0: float, v1: float, z: float, depth: float, drop: float, out: float,
                   wrap: float = 0.0) -> None:
        """The same sunshade on a wall facing south (`out` = -1) or north (+1), from v0 back to v1."""
        k, c = self.kit, self.c
        lo, uo, vf = z - drop, u + out * depth, v0 - wrap
        top = [(uo, vf, lo), (uo, v1, lo), (u, v1, z), (u, v0, z)]
        rim = [(uo, vf, lo - 0.16), (uo, v1, lo - 0.16), (uo, v1, lo), (uo, vf, lo)]
        low = [(uo, vf, lo - 0.16), (u, v0, lo - 0.16), (u, v1, lo - 0.16), (uo, v1, lo - 0.16)]
        for pts, rgba in ((top, c["tile"]), (rim, c["white"]), (low, c["soffit"])):
            k.quad(pts if out > 0 else pts[::-1], rgba)

    def gablet(self, u: float, v: float, z: float, half: float, rise: float, back: float) -> None:
        """Small pointed gable riding on a tile skirt: white edge, terracotta centre."""
        k, c = self.kit, self.c
        apex, tail = (u, v, z + rise), (u, v + back, z + rise)
        k.quad([(u - half, v, z), apex, tail, (u - half, v + back, z)][::-1], c["tile"])
        k.quad([(u + half, v, z), (u + half, v + back, z), tail, apex], c["tile"])
        k.tri([(u - half, v, z), (u + half, v, z), apex], c["white"])
        k.tri([(u - half * 0.62, v - 0.03, z + 0.06), (u + half * 0.62, v - 0.03, z + 0.06),
               (u, v - 0.03, z + 0.06 + rise * 0.6)], c["tile"])

    def parapet(self, a: tuple[float, float], b: tuple[float, float], z: float, height: float = 1.05,
                posts: bool = True) -> None:
        """White roof-edge wall with scrollwork openings between piers, facing right of a -> b."""
        k, c = self.kit, self.c
        length, t = math.dist(a, b), 0.24
        ia, ib = along_segment(a, b, 0.0, -t), along_segment(a, b, length, -t)
        k.strip(a, b, 0.0, length, z, z + height, c["white"])
        k.quad([(*ib, z), (*ia, z), (*ia, z + height), (*ib, z + height)], c["white"])
        k.quad([(*a, z + height), (*b, z + height), (*ib, z + height), (*ia, z + height)], c["white"])
        k.strip(a, b, 0.0, length, z + height - 0.13, z + height, c["wall"], proud=0.06)
        count = max(1, round((length - 0.6) / 2.1))
        pitch = (length - 0.6) / count
        half = min(0.62, pitch * 0.33)
        for i in range(count):
            d = 0.3 + pitch * (i + 0.5)
            k.strip(a, b, d - half, d + half, z + height * 0.24, z + height * 0.78, c["scroll"], proud=0.03)
        for d in ((0.0, length) if posts else ()):
            pu, pv = along_segment(a, b, d, -t / 2.0)
            k.box((pu - 0.24, pu + 0.24, pv - 0.24, pv + 0.24), z, z + height + 0.28, c["white"])

    def letters(self, key: str, u: float, v: float, z: float, height: float, max_width: float) -> None:
        """One traced line of lettering centred on u, facing the road."""
        wall_lettering(self.kit, (u - 5.0, v), (u + 5.0, v), key, 5.0, z, height, max_width, self.c["white"], proud=0.0)


def wall_lettering(kit: Kit, a: tuple[float, float], b: tuple[float, float], key: str, d_mid: float, z: float,
                   height: float, max_width: float, rgba: Any, proud: float = 0.08) -> None:
    """One traced line from `data/ab3_lettering.json`, centred `d_mid` metres along any wall a -> b."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs, ys = [p[0] for loop in loops for p in loop], [p[1] for loop in loops for p in loop]
    k = min(height / (max(ys) - min(ys)), max_width / (max(xs) - min(xs)))
    mid, low = (max(xs) + min(xs)) / 2.0, min(ys)
    for shape in _letter_shapes(loops):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in loop] for loop in shape]):
            p, q, r = (points[i] for i in tri)
            if (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0.0:
                q, r = r, q
            kit.tri([(*along_segment(a, b, d_mid + (x - mid) * k, proud), z + (y - low) * k) for x, y in (p, q, r)], rgba)


def _letter_shapes(loops: list) -> list[list]:
    """Group letter outlines into [outer, hole, ...]."""
    def inside(p, ring) -> bool:
        hit = False
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
                hit = not hit
        return hit

    outers = [loop for loop in loops if sum(inside(loop[0], o) for o in loops if o is not loop) % 2 == 0]
    return [[o, *(h for h in loops if not any(h is x for x in outers) and inside(h[0], o))] for o in outers]


def _east_front(bm: bmesh.types.BMesh, col: Any, terrain: Any, offset_xyz: tuple[float, float, float],
                z_plinth: float, step_h: float, z_top: float) -> None:
    f = _Front(bm, col, terrain, offset_xyz, z_plinth, step_h, z_top)
    _tower(f)
    for side in (-1.0, 1.0):
        _end_block(f, side)
        _terraces(f, side)
        _porch(f, side)


def _tower(f: _Front) -> None:
    """Five-floor tower: salmon fluted corner pilasters, tall arched window in a white surround, tiled eave."""
    k, c = f.kit, f.c
    hx, v0, v1 = AB3_TOWER_HX, AB3_TOWER_LY - 0.35, 13.2
    z_eave = f.z_top + f.step * 0.95
    z_base = f.ground(0.0, v0) - 1.5
    k.box((-hx, hx, v0, v0 + 0.6), z_base, f.z_top, c["wall"])
    k.box((-hx, hx, v0, v1), f.z_top - 0.4, z_eave, c["wall"])
    for side in (-1.0, 1.0):
        a, b = sorted((side * hx, side * (hx - 0.95)))
        z_cap = z_eave - 1.0
        k.box((a - 0.08, b + 0.08, v0 - 0.18, v0 + 0.9), f.z0, z_cap, c["salmon"])
        for n in (0.24, 0.48, 0.72):
            k.strip((a, v0), (b, v0), n - 0.04, n + 0.04, f.z0, z_cap - 0.1, c["groove"], proud=0.2)
        k.box((a - 0.2, b + 0.2, v0 - 0.3, v0 + 1.0), z_cap, z_cap + 0.5, c["white"])
        # slimmer pilaster and floor bands on the tower's side walls
        wall = ((hx, v0), (hx, v1)) if side > 0 else ((-hx, v1), (-hx, v0))
        flip = (lambda d: d) if side > 0 else (lambda d: (v1 - v0) - d)
        d0, d1 = sorted((flip(5.4), flip(6.0)))
        k.strip(*wall, d0, d1, f.floor(3) - 1.0, z_eave - 0.5, c["salmon"], proud=0.1)
        d0, d1 = sorted((flip(1.0), flip(6.2)))
        for n in (3, 4):
            k.strip(*wall, d0, d1, f.floor(n) - 0.12, f.floor(n) + 0.1, c["salmon"], proud=0.08)
        for d in (2.6, 8.2):
            d0, d1 = sorted((flip(d - 0.75), flip(d + 0.75)))
            k.strip(*wall, d0, d1, f.floor(4) + 0.9, f.floor(4) + 2.5, c["vent"], proud=0.06)

    # arched window
    half, z_sill, z_spring = 1.9, f.floor(1) + 0.4, z_eave - 2.75
    front = ((-hx, v0), (hx, v0))
    k.strip(*front, hx - half, hx + half, z_sill, z_spring, c["glass"], proud=0.05)
    segs = 12
    for i in range(segs):
        t0, t1 = math.pi * i / segs, math.pi * (i + 1) / segs
        def at(r: float, t: float, proud: float) -> tuple[float, float, float]:
            return (r * math.cos(t), v0 - proud, z_spring + r * math.sin(t))
        k.tri([(0.0, v0 - 0.05, z_spring), at(half, t1, 0.05), at(half, t0, 0.05)][::-1], c["glass"])
        for r0, r1, key, proud in ((half, half + 0.42, "salmon", 0.12), (half + 0.42, half + 0.85, "white", 0.16)):
            k.quad([at(r0, t0, proud), at(r1, t0, proud), at(r1, t1, proud), at(r0, t1, proud)][::-1], c[key])
    for side in (-1.0, 1.0):
        a, b = sorted((side * half, side * (half + 0.85)))
        k.box((a, b, v0 - 0.2, v0), z_sill - 0.4, z_spring - 0.5, c["white"])
        for n in (0.28, 0.56):
            k.strip((a, v0), (b, v0), n - 0.03, n + 0.03, z_sill, z_spring - 0.6, c["soffit"], proud=0.22)
        k.box((a - 0.1, b + 0.1, v0 - 0.3, v0), z_spring - 0.5, z_spring, c["salmon"])
        for n in (1, 2, 3):
            z = f.floor(n) + 0.95 + 0.25 * n
            u = side * (hx - 2.0)
            k.strip(*front, hx + u - 0.45, hx + u + 0.45, z, z + 1.75, c["glass"], proud=0.05)
            k.strip(*front, hx + u - 0.45, hx + u + 0.45, z + 0.84, z + 0.9, c["mullion"], proud=0.07)
    for u in (-half * 0.6, -half * 0.2, half * 0.2, half * 0.6):
        k.strip(*front, hx + u - 0.03, hx + u + 0.03, z_sill, z_spring + math.sqrt(half * half - u * u), c["mullion"], proud=0.07)
    rows = 9
    for i in range(1, rows + 1):
        z = z_sill + (z_spring - z_sill) * i / rows
        k.strip(*front, hx - half, hx + half, z - 0.03, z + 0.03, c["mullion"], proud=0.08)

    # tiled eave all round, gablet over the arch, parapet
    f.tile_skirt(-hx, hx, v0, z_eave + 0.45, 1.5, 0.75, ends="sn")
    for out in (-1.0, 1.0):
        f.side_skirt(out * hx, v0, v1, z_eave + 0.45, 1.5, 0.75, out, wrap=1.5)
    f.gablet(0.0, v0 - 1.55, z_eave - 0.2, 1.0, 1.0, 1.5)
    k.box((-hx, hx, v0, v1), z_eave - 0.05, z_eave + 0.45, c["wall"], srgb_hex_to_linear_rgba("#BDB9B1"))
    f.parapet((-hx, v0), (hx, v0), z_eave + 0.45)
    f.parapet((hx, v0), (hx, v1), z_eave + 0.45, posts=False)
    f.parapet((hx, v1), (-hx, v1), z_eave + 0.45)
    f.parapet((-hx, v1), (-hx, v0), z_eave + 0.45, posts=False)


def _end_block(f: _Front, side: float) -> None:
    """Corner block: three lattice panels per floor, and a plainer strip with vent slits next to the terraces."""
    k, c = f.kit, f.c
    lo, hi = sorted((side * AB3_LATTICE_LX, side * (AB3_HALF_LEN + 0.12)))
    v = AB3_LATTICE_LY
    z_bottom = min(f.ground(lo, v), f.ground(hi, v)) - 1.5
    k.box((lo, hi, v, 0.5), z_bottom, f.z_top, c["wall"])
    a, b, mid = (lo, v), (hi, v), (hi - lo) / 2.0
    for n in range(4):
        z = f.floor(n) + f.step * 0.46
        for d in (mid - 2.95, mid, mid + 2.95):
            k.strip(a, b, d - 1.3, d + 1.3, z, z + 1.45, c["lattice_dark"], proud=0.03)
            for i in range(9):  # open terracotta blocks read as an upright weave from the road
                e = d - 1.3 + 2.6 * (i + 0.5) / 9
                k.strip(a, b, e - 0.09, e + 0.09, z, z + 1.45, c["lattice"], proud=0.05)
            for i in range(4):
                e = z + 1.45 * (i + 0.5) / 4
                k.strip(a, b, d - 1.3, d + 1.3, e - 0.07, e + 0.07, c["lattice"], proud=0.06)

    # vent strip between the lattice part and the terraces
    s0, s1 = sorted((side * AB3_RECESS_LX, side * AB3_LATTICE_LX))
    k.box((s0, s1, -0.12, 0.3), z_bottom, f.z_top, c["wall"])
    inner = side * AB3_RECESS_LX
    for n in range(4):
        z = f.floor(n + 1)
        k.strip((s0, -0.12), (s1, -0.12), 0.55, 2.55, z - 1.05, z - 0.55, c["vent"], proud=0.04)
        if n in (1, 2):
            f.tile_skirt(s0, s1, -0.12, z + 0.2, 1.2, 0.55, ends="s" if side > 0 else "n")
            f.side_skirt(inner, -0.12, 6.0 if n == 2 else 3.4, z + 0.2, 1.2, 0.55, -side, wrap=1.2)
    # salmon pilaster on the face towards the terraces
    wall = ((inner, 9.5), (inner, 0.0)) if side > 0 else ((inner, 0.0), (inner, 9.5))
    d0, d1 = (5.0, 5.55) if side > 0 else (3.95, 4.5)
    k.strip(*wall, d0, d1, f.floor(2), f.z_top, c["salmon"], proud=0.08)

    # roof edge: skirt, gablet and parapet (the long sides get theirs with the side elevations)
    outer = "n" if side > 0 else "s"
    f.tile_skirt(lo, hi, v, f.z_top + 0.35, 1.35, 0.65, ends=outer)
    f.tile_skirt(s0, s1, -0.12, f.z_top + 0.35, 1.35, 0.65, ends="s" if side > 0 else "n")
    f.side_skirt(inner, -0.12, AB3_TERRACE_LY, f.z_top + 0.35, 1.35, 0.65, -side, wrap=1.35)
    f.gablet((lo + hi) / 2.0, v - 1.4, f.z_top - 0.22, 0.95, 0.95, 1.4)
    k.box((min(s0, lo), max(s1, hi), v + 0.02, 0.5), f.z_top - 0.05, f.z_top + 0.35, c["wall"])
    f.parapet((lo, v), (hi, v), f.z_top + 0.35)
    f.parapet((s0, -0.12), (s1, -0.12), f.z_top + 0.35)
    f.parapet(wall[0], wall[1], f.z_top + 0.35, posts=False)


def _terraces(f: _Front, side: float) -> None:
    """Three terraces stepping back between the tower and the end block, each with a tiled edge and a parapet."""
    k, c = f.kit, f.c
    u0, u1 = sorted((side * AB3_TOWER_HX, side * AB3_RECESS_LX))
    back = AB3_TERRACE_LY + 0.1
    for n, v in enumerate(AB3_TERRACE_STEPS):
        z0 = f.floor(n) if n else min(f.ground(u0, v), f.ground(u1, v)) - 1.0
        z1 = f.floor(n + 1)
        a, b, length = (u0, v), (u1, v), u1 - u0
        k.box((u0, u1, v, back), z0, z1, c["wall"], srgb_hex_to_linear_rgba("#C9C2B6"))
        if n:  # open corridor behind the parapet of the terrace in front
            for d in (length * 0.25, length * 0.75):
                k.strip(a, b, d - 2.2, d + 2.2, z0 + 0.1, z1 - 0.55, c["recess"], proud=0.03)
        f.tile_skirt(u0, u1, v, z1 + 0.1, 1.5, 0.75)
        f.gablet((u0 + u1) / 2.0, v - 1.55, z1 - 0.55, 0.95, 0.95, 1.5)
        f.parapet(a, b, z1 + 0.1)
    # top floor: the corridor wall at the back, under the main eave
    a, b = (u0, AB3_TERRACE_LY), (u1, AB3_TERRACE_LY)
    f.tile_skirt(u0, u1, AB3_TERRACE_LY, f.z_top + 0.35, 2.4, 0.8)
    f.gablet((u0 + u1) / 2.0, AB3_TERRACE_LY - 2.45, f.z_top - 0.4, 0.95, 0.95, 2.0)
    k.strip(a, b, 0.0, u1 - u0, f.z_top - 0.1, f.z_top + 0.35, c["wall"])
    f.parapet(a, b, f.z_top + 0.35)


def _porch(f: _Front, side: float) -> None:
    """Entrance porch: two fluted columns, tiled roof with a gablet, and the maroon school sign on the parapet."""
    k, c = f.kit, f.c
    u, hx, v_front, v_back = side * AB3_PORCH_LX, AB3_PORCH_HX, -6.0, AB3_TERRACE_STEPS[0]
    z_eave = f.floor(1) - 0.3
    z_floor = f.ground(u, -3.5) + 0.2
    k.strip((u - hx, v_back), (u + hx, v_back), 0.5, 2 * hx - 0.5, z_floor, z_eave - 0.25, c["recess"], proud=0.04)
    for du in (-hx + 0.35, hx - 0.35):
        x, v, g = u + du, v_front + 0.75, f.ground(u + du, v_front + 0.75)
        k.box((x - 0.46, x + 0.46, v - 0.46, v + 0.46), g - 0.6, g + 0.75, c["white"])
        k.box((x - 0.3, x + 0.3, v - 0.3, v + 0.3), g + 0.75, z_eave - 0.3, c["white"])
        for n in (-0.13, 0.0, 0.13):
            k.strip((x - 0.3, v - 0.3), (x + 0.3, v - 0.3), 0.3 + n - 0.025, 0.3 + n + 0.025, g + 1.0, z_eave - 0.5,
                    c["soffit"], proud=0.02)
        k.box((x - 0.42, x + 0.42, v - 0.42, v + 0.42), z_eave - 0.3, z_eave, c["white"])
    # roof: front and side slopes up to the parapet
    base = (u - hx - 0.8, u + hx + 0.8, v_front - 0.3, v_back)
    top = (u - hx, u + hx, -3.6, v_back)
    z_roof = z_eave + 1.1
    for wall in ("s", "e", "w"):
        (a, b), (d, e) = _rect_edge(base, wall), _rect_edge(top, wall)
        k.quad([(*a, z_eave), (*b, z_eave), (*e, z_roof), (*d, z_roof)], c["tile"])
        k.quad([(*a, z_eave - 0.18), (*b, z_eave - 0.18), (*b, z_eave), (*a, z_eave)], c["white"])
    k.quad([(base[0], base[3], z_eave - 0.18), (base[1], base[3], z_eave - 0.18), (base[1], base[2], z_eave - 0.18),
            (base[0], base[2], z_eave - 0.18)], c["soffit"])
    k.flat(top, z_roof, srgb_hex_to_linear_rgba("#C9C2B6"))
    f.gablet(u, base[2] - 0.05, z_eave + 0.02, 1.0, 1.05, 2.4)
    v = top[2]
    f.parapet((top[0], v), (top[1], v), z_roof - 0.05, 1.25)
    f.parapet((top[1], v), (top[1], v_back), z_roof - 0.05, 1.25, posts=False)
    f.parapet((top[0], v_back), (top[0], v), z_roof - 0.05, 1.25, posts=False)

    z = z_roof + 0.02
    face = v - 0.16
    if side > 0:  # Computer Science and Engineering, School of Computing
        k.box((u - 2.0, u + 2.0, face, v), z, z + 1.95, c["sign"])
        f.letters("amrita", u + 0.2, face - 0.02, z + 1.3, 0.36, 2.4)
        f.letters("cse", u, face - 0.02, z + 0.86, 0.17, 3.6)
        f.letters("computing", u, face - 0.02, z + 0.4, 0.29, 3.6)
    else:
        k.box((u - 3.1, u + 3.1, face, v), z, z + 1.5, c["sign"])
        f.letters("amrita", u - 1.7, face - 0.02, z + 0.62, 0.4, 2.3)
        k.strip((u - 3.1, face), (u + 3.1, face), 2.72, 2.75, z + 0.35, z + 1.2, c["white"], proud=0.02)
        f.letters("international", u + 1.35, face - 0.02, z + 0.84, 0.33, 3.0)
        f.letters("law", u + 1.35, face - 0.02, z + 0.36, 0.33, 3.0)


def _rect_edge(rect: tuple[float, float, float, float], side: str) -> tuple[tuple[float, float], tuple[float, float]]:
    u0, u1, v0, v1 = rect
    return {"s": ((u0, v0), (u1, v0)), "e": ((u1, v0), (u1, v1)), "w": ((u0, v1), (u0, v0))}[side]


def append_playground_bleachers_and_goals(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    gcx: float,
    gcy: float,
    pitch_ang_rad: float,
    pg_flat_z: float | None,
) -> None:
    """Build Photo-3-accurate 6-tier white bleachers with terracotta stair aisles, charcoal track wall & football goals."""
    c_white = srgb_hex_to_linear_rgba(HERO_PALETTE["bleacher_white"])
    c_stair = srgb_hex_to_linear_rgba(HERO_PALETTE["terracotta_portal"])
    c_wall = srgb_hex_to_linear_rgba(HERO_PALETTE["charcoal_wall"])
    c_goal = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_white"])

    # Placed north of way/531088132 (ends at y=-29.8) & strictly west of athletics track oval (x>=181)
    stand_cx, stand_cy = 171.8, 16.0
    stand_rot = -0.108
    pg_z = pg_flat_z if pg_flat_z is not None else terrain.sample(stand_cx, stand_cy)
    base_z = pg_z - 1.2

    # 1. Long dark-charcoal perimeter retaining wall with white coping overlooking pitch (foreground of Photo 3)
    wx_wall, wy_wall = local_to_world_2d(stand_cx, stand_cy, 5.6, 0.0, stand_rot)
    add_box_vc(bm, col_layer, wx_wall, wy_wall, base_z, pg_z + 1.35, 0.48, 29.0, c_wall, c_white, rot_rad=stand_rot)
    add_box_vc(bm, col_layer, wx_wall, wy_wall, pg_z + 1.35, pg_z + 1.56, 0.56, 29.2, c_white, c_white, rot_rad=stand_rot)

    # 2. 6-tier stepped white concrete bleachers with 3 terracotta-orange stair aisles
    for tier in range(6):
        lx = 3.2 - tier * 1.15
        z1 = pg_z + 0.55 + tier * 0.58
        tx, ty = local_to_world_2d(stand_cx, stand_cy, lx, 0.0, stand_rot)
        add_box_vc(bm, col_layer, tx, ty, base_z, z1, 0.62, 28.0, c_white, c_white, rot_rad=stand_rot)

    for stair_ly in (-18.0, 0.0, 18.0):
        for tier in range(6):
            lx = 3.25 - tier * 1.15
            z1 = pg_z + 0.61 + tier * 0.58
            sx, sy = local_to_world_2d(stand_cx, stand_cy, lx, stair_ly, stand_rot)
            add_box_vc(bm, col_layer, sx, sy, base_z, z1, 0.64, 1.15, c_stair, c_stair, rot_rad=stand_rot)

    # 3. Twin white football goalposts at both ends of central soccer pitch
    ca, sa = math.cos(pitch_ang_rad), math.sin(pitch_ang_rad)
    goal_z = pg_z - 0.1
    goal_h = 2.6
    goal_hw = 3.7
    nx, ny = -sa, ca
    for end_sign in (-1.0, 1.0):
        gx = gcx + end_sign * ca * 48.0
        gy = gcy + end_sign * sa * 48.0
        for p_sign in (-1.0, 1.0):
            px, py = gx + p_sign * nx * goal_hw, gy + p_sign * ny * goal_hw
            add_cylinder_vc(bm, col_layer, px, py, goal_z, pg_z + goal_h, 0.11, 0.11, 6, c_goal, c_goal)
        add_box_vc(
            bm, col_layer, gx, gy, pg_z + goal_h - 0.14, pg_z + goal_h + 0.04,
            0.11, goal_hw + 0.11, c_goal, c_goal, rot_rad=pitch_ang_rad, emit_bottom=True,
        )
