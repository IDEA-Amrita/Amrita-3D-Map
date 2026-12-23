"""Amrita School of Business (ASB): a four-storey white block round an open, tree-filled courtyard.

Plan from the Google z20 satellite, walls from the owner's photos (Drive "MBA IT pandal", 21 Dec 2026) and the
older refs/asb_*.  A stair tower stands at the south-west corner and another at the north-east one, each parted from
its neighbours by a narrow slot; the south-west slot holds the air-conditioner rack.  The south wall east of it has
ten windows per floor in bays of 2 + 2 + 2 + 4 between salmon pilasters, brick quoins on the outer corners, wavy
salmon sunshades that lift over every window, and the red sign across the first bay.  The entrance is a dark glass
wall under a flat slab that joins the hip-roofed porch over the drive.
Local frame: `campus_frame.south_to_xy` (u east, v north).
"""

from __future__ import annotations

import json
import math
from typing import Any

import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from campus_frame import south_to_xy
from gate_signage import LETTERING_PATH, _shapes

from .facade_kit import Kit, Rect, along_segment, bay_centres, color
from .geom_helpers import (
    add_cylinder_vc,
)

FLOORS = 4
FLOOR_STEP_M = 3.6
PARAPET_M = 1.0
FOUNDATION_M = 1.2

OUTER: Rect = (-66.8, -22.8, -24.5, 29.5)
COURT: Rect = (-57.1, -36.5, -9.0, 20.4)
# Stair towers and the slots beside them (satellite; the south-west one is in the photos)
SW_TOWER_U, SIGN_WALL_U, SW_TOWER_V = -57.6, -54.6, -17.9
NE_TOWER_U, NORTH_WALL_U, NE_TOWER_V = -32.4, -35.4, 22.8
NOTCH_M = 1.8          # gap between a tower and the wing behind it
EAST_WALL_U = -24.0    # the east wing sits a little back from the south-east corner block
EAST_CORNER_V = -11.8
# Porch: tiled hip roof (satellite 9.2 x 8.8 m) and the flat slab that joins it to the wall
PORCH: Rect = (-32.9, -23.7, -34.3, -25.6)
CANOPY: Rect = (-33.2, -24.9, -27.4, -24.5)
PORCH_EAVE_M = 4.1
PORCH_RISE_M = 2.9
GLASS_WALL_U: tuple[float, float] = (-32.3, -26.2)
WINDOW_PITCH_M = 3.2
# (width, sill, head) above the floor
WINDOW: tuple[float, float, float] = (1.84, 1.0, 2.25)
TOWER_WINDOW: tuple[float, float, float] = (2.1, 1.2, 2.25)
PLINTH_M = -0.28  # the terracotta base stops just under the floor
END_BAND_M = 0.5
SOLAR: tuple[tuple[Rect, float], ...] = (  # (rect, row pitch); rows are 1.5 m deep
    ((-33.8, -25.6, -10.8, 1.8), 2.5), ((-33.8, -25.6, 2.8, 15.4), 2.5),  # east wing, five rows either side of a gap
    ((-39.1, -25.6, 17.6, 19.2), 2.5),
    ((-53.5, -32.6, -23.2, -12.0), 2.9),
    ((-31.8, -25.2, -23.0, -21.4), 2.5),
    ((-65.8, -55.6, -11.0, -9.4), 2.5),
    ((-65.2, -60.0, -23.6, -22.0), 2.5), ((-31.2, -25.0, 27.0, 28.6), 2.5),  # on the two towers
)
COURT_BED_RADIUS_M = 2.6

# Satellite: the courtyard is full of trees, with one big tree in the round central bed
_COURT_TREES_UV: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    (-46.8, 5.7, 1, (1.15, 1.3)),
    (-53.5, 16.5, 1, (0.8, 0.95)), (-40.0, 16.8, 1, (0.8, 0.95)),
    (-53.8, -5.5, 1, (0.75, 0.9)), (-40.2, -5.2, 1, (0.75, 0.9)),
    (-54.2, 5.5, 0, (0.8, 0.95)), (-39.6, 6.0, 0, (0.8, 0.95)),
)


