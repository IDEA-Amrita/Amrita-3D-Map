"""Academic Block 1 (AB-1, Amrita School of Engineering): top-view-traced X/diamond plan with two triangular courts,
photo-matched South entrance tower (twin column pairs, glass top floor, terracotta hipped roof + front gable),
drive-through porte-cochere with roof terrace, rooftop solar rows / stair rooms, plus the scalloped front plaza,
Lotus fountain roundabout and the West parking lot."""

from __future__ import annotations

import math
from typing import Any

import bmesh

try:
    from .. import terrain_utils
except ImportError:
    import terrain_utils

from .saraswati_statue import append_saraswati_statue
from .geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_glass_panel,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# ---------------------------------------------------------------------------------------------------------------
# Plan. Traced from the Google top view (pipeline/refs/ab1_top_google.webp), registered to world metres on the
# fountain centre + Esri imagery (ground features agree with the OSM path network). Both images lean: roofs read
# ~(-5.5 m, +4.0 m) away from their bases (east-end and south facades are visible), so the roof trace was shifted
# by (+5.5, -4.0) to get the ground footprint. The building is axis-aligned (spine N-S, W/E arms E-W).
#
#   - W arm (long) and E arm (shorter, ~12 m further North) run E-W.
#   - NW and NE arms meet at the North hub; two diagonal wings drop from the hub to the W/E arms and two more run
#     from the W/E arms down to the entrance tower, forming a diamond split by the N-S spine into two courts.
#   - Front (marked top view pipeline/refs/ab1_top_marked_front.webp, red line): the SW and SE wings end in
#     square-cut faces with pointed corners at (222.7,-271.4) / (271.2,-267.5); each end face runs back to the tower,
#     leaving ~6 m of the tower's side walls exposed. Tower 28.4 m wide, side-bay front y=-268.4, central block a
#     further 2.6 m forward (y=-271.0); porte-cochere from the central block to y=-285.3.
# ---------------------------------------------------------------------------------------------------------------
AB1_OUTER: tuple[tuple[float, float], ...] = (
    # tower: only the middle reaches the front line, the open verandas wrap both front corners
    (252.8, -268.4), (240.8, -268.4), (240.8, -265.0), (235.4, -265.0), (235.4, -262.0), (232.6, -262.0), (222.7, -271.4), (202.1, -255.3), (178.5, -255.3),
    (178.5, -242.6), (200.5, -242.6), (222.2, -214.6), (211.3, -204.7), (220.5, -194.5), (239.7, -211.7),
    (260.2, -191.2), (269.8, -200.8), (257.9, -212.7), (283.6, -230.8), (309.8, -230.8), (309.8, -243.5),
    (292.5, -243.5), (282.9, -253.2), (271.2, -267.5), (261.0, -262.4), (258.2, -262.4),
    (258.2, -265.0), (252.8, -265.0),
)
AB1_COURTS: tuple[tuple[tuple[float, float], ...], ...] = (
    ((232.5, -223.8), (214.0, -247.8), (228.3, -258.0), (235.3, -258.0), (235.3, -226.3)),  # West court
    ((253.0, -225.4), (253.0, -258.0), (273.0, -239.5)),  # East court
)

# Entrance axis: tower, porte-cochere, fountain and entry road line up (front photo)
AB1_AXIS_X = 246.8
AB1_TOWER_FRONT_Y = -268.4  # side-bay front / twin-column line
AB1_TOWER_HX = 14.2
AB1_TOWER_SIDE_BACK_Y = (-262.0, -262.4)  # where the SW / SE wing end faces meet the tower's West / East walls
AB1_VERANDA_BACK_Y = -265.0  # rear wall of the open front verandas
AB1_CENTRAL_HX = 6.0
AB1_CENTRAL_FRONT_Y = -271.0

# Porte-cochere (drive-under canopy with roof terrace), ground-level extents
AB1_PORTE_HX = 8.6
AB1_PORTE_Y0 = AB1_CENTRAL_FRONT_Y  # attaches to the tower's projecting central block
AB1_PORTE_Y1 = -285.3
AB1_PORTE_WHITE_Y = -277.0  # top view: grey terrace behind, white roof slab in front of this line
AB1_PORTE_ROOF_OFFSET = 5.925  # canopy top slab height above raw terrain at (ax, py1 + 1.0)

# Approach road, flat roundabout plateau, and porte-cochere terrain grading live in `terrain_utils`
# so `build_scene.py`, `merge_roads.py`, and `build_graph.py` share the exact same profile without
# importing `bmesh`. The portico drop-off pad (`PORCH_LEVEL_XY`), roundabout driveway, and Saraswati
# fountain all share one strictly horizontal plateau elevation, while the South approach stem climbs
# smoothly uphill from the lower main campus road junction (`y = -367`).
PORCH_LEVEL_XY = terrain_utils.AB1_PORCH_LEVEL_XY
PORCH_GRADE_BBOX = terrain_utils.AB1_GRADE_BBOX


def porch_grade(x: float, y: float, level: float, junction_z: float) -> tuple[float, float]:
    """Delegate AB-1 approach ramp + flat roundabout plateau grading to `terrain_utils`."""
    return terrain_utils.ab1_approach_plateau_grade(x, y, level, junction_z)


# Lotus fountain roundabout centre (Google + Esri agree to ~0.6 m)
AB1_FOUNTAIN_CX = 249.5
AB1_FOUNTAIN_CY = -302.7

# Terrain-hugging paved parking lot west of AB-1 NW wing (replacing 2 stray Overture sheds)
AB1_PARKING_CX = 184.5
AB1_PARKING_CY = -210.5
AB1_PARKING_HX = 15.0
AB1_PARKING_HY = 17.5
AB1_PARKING_ROT = 0.082  # +4.7 deg parallel to Ettimadai Road

# Wing centrelines (ground coords) used to lay rooftop solar rows along the diagonal wings
_NW_ARM = ((215.9, -199.6), (242.0, -223.0))
_NE_ARM = ((265.0, -196.0), (240.0, -221.0))
_L_DIAG = ((203.5, -250.0), (234.5, -210.0))
_SW_WING = ((204.5, -249.0), (239.5, -274.0))
_SE_WING_ROT = math.atan2(0.678, 0.735)


def _signed_area(ring: list[tuple[float, float]]) -> float:
    return 0.5 * sum(
        ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring))
    )


def _oriented(ring: tuple[tuple[float, float], ...], ccw: bool) -> list[tuple[float, float]]:
    pts = list(ring)
    if (_signed_area(pts) > 0.0) != ccw:
        pts.reverse()
    return pts


