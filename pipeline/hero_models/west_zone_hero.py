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
    add_quad_vc,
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
    AUTOMOTIVE: "#2F6B57",  # dark green profiled metal sheet (ground photo)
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
        return automotive_hall(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, win_lit_bm, win_dark_bm)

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


# --- Amrita Automotive Research & Testing Centre (way/380829419) -----------------------------------------
# From a ground photo of its long south face (Google Maps, Sep 2019): a tall two-level hall in salmon-pink
# render, divided into bays by darker peach pilasters and a floor band; two grey roller shutters and a timber
# door at the west end of the ground floor; upper-level windows under concrete sunshades with small clerestory
# windows above; the institute's name board on the floor band; a dark green profiled-metal gable roof; a grey
# paver forecourt in front.
AUTO_WALL = "#EBCBB9"
AUTO_TRIM = "#D9A288"
AUTO_SHUTTER = "#A7A9A6"
AUTO_DOOR = "#8A5A35"
AUTO_GLASS = "#2E3B46"
AUTO_SIGN = "#DCE6EC"
AUTO_PAVERS = "#9E9B94"
AUTO_EAVE = 11.0
AUTO_RISE = 2.6
AUTO_BAY = 4.6
AUTO_FLOOR_BAND = (4.6, 5.0)
AUTO_FORECOURT_D = 8.0
# Entrance from Fabrication Workshop Rd (Street View, Aug 2026): a paver access road leaves the road and runs
# up to the forecourt between low grey stone compound walls; on the west corner a post carries a red "AARTC"
# board with an up arrow and a red "PROJECT OFFICE ->" board under it.
AUTO_ACCESS_X = 6.0  # access road centre, along the hall's long axis
AUTO_ACCESS_HW = 2.8
AUTO_ROAD_Y = -54.6  # local y of the road's north kerb on the access line
AUTO_WALL_LEN = 11.0
AUTO_WALL_H = 1.25
AUTO_STONE = "#8C8A84"
AUTO_STONE_CAP = "#A9A7A0"
AUTO_SIGN_RED = "#A3202A"
AUTO_SIGN_WHITE = "#F4F1EA"
_SIGN_FONT = {
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "^": ("00100", "01110", "10101", "00100", "00100", "00100", "00100"),
    ">": ("00000", "00100", "00010", "11111", "00010", "00100", "00000"),
}


