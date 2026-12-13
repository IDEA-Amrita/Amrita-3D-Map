"""Amrita Guest House (2026 Ettimadai architecture): main twin-courtyard rotunda complex,
west covered breezeway & dining/kitchen annex, and north 3-storey Guest House Annexe.

Ground truth sources:
- Satellite (`pipeline/refs/guest_house_sat.jpg` / `gargi_guesthouse_sat.jpg`): twin open internal
  courtyards (north with mature shade tree, south open lawn), central circular rotunda, east
  portico, raised NE/SE corner crowns, ~14m west covered breezeway to two-part dining annex, and
  the tilted (+5.3 deg) U-shaped 3-storey Guest House Annexe north of the main building.
- IRL exterior (`pipeline/refs/guest_house_irl.jpg`, `amrita.edu`, EasyTourz / P4Panorama 360 spheres):
  2-storey warm cream/ivory stucco, continuous sloping terracotta Mangalore-tile chajjas, white
  filigree balustrades, sculpted white kumbha porte-cochere pillars with east triangular mukhappu
  pediment, conical rotunda roof with white double cornice & kalasha finial, and 3-storey cream
  Guest House Annexe with terracotta window chajjas and east porte-cochere.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .facade_kit import Kit, Rect, bay_centres
from .geom_helpers import add_box_vc, add_cylinder_vc, add_hipped_roof_vc, srgb_hex_to_linear_rgba

HERO_GUEST_HOUSE_ID = "way/380829427"
GUEST_HOUSE_DINING_EAST_ID = "overture/ad2c8b1e-452"
GUEST_HOUSE_DINING_WEST_ID = "overture/5f45283a-f87"
GUEST_HOUSE_ANNEXE_ID = "overture/db73729f-7f9"
GUEST_HOUSE_ANNEXE_PORCH_ID = "overture/3267b8e2-dbd"

MANAGED_IDS = frozenset({
    HERO_GUEST_HOUSE_ID,
    GUEST_HOUSE_DINING_EAST_ID,
    GUEST_HOUSE_DINING_WEST_ID,
    GUEST_HOUSE_ANNEXE_ID,
})

# 2026 Ettimadai Guest House palette (sRGB hex converted to linear RGBA for mat_body)
_WALL_CREAM = "#EFE6DC"
_WALL_SHADED = "#DDD2C5"
_WHITE_TRIM = "#F7F4EF"
_PLINTH_STONE = "#C9BEB0"
_TILE_TERRACOTTA = "#B95641"
_TILE_CHAJJA = "#A84A37"
_ROOF_TERRACE = "#C7C1B7"
_ROOF_RIB = "#B5AEA3"
_ROOF_CHARCOAL = "#4C5055"
_TEAK_WOOD = "#553226"
_SHADOW_RECESS = "#2A2E33"
_CARPET_RED = "#9E302C"
_COURTYARD_LAWN = "#4D7B35"
_PORTE_PAVING = "#BEBDB8"

# Main Guest House axis (world XY, East = +X, North = +Y)
_ROTUNDA_XY = (-182.6, -138.4)
_ROTUNDA_R = 6.25
_FLOOR_STEP = 3.6
_WALL_H = 2 * _FLOOR_STEP  # 7.2 m


def builds(fid: str) -> bool:
    return fid in MANAGED_IDS


def calibration(fid: str) -> tuple[int, float] | None:
    if fid == HERO_GUEST_HOUSE_ID:
        return (2, 7.4)
    if fid == GUEST_HOUSE_DINING_EAST_ID:
        return (1, 4.2)
    if fid == GUEST_HOUSE_DINING_WEST_ID:
        return (1, 4.0)
    if fid == GUEST_HOUSE_ANNEXE_ID:
        return (3, 10.2)
    return None


def _rgba(hex_col: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(hex_col)


def _poly_frame(ring: list[tuple[float, float]]) -> tuple[tuple[float, float], float, Rect]:
    """Axis-aligned frame fitted to the longest edge of an orthogonal polygon."""
    a, b = max(zip(ring, ring[1:] + ring[:1]), key=lambda e: math.dist(*e))
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    while ang > math.pi / 4.0:
        ang -= math.pi / 2.0
    while ang <= -math.pi / 4.0:
        ang += math.pi / 2.0
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    ca, sa = math.cos(ang), math.sin(ang)
    uv = [((p[0] - cx) * ca + (p[1] - cy) * sa, -(p[0] - cx) * sa + (p[1] - cy) * ca) for p in ring]
    rect = (min(p[0] for p in uv), max(p[0] for p in uv), min(p[1] for p in uv), max(p[1] for p in uv))
    return (cx, cy), ang, rect


def _parapet(kit: Kit, rect: Rect, z_roof: float, deck: tuple[float, float, float, float],
             coping: tuple[float, float, float, float], rim_h: float = 0.55, rim_w: float = 0.34) -> None:
    """Flat concrete terrace recessed inside a crisp parapet wall."""
    u0, u1, v0, v1 = rect
    kit.box(rect, z_roof, z_roof + rim_h, coping, coping)
    if (u1 - u0) > 2.4 * rim_w and (v1 - v0) > 2.4 * rim_w:
        kit.flat((u0 + rim_w, u1 - rim_w, v0 + rim_w, v1 - rim_w), z_roof + rim_h + 0.02, deck)


def _wing_windows(kit: Kit, rect: Rect, sides: tuple[str, ...], z_floor: float, floors: int,
                  step: float = _FLOOR_STEP, pitch: float = 3.8, width: float = 1.4, margin: float = 1.4) -> None:
    """Emit teak-framed windows + night-glow glass across specified sides and floor levels."""
    teak = _rgba(_TEAK_WOOD)
    for side in sides:
        length = (rect[1] - rect[0]) if side in ("s", "n") else (rect[3] - rect[2])
        centres = bay_centres(length, pitch, width, margin)
        for lv in range(floors):
            za = z_floor + lv * step
            wz0, wz1 = za + 0.95, za + step - 0.85
            for d in centres:
                kit.panel(rect, side, d - width * 0.54, d + width * 0.54, wz0 - 0.08, wz1 + 0.08, teak, proud=0.03)
                kit.window(rect, side, d - width * 0.44, d + width * 0.44, wz0, wz1, proud=0.07)


def _veranda_panel(kit: Kit, rect: Rect, side: str, z_floor: float, floors: int,
                   step: float = _FLOOR_STEP, pitch: float = 3.2) -> None:
    """Colonnaded open veranda with white balustrade rail, teak openings, and cream columns."""
    length = (rect[1] - rect[0]) if side in ("s", "n") else (rect[3] - rect[2])
    white = _rgba(_WHITE_TRIM)
    recess = _rgba(_SHADOW_RECESS)
    cream = _rgba(_WALL_CREAM)
    teak = _rgba(_TEAK_WOOD)
    tile = _rgba(_TILE_CHAJJA)
    for lv in range(floors):
        za = z_floor + lv * step
        zb = za + step
        # Balustrade parapet + recessed veranda shadow + slab fascia
        kit.panel(rect, side, 0.2, length - 0.2, za + 0.05, za + 1.02, white, proud=0.05)
        kit.panel(rect, side, 0.3, length - 0.3, za + 1.02, zb - 0.38, recess, proud=0.02)
        kit.panel(rect, side, 0.0, length, zb - 0.38, zb, white, proud=0.06)
        # Teak door/window glazing inside veranda bays
        for d in bay_centres(length, pitch, 1.3, 1.3):
            kit.panel(rect, side, d - 0.72, d + 0.72, za + 1.02, zb - 0.65, teak, proud=0.035)
            kit.window(rect, side, d - 0.55, d + 0.55, za + 1.12, zb - 0.78, proud=0.065)
        # Continuous terracotta chajja overhang between floors & at eave
        kit.shade(rect, side, zb - 0.46, zb + 0.14, 0.78, tile)
    # Square cream colonnade columns
    for d in bay_centres(length, pitch, 0.36, 0.4):
        kit.panel(rect, side, d - 0.18, d + 0.18, z_floor, z_floor + floors * step - 0.35, cream, proud=0.11)


def _corner_pavilion(kit: Kit, rect: Rect, outward_sides: tuple[str, ...], z_bottom: float, z_floor: float) -> None:
    """2-storey NE/SE corner pavilion with colonnaded verandas, chajjas, and raised hipped terracotta crown."""
    u0, u1, v0, v1 = rect
    z_eave = z_floor + _WALL_H
    wall = _rgba(_WALL_CREAM)
    white = _rgba(_WHITE_TRIM)
    tile = _rgba(_TILE_TERRACOTTA)
    terrace = _rgba(_ROOF_TERRACE)
    plinth = _rgba(_PLINTH_STONE)

    kit.box(rect, z_bottom, z_floor, plinth, plinth)
    kit.box(rect, z_floor, z_eave, wall, terrace)

    for s in outward_sides:
        _veranda_panel(kit, rect, s, z_floor, 2, pitch=3.3)
    other_sides = tuple(s for s in ("s", "e", "n", "w") if s not in outward_sides)
    _wing_windows(kit, rect, other_sides, z_floor, 2, pitch=3.6)

    # White balustrade parapet + recessed clerestory + pitched terracotta hipped crown (verified in guest_house_irl.jpg)
    _parapet(kit, rect, z_eave, terrace, white, rim_h=0.55, rim_w=0.35)
    crown_base = (u0 + 1.25, u1 - 1.25, v0 + 1.25, v1 - 1.25)
    crown_eave_z = z_eave + 1.25
    kit.box(crown_base, z_eave + 0.35, crown_eave_z, wall, white)
    kit.hip_roof(crown_base, crown_eave_z, 1.95, tile, overhang=0.75)
    # Terracotta eave chajja overhang along outer pavilion faces
    for s in outward_sides:
        kit.shade(rect, s, z_eave - 0.12, z_eave + 0.45, 0.85, tile)


def _kumbha_pillar(bm: bmesh.types.BMesh, col_layer: Any, cx: float, cy: float,
                   z0: float, z1: float, offset_xyz: tuple[float, float, float]) -> None:
    """Traditional South Indian sculpted white vase-shaped pillar (plinth + bulbous shaft + capital)."""
    white = _rgba(_WHITE_TRIM)
    plinth = _rgba(_PLINTH_STONE)
    h = z1 - z0
    # Base plinth box
    add_box_vc(bm, col_layer, cx, cy, z0, z0 + 0.42, 0.38, 0.38, plinth, white, offset_xyz=offset_xyz)
    # Bulbous pot lower section
    add_cylinder_vc(bm, col_layer, cx, cy, z0 + 0.42, z0 + 0.92, 0.28, 0.38, 8, white, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, cx, cy, z0 + 0.92, z0 + 1.25, 0.38, 0.24, 8, white, offset_xyz=offset_xyz)
    # Tapered neck & shaft
    add_cylinder_vc(bm, col_layer, cx, cy, z0 + 1.25, z1 - 0.45, 0.24, 0.21, 8, white, offset_xyz=offset_xyz)
    # Flared corbel capital
    add_cylinder_vc(bm, col_layer, cx, cy, z1 - 0.45, z1 - 0.16, 0.21, 0.35, 8, white, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, cx, cy, z1 - 0.16, z1, 0.40, 0.40, white, white, offset_xyz=offset_xyz)


def _build_rotunda_and_portico(
    kit: Kit,
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    z_bottom: float,
    z_floor: float,
) -> None:
    """Circular 2-storey rotunda, conical terracotta roof + kalasha finial, and east pillared portico."""
    rx, ry = _ROTUNDA_XY
    rad = _ROTUNDA_R
    z_eave = z_floor + _WALL_H
    wall = _rgba(_WALL_CREAM)
    white = _rgba(_WHITE_TRIM)
    tile = _rgba(_TILE_TERRACOTTA)
    chajja = _rgba(_TILE_CHAJJA)
    teak = _rgba(_TEAK_WOOD)
    recess = _rgba(_SHADOW_RECESS)
    carpet = _rgba(_CARPET_RED)
    paving = _rgba(_PORTE_PAVING)
    ox, oy, oz = offset_xyz

    # 1. Circular 2-storey rotunda drum (16 sides)
    sides = 16
    add_cylinder_vc(bm, col_layer, rx, ry, z_bottom, z_floor, rad + 0.25, rad + 0.25, sides, _rgba(_PLINTH_STONE), offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, rx, ry, z_floor, z_eave + 0.4, rad, rad, sides, wall, offset_xyz=offset_xyz)

    # Mid-floor circular terracotta chajja overhang (z_floor + 3.35..3.95)
    add_cylinder_vc(
        bm, col_layer, rx, ry, z_floor + 3.35, z_floor + 3.92,
        rad + 0.85, rad + 0.05, sides, chajja, white, offset_xyz=offset_xyz, emit_bottom=True,
    )
    # Bold white double-banded circular cornice ring at eave
    add_cylinder_vc(
        bm, col_layer, rx, ry, z_eave + 0.35, z_eave + 0.65,
        rad + 0.28, rad + 0.28, sides, white, offset_xyz=offset_xyz,
    )
    add_cylinder_vc(
        bm, col_layer, rx, ry, z_eave + 0.72, z_eave + 1.02,
        rad + 0.36, rad + 0.36, sides, white, white, offset_xyz=offset_xyz,
    )

    # Wide dark-framed curved windows around the east/NE/SE half of the rotunda (angles -105..+105 deg)
    for lv, wz0, wz1 in ((0, z_floor + 1.0, z_floor + 2.8), (1, z_floor + 4.35, z_floor + 6.55)):
        for i in range(sides):
            ang0 = 2.0 * math.pi * i / sides
            ang1 = 2.0 * math.pi * (i + 1) / sides
            amid = 0.5 * (ang0 + ang1)
            # East-facing arc (-115 to +115 deg), skip central portico doorway on ground level
            if math.cos(amid) < -0.35:
                continue
            if lv == 0 and abs(math.sin(amid)) < 0.32 and math.cos(amid) > 0.7:
                continue
            p0 = (rx + (rad + 0.05) * math.cos(ang0), ry + (rad + 0.05) * math.sin(ang0))
            p1 = (rx + (rad + 0.05) * math.cos(ang1), ry + (rad + 0.05) * math.sin(ang1))
            # Inset along chord
            q0 = (p0[0] + (p1[0] - p0[0]) * 0.14, p0[1] + (p1[1] - p0[1]) * 0.14)
            q1 = (p0[0] + (p1[0] - p0[0]) * 0.86, p0[1] + (p1[1] - p0[1]) * 0.86)
            kit.quad([(q0[0], q0[1], wz0 - 0.08), (q1[0], q1[1], wz0 - 0.08), (q1[0], q1[1], wz1 + 0.08), (q0[0], q0[1], wz1 + 0.08)], teak)
            # Glass panel slightly proud
            nx, ny = math.cos(amid) * 0.04, math.sin(amid) * 0.04
            g0, g1 = (q0[0] + nx, q0[1] + ny), (q1[0] + nx, q1[1] + ny)
            target = win_lit_bm if (i + lv) % 2 == 0 else win_dark_bm
            if target is not None:
                vs = [
                    target.verts.new((g0[0] - ox, g0[1] - oy, wz0 - oz)),
                    target.verts.new((g1[0] - ox, g1[1] - oy, wz0 - oz)),
                    target.verts.new((g1[0] - ox, g1[1] + ny * 0 - oy, wz1 - oz)),
                    target.verts.new((g0[0] - ox, g0[1] - oy, wz1 - oz)),
                ]
                # Ensure g1[1] uses g1[1] cleanly
                vs[2].co.y = g1[1] - oy
                for tri in ((vs[0], vs[1], vs[2]), (vs[0], vs[2], vs[3])):
                    target.faces.new(tri).smooth = False

    # Conical terracotta roof + 4 white ridge ribs + tiered white kalasha finial
    cone_z0 = z_eave + 1.00
    cone_z1 = cone_z0 + 3.95
    add_cylinder_vc(
        bm, col_layer, rx, ry, cone_z0, cone_z1,
        rad + 0.72, 0.20, sides, tile, offset_xyz=offset_xyz, emit_bottom=True,
    )
    # 4 crisp white hip ribs along cardinal axes
    for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        ca, sa = math.cos(ang), math.sin(ang)
        px, py = -sa * 0.09, ca * 0.09
        r_out = rad + 0.74
        p_b0 = (rx + r_out * ca - px, ry + r_out * sa - py, cone_z0 + 0.02)
        p_b1 = (rx + r_out * ca + px, ry + r_out * sa + py, cone_z0 + 0.02)
        p_t1 = (rx + 0.22 * ca + px, ry + 0.22 * sa + py, cone_z1 + 0.03)
        p_t0 = (rx + 0.22 * ca - px, ry + 0.22 * sa - py, cone_z1 + 0.03)
        kit.quad([p_b0, p_b1, p_t1, p_t0], white)
    # White multi-tiered kalasha finial
    add_cylinder_vc(bm, col_layer, rx, ry, cone_z1 - 0.05, cone_z1 + 0.42, 0.36, 0.42, 8, white, white, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, rx, ry, cone_z1 + 0.42, cone_z1 + 0.85, 0.30, 0.14, 8, white, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, rx, ry, cone_z1 + 0.85, cone_z1 + 1.45, 0.12, 0.02, 8, white, offset_xyz=offset_xyz)

    # 2. Projecting East Entrance Portico (Porte-Cochere over curved driveway at X ~ -174.5)
    # Driveway grade under the portico stays open for vehicles/walkers; 4 corner pillars support roof.
    drive_z = terrain.sample(-174.5, ry) + 0.26
    px0, px1 = -177.2, -171.2
    py0, py1 = ry - 4.2, ry + 4.2
    # Paved granite apron under portico (cleanly over OSM driveway)
    kit.box((px0, px1, py0, py1), drive_z - 0.6, drive_z + 0.01, _rgba(_PLINTH_STONE), paving)

    # 3 wide marble entrance steps + red-carpet runner on West side leading up to Guest House z_floor
    step_span = max(0.35, z_floor - drive_z)
    for si in range(3):
        t0, t1 = si / 3.0, (si + 1) / 3.0
        sx0 = -177.6 + si * 0.42
        sx1 = -176.2 - si * 0.42
        sz1 = drive_z + step_span * t1
        kit.box((-178.0, sx1, ry - 2.6, ry + 2.6), drive_z - 0.1, sz1, white, white)
        kit.flat((-178.0, sx1 + 0.02, ry - 0.9, ry + 0.9), sz1 + 0.015, carpet)

    # Recessed dark-teak glazed double entrance doors on West portico wall
    kit.box((-178.6, -177.5, ry - 2.3, ry + 2.3), z_floor, z_floor + 3.2, recess, wall)
    kit.quad([(-177.48, ry - 1.45, z_floor + 0.05), (-177.48, ry + 1.45, z_floor + 0.05),
              (-177.48, ry + 1.45, z_floor + 2.75), (-177.48, ry - 1.45, z_floor + 2.75)], teak)

    # 4 sculpted white kumbha pillars supporting the porte-cochere ceiling (clearance >= 3.85 m above driveway)
    p_z1 = drive_z + 4.10
    for px in (px0 + 0.55, px1 - 0.55):
        for py in (py0 + 0.55, py1 - 0.55):
            _kumbha_pillar(bm, col_layer, px, py, drive_z, p_z1, offset_xyz)

    # Portico beam entablature + pitched terracotta hipped roof + white east triangular mukhappu pediment
    kit.box((px0 - 0.1, px1 + 0.1, py0 - 0.1, py1 + 0.1), p_z1, p_z1 + 0.45, white, wall)
    add_hipped_roof_vc(
        bm, col_layer, 0.5 * (px0 + px1), ry, p_z1 + 0.45, p_z1 + 2.25,
        0.5 * (px1 - px0) + 0.55, 0.5 * (py1 - py0) + 0.55,
        tile, soffit_rgba=white, offset_xyz=offset_xyz,
    )
    # Crisp white South Indian triangular gable pediment (mukhappu) centered on East portico face
    gx0, gx1 = px1 + 0.45, px1 + 0.85
    gy_half = 2.05
    gz0, gz_peak = p_z1 + 0.35, p_z1 + 2.05
    # Pediment gable face (East) + sloped terracotta cap cheeks
    kit.tri([(gx1, ry - gy_half, gz0), (gx1, ry + gy_half, gz0), (gx1, ry, gz_peak)], white)
    kit.quad([(gx0, ry - gy_half, gz0), (gx1, ry - gy_half, gz0), (gx1, ry, gz_peak), (gx0, ry, gz_peak)], tile)
    kit.quad([(gx1, ry + gy_half, gz0), (gx0, ry + gy_half, gz0), (gx0, ry, gz_peak), (gx1, ry, gz_peak)], tile)


def _build_main_guest_house(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Twin-courtyard 2-storey Guest House + rotunda + east portico + west covered breezeway."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=lambda u, v: (u, v))
    sample_pts = [
        (-210.0, -138.0), (-195.0, -112.0), (-179.0, -112.0), (-178.0, -138.0),
        (-178.0, -165.0), (-203.0, -165.0), (-210.0, -155.0), (-218.0, -138.5),
    ]
    zs = [terrain.sample(x, y) for x, y in sample_pts]
    z_bottom = min(zs) - 1.5
    # Seat ground floor on the high NW/central datum so terraced front garden steps up naturally to it
    z_floor = max(zs) + 0.25
    z_eave = z_floor + _WALL_H

    wall = _rgba(_WALL_CREAM)
    white = _rgba(_WHITE_TRIM)
    plinth = _rgba(_PLINTH_STONE)
    terrace = _rgba(_ROOF_TERRACE)
    rib = _rgba(_ROOF_RIB)
    tile = _rgba(_TILE_TERRACOTTA)
    chajja = _rgba(_TILE_CHAJJA)
    lawn = _rgba(_COURTYARD_LAWN)

    # 1. Central 2-storey flat-roofed spine (between the two open courtyards)
    core: Rect = (-204.8, -187.5, -145.8, -131.0)
    kit.box(core, z_bottom, z_floor, plinth, plinth)
    kit.box(core, z_floor, z_eave, wall, terrace)
    _parapet(kit, core, z_eave, terrace, white, rim_h=0.65, rim_w=0.38)
    # 4 N-S structural skylight/roof ribs visible on satellite + narrow west terracotta tile strip
    for rx in (-201.0, -197.5, -194.0, -190.5):
        kit.box((rx - 0.35, rx + 0.35, -145.0, -131.8), z_eave + 0.65, z_eave + 0.92, rib, white)
    kit.shade((-205.2, -203.2, -145.8, -131.0), "w", z_eave + 0.10, z_eave + 0.95, 0.65, tile)
    _wing_windows(kit, core, ("n", "s"), z_floor, 2, pitch=3.6)

    # 2. North Wing wrapping open North Courtyard (X in [-199.0, -187.5], Y in [-131.0, -119.5])
    n_north: Rect = (-204.4, -187.5, -119.5, -111.2)
    n_west: Rect = (-204.8, -199.0, -131.0, -119.5)
    nw_bay: Rect = (-210.5, -204.8, -133.5, -120.8)
    ne_pav: Rect = (-187.5, -178.6, -124.2, -111.3)
    for r in (n_north, n_west, nw_bay):
        kit.box(r, z_bottom, z_floor, plinth, plinth)
        kit.box(r, z_floor, z_eave, wall, terrace)
        _parapet(kit, r, z_eave, terrace, white, rim_h=0.55, rim_w=0.35)
    _wing_windows(kit, n_north, ("n", "s"), z_floor, 2, pitch=3.8)
    _wing_windows(kit, n_west, ("e", "w"), z_floor, 2, pitch=3.6)
    _wing_windows(kit, nw_bay, ("n", "w", "s"), z_floor, 2, pitch=3.8)
    kit.shade(n_north, "n", z_eave - 0.12, z_eave + 0.42, 0.72, chajja)
    kit.shade(nw_bay, "w", z_eave - 0.12, z_eave + 0.42, 0.72, chajja)
    _corner_pavilion(kit, ne_pav, ("e", "s", "n"), z_bottom, z_floor)

    # North Courtyard ground pad (open to sky — shade tree placed here by guest_house_garden.py)
    n_court_z = terrain.sample(-193.2, -125.0) + 0.25
    kit.box((-199.0, -187.5, -131.0, -119.5), z_bottom, n_court_z, plinth, lawn)

    # 3. South Wing wrapping open South Courtyard (X in [-199.0, -187.5], Y in [-157.8, -145.8])
    s_south: Rect = (-203.2, -187.5, -166.0, -157.8)
    s_west: Rect = (-204.8, -199.0, -157.8, -145.8)
    sw_bay: Rect = (-210.0, -204.8, -158.0, -144.8)
    se_pav: Rect = (-187.5, -177.5, -165.8, -152.6)
    for r in (s_south, s_west, sw_bay):
        kit.box(r, z_bottom, z_floor, plinth, plinth)
        kit.box(r, z_floor, z_eave, wall, terrace)
        _parapet(kit, r, z_eave, terrace, white, rim_h=0.55, rim_w=0.35)
    _wing_windows(kit, s_south, ("s", "n"), z_floor, 2, pitch=3.8)
    _wing_windows(kit, s_west, ("e", "w"), z_floor, 2, pitch=3.6)
    _wing_windows(kit, sw_bay, ("s", "w", "n"), z_floor, 2, pitch=3.8)
    kit.shade(s_south, "s", z_eave - 0.12, z_eave + 0.42, 0.72, chajja)
    kit.shade(sw_bay, "w", z_eave - 0.12, z_eave + 0.42, 0.72, chajja)
    _corner_pavilion(kit, se_pav, ("e", "s", "n"), z_bottom, z_floor)

    # South Courtyard open lawn pad (open to sky, matching satellite)
    s_court_z = terrain.sample(-193.2, -151.8) + 0.25
    kit.box((-199.0, -187.5, -157.8, -145.8), z_bottom, s_court_z, plinth, lawn)

    # 4. East Circular Rotunda + Conical Roof + Kalasha Finial + East Portico
    _build_rotunda_and_portico(kit, bm, col_layer, win_lit_bm, win_dark_bm, terrain, offset_xyz, z_bottom, z_floor)

    # 5. West Covered Breezeway connecting rear core to West Dining Annex (X in [-218.2, -204.8], Y in [-140.2, -136.6])
    bz_z0 = min(terrain.sample(-212.0, -138.4), z_floor - 0.4) - 1.2
    bz_floor = terrain.sample(-212.0, -138.4) + 0.28
    bz_roof = max(bz_floor + 3.4, z_floor + 3.3)
    # Raised walkway deck + roof slab + colonnade pillars
    kit.box((-218.2, -204.8, -140.2, -136.6), bz_z0, bz_floor, plinth, _rgba(_PORTE_PAVING))
    kit.box((-218.2, -204.8, -140.3, -136.5), bz_roof, bz_roof + 0.35, white, _rgba(_ROOF_TERRACE))
    _parapet(kit, (-218.2, -204.8, -140.3, -136.5), bz_roof + 0.35, _rgba(_ROOF_TERRACE), white, rim_h=0.28, rim_w=0.25)
    for bx in (-216.8, -213.6, -210.4, -207.2):
        for by in (-140.0, -136.8):
            add_box_vc(bm, col_layer, bx, by, bz_floor, bz_roof, 0.22, 0.22, white, white, offset_xyz=offset_xyz)
    # Low side parapet rail on breezeway
    kit.box((-218.0, -204.8, -140.1, -139.85), bz_floor, bz_floor + 0.85, white, white)
    kit.box((-218.0, -204.8, -136.95, -136.7), bz_floor, bz_floor + 0.85, white, white)

    return kit.world_pts


def _build_dining_east(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """East half of West Dining Annex (`overture/ad2c8b1e-452`): dark charcoal flat roof inside crisp white parapet."""
    center, ang, rect = _poly_frame(rings[0])
    ca, sa = math.cos(ang), math.sin(ang)
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz,
              to_xy=lambda u, v: (center[0] + u * ca - v * sa, center[1] + u * sa + v * ca))
    zs = [terrain.sample(x, y) for x, y in rings[0]]
    z_bottom, z_floor = min(zs) - 1.2, max(zs) + 0.25
    z_eave = z_floor + 4.2
    kit.box(rect, z_bottom, z_floor, _rgba(_PLINTH_STONE), _rgba(_PLINTH_STONE))
    kit.box(rect, z_floor, z_eave, _rgba(_WALL_CREAM), _rgba(_ROOF_CHARCOAL))
    _wing_windows(kit, rect, ("n", "s", "e"), z_floor, 1, step=4.2, pitch=3.2, width=1.4, margin=1.0)
    _parapet(kit, rect, z_eave, _rgba(_ROOF_CHARCOAL), _rgba(_WHITE_TRIM), rim_h=0.45, rim_w=0.38)
    return kit.world_pts


def _build_dining_west(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """West half of West Dining Annex (`overture/5f45283a-f87`): cream walls under pitched terracotta hipped roof."""
    center, ang, rect = _poly_frame(rings[0])
    ca, sa = math.cos(ang), math.sin(ang)
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz,
              to_xy=lambda u, v: (center[0] + u * ca - v * sa, center[1] + u * sa + v * ca))
    zs = [terrain.sample(x, y) for x, y in rings[0]]
    z_bottom, z_floor = min(zs) - 1.2, max(zs) + 0.25
    z_eave = z_floor + 4.0
    kit.box(rect, z_bottom, z_floor, _rgba(_PLINTH_STONE), _rgba(_PLINTH_STONE))
    kit.box(rect, z_floor, z_eave, _rgba(_WALL_CREAM), _rgba(_WHITE_TRIM))
    _wing_windows(kit, rect, ("n", "s", "w"), z_floor, 1, step=4.0, pitch=3.2, width=1.4, margin=1.0)
    kit.hip_roof(rect, z_eave, 2.1, _rgba(_TILE_TERRACOTTA), overhang=0.65)
    return kit.world_pts


def _build_guest_house_annexe(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """3-storey U-shaped Guest House Annexe (`overture/db73729f-7f9`) with open courtyard, curved east wing & porte-cochere."""
    # Exact frame anchored to the south wall of the Overture footprint (+5.33 deg)
    origin = (-221.34, -94.37)
    ang = math.atan2(-92.06 + 94.37, -196.58 + 221.34)
    ca, sa = math.cos(ang), math.sin(ang)
    to_xy = lambda u, v: (origin[0] + u * ca - v * sa, origin[1] + u * sa + v * ca)

    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=to_xy)
    zs = [terrain.sample(*to_xy(u, v)) for u in (0.0, 14.0, 26.0) for v in (0.0, 12.0, 24.0)]
    z_bottom, z_floor = min(zs) - 1.5, max(zs) + 0.25
    step = 3.4
    z_eave = z_floor + 3 * step

    wall = _rgba(_WALL_CREAM)
    white = _rgba(_WHITE_TRIM)
    plinth = _rgba(_PLINTH_STONE)
    terrace = _rgba(_ROOF_TERRACE)
    chajja = _rgba(_TILE_CHAJJA)
    court_floor = _rgba(_PORTE_PAVING)
    dark = _rgba(_SHADOW_RECESS)

    # Courtyard ring bars in local (u, v): open courtyard at u in [7.2, 18.0], v in [8.5, 17.0]
    south_bar: Rect = (0.0, 25.0, 0.0, 8.5)
    west_bar: Rect = (0.0, 7.2, 8.5, 24.0)
    north_bar: Rect = (7.2, 24.5, 17.0, 24.0)
    east_bar: Rect = (18.0, 25.2, 8.5, 17.0)
    east_wing: Rect = (25.2, 29.4, 9.8, 21.4)  # main east wing leading to curved bay

    for r in (south_bar, west_bar, north_bar, east_bar, east_wing):
        kit.box(r, z_bottom, z_floor, plinth, plinth)
        kit.box(r, z_floor, z_eave, wall, terrace)
        _parapet(kit, r, z_eave, terrace, white, rim_h=0.52, rim_w=0.34)

    # Rounded semi-circular east bay matching satellite (center at u=29.2, v=15.6, radius=5.6)
    eb_x, eb_y = to_xy(28.0, 15.6)
    add_cylinder_vc(bm, col_layer, eb_x, eb_y, z_bottom, z_floor, 5.2, 5.2, 12, plinth, offset_xyz=offset_xyz)
    add_cylinder_vc(bm, col_layer, eb_x, eb_y, z_floor, z_eave + 0.52, 5.0, 5.0, 12, wall, terrace, offset_xyz=offset_xyz)
    for lv in range(3):
        za = z_floor + lv * step
        add_cylinder_vc(bm, col_layer, eb_x, eb_y, za + step - 0.28, za + step, 5.08, 5.08, 12, white, offset_xyz=offset_xyz)
        add_cylinder_vc(bm, col_layer, eb_x, eb_y, za + step - 0.90, za + step - 0.34, 5.55, 5.02, 12, chajja, offset_xyz=offset_xyz)

    # Open internal courtyard floor (not capped!)
    kit.box((7.2, 18.0, 8.5, 17.0), z_bottom, z_floor - 0.15, plinth, court_floor)

    # Horizontal moulded floor stringcourses & terracotta window chajjas (3 floors, matching EasyTourz sphere)
    facade_sides: list[tuple[Rect, tuple[str, ...]]] = [
        (south_bar, ("s", "e", "w")),
        (west_bar, ("w",)),
        (north_bar, ("n", "w")),
        (east_wing, ("n", "s")),
    ]
    for r, sides in facade_sides:
        _wing_windows(kit, r, sides, z_floor, 3, step=step, pitch=3.4, width=1.35, margin=1.2)
        for s in sides:
            length = (r[1] - r[0]) if s in ("s", "n") else (r[3] - r[2])
            for lv in range(3):
                za = z_floor + lv * step
                # Floor slab band + continuous ground-floor / individual window chajja accent
                kit.panel(r, s, 0.0, length, za + step - 0.28, za + step, white, proud=0.04)
                kit.shade(r, s, za + step - 0.92, za + step - 0.35, 0.55, chajja)

    # 3 small rooftop skylight/vent housings on South bar (visible on satellite)
    for su in (6.0, 12.5, 19.0):
        kit.box((su - 0.85, su + 0.85, 3.3, 5.0), z_eave + 0.5, z_eave + 1.05, white, dark)

    # East 1-storey flat-roofed entrance porte-cochere (`overture/3267b8e2-dbd` zone, u in [32.4, 38.2], v in [12.4, 19.2])
    porch: Rect = (32.4, 38.2, 12.4, 19.2)
    porch_z0 = terrain.sample(*to_xy(35.3, 15.8)) + 0.24
    porch_top = z_floor + 3.6
    kit.box(porch, porch_z0 - 0.6, porch_z0 + 0.02, plinth, _rgba(_PORTE_PAVING))
    kit.box(porch, porch_top, porch_top + 0.42, white, terrace)
    _parapet(kit, porch, porch_top + 0.42, terrace, white, rim_h=0.35, rim_w=0.30)
    # Paired white square columns on terracotta plinths (matching EasyTourz Annexe sphere)
    for pu in (32.9, 37.7):
        for pv in (12.9, 18.7):
            kit.box((pu - 0.28, pu + 0.28, pv - 0.28, pv + 0.28), porch_z0, porch_z0 + 0.55, _rgba(_TILE_TERRACOTTA), white)
            kit.box((pu - 0.22, pu + 0.22, pv - 0.22, pv + 0.22), porch_z0 + 0.55, porch_top, white, white)

    return kit.world_pts


def build(
    fid: str,
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    if fid == HERO_GUEST_HOUSE_ID:
        return _build_main_guest_house(bm, col_layer, win_lit_bm, win_dark_bm, terrain, offset_xyz)
    if fid == GUEST_HOUSE_DINING_EAST_ID:
        return _build_dining_east(bm, col_layer, win_lit_bm, win_dark_bm, rings, terrain, offset_xyz)
    if fid == GUEST_HOUSE_DINING_WEST_ID:
        return _build_dining_west(bm, col_layer, win_lit_bm, win_dark_bm, rings, terrain, offset_xyz)
    if fid == GUEST_HOUSE_ANNEXE_ID:
        return _build_guest_house_annexe(bm, col_layer, win_lit_bm, win_dark_bm, rings, terrain, offset_xyz)
    raise ValueError(f"Unsupported guest_house_hero id: {fid}")