def normalize_ab1_footprint_rings(
    outer_ring: list[tuple[float, float]],
) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Replace the coarse OSM AB-1 outline with the traced plan: CCW outer ring + the two open triangular courts.
    Returns ([outer_ccw, *holes_cw], holes_ccw)."""
    del outer_ring
    outer = _oriented(AB1_OUTER, ccw=True)
    holes_ccw = [_oriented(c, ccw=True) for c in AB1_COURTS]
    return ([outer] + [list(reversed(h)) for h in holes_ccw], holes_ccw)


def get_ab1_plaza_ring() -> list[tuple[float, float]]:
    """CCW polygon of AB-1's scalloped asphalt forecourt + straight South entry road, traced from the top view."""
    return list(terrain_utils.AB1_PLAZA_RING)


def _lerp(p0: tuple[float, float], p1: tuple[float, float], t: float) -> tuple[float, float]:
    return (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)


def _append_sign_text(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    text: str,
    size: float,
    cx: float,
    y_front: float,
    zc: float,
    rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
) -> None:
    """Real lettering for the porte fascia: Blender text curve -> mesh, stood up on the South-facing fascia."""
    import bpy

    ox, oy, oz = offset_xyz
    cu = bpy.data.curves.new("ab1_sign_tmp", "FONT")
    cu.body = text
    cu.size = size
    cu.resolution_u = 2
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_word = 1.6
    ob = bpy.data.objects.new("ab1_sign_tmp", cu)
    bpy.context.scene.collection.objects.link(ob)
    try:
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        me.calc_loop_triangles()
        # text space (x right, y up, normal +z) -> world (x, -z, y): proper rotation, normal faces South (-Y)
        vmap = [bm.verts.new((cx + v.co.x - ox, y_front - v.co.z - oy, zc + v.co.y - oz)) for v in me.vertices]
        for lt in me.loop_triangles:
            i0, i1, i2 = lt.vertices
            if lt.normal.z < 0.0:
                i1, i2 = i2, i1
            add_tri_vc(bm, col_layer, (vmap[i0], vmap[i1], vmap[i2]), rgba)
        ev.to_mesh_clear()
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)


def ab1_front_tree_spots() -> list[tuple[float, float, int, tuple[float, float]]]:
    """World (x, y, tree_type, scale_range) for AB-1's hand-placed front landscaping (0 = palm, 1 = canopy/shrub),
    read from the aerial photos: palms framing the fountain, the round lime-green bush of the East garden and the
    tall tree in front of the SE wing. Low shrubs are modelled in `heroes/ab1_garden.py`."""
    return [
        (235.8, -326.5, 0, (0.95, 1.05)),  # palms just in front of the fountain, either side of the entry road
        (263.0, -326.0, 0, (0.95, 1.05)),
        (278.0, -287.5, 1, (0.62, 0.70)),  # big round bush, East garden
        (277.0, -279.0, 1, (0.55, 0.62)),  # tall tree in front of the SE wing next to the tower
    ]