def _ring(rect: Rect, clockwise: bool = False) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = rect
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return ring[::-1] if clockwise else ring


def _outline() -> list[tuple[float, float]]:
    """Counter-clockwise outer wall line with the slots beside the two stair towers."""
    u0, u1, v0, v1 = OUTER
    return [
        (u0, v0), (SW_TOWER_U, v0), (SW_TOWER_U, SW_TOWER_V), (SIGN_WALL_U, SW_TOWER_V), (SIGN_WALL_U, v0),
        (u1, v0), (u1, EAST_CORNER_V), (EAST_WALL_U, EAST_CORNER_V), (EAST_WALL_U, NE_TOWER_V - NOTCH_M),
        (EAST_WALL_U - 3.0, NE_TOWER_V - NOTCH_M), (EAST_WALL_U - 3.0, NE_TOWER_V), (u1 - 0.6, NE_TOWER_V),
        (u1 - 0.6, v1), (NE_TOWER_U, v1), (NE_TOWER_U, NE_TOWER_V), (NORTH_WALL_U, NE_TOWER_V), (NORTH_WALL_U, v1),
        (u0, v1), (u0, SW_TOWER_V + NOTCH_M), (u0 + 2.0, SW_TOWER_V + NOTCH_M), (u0 + 2.0, SW_TOWER_V), (u0, SW_TOWER_V),
    ]


def normalize_asb_footprint_rings() -> list[list[tuple[float, float]]]:
    # Kept as the full rectangle: the slots are narrow and the tree scatter must not reshuffle
    return [[south_to_xy(*p) for p in _ring(OUTER)], [south_to_xy(*p) for p in _ring(COURT, clockwise=True)]]


def asb_tree_spots() -> list[tuple[float, float, int, tuple[float, float], int]]:
    """Hand-placed courtyard trees (world XY, type, scale range, light garden shade)."""
    return [(*south_to_xy(u, v), kind, scale, 5 if kind == 0 else 4) for u, v, kind, scale in _COURT_TREES_UV]


def build_asb(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build walls, courtyard verandahs, roofs, the porch and the courtyard garden. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=south_to_xy)
    zs = [terrain.sample(*south_to_xy(*p)) for p in (*_ring(OUTER), *_ring(PORCH), (-46.8, 5.7))]
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + 0.25
    z_roof = z_floor + FLOORS * FLOOR_STEP_M

    outer = _outline()
    v0 = OUTER[2]
    sign_wall = ((SIGN_WALL_U, v0), (OUTER[1], v0))
    slot_sides = {  # plain walls facing each other across the two slots
        ((SW_TOWER_U, v0), (SW_TOWER_U, SW_TOWER_V)), ((SIGN_WALL_U, SW_TOWER_V), (SIGN_WALL_U, v0)),
        ((NE_TOWER_U, OUTER[3]), (NE_TOWER_U, NE_TOWER_V)), ((NORTH_WALL_U, NE_TOWER_V), (NORTH_WALL_U, OUTER[3])),
    }
    quoined = {(OUTER[0], v0), (OUTER[1], v0)}  # brick corners in the photos
    for a, b in zip(outer, outer[1:] + outer[:1]):
        entrance = tuple(u - SIGN_WALL_U for u in GLASS_WALL_U) if (a, b) == sign_wall else None
        tower = _on_tower(a, b)
        _outer_wall(kit, a, b, z_bottom, z_floor, z_roof, bays=(2, 2, 2, 4) if entrance else None,
                    window=TOWER_WINDOW if tower else WINDOW, opening=entrance, quoins=(a in quoined, b in quoined),
                    blank=(a, b) in slot_sides)
    _entrance(kit, z_bottom, z_floor)
    _south_sign(kit, z_floor)
    _condenser_rack(kit, z_floor)
    court = _ring(COURT, clockwise=True)
    for a, b in zip(court, court[1:] + court[:1]):
        _verandah_wall(kit, a, b, z_floor, z_roof)
    _roofs(kit, z_roof, outer)
    _porch(kit, z_bottom, z_floor)
    _court_garden(kit, terrain)
    return kit.world_pts