def automotive_hall(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
    cx: float, cy: float, hx: float, hy: float, rot: float,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
) -> list[tuple[float, float, float]]:
    """The Automotive hall with its photographed south (-y) facade; the back face repeats the window rows."""
    ox, oy, oz = offset_xyz
    z_bot, z_gnd = ground_levels(terrain, cx, cy, hx, hy, rot)
    verts = industrial_shed(bm, col, terrain, offset_xyz, cx, cy, hx, hy, rot, ROOF_HEX[AUTOMOTIVE], AUTO_EAVE,
                            AUTO_RISE, wall_hex=AUTO_WALL, z_levels=(z_bot, z_gnd))
    trim, glass = _rgba(AUTO_TRIM), _rgba(AUTO_GLASS)

    def box(u: float, v: float, z0: float, z1: float, bhx: float, bhy: float, c: Any, top: Any = None) -> None:
        bx, by = local_to_world_2d(cx, cy, u, v, rot)
        add_box_vc(bm, col, bx, by, z0, z1, bhx, bhy, c, top or c, rot_rad=rot, offset_xyz=offset_xyz)

    def face_quad(u0: float, u1: float, z0: float, z1: float, c: Any, proud: float = 0.03, side: int = -1) -> None:
        """Quad on the south (side -1) or north (+1) long face, wound to face outwards."""
        v = side * (hy + proud)
        pts = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)] if side < 0 else [(u1, z0), (u0, z0), (u0, z1), (u1, z1)]
        vs = [bm.verts.new((*(a - b for a, b in zip(local_to_world_2d(cx, cy, u, v, rot), (ox, oy))), z - oz)) for u, z in pts]
        add_quad_vc(bm, col, vs[0], vs[1], vs[2], vs[3], c)

    zg = z_gnd
    n_bays = max(4, round(2 * hx / AUTO_BAY))
    bay = 2 * hx / n_bays
    # pilasters and the floor band / cornice in the darker peach
    for i in range(n_bays + 1):
        box(-hx + i * bay, -hy - 0.12, zg + 0.35, zg + AUTO_EAVE, 0.22, 0.12, trim)
    box(0.0, -hy - 0.1, zg + AUTO_FLOOR_BAND[0], zg + AUTO_FLOOR_BAND[1], hx + 0.12, 0.1, trim)
    box(0.0, -hy - 0.12, zg + AUTO_EAVE - 0.45, zg + AUTO_EAVE, hx + 0.15, 0.14, trim)
    for i in range(n_bays):
        u0, u1 = -hx + i * bay + 0.3, -hx + (i + 1) * bay - 0.3
        um = 0.5 * (u0 + u1)
        # upper level: window under a concrete sunshade, small clerestory window above
        face_quad(um - 1.0, um + 1.0, zg + 6.2, zg + 8.0, glass)
        box(um, -hy - 0.35, zg + 8.15, zg + 8.3, 1.25, 0.35, _rgba(AUTO_WALL))
        face_quad(um - 0.8, um + 0.8, zg + 9.3, zg + 10.0, glass)
        face_quad(um - 1.0, um + 1.0, zg + 6.2, zg + 8.0, glass, side=1)  # plain back face: same window rows
        face_quad(um - 0.8, um + 0.8, zg + 9.3, zg + 10.0, glass, side=1)
        # ground floor at the west end: two roller shutters, then the timber door
        if i < 2:
            face_quad(u0 + 0.2, u1 - 0.2, zg + 0.1, zg + 3.9, _rgba(AUTO_SHUTTER))
            box(um, -hy - 0.12, zg + 3.9, zg + 4.2, 0.5 * (u1 - u0), 0.12, _rgba(AUTO_SHUTTER))
        elif i == 2:
            face_quad(um - 0.6, um + 0.6, zg + 0.1, zg + 2.5, _rgba(AUTO_DOOR))
    # name board on the floor band, a bay east of the door
    sign_bay = min(3, n_bays - 1)
    sm = -hx + (sign_bay + 0.5) * bay
    face_quad(sm - 1.7, sm + 1.7, zg + 5.15, zg + 5.95, _rgba(AUTO_SIGN), proud=0.13)
    # grey paver forecourt along the facade
    box(0.0, -hy - 0.5 * AUTO_FORECOURT_D, z_bot + 0.6, zg + 0.06, hx + 1.5, 0.5 * AUTO_FORECOURT_D, _rgba(AUTO_PAVERS))
    _automotive_entrance(bm, col, terrain, offset_xyz, cx, cy, hy, rot, zg)
    return verts


