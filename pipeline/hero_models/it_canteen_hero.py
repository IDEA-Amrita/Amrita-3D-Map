"""Samudra IT Canteen: low-slung terracotta-and-white dining pavilion with teal veranda tarp and north annex.

Faithfully matches the owner's front photographs:
  - Terracotta-red base skirting, white plastered lower wall, dark continuous dining window band.
  - Deep overhanging terracotta veranda roof, bright teal/turquoise tarp awning, festive bunting flags.
  - Louvered dark-green clerestory and wide upper terracotta roof.
  - White flat-roofed right-hand (north) serving annex with dark square windows.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import bmesh

from .facade_kit import SIDES, Kit, Rect, color, edge_of, side_length
from .geom_helpers import HERO_PALETTE, srgb_hex_to_linear_rgba

# Hall plan inside the OSM outline, relative to the outline centre; east strip is courtyard
HALL_OFFSET_U = -3.0
HALL: Rect = (-8.0, 8.0, -17.0, 17.0)
ANNEX_RECT: Rect = (-4.0, 8.6, 12.2, 18.2)

SKIRT_H_M = 0.36
SILL_M = 1.22
EAVE_M = 3.15
EAVE_OVERHANG_M = 2.05
CLERESTORY_INSET_M = 3.4
LOWER_RISE_M = 0.85
CLERESTORY_M = 0.65
UPPER_RISE_M = 1.25
HEIGHT_M = EAVE_M + LOWER_RISE_M + CLERESTORY_M + UPPER_RISE_M

DOOR_V: tuple[float, float] = (6.0, 12.0)  # wide shaded main entrance right of the teal tarp

C_WHITE = srgb_hex_to_linear_rgba("#EFECE5")
C_SKIRT = srgb_hex_to_linear_rgba("#9C4C3D")
C_WINDOW_DARK = srgb_hex_to_linear_rgba("#222524")
C_MULLION = srgb_hex_to_linear_rgba("#3B2E28")
C_ROOF_TILE = srgb_hex_to_linear_rgba("#A94B3E")
C_TEAL_TARP = srgb_hex_to_linear_rgba("#18A39A")
C_CLERESTORY = srgb_hex_to_linear_rgba("#273E34")
C_ANNEX_ROOF = srgb_hex_to_linear_rgba("#A8A49D")
BUNTING_COLORS = (
    srgb_hex_to_linear_rgba("#D9423B"),
    srgb_hex_to_linear_rgba("#F2C94C"),
    srgb_hex_to_linear_rgba("#18A39A"),
    srgb_hex_to_linear_rgba("#E05A97"),
    srgb_hex_to_linear_rgba("#F2994A"),
)


@dataclass(frozen=True)
class CanteenFrame:
    origin: tuple[float, float]
    north: tuple[float, float]  # unit vector along the hall

    def to_xy(self, u: float, v: float) -> tuple[float, float]:
        nx, ny = self.north
        return (self.origin[0] + u * ny + v * nx, self.origin[1] - u * nx + v * ny)

    def ring(self, points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [self.to_xy(u, v) for u, v in points]


def frame_from_hall_ring(ring: list[tuple[float, float]]) -> CanteenFrame:
    """Recover the frame from the CCW hall ring (SW, SE, NE, NW) emitted by the footprint normaliser."""
    sw, se, ne, nw = ring[:4]
    dx = (ne[0] - se[0]) + (nw[0] - sw[0])
    dy = (ne[1] - se[1]) + (nw[1] - sw[1])
    span = math.hypot(dx, dy)
    centre = (sum(p[0] for p in ring[:4]) / 4.0, sum(p[1] for p in ring[:4]) / 4.0)
    return CanteenFrame(centre, (dx / span, dy / span))


def normalize_it_canteen_footprint_rings(outline: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """Replace the OSM outline with the hall rectangle, aligned to the outline's long axis."""
    pts = outline[:-1] if len(outline) > 1 and outline[0] == outline[-1] else outline
    centre = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    ax, ay = max(
        ((b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1])),
        key=lambda d: math.hypot(*d),
    )
    if ay < 0:
        ax, ay = -ax, -ay
    span = math.hypot(ax, ay)
    outline_frame = CanteenFrame(centre, (ax / span, ay / span))
    hall_frame = CanteenFrame(outline_frame.to_xy(HALL_OFFSET_U, 0.0), outline_frame.north)
    u0, u1, v0, v1 = HALL
    return [hall_frame.ring([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])]