def append_ab1_hero_details(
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
    """Photo-matched entrance tower + porte-cochere, rooftop solar rows, stair rooms, tanks and roof membrane."""
    ox, oy, oz = offset_xyz
    ax, fy = AB1_AXIS_X, AB1_TOWER_FRONT_Y
    step = max(2.6, (z_eave - z_plinth) / 4.0)

    def fl(k: int) -> float:
        return z_plinth + k * step

    c_white = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_white"])
    c_cream = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_recess = srgb_hex_to_linear_rgba("#353A41")
    c_glass = srgb_hex_to_linear_rgba("#2C3946")
    c_glass_blue = srgb_hex_to_linear_rgba("#4D6E8E")
    c_window_brown = srgb_hex_to_linear_rgba("#5B4A3E")
    c_pillar = srgb_hex_to_linear_rgba("#2B2826")
    c_soffit = srgb_hex_to_linear_rgba("#2F3135")
    c_terrace = srgb_hex_to_linear_rgba("#8F8C86")
    c_roof_white = srgb_hex_to_linear_rgba("#DAD6CD")
    c_letter = srgb_hex_to_linear_rgba("#454950")
    c_step = srgb_hex_to_linear_rgba("#B9B2A6")
    c_tile = srgb_hex_to_linear_rgba("#EDB4AC")
    c_tile_dark = srgb_hex_to_linear_rgba("#E6AAA1")
    c_shade = srgb_hex_to_linear_rgba("#CBC4B8")
    c_wood = srgb_hex_to_linear_rgba("#C09468")
    c_pane = srgb_hex_to_linear_rgba("#8FA3A8")
    c_moulding = srgb_hex_to_linear_rgba("#DDD8CC")
    c_emblem = srgb_hex_to_linear_rgba("#CFC4AE")
    c_hedge = srgb_hex_to_linear_rgba("#3E7231")
    c_hedge_top = srgb_hex_to_linear_rgba("#5E8A3A")
    c_solar = srgb_hex_to_linear_rgba("#273A55")
    c_solar_frame = srgb_hex_to_linear_rgba("#8C949C")
    c_membrane = srgb_hex_to_linear_rgba("#767A80")
    c_tank = srgb_hex_to_linear_rgba("#E6E3DC")
    c_hatch = srgb_hex_to_linear_rgba("#8A5B45")

    def box(cx: float, cy: float, z0: float, z1: float, hx: float, hy: float, wall: Any, cap: Any = None,
            rot: float = 0.0, bottom: bool = False) -> None:
        add_box_vc(bm, col_layer, cx, cy, z0, z1, hx, hy, wall, cap, rot_rad=rot, emit_bottom=bottom,
                   offset_xyz=offset_xyz)

    def column(cx: float, cy: float, z1: float, z_floor: float | None = None) -> None:
        """Round white column on a square pedestal (front photo: twin round columns with plinth blocks)."""
        g = max(terrain.sample(cx, cy), z_floor) if z_floor is not None else terrain.sample(cx, cy)
        box(cx, cy, g - 1.5, max(g + 1.05, z_plinth + 0.6), 0.42, 0.42, c_white)
        add_cylinder_vc(bm, col_layer, cx, cy, g + 1.00, z1, 0.29, 0.29, 10, c_white, None, offset_xyz=offset_xyz)

    def balustrade(p0: tuple[float, float], p1: tuple[float, float], z0: float, n: tuple[float, float],
                   h: float = 0.95, spacing: float = 0.42) -> None:
        """White balustrade: plinth, handrail and outward-facing balusters (seen against the dark veranda)."""
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy)
        rot = math.atan2(dy, dx)
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        box(mx, my, z0, z0 + 0.16, 0.5 * ln, 0.10, c_white, rot=rot)
        box(mx, my, z0 + h - 0.12, z0 + h, 0.5 * ln + 0.03, 0.12, c_white, rot=rot)
        rx, ry = -n[1], n[0]
        cnt = max(2, int(ln / spacing))
        for i in range(cnt):
            d = (i + 0.5) * ln / cnt
            bx, by = p0[0] + dx / ln * d, p0[1] + dy / ln * d
            pl = (bx - rx * 0.06 - ox, by - ry * 0.06 - oy)
            pr = (bx + rx * 0.06 - ox, by + ry * 0.06 - oy)
            za, zb = z0 + 0.16 - oz, z0 + h - 0.12 - oz
            add_quad_vc(bm, col_layer, bm.verts.new((*pl, za)), bm.verts.new((*pr, za)),
                        bm.verts.new((*pr, zb)), bm.verts.new((*pl, zb)), c_white)

    def slope(e0: Any, e1: Any, r1: Any, r0: Any, courses: int = 9) -> None:
        """Roof plane from eave e0->e1 up to ridge r0->r1, laid in alternating tile courses."""
        def at(p: Any, q: Any, t: float) -> Any:
            return bm.verts.new(tuple(p[k] + (q[k] - p[k]) * t - (ox, oy, oz)[k] for k in range(3)))

        for i in range(courses):
            t0, t1 = i / courses, (i + 1) / courses
            tone = c_tile_dark if i % 2 else c_tile
            if i == courses - 1 and math.dist(r0, r1) < 0.01:
                add_tri_vc(bm, col_layer, (at(e0, r0, t0), at(e1, r1, t0), at(r0, r0, 0.0)), tone)
            else:
                add_quad_vc(bm, col_layer, at(e0, r0, t0), at(e1, r1, t0), at(e1, r1, t1), at(e0, r0, t1), tone)

    def post(cx: float, cy: float, z0: float, z1: float, radius: float = 0.24) -> None:
        """Round veranda post with a square base and capital."""
        box(cx, cy, z0, z0 + 0.24, radius + 0.1, radius + 0.1, c_white)
        add_cylinder_vc(bm, col_layer, cx, cy, z0 + 0.24, z1 - 0.22, radius, radius * 0.9, 8, c_white, None,
                        offset_xyz=offset_xyz)
        box(cx, cy, z1 - 0.22, z1, radius + 0.12, radius + 0.12, c_white)

    # ---------------- Entrance tower (marked top view: side bays at fy, central block 2.6 m further) --------------
    hw = AB1_TOWER_HX
    chx = AB1_CENTRAL_HX
    cb = AB1_CENTRAL_FRONT_Y  # central block front face
    pair_c = hw - 0.70  # centre of each twin-column pair
    bay_c, bay_h = 0.5 * (chx + pair_c - 0.45), 0.5 * (pair_c - 0.45 - chx)

    z_drive = terrain.sample(ax, AB1_PORTE_Y1 + 1.0) + 0.235  # exact AB-1 asphalt plaza elevation
    # a) Twin round columns at both front corners + a round column at the back of each exposed side wall
    for s, back_y in ((-1.0, AB1_TOWER_SIDE_BACK_Y[0]), (1.0, AB1_TOWER_SIDE_BACK_Y[1])):
        for cxo in (pair_c - 0.45, pair_c + 0.45):
            column(ax + s * cxo, fy - 0.45, z_eave + 0.05, z_floor=z_drive)
        for k in (1, 2, 3):
            box(ax + s * pair_c, fy - 0.45, fl(k) - 0.22, fl(k) + 0.10, 0.86, 0.40, c_white)
        box(ax + s * pair_c, fy - 0.45, z_eave - 0.55, z_eave - 0.20, 0.92, 0.46, c_white)
        column(ax + s * (hw - 0.25), back_y - 0.55, z_eave + 0.05, z_floor=z_drive)

    # b, c) Open verandas wrapping both front corners: real floors, shaded rear walls with doors, balustrades
    vb = AB1_VERANDA_BACK_Y
    for s, back_y in ((-1.0, AB1_TOWER_SIDE_BACK_Y[0]), (1.0, AB1_TOWER_SIDE_BACK_Y[1])):
        xf = ax + s * hw
        floor_cx, floor_hx = ax + s * 0.5 * (chx + hw + 0.3), 0.5 * (hw + 0.3 - chx)
        floor_cy, floor_hy = 0.5 * (back_y + fy - 0.5), 0.5 * (back_y - fy + 0.5)
        box(floor_cx, floor_cy, terrain.sample(floor_cx, fy) - 1.2, z_plinth, floor_hx, floor_hy, c_step)
        for k in (1, 2, 3):
            box(floor_cx, floor_cy, fl(k) - 0.26, fl(k), floor_hx, floor_hy, c_white, bottom=True)
            balustrade((ax + s * (chx + 0.2), fy - 0.36), (ax + s * (pair_c - 0.55), fy - 0.36), fl(k), (0.0, -1.0))
            balustrade((xf + s * 0.16, back_y - 1.05), (xf + s * 0.16, fy - 0.95), fl(k), (s, 0.0))
        for k in range(4):
            top = (fl(k + 1) if k < 3 else z_eave) - 0.26
            box(ax + s * 8.7, vb - 0.03, fl(k) + 0.02, top, 2.7, 0.04, c_shade)
            box(ax + s * 11.44, 0.5 * (vb + back_y), fl(k) + 0.02, top, 0.04, 0.5 * (back_y - vb), c_shade)
            box(ax + s * 7.4, vb - 0.09, fl(k) + 0.02, fl(k) + 2.2, 0.55, 0.04, c_window_brown)
            box(ax + s * 9.9, vb - 0.09, fl(k) + 0.95, fl(k) + 2.2, 0.95, 0.04, c_glass)

    # d) Projecting central block: Floor 3 glass wall, Floor 2 wide 2-pane window, Floor 1 blue gridded window above the
    #    porte terrace, ground-floor glazed lobby behind the dark pillars, balcony slabs across the bays
    box(ax, 0.5 * (fy + cb), z_plinth, z_eave, chx, 0.5 * (fy - cb), c_white)
    for s in (-1.0, 1.0):  # shaded side openings of the projecting block
        box(ax + s * (chx + 0.06), 0.5 * (fy + cb), z_plinth + 0.3, z_eave - 0.12, 0.07, 0.5 * (fy - cb) - 0.45, c_shade)
    # Floor 3: full-width gridded glass wall between round posts, opening wooden sashes in the bottom row
    g3_z0, g3_z1 = fl(3) + 0.12, z_eave - 0.12
    glass_hx = chx - 0.05
    box(ax, cb - 0.03, g3_z0, g3_z1, glass_hx, 0.05, c_pane)
    add_glass_panel(win_lit_bm, ax, cb - 0.10, g3_z0 + 0.05, g3_z1 - 0.05, glass_hx - 0.1, 0.0, facing_south=True)
    for i in range(13):
        box(ax - glass_hx + i * glass_hx / 6.0, cb - 0.12, g3_z0, g3_z1, 0.04, 0.06, c_moulding)
    for t in (0.0, 0.34, 0.67, 1.0):
        zt = g3_z0 + t * (g3_z1 - g3_z0)
        box(ax, cb - 0.12, zt - 0.04, zt + 0.04, glass_hx, 0.06, c_moulding)
    for mx in (-1.5, -0.5, 0.5, 1.5):
        box(ax + mx, cb - 0.13, g3_z0 + 0.05, g3_z0 + 0.95, 0.42, 0.05, c_wood)

    # Floor 2: wide wooden-gridded window in a white moulded surround
    w2_z0, w2_z1 = fl(2) + 0.85, fl(2) + 2.65
    box(ax, cb - 0.03, w2_z0 - 0.3, w2_z1 + 0.3, 4.05, 0.08, c_moulding)
    box(ax, cb - 0.08, w2_z0, w2_z1, 3.65, 0.06, c_glass_blue)
    add_glass_panel(win_dark_bm, ax, cb - 0.16, w2_z0 + 0.05, w2_z1 - 0.05, 3.55, 0.0, facing_south=True)
    for mx in (-3.6, -3.0, -2.4, -1.8, 1.8, 2.4, 3.0, 3.6):
        box(ax + mx, cb - 0.18, w2_z0, w2_z1, 0.045, 0.05, c_wood)
    for zt in (w2_z0 + 0.04, w2_z1 - 0.04):
        box(ax, cb - 0.18, zt - 0.05, zt + 0.05, 3.65, 0.05, c_wood)
    for s in (-1.0, 1.0):
        for t in (0.34, 0.67):
            zt = w2_z0 + t * (w2_z1 - w2_z0)
            box(ax + s * 2.7, cb - 0.18, zt - 0.03, zt + 0.03, 0.9, 0.05, c_wood)
    box(ax, cb - 0.12, w2_z0 - 0.42, w2_z0 - 0.28, 4.25, 0.16, c_white)

    slab_front = cb - 0.3
    for k in (2, 3):
        box(ax, 0.5 * (fy + slab_front), fl(k) - 0.45, fl(k) + 0.05, 8.6, 0.5 * (fy - slab_front), c_white, bottom=True)
        for s in (-1.0, 1.0):  # railings on the balcony parts of the slabs either side of the central block
            balustrade((ax + s * (chx + 0.15), slab_front + 0.12), (ax + s * 8.5, slab_front + 0.12), fl(k) + 0.05,
                       (0.0, -1.0), spacing=0.5)
    # Posts at the balcony corners and beside the glass wall
    for s in (-1.0, 1.0):
        post(ax + s * 8.25, slab_front + 0.32, fl(2) + 0.05, fl(3) - 0.45)
        post(ax + s * 6.35, slab_front + 0.32, fl(2) + 0.05, fl(3) - 0.45)
        post(ax + s * 6.35, slab_front + 0.32, fl(3) + 0.05, z_top - 0.5)

    # ---------------- Porte-cochere (sign fascia, dark soffit + brackets, stepped granite podium & twin pillars) -
    py0, py1 = AB1_PORTE_Y0, AB1_PORTE_Y1
    py_c, py_h = 0.5 * (py0 + py1), 0.5 * (py0 - py1)
    g_raw = terrain.sample(ax, py1 + 1.0)
    z_drive = g_raw + 0.235
    z_podium = z_drive + 0.88
    pz0, pz1 = z_drive + 4.55, z_drive + 5.65  # white top slab cap lands at g_raw + AB1_PORTE_ROOF_OFFSET (5.925)

    c_granite_top = srgb_hex_to_linear_rgba("#CEC8BC")
    c_granite_curb = srgb_hex_to_linear_rgba("#ACA79E")
    c_granite_plinth = srgb_hex_to_linear_rgba("#9B958B")
    c_granite_pedestal = srgb_hex_to_linear_rgba("#B9B3A7")
    c_collar = srgb_hex_to_linear_rgba("#3E3B38")
    c_step_cheek = srgb_hex_to_linear_rgba("#DAD5CA")
    c_foyer_mullion = srgb_hex_to_linear_rgba("#4B3A2E")

    lob_z1 = max(z_podium + 1.8, min(pz0 - 0.45, z_plinth + 3.45))
    box(ax, cb - 0.03, z_podium, lob_z1, 4.6, 0.05, c_glass)
    add_glass_panel(win_lit_bm, ax, cb - 0.10, z_podium + 0.08, lob_z1 - 0.05, 4.5, 0.0, facing_south=True)
    for mx in (-2.3, -0.9, 0.9, 2.3):
        box(ax + mx, cb - 0.11, z_podium, lob_z1, 0.07, 0.07, c_foyer_mullion)

    # Porte canopy slab, parapet, ceiling beams, brackets & fascia text
    box(ax, py_c, pz0, pz1, AB1_PORTE_HX, py_h, c_white, c_terrace)
    wy0 = AB1_PORTE_WHITE_Y
    box(ax, 0.5 * (wy0 + py1) - 0.15, pz1, pz1 + 0.04, AB1_PORTE_HX - 0.3, 0.5 * (wy0 - py1) - 0.3, c_roof_white)
    box(ax, py_c, pz0 - 0.05, pz0, AB1_PORTE_HX - 0.15, py_h - 0.10, c_soffit, bottom=True)
    box(ax, py1 + 0.05, pz1 - 0.22, pz1 + 0.03, AB1_PORTE_HX + 0.12, 0.18, c_white)
    box(ax, py1 + 0.15, pz1, pz1 + 0.65, AB1_PORTE_HX, 0.15, c_white)
    for s in (-1.0, 1.0):
        box(ax + s * (AB1_PORTE_HX - 0.15), py_c, pz1, pz1 + 0.65, 0.15, py_h, c_white)
    box(ax, py1 + 0.55, pz0 - 0.50, pz0, AB1_PORTE_HX - 0.3, 0.28, c_soffit)
    for bxo in (-4.5, -1.5, 1.5, 4.5):
        box(ax + bxo, py_c, pz0 - 0.38, pz0, 0.16, py_h - 0.3, c_soffit)
    for i in range(9):
        box(ax - 4.8 + i * 1.2, py1 + 0.35, pz0 - 0.72, pz0 - 0.50, 0.11, 0.12, c_soffit)

    # Raised granite porch podium + 4 ceremonial steps
    box(ax, -272.4, z_drive - 0.6, z_podium, 7.6, 1.80, c_granite_plinth, c_granite_top)
    box(ax, -269.2, z_drive - 0.6, z_drive + 0.72, 14.5, 1.40, c_granite_plinth, c_granite_top)
    for si in range(4):
        step_y = -275.6 + si * 0.40
        step_z = z_drive + (si + 1) * 0.22
        box(ax, step_y, z_drive - 0.3, step_z, 4.6, 0.22, c_step, c_granite_top)
    for sx_c in (-4.85, 4.85):
        box(ax + sx_c, -275.0, z_drive - 0.3, z_podium + 0.07, 0.24, 0.90, c_step_cheek, c_step_cheek)

    # Twin dark-granite front pillars seated on stepped pedestals + rear pillars seated cleanly on podium
    for s in (-1.0, 1.0):
        for cxo in (5.45, 6.60):
            px = ax + s * cxo
            box(px, py1 + 0.95, z_drive - 0.5, z_drive + 0.42, 0.36, 0.36, c_granite_pedestal, c_granite_top)
            box(px, py1 + 0.95, z_drive + 0.42, z_drive + 0.52, 0.31, 0.31, c_collar, c_collar)
            box(px, py1 + 0.95, z_drive + 0.52, pz0 - 0.45, 0.26, 0.26, c_pillar, c_pillar)
            # Rear pair seated on the raised lobby podium flanking the entrance steps (unobstructed E-W drive lane)
            box(px, -273.6, z_podium - 0.1, z_podium + 0.32, 0.34, 0.34, c_granite_pedestal, c_granite_top)
            box(px, -273.6, z_podium + 0.32, pz0 - 0.45, 0.26, 0.26, c_pillar, c_pillar)
    # Single centered low granite-curbed planter strip cleanly between left/right front twin pillar pedestals
    box(ax, py1 + 0.95, z_drive - 0.2, z_drive + 0.34, 4.65, 0.38, c_granite_pedestal, c_granite_top)
    box(ax, py1 + 0.95, z_drive + 0.34, z_drive + 0.64, 4.50, 0.30, c_hedge, c_hedge_top)

    _append_sign_text(bm, col_layer, "AMRITA VISHWA VIDYAPEETHAM", 0.5, ax, py1 - 0.025, 0.5 * (pz0 + pz1) - 0.05,
                      c_letter, offset_xyz)

    # f) Low hedge/flower planters at the tower base either side of the porte (aerial photo)
    for s in (-1.0, 1.0):
        hx_c = ax + s * 10.4
        g = terrain.sample(hx_c, fy - 1.1)
        box(hx_c, fy - 1.1, g - 0.5, g + 0.55, 1.6, 0.5, c_hedge, c_hedge_top)

    # g) Salmon-tiled hipped roof over the tower, a second hip over the central block, and its small white dormer
    roof_y0, roof_y1 = -256.0, fy - 0.8
    roof_cy, roof_hy = 0.5 * (roof_y0 + roof_y1), 0.5 * (roof_y0 - roof_y1)
    ex, z_e, z_r, ridge = hw + 0.8, z_top - 0.05, z_top + 4.4, 8.6
    a0, a1, a2, a3 = (ax - ex, roof_y1, z_e), (ax + ex, roof_y1, z_e), (ax + ex, roof_y0, z_e), (ax - ex, roof_y0, z_e)
    r0, r1 = (ax - ridge, roof_cy, z_r), (ax + ridge, roof_cy, z_r)
    slope(a0, a1, r1, r0)
    slope(a1, a2, r1, r1)
    slope(a2, a3, r0, r1)
    slope(a3, a0, r0, r0)
    box(ax, roof_cy, z_top - 0.55, z_e, hw + 0.5, roof_hy - 0.2, c_white, bottom=True)
    box(ax, roof_cy, z_e - 0.12, z_e + 0.02, ex, roof_hy, c_white, bottom=True)

    fx_, front_y, back_y, apex_y, z_a = 7.8, cb - 1.0, -262.0, -267.4, z_top + 4.6
    b0, b1, b2, b3 = ((ax - fx_, front_y, z_e), (ax + fx_, front_y, z_e), (ax + fx_, back_y, z_e), (ax - fx_, back_y, z_e))
    apex, tail = (ax, apex_y, z_a), (ax, back_y, z_a)
    slope(b0, b1, apex, apex)
    slope(b1, b2, tail, apex)
    slope(b3, b0, apex, tail)
    box(ax, 0.5 * (front_y + fy), z_top - 0.55, z_e, fx_ - 0.35, 0.5 * (fy - front_y) - 0.3, c_white, bottom=True)
    box(ax, 0.5 * (front_y + fy), z_e - 0.12, z_e + 0.02, fx_, 0.5 * (fy - front_y), c_white, bottom=True)
    # dentils under both front eaves
    for i in range(31):
        dx = -fx_ + 0.3 + i * (2 * fx_ - 0.6) / 30
        box(ax + dx, front_y + 0.12, z_e - 0.3, z_e - 0.12, 0.09, 0.08, c_white)
    for s in (-1.0, 1.0):
        for i in range(14):
            box(ax + s * (fx_ + 0.3 + i * 0.5), roof_y1 + 0.12, z_e - 0.3, z_e - 0.12, 0.09, 0.08, c_white)

    def on_front(h: float) -> float:
        """y of the central front slope at height h above the eave."""
        return front_y + (apex_y - front_y) * h / (z_a - z_e)

    dorm_z0, dorm_z1, dorm_hx = 1.05, 2.75, 2.35
    dy_ = on_front(dorm_z0) - 0.15
    def dv(x: float, y: float, h: float) -> Any:
        return bm.verts.new((ax + x - ox, y - oy, z_e + h - oz))

    add_tri_vc(bm, col_layer, (dv(-dorm_hx, dy_, dorm_z0), dv(dorm_hx, dy_, dorm_z0), dv(0.0, dy_, dorm_z1)), c_white)
    add_tri_vc(bm, col_layer, (dv(-1.25, dy_ - 0.06, dorm_z0 + 0.22), dv(1.25, dy_ - 0.06, dorm_z0 + 0.22),
                               dv(0.0, dy_ - 0.06, dorm_z1 - 0.5)), c_emblem)
    box(ax, dy_ - 0.05, z_e + dorm_z0 - 0.12, z_e + dorm_z0 + 0.08, dorm_hx + 0.25, 0.14, c_white)
    for s in (-1.0, 1.0):
        roof_quad = [dv(s * (dorm_hx + 0.3), dy_ - 0.25, dorm_z0 - 0.1), dv(0.0, dy_ - 0.25, dorm_z1 + 0.12),
                     dv(0.0, on_front(dorm_z1 + 0.12), dorm_z1 + 0.12), dv(s * (dorm_hx + 0.3), on_front(dorm_z0 - 0.1), dorm_z0 - 0.1)]
        add_quad_vc(bm, col_layer, *(roof_quad if s < 0 else roof_quad[::-1]), c_tile)
        rake = [dv(s * (dorm_hx + 0.3), dy_ - 0.26, dorm_z0 - 0.1), dv(0.0, dy_ - 0.26, dorm_z1 + 0.12),
                dv(0.0, dy_ - 0.26, dorm_z1 - 0.16), dv(s * (dorm_hx - 0.1), dy_ - 0.26, dorm_z0 - 0.1)]
        add_quad_vc(bm, col_layer, *(rake if s > 0 else rake[::-1]), c_white)

    # Dark kalasam finials, three either side of the central roof
    c_finial = srgb_hex_to_linear_rgba("#4A3628")
    for t in (-8.4, -5.55, -2.7, 2.7, 5.55, 8.4):
        fx, fz = ax + t, z_r - 0.05
        for z0_, z1_, r0_, r1_ in ((0.0, 0.3, 0.16, 0.3), (0.3, 0.55, 0.3, 0.12), (0.55, 0.8, 0.22, 0.14), (0.8, 1.35, 0.12, 0.02)):
            add_cylinder_vc(bm, col_layer, fx, roof_cy, fz + z0_, fz + z1_, r0_, r1_, 6, c_finial, None,
                            offset_xyz=offset_xyz)

    # ---------------- Rooftop solar rows (layout read from the top view) ----------------
    z_s0, z_s1 = z_top - 0.05, z_top + 0.32

    def solar_row(cx: float, cy: float, hx: float, hy: float = 0.68) -> None:
        box(cx, cy, z_s0, z_s1, hx, hy, c_solar_frame, c_solar)

    for ry in (-244.6, -246.5, -248.4, -250.3, -252.2):  # W arm
        solar_row(193.5, ry, 12.0)
    for ry in (-233.0, -234.9, -236.8, -238.7, -240.6):  # E arm
        solar_row(297.5, ry, 11.0)
    for i in range(8):  # Spine: large field split into 8 blocks
        solar_row(244.2, -220.2 - i * 4.9, 7.0, 2.2)
    for ry in (-214.4, -216.4):  # Spine head at the North hub
        solar_row(245.0, ry, 5.3)
    # Diagonal wings: E-W rows stepping along the wing like a staircase (top view)
    for (p0, p1), t0, t1, hx in (
        (_NW_ARM, 0.30, 0.76, 3.7),
        (_NE_ARM, 0.36, 0.56, 3.7),
        (_L_DIAG, 0.26, 0.74, 3.5),
        (_SW_WING, 0.20, 0.58, 3.5),
    ):
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n_rows = max(2, int((t1 - t0) * seg_len / 2.45) + 1)
        for i in range(n_rows):
            solar_row(*_lerp(p0, p1, t0 + (t1 - t0) * i / (n_rows - 1)), hx, 0.82)

    # ---------------- Rooftop structures ----------------
    nw_rot = math.atan2(_NW_ARM[1][1] - _NW_ARM[0][1], _NW_ARM[1][0] - _NW_ARM[0][0])
    box(216.6, -202.6, z_top - 0.05, z_top + 2.6, 2.0, 1.7, c_cream, c_terrace, rot=nw_rot)  # NW arm stair room
    for tx, ty in ((253.2, -198.6), (255.6, -201.4), (259.0, -201.6)):  # NE arm tip tanks / vents
        add_cylinder_vc(bm, col_layer, tx, ty, z_top - 0.05, z_top + 1.1, 0.65, 0.65, 6, c_tank, c_terrace,
                        offset_xyz=offset_xyz)
    box(256.3, -218.6, z_top - 0.05, z_top + 2.3, 2.2, 1.6, c_cream, c_terrace)  # Hub lift/stair room
    for tx in (254.6, 258.0):
        add_cylinder_vc(bm, col_layer, tx, -216.2, z_top + 2.3, z_top + 3.4, 0.7, 0.7, 6, c_tank, c_tank,
                        offset_xyz=offset_xyz)
    box(251.4, -220.4, z_top - 0.05, z_top + 2.0, 1.3, 1.3, c_cream)  # Small tiled stair cabin beside the spine
    add_hipped_roof_vc(bm, col_layer, 251.4, -220.4, z_top + 2.0, z_top + 2.9, 1.55, 1.55, c_tile,
                       offset_xyz=offset_xyz)
    for hx_c, hy_c in ((277.0, -230.6), (269.6, -230.2)):  # Right diagonal roof hatches
        box(hx_c, hy_c, z_top - 0.05, z_top + 0.6, 0.8, 0.8, c_hatch)
    box(276.4, -248.2, z_top - 0.05, z_top + 0.06, 5.8, 4.2, c_membrane, rot=_SE_WING_ROT)  # SE wing dark membrane


