"""Gargi Bhavanam and the staff housing round Link Road / Guest House Road, traced from Google satellite.

What the imagery shows (and the plain OSM extrusions missed):
- Gargi Bhavanam (`way/380702791`) is not a hollow square: it is two halves of long east-west blocks
  either side of a lower north-south corridor, with tree-filled courts between the rows. Blocks are
  pale-walled with weathered brown roofs, dark light-well strips down their middles and a saw-tooth of
  balcony/stair bays along the court sides. Row positions are measured from the roof image and anchored
  to the OSM outline (frame below), so the outer walls stay where the rest of the map expects them.
- The residences (Business School Dean's Residence, Director - ICT Residence, A1 Staff Quarters and the
  bungalows near them) are one- and two-storey houses with grey or green pitched metal roofs.
- `way/380702792` beside the basketball court is a single tall hall under a tan metal gable roof.
- The cross-shaped house on Link Road has grey hipped roofs; the Ambulance Yard shed and the small
  Guest House annex have terracotta roofs; the Ashram office has a grey metal gable roof.
- Flat-roofed blocks keep the generic extrusion but get their real roof colour and floor count, and the
  Guest House gets the conical terracotta roof over its round east pavilion.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .facade_kit import Kit, Rect, bay_centres, color
from .geom_helpers import srgb_hex_to_linear_rgba

HERO_GARGI_ID = "way/380702791"
HERO_GUEST_HOUSE_ID = "way/380829427"

# Gargi frame: origin at the OSM south-west corner, u along the south wall (east), v north
_GARGI_ORIGIN = (-133.8, -13.8)
_GARGI_ROT = math.atan2(-9.1 + 13.8, -37.4 + 133.8)
GARGI_FLOORS = 5
GARGI_STEP_M = 3.3
GARGI_DEPTH_V = 94.0
# (v0, v1, light-well centre or None) per half, west half u 1.5..47.5, east half u 52..96
GARGI_WEST: tuple[tuple[float, float, float | None], ...] = (
    (75.0, 94.0, 84.5), (50.5, 67.5, 59.5), (24.5, 44.0, 34.0), (0.0, 18.0, 9.0),
)
GARGI_EAST: tuple[tuple[float, float, float | None], ...] = (
    (74.0, 94.0, 84.0), (62.0, 70.0, None), (38.0, 60.0, 49.0), (26.0, 31.5, None), (0.0, 17.5, 9.5),
)
GARGI_HALVES = ((1.5, 47.5, GARGI_WEST), (52.0, 96.0, GARGI_EAST))
GARGI_SPINE: Rect = (47.5, 52.0, 0.0, GARGI_DEPTH_V)
GARGI_BAY_PITCH_M = 6.0
GARGI_BAY_DEPTH_M = 1.4

# Roof colours below were re-checked against Google Earth imagery of the area (Dec 2026, relative to the pale
# new-hostel roof next to Gargi): the green roofs are faded sage sheet, the grey ones blue-grey metal sheet.
# Hexes go through srgb_hex_to_linear_rgba into byte colour layers, so they display as their linear values.
# Pitched-roof houses: fid -> (floors, wall height m, roof colour hex)
PITCHED: dict[str, tuple[int, float, str]] = {
    "way/380702796": (2, 6.4, "#ABBDAF"),   # Business School Dean's Residence (faded green sheet roof)
    "way/380702797": (2, 6.4, "#B0C0B5"),   # faded green sheet roof
    "way/380702800": (2, 6.4, "#C0C7D1"),   # Director - ICT Residence (blue-grey metal sheet)
    "way/380702801": (2, 6.4, "#BCC3CF"),   # A1 Staff Quarters
    "way/380702805": (2, 6.4, "#C5CAD3"),
    "way/380702806": (2, 6.4, "#C2C8D1"),
    "overture/3ce226d1-484": (2, 6.0, "#9A9C9C"),
    "overture/92ed51bd-ee0": (1, 3.6, "#B85A3E"),   # Ambulance Yard shed
    "overture/5f45283a-f87": (1, 3.4, "#B5583C"),   # Guest House annex
}
ASHRAM_OFFICE_ID = "way/546394566"
ASHRAM_ANNEX_ID = "way/546394567"
LINK_QUARTERS_IDS = ("way/380702798", "way/380702799")
# Tall hall with a tan metal gable roof
HALL_ID = "way/380702792"
HALL_WALL_M, HALL_RISE_M, HALL_ROOF_HEX = 8.0, 2.4, "#CDAE90"
# Flat-roofed blocks: fid -> (floors, height m, roof colour hex)
FLAT: dict[str, tuple[int, float, str]] = {
    "way/380702802": (3, 10.2, "#AFA9A9"),   # weathered grey concrete terrace (imagery), not brown
    "way/380702803": (3, 10.2, "#ABA4A4"),
    "overture/db73729f-7f9": (2, 7.0, "#C8C1B5"),
    HERO_GUEST_HOUSE_ID: (2, 7.4, "#C2B8AA"),
    "overture/ad2c8b1e-452": (1, 3.4, "#CFC8BC"),
    "overture/5d5587c9-1c1": (1, 3.6, "#D3CCC0"),
}
# Generic flat-roofed bungalows south-west of the Guest House (Guest House Rd): light weathered concrete
# terraces in the imagery (one blue-grey sheet roof), not the default dark slate.
SW_BUNGALOW_ROOFS: dict[str, str] = {
    "way/546394572": "#CECAC8",
    "way/546394573": "#B9B2B2",
    "way/546394574": "#BDB6B6",
    "way/546394575": "#BEC2CC",
    "way/546394576": "#BCB6B7",
    "way/546394578": "#CDC8C5",
    "overture/4f8592e4-d5e": "#BBB3AE",
}
GUEST_HOUSE_DOME = ((-183.6, -138.2), 6.6, 3.2)  # centre, radius, rise: circle fitted to the OSM round bay
GUEST_HOUSE_BAY_WEST_X = -187.7  # the bay is a circle cut by the building's front wall here


def calibration(fid: str) -> tuple[int, float] | None:
    """(floors, height m) for buildings this module styles."""
    if fid in PITCHED:
        floors, wall, _ = PITCHED[fid]
        return floors, wall
    if fid == ASHRAM_OFFICE_ID:
        return 4, 13.6
    if fid == ASHRAM_ANNEX_ID or fid in LINK_QUARTERS_IDS:
        return 2, 6.6
    if fid == HALL_ID:
        return 1, HALL_WALL_M
    if fid in FLAT:
        floors, height, _ = FLAT[fid]
        return floors, height
    if fid == HERO_GARGI_ID:
        return GARGI_FLOORS, GARGI_FLOORS * GARGI_STEP_M
    return None


def get_roof_hex(fid: str) -> str | None:
    if fid in FLAT:
        return FLAT[fid][2]
    return SW_BUNGALOW_ROOFS.get(fid)


def builds(fid: str) -> bool:
    return (
        fid == HERO_GARGI_ID
        or fid in PITCHED
        or fid == HALL_ID
        or fid == ASHRAM_OFFICE_ID
        or fid == ASHRAM_ANNEX_ID
        or fid in LINK_QUARTERS_IDS
    )


def _gargi_xy(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(_GARGI_ROT), math.sin(_GARGI_ROT)
    return (_GARGI_ORIGIN[0] + u * ca - v * sa, _GARGI_ORIGIN[1] + u * sa + v * ca)


def normalize_gargi_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[_gargi_xy(u, v) for u, v in ((1.5, 0.0), (96.0, 0.0), (96.0, GARGI_DEPTH_V), (1.5, GARGI_DEPTH_V))]]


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
    """Build one styled building. Returns world vertices."""
    if fid == HERO_GARGI_ID:
        return _build_gargi(bm, col_layer, win_lit_bm, win_dark_bm, terrain, offset_xyz)
    if fid in (ASHRAM_OFFICE_ID, ASHRAM_ANNEX_ID, *LINK_QUARTERS_IDS):
        frame = _east_north_frame(rings[0])
        kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=frame.to_xy)
        zs = [terrain.sample(x, y) for x, y in rings[0]]
        z_bottom, z_floor = min(zs) - 1.0, max(zs) + 0.2
        rect = frame.bbox(rings[0])
        if fid == ASHRAM_OFFICE_ID:
            _build_ashram_office(kit, rect, z_bottom, z_floor)
        elif fid == ASHRAM_ANNEX_ID:
            _build_ashram_annex(kit, rect, z_bottom, z_floor)
        else:
            _build_link_rd_quarters(kit, rect, z_bottom, z_floor, has_east_porch=(fid == "way/380702799"))
        return kit.world_pts
    frame = _ring_frame(rings[0])
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=frame.to_xy)
    zs = [terrain.sample(x, y) for x, y in rings[0]]
    z_bottom, z_floor = min(zs) - 1.0, max(zs) + 0.2
    if fid == HALL_ID:
        _hall(kit, frame.bbox(rings[0]), z_bottom, z_floor)
    else:
        floors, wall, roof_hex = PITCHED[fid]
        for rect in _orthogonal_rects(frame, rings[0]):
            _house(kit, rect, z_bottom, z_floor, floors, wall, srgb_hex_to_linear_rgba(roof_hex))
    return kit.world_pts


def append_details(fid: str, bm: bmesh.types.BMesh, col_layer: Any, terrain: Any,
                   offset_xyz: tuple[float, float, float], z_top: float) -> None:
    """Extra roof pieces on generically extruded buildings (Guest House pavilion cone)."""
    if fid != HERO_GUEST_HOUSE_ID:
        return
    (cx, cy), radius, rise = GUEST_HOUSE_DOME
    kit = Kit(bm, col_layer, None, None, offset_xyz, to_xy=lambda u, v: (cx + u, cy + v))
    tile = color("asb_porch_tile")
    sides = 12
    cut = GUEST_HOUSE_BAY_WEST_X - cx  # keep the roof over the bay, not the courtyard beside it
    ring = [(max(cut, radius * math.cos(2 * math.pi * i / sides)), radius * math.sin(2 * math.pi * i / sides))
            for i in range(sides)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        kit.tri([(*a, z_top), (*b, z_top), (0.0, 0.0, z_top + rise)], tile)


# -- Gargi ---------------------------------------------------------------------

def _build_gargi(bm, col_layer, win_lit_bm, win_dark_bm, terrain, offset_xyz) -> list[tuple[float, float, float]]:
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=_gargi_xy)
    zs = [terrain.sample(*_gargi_xy(u, v)) for u in (1.5, 48.0, 96.0) for v in (0.0, 47.0, GARGI_DEPTH_V)]
    z_bottom, z_floor = min(zs) - 1.5, max(zs) + 0.2
    z_roof = z_floor + GARGI_FLOORS * GARGI_STEP_M
    # Grey-taupe weathered concrete roofs with dark light-well slots (imagery), not chocolate brown
    wall, roof, well = color("stucco_cream"), srgb_hex_to_linear_rgba("#AAA7A4"), srgb_hex_to_linear_rgba("#5A5450")
    for u0, u1, blocks in GARGI_HALVES:
        for v0, v1, light_well in blocks:
            rect = (u0, u1, v0, v1)
            _block(kit, rect, z_bottom, z_floor, z_roof, wall, roof)
            if light_well is not None:
                kit.flat((u0 + 1.5, u1 - 1.5, light_well - 1.8, light_well + 1.8), z_roof + 0.83, well)
    z_spine = z_floor + 3 * GARGI_STEP_M
    kit.box(GARGI_SPINE, z_bottom, z_spine, wall, color("ab4_concrete"))
    kit.window_row(GARGI_SPINE, "e", z_floor + 1.0, z_floor + 2.4, 5.0, 1.4)
    kit.window_row(GARGI_SPINE, "w", z_floor + 1.0, z_floor + 2.4, 5.0, 1.4)
    return kit.world_pts


def _block(kit: Kit, rect: Rect, z_bottom: float, z_floor: float, z_roof: float, wall, roof) -> None:
    """Five-storey block: walls with window bays, parapet band, saw-tooth balcony bays on the long sides."""
    u0, u1, v0, v1 = rect
    z_top = z_roof + 0.8
    kit.box(rect, z_bottom, z_top, wall, roof)
    for side in ("e", "w"):
        kit.panel(rect, side, 0.0, v1 - v0, z_top - 0.3, z_top, color("sandstone_plinth"), proud=0.03)
    for side in ("s", "n"):
        length = u1 - u0
        kit.panel(rect, side, 0.0, length, z_top - 0.3, z_top, color("sandstone_plinth"), proud=0.03)
        for d in bay_centres(length, GARGI_BAY_PITCH_M, 2.2, 1.6):
            ua = u0 + d - 1.1 if side == "s" else u1 - d - 1.1
            bay = (ua, ua + 2.2, v0 - GARGI_BAY_DEPTH_M, v0) if side == "s" else (ua, ua + 2.2, v1, v1 + GARGI_BAY_DEPTH_M)
            kit.box(bay, z_floor, z_top - 0.2, color("stucco_white"), color("sandstone_plinth"))
        for d in bay_centres(length, GARGI_BAY_PITCH_M, 2.2, 1.6 + GARGI_BAY_PITCH_M / 2.0):
            for level in range(GARGI_FLOORS):
                za = z_floor + level * GARGI_STEP_M
                kit.window(rect, side, d - 0.8, d + 0.8, za + 0.9, za + 2.3)


# -- houses and hall -------------------------------------------------------------

class _Frame:
    def __init__(self, origin: tuple[float, float], angle: float) -> None:
        self.origin, self.ca, self.sa = origin, math.cos(angle), math.sin(angle)

    def to_xy(self, u: float, v: float) -> tuple[float, float]:
        return (self.origin[0] + u * self.ca - v * self.sa, self.origin[1] + u * self.sa + v * self.ca)

    def to_uv(self, x: float, y: float) -> tuple[float, float]:
        dx, dy = x - self.origin[0], y - self.origin[1]
        return (dx * self.ca + dy * self.sa, -dx * self.sa + dy * self.ca)

    def bbox(self, ring: list[tuple[float, float]]) -> Rect:
        uv = [self.to_uv(*p) for p in ring]
        return (min(p[0] for p in uv), max(p[0] for p in uv), min(p[1] for p in uv), max(p[1] for p in uv))


def _ring_frame(ring: list[tuple[float, float]]) -> _Frame:
    """Frame aligned with the ring's longest edge."""
    a, b = max(zip(ring, ring[1:] + ring[:1]), key=lambda e: math.dist(*e))
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    return _Frame(ring[0], angle)