def build_it_canteen(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    ring: list[tuple[float, float]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build Samudra IT Canteen pavilion, teal tarp, north white annex, bunting and two-tier roof."""
    frame = frame_from_hall_ring(ring)
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=frame.to_xy)
    zs = [terrain.sample(*p) for p in ring]
    z_bottom, z_floor = min(zs) - 1.2, max(zs) + 0.25
    z_eave = z_floor + EAVE_M

    for side in SIDES:
        _wall(kit, side, z_bottom, z_floor, z_eave)
    _entrance_and_tarp(kit, z_floor, z_eave)
    _north_annex(kit, z_bottom, z_floor, z_eave)
    _roof(kit, z_eave)
    return kit.world_pts


def _wall(kit: Kit, side: str, z_bottom: float, z_floor: float, z_eave: float) -> None:
    """Terracotta skirting, white lower stucco dado, dark continuous window band + slim mullions."""
    length = side_length(HALL, side)
    kit.panel(HALL, side, 0.0, length, z_bottom, z_floor, color("sandstone_plinth"))
    kit.panel(HALL, side, 0.0, length, z_floor, z_floor + SKIRT_H_M, C_SKIRT)
    kit.panel(HALL, side, 0.0, length, z_floor + SKIRT_H_M, z_floor + SILL_M, C_WHITE)
    kit.panel(HALL, side, 0.0, length, z_floor + SILL_M, z_eave, C_WINDOW_DARK)
    bays = max(1, round(length / 2.2))
    step = length / bays
    for i in range(bays):
        kit.window(HALL, side, i * step + 0.16, (i + 1) * step - 0.16, z_floor + SILL_M + 0.12, z_eave - 0.24, 0.05)
    for i in range(bays + 1):
        d = min(max(i * step, 0.10), length - 0.10)
        kit.panel(HALL, side, d - 0.09, d + 0.09, z_floor + SILL_M, z_eave, C_MULLION, proud=0.07)


def _entrance_and_tarp(kit: Kit, z_floor: float, z_eave: float) -> None:
    """Main right-hand east entrance, landing threshold, signature teal awning tarp & bunting."""
    d0, d1 = DOOR_V[0] - HALL[2], DOOR_V[1] - HALL[2]
    kit.panel(HALL, "e", d0, d1, z_floor, z_eave - 0.08, color("recess_shadow"), proud=0.12)
    for d in (d0, 0.5 * (d0 + d1), d1):
        kit.panel(HALL, "e", d - 0.14, d + 0.14, z_floor, z_eave, C_WHITE, proud=0.18)
    u1 = HALL[1]
    kit.box((u1, u1 + 1.4, DOOR_V[0] - 0.3, DOOR_V[1] + 0.3), z_floor - 0.6, z_floor + 0.02,
            color("sandstone_plinth"), color("path_stone"))

    # Sloped bright teal tarp awning over right-center bays (u1..u1+2.05, v=-2.0..6.0)
    z_hi = z_eave - 0.14
    z_lo = z_eave - 0.72
    u_out = u1 + EAVE_OVERHANG_M
    kit.quad([(u1, -2.0, z_hi), (u_out, -2.0, z_lo), (u_out, 6.0, z_lo), (u1, 6.0, z_hi)], C_TEAL_TARP)
    kit.quad([(u1, 6.0, z_hi - 0.03), (u_out, 6.0, z_lo - 0.03), (u_out, -2.0, z_lo - 0.03), (u1, -2.0, z_hi - 0.03)], C_TEAL_TARP)

    # Festive triangular bunting pennants hanging across the main entrance bay (u = u1 + 1.85)
    bu = u1 + EAVE_OVERHANG_M - 0.15
    bz_top = z_eave - 0.18
    for idx, v_mid in enumerate((6.6, 7.8, 9.0, 10.2, 11.4)):
        col = BUNTING_COLORS[idx % len(BUNTING_COLORS)]
        kit.tri([(bu, v_mid - 0.42, bz_top), (bu, v_mid + 0.42, bz_top), (bu, v_mid, bz_top - 0.48)], col)
        kit.tri([(bu, v_mid + 0.42, bz_top), (bu, v_mid - 0.42, bz_top), (bu, v_mid, bz_top - 0.48)], col)


def _north_annex(kit: Kit, z_bottom: float, z_floor: float, z_eave: float) -> None:
    """White stucco flat-roofed serving annex on the right (north) side of Photo 5."""
    z_top = z_eave + 0.30
    kit.box(ANNEX_RECT, z_bottom, z_floor + SKIRT_H_M, C_SKIRT, C_ANNEX_ROOF)
    kit.box(ANNEX_RECT, z_floor + SKIRT_H_M, z_top, C_WHITE, C_ANNEX_ROOF)
    # Dark parapet rim & two serving windows facing east
    kit.panel(ANNEX_RECT, "e", 1.2, 2.8, z_floor + 1.25, z_floor + 2.35, C_WINDOW_DARK, proud=0.06)
    kit.panel(ANNEX_RECT, "e", 3.6, 5.0, z_floor + 1.25, z_floor + 2.35, C_WINDOW_DARK, proud=0.06)


def _roof(kit: Kit, z_eave: float) -> None:
    """Wide lower terracotta veranda roof, dark-green clerestory band, and low-pitched upper roof."""
    u0, u1, v0, v1 = HALL
    o, i = EAVE_OVERHANG_M, CLERESTORY_INSET_M
    outer: Rect = (u0 - o, u1 + o, v0 - o, v1 + o)
    inner: Rect = (u0 + i, u1 - i, v0 + i, v1 - i)
    z_break = z_eave + LOWER_RISE_M
    z_top = z_break + CLERESTORY_M
    timber = srgb_hex_to_linear_rgba(HERO_PALETTE["timber_post"])

    kit.frustum_roof(outer, inner, z_eave - 0.14, z_break, C_ROOF_TILE)
    for side in SIDES:
        oa, ob = edge_of(outer, side)
        wa, wb = edge_of(HALL, side)
        kit.quad([(*oa, z_eave - 0.14), (*wa, z_eave), (*wb, z_eave), (*ob, z_eave - 0.14)], timber)
    for side in SIDES:
        length = side_length(inner, side)
        kit.panel(inner, side, 0.0, length, z_break, z_top, C_CLERESTORY)
        posts = max(2, round(length / 3.0))
        for k in range(posts + 1):
            d = min(max(k * length / posts, 0.10), length - 0.10)
            kit.panel(inner, side, d - 0.10, d + 0.10, z_break, z_top, C_WHITE, proud=0.06)
    kit.hip_roof(inner, z_top, UPPER_RISE_M, C_ROOF_TILE, overhang=1.0)