def append_ab1_fountain_plaza(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
) -> None:
    """Curved flowerbed borders, lane dashes and the twin-ring fountain with the marble Saraswati of the AB-1 roundabout."""
    fx, fy = AB1_FOUNTAIN_CX, AB1_FOUNTAIN_CY

    c_white = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_white"])
    c_water = srgb_hex_to_linear_rgba("#8CD2E0")  # pale pool blue (owner's photo from the AB-1 roof)
    c_lawn = srgb_hex_to_linear_rgba("#86C03E")
    c_garden = srgb_hex_to_linear_rgba("#74B238")
    c_curb_stone = srgb_hex_to_linear_rgba("#DCD6CA")
    c_shrub = srgb_hex_to_linear_rgba("#5C9C30")

    def _emit_border_strip(
        p0: tuple[float, float],
        n0: tuple[float, float],
        p1: tuple[float, float],
        n1: tuple[float, float],
        off0: float,
        off1: float,
        z_off: float,
        rgba: tuple[float, float, float, float],
    ) -> None:
        a0 = (p0[0] + n0[0] * off0, p0[1] + n0[1] * off0)
        b0 = (p0[0] + n0[0] * off1, p0[1] + n0[1] * off1)
        a1 = (p1[0] + n1[0] * off0, p1[1] + n1[1] * off0)
        b1 = (p1[0] + n1[0] * off1, p1[1] + n1[1] * off1)
        va0 = bm.verts.new((a0[0], a0[1], terrain.sample(a0[0], a0[1]) + z_off))
        vb0 = bm.verts.new((b0[0], b0[1], terrain.sample(b0[0], b0[1]) + z_off))
        va1 = bm.verts.new((a1[0], a1[1], terrain.sample(a1[0], a1[1]) + z_off))
        vb1 = bm.verts.new((b1[0], b1[1], terrain.sample(b1[0], b1[1]) + z_off))
        cross = (b0[0] - a0[0]) * (b1[1] - a0[1]) - (b0[1] - a0[1]) * (b1[0] - a0[0])
        if cross >= 0.0:
            add_quad_vc(bm, col_layer, va0, vb0, vb1, va1, rgba)
        else:
            add_quad_vc(bm, col_layer, va0, va1, vb1, vb0, rgba)

    def _build_flower_border(raw_pts: list[tuple[float, float]], outward_sign: float, seed_base: int) -> None:
        del seed_base
        # Subdivide long segments (e.g. 48 m approach edges) so borders hug the uphill ramp smoothly
        pts: list[tuple[float, float]] = [raw_pts[0]]
        for a, b in zip(raw_pts, raw_pts[1:]):
            seg_len = math.hypot(b[0] - a[0], b[1] - a[1])
            steps = max(1, math.ceil(seg_len / 3.5))
            for s in range(1, steps + 1):
                t = s / steps
                pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))

        n = len(pts)
        seg_norms: list[tuple[float, float]] = []
        for i in range(n - 1):
            dx = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            d = max(1e-5, math.hypot(dx, dy))
            seg_norms.append((outward_sign * dy / d, outward_sign * (-dx) / d))
        v_norms: list[tuple[float, float]] = []
        for i in range(n):
            if i == 0:
                nx, ny = seg_norms[0]
            elif i == n - 1:
                nx, ny = seg_norms[-1]
            else:
                nx = seg_norms[i - 1][0] + seg_norms[i][0]
                ny = seg_norms[i - 1][1] + seg_norms[i][1]
            nl = max(1e-5, math.hypot(nx, ny))
            v_norms.append((nx / nl, ny / nl))

        for i in range(n - 1):
            _emit_border_strip(pts[i], v_norms[i], pts[i + 1], v_norms[i + 1], 0.0, 0.25, 0.275, c_curb_stone)
            _emit_border_strip(pts[i], v_norms[i], pts[i + 1], v_norms[i + 1], 0.22, 2.05, 0.255, c_garden)


    # 1. Flowerbed borders hugging the scalloped plaza edges (West: porte corner -> lobe -> entry road; East mirrored)
    ring = get_ab1_plaza_ring()
    west_edge = ring[14:] + [ring[0]]  # SW wing corner -> West lobe -> entry road
    east_edge = ring[1:11]  # entry road -> East lobe -> SE wing corner
    _build_flower_border(west_edge, outward_sign=1.0, seed_base=1)
    _build_flower_border(east_edge, outward_sign=1.0, seed_base=5)

    # 2. Dashed white lane markings: entry road centre line, roundabout ring and the two straight porte lanes
    def _emit_dash(dcx: float, dcy: float, hl: float, hw: float, drot: float) -> None:
        ca, sa = math.cos(drot), math.sin(drot)
        pts = [(dcx + lx * ca - ly * sa, dcy + lx * sa + ly * ca) for lx, ly in ((-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw))]
        vs = [bm.verts.new((px, py, terrain.sample(px, py) + 0.27)) for px, py in pts]
        add_quad_vc(bm, col_layer, vs[0], vs[1], vs[2], vs[3], c_white)

    entry_ang = math.atan2(43.0, -0.6)
    for k in range(7):
        t = k / 6.0
        _emit_dash(251.0 * (1.0 - t) + 250.4 * t, -362.0 * (1.0 - t) + -322.0 * t, 1.3, 0.13, entry_ang)

    ring_r = 13.4
    for k in range(18):
        ang = (2.0 * math.pi * k) / 18.0
        if math.sin(ang) > 0.62:  # leave the porte side open (lanes run straight up to the canopy there)
            continue
        _emit_dash(fx + ring_r * math.cos(ang), fy + ring_r * math.sin(ang), 1.05, 0.12, ang + 0.5 * math.pi)
    for lane_x in (235.4, 260.4):  # lane lines either side of the porte-cochere (marked top view)
        for step_y in (-274.5, -279.5, -284.5, -289.5, -294.5):
            _emit_dash(lane_x, step_y, 1.05, 0.12, 0.5 * math.pi)

    # 3. Fountain: outer white rim wall, lawn ring, inner white rim, water basin, Saraswati statue on a lotus.
    #    Seated strictly horizontal on the flat roundabout plateau (constant plateau Z, zero tilt).
    z_fountain_base = terrain.sample(fx, fy) + 0.06

    def pz(x: float, y: float, dz: float) -> float:
        del x, y
        return z_fountain_base + dz

    segs = 24

    def _ring_wall(r_in: float, r_out: float, d_in0: float, d_out0: float | None, d_top: float,
                   rgba: tuple[float, float, float, float], emit_inner: bool = True) -> None:
        for i in range(segs):
            a0 = (2.0 * math.pi * i) / segs
            a1 = (2.0 * math.pi * (i + 1)) / segs
            p_in0 = (fx + r_in * math.cos(a0), fy + r_in * math.sin(a0))
            p_in1 = (fx + r_in * math.cos(a1), fy + r_in * math.sin(a1))
            p_ou0 = (fx + r_out * math.cos(a0), fy + r_out * math.sin(a0))
            p_ou1 = (fx + r_out * math.cos(a1), fy + r_out * math.sin(a1))
            if d_out0 is None:  # outer face runs down into the terrain
                zb0, zb1 = terrain.sample(*p_ou0) - 0.45, terrain.sample(*p_ou1) - 0.45
            else:
                zb0, zb1 = pz(*p_ou0, d_out0), pz(*p_ou1, d_out0)
            vo0, vo1 = bm.verts.new((*p_ou0, zb0)), bm.verts.new((*p_ou1, zb1))
            ti0, ti1 = bm.verts.new((*p_in0, pz(*p_in0, d_top))), bm.verts.new((*p_in1, pz(*p_in1, d_top)))
            to0, to1 = bm.verts.new((*p_ou0, pz(*p_ou0, d_top))), bm.verts.new((*p_ou1, pz(*p_ou1, d_top)))
            add_quad_vc(bm, col_layer, vo0, vo1, to1, to0, rgba)
            add_quad_vc(bm, col_layer, to0, to1, ti1, ti0, rgba)
            if emit_inner:
                vi0, vi1 = bm.verts.new((*p_in0, pz(*p_in0, d_in0))), bm.verts.new((*p_in1, pz(*p_in1, d_in0)))
                add_quad_vc(bm, col_layer, vi1, vi0, ti0, ti1, rgba)

    _ring_wall(8.5, 9.3, 0.35, None, 1.05, c_white)  # outer rim wall (~1 m above the drive, close-up photo)
    _ring_wall(9.2, 9.42, 0.95, 0.95, 1.12, c_curb_stone, emit_inner=False)  # thin coping lip
    _ring_wall(7.4, 8.5, 0.40, 0.40, 0.62, c_lawn, emit_inner=False)
    _ring_wall(6.9, 7.4, 0.25, 0.62, 0.90, c_white)
    w_c = bm.verts.new((fx, fy, pz(fx, fy, 0.42)))
    w_ring = [
        bm.verts.new((fx + 6.95 * math.cos(2 * math.pi * i / segs), fy + 6.95 * math.sin(2 * math.pi * i / segs),
                      pz(fx + 6.95 * math.cos(2 * math.pi * i / segs), fy + 6.95 * math.sin(2 * math.pi * i / segs), 0.42)))
        for i in range(segs)
    ]
    for i in range(segs):
        add_tri_vc(bm, col_layer, (w_c, w_ring[i], w_ring[(i + 1) % segs]), c_water)

    # Small clipped shrubs on the lawn ring (seen just above the rim wall in the close-up photo)
    for i in range(12):
        a = (2.0 * math.pi * (i + 0.5)) / 12.0
        sx, sy = fx + 7.95 * math.cos(a), fy + 7.95 * math.sin(a)
        add_cylinder_vc(bm, col_layer, sx, sy, pz(sx, sy, 0.55), pz(sx, sy, 1.12), 0.38, 0.30, 5, c_shrub, c_garden)

    # Terracotta pots with arching spider plants ringing the base of the rim wall on the drive (close-up photo)
    c_pot = srgb_hex_to_linear_rgba("#7C4130")
    c_leaf = srgb_hex_to_linear_rgba("#8FB03C")
    c_leaf_back = srgb_hex_to_linear_rgba("#6F9330")
    for i in range(28):
        a = (2.0 * math.pi * i) / 28.0
        px, py = fx + 9.85 * math.cos(a), fy + 9.85 * math.sin(a)
        gz = terrain.sample(px, py) + 0.22
        add_cylinder_vc(bm, col_layer, px, py, gz - 0.12, gz + 0.48, 0.18, 0.25, 5, c_pot, None, rot_rad=a)
        for b in range(5):  # five leaf blades fanning up and out (front + back faces)
            ba = a + 0.4 + b * (2.0 * math.pi / 5.0)
            ca_, sa_ = math.cos(ba), math.sin(ba)
            q0 = bm.verts.new((px - 0.07 * sa_, py + 0.07 * ca_, gz + 0.45))
            q1 = bm.verts.new((px + 0.07 * sa_, py - 0.07 * ca_, gz + 0.45))
            tip = bm.verts.new((px + 0.52 * ca_, py + 0.52 * sa_, gz + 0.98 - 0.12 * (b % 2)))
            add_tri_vc(bm, col_layer, (q0, q1, tip), c_leaf)
            add_tri_vc(bm, col_layer, (q1, q0, tip), c_leaf_back)

    # Pedestal in the basin + white marble Saraswati on her lotus, facing the entry road
    z_stat = pz(fx, fy, 0.95)
    add_cylinder_vc(bm, col_layer, fx, fy, pz(fx, fy, -0.3), z_stat, 1.55, 1.50, 12, c_white, c_white)
    append_saraswati_statue(
        bm, col_layer, (fx, fy, z_stat),
        marble=srgb_hex_to_linear_rgba("#F3F1EC"),
        marble_shade=srgb_hex_to_linear_rgba("#DEDCD6"),
        scale=1.15,
    )