def _side(kit: Kit, a, b, d: float, proud: float, z0: float, z1: float, rgba, start: bool) -> None:
    """Return face of a proud strip at distance d, facing back along the wall (start) or forward."""
    inner, outer = along_segment(a, b, d, 0.0), along_segment(a, b, d, proud)
    p, q = (inner, outer) if start else (outer, inner)
    kit.quad([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], rgba)


def _pilaster(kit: Kit, a, b, d0: float, d1: float, z0: float, z1: float, proud: float, rgba) -> None:
    kit.strip(a, b, d0, d1, z0, z1, rgba, proud=proud)
    _side(kit, a, b, d0, proud, z0, z1, color("asb_coping"), start=True)
    _side(kit, a, b, d1, proud, z0, z1, color("asb_coping"), start=False)


def _on_tower(a, b) -> bool:
    south_west = all(u <= SW_TOWER_U + 0.01 and v <= SW_TOWER_V + 0.01 for u, v in (a, b))
    north_east = all(u >= NE_TOWER_U - 0.01 and v >= NE_TOWER_V - 0.01 for u, v in (a, b))
    return south_west or north_east


def _sunshade(kit: Kit, a, b, d0: float, d1: float, windows: list[float], half: float, z: float) -> None:
    """One salmon ledge along a bay: low between the windows, lifted over each of them (owner's photos)."""
    lift, ramp, depth, thick = 0.22, 0.42, 0.5, 0.11
    line = [(d0, z)]
    for d in windows:
        line += [(d - half - ramp, z), (d - half, z + lift), (d + half, z + lift), (d + half + ramp, z)]
    line.append((d1, z))
    line = [p for i, p in enumerate(line) if i == 0 or p[0] - line[i - 1][0] > 0.02]
    top, edge, under = color("asb_chajja"), color("asb_chajja_edge"), color("asb_chajja_under")
    for (p, zp), (q, zq) in zip(line, line[1:]):
        i0, i1 = along_segment(a, b, p), along_segment(a, b, q)
        o0, o1 = along_segment(a, b, p, depth), along_segment(a, b, q, depth)
        kit.quad([(*o0, zp), (*o1, zq), (*i1, zq + 0.1), (*i0, zp + 0.1)], top)
        kit.quad([(*o0, zp - thick), (*o1, zq - thick), (*o1, zq), (*o0, zp)], edge)
        kit.quad([(*i0, zp - thick), (*i1, zq - thick), (*o1, zq - thick), (*o0, zp - thick)], under)


def _window(kit: Kit, a, b, d: float, width: float, z0: float, z1: float) -> None:
    """Dark glass split into four panes by slim grey bars."""
    d0 = d - width / 2.0
    kit.strip_window(a, b, d0, d0 + width, z0, z1, proud=0.06)
    for i in range(1, 4):
        x = d0 + width * i / 4.0
        kit.strip(a, b, x - 0.03, x + 0.03, z0, z1, color("asb_frame"), proud=0.1)