def _inside(u: float, v: float, poly: list[tuple[float, float]]) -> bool:
    odd = False
    for (au, av), (bu, bv) in zip(poly, poly[1:] + poly[:1]):
        if (av > v) != (bv > v) and u < au + (v - av) * (bu - au) / (bv - av):
            odd = not odd
    return odd


def _snap(values: list[float], tol: float = 0.8) -> list[float]:
    out: list[float] = []
    for value in sorted(values):
        if not out or value - out[-1] > tol:
            out.append(value)
    return out


def _orthogonal_rects(frame: _Frame, ring: list[tuple[float, float]]) -> list[Rect]:
    """Split a near-orthogonal outline into rectangles (grid cells merged into rows, rows merged down)."""
    uv = [frame.to_uv(*p) for p in ring]
    us, vs = _snap([p[0] for p in uv]), _snap([p[1] for p in uv])
    rows: list[list[tuple[float, float]]] = []
    for va, vb in zip(vs, vs[1:]):
        runs: list[tuple[float, float]] = []
        for ua, ub in zip(us, us[1:]):
            if _inside((ua + ub) / 2.0, (va + vb) / 2.0, uv):
                if runs and abs(runs[-1][1] - ua) < 1e-6:
                    runs[-1] = (runs[-1][0], ub)
                else:
                    runs.append((ua, ub))
        rows.append(runs)
    rects: list[Rect] = []
    for i, runs in enumerate(rows):
        for ua, ub in runs:
            rects.append((ua, ub, vs[i], vs[i + 1]))
    merged: list[Rect] = []
    for r in sorted(rects, key=lambda r: (r[0], r[1], r[2])):
        if merged and abs(merged[-1][0] - r[0]) < 1e-6 and abs(merged[-1][1] - r[1]) < 1e-6 and abs(merged[-1][3] - r[2]) < 1e-6:
            merged[-1] = (r[0], r[1], merged[-1][2], r[3])
        else:
            merged.append(r)
    return merged or [frame.bbox(ring)]