def append_ab1_parking_lot(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
) -> None:
    """Build terrain-hugging AB-1 west parking lot with asphalt deck, perimeter curbs, driveway & painted bays."""
    cx, cy = AB1_PARKING_CX, AB1_PARKING_CY
    hx, hy, rot = AB1_PARKING_HX, AB1_PARKING_HY, AB1_PARKING_ROT

    c_asphalt = srgb_hex_to_linear_rgba("#6E757E")
    c_curb = srgb_hex_to_linear_rgba("#D8D2C6")
    c_line = srgb_hex_to_linear_rgba("#F4F2EC")

    def _draped_grid(
        lx0: float,
        ly0: float,
        lx1: float,
        ly1: float,
        z_off: float,
        rgba: tuple[float, float, float, float],
        nx: int = 1,
        ny: int = 1,
    ) -> None:
        verts: list[list[bmesh.types.BMVert]] = []
        for iy in range(ny + 1):
            ly = ly0 + (ly1 - ly0) * (iy / ny)
            row: list[bmesh.types.BMVert] = []
            for ix in range(nx + 1):
                lx = lx0 + (lx1 - lx0) * (ix / nx)
                wx, wy = local_to_world_2d(cx, cy, lx, ly, rot)
                row.append(bm.verts.new((wx, wy, terrain.sample(wx, wy) + z_off)))
            verts.append(row)
        for iy in range(ny):
            for ix in range(nx):
                add_quad_vc(
                    bm,
                    col_layer,
                    verts[iy][ix],
                    verts[iy][ix + 1],
                    verts[iy + 1][ix + 1],
                    verts[iy + 1][ix],
                    rgba,
                )

    # 1. Sloped asphalt parking deck + West driveway apron connecting smoothly to Ettimadai Road
    _draped_grid(-hx, -hy, hx, hy, 0.16, c_asphalt, nx=6, ny=6)
    _draped_grid(-hx - 5.5, -5.0, -hx + 0.3, 5.0, 0.15, c_asphalt, nx=2, ny=2)

    # 2. Concrete perimeter curb border with 10m driveway entrance gap along West edge
    curb_w = 0.55
    _draped_grid(-hx, hy - curb_w, hx, hy, 0.24, c_curb, nx=6, ny=1)
    _draped_grid(-hx, -hy, hx, -hy + curb_w, 0.24, c_curb, nx=6, ny=1)
    _draped_grid(hx - curb_w, -hy, hx, hy, 0.24, c_curb, nx=1, ny=6)
    _draped_grid(-hx, -hy, -hx + curb_w, -5.0, 0.24, c_curb, nx=1, ny=3)
    _draped_grid(-hx, 5.0, -hx + curb_w, hy, 0.24, c_curb, nx=1, ny=3)

    # 3. Painted white bay lines (West row with driveway gap + East row) & center aisle dashes
    _draped_grid(-13.71, -hy + 1.2, -13.49, -5.2, 0.21, c_line, nx=1, ny=3)
    _draped_grid(-13.71, 5.2, -13.49, hy - 1.2, 0.21, c_line, nx=1, ny=3)
    _draped_grid(13.49, -hy + 1.2, 13.71, hy - 1.2, 0.21, c_line, nx=1, ny=6)

    for bi in range(10):
        ly_line = -15.3 + bi * 3.4
        _draped_grid(7.2, ly_line - 0.11, 13.6, ly_line + 0.11, 0.21, c_line, nx=2, ny=1)
        if abs(ly_line) > 5.2:
            _draped_grid(-13.6, ly_line - 0.11, -7.2, ly_line + 0.11, 0.21, c_line, nx=2, ny=1)

    for di in range(-2, 3):
        yc = di * 6.2
        _draped_grid(-0.11, yc - 1.3, 0.11, yc + 1.3, 0.21, c_line, nx=1, ny=1)
