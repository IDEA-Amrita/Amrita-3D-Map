"""Hero builders for the west workshops / Automotive zone (west of the Agasthya / Gauthama / Vasishta hostels).

Traced from Esri World Imagery (`pipeline/refs/west_zone_sat.jpg`, tracing in
`pipeline/refs/west_zone/trace_west_zone.py` -> `pipeline/data/west_zone_grounds.json`). There are no ground
photos of this zone yet, so walls are the campus cream with plain industrial detailing; roof colours and shapes
come from the imagery:

  - way/380829416, 380829417, 380829418: the workshop sheds on the slope north of the yard. Pale metal gable
    roofs; the middle shed is three parallel bays with a blue sheet section on the middle bay.
  - way/380829419: Amrita Automotive Research & Testing Centre, a tall hall with a green metal roof and a
    pale lean-to along its south side.
  - way/385666047: a red-tiled single-storey building on the north edge of its yard, with a small green-roofed
    hut beside it (the rest of the OSM outline is open yard).
  - two rows of white polyhouses (OSM way/385666041 and 385666042 are rough boxes round them, but they lie past
    the terrain edge and are never built; `heroes/west_zone.py` draws the polyhouses with `polyhouse_row`).
  - the small OSM sheds round the yard (way/385666037-040, 044-046, 049): low sheds and huts.

Roofs whose OSM outline is offset from the imagery are built at the traced roof (`roof_rects` in the data);
everything else uses the OSM outline's oriented box. `industrial_shed` is shared with `heroes/west_zone.py`,
which draws the roofs that have no OSM outline.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import bmesh

import scatter_legacy

from .aerospace_labs_hero import _oriented_bbox, _window_quads
from .geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "west_zone_grounds.json"

WORKSHOP_N = "way/380829416"
WORKSHOP_MID = "way/380829417"
WORKSHOP_S = "way/380829418"
AUTOMOTIVE = "way/380829419"
RED_TILE_YARD = "way/385666047"
GREENHOUSES_N = "way/385666041"
GREENHOUSES_S = "way/385666042"

# OSM id -> (roof hex, kind, eave height above ground, ridge rise, footprint shrink, shrink anchor)
SMALL_SHEDS: dict[str, tuple[str, str, float, float, float, float]] = {
    "way/385666037": ("#5B6266", "gable", 4.2, 1.1, 0.9, 0.0),     # dark-roofed shed north of the hall
    "way/385666038": ("#4E5559", "lean", 3.0, 0.6, 0.8, 0.0),      # low lean-to under the trees
    "way/385666039": ("#9A9FA3", "carport", 3.4, 0.0, 0.85, 0.0),  # open-sided shelter
    "way/385666040": ("#8A8F93", "gable", 3.6, 0.9, 0.85, 0.0),
    "way/385666044": ("#7A4A36", "hip", 3.4, 1.6, 0.85, 0.0),      # rust-brown roof
    "way/385666045": ("#9EA2A5", "gable", 3.5, 1.0, 0.55, -1.0),   # only the south end is built up
    "way/385666046": ("#B5603F", "hip", 3.0, 1.4, 0.55, 0.0),      # small tiled hut in the trees
    "way/385666049": ("#B9BAB5", "gable", 3.6, 0.9, 0.9, 0.0),
    # Overture boxes that are real small sheds in the imagery
    "overture/35d40670-5ef": ("#6E4A3A", "hip", 3.2, 1.4, 0.8, 0.0),
    "overture/0ab3ec5b-515": ("#8A8F93", "gable", 3.2, 0.8, 1.0, 0.0),
    "overture/07e73404-7a9": ("#8A8F93", "gable", 3.2, 0.8, 1.0, 0.0),
    "overture/03dbbc1b-311": ("#9EA2A5", "gable", 3.0, 0.8, 1.0, 0.0),
    "overture/99993251-832": ("#7A4A36", "hip", 3.0, 1.2, 1.0, 0.0),
}

# Overture boxes that duplicate roofs built here (the big grey shed, a polyhouse, two inside the teal shed,
# two inside the Automotive hall, the small shed at the south end of way/385666045): no mesh, but kept as
# scatter colliders so the campus tree scatter is unchanged (scatter_legacy.py).
SCATTER_ONLY_IDS = frozenset({
    "overture/4930ada1-40f", "overture/a799edff-376", "overture/92c6998a-b93", "overture/fc5906e2-001",
    "overture/8f085853-d64", "overture/c5b9dc58-b53", "overture/5174b27f-525",
})
scatter_legacy.register(scatter_only_ids=SCATTER_ONLY_IDS)

WEST_ZONE_IDS = frozenset({
    WORKSHOP_N, WORKSHOP_MID, WORKSHOP_S, AUTOMOTIVE, RED_TILE_YARD, *SMALL_SHEDS.keys(),
})

ROOF_HEX = {
    WORKSHOP_N: "#D9D2C3",
    WORKSHOP_MID: "#D6D0C4",
    WORKSHOP_S: "#DCD8CF",
    AUTOMOTIVE: "#5F7267",
    RED_TILE_YARD: "#C4593B",
    **{k: v[0] for k, v in SMALL_SHEDS.items()},
}

C_WALL = "#ECE5D7"
C_PLINTH = "#B9A991"
C_DOOR = "#4A525A"
C_FRAME = "#2D3640"
C_GABLE = "#E4DDCF"
C_SOFFIT = "#C9C2B4"

_DATA: dict[str, Any] | None = None


def load_data() -> dict[str, Any]:
    global _DATA
    if _DATA is None:
        _DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return _DATA


def builds(fid: str) -> bool:
    return fid in WEST_ZONE_IDS


def get_roof_hex(fid: str) -> str | None:
    return ROOF_HEX.get(fid)


def _rgba(hex_col: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(hex_col)


def ground_levels(terrain: Any, cx: float, cy: float, hx: float, hy: float, rot: float) -> tuple[float, float]:
    """(z_bot, z_gnd): skirt bottom below the lowest corner, floor at the mean ground level."""
    pts = [local_to_world_2d(cx, cy, u * hx, v * hy, rot) for u in (-1.0, 0.0, 1.0) for v in (-1.0, 0.0, 1.0)]
    zs = [terrain.sample(x, y) for x, y in pts]
    return min(zs) - 1.2, sum(zs) / len(zs) + 0.12


def industrial_shed(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    cx: float, cy: float, hx: float, hy: float, rot: float,
    roof_hex: str,
    eave_h: float,
    ridge_rise: float,
    *,
    style: str = "gable",
    wall_hex: str = C_WALL,
    doors_face: int = -1,
    n_doors: int = 0,
    win_lit_bm: bmesh.types.BMesh | None = None,
    win_dark_bm: bmesh.types.BMesh | None = None,
    windows: bool = False,
    z_levels: tuple[float, float] | None = None,
) -> list[tuple[float, float, float]]:
    """A plain campus shed: plinth, cream walls, roof (`gable` ridge along the long local x axis, `hip`, `flat`
    with a parapet, `lean` mono-pitch, `carport` posts + slab), roller doors on the -y (doors_face=-1) or +y face.
    """
    ox, oy, oz = offset_xyz
    z_bot, z_gnd = z_levels or ground_levels(terrain, cx, cy, hx, hy, rot)
    z_eave = z_gnd + eave_h
    wall, plinth, roof = _rgba(wall_hex), _rgba(C_PLINTH), _rgba(roof_hex)
    gable, soffit, door = _rgba(C_GABLE), _rgba(C_SOFFIT), _rgba(C_DOOR)

    def box(bx: float, by: float, z0: float, z1: float, bhx: float, bhy: float, wc: Any, rc: Any = None) -> None:
        add_box_vc(bm, col, bx, by, z0, z1, bhx, bhy, wc, rc or wc, rot_rad=rot, offset_xyz=offset_xyz)

    if style == "carport":
        for u in (-1.0, 0.0, 1.0):
            for v in (-1.0, 1.0):
                px, py = local_to_world_2d(cx, cy, u * (hx - 0.3), v * (hy - 0.3), rot)
                box(px, py, z_bot, z_eave, 0.14, 0.14, _rgba("#6E7378"))
        box(cx, cy, z_bot, z_gnd + 0.15, hx, hy, _rgba("#A8A49A"))
        box(cx, cy, z_eave, z_eave + 0.22, hx + 0.4, hy + 0.4, soffit, roof)
        return [(cx, cy, z_bot), (cx, cy, z_eave + 0.22)] + [
            (*local_to_world_2d(cx, cy, u * hx, v * hy, rot), z_bot) for u in (-1, 1) for v in (-1, 1)
        ]

    box(cx, cy, z_bot, z_gnd + 0.35, hx + 0.12, hy + 0.12, plinth)
    box(cx, cy, z_gnd + 0.35, z_eave, hx, hy, wall)
    top = z_eave
    if style == "gable":
        top = z_eave + ridge_rise
        add_gabled_roof_vc(bm, col, cx, cy, z_eave, top, hx + 0.55, hy + 0.6, roof, gable,
                           rot_rad=rot, ridge_along_x=hx >= hy, soffit_rgba=soffit, offset_xyz=offset_xyz)
    elif style == "hip":
        top = z_eave + ridge_rise
        add_hipped_roof_vc(bm, col, cx, cy, z_eave, top, hx + 0.6, hy + 0.6, roof,
                           rot_rad=rot, soffit_rgba=soffit, offset_xyz=offset_xyz)
    elif style == "lean":
        # mono-pitch: a thin slab tilted by stacking two boxes (cheap, reads as a lean-to from above)
        box(cx, cy, z_eave, z_eave + 0.18, hx + 0.5, hy + 0.5, soffit, roof)
        hi_x, hi_y = local_to_world_2d(cx, cy, 0.0, 0.5 * hy, rot)
        box(hi_x, hi_y, z_eave + 0.18, z_eave + ridge_rise, hx + 0.5, 0.5 * hy + 0.5, wall, roof)
        top = z_eave + ridge_rise
    else:  # flat with parapet
        top = z_eave + 0.5
        box(cx, cy, z_eave, z_eave + 0.05, hx - 0.25, hy - 0.25, roof)
        for s in (-1.0, 1.0):
            px, py = local_to_world_2d(cx, cy, s * (hx - 0.15), 0.0, rot)
            box(px, py, z_eave, top, 0.15, hy, wall, _rgba(C_GABLE))
            px, py = local_to_world_2d(cx, cy, 0.0, s * (hy - 0.15), rot)
            box(px, py, z_eave, top, hx - 0.3, 0.15, wall, _rgba(C_GABLE))

    # roller doors on one long face
    if n_doors > 0:
        long_x = hx >= hy
        span = 2.0 * (hx if long_x else hy)
        perp = hy if long_x else hx
        door_h = min(4.2, eave_h - 0.9)
        for i in range(n_doors):
            s_off = -0.5 * span + (i + 0.5) * span / n_doors
            if long_x:
                px, py = local_to_world_2d(cx, cy, s_off, doors_face * (perp + 0.06), rot)
                add_box_vc(bm, col, px, py, z_gnd + 0.05, z_gnd + door_h, 1.7, 0.07, door, door, rot_rad=rot, offset_xyz=offset_xyz)
            else:
                px, py = local_to_world_2d(cx, cy, doors_face * (perp + 0.06), s_off, rot)
                add_box_vc(bm, col, px, py, z_gnd + 0.05, z_gnd + door_h, 0.07, 1.7, door, door, rot_rad=rot, offset_xyz=offset_xyz)

    # high clerestory window band on both long faces
    if windows and (win_lit_bm is not None or win_dark_bm is not None):
        frame = _rgba(C_FRAME)
        z0, z1 = z_eave - 1.7, z_eave - 0.6
        if hx >= hy:
            n = max(2, int(2 * hx / 6.0))
            for face in ("N", "S"):
                _window_quads(bm, col, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, face, hy, 2 * hx - 3.0, z0, z1, n, 2.6, frame, False)
        else:
            n = max(2, int(2 * hy / 6.0))
            for face in ("E", "W"):
                _window_quads(bm, col, win_lit_bm, win_dark_bm, cx, cy, rot, offset_xyz, face, hx, 2 * hy - 3.0, z0, z1, n, 2.6, frame, False)

    corners = [(*local_to_world_2d(cx, cy, u * hx, v * hy, rot), z_bot) for u in (-1, 1) for v in (-1, 1)]
    return corners + [(cx, cy, top)]


def _rect_from_data(fid: str) -> tuple[float, float, float, float, float] | None:
    rr = load_data().get("roof_rects", {}).get(fid)
    if not rr:
        return None
    cx, cy, hx, hy, rot_deg = rr
    return cx, cy, hx, hy, math.radians(rot_deg)


def polyhouse_row(fid: str, bm: Any, col: Any, terrain: Any, offset_xyz: tuple[float, float, float]) -> list[tuple[float, float, float]]:
    data = load_data()
    hw = float(data["greenhouse_half_w"])
    rot_ns = math.radians(float(data["greenhouse_rot_deg"]))
    film, frame, bed = _rgba("#E6ECE8"), _rgba("#B9C2BD"), _rgba("#7C6A4E")
    verts: list[tuple[float, float, float]] = []
    for cx, ys, yn in data["greenhouses"][fid]:
        cy = 0.5 * (ys + yn)
        hl = 0.5 * (yn - ys)
        # local x = long axis (N-S, tilted), so rotate by 90 deg + tilt
        rot = 0.5 * math.pi + rot_ns
        z_bot, z_gnd = ground_levels(terrain, cx, cy, hl, hw, rot)
        z_eave, z_peak = z_gnd + 2.9, z_gnd + 4.4
        add_box_vc(bm, col, cx, cy, z_bot, z_gnd + 0.25, hl + 0.2, hw + 0.2, bed, bed, rot_rad=rot, offset_xyz=offset_xyz)
        add_box_vc(bm, col, cx, cy, z_gnd + 0.25, z_eave, hl, hw, film, film, rot_rad=rot, offset_xyz=offset_xyz)
        add_gabled_roof_vc(bm, col, cx, cy, z_eave, z_peak, hl + 0.15, hw + 0.15, film, frame,
                           rot_rad=rot, ridge_along_x=True, offset_xyz=offset_xyz)
        verts += [(cx, cy, z_bot), (cx, cy, z_peak)]
        verts += [(*local_to_world_2d(cx, cy, u * hl, v * hw, rot), z_bot) for u in (-1, 1) for v in (-1, 1)]
    return verts


def build_west_building(
    fid: str,
    bm: bmesh.types.BMesh,
    col: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    rings: list[list[tuple[float, float]]],
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    traced = _rect_from_data(fid)
    if traced is not None:
        cx, cy, hx, hy, rot = traced
    else:
        cx, cy, hx, hy, rot = _oriented_bbox(rings[0])

    if fid == WORKSHOP_N:
        return industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, ROOF_HEX[fid], 5.4, 1.4,
                               doors_face=-1, n_doors=4, win_lit_bm=win_lit_bm, win_dark_bm=win_dark_bm, windows=True)

    if fid == WORKSHOP_MID:
        # three parallel bays along the long axis; the middle bay's east half is the blue sheet roof
        z_levels = ground_levels(terrain, cx, cy, hx, hy, rot)
        bay_hy = hy / 3.0
        verts: list[tuple[float, float, float]] = []
        roofs = ("#CFC9BC", "#D8D2C6", "#C3BCAE")
        for i, v in enumerate((-2.0 * bay_hy, 0.0, 2.0 * bay_hy)):
            bx, by = local_to_world_2d(cx, cy, 0.0, v, rot)
            if i == 1:
                for half, hexc in ((-0.5, roofs[1]), (0.5, "#2E4FA8")):
                    sx, sy = local_to_world_2d(bx, by, half * hx, 0.0, rot)
                    verts += industrial_shed(bm, col, terrain, offset_xyz, sx, sy, 0.5 * hx, bay_hy - 0.05, rot, hexc,
                                             6.0, 1.3, z_levels=z_levels)
            else:
                verts += industrial_shed(bm, col, terrain, offset_xyz, bx, by, hx, bay_hy - 0.05, rot, roofs[i], 6.0, 1.3,
                                         doors_face=-1 if i == 0 else 1, n_doors=3 if i == 0 else 0,
                                         win_lit_bm=win_lit_bm, win_dark_bm=win_dark_bm, windows=True, z_levels=z_levels)
        return verts

    if fid == WORKSHOP_S:
        verts = industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, ROOF_HEX[fid], 5.6, 1.5,
                                doors_face=-1, n_doors=3, win_lit_bm=win_lit_bm, win_dark_bm=win_dark_bm, windows=True)
        ax, ay = local_to_world_2d(cx, cy, -hx + 4.0, -hy - 2.4, rot)
        verts += industrial_shed(bm, col, terrain, offset_xyz, ax, ay, 3.5, 2.2, rot, "#E2DED6", 3.3, 0.0, style="flat")
        return verts

    if fid == AUTOMOTIVE:
        verts = industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy - 2.6, rot, ROOF_HEX[fid], 7.6, 2.6,
                                doors_face=1, n_doors=3, win_lit_bm=win_lit_bm, win_dark_bm=win_dark_bm, windows=True)
        lx, ly = local_to_world_2d(cx, cy, 0.0, -(hy - 1.3), rot)
        verts += industrial_shed(bm, col, terrain, offset_xyz, lx, ly, hx, 1.3, rot, "#D8D5CE", 4.2, 0.0,
                                 style="flat", doors_face=-1, n_doors=4)
        return verts

    if fid == RED_TILE_YARD:
        verts = industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, ROOF_HEX[fid], 3.8, 2.0,
                                style="hip", doors_face=-1, n_doors=2, win_lit_bm=win_lit_bm, win_dark_bm=win_dark_bm, windows=True)
        gx, gy = local_to_world_2d(cx, cy, -hx - 6.0, 0.5, rot)
        verts += industrial_shed(bm, col, terrain, offset_xyz, gx, gy, 3.0, 2.2, rot, "#4F9A5A", 2.8, 0.7)
        return verts

    roof_hex, kind, eave_h, rise, shrink, anchor = SMALL_SHEDS[fid]
    long_x = hx >= hy
    if long_x:
        new_hx = hx * shrink
        cx, cy = local_to_world_2d(cx, cy, anchor * (hx - new_hx), 0.0, rot)
        hx = new_hx
        hy *= min(1.0, shrink + 0.15)
    else:
        new_hy = hy * shrink
        cx, cy = local_to_world_2d(cx, cy, 0.0, anchor * (hy - new_hy), rot)
        hy = new_hy
        hx *= min(1.0, shrink + 0.15)
    style = {"gable": "gable", "hip": "hip", "lean": "lean", "carport": "carport"}[kind]
    return industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, roof_hex, eave_h, rise,
                           style=style, doors_face=-1, n_doors=1 if kind in ("gable", "lean") else 0)


def append_water_tank(bm: Any, col: Any, x: float, y: float, z: float, offset_xyz: tuple[float, float, float]) -> None:
    """Black rooftop Sintex-style water tank."""
    add_cylinder_vc(bm, col, x, y, z, z + 1.6, 0.85, 0.85, 8, _rgba("#2B2D2F"), _rgba("#3A3D40"), offset_xyz=offset_xyz)