def _outer_wall(kit: Kit, a, b, z_bottom: float, z_floor: float, z_roof: float, bays: tuple[int, ...] | None,
                window: tuple[float, float, float], opening: tuple[float, float] | None,
                quoins: tuple[bool, bool], blank: bool = False) -> None:
    """White wall with a low terracotta plinth, salmon floor lines and coping, and windows in bays between pilasters.

    `bays` lists the windows in each bay; `opening` is the stretch of ground floor taken by the entrance."""
    length = math.dist(a, b)
    z_top, z_base = z_roof + PARAPET_M, z_floor + PLINTH_M
    kit.strip(a, b, -0.03, length + 0.03, z_bottom, z_base, color("asb_base"), proud=0.03)
    kit.strip(a, b, 0.0, length, z_base, z_top - 0.24, color("asb_wall"))
    kit.strip(a, b, -0.1, length + 0.1, z_top - 0.24, z_top, color("asb_coping"), proud=0.1)  # bands meet round the corners
    kit.strip(b, a, 0.0, length, z_roof, z_top, color("asb_cream", 0.85))  # parapet seen from the roof
    for level in range(1, FLOORS + 1):
        z = z_floor + level * FLOOR_STEP_M
        kit.strip(a, b, -0.07, length + 0.07, z - 0.08, z + 0.06, color("asb_chajja_edge"), proud=0.07)
    if length < 2.6:
        return
    for at_start, quoin in ((True, quoins[0]), (False, quoins[1])):
        if quoin:
            _quoins(kit, a, b, at_start, z_base, z_top - 0.24)
        else:
            d0 = -0.12 if at_start else length - END_BAND_M
            kit.strip(a, b, d0, d0 + END_BAND_M + 0.12, z_base, z_top - 0.24, color("asb_pilaster"), proud=0.12)
    if blank:
        return
    if bays is None:
        count = max(1, round(length / WINDOW_PITCH_M))
        bays = (count,) if count <= 3 else (2,) * (count // 2) + ((1,) if count % 2 else ())
    width, sill, head = window
    pitch = length / sum(bays)
    width = min(width, pitch - 1.3)
    first = 0
    for number, size in enumerate(bays):
        d0, d1 = first * pitch, (first + size) * pitch
        centres = [d0 + (i + 0.5) * pitch for i in range(size)]
        first += size
        if number:
            _pilaster(kit, a, b, d0 - 0.17, d0 + 0.17, z_base, z_top - 0.24, 0.12, color("asb_pilaster"))
        for level in range(FLOORS):
            za = z_floor + level * FLOOR_STEP_M
            shown = [d for d in centres if not (level == 0 and opening and opening[0] < d < opening[1])]
            for d in shown:
                _window(kit, a, b, d, width, za + sill, za + head)
                kit.strip(a, b, d - 0.28, d + 0.28, za + 3.02, za + 3.14, color("asb_verandah"), proud=0.03)
            runs = [shown]
            if len(shown) < len(centres):  # the ledge stops either side of the entrance
                runs = [[d for d in shown if d < opening[0]], [d for d in shown if d > opening[1]]]
            for run in runs:
                if run:
                    _sunshade(kit, a, b, max(d0 + 0.2, run[0] - pitch / 2.0), min(d1 - 0.2, run[-1] + pitch / 2.0),
                              run, width / 2.0, za + head + 0.18)


def _quoins(kit: Kit, a, b, at_start: bool, z0: float, z1: float) -> None:
    """Solid brick corner band with a toothed inner edge: long and short courses in two close shades."""
    length, count = math.dist(a, b), int(round((z1 - z0) / 0.32))
    step = (z1 - z0) / count
    for i in range(count):
        reach = 0.86 if i % 2 else 0.58
        d0, d1 = (-0.14, reach) if at_start else (length - reach, length + 0.14)
        kit.strip(a, b, d0, d1, z0 + i * step, z0 + (i + 1) * step, color("asb_quoin", 1.0 if i % 2 else 0.88), proud=0.14)


def _letters(kit: Kit, a, b, key: str, d_left: float, width: float, z_base: float, proud: float) -> None:
    """Traced lettering (make_gate_lettering.ps1) laid flat on the wall a->b, `width` metres wide."""
    loops = json.loads(LETTERING_PATH.read_text(encoding="utf-8"))[key]
    xs = [p[0] for loop in loops for p in loop]
    k, x0 = width / (max(xs) - min(xs)), min(xs)
    y0 = min(p[1] for loop in loops for p in loop)  # outlines sit below the text box origin
    for shape in _shapes([[(p[0], p[1]) for p in loop] for loop in loops]):
        points = [p for loop in shape for p in loop]
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in loop] for loop in shape]):
            p, q, r = (points[i] for i in tri)
            if (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) < 0.0:
                q, r = r, q  # face the viewer
            kit.tri([(*along_segment(a, b, d_left + (s[0] - x0) * k, proud), z_base + (s[1] - y0) * k) for s in (p, q, r)],
                    color("asb_cream"))