def _house(kit: Kit, rect: Rect, z_bottom: float, z_floor: float, floors: int, wall_m: float, roof) -> None:
    z_eave = z_floor + wall_m
    kit.box(rect, z_bottom, z_eave, color("stucco_cream"), color("stucco_cream"))
    step = wall_m / floors
    for side in ("s", "e", "n", "w"):
        for level in range(floors):
            za = z_floor + level * step
            kit.window_row(rect, side, za + 0.9, za + min(2.3, step - 0.5), 3.6, 1.2, margin=0.8)
    u0, u1, v0, v1 = rect
    rise = min(2.6, 0.32 * min(u1 - u0, v1 - v0))
    kit.hip_roof(rect, z_eave, rise, roof, overhang=0.6)


def _hall(kit: Kit, rect: Rect, z_bottom: float, z_floor: float) -> None:
    """Tall hall under a shallow tan metal gable running along its long axis."""
    u0, u1, v0, v1 = rect
    z_eave = z_floor + HALL_WALL_M
    kit.box(rect, z_bottom, z_eave, color("stucco_cream"))
    for side in ("s", "n", "e", "w"):
        kit.window_row(rect, side, z_floor + 4.5, z_floor + 6.8, 4.5, 2.0, margin=1.5)
    roof, over = srgb_hex_to_linear_rgba(HALL_ROOF_HEX), 0.7
    a0, a1, b0, b1 = u0 - over, u1 + over, v0 - over, v1 + over
    if (u1 - u0) >= (v1 - v0):  # ridge along u
        vm = (v0 + v1) / 2.0
        kit.quad([(a0, b0, z_eave), (a1, b0, z_eave), (a1, vm, z_eave + HALL_RISE_M), (a0, vm, z_eave + HALL_RISE_M)], roof)
        kit.quad([(a1, b1, z_eave), (a0, b1, z_eave), (a0, vm, z_eave + HALL_RISE_M), (a1, vm, z_eave + HALL_RISE_M)], roof)
        for u, flip in ((u0, False), (u1, True)):
            tri = [(u, v0, z_eave), (u, v1, z_eave), (u, vm, z_eave + HALL_RISE_M)]
            kit.tri(tri if flip else tri[::-1], color("stucco_cream"))
    else:  # ridge along v
        um = (u0 + u1) / 2.0
        kit.quad([(a1, b0, z_eave), (a1, b1, z_eave), (um, b1, z_eave + HALL_RISE_M), (um, b0, z_eave + HALL_RISE_M)], roof)
        kit.quad([(a0, b1, z_eave), (a0, b0, z_eave), (um, b0, z_eave + HALL_RISE_M), (um, b1, z_eave + HALL_RISE_M)], roof)
        for v, flip in ((v0, False), (v1, True)):
            tri = [(u0, v, z_eave), (u1, v, z_eave), (um, v, z_eave + HALL_RISE_M)]
            kit.tri(tri[::-1] if flip else tri, color("stucco_cream"))


