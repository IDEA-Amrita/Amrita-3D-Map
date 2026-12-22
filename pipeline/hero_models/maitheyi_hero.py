"""Maitheyi (Mythreyi) Bhavanam: UG girls' hostel, a three-floor ring round an open court, plus its SW annex.

Traced from the owner's Google 3D top view (refs/maitheyi_top_google.webp, 2026) and the Esri
satellite (refs/maitheyi_sat.jpg), with Esri roofs moved 4 m south to their footing (the imagery
leans north, as at AB-1). Local frame: u = metres along the north facade (east), v = metres north,
origin at the ring's south-west corner, rotated -2.97 deg like the OSM outline (way/380702807).

  - The ring: west wing 12 m deep, north wing 9.5 m, east and south wings ~8.5 m, round a 46 x 42 m
    court. The court faces of the west and north wings, and the long south face, are saw-toothed
    room bays (the light/dark checker on both images); the east and south court faces are open
    corridors.
  - Taller stair towers: NW (projecting north), NE (chamfered), SW (west face), and a lift core on the
    court side of the south wing (the block Google blurs).
  - South entrance: a stepped block falling 3 -> 2 floors southward, with a white barrel-vaulted
    hall beside it.
  - SW annex (the old OSM way/380702808): three floors like the ring with a rooftop pergola frame, solar rows and a
    small tiled room at its west end; a lower two-floor link joins it to the entrance block.
  - In the court: a small tiled building and a tiled covered walkway from the lift core.
Facades follow ground-level footage of this hostel (YouTube shorts of the courtyard, 2022): white
walls with a pink tinge, terracotta window surrounds, sunshades and string courses, a red coping with
small crests, lawn with stone benches and slab paths inside. No photo of the front porch was found: it
follows the campus hostel porch style (flared red-edged canopy on paired white columns, blue name board).
"""

from __future__ import annotations

import json
import math
from typing import Any

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from .asb_hero import LETTERING_PATH, _shapes
from .facade_kit import Kit, along_segment, bay_centres, edge_of
from .geom_helpers import srgb_hex_to_linear_rgba

FLOOR_STEP_M = 3.15
FLOORS = 3  # confirmed by the user, 2026-12-02 (G+2)
FOUNDATION_M = 1.5
PARAPET_M = 0.9

ORIGIN_XY = (37.0, -244.2)
ROTATION_RAD = math.atan2(-3.5, 67.5)

Rect = tuple[float, float, float, float]

# Ring and court
RING: Rect = (0.0, 66.3, 0.0, 61.0)
COURT: Rect = (12.0, 58.0, 9.0, 51.5)
CORE: Rect = (25.0, 34.5, 9.0, 15.0)  # lift/stair core on the court side of the south wing
# Towers and projections (u0, u1, v0, v1, floors)
NW_TOWER: Rect = (-1.5, 9.0, 61.0, 69.0)
NW_STEP: Rect = (9.0, 14.0, 61.0, 64.0)
NE_TOWER = [(56.0, 61.0), (65.3, 61.0), (65.3, 64.5), (62.3, 67.5), (56.0, 67.5)]
SW_TOWER: Rect = (-9.5, 0.0, 1.0, 10.5)
SE_BLOCK = [(58.0, -3.0), (67.5, -3.0), (70.5, 0.0), (70.5, 9.0), (58.0, 9.0)]
ENTRY_STEPS: tuple[tuple[Rect, int], ...] = (
    ((-3.0, 3.0, -6.0, 0.0), FLOORS),
    ((-3.0, 3.0, -12.0, -6.0), FLOORS),
    ((-3.0, 3.0, -17.0, -12.0), FLOORS - 1),
)
VAULT: Rect = (3.0, 14.0, -17.0, 0.0)
LINK: Rect = (-15.0, -3.0, -12.5, -3.5)
ANNEX = [(-43.0, -12.0), (-37.0, -20.5), (-14.5, -20.5), (-14.5, 1.0), (-39.0, 1.0), (-43.0, -3.0)]
ANNEX_FLOORS = FLOORS
TILE_ROOM: Rect = (-48.0, -43.0, -9.0, -2.0)
PERGOLA: Rect = (-36.0, -26.0, -8.0, -2.5)
ROOF_ROOM: Rect = (-24.0, -18.5, -8.0, -3.0)
# Court
COURT_HALL: Rect = (38.5, 48.5, 25.0, 32.5)
WALKWAYS: tuple[Rect, ...] = ((28.5, 31.5, 15.0, 28.5), (31.5, 38.5, 25.8, 28.5))

TOOTH_PITCH = 3.6
TOOTH_DEPTH = 1.1

BAY_PITCH = 3.6
BAY_DEPTH = 0.7
CREST_PITCH = 7.5
# Main entrance on the long south face, at the road corner (owner's sketch): canopy rectangle of the porch
PORCH: Rect = (31.0, 43.6, -7.0, -0.7)
FORECOURT: Rect = (25.0, 50.0, -19.0, 0.0)  # paved up to the road, no trees

_HEX = {
    "wall": "#EADFCB",
    "wall_shade": "#C9B9A0",
    "band": "#D8C9B0",
    "cap": "#F5F1E8",
    "roof": "#BDB5A6",
    "roof_dark": "#A39B8D",
    "plinth": "#D0C2AE",
    "corridor": "#5B4D43",
    "rail": "#F2EDE3",
    "tile": "#B9573C",
    "vault": "#E6DCC8",
    "glass_dark": "#2E3439",
    "solar": "#1E3A5F",
    "tank": "#2F3337",
    "post": "#E9E3D6",
}
C = {k: srgb_hex_to_linear_rgba(h) for k, h in _HEX.items()}