def _disc(kit: Kit, a, b, d: float, z: float, radius: float, rgba, proud: float) -> None:
    ring = [(d + radius * math.cos(i * math.pi / 6.0), z + radius * math.sin(i * math.pi / 6.0)) for i in range(12)]
    for p, q in zip(ring[1:], ring[2:]):
        kit.tri([(*along_segment(a, b, x, proud), h) for x, h in (ring[0], p, q)], rgba)


def _south_sign(kit: Kit, z_floor: float) -> None:
    """Red "AMRITA School of Business" board across the first bay, between the ground and first-floor windows."""
    a, b = (SIGN_WALL_U, OUTER[2]), (OUTER[1], OUTER[2])
    d0, width = 0.3, 6.05
    z0, height = z_floor + 3.0, 1.45
    white, red = color("asb_cream"), color("asb_sign")
    kit.box((a[0] + d0, a[0] + d0 + width, a[1] - 0.24, a[1] - 0.02), z0, z0 + height, red)
    crest = d0 + 0.12 * width
    for radius, rgba, proud in ((0.42, white, 0.27), (0.36, red, 0.29), (0.28, white, 0.31)):
        _disc(kit, a, b, crest, z0 + 0.78, radius, rgba, proud)
    kit.strip(a, b, crest - 0.4, crest + 0.4, z0 + 0.18, z0 + 0.25, white, proud=0.27)
    _letters(kit, a, b, "en_name", d0 + 0.245 * width, 0.49 * width, z0 + 0.6, 0.27)
    _letters(kit, a, b, "sob_sub", d0 + 0.245 * width, 0.5 * width, z0 + 0.2, 0.27)
    tile = d0 + 0.825 * width
    kit.strip(a, b, tile, tile + 0.74, z0 + 0.28, z0 + 1.2, white, proud=0.27)
    kit.strip(a, b, tile + 0.07, tile + 0.67, z0 + 0.62, z0 + 1.13, color("asb_hedge", 0.85), proud=0.29)
    kit.strip(a, b, tile + 0.07, tile + 0.67, z0 + 0.35, z0 + 0.55, color("asb_sky"), proud=0.29)


def _condenser_rack(kit: Kit, z_floor: float) -> None:
    """Air conditioners stacked on a steel rack in the slot beside the south-west tower."""
    u1 = SIGN_WALL_U - 0.08
    v = OUTER[2] + 0.35
    for z in (0.7, 2.5, 4.4, 5.6):
        kit.box((u1 - 0.95, u1, v, v + 0.4), z_floor + z, z_floor + z + 0.75, color("mba_unit"))
        kit.strip((u1 - 0.95, v), (u1, v), 0.12, 0.62, z_floor + z + 0.13, z_floor + z + 0.62, color("asb_frame"), proud=0.03)
    for z in (0.62, 1.55, 2.42, 3.4):
        kit.box((u1 - 1.25, u1, v - 0.1, v + 0.5), z_floor + z, z_floor + z + 0.07, color("asb_frame"))
    for u in (u1 - 1.25, u1 - 0.07):
        for w in (v - 0.1, v + 0.44):
            kit.box((u, u + 0.07, w, w + 0.07), z_floor - 0.6, z_floor + 3.45, color("asb_frame"))