def _east_north_frame(ring: list[tuple[float, float]]) -> _Frame:
    """Frame aligned to the ring's longest edge, normalised so +u ~ East and +v ~ North."""
    a, b = max(zip(ring, ring[1:] + ring[:1]), key=lambda e: math.dist(*e))
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    while angle > math.pi / 4.0:
        angle -= math.pi / 2.0
    while angle <= -math.pi / 4.0:
        angle += math.pi / 2.0
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    return _Frame((cx, cy), angle)


def _parapet_terrace(kit: Kit, rect: Rect, z_roof: float, deck_rgba: Any, coping_rgba: Any, rim_h: float = 0.40) -> None:
    """Flat concrete terrace roof inside a thin raised parapet rim (low-poly)."""
    u0, u1, v0, v1 = rect
    w = 0.30
    kit.box(rect, z_roof, z_roof + rim_h, color("stucco_white"), coping_rgba)
    kit.flat((u0 + w, u1 - w, v0 + w, v1 - w), z_roof + rim_h + 0.02, deck_rgba)


def _build_ashram_office(kit: Kit, rect: Rect, z_bottom: float, z_floor: float) -> None:
    """4-storey Ashram Office: south open-corridor bay openings, east silver metal roof, west terrace & stairhead."""
    u0, u1, v0, v1 = rect
    step = 3.4
    z_roof = z_floor + 4 * step
    wall = color("stucco_cream")
    corridor_dark = srgb_hex_to_linear_rgba("#27303A")
    slab_band = srgb_hex_to_linear_rgba("#EAE5DC")
    metal_roof = srgb_hex_to_linear_rgba("#CDCCD6")  # pale grey metal sheet (imagery)
    terrace = srgb_hex_to_linear_rgba("#B7B5AE")
    stair_tile = srgb_hex_to_linear_rgba("#B56145")

    kit.box(rect, z_bottom, z_roof, wall, terrace)
    # 4 south open-corridor balcony tiers broken into 5 distinct bays by cream structural columns
    span = u1 - u0
    n_bays = 5
    col_w = 0.65
    bay_span = (span - 2.0 - (n_bays - 1) * col_w) / n_bays
    for level in range(4):
        za = z_floor + level * step
        kit.panel(rect, "s", 1.0, span - 1.0, za + 0.05, za + 1.05, slab_band, proud=0.05)
        for bi in range(n_bays):
            d0 = 1.0 + bi * (bay_span + col_w)
            kit.panel(rect, "s", d0, d0 + bay_span, za + 1.08, za + 2.75, corridor_dark, proud=0.04)
    for side in ("n", "e", "w"):
        for level in range(4):
            za = z_floor + level * step
            kit.window_row(rect, side, za + 0.9, za + 2.3, 4.4, 1.3, margin=1.5)

    u_split = u0 + 0.27 * (u1 - u0)
    # West ~27% open concrete terrace + NW terracotta-capped stairhead cabin
    _parapet_terrace(kit, (u0, u_split, v0, v1), z_roof, terrace, slab_band, rim_h=0.45)
    kit.box((u0 + 0.8, u_split - 0.8, v1 - 4.0, v1 - 0.6), z_roof, z_roof + 2.1, wall, stair_tile)

    # East ~73% silver-grey shallow gable metal roof with slight eave overhang
    ov = 0.4
    vm = 0.5 * (v0 + v1)
    z_eave, z_peak = z_roof + 0.15, z_roof + 1.15
    kit.quad([(u_split, v0 - ov, z_eave), (u1 + ov, v0 - ov, z_eave), (u1 + ov, vm, z_peak), (u_split, vm, z_peak)], metal_roof)
    kit.quad([(u1 + ov, v1 + ov, z_eave), (u_split, v1 + ov, z_eave), (u_split, vm, z_peak), (u1 + ov, vm, z_peak)], metal_roof)
    for u, flip in ((u_split, False), (u1, True)):
        tri = [(u, v0, z_eave), (u, v1, z_eave), (u, vm, z_peak)]
        kit.tri(tri if flip else tri[::-1], wall)