# Mythreyi's own colours (white-pink walls, terracotta trim); `C` stays the shared one Adithi builds with
_OWN_HEX = {
    "wall": "#F6ECE7",
    "wall_shade": "#E2D2CB",
    "trim": "#B9513D",
    "cap": "#F8F4EE",
    "plinth": "#B9ADA0",
    "rail": "#F4EFE8",
    "vault": "#D9D5CC",
    "column": "#FAF7F1",
    "sign": "#1F4FA8",
    "paving": "#CDC4B6",
    "path": "#9D998F",
    "bench": "#8F897F",
    "bin": "#2F6E9E",
    "iron": "#5A4A42",
}
MC = {**C, **{k: srgb_hex_to_linear_rgba(h) for k, h in _OWN_HEX.items()}}


def to_xy(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(ROTATION_RAD), math.sin(ROTATION_RAD)
    return (ORIGIN_XY[0] + u * ca - v * sa, ORIGIN_XY[1] + u * sa + v * ca)


def _rect_ring(r: Rect) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = r
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


# Footprint: union of every block (computed with shapely from the parts above), CCW, with the court
# (minus the lift core) as a clockwise hole.
FOOTPRINT_UV: list[tuple[float, float]] = [
    (-39.0, 1.0), (-43.0, -3.0), (-43.0, -2.0), (-48.0, -2.0), (-48.0, -9.0), (-43.0, -9.0), (-43.0, -12.0),
    (-37.0, -20.5), (-14.5, -20.5), (-14.5, -12.5), (-3.0, -12.5), (-3.0, -17.0), (14.0, -17.0), (14.0, 0.0),
    (58.0, 0.0), (58.0, -3.0), (67.5, -3.0), (70.5, 0.0), (70.5, 9.0), (66.3, 9.0), (66.3, 61.0),
    (65.3, 61.0), (65.3, 64.5), (62.3, 67.5), (56.0, 67.5), (56.0, 61.0), (14.0, 61.0), (14.0, 64.0),
    (9.0, 64.0), (9.0, 69.0), (-1.5, 69.0), (-1.5, 61.0), (0.0, 61.0), (0.0, 10.5), (-9.5, 10.5),
    (-9.5, 1.0), (0.0, 1.0), (0.0, 0.0), (-3.0, 0.0), (-3.0, -3.5), (-14.5, -3.5), (-14.5, 1.0),
]
COURT_HOLE_UV: list[tuple[float, float]] = [
    (12.0, 9.0), (12.0, 51.5), (58.0, 51.5), (58.0, 9.0), (34.5, 9.0), (34.5, 15.0), (25.0, 15.0), (25.0, 9.0),
]


def normalize_maitheyi_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[to_xy(*p) for p in FOOTPRINT_UV], [to_xy(*p) for p in COURT_HOLE_UV]]


def court_tree_spots() -> list[tuple[float, float, int, float]]:
    """Court shade trees (dense in the west half, clear of the hall and walkway), world (x, y, type, scale)."""
    spots_uv = ((17.0, 15.0, 1, 1.05), (18.0, 24.0, 1, 1.15), (17.0, 34.0, 1, 1.1), (18.5, 44.5, 1, 1.0),
                (24.5, 40.5, 1, 1.2), (34.0, 45.0, 1, 1.05), (45.0, 45.5, 1, 1.0), (53.0, 39.0, 1, 0.95),
                (52.5, 16.0, 0, 0.85), (44.0, 15.0, 0, 0.8), (53.0, 27.5, 1, 0.9), (23.0, 28.0, 0, 0.8))
    return [(*to_xy(u, v), t, s) for u, v, t, s in spots_uv]