def _verandah_wall(kit: Kit, a, b, z_floor: float, z_roof: float) -> None:
    """Open corridor tiers: white railing, shaded corridor, white slab edge, orange columns."""
    length = math.dist(a, b)
    for level in range(FLOORS):
        za = z_floor + level * FLOOR_STEP_M
        zb = za + FLOOR_STEP_M
        rail_top = za + (0.0 if level == 0 else 1.0)
        if level:
            kit.strip(a, b, 0.0, length, za, rail_top, color("asb_cream"))
        kit.strip(a, b, 0.0, length, rail_top, zb - 0.45, color("asb_verandah"))
        kit.strip(a, b, 0.0, length, zb - 0.45, zb, color("asb_cream"))
    kit.strip(a, b, 0.0, length, z_roof, z_roof + PARAPET_M - 0.25, color("asb_cream"))
    kit.strip(a, b, 0.0, length, z_roof + PARAPET_M - 0.25, z_roof + PARAPET_M, color("asb_coping"))
    kit.strip(b, a, 0.0, length, z_roof, z_roof + PARAPET_M, color("asb_cream", 0.85))
    for d in bay_centres(length, WINDOW_PITCH_M, 0.4, 0.3):
        kit.strip(a, b, d - 0.2, d + 0.2, z_floor, z_roof - 0.45, color("asb_pilaster"), proud=0.12)


def _roofs(kit: Kit, z: float, outline: list[tuple[float, float]]) -> None:
    """Concrete roof with the wings' different weathering, solar rows and tower roof slits (satellite)."""
    u0, u1, _v0, v1 = OUTER
    cu0, cu1, cv0, cv1 = COURT
    kit.polygon(outline, [_ring(COURT, clockwise=True)], z, color("ab4_concrete"))
    for rect, key, shade in (
        ((u0 + 0.1, cu0, -9.2, v1 - 0.1), "asb_roof_old", 0.85),              # dark west wing
        ((u0 + 0.1, cu0, -15.8, -9.2), "asb_roof_old", 1.1),
        ((cu0, NORTH_WALL_U - 0.1, cv1, v1 - 0.1), "asb_roof", 1.0),            # pale north wing
        ((cu1, EAST_WALL_U - 0.1, cv0, cv1), "asb_cream", 0.88),
        ((-33.0, u1 - 0.1, -21.0, -11.9), "asb_cream", 0.95),                   # light south-east corner
    ):
        kit.flat(rect, z + 0.03, color(key, shade))
    for rect, pitch in SOLAR:
        kit.solar_rows(rect, z, pitch=pitch, depth=1.5)
    for r0, r1, w in ((-65.8, -58.8, -20.6), (-31.8, -25.0, 25.2)):  # long roof slit with a pale rim on each tower
        kit.box((r0, r1, w - 0.7, w + 0.7), z, z + 0.45, color("asb_cream"), color("asb_cream", 0.95))
        kit.flat((r0 + 0.5, r1 - 0.5, w - 0.22, w + 0.22), z + 0.49, color("asb_sky"))
    kit.box((-63.8, -60.2, -15.0, -12.2), z, z + 0.9, color("asb_cream", 0.8), color("asb_plinth", 0.6))
    kit.box((-59.6, -57.6, -6.4, -4.4), z, z + 0.6, color("pandal_metal"), color("pandal_metal", 1.08))


