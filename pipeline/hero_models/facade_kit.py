"""Low-triangle facade and roof primitives in a building-aligned (u, v) frame.

The frame defaults to the AB-2 / library one from `campus_frame`; pass `to_xy` for another building.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from campus_frame import uv_to_xy

from .geom_helpers import HERO_PALETTE, add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

Rect = tuple[float, float, float, float]  # u0, u1, v0, v1
RGBA = tuple[float, float, float, float]

SIDES: tuple[str, ...] = ("s", "e", "n", "w")
_OUTWARD: dict[str, tuple[float, float]] = {"s": (0.0, -1.0), "e": (1.0, 0.0), "n": (0.0, 1.0), "w": (-1.0, 0.0)}


def color(key: str, scale: float = 1.0) -> RGBA:
    return srgb_hex_to_linear_rgba(HERO_PALETTE[key], scale)


def edge_of(rect: Rect, side: str) -> tuple[tuple[float, float], tuple[float, float]]:
    """Edge (a, b) of a rectangle side, ordered so the outward normal is to the right of a->b."""
    u0, u1, v0, v1 = rect
    return {
        "s": ((u0, v0), (u1, v0)),
        "e": ((u1, v0), (u1, v1)),
        "n": ((u1, v1), (u0, v1)),
        "w": ((u0, v1), (u0, v0)),
    }[side]


class Kit:
    """Emits vertex-colored geometry into one building mesh plus the shared window-glass meshes."""

    def __init__(
        self,
        bm: bmesh.types.BMesh,
        col_layer: Any,
        win_lit_bm: bmesh.types.BMesh | None,
        win_dark_bm: bmesh.types.BMesh | None,
        offset_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
        to_xy: Callable[[float, float], tuple[float, float]] = uv_to_xy,
    ) -> None:
        self.to_xy = to_xy
        self.bm = bm
        self.col = col_layer
        self.win_lit = win_lit_bm
        self.win_dark = win_dark_bm
        self.offset = offset_xyz
        self.world_pts: list[tuple[float, float, float]] = []
        self._win_counter = 0

    # -- raw faces ---------------------------------------------------------
    def vert(self, u: float, v: float, z: float) -> bmesh.types.BMVert:
        x, y = self.to_xy(u, v)
        self.world_pts.append((x, y, z))
        ox, oy, oz = self.offset
        return self.bm.verts.new((x - ox, y - oy, z - oz))

    def quad(self, pts: list[tuple[float, float, float]], rgba: RGBA) -> None:
        """Quad from four (u, v, z) points, counter-clockwise seen from the visible side."""
        v = [self.vert(*p) for p in pts]
        add_quad_vc(self.bm, self.col, v[0], v[1], v[2], v[3], rgba)

    def tri(self, pts: list[tuple[float, float, float]], rgba: RGBA) -> None:
        v = [self.vert(*p) for p in pts]
        add_tri_vc(self.bm, self.col, (v[0], v[1], v[2]), rgba)

    def flat(self, rect: Rect, z: float, rgba: RGBA) -> None:
        """Upward-facing horizontal rectangle."""
        self.quad([(u, v, z) for u, v in _corners(rect)], rgba)

    def box(self, rect: Rect, z0: float, z1: float, wall: RGBA, top: RGBA | None = None) -> None:
        for side in SIDES:
            a, b = edge_of(rect, side)
            self.quad([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], wall)
        self.flat(rect, z1, top or wall)

    def polygon(
        self,
        outer: list[tuple[float, float]],
        holes: list[list[tuple[float, float]]],
        z: float,
        rgba: RGBA,
    ) -> None:
        """Upward-facing flat polygon (u, v) with optional holes."""
        points = [*outer, *(p for hole in holes for p in hole)]
        loops = [[Vector((u, v, 0.0)) for u, v in ring] for ring in (outer, *holes)]
        for i, j, k in tessellate_polygon(loops):
            a, b, c = points[i], points[j], points[k]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
                b, c = c, b  # keep every triangle facing up
            self.tri([(*a, z), (*b, z), (*c, z)], rgba)

    # -- any wall a->b of a counter-clockwise outline (clockwise for a courtyard) ---
    def strip(
        self,
        a: tuple[float, float],
        b: tuple[float, float],
        d0: float,
        d1: float,
        z0: float,
        z1: float,
        rgba: RGBA,
        proud: float = 0.0,
    ) -> None:
        """Vertical quad between distances d0..d1 from `a`, pushed `proud` metres out of the wall."""
        p0, p1 = along_segment(a, b, d0, proud), along_segment(a, b, d1, proud)
        self.quad([(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)], rgba)

    def strip_window(
        self,
        a: tuple[float, float],
        b: tuple[float, float],
        d0: float,
        d1: float,
        z0: float,
        z1: float,
        proud: float = 0.07,
    ) -> None:
        self._glass(along_segment(a, b, d0, proud), along_segment(a, b, d1, proud), z0, z1, d1 - d0)

    # -- wall-relative helpers --------------------------------------------
    def panel(
        self,
        rect: Rect,
        side: str,
        d0: float,
        d1: float,
        z0: float,
        z1: float,
        rgba: RGBA,
        proud: float = 0.0,
    ) -> None:
        """Vertical quad on a wall between distances d0..d1 along the edge, pushed `proud` metres out."""
        p0 = _along(rect, side, d0, proud)
        p1 = _along(rect, side, d1, proud)
        self.quad([(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)], rgba)

    def shade(self, rect: Rect, side: str, z_low: float, z_high: float, depth: float, rgba: RGBA) -> None:
        """Sloped tile sunshade running along a wall (outer edge low, wall edge high)."""
        length = side_length(rect, side)
        o0, o1 = _along(rect, side, 0.0, depth), _along(rect, side, length, depth)
        i0, i1 = _along(rect, side, 0.0, 0.0), _along(rect, side, length, 0.0)
        self.quad([(*o0, z_low), (*o1, z_low), (*i1, z_high), (*i0, z_high)], rgba)

    def window(self, rect: Rect, side: str, d0: float, d1: float, z0: float, z1: float, proud: float = 0.07) -> None:
        """Night-glow window quad (about 60 % lit), placed proud of the wall."""
        self._glass(_along(rect, side, d0, proud), _along(rect, side, d1, proud), z0, z1, d1 - d0)

    def glass_span(
        self,
        a: tuple[float, float],
        b: tuple[float, float],
        z0: float,
        z1: float,
        margin: float,
        proud: float = 0.07,
    ) -> None:
        """Ribbon window along any wall a->b of a counter-clockwise outline, inset `margin` from both ends."""
        length = math.dist(a, b)
        tu, tv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        ou, ov = tv * proud, -tu * proud  # outward is to the right of a->b
        p0 = (a[0] + tu * margin + ou, a[1] + tv * margin + ov)
        p1 = (b[0] - tu * margin + ou, b[1] - tv * margin + ov)
        self._glass(p0, p1, z0, z1, length - 2.0 * margin)

    def _glass(
        self, uv0: tuple[float, float], uv1: tuple[float, float], z0: float, z1: float, width: float,
    ) -> None:
        self._win_counter += 1
        target = self.win_lit if (self._win_counter * 7) % 10 < 6 else self.win_dark
        if target is None or z1 - z0 < 0.15 or width < 0.15:
            return
        p0 = self.to_xy(*uv0)
        p1 = self.to_xy(*uv1)
        v = [
            target.verts.new((p0[0], p0[1], z0)),
            target.verts.new((p1[0], p1[1], z0)),
            target.verts.new((p1[0], p1[1], z1)),
            target.verts.new((p0[0], p0[1], z1)),
        ]
        for tri in ((v[0], v[1], v[2]), (v[0], v[2], v[3])):
            target.faces.new(tri).smooth = False

    def window_row(
        self,
        rect: Rect,
        side: str,
        z0: float,
        z1: float,
        pitch: float,
        width: float,
        margin: float = 1.0,
        proud: float = 0.07,
    ) -> None:
        for d in bay_centres(side_length(rect, side), pitch, width, margin):
            self.window(rect, side, d - width / 2.0, d + width / 2.0, z0, z1, proud)

    # -- facade styles -----------------------------------------------------
    def deep_verandah(
        self,
        rect: Rect,
        side: str,
        z_bottom: float,
        z_floor: float,
        floors: int,
        step: float,
        depth: float = 2.0,
        pitch: float = 5.8,
        post_rgba: RGBA | None = None,
        plinth: RGBA | None = None,
        open_rail: bool = False,
        open_ground: bool = False,
    ) -> None:
        """Corridor floors with real depth: parapet, floor, ceiling and a back wall `depth` metres behind the front.

        `open_rail` leaves the parapet out, for corridors that carry separate metal railings; `open_ground` only on
        the ground floor, where you walk straight in from the steps.
        """
        length = side_length(rect, side)
        rail, wall, slab = color("ab2_white"), color("ab2_inner"), color("ab2_cream")
        line, soffit, floor_col = color("ab2_edge"), color("ab2_soffit"), color("ab2_floor")
        tile, post, door = color("ab2_tile"), post_rgba or color("ab2_white"), color("ab2_door")

        def level(d0: float, d1: float, p0: float, p1: float, z: float, rgba: RGBA, up: bool = True) -> None:
            pts = [(*_along(rect, side, d0, p1), z), (*_along(rect, side, d1, p1), z),
                   (*_along(rect, side, d1, p0), z), (*_along(rect, side, d0, p0), z)]
            self.quad(pts if up else pts[::-1], rgba)

        if z_floor > z_bottom + 0.05:
            self.panel(rect, side, 0.0, length, z_bottom, z_floor, plinth or color("ab2_plinth"))
        bays = bay_centres(length, pitch, 1.6, 0.9)
        for i in range(floors):
            za, zb = z_floor + i * step, z_floor + (i + 1) * step
            top = zb - 0.4
            level(0.0, length, -depth, 0.0, za + 0.02, floor_col)
            level(0.0, length, -depth, 0.0, top, soffit, up=False)
            self.panel(rect, side, 0.0, length, za, top, wall, proud=-depth)
            for d, sign in ((0.0, 1), (length, -1)):
                pts = [(*_along(rect, side, d, -depth), za), (*_along(rect, side, d, 0.0), za),
                       (*_along(rect, side, d, 0.0), top), (*_along(rect, side, d, -depth), top)]
                self.quad(pts[::-1] if sign > 0 else pts, wall)
            if not open_rail and not (open_ground and i == 0):
                self.panel(rect, side, 0.0, length, za, za + 1.0, rail)
                level(0.0, length, -0.18, 0.0, za + 1.0, rail)
                self.panel(rect, side, 0.0, length, za + 0.86, za + 0.95, line, proud=0.03)
            self.panel(rect, side, 0.0, length, top, zb, slab)
            if i < floors - 1:
                self.shade(rect, side, top - 0.05, zb + 0.15, 0.95, tile)
                o0, o1 = _along(rect, side, 0.0, 0.95), _along(rect, side, length, 0.95)
                w0, w1 = _along(rect, side, 0.0, 0.0), _along(rect, side, length, 0.0)
                self.quad([(*w0, top), (*w1, top), (*o1, top - 0.15), (*o0, top - 0.15)], soffit)
                self.quad([(*o0, top - 0.15), (*o1, top - 0.15), (*o1, top - 0.05), (*o0, top - 0.05)], line)
            for k, d in enumerate(bays):
                if (k + i) % 3 == 1:
                    self.panel(rect, side, d - 0.55, d + 0.55, za + 0.02, za + 2.15, door, proud=0.05 - depth)
                else:
                    self.window(rect, side, d - 0.85, d + 0.85, za + 0.95, za + 2.3, proud=0.05 - depth)
        z_top = z_floor + floors * step - 0.4
        for d in bay_centres(length, pitch, 0.3, 0.2):
            u, v = _along(rect, side, d, -0.2)
            for face in SIDES:
                a, b = edge_of((u - 0.18, u + 0.18, v - 0.18, v + 0.18), face)
                self.quad([(*a, z_floor), (*b, z_floor), (*b, z_top), (*a, z_top)], post)

    def banded_facade(
        self,
        rect: Rect,
        side: str,
        z_bottom: float,
        z_floor: float,
        floors: int,
        step: float,
        wall: RGBA,
        band: RGBA,
        window: str = "hood",
        pitch: float = 4.0,
        win_w: float = 2.0,
        pilasters: bool = True,
    ) -> None:
        """Smooth wall with thin floor bands, corner pilasters and one of three window dressings.

        `window`: "hood" (small sunshade), "reveal" (deep coral surround) or "frame" (white surround).
        """
        length = side_length(rect, side)
        z_eave = z_floor + floors * step
        if z_floor > z_bottom + 0.05:
            self.panel(rect, side, 0.0, length, z_bottom, z_floor, color("ab2_plinth"))
        self.panel(rect, side, 0.0, length, z_floor, z_eave, wall)
        if pilasters and length > 3.0:
            for d0, d1 in ((0.0, 0.4), (length - 0.4, length)):
                self.panel(rect, side, d0, d1, z_floor, z_eave, band, proud=0.06)
        dress, white = color("ab2_reveal"), color("ab2_white")
        for i in range(floors):
            za = z_floor + i * step
            self.panel(rect, side, 0.0, length, za + step - 0.16, za + step, band, proud=0.05)
            z0, z1 = za + 0.95, za + 2.45
            for d in bay_centres(length, pitch, win_w, 0.7):
                a, b = d - win_w / 2.0, d + win_w / 2.0
                if window == "hood":
                    o0, o1 = _along(rect, side, a - 0.25, 0.55), _along(rect, side, b + 0.25, 0.55)
                    w0, w1 = _along(rect, side, a - 0.25, 0.0), _along(rect, side, b + 0.25, 0.0)
                    self.quad([(*o0, z1 + 0.17), (*o1, z1 + 0.17), (*w1, z1 + 0.34), (*w0, z1 + 0.34)], white)
                    self.quad([(*w0, z1 + 0.1), (*w1, z1 + 0.1), (*o1, z1 + 0.08), (*o0, z1 + 0.08)], white)
                    self.quad([(*o0, z1 + 0.08), (*o1, z1 + 0.08), (*o1, z1 + 0.17), (*o0, z1 + 0.17)], band)
                elif window == "reveal":
                    self.panel(rect, side, a - 0.32, b + 0.2, z0 - 0.12, z1 + 0.2, dress, proud=0.05)
                else:
                    self.panel(rect, side, a - 0.16, b + 0.16, z0 - 0.16, z1 + 0.16, white, proud=0.05)
                self.window(rect, side, a, b, z0, z1, proud=0.09)

    # -- roofs -------------------------------------------------------------
    def skirt_roof(
        self,
        rect: Rect,
        z_eave: float,
        widths: dict[str, float],
        rise: float,
        cap: RGBA,
        overhang: float = 0.8,
    ) -> float:
        """Flat concrete roof ringed by sloping tile eaves. A side of width 0 is closed vertically.

        Returns the cap height.
        """
        u0, u1, v0, v1 = rect
        w = {s: widths.get(s, 0.0) for s in SIDES}
        over = {s: (overhang if w[s] > 0 else 0.0) for s in SIDES}
        outer = (u0 - over["w"], u1 + over["e"], v0 - over["s"], v1 + over["n"])
        inner = (u0 + w["w"], u1 - w["e"], v0 + w["s"], v1 - w["n"])
        z_cap = z_eave + rise
        tile, soffit = color("ab2_tile"), color("ab2_white")
        for side in SIDES:
            oa, ob = edge_of(outer, side)
            ia, ib = edge_of(inner, side)
            if w[side] > 0:
                self.quad([(*oa, z_eave), (*ob, z_eave), (*ib, z_cap), (*ia, z_cap)], tile)
                wa, wb = edge_of(rect, side)
                self.quad([(*oa, z_eave), (*wa, z_eave), (*wb, z_eave), (*ob, z_eave)], soffit)
            else:
                self.quad([(*oa, z_eave), (*ob, z_eave), (*ib, z_cap), (*ia, z_cap)], color("ab2_cream"))
        self.flat(inner, z_cap, cap)
        return z_cap

    def hip_roof(self, rect: Rect, z_eave: float, rise: float, rgba: RGBA, overhang: float = 0.8) -> None:
        """Four-sided pitched roof with its ridge along the longer axis, plus an underside soffit."""
        u0, u1, v0, v1 = (rect[0] - overhang, rect[1] + overhang, rect[2] - overhang, rect[3] + overhang)
        sw, se, ne, nw = [(u, v, z_eave) for u, v in _corners((u0, u1, v0, v1))]
        du, dv = u1 - u0, v1 - v0
        zr = z_eave + rise
        uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0
        if du >= dv:
            half = max(0.05, (du - dv) / 2.0)
            r0, r1 = (uc - half, vc, zr), (uc + half, vc, zr)
            self.quad([sw, se, r1, r0], rgba)
            self.tri([se, ne, r1], rgba)
            self.quad([ne, nw, r0, r1], rgba)
            self.tri([nw, sw, r0], rgba)
        else:
            half = max(0.05, (dv - du) / 2.0)
            r0, r1 = (uc, vc - half, zr), (uc, vc + half, zr)
            self.tri([sw, se, r0], rgba)
            self.quad([se, ne, r1, r0], rgba)
            self.tri([ne, nw, r1], rgba)
            self.quad([nw, sw, r0, r1], rgba)
        self.quad([nw, ne, se, sw], color("stucco_white"))

    def frustum_roof(self, base: Rect, top: Rect, z0: float, z1: float, rgba: RGBA) -> None:
        for side in SIDES:
            a, b = edge_of(base, side)
            c, d = edge_of(top, side)
            self.quad([(*a, z0), (*b, z0), (*d, z1), (*c, z1)], rgba)

    def pyramid(self, rect: Rect, z0: float, z_apex: float, rgba: RGBA) -> None:
        apex = ((rect[0] + rect[1]) / 2.0, (rect[2] + rect[3]) / 2.0, z_apex)
        for side in SIDES:
            a, b = edge_of(rect, side)
            self.tri([(*a, z0), (*b, z0), apex], rgba)

    def solar_rows(self, rect: Rect, z: float, pitch: float = 2.6, depth: float = 1.5) -> None:
        u0, u1, v0, v1 = rect
        panel = color("solar_panel")
        v = v0
        while v + depth <= v1 + 1e-6:
            self.quad([(u0, v, z + 0.12), (u1, v, z + 0.12), (u1, v + depth, z + 0.55), (u0, v + depth, z + 0.55)], panel)
            v += pitch


def along_segment(
    a: tuple[float, float], b: tuple[float, float], d: float, proud: float = 0.0,
) -> tuple[float, float]:
    """Point `d` metres from `a` towards `b`, offset `proud` to the right (outward on a CCW outline)."""
    length = max(1e-6, math.dist(a, b))
    tu, tv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    return (a[0] + tu * d + tv * proud, a[1] + tv * d - tu * proud)


def slice_rect(rect: Rect, side: str, d0: float, d1: float) -> Rect:
    """The part of `rect` behind distances d0..d1 along one of its sides (measured as in `edge_of`)."""
    u0, u1, v0, v1 = rect
    return {
        "s": (u0 + d0, u0 + d1, v0, v1),
        "n": (u1 - d1, u1 - d0, v0, v1),
        "e": (u0, u1, v0 + d0, v0 + d1),
        "w": (u0, u1, v1 - d1, v1 - d0),
    }[side]


def side_length(rect: Rect, side: str) -> float:
    return (rect[1] - rect[0]) if side in ("s", "n") else (rect[3] - rect[2])


def bay_centres(length: float, pitch: float, width: float, margin: float) -> list[float]:
    """Evenly spaced bay centres (distance along an edge), centred on the edge."""
    usable = length - 2.0 * margin
    if usable < width:
        return []
    count = int((usable - width) // pitch) + 1
    start = length / 2.0 - (count - 1) * pitch / 2.0
    return [start + i * pitch for i in range(count)]


def _corners(rect: Rect) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = rect
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _along(rect: Rect, side: str, d: float, proud: float) -> tuple[float, float]:
    (au, av), (bu, bv) = edge_of(rect, side)
    length = max(1e-6, side_length(rect, side))
    t = d / length
    nu, nv = _OUTWARD[side]
    return (au + (bu - au) * t + nu * proud, av + (bv - av) * t + nv * proud)