def _automotive_entrance(bm: bmesh.types.BMesh, col: Any, terrain: Any, offset_xyz: tuple[float, float, float],
                         cx: float, cy: float, hy: float, rot: float, z_court: float) -> None:
    """Paver access road from Fabrication Workshop Rd to the forecourt, stone walls and the AARTC sign."""
    from .vasishta_hero import _FONT

    ox, oy, oz = offset_xyz
    font = {**_FONT, **_SIGN_FONT}

    def w(u: float, v: float) -> tuple[float, float]:
        return local_to_world_2d(cx, cy, u, v, rot)

    def vert(u: float, v: float, z: float) -> Any:
        x, y = w(u, v)
        return bm.verts.new((x - ox, y - oy, z - oz))

    def ground(u: float, v: float) -> float:
        return terrain.sample(*w(u, v))

    def box(u: float, v: float, z0: float, z1: float, bhx: float, bhy: float, c: Any, top: Any = None) -> None:
        bx, by = w(u, v)
        add_box_vc(bm, col, bx, by, z0, z1, bhx, bhy, c, top or c, rot_rad=rot, offset_xyz=offset_xyz)

    # paver access road, draped in strips (lifted clear of the terrain), meeting the forecourt level at the top
    pav, edge = _rgba(AUTO_PAVERS), _rgba("#7E7B75")
    u0, u1 = AUTO_ACCESS_X - AUTO_ACCESS_HW, AUTO_ACCESS_X + AUTO_ACCESS_HW
    v_top = -hy - AUTO_FORECOURT_D + 0.3
    n = max(2, round((v_top - AUTO_ROAD_Y) / 5.0))
    vs = [AUTO_ROAD_Y + (v_top - AUTO_ROAD_Y) * i / n for i in range(n + 1)]
    zl = [ground(u0, v) + 0.25 for v in vs]
    zr = [ground(u1, v) + 0.25 for v in vs]
    zl[-1] = zr[-1] = max(z_court + 0.07, zl[-1], zr[-1])
    for i in range(n):
        a, b, c, d = vert(u0, vs[i], zl[i]), vert(u1, vs[i], zr[i]), vert(u1, vs[i + 1], zr[i + 1]), vert(u0, vs[i + 1], zl[i + 1])
        add_quad_vc(bm, col, a, b, c, d, pav)
        for uu, zz, flip in ((u0, zl, True), (u1, zr, False)):
            p0, p1 = vert(uu, vs[i], zz[i] - 0.7), vert(uu, vs[i + 1], zz[i + 1] - 0.7)
            q0, q1 = vert(uu, vs[i], zz[i]), vert(uu, vs[i + 1], zz[i + 1])
            if flip:
                add_quad_vc(bm, col, p1, p0, q0, q1, edge)
            else:
                add_quad_vc(bm, col, p0, p1, q1, q0, edge)

    # low grey stone compound walls either side of the mouth, along the road, with short returns up the drive
    stone, cap = _rgba(AUTO_STONE), _rgba(AUTO_STONE_CAP)
    vw = AUTO_ROAD_Y + 1.6
    for sgn in (-1.0, 1.0):
        ue = AUTO_ACCESS_X + sgn * (AUTO_ACCESS_HW + 0.5)
        um = ue + sgn * AUTO_WALL_LEN / 2
        zg = min(ground(ue, vw), ground(ue + sgn * AUTO_WALL_LEN, vw))
        box(um, vw, zg - 0.5, zg + AUTO_WALL_H, AUTO_WALL_LEN / 2, 0.22, stone, cap)
        zr2 = min(ground(ue, vw), ground(ue, vw + 5.0))
        box(ue, vw + 2.5, zr2 - 0.5, zr2 + AUTO_WALL_H, 0.22, 2.5, stone, cap)

    # sign post on the west corner: red AARTC board with an up arrow, PROJECT OFFICE board under it
    su, sv = AUTO_ACCESS_X - AUTO_ACCESS_HW - 1.6, AUTO_ROAD_Y + 0.9
    zs = ground(su, sv)
    post = _rgba("#2B2D30")
    for du in (-0.7, 0.7):
        box(su + du, sv, zs - 0.3, zs + 2.75, 0.04, 0.04, post)
    red, white = _rgba(AUTO_SIGN_RED), _rgba(AUTO_SIGN_WHITE)
    box(su, sv - 0.06, zs + 2.0, zs + 2.75, 1.05, 0.03, red)
    box(su, sv - 0.06, zs + 1.42, zs + 1.92, 0.88, 0.03, red)

    def text(t: str, z0: float, z1: float, u_mid: float) -> None:
        px = (z1 - z0) / 7.0
        cols = len(t) * 6 - 1
        ustart = u_mid - cols * px / 2.0
        v = sv - 0.1
        for i, ch in enumerate(t):
            for r, row in enumerate(font[ch]):
                c = 0
                while c < 5:
                    if row[c] != "1":
                        c += 1
                        continue
                    e = c
                    while e < 5 and row[e] == "1":
                        e += 1
                    ua, ub = ustart + (i * 6 + c) * px, ustart + (i * 6 + e) * px
                    zt = z1 - r * px
                    q = [vert(ua, v, zt - px), vert(ub, v, zt - px), vert(ub, v, zt), vert(ua, v, zt)]
                    add_quad_vc(bm, col, q[0], q[1], q[2], q[3], white)  # faces the road (-y)
                    c = e

    text("AARTC^", zs + 2.2, zs + 2.56, su)
    text("PROJECT OFFICE", zs + 1.66, zs + 1.79, su)
    text(">", zs + 1.48, zs + 1.6, su)


def append_water_tank(bm: Any, col: Any, x: float, y: float, z: float, offset_xyz: tuple[float, float, float]) -> None:
    """Black rooftop Sintex-style water tank."""
    add_cylinder_vc(bm, col, x, y, z, z + 1.6, 0.85, 0.85, 8, _rgba("#2B2D2F"), _rgba("#3A3D40"), offset_xyz=offset_xyz)
