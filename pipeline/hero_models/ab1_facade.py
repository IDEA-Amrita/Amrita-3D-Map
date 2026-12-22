"""AB-1's front-facing wing walls, from the owner's Dec 2026 photos and videos.

Every bay is a wide two-mullion window under its own projecting white sunshade, between salmon pilasters that
rise above the parapet and carry a terracotta cap. The road-facing end of the west arm has a painted mural on its
ground floor. Only walls seen in that footage are dressed; the back and the courtyards keep the generic windows.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .geom_helpers import add_quad_vc, srgb_hex_to_linear_rgba

Point = tuple[float, float]

PILASTER_HEX = "#EBB590"
CAP_HEX = "#D08562"
SHADE_HEX = "#F4F0E6"
SHADE_LIP_HEX = "#DDA783"
FRAME_HEX = "#EFEBE0"
WALL_HEX = "#F1ECDF"
MURAL_SKY_HEX = "#E8F2DC"
MURAL_HILL_HEX = "#8DB58A"
MURAL_INK_HEX = "#37474F"

BAY_PITCH_M = 3.3
END_MARGIN_M = 0.45
TOWER_AXIS_X = 246.8
TOWER_CLEAR_HX = 14.5


def is_front_wall(a: Point, b: Point, ring: list[Point]) -> bool:
    """True for outer walls seen from the front garden or the side roads."""
    mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
    if abs(mx - TOWER_AXIS_X) < TOWER_CLEAR_HX and my < -260.0:
        return False  # the entrance tower is modelled on its own
    nx, ny = _outward(a, b, ring)
    return ny < -0.25 or (abs(nx) > 0.95 and (mx < 179.5 or mx > 309.0))


def _outward(a: Point, b: Point, ring: list[Point]) -> Point:
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1]))
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1.0
    side = 1.0 if area > 0 else -1.0
    return (side * dy / length, -side * dx / length)


def append_ab1_front_facade(
    bm: bmesh.types.BMesh,
    col: Any,
    win_lit_bm: bmesh.types.BMesh,
    win_dark_bm: bmesh.types.BMesh,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    ring: list[Point],
    z_plinth: float,
    z_eave: float,
    z_top: float,
    floors: int,
) -> None:
    ox, oy, oz = offset_xyz
    step = (z_eave - z_plinth) / floors
    pilaster, cap = srgb_hex_to_linear_rgba(PILASTER_HEX), srgb_hex_to_linear_rgba(CAP_HEX)
    shade, lip = srgb_hex_to_linear_rgba(SHADE_HEX), srgb_hex_to_linear_rgba(SHADE_LIP_HEX)
    frame = srgb_hex_to_linear_rgba(FRAME_HEX)

    for index, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        length = math.dist(a, b)
        if length < 4.0 or not is_front_wall(a, b, ring):
            continue
        tx, ty = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = _outward(a, b, ring)
        mural = nx < -0.95 and 0.5 * (a[0] + b[0]) < 179.5

        def world(u: float, d: float, z: float) -> tuple[float, float, float]:
            return (a[0] + tx * u + nx * d, a[1] + ty * u + ny * d, z)

        def quad(p0, p1, p2, p3, rgba) -> None:
            """Quad from (along, out, height) corners, wound to face away from the wall."""
            pts = [world(*p) for p in (p0, p1, p2, p3)]
            verts = [bm.verts.new((x - ox, y - oy, z - oz)) for x, y, z in pts]
            add_quad_vc(bm, col, *verts, rgba)

        def panel(u0: float, u1: float, z0: float, z1: float, d: float, rgba) -> None:
            if _turns_left(a, b, nx, ny):
                u0, u1 = u1, u0
            quad((u0, d, z0), (u1, d, z0), (u1, d, z1), (u0, d, z1), rgba)

        def slab(u0: float, u1: float, z0: float, z1: float, depth: float, top, face) -> None:
            """A ledge sticking out of the wall: top, front, underside and both cheeks."""
            if _turns_left(a, b, nx, ny):
                u0, u1 = u1, u0
            quad((u0, depth, z1), (u1, depth, z1), (u1, 0.0, z1), (u0, 0.0, z1), top)
            quad((u0, depth, z0), (u1, depth, z0), (u1, depth, z1), (u0, depth, z1), face)
            quad((u0, 0.0, z0), (u1, 0.0, z0), (u1, depth, z0), (u0, depth, z0), top)
            quad((u0, 0.0, z0), (u0, depth, z0), (u0, depth, z1), (u0, 0.0, z1), face)
            quad((u1, depth, z0), (u1, 0.0, z0), (u1, 0.0, z1), (u1, depth, z1), face)

        bays = max(1, round((length - 2 * END_MARGIN_M) / BAY_PITCH_M))
        pitch = (length - 2 * END_MARGIN_M) / bays
        ground = max(terrain.sample(*a), terrain.sample(*b))
        low = min(terrain.sample(a[0] + tx * length * k / 6.0, a[1] + ty * length * k / 6.0) for k in range(7))
        if z_plinth - low > 0.3:  # the wall runs down to the ground instead of standing on a tall grey base
            panel(0.0, length, low - 0.3, z_plinth, 0.02, srgb_hex_to_linear_rgba(WALL_HEX))

        for floor in range(floors):
            base = z_plinth + floor * step
            z0, z1 = base + step * 0.28, base + step * 0.72
            if mural and floor == 0:
                _paint_mural(panel, END_MARGIN_M, length - END_MARGIN_M, low + 0.9, base + step * 0.92)
            if z0 < ground + 0.1:
                continue
            for bay in range(bays):
                u = END_MARGIN_M + (bay + 0.5) * pitch
                half = 0.5 * pitch - 0.48
                lit = (index * 11 + floor * 37 + bay * 19) % 10 < 6
                _glass(win_lit_bm if lit else win_dark_bm, world, u - half, u + half, z0, z1,
                       _turns_left(a, b, nx, ny))
                for offset in (-half / 3.0, half / 3.0):
                    panel(u + offset - 0.05, u + offset + 0.05, z0, z1, 0.09, frame)
                panel(u - half - 0.08, u + half + 0.08, z0 - 0.14, z0, 0.11, frame)
                slab(u - half - 0.22, u + half + 0.22, z1 + 0.10, z1 + 0.24, 0.62, shade, lip)

        for k in range(bays + 1):
            u = END_MARGIN_M + k * pitch
            slab(u - 0.18, u + 0.18, min(low, z_plinth) - 0.3, z_top + 0.45, 0.22, cap, pilaster)
            slab(u - 0.26, u + 0.26, z_top + 0.45, z_top + 0.6, 0.3, cap, cap)


def _turns_left(a: Point, b: Point, nx: float, ny: float) -> bool:
    """Whether walking a -> b has the outside on the left, so corners must be emitted the other way round."""
    return (b[0] - a[0]) * ny - (b[1] - a[1]) * nx > 0.0


def _glass(target: bmesh.types.BMesh, world, u0: float, u1: float, z0: float, z1: float, flip: bool) -> None:
    if flip:
        u0, u1 = u1, u0
    verts = [target.verts.new(world(u, 0.065, z)) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
    for tri in ((0, 1, 2), (0, 2, 3)):
        try:
            target.faces.new([verts[i] for i in tri]).smooth = False
        except ValueError:
            pass


def _paint_mural(panel, u0: float, u1: float, z0: float, z1: float) -> None:
    """Pale landscape with hills, a seated figure and a flight of birds."""
    sky, hill, ink = (srgb_hex_to_linear_rgba(h) for h in (MURAL_SKY_HEX, MURAL_HILL_HEX, MURAL_INK_HEX))
    span, rise = u1 - u0, z1 - z0

    def block(fu: float, fz: float, fw: float, fh: float, rgba, d: float) -> None:
        panel(u0 + span * fu, u0 + span * (fu + fw), z0 + rise * fz, z0 + rise * (fz + fh), d, rgba)

    block(0.0, 0.0, 1.0, 1.0, sky, 0.03)
    for fu, fw, fh in ((0.0, 0.34, 0.34), (0.22, 0.30, 0.22), (0.55, 0.45, 0.28)):
        block(fu, 0.0, fw, fh, hill, 0.04)
    for fu, fz, fw, fh in ((0.17, 0.18, 0.09, 0.22), (0.195, 0.40, 0.045, 0.12), (0.13, 0.16, 0.17, 0.07)):
        block(fu, fz, fw, fh, ink, 0.05)
    for fu, fz in ((0.48, 0.86), (0.55, 0.92), (0.61, 0.84), (0.69, 0.91)):
        block(fu, fz, 0.035, 0.045, ink, 0.05)
        block(fu + 0.035, fz + 0.035, 0.03, 0.035, ink, 0.05)