# -- builder -----------------------------------------------------------------------------
class _B:
    def __init__(self, kit: Kit, palette: dict | None = None) -> None:
        self.k = kit
        self.c = palette or C

    # vertical quad along a->b (outward to the right), between z0..z1
    def wall(self, a, b, z0, z1, rgba, proud=0.0):
        p0, p1 = along_segment(a, b, 0.0, proud), along_segment(a, b, math.dist(a, b), proud)
        self.k.quad([(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)], rgba)

    def windows(self, a, b, z_floor, floors, pitch=3.6, width=1.3, margin=1.2, skip=None):
        length = math.dist(a, b)
        for d in bay_centres(length, pitch, width, margin):
            for lvl in range(floors):
                if skip and skip(d, lvl):
                    continue
                za = z_floor + lvl * FLOOR_STEP_M
                self.k.strip_window(a, b, d - width / 2.0, d + width / 2.0, za + 0.95, za + 2.3)

    def bands(self, a, b, z_floor, floors):
        for lvl in range(1, floors + 1):
            zb = z_floor + lvl * FLOOR_STEP_M
            self.wall(a, b, zb - 0.26, zb, self.c["band"], proud=0.05)

    def stucco(self, a, b, z_bottom, z_floor, floors, z_top, *, windows=True, skip=None, pitch=3.6):
        self.wall(a, b, z_bottom, z_floor, self.c["plinth"])
        self.wall(a, b, z_floor, z_top, self.c["wall"])
        if math.dist(a, b) > 3.0:
            self.bands(a, b, z_floor, floors)
            if windows:
                self.windows(a, b, z_floor, floors, pitch=pitch, skip=skip)

    def corridor(self, a, b, z_bottom, z_floor, floors, z_top):
        """Open hostel corridor: white railing, deep shaded recess and slab edge on every floor."""
        self.wall(a, b, z_bottom, z_floor, self.c["plinth"])
        for lvl in range(floors):
            za = z_floor + lvl * FLOOR_STEP_M
            zb = za + FLOOR_STEP_M
            self.wall(a, b, za, za + 1.0, self.c["rail"], proud=0.15)
            self.wall(a, b, za + 1.0, zb - 0.35, self.c["corridor"])
            self.wall(a, b, zb - 0.35, zb, self.c["rail"], proud=0.15)
        self.wall(a, b, z_floor + floors * FLOOR_STEP_M, z_top, self.c["wall"])
        length = math.dist(a, b)
        for d in bay_centres(length, 4.6, 0.35, 0.3):
            self.k.strip(a, b, d - 0.18, d + 0.18, z_floor, z_floor + floors * FLOOR_STEP_M, self.c["rail"], proud=0.2)

    def sawtooth(self, a, b, z_bottom, z_floor, floors, z_top):
        """Room bays angled out of the wall: a long windowed face and a short shaded return per bay."""
        length = math.dist(a, b)
        n = max(1, int(length // TOOTH_PITCH))
        pitch = length / n
        for i in range(n):
            d0, d1 = i * pitch, (i + 1) * pitch
            dm = d0 + pitch * 0.7
            p0 = along_segment(a, b, d0)
            pm = along_segment(a, b, dm, TOOTH_DEPTH)
            p1 = along_segment(a, b, d1)
            self.k.quad([(*p0, z_bottom), (*pm, z_bottom), (*pm, z_top), (*p0, z_top)], self.c["wall"])
            self.k.quad([(*pm, z_bottom), (*p1, z_bottom), (*p1, z_top), (*pm, z_top)], self.c["wall_shade"])
            self.k.tri([(*p0, z_top), (*p1, z_top), (*pm, z_top)], self.c["cap"])
            seg = math.dist(p0, pm)
            for lvl in range(floors):
                za = z_floor + lvl * FLOOR_STEP_M
                self.k.strip_window(p0, pm, seg * 0.22, seg * 0.78, za + 0.95, za + 2.3)

    def roof(self, outer, holes, z_roof, z_top, rgba=None):
        """Flat slab, parapet inner faces and white caps (outer CCW, holes CW)."""
        self.k.polygon(outer, holes, z_roof, rgba or self.c["roof"])
        for ring in (outer, *holes):
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                if math.dist(a, b) < 0.2:
                    continue
                ia, ib = along_segment(a, b, 0.0, -0.3), along_segment(a, b, math.dist(a, b), -0.3)
                self.k.quad([(*ib, z_roof), (*ia, z_roof), (*ia, z_top), (*ib, z_top)], self.c["wall"])
                self.k.quad([(*a, z_top), (*b, z_top), (*ib, z_top), (*ia, z_top)], self.c["cap"])

    def prism(self, outline, z_bottom, z_floor, floors, *, windows=True, roof=True, rgba_roof=None, extra=0.0):
        z_roof = z_floor + floors * FLOOR_STEP_M + 0.3 + extra
        z_top = z_roof + PARAPET_M
        n = len(outline)
        for i in range(n):
            self.stucco(outline[i], outline[(i + 1) % n], z_bottom, z_floor, floors, z_top, windows=windows)
        if roof:
            self.roof(outline, [], z_roof, z_top, rgba_roof)
        return z_roof

    def stair_tower(self, outline, z_bottom, z_floor, floors):
        """Stair tower: tall glazed slit on each long face, flat roof with parapet."""
        z_roof = z_floor + floors * FLOOR_STEP_M + 0.3
        z_top = z_roof + PARAPET_M
        n = len(outline)
        for i in range(n):
            a, b = outline[i], outline[(i + 1) % n]
            self.wall(a, b, z_bottom, z_floor, self.c["plinth"])
            self.wall(a, b, z_floor, z_top, self.c["wall"])
            length = math.dist(a, b)
            if length > 4.0:
                self.k.strip_window(a, b, length / 2 - 0.6, length / 2 + 0.6, z_floor + 1.2, z_roof - 1.0)
                self.bands(a, b, z_floor, floors)
        self.roof(outline, [], z_roof, z_top)
        return z_roof

    def box(self, r: Rect, z0, z1, wall, top=None):
        self.k.box(r, z0, z1, wall, top)

    def tank(self, u, v, z):
        self.k.box((u - 0.6, u + 0.6, v - 0.6, v + 0.6), z, z + 1.3, self.c["tank"])


class _M(_B):
    """Mythreyi's facades: red window surrounds and sunshades, string courses, red coping, shallow bays."""

    def window(self, a, b, d, za, width=1.3, proud=0.0):
        """Red surround, glazing and a small sloped red sunshade, as on every hostel window."""
        d0, d1 = d - width / 2.0, d + width / 2.0
        z0, z1 = za + 0.95, za + 2.3
        self.k.strip(a, b, d0 - 0.16, d1 + 0.16, z0 - 0.16, z1 + 0.1, self.c["trim"], proud=proud + 0.04)
        self.k.strip_window(a, b, d0, d1, z0, z1, proud=proud + 0.08)
        lo0, lo1 = along_segment(a, b, d0 - 0.3, proud + 0.5), along_segment(a, b, d1 + 0.3, proud + 0.5)
        hi0, hi1 = along_segment(a, b, d0 - 0.3, proud + 0.04), along_segment(a, b, d1 + 0.3, proud + 0.04)
        self.k.quad([(*lo0, z1 + 0.1), (*lo1, z1 + 0.1), (*hi1, z1 + 0.38), (*hi0, z1 + 0.38)], self.c["trim"])

    def windows(self, a, b, z_floor, floors, pitch=3.6, width=1.3, margin=1.2, skip=None):
        length = math.dist(a, b)
        for d in bay_centres(length, pitch, width, margin):
            for lvl in range(floors):
                if skip and skip(d, lvl):
                    continue
                self.window(a, b, d, z_floor + lvl * FLOOR_STEP_M, width)

    def bands(self, a, b, z_floor, floors, proud=0.05):
        for lvl in range(1, floors + 1):
            zb = z_floor + lvl * FLOOR_STEP_M
            self.wall(a, b, zb - 0.14, zb, self.c["trim"], proud=proud)

    def corridor(self, a, b, z_bottom, z_floor, floors, z_top):
        """Open hostel corridor: white railing, deep shaded recess and slab edge on every floor."""
        self.wall(a, b, z_bottom, z_floor, self.c["plinth"])
        for lvl in range(floors):
            za = z_floor + lvl * FLOOR_STEP_M
            zb = za + FLOOR_STEP_M
            self.wall(a, b, za, za + 1.0, self.c["rail"], proud=0.15)
            self.wall(a, b, za + 1.0, zb - 0.35, self.c["corridor"])
            self.wall(a, b, zb - 0.35, zb, self.c["rail"], proud=0.15)
            self.wall(a, b, zb - 0.1, zb, self.c["trim"], proud=0.19)
        self.wall(a, b, z_floor + floors * FLOOR_STEP_M, z_top, self.c["wall"])
        length = math.dist(a, b)
        for d in bay_centres(length, 4.6, 0.35, 0.3):
            self.k.strip(a, b, d - 0.18, d + 0.18, z_floor, z_floor + floors * FLOOR_STEP_M, self.c["rail"], proud=0.2)

    def bays(self, a, b, z_bottom, z_floor, floors, z_top):
        """Room bays: every other one stands proud of the wall, with its window and string courses."""
        length = math.dist(a, b)
        n = max(1, int(round(length / BAY_PITCH)))
        pitch = length / n
        for i in range(n):
            d0, d1 = i * pitch, (i + 1) * pitch
            proud = BAY_DEPTH if i % 2 else 0.0
            p0, p1 = along_segment(a, b, d0, proud), along_segment(a, b, d1, proud)
            self.k.quad([(*p0, z_bottom), (*p1, z_bottom), (*p1, z_floor), (*p0, z_floor)], self.c["plinth"])
            self.k.quad([(*p0, z_floor), (*p1, z_floor), (*p1, z_top), (*p0, z_top)], self.c["wall"])
            if proud:
                q0, q1 = along_segment(a, b, d0), along_segment(a, b, d1)
                self.k.quad([(*q0, z_bottom), (*p0, z_bottom), (*p0, z_top), (*q0, z_top)], self.c["wall_shade"])
                self.k.quad([(*p1, z_bottom), (*q1, z_bottom), (*q1, z_top), (*p1, z_top)], self.c["wall_shade"])
                self.k.quad([(*p0, z_top), (*p1, z_top), (*q1, z_top), (*q0, z_top)], self.c["trim"])
            self.bands(p0, p1, z_floor, floors, proud=0.04)
            for lvl in range(floors):
                self.window(a, b, (d0 + d1) / 2.0, z_floor + lvl * FLOOR_STEP_M, proud=proud)

    def roof(self, outer, holes, z_roof, z_top, rgba=None):
        """Flat slab, parapet inner faces and white caps (outer CCW, holes CW)."""
        self.k.polygon(outer, holes, z_roof, rgba or self.c["roof"])
        for ring in (outer, *holes):
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                if math.dist(a, b) < 0.2:
                    continue
                ia, ib = along_segment(a, b, 0.0, -0.3), along_segment(a, b, math.dist(a, b), -0.3)
                self.k.quad([(*ib, z_roof), (*ia, z_roof), (*ia, z_top), (*ib, z_top)], self.c["wall"])
                self.k.quad([(*a, z_top), (*b, z_top), (*ib, z_top), (*ia, z_top)], self.c["trim"])
                self.wall(a, b, z_top - 0.16, z_top, self.c["trim"], proud=0.03)


def _level(terrain: Any, outline: list[tuple[float, float]]) -> tuple[float, float]:
    us, vs = [p[0] for p in outline], [p[1] for p in outline]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    zs = [terrain.sample(*to_xy(u0 + (u1 - u0) * i / 5.0, v0 + (v1 - v0) * j / 5.0)) for i in range(6) for j in range(6)]
    return min(zs) - FOUNDATION_M, max(zs) + 0.15


def build_maitheyi(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    b = _M(kit, MC)
    z_bottom, z_floor = _level(terrain, _rect_ring(RING))
    z_roof = z_floor + FLOORS * FLOOR_STEP_M + 0.3
    z_top = z_roof + PARAPET_M

    _ring(b, z_bottom, z_floor, z_roof, z_top)
    _towers(b, z_bottom, z_floor)
    _entrance(b, terrain, z_floor)
    _porch(b, terrain, z_floor)
    _annex(b, terrain)
    _court(b, terrain, z_floor)
    return kit.world_pts


def _ring(b: _B, z_bottom: float, z_floor: float, z_roof: float, z_top: float) -> None:
    u0, u1, v0, v1 = RING
    cu0, cu1, cv0, cv1 = COURT
    sw, se, ne, nw = (u0, v0), (u1, v0), (u1, v1), (u0, v1)
    # South face: entrance blocks cover u < 14 and the SE block u > 58; saw-tooth rooms between
    b.stucco((u0, v0), (14.0, v0), z_bottom, z_floor, FLOORS, z_top, windows=False)
    b.bays((14.0, v0), (58.0, v0), z_bottom, z_floor, FLOORS, z_top)
    b.stucco((58.0, v0), se, z_bottom, z_floor, FLOORS, z_top)
    b.stucco(se, ne, z_bottom, z_floor, FLOORS, z_top)
    b.stucco(ne, nw, z_bottom, z_floor, FLOORS, z_top,
             skip=lambda d, lvl: d < 11.0 or d > 52.0)  # NE / NW towers sit in front
    b.stucco(nw, sw, z_bottom, z_floor, FLOORS, z_top, skip=lambda d, lvl: d > 49.5)  # SW tower
    # Court faces (the court ring runs clockwise so walls face into the court)
    b.bays((cu0, cv0), (cu0, cv1), z_floor - 0.6, z_floor, FLOORS, z_top)          # west wing, faces east
    b.bays((cu0, cv1), (cu1, cv1), z_floor - 0.6, z_floor, FLOORS, z_top)          # north wing, faces south
    b.corridor((cu1, cv1), (cu1, cv0), z_floor - 0.6, z_floor, FLOORS, z_top)          # east wing, faces west
    b.corridor((cu1, cv0), (CORE[1], cv0), z_floor - 0.6, z_floor, FLOORS, z_top)      # south wing, faces north
    b.corridor((CORE[0], cv0), (cu0, cv0), z_floor - 0.6, z_floor, FLOORS, z_top)
    outer = _rect_ring(RING)
    hole = [(cu0, cv0), (cu0, cv1), (cu1, cv1), (cu1, cv0)]
    b.roof(outer, [hole], z_roof, z_top)
    _crests(b, z_top)
    kit = b.k
    # Roof kit: solar rows on the wing ends, dark arrays on the north wing, water tanks
    kit.solar_rows((1.5, 10.5, 48.0, 59.0), z_roof)
    kit.solar_rows((1.5, 10.5, 2.0, 9.0), z_roof)
    kit.solar_rows((59.0, 65.0, 36.0, 47.0), z_roof)
    for r in ((33.0, 44.0, 53.0, 59.5), (44.5, 55.5, 53.0, 59.5)):
        kit.flat(r, z_roof + 0.35, MC["solar"])
    for u, v in ((61.5, 24.0), (63.5, 24.0), (5.0, 30.0), (5.0, 33.0), (22.0, 56.0)):
        b.tank(u, v, z_roof)


def _crests(b: _B, z_top: float) -> None:
    """Small raised crests along the ring's outer parapet."""
    u0, u1, v0, v1 = RING
    for a, c in (((14.0, v0), (58.0, v0)), ((u1, v0 + 10.0), (u1, v1 - 2.0)),
                 ((52.0, v1), (16.0, v1)), ((u0, v1 - 12.0), (u0, 13.0))):
        for d in bay_centres(math.dist(a, c), CREST_PITCH, 1.6, 1.0):
            p, q = along_segment(a, c, d - 0.8, 0.04), along_segment(a, c, d + 0.8, 0.04)
            m, n = along_segment(a, c, d - 0.35, 0.04), along_segment(a, c, d + 0.35, 0.04)
            b.k.quad([(*p, z_top), (*q, z_top), (*n, z_top + 0.45), (*m, z_top + 0.45)], MC["wall"])
            b.k.quad([(*q, z_top), (*p, z_top), (*m, z_top + 0.45), (*n, z_top + 0.45)], MC["wall"])
            b.wall(m, n, z_top + 0.45, z_top + 0.6, MC["trim"])
            b.wall(n, m, z_top + 0.45, z_top + 0.6, MC["trim"])


def _towers(b: _B, z_bottom: float, z_floor: float) -> None:
    b.stair_tower(_rect_ring(NW_TOWER), z_bottom, z_floor, FLOORS + 1)
    b.prism(_rect_ring(NW_STEP), z_bottom, z_floor, FLOORS, windows=False)
    b.stair_tower(NE_TOWER, z_bottom, z_floor, FLOORS + 1)
    b.stair_tower(_rect_ring(SW_TOWER), z_bottom, z_floor, FLOORS)
    zr = b.prism(SE_BLOCK, z_bottom, z_floor, FLOORS)
    b.k.solar_rows((59.0, 66.0, -1.5, 7.5), zr)
    # Lift core on the court side of the south wing: one floor above the roofline
    core = [(CORE[0], CORE[2]), (CORE[1], CORE[2]), (CORE[1], CORE[3]), (CORE[0], CORE[3])]
    b.stair_tower(core, z_floor - 0.6, z_floor, FLOORS + 1)


def _entrance(b: _B, terrain: Any, z_ring_floor: float) -> None:
    pts = [p for r, _ in ENTRY_STEPS for p in _rect_ring(r)] + _rect_ring(VAULT)
    z_bottom, z_floor = _level(terrain, pts)
    z_floor = min(z_floor, z_ring_floor)
    for rect, floors in ENTRY_STEPS:
        ring = _rect_ring(rect)
        z_roof = z_floor + floors * FLOOR_STEP_M + 0.3
        z_top = z_roof + PARAPET_M
        for i in range(4):
            if i == 2:
                continue  # against the ring / the taller step
            b.stucco(ring[i], ring[(i + 1) % 4], z_bottom, z_floor, floors, z_top, pitch=3.0)
        b.roof(ring, [], z_roof, z_top)
    _hall(b, z_bottom, z_floor)


def _hall(b: _B, z_bottom: float, z_floor: float) -> None:
    """Vaulted hall behind the porch: glazed doors in a red surround, metal barrel roof running north-south."""
    u0, u1, v0, v1 = VAULT
    z_eave = z_floor + 4.4
    b.wall((u0, v0), (u1, v0), z_bottom, z_floor, MC["plinth"])
    b.wall((u0, v0), (u1, v0), z_floor, z_eave, MC["wall"])
    front = ((u0, v0), (u1, v0))
    b.k.strip(*front, 3.6, 7.4, z_floor, z_floor + 3.0, MC["trim"], proud=0.05)
    b.k.strip_window(*front, 3.85, 5.4, z_floor + 0.1, z_floor + 2.75, proud=0.1)
    b.k.strip_window(*front, 5.6, 7.15, z_floor + 0.1, z_floor + 2.75, proud=0.1)
    for d in (1.5, 9.5):
        b.window((u0, v0), (u1, v0), d, z_floor)
    for a, c in (((u1, v0), (u1, v1)), ((u0, v1), (u0, v0))):
        b.wall(a, c, z_bottom, z_floor, MC["plinth"])
        b.wall(a, c, z_floor, z_eave, MC["wall"])
        b.wall(a, c, z_eave - 0.16, z_eave, MC["trim"], proud=0.06)
        for d in bay_centres(math.dist(a, c), 3.4, 1.6, 1.0):
            b.window(a, c, d, z_floor, width=1.6)
            b.window(a, c, d, z_floor + 1.55, width=1.6)
    for k, depth in enumerate((1.2, 0.6)):
        b.box((u0 + 3.0, u1 - 3.0, v0 - depth, v0), z_bottom, z_floor - 0.15 + 0.15 * k, MC["plinth"], MC["cap"])
    half, rise, segs = (u1 - u0) / 2.0, 3.2, 8
    uc = (u0 + u1) / 2.0
    arc = [(uc - half * math.cos(math.pi * i / segs), z_eave + rise * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
    for i in range(segs):
        (ua, za), (ub, zb) = arc[i], arc[i + 1]
        b.k.quad([(ua, v0, za), (ub, v0, zb), (ub, v1, zb), (ua, v1, za)], MC["vault"])
    for i in range(segs):  # south gable (faces south, -v), red-edged along the arch
        (ua, za), (ub, zb) = arc[i], arc[i + 1]
        b.k.tri([(uc, v0, z_eave), (ub, v0, zb), (ua, v0, za)], MC["wall"])
        b.k.quad([(ua, v0 - 0.06, za - 0.24), (ub, v0 - 0.06, zb - 0.24), (ub, v0 - 0.06, zb), (ua, v0 - 0.06, za)], MC["trim"])


def _column(b: _B, u: float, v: float, z0: float, z1: float, r: float = 0.24) -> None:
    for z_low, z_high, radius in ((z0, z0 + 0.3, r + 0.12), (z0 + 0.3, z1 - 0.3, r), (z1 - 0.3, z1, r + 0.12)):
        ring = [(u + radius * math.cos(math.tau * k / 8), v + radius * math.sin(math.tau * k / 8)) for k in range(8)]
        for k in range(8):
            b.wall(ring[k], ring[(k + 1) % 8], z_low, z_high, MC["column"])


def _porch(b: _B, terrain: Any, z_floor: float) -> None:
    """The hostel's main entrance: steps up to glazed doors, a flared canopy on paired white columns with
    the blue name board on top, and paving out to the road."""
    u0, u1, v0, v1 = PORCH
    uc = (u0 + u1) / 2.0
    under = (u0 + 1.3, u1 - 1.3, v0 + 1.3, v1)
    z_under, z_edge = z_floor + 3.45, z_floor + 4.0
    for side in ("s", "e", "w"):
        a, c = edge_of(under, side)
        d, e = edge_of(PORCH, side)
        b.k.quad([(*a, z_under), (*c, z_under), (*e, z_edge), (*d, z_edge)], MC["cap"])
        b.wall(d, e, z_edge, z_edge + 0.26, MC["trim"])
    b.k.quad([(under[0], under[3], z_under), (under[1], under[3], z_under),
              (under[1], under[2], z_under), (under[0], under[2], z_under)], MC["cap"])  # soffit, facing down
    b.k.flat(PORCH, z_edge + 0.26, MC["roof"])

    def ground_at(u: float, v: float) -> float:
        return terrain.sample(*to_xy(u, v))

    ground = min(ground_at(u, v) for u in (u0, u1) for v in (v0, v1))
    low = ground_at(uc, -4.0)

    # flat frontage proud of the room bays, with the double doors in a red surround
    front = (under[0], under[1], -0.8, 0.0)
    a, c = edge_of(front, "s")
    width = front[1] - front[0]
    for p, q in ((a, c), edge_of(front, "e"), edge_of(front, "w")):
        b.wall(p, q, ground - 0.3, z_floor, MC["plinth"])
        b.wall(p, q, z_floor, z_under, MC["wall"])
    b.k.strip(a, c, width / 2 - 2.0, width / 2 + 2.0, z_floor, z_floor + 3.0, MC["trim"], proud=0.05)
    for left in (-1.75, 0.1):
        b.k.strip_window(a, c, width / 2 + left, width / 2 + left + 1.65, z_floor + 0.1, z_floor + 2.75, proud=0.1)
    for d in (1.4, width - 1.4):
        b.window(a, c, d, z_floor)

    for u in (uc - 4.3, uc - 3.45, uc + 3.45, uc + 4.3):
        _column(b, u, -4.8, ground - 0.3, z_under)

    # steps from the forecourt up to the floor
    steps = max(2, int(math.ceil((z_floor - low) / 0.17)))
    for k in range(steps):
        depth = 0.3 * (steps - k)
        b.box((uc - 2.9, uc + 2.9, -0.8 - depth, -0.8), low - 0.3, low + (z_floor - low) * (k + 1) / steps,
              MC["plinth"], MC["cap"])

    # name board standing on the canopy, lettering traced from text
    board = (uc - 4.5, uc + 4.5, v0 + 1.0, v0 + 1.3)
    b.k.box(board, z_edge + 0.26, z_edge + 2.06, MC["wall"])
    a, c = edge_of(board, "s")
    b.wall(a, c, z_edge + 1.9, z_edge + 2.06, MC["trim"], proud=0.04)
    b.k.strip(a, c, 0.35, 8.65, z_edge + 0.45, z_edge + 1.75, MC["sign"], proud=0.04)
    _letters(b.k, a, c, "mt_name", 4.5, z_edge + 1.17, 0.42, 7.7)
    _letters(b.k, a, c, "mt_sub", 4.5, z_edge + 0.63, 0.34, 6.0)

    # paved forecourt out to the road and a low stone wall either side of the porch
    fu0, fu1 = FORECOURT[0] + 0.8, FORECOURT[1] - 0.8
    cols, rows = 8, 7
    for i in range(cols):
        for j in range(rows):
            ua, ub = fu0 + (fu1 - fu0) * i / cols, fu0 + (fu1 - fu0) * (i + 1) / cols
            va, vb = -16.8 + 16.0 * j / rows, -16.8 + 16.0 * (j + 1) / rows
            b.k.quad([(u, v, ground_at(u, v) + 0.17) for u, v in ((ua, va), (ub, va), (ub, vb), (ua, vb))], MC["paving"])
    for wu0, wu1 in ((u0 - 2.6, u0 - 1.0), (u1 + 1.0, u1 + 2.6)):
        z = ground_at((wu0 + wu1) / 2.0, -4.8)
        b.box((wu0, wu1, -5.2, -4.4), z - 0.4, z + 0.55, MC["plinth"], MC["cap"])


def _letters(kit: Kit, a, b, key: str, d_mid: float, z_base: float, height: float, max_width: float) -> None:
    """Traced lettering (make_gate_lettering.ps1) centred on the wall a->b."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs = [p[0] for loop in loops for p in loop]
    ys = [p[1] for loop in loops for p in loop]
    scale = min(height / (max(ys) - min(ys)), max_width / (max(xs) - min(xs)))
    mid, low = (max(xs) + min(xs)) / 2.0, min(ys)
    for shape in _shapes([[(p[0], p[1]) for p in loop] for loop in loops]):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in loop] for loop in shape]):
            p, q, r = (points[i] for i in tri)
            if (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0.0:
                q, r = r, q  # face the viewer
            kit.tri([(*along_segment(a, b, d_mid + (s[0] - mid) * scale, 0.08), z_base + (s[1] - low) * scale)
                     for s in (p, q, r)], MC["cap"])


def _annex(b: _B, terrain: Any) -> None:
    z_bottom, z_floor = _level(terrain, ANNEX)
    zr = b.prism(ANNEX, z_bottom, z_floor, ANNEX_FLOORS)
    kit = b.k
    kit.solar_rows((-40.0, -17.0, -16.5, -11.0), zr)
    # Rooftop pergola frame (open top) and a small roof room
    u0, u1, v0, v1 = PERGOLA
    for r in ((u0, u1, v0, v0 + 0.3), (u0, u1, v1 - 0.3, v1), (u0, u0 + 0.3, v0, v1), (u1 - 0.3, u1, v0, v1)):
        kit.box(r, zr, zr + 2.4, MC["cap"])
    b.box(ROOF_ROOM, zr, zr + 2.8, MC["wall"], MC["roof"])
    b.tank(-21.0, -1.2, zr + 2.8)
    # Two-floor link to the entrance block
    zl_bottom, zl_floor = _level(terrain, _rect_ring(LINK))
    b.prism(_rect_ring(LINK), zl_bottom, max(zl_floor, z_floor), FLOORS - 1, rgba_roof=MC["roof_dark"])
    # Small tiled room at the west end
    tb, tf = _level(terrain, _rect_ring(TILE_ROOM))
    kit.box(TILE_ROOM, tb, tf + 3.2, MC["wall"])
    kit.hip_roof(TILE_ROOM, tf + 3.2, 1.6, MC["tile"], overhang=0.5)


def _court(b: _B, terrain: Any, z_floor: float) -> None:
    kit = b.k
    zc = z_floor - 0.6
    kit.box(COURT_HALL, zc, zc + 3.4, MC["wall"])
    u0, u1, v0, v1 = COURT_HALL
    for d in (2.5, 5.0, 7.5):
        kit.strip_window((u0, v0), (u1, v0), d - 0.6, d + 0.6, zc + 1.0, zc + 2.4)
    kit.hip_roof(COURT_HALL, zc + 3.4, 1.8, MC["tile"], overhang=0.6)
    for r in WALKWAYS:
        wu0, wu1, wv0, wv1 = r
        long_v = (wv1 - wv0) >= (wu1 - wu0)
        n = 4 if long_v else 2
        for i in range(n + 1):
            t = i / n
            if long_v:
                pts = ((wu0 + 0.2, wv0 + (wv1 - wv0) * t), (wu1 - 0.2, wv0 + (wv1 - wv0) * t))
            else:
                pts = ((wu0 + (wu1 - wu0) * t, wv0 + 0.2), (wu0 + (wu1 - wu0) * t, wv1 - 0.2))
            for pu, pv in pts:
                kit.box((pu - 0.12, pu + 0.12, pv - 0.12, pv + 0.12), zc, zc + 2.6, MC["post"])
        kit.hip_roof(r, zc + 2.6, 0.7, MC["tile"], overhang=0.3)
    _court_garden(b, terrain)


def _court_garden(b: _B, terrain: Any) -> None:
    """Slab paths, stone benches, garden lamps, drying frames and blue bins on the courtyard lawn."""
    def ground(u: float, v: float) -> float:
        return terrain.sample(*to_xy(u, v))

    def slab(u: float, v: float, hu: float, hv: float) -> None:
        b.k.quad([(x, y, ground(x, y) + 0.2) for x, y in ((u - hu, v - hv), (u + hu, v - hv), (u + hu, v + hv), (u - hu, v + hv))],
                 MC["path"])

    for i in range(20):
        slab(22.0, 11.0 + i * 1.95, 0.8, 0.85)  # north-south path from the south wing
    for i in range(17):
        slab(13.6 + i * 1.95, 30.0, 0.85, 0.8)  # cross path from the west wing
    for u, v, turn in ((20.0, 18.0, False), (20.0, 36.0, False), (28.0, 32.0, True), (36.0, 32.0, True),
                       (35.0, 38.5, True), (44.0, 38.5, True), (52.0, 34.0, False), (52.0, 21.0, False),
                       (42.0, 19.0, True), (30.0, 44.0, True)):
        z = ground(u, v)
        hu, hv = (0.9, 0.28) if turn else (0.28, 0.9)
        for k in (-1, 1):
            du, dv = (0.6 * k, 0.0) if turn else (0.0, 0.6 * k)
            b.box((u + du - 0.18, u + du + 0.18, v + dv - 0.18, v + dv + 0.18), z - 0.2, z + 0.5, MC["plinth"])
        b.box((u - hu, u + hu, v - hv, v + hv), z + 0.5, z + 0.66, MC["bench"], MC["bench"])
    for u, v in ((23.6, 20.0), (23.6, 42.0), (40.0, 31.6)):
        z = ground(u, v)
        b.box((u - 0.07, u + 0.07, v - 0.07, v + 0.07), z - 0.2, z + 3.1, MC["tank"])
        b.box((u - 0.24, u + 0.24, v - 0.24, v + 0.24), z + 3.1, z + 3.5, MC["cap"], MC["tank"])
    for u, v in ((45.0, 14.0), (45.0, 17.0)):  # clothes drying frames
        z = ground(u, v)
        for du in (0.0, 4.0, 8.0):
            b.box((u + du - 0.05, u + du + 0.05, v - 0.05, v + 0.05), z - 0.2, z + 1.9, MC["iron"])
        b.box((u, u + 8.0, v - 0.04, v + 0.04), z + 1.82, z + 1.9, MC["iron"])
    for u, v in ((23.6, 12.0), (24.4, 12.0)):
        z = ground(u, v)
        b.box((u - 0.3, u + 0.3, v - 0.3, v + 0.3), z, z + 0.9, MC["bin"])


# -- tree scatter bookkeeping (see pipeline/scatter_legacy.py) -----------------------------------
SCATTER_ONLY_IDS = frozenset({
    "way/380702808",          # SW annex box, now part of the hero
    "overture/4c9e71f6-106",  # NE corner box, now the NE tower
    "way/380925361",          # three-floor box over the hostel garden (heroes/maitheyi_garden.py)
})
POST_SCATTER_ROAD_IDS = ("road/maitheyi-tennis-loop", "road/maitheyi-entrance-walk", "road/maitheyi-garden-path")


def _in_ring(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(ring)
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def _seg_dist(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def _ring_dist(x: float, y: float, ring: list[tuple[float, float]]) -> float:
    return min(_seg_dist(x, y, ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring)))


_RINGS_CACHE: list = []


def keep_scattered_tree(x: float, y: float) -> bool:
    """False for a scattered tree on the new hostel, court buildings, garden terraces or loop road."""
    if not _RINGS_CACHE:
        _RINGS_CACHE.extend(normalize_maitheyi_footprint_rings())
        _RINGS_CACHE.append([to_xy(*p) for p in _rect_ring(COURT_HALL)])
        _RINGS_CACHE.extend([to_xy(*p) for p in _rect_ring(r)] for r in WALKWAYS)
    outer, court, hall, *walks = _RINGS_CACHE
    if _in_ring(x, y, [to_xy(*p) for p in _rect_ring(FORECOURT)]):
        return False
    if abs(x - 30.0) < 90.0 and abs(y + 215.0) < 70.0:
        if _in_ring(x, y, outer) and not _in_ring(x, y, court):
            return False
        if not _in_ring(x, y, outer) and _ring_dist(x, y, outer) < 2.6:
            return False
        if _in_ring(x, y, court) and (_ring_dist(x, y, court) < 3.0 or _ring_dist(x, y, hall) < 2.0
                                      or _in_ring(x, y, hall) or any(_ring_dist(x, y, w) < 1.5 or _in_ring(x, y, w) for w in walks)):
            return False
    from heroes.maitheyi_garden import in_garden

    return not in_garden(x, y)


import scatter_legacy  # noqa: E402

scatter_legacy.register(
    outline_ids=("way/380702807",),
    scatter_only_ids=SCATTER_ONLY_IDS,
    road_ids=POST_SCATTER_ROAD_IDS,
    keep=keep_scattered_tree,
)