def _build_ashram_annex(kit: Kit, rect: Rect, z_bottom: float, z_floor: float) -> None:
    """2-storey pale-cream/blue-grey Ashram Office Annex with flat terrace & west scooter canopy."""
    u0, u1, v0, v1 = rect
    wall = srgb_hex_to_linear_rgba("#DFE4E8")
    terrace = srgb_hex_to_linear_rgba("#C8C1B5")
    coping = srgb_hex_to_linear_rgba("#ECE8E0")
    canopy = srgb_hex_to_linear_rgba("#9AA4AE")
    post = srgb_hex_to_linear_rgba("#555C63")
    z_roof = z_floor + 6.6

    kit.box(rect, z_bottom, z_roof, wall, terrace)
    for side in ("s", "e", "n", "w"):
        for level in range(2):
            za = z_floor + level * 3.3
            kit.window_row(rect, side, za + 0.9, za + 2.2, 3.8, 1.3, margin=1.0)
    _parapet_terrace(kit, rect, z_roof, terrace, coping, rim_h=0.38)
    # West pipe-frame two-wheeler parking canopy facing Amrita Ashram Rd
    cu0, cu1, cv0, cv1 = u0 - 3.6, u0, v0 + 0.4, v1 - 0.4
    kit.quad([(cu0, cv0, z_floor + 2.45), (cu1, cv0, z_floor + 2.65), (cu1, cv1, z_floor + 2.65), (cu0, cv1, z_floor + 2.45)], canopy)
    kit.quad([(cu1, cv0, z_floor + 2.60), (cu0, cv0, z_floor + 2.40), (cu0, cv1, z_floor + 2.40), (cu1, cv1, z_floor + 2.60)], post)
    for py in (cv0 + 0.2, cv1 - 0.2):
        kit.box((cu0 + 0.1, cu0 + 0.22, py - 0.06, py + 0.06), z_floor - 0.4, z_floor + 2.45, post, post)