def _entrance(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Dark glass wall lettered SCHOOL OF BUSINESS, on a low granite platform with a railed ramp."""
    u0, u1 = GLASS_WALL_U
    a, b = (u0, OUTER[2]), (u1, OUTER[2])
    length, frame = u1 - u0, color("asb_frame")
    kit.strip(a, b, 0.0, length, z_floor, z_floor + 3.35, color("asb_sky"), proud=0.08)
    for d in (0.0, length * 0.36, length * 0.64, length - 0.08):
        kit.strip(a, b, d, d + 0.08, z_floor, z_floor + 3.35, frame, proud=0.12)
    kit.strip(a, b, 0.0, length, z_floor + 2.3, z_floor + 2.37, frame, proud=0.12)
    kit.strip(a, b, length / 2.0 - 0.03, length / 2.0 + 0.03, z_floor, z_floor + 2.3, frame, proud=0.12)
    for d in (length / 2.0 - 0.2, length / 2.0 + 0.14):
        kit.strip(a, b, d, d + 0.06, z_floor + 0.9, z_floor + 1.4, color("mba_unit"), proud=0.16)
    for i in range(6):  # frosted lines across the side panes
        z = z_floor + 0.55 + i * 0.22
        for d0, d1 in ((0.15, length * 0.36 - 0.08), (length * 0.64 + 0.16, length - 0.16)):
            kit.strip(a, b, d0, d1, z, z + 0.05, frame, proud=0.1)
    _letters(kit, a, b, "sob_caps", 0.5, length - 1.0, z_floor + 2.58, 0.13)

    # platform, front rail, and the ramp down to the west
    pu0, pu1, pv0, pv1 = u0 - 0.3, u1 + 0.5, OUTER[2] - 1.9, OUTER[2]
    kit.box((pu0, pu1, pv0, pv1), z_bottom, z_floor, color("asb_plinth"), color("asb_cream", 0.88))
    for step in (1, 2):
        kit.box((-30.6, -27.9, pv0 - 0.36 * step, pv0), z_bottom, z_floor - 0.17 * step, color("mba_granite"),
                color("mba_granite", 1.1))
    low = z_floor - 0.5
    ramp = (pu0 - 4.6, pu0, pv0, pv0 + 1.2)
    kit.quad([(ramp[0], ramp[2], low), (ramp[1], ramp[2], z_floor), (ramp[1], ramp[3], z_floor), (ramp[0], ramp[3], low)],
             color("asb_cream", 0.85))
    kit.quad([(ramp[0], ramp[2], low - 0.6), (ramp[1], ramp[2], low - 0.6), (ramp[1], ramp[2], z_floor), (ramp[0], ramp[2], low)],
             color("asb_plinth"))
    for p0, p1, z0, z1 in (((ramp[0], pv0), (pu0, pv0), low, z_floor), ((pu0, pv0), (-30.7, pv0), z_floor, z_floor),
                           ((-27.8, pv0), (pu1, pv0), z_floor, z_floor)):
        _rail(kit, p0, p1, z0, z1)


def _rail(kit: Kit, p0, p1, z0: float, z1: float) -> None:
    """Steel hand rail with three bars, seen from both sides."""
    steel = color("asb_frame", 1.15)
    for h in (0.35, 0.65, 0.95):
        kit.quad([(*p0, z0 + h), (*p1, z1 + h), (*p1, z1 + h + 0.05), (*p0, z0 + h + 0.05)], steel)
        kit.quad([(*p1, z1 + h), (*p0, z0 + h), (*p0, z0 + h + 0.05), (*p1, z1 + h + 0.05)], steel)
    count = max(1, round(math.dist(p0, p1) / 1.3))
    for i in range(count + 1):
        t = i / count
        u, v, z = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, z0 + (z1 - z0) * t
        kit.box((u - 0.03, u + 0.03, v - 0.03, v + 0.03), z, z + 1.0, steel)


def _porch(kit: Kit, z_bottom: float, z_floor: float) -> None:
    """Porch over the drive: black round columns in threes on square bases, a thin white eave and a tiled hip roof
    with darker ridges and a white finial; a flat white slab joins it to the wall above the entrance."""
    u0, u1, v0, v1 = PORCH
    z_eave = z_floor + PORCH_EAVE_M
    black = color("asb_column", 0.6)
    ground = z_bottom + FOUNDATION_M
    for u, du in ((u0 + 1.0, 0.95), (u1 - 1.0, -0.95)):
        for v, dv in ((v0 + 1.0, 0.95), (v1 - 0.8, -0.95)):
            for cu, cv in ((u, v), (u + du, v), (u, v + dv)):
                x, y = south_to_xy(cu, cv)
                add_cylinder_vc(kit.bm, kit.col, x, y, ground + 0.4, z_eave - 0.6, 0.25, 0.23, 8, black, black,
                                offset_xyz=kit.offset)
                kit.world_pts.append((x, y, z_bottom))
                kit.box((cu - 0.33, cu + 0.33, cv - 0.33, cv + 0.33), z_bottom, ground + 0.45, black)
                kit.frustum_roof((cu - 0.24, cu + 0.24, cv - 0.24, cv + 0.24), (cu - 0.42, cu + 0.42, cv - 0.42, cv + 0.42),
                                 z_eave - 0.62, z_eave - 0.3, black)
    white = color("asb_cream")
    for rect, z0, z1 in ((PORCH, z_eave - 0.28, z_eave), (CANOPY, z_eave - 0.62, z_eave - 0.3)):
        kit.box(rect, z0, z1, white)
        kit.quad([(u, v, z0) for u, v in reversed(_ring(rect))], color("asb_cream", 0.8))  # soffit
    _porch_roof(kit, z_eave)


def _porch_roof(kit: Kit, z_eave: float) -> None:
    u0, u1, v0, v1 = PORCH
    uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0
    courses = 9

    def ring(t: float) -> list[tuple[float, float, float]]:
        return [(u + (uc - u) * t, v + (vc - v) * t, z_eave + 0.02 + PORCH_RISE_M * t) for u, v in _ring(PORCH)]

    for i in range(courses):  # tile courses in two close shades
        lower, upper = ring(i / courses), ring((i + 1) / courses)
        shade = color("asb_porch_roof", 1.0 if i % 2 else 0.93)
        for k in range(4):
            j = (k + 1) % 4
            if i == courses - 1:
                kit.tri([lower[k], lower[j], upper[0]], shade)
            else:
                kit.quad([lower[k], lower[j], upper[j], upper[k]], shade)
    for u, v in _ring(PORCH):  # ridge tiles down the four hips
        du, dv = (uc - u), (vc - v)
        n = math.hypot(du, dv)
        su, sv = -dv / n * 0.13, du / n * 0.13
        kit.quad([(u + su, v + sv, z_eave + 0.12), (u - su, v - sv, z_eave + 0.12),
                  (uc - su, vc - sv, z_eave + PORCH_RISE_M + 0.12), (uc + su, vc + sv, z_eave + PORCH_RISE_M + 0.12)][::-1],
                 color("asb_porch_roof", 0.72))
    x, y = south_to_xy(uc, vc)
    z = z_eave + PORCH_RISE_M
    for z0, z1, r0, r1 in ((-0.1, 0.18, 0.34, 0.34), (0.18, 0.5, 0.2, 0.28), (0.5, 0.95, 0.28, 0.03)):
        add_cylinder_vc(kit.bm, kit.col, x, y, z + z0, z + z1, r0, r1, 8, color("asb_cream"), color("asb_cream"),
                        offset_xyz=kit.offset)


def _court_garden(kit: Kit, terrain: Any) -> None:
    """Lawn with cross paths and a round central bed (trees are placed separately)."""
    cu0, cu1, cv0, cv1 = COURT
    z = terrain.sample(*south_to_xy((cu0 + cu1) / 2.0, (cv0 + cv1) / 2.0)) + 0.06
    kit.flat(COURT, z, color("lawn_green"))
    cu, cv = -46.8, 5.7
    kit.flat((cu - 1.1, cu + 1.1, cv0, cv1), z + 0.02, color("asb_paving"))
    kit.flat((cu0, cu1, cv - 1.1, cv + 1.1), z + 0.02, color("asb_paving"))
    bed = [(cu + COURT_BED_RADIUS_M * math.cos(i * math.pi / 4.0), cv + COURT_BED_RADIUS_M * math.sin(i * math.pi / 4.0))
           for i in range(8)]
    kit.polygon(bed, [], z + 0.05, color("asb_hedge"))
    kit.frustum_roof((cu - 1.0, cu + 1.0, cv - 0.8, cv + 0.8), (cu - 0.5, cu + 0.5, cv - 0.4, cv + 0.4), z + 0.05, z + 0.95,
                     color("asb_boulder"))
    kit.flat((cu - 0.5, cu + 0.5, cv - 0.4, cv + 0.4), z + 0.95, color("asb_boulder", 1.1))