def _build_link_rd_quarters(kit: Kit, rect: Rect, z_bottom: float, z_floor: float, has_east_porch: bool = False) -> None:
    """2-storey stepped flat-roofed Staff Quarters east of Link Rd (parapets, west portico, stairhead)."""
    u0, u1, v0, v1 = rect
    wall = srgb_hex_to_linear_rgba("#E4E6E6")
    terrace = srgb_hex_to_linear_rgba("#BDB8AE")
    coping = srgb_hex_to_linear_rgba("#EAE6DE")
    alcove = srgb_hex_to_linear_rgba("#303841")
    z_roof = z_floor + 6.6

    # Main 2-storey block + slightly inset stepped corner terraces & projecting west portico facing Link Rd
    core = (u0 + 1.2, u1 - 0.6, v0 + 0.8, v1 - 0.8)
    kit.box(core, z_bottom, z_roof, wall, terrace)
    _parapet_terrace(kit, core, z_roof, terrace, coping, rim_h=0.42)
    # Projecting west entrance portico bay facing Link Rd
    vm = 0.5 * (v0 + v1)
    portico = (u0 - 0.4, u0 + 1.2, vm - 2.6, vm + 2.6)
    kit.box(portico, z_bottom, z_floor + 3.4, wall, terrace)
    _parapet_terrace(kit, portico, z_floor + 3.4, terrace, coping, rim_h=0.30)
    # Recessed balcony alcove on west upper level + windows around core
    kit.panel(core, "w", 3.2, (core[3] - core[2]) - 3.2, z_floor + 3.8, z_floor + 5.9, alcove, proud=0.04)
    for side in ("s", "e", "n"):
        for level in range(2):
            za = z_floor + level * 3.3
            kit.window_row(core, side, za + 0.9, za + 2.2, 3.6, 1.2, margin=1.0)
    # Rooftop stairhead/tank cabin
    um = 0.5 * (core[0] + core[1])
    kit.box((um - 1.6, um + 1.6, vm - 1.4, vm + 1.4), z_roof, z_roof + 1.8, wall, terrace)
    if has_east_porch:
        porch_green = srgb_hex_to_linear_rgba("#8AA58E")
        ep = (core[1], core[1] + 2.0, vm - 1.8, vm + 1.8)
        kit.box(ep, z_bottom, z_floor + 2.9, wall, porch_green)


def gargi_tree_spots() -> list[tuple[float, float, int, tuple[float, float], int]]:
    """Trees filling the courts between Gargi's blocks (satellite: dense canopy), world XY."""
    spots: list[tuple[float, float, int, tuple[float, float], int]] = []
    for u0, u1, blocks in GARGI_HALVES:
        edges = sorted(blocks)
        for (_, top, _), (bottom, _, _) in zip(edges, edges[1:]):
            gap = bottom - top
            if gap < 5.0:
                continue
            v = (top + bottom) / 2.0
            n = 0
            u = u0 + 3.5
            while u < u1 - 3.0:
                spots.append((*_gargi_xy(u + (1.2 if n % 2 else -1.2), v), 1, (0.62, 0.8), 4))
                u += 6.5
                n += 1
    return spots
