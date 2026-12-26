"""Modular Hero landmark for Amrita Main Sports Ground (`way/528938316`, "Main Playground")
and the facing East Aerospace / Mechanical Lab Precinct (`Play Ground Rd`).

Surveyed from the owner's photos and video of 21 Dec 2026 and Google satellite view: track, goals and bare
earth are where the satellite shows them; the stands and walls are in `_main_ground_stands.py` and the south
side (pavilion, fence) in `main_ground_pavilion.py`. Colours are the dry season of the photos.

Generates the sunken turf and red-earth bowl, the athletics track with its north-west sprint chute, the two
football pitches' goals and the handball goals, the East labs frontage and the trees around the ground.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

import terrain_utils
from heroes import _main_ground_stands
from hero_models.geom_helpers import (
    add_box_vc,
    add_gabled_roof_vc,
    add_quad_vc,
    add_tri_vc,
    as_seen,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

HERO_PLAYGROUND_ID = "way/528938316"


def _seen(hex_color: str) -> Any:
    """Colour as it should look on the map (photos of 21 Dec 2026, dry season)."""
    return srgb_hex_to_linear_rgba(as_seen(hex_color))


# Track centre and long axis: the ground's own frame (see `terrain_utils.MG_*`)
TRACK_CENTER_X, TRACK_CENTER_Y = terrain_utils.MG_ORIGIN
TRACK_ROT_RAD = terrain_utils.MG_ROT_RAD

# The oval, traced on Google satellite view: its middle sits a little west and north of the frame origin
OVAL_U, OVAL_V = -2.0, 4.5
TRACK_HALF_STRAIGHT = 40.9
TRACK_INNER_RADIUS = 41.5
TRACK_WIDTH = 8.5
TRACK_OUTER_RADIUS = TRACK_INNER_RADIUS + TRACK_WIDTH
CHUTE_END_V = 101.0

# Goals, world (x, y) from satellite view
PITCH_GOALS = ((299.8, 59.0), (312.5, -38.8))  # inside the track
WEST_GOALS = ((213.0, 3.3), (223.6, -97.0))
HANDBALL_GOALS = ((232.0, 16.7), (243.0, -19.0))

# Bare red earth: (x, y, half width, half length)
EARTH_PATCHES = (
    (291.0, -16.0, 15.0, 9.0), (301.0, 38.0, 21.0, 10.0), (293.0, 76.0, 16.0, 10.0), (223.5, -47.0, 3.0, 19.0),
    (241.0, 3.0, 8.0, 17.0), (250.0, 80.0, 13.0, 21.0), (224.0, -92.0, 7.0, 5.0), (207.0, -60.0, 6.0, 14.0),
    (368.0, -72.0, 2.5, 7.0), (300.0, -80.5, 36.0, 1.6),
)

# Flat markings sit on a 5 cm ladder above the turf. Draco quantises GROUND_MainSports (~275 m across) to a
# ~3.3 cm grid, and layers closer than one grid step collapse onto the same height and z-fight ("blink")
# while the camera moves; they also need a few cm of depth-buffer separation at overview distances.
# Keep the ladder steps above the grid step (object extent / 8191) if this object grows.
#   LAYER_1: bare earth
#   LAYER_2: track and sprint chute
#   LAYER_3: chalk lanes
LAYER_1 = 0.05
LAYER_2 = 0.10
LAYER_3 = 0.15


def _local_to_world(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(TRACK_ROT_RAD), math.sin(TRACK_ROT_RAD)
    return (TRACK_CENTER_X + u * ca - v * sa, TRACK_CENTER_Y + u * sa + v * ca)


def _world_to_local(wx: float, wy: float) -> tuple[float, float]:
    dx, dy = wx - TRACK_CENTER_X, wy - TRACK_CENTER_Y
    ca, sa = math.cos(TRACK_ROT_RAD), math.sin(TRACK_ROT_RAD)
    return (dx * ca + dy * sa, -dx * sa + dy * ca)


def _stadium_curve_points(radius: float, arc_segs: int = 14) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(arc_segs + 1):
        ang = math.pi * i / arc_segs
        pts.append((OVAL_U + radius * math.cos(ang), OVAL_V + TRACK_HALF_STRAIGHT + radius * math.sin(ang)))
    for i in range(arc_segs + 1):
        ang = math.pi + math.pi * i / arc_segs
        pts.append((OVAL_U + radius * math.cos(ang), OVAL_V - TRACK_HALF_STRAIGHT + radius * math.sin(ang)))
    return pts


def _make_vertex_color_material(name: str, roughness: float = 0.88) -> Any:
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) or nt.nodes.new(
        type="ShaderNodeBsdfPrincipled"
    )
    vcol = nt.nodes.new(type="ShaderNodeVertexColor")
    vcol.layer_name = "Color"
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def _make_fence_material(name: str = "MAT_MainGroundFence", hex_col: str = "#8A857C", alpha: float = 0.22) -> Any:
    import bpy

    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) or nt.nodes.new(
        type="ShaderNodeBsdfPrincipled"
    )
    bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(hex_col)
    bsdf.inputs["Alpha"].default_value = alpha
    bsdf.inputs["Roughness"].default_value = 0.90
    mat.use_backface_culling = False
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def _lerp_rgba(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    t: float,
) -> tuple[float, float, float, float]:
    t = max(0.0, min(1.0, t))
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, 1.0)


def _grass_color_at(wx: float, wy: float) -> tuple[float, float, float, float]:
    c_apron = _seen("#978D55")
    c_warm = _seen("#A9975F")
    c_deep = _seen("#7F8149")
    c_infield = _seen("#96905A")
    c_infield_earth = _seen("#A89464")
    c_outer_blend = _seen("#6F7C42")

    wave = 0.5 + 0.5 * math.sin(wx * 0.045 + 0.6) * math.cos(wy * 0.042 - 0.3)
    col = _lerp_rgba(c_deep, c_warm, wave)
    col = _lerp_rgba(col, c_apron, 0.35)

    u, v = _world_to_local(wx, wy)
    u, v = u - OVAL_U, v - OVAL_V
    clamped_v = max(-TRACK_HALF_STRAIGHT, min(TRACK_HALF_STRAIGHT, v))
    d_oval = math.hypot(u, v - clamped_v)
    if d_oval < TRACK_INNER_RADIUS:
        in_t = max(0.0, min(1.0, (TRACK_INNER_RADIUS - d_oval) / 10.0))
        mow_band = 0.5 + 0.5 * math.sin(v * 0.24)
        pitch_col = _lerp_rgba(c_infield, c_infield_earth, 0.45 * mow_band)
        col = _lerp_rgba(col, pitch_col, in_t * 0.85)
    elif u < 0.0:
        edge_d = terrain_utils.dist_point_to_ring_2d(wx, wy, terrain_utils.MAIN_GROUND_BOWL_RING)
        if edge_d < 8.5:
            col = _lerp_rgba(c_outer_blend, col, edge_d / 8.5)
    return col


def _add_smooth_quad_vc(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    v0: bmesh.types.BMVert,
    v1: bmesh.types.BMVert,
    v2: bmesh.types.BMVert,
    v3: bmesh.types.BMVert,
    c0: tuple[float, float, float, float],
    c1: tuple[float, float, float, float],
    c2: tuple[float, float, float, float],
    c3: tuple[float, float, float, float],
) -> None:
    for tri_verts, tri_cols in (((v0, v1, v2), (c0, c1, c2)), ((v0, v2, v3), (c0, c2, c3))):
        try:
            f = bm.faces.new(tri_verts)
            f.smooth = False
            f.material_index = 0
            for loop, rgba in zip(f.loops, tri_cols):
                loop[col_layer] = rgba
        except ValueError:
            pass


def _add_stadium_strip(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    r_inner: float,
    r_outer: float,
    z_top: float,
    rgba: tuple[float, float, float, float],
    skirt_z: float | None = None,
    skirt_rgba: tuple[float, float, float, float] | None = None,
    arc_segs: int = 14,
) -> None:
    in_pts = _stadium_curve_points(r_inner, arc_segs=arc_segs)
    out_pts = _stadium_curve_points(r_outer, arc_segs=arc_segs)
    n = len(in_pts)
    in_v = [bm.verts.new((*_local_to_world(u, v), z_top)) for u, v in in_pts]
    out_v = [bm.verts.new((*_local_to_world(u, v), z_top)) for u, v in out_pts]
    for i in range(n):
        j = (i + 1) % n
        add_quad_vc(bm, col_layer, in_v[i], out_v[i], out_v[j], in_v[j], rgba)

    if skirt_z is not None:
        scol = skirt_rgba if skirt_rgba is not None else rgba
        in_b = [bm.verts.new((*_local_to_world(u, v), skirt_z)) for u, v in in_pts]
        out_b = [bm.verts.new((*_local_to_world(u, v), skirt_z)) for u, v in out_pts]
        for i in range(n):
            j = (i + 1) % n
            add_quad_vc(bm, col_layer, out_b[i], out_b[j], out_v[j], out_v[i], scol)
            add_quad_vc(bm, col_layer, in_v[i], in_v[j], in_b[j], in_b[i], scol)


def _add_thin_line_local(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    width: float,
    z_top: float,
    rgba: tuple[float, float, float, float],
) -> None:
    du, dv = u1 - u0, v1 - v0
    seg_len = math.hypot(du, dv)
    if seg_len < 1e-4:
        return
    nu, nv = (-dv / seg_len) * (width * 0.5), (du / seg_len) * (width * 0.5)
    c0 = _local_to_world(u0 - nu, v0 - nv)
    c1 = _local_to_world(u1 - nu, v1 - nv)
    c2 = _local_to_world(u1 + nu, v1 + nv)
    c3 = _local_to_world(u0 + nu, v0 + nv)
    verts = [bm.verts.new((px, py, z_top)) for px, py in (c0, c1, c2, c3)]
    add_quad_vc(bm, col_layer, verts[0], verts[1], verts[2], verts[3], rgba)


def _add_goalpost(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    u_center: float,
    v_pos: float,
    facing_sign: float,
    z_ground: float,
    c_goal: tuple[float, float, float, float],
    goal_hw: float = 3.66,
    goal_h: float = 2.44,
    rot_extra: float = 0.0,
) -> None:
    net_d = 1.4
    r_post = 0.08
    z0 = z_ground - 0.06
    z_top = z_ground + goal_h
    tot_rot = TRACK_ROT_RAD + rot_extra
    ca, sa = math.cos(rot_extra), math.sin(rot_extra)

    def _gp_world(du: float, dv: float) -> tuple[float, float]:
        return _local_to_world(u_center + du * ca - dv * sa, v_pos + du * sa + dv * ca)

    for u_sign in (-1.0, 1.0):
        px, py = _gp_world(u_sign * goal_hw, 0.0)
        add_box_vc(bm, col_layer, px, py, z0, z_top, r_post, r_post, c_goal, c_goal, rot_rad=tot_rot)
        bx, by = _gp_world(u_sign * goal_hw, -facing_sign * (net_d * 0.5))
        add_box_vc(bm, col_layer, bx, by, z_ground, z_ground + 0.15, 0.055, net_d * 0.5, c_goal, c_goal, rot_rad=tot_rot)
        rx, ry = _gp_world(u_sign * goal_hw, -facing_sign * net_d)
        add_box_vc(bm, col_layer, rx, ry, z0, z_top - 0.25, 0.05, 0.05, c_goal, c_goal, rot_rad=tot_rot)

    cx, cy = _gp_world(0.0, 0.0)
    add_box_vc(bm, col_layer, cx, cy, z_top - 0.075, z_top + 0.075, goal_hw + r_post, r_post, c_goal, c_goal, rot_rad=tot_rot, emit_bottom=True)
    rx_m, ry_m = _gp_world(0.0, -facing_sign * net_d)
    add_box_vc(bm, col_layer, rx_m, ry_m, z_ground, z_ground + 0.15, goal_hw + 0.04, 0.055, c_goal, c_goal, rot_rad=tot_rot)


def _add_patch_local(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    cu: float,
    cv: float,
    ru: float,
    rv: float,
    z: float,
    rgba: tuple[float, float, float, float],
    segs: int = 10,
) -> None:
    c = bm.verts.new((*_local_to_world(cu, cv), z))
    ring = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        k = 0.74 + 0.20 * math.sin(3.0 * a + cu * 0.37) * math.cos(2.0 * a - cv * 0.23) + 0.14 * math.sin(5.0 * a + cv)
        ring.append(bm.verts.new((*_local_to_world(cu + k * ru * math.cos(a), cv + k * rv * math.sin(a)), z)))
    for i in range(segs):
        add_tri_vc(bm, col_layer, (c, ring[i], ring[(i + 1) % segs]), rgba)


def _add_rect_local(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    cu: float,
    cv: float,
    hw: float,
    hl: float,
    z: float,
    rgba: tuple[float, float, float, float],
) -> None:
    pts = [(cu - hw, cv - hl), (cu + hw, cv - hl), (cu + hw, cv + hl), (cu - hw, cv + hl)]
    v = [bm.verts.new((*_local_to_world(u, vv), z)) for u, vv in pts]
    add_quad_vc(bm, col_layer, v[0], v[1], v[2], v[3], rgba)


def _draped_rect(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    cx: float,
    cy: float,
    hx: float,
    hy: float,
    rot: float,
    lift: float,
    rgba: tuple[float, float, float, float],
    nx: int = 3,
    ny: int = 3,
) -> None:
    grid: list[list[bmesh.types.BMVert]] = []
    for iy in range(ny + 1):
        ly = -hy + (2.0 * hy * iy) / ny
        row: list[bmesh.types.BMVert] = []
        for ix in range(nx + 1):
            lx = -hx + (2.0 * hx * ix) / nx
            wx, wy = local_to_world_2d(cx, cy, lx, ly, rot)
            row.append(bm.verts.new((wx, wy, terrain.sample(wx, wy) + lift)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            add_quad_vc(bm, col_layer, grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix], rgba)


def _draped_strip(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    pts: list[tuple[float, float]],
    half_w: float,
    lift: float,
    rgba: tuple[float, float, float, float],
    step_m: float = 5.5,
) -> None:
    if len(pts) < 2:
        return
    dense: list[tuple[float, float]] = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if seg < 0.05:
            continue
        n_sub = max(1, math.ceil(seg / step_m))
        for k in range(1, n_sub + 1):
            t = k / n_sub
            dense.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    if len(dense) < 2:
        return
    norms: list[tuple[float, float]] = []
    for i in range(len(dense)):
        p0, p1 = dense[max(0, i - 1)], dense[min(len(dense) - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1.0
        norms.append((-dy / ln, dx / ln))
    lv = [
        bm.verts.new((p[0] + n[0] * half_w, p[1] + n[1] * half_w, terrain.sample(p[0] + n[0] * half_w, p[1] + n[1] * half_w) + lift))
        for p, n in zip(dense, norms)
    ]
    rv = [
        bm.verts.new((p[0] - n[0] * half_w, p[1] - n[1] * half_w, terrain.sample(p[0] - n[0] * half_w, p[1] - n[1] * half_w) + lift))
        for p, n in zip(dense, norms)
    ]
    for i in range(len(dense) - 1):
        add_quad_vc(bm, col_layer, rv[i], rv[i + 1], lv[i + 1], lv[i], rgba)


def _prism3_post(bm: bmesh.types.BMesh, col_layer: Any, cx: float, cy: float, z0: float, z1: float, r: float, rgba: Any) -> None:
    pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in (0.0, 2.094, 4.189)]
    b = [bm.verts.new((x, y, z0)) for x, y in pts]
    t = [bm.verts.new((x, y, z1)) for x, y in pts]
    for i in range(3):
        j = (i + 1) % 3
        add_quad_vc(bm, col_layer, b[i], b[j], t[j], t[i], rgba)


def _add_handball_goal(
    bm: bmesh.types.BMesh, col_layer: Any, centre: tuple[float, float], facing: tuple[float, float], z: float
) -> None:
    """3 x 2 m goal with red and white posts; `facing` is the world point it looks at."""
    cx, cy = centre
    fx, fy = facing[0] - cx, facing[1] - cy
    length = math.hypot(fx, fy) or 1.0
    fx, fy = fx / length, fy / length
    rot = math.atan2(fy, fx) - 0.5 * math.pi
    red, white = _seen("#C4453A"), _seen("#ECEAE3")
    for side in (-1.5, 1.5):
        px, py = cx - fy * side, cy + fx * side
        for i in range(2):
            colour = red if i else white
            add_box_vc(bm, col_layer, px, py, z + i, z + (i + 1), 0.06, 0.06, colour, colour, rot_rad=rot)
        add_box_vc(bm, col_layer, px - fx, py - fy, z, z + 1.5, 0.04, 0.04, white, white, rot_rad=rot)
    add_box_vc(bm, col_layer, cx, cy, z + 1.94, z + 2.06, 1.56, 0.06, white, white, rot_rad=rot, emit_bottom=True)
    add_box_vc(bm, col_layer, cx - fx, cy - fy, z, z + 0.1, 1.54, 0.04, white, white, rot_rad=rot)


def _add_lanes(bm: bmesh.types.BMesh, col_layer: Any, z: float, colour: tuple[float, float, float, float]) -> None:
    """Eight lanes: solid chalk on the straights, broken marks round the bends (as they are chalked now)."""
    for i in range(9):
        radius = TRACK_INNER_RADIUS + 0.3 + (TRACK_WIDTH - 0.6) * i / 8
        for side in (-1.0, 1.0):  # straights
            u = OVAL_U + side * radius
            _add_thin_line_local(bm, col_layer, u, OVAL_V - TRACK_HALF_STRAIGHT, u, OVAL_V + TRACK_HALF_STRAIGHT, 0.12, z, colour)
        solid = i in (0, 8)
        count = 14 if solid else 16
        for end in (-1.0, 1.0):  # bends
            vc = OVAL_V + end * TRACK_HALF_STRAIGHT
            for k in range(count):
                a0 = math.pi * k / count
                a1 = math.pi * (k + (1.0 if solid else 0.55)) / count
                _add_thin_line_local(
                    bm, col_layer,
                    OVAL_U + radius * math.cos(a0), vc + end * radius * math.sin(a0),
                    OVAL_U + radius * math.cos(a1), vc + end * radius * math.sin(a1),
                    0.12, z, colour,
                )


def _build_south_fence(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    z_top: float,
    panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]],
) -> None:
    """Tall chain-link fence along the south road and on top of the stone slope, and the net cage in the
    south-east corner."""
    c_post = srgb_hex_to_linear_rgba("#6A615A")

    def run(a: tuple[float, float], b: tuple[float, float], height: float, step: float = 5.6) -> None:
        length = math.dist(a, b)
        count = max(1, round(length / step))
        pts = [(a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(count + 1)]
        feet = [max(terrain.sample(x, y), z_top) for x, y in pts]
        for (x, y), z in zip(pts, feet):
            _prism3_post(bm, col_layer, x, y, z - 0.4, z + height, 0.055, c_post)
        for (p, q), (za, zb) in zip(zip(pts, pts[1:]), zip(feet, feet[1:])):
            z = max(za, zb)
            panel_segs.append((p, q, z + 0.05, z + height))
            for h in (height * 0.55, height):
                for a_, b_ in ((p, q), (q, p)):  # a rail is one upright ribbon, seen from either side
                    add_quad_vc(bm, col_layer, *(bm.verts.new((x, y, z + h + dz)) for (x, y), dz in ((a_, -0.06), (b_, -0.06), (b_, 0.0), (a_, 0.0))), c_post)

    run((214.0, -104.3), (300.0, -100.7), 4.6)
    run((326.8, -87.4), (370.0, -81.8), 3.4)
    corners = ((362.6, -71.0), (366.6, -71.5), (368.0, -82.0), (364.0, -81.5))
    for a, b in zip(corners, corners[1:] + corners[:1]):
        run(a, b, 2.8, step=3.6)


def _build_walk_and_signs(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Paved walk on the west side of Play Ground Rd and the two direction boards at its south end."""
    c_pave = srgb_hex_to_linear_rgba("#BCB8AF")
    sw_pts = [(368.8, 92.0), (369.3, 45.3), (373.3, 6.0), (377.4, -35.0), (381.9, -80.5)]
    _draped_strip(bm, col_layer, terrain, sw_pts, half_w=0.85, lift=0.21, rgba=c_pave, step_m=10.0)
    for sx, sy, scol in ((380.8, -76.2, "#24529E"), (381.6, -80.4, "#9E342D")):
        gz = terrain.sample(sx, sy) + 0.15
        colour = srgb_hex_to_linear_rgba(scol)
        add_box_vc(bm, col_layer, sx, sy, gz, gz + 2.2, 0.06, 0.95, colour, colour, rot_rad=-0.10)


def _build_east_labs_precinct(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    solid_colliders: list[Any],
    hand_trees: list[tuple[Any, ...]],
) -> None:
    """Frontage forecourts, two-wheeler apron, pale-teal rear shed, and lush realigned trees for 3 East blocks."""
    c_pave = srgb_hex_to_linear_rgba("#BCB8AF")
    c_tile = srgb_hex_to_linear_rgba("#B8745A")
    c_shed_roof = srgb_hex_to_linear_rgba("#7C9892")
    c_shed_post = srgb_hex_to_linear_rgba("#4E565E")
    c_shed_trim = srgb_hex_to_linear_rgba("#DCD7CD")
    c_line = srgb_hex_to_linear_rgba("#ECE9DF")

    def _reg_rect(cx: float, cy: float, hx: float, hy: float, rot: float = 0.0) -> None:
        ring = [local_to_world_2d(cx, cy, lx, ly, rot) for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        solid_colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))

    # 1. Continuous shaded concrete east sidewalk (+4.35 m east of Play Ground Rd centerline) + forecourts
    _draped_strip(bm, col_layer, terrain, [(377.2, 42.0), (381.0, 5.0), (384.8, -32.0), (388.6, -72.0)], half_w=1.45, lift=0.20, rgba=c_pave, step_m=9.0)
    for ay, ax_road, ax_bldg, wid in (
        (20.5, 378.5, 389.5, 3.8),
        (-13.5, 382.0, 392.2, 4.4),
        (-56.0, 386.5, 395.5, 4.2),
    ):
        _draped_strip(bm, col_layer, terrain, [(ax_road, ay), (ax_bldg, ay)], half_w=wid, lift=0.21, rgba=c_pave, step_m=5.0)
        _draped_rect(bm, col_layer, terrain, ax_bldg - 0.8, ay, 1.4, wid - 0.5, 0.095, 0.22, c_tile, nx=2, ny=2)

    _draped_rect(bm, col_layer, terrain, 387.5, 3.5, 4.2, 2.8, 0.095, 0.21, c_pave, nx=2, ny=2)
    for dy in (-1.2, 0.0, 1.2):
        wx, wy = local_to_world_2d(387.5, 3.5, 0.0, dy, 0.095)
        _draped_rect(bm, col_layer, terrain, wx, wy, 3.2, 0.08, 0.095, 0.22, c_line, nx=1, ny=1)

    # 2. Slender pale-teal covered parking / equipment shed behind Hangar & Lab 2 (`438.5, 16.0`)
    sx, sy, shx, shy, srot = 438.5, 16.0, 2.5, 18.5, 0.095
    zs = [terrain.sample(*local_to_world_2d(sx, sy, lx, ly, srot)) for lx in (-shx, shx) for ly in (-shy, shy)]
    z_ev = max(zs) + 2.65
    z_pk = z_ev + 0.72
    add_gabled_roof_vc(bm, col_layer, sx, sy, z_ev, z_pk, shx + 0.35, shy + 0.35, c_shed_roof, c_shed_trim, rot_rad=srot, ridge_along_x=False, soffit_rgba=c_shed_trim)
    for pi in range(5):
        py_l = -shy + 1.5 + (2.0 * (shy - 1.5) * pi) / 4.0
        for px_l in (-(shx - 0.25), shx - 0.25):
            wx, wy = local_to_world_2d(sx, sy, px_l, py_l, srot)
            gz = terrain.sample(wx, wy)
            add_box_vc(bm, col_layer, wx, wy, gz - 0.5, z_ev + 0.05, 0.10, 0.10, c_shed_post, c_shed_post, rot_rad=srot)
    _reg_rect(sx, sy, shx + 1.2, shy + 1.2, srot)

    _reg_rect(406.2, 22.4, 18.5, 14.5, 0.095)
    _reg_rect(413.0, -14.5, 24.5, 15.0, 0.095)
    _reg_rect(413.0, -56.5, 19.0, 14.0, 0.095)

    front_spots = [
        (383.6, 34.5), (384.4, 27.5), (385.4, 13.0), (386.4, 5.5),
        (387.3, -2.5), (388.4, -22.5), (389.3, -30.0), (390.2, -38.5),
        (391.1, -46.5), (392.4, -64.5), (393.3, -72.0),
    ]
    for i, (tx, ty) in enumerate(front_spots):
        hand_trees.append((tx, ty, 1, (0.98, 1.28), i % 4))


def _populate_ground_trees(terrain: Any, hand_trees: list[tuple[Any, ...]], road_colliders: list[Any]) -> None:
    """Add dense Oushadha vanam woodland, East promenade shade line, and South/West perimeter trees (0 GLB tris)."""
    def _dist_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 <= 1e-8:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def _clear_roads(tx: float, ty: float, pad_extra: float = 1.6) -> bool:
        for r_pts, hw, cw in road_colliders:
            pad = hw + cw + pad_extra
            for a, b in zip(r_pts, r_pts[1:]):
                if _dist_seg(tx, ty, a[0], a[1], b[0], b[1]) < pad:
                    return False
        return True

    # the line of thin trees on the walk right behind the white stand
    for i in range(27):
        v = -81.0 + i * 6.6
        wx, wy = _local_to_world(58.6 + (0.5 if i % 2 else 0.0), v)
        hand_trees.append((round(wx, 1), round(wy, 1), 1, (0.92, 1.18), i % 4))
    # a few trees on the planted bank in the north-east corner
    for i, u in enumerate((35.0, 40.5, 45.5, 52.0)):
        wx, wy = _local_to_world(u, 99.0)
        hand_trees.append((round(wx, 1), round(wy, 1), 1, (0.85, 1.05), i % 4))

    idx = 0
    for iy, yy in enumerate(range(-8, 106, 7)):
        for ix, xx in enumerate(range(154, 244, 7)):
            h = ((ix * 73856093) ^ (iy * 19349663) ^ 4219) & 0xFFFF
            tx = xx + ((h % 35) - 17) / 10.0
            ty = yy + (((h // 37) % 35) - 17) / 10.0
            if terrain_utils.point_in_ring_2d(tx, ty, terrain_utils.MAIN_GROUND_BOWL_RING):
                continue
            if terrain_utils.dist_point_to_ring_2d(tx, ty, terrain_utils.MAIN_GROUND_BOWL_RING) < 3.2:
                continue
            tu_u, tu_v = _world_to_local(tx, ty)
            if tu_u > -52.0 and tu_v > 100.0:
                continue
            if tx < 152.0 or ty > 105.0 or (tx < 168.0 and ty < 12.0):
                continue
            if _clear_roads(tx, ty, 1.5):
                ttype = 0 if (idx % 9 == 4) else 1
                hand_trees.append((round(tx, 1), round(ty, 1), ttype, (0.95, 1.42), (h >> 2) % 4))
                idx += 1

    # big trees just inside the fence along the south road
    for i in range(11):
        tx = 220.0 + i * 7.6
        ty = -104.4 + (tx - 214.0) * 0.0415 + 2.4
        hand_trees.append((round(tx, 1), round(ty, 1), 1, (1.35, 1.75), i % 4))
    hand_trees.append((197.0, -103.5, 1, (1.9, 1.9), 1))  # the spreading tree at the south-west corner

    _ = terrain


def get_main_ground_collider_ring() -> list[tuple[float, float]]:
    """Return sunken bowl + East/North gallery ring so scattered trees populate Oushadha vanam cleanly."""
    return [
        (174.0, -101.5),
        (379.5, -81.0),
        (359.0, 122.0),
        (236.0, 108.0),
        (206.0, 30.0),
        (169.0, -14.0),
    ]


def get_main_ground_tree_belts() -> list[tuple[str, float, float, float, float, float]]:
    """Return local (belt_name, u0, u1, v0, v1, spacing) strips for the North perimeter shade belt."""
    return [("north_perimeter", -135.0, 62.0, 110.0, 140.0, 6.4)]


def belt_local_to_world(u: float, v: float) -> tuple[float, float]:
    return _local_to_world(u, v)


def build_hero(context: dict[str, Any]) -> None:
    """Build sunken `GROUND_MainSports`, `GROUND_MainGroundFence`, East Labs Precinct frontage & trees."""
    import bpy

    terrain = context["terrain"]
    flat_pad_heights: dict[str, float] = context["flat_pad_heights"]
    solid_colliders = context["solid_colliders"]
    road_colliders = context.get("road_colliders") or []
    hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])

    bowl_zs = [
        terrain.sample(px, py)
        for px in (210.0, 245.0, 280.0, 315.0, 348.0)
        for py in (-70.0, -32.0, 6.0, 44.0, 82.0)
        if terrain_utils.point_in_ring_2d(px, py, terrain_utils.MAIN_GROUND_BOWL_RING)
    ]
    bowl_zs.sort()
    default_z = (bowl_zs[len(bowl_zs) // 2] if bowl_zs else terrain.sample(TRACK_CENTER_X, TRACK_CENTER_Y)) + 0.16
    z_top = flat_pad_heights.get(HERO_PLAYGROUND_ID, default_z)
    flat_pad_heights[HERO_PLAYGROUND_ID] = z_top
    z_skirt = z_top - 4.0

    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")
    panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]] = []

    c_skirt = srgb_hex_to_linear_rgba("#8A857C")
    c_track = _seen("#9F5F38")
    c_lane = _seen("#E4DACB")
    c_wear = _seen("#9E633C")
    c_goal = _seen("#E9E7E0")

    # 1. Subdivided sunken turf slab shaped strictly over MAIN_GROUND_BOWL_RING (keeps Oushadha vanam wooded!)
    ring = list(terrain_utils.MAIN_GROUND_BOWL_RING)
    grid_n = 8
    sw, se, ne, nw = ring[0], ring[1], ring[2], ring[3]

    def _left_pt(ty: float) -> tuple[float, float]:
        p_wnw, p_hill = ring[5], ring[4]
        if ty <= 0.45:
            f = ty / 0.45
            return (sw[0] * (1 - f) + p_wnw[0] * f, sw[1] * (1 - f) + p_wnw[1] * f)
        if ty <= 0.72:
            f = (ty - 0.45) / 0.27
            return (p_wnw[0] * (1 - f) + p_hill[0] * f, p_wnw[1] * (1 - f) + p_hill[1] * f)
        f = (ty - 0.72) / 0.28
        return (p_hill[0] * (1 - f) + nw[0] * f, p_hill[1] * (1 - f) + nw[1] * f)

    verts_grid: list[list[bmesh.types.BMVert]] = []
    cols_grid: list[list[tuple[float, float, float, float]]] = []
    for iy in range(grid_n + 1):
        ty = iy / grid_n
        lx0, ly0 = _left_pt(ty)
        rx0 = se[0] * (1.0 - ty) + ne[0] * ty
        ry0 = se[1] * (1.0 - ty) + ne[1] * ty
        row_v: list[bmesh.types.BMVert] = []
        row_c: list[tuple[float, float, float, float]] = []
        for ix in range(grid_n + 1):
            tx = ix / grid_n
            wx = lx0 * (1.0 - tx) + rx0 * tx
            wy = ly0 * (1.0 - tx) + ry0 * tx
            row_v.append(bm.verts.new((wx, wy, z_top)))
            row_c.append(_grass_color_at(wx, wy))
        verts_grid.append(row_v)
        cols_grid.append(row_c)

    for iy in range(grid_n):
        for ix in range(grid_n):
            _add_smooth_quad_vc(
                bm, col_layer,
                verts_grid[iy][ix], verts_grid[iy][ix + 1], verts_grid[iy + 1][ix + 1], verts_grid[iy + 1][ix],
                cols_grid[iy][ix], cols_grid[iy][ix + 1], cols_grid[iy + 1][ix + 1], cols_grid[iy + 1][ix],
            )

    perim_top = (
        [verts_grid[0][ix] for ix in range(grid_n)]
        + [verts_grid[iy][grid_n] for iy in range(grid_n)]
        + [verts_grid[grid_n][ix] for ix in range(grid_n, 0, -1)]
        + [verts_grid[iy][0] for iy in range(grid_n, 0, -1)]
    )
    perim_bot = [bm.verts.new((v.co.x, v.co.y, z_skirt)) for v in perim_top]
    for i in range(len(perim_top)):
        j = (i + 1) % len(perim_top)
        add_quad_vc(bm, col_layer, perim_bot[i], perim_bot[j], perim_top[j], perim_top[i], c_skirt)

    # 2. Bare red earth, the 400 m track with its sprint chute, and the chalk
    for wx, wy, ru, rv in EARTH_PATCHES:
        cu, cv = _world_to_local(wx, wy)
        _add_patch_local(bm, col_layer, cu, cv, ru, rv, z_top + LAYER_1, c_wear, segs=11)

    z_track = z_top + LAYER_2
    _add_stadium_strip(bm, col_layer, TRACK_INNER_RADIUS, TRACK_OUTER_RADIUS, z_track, c_track, arc_segs=16)
    chute_u = OVAL_U - 0.5 * (TRACK_INNER_RADIUS + TRACK_OUTER_RADIUS)
    chute_v0 = OVAL_V + TRACK_HALF_STRAIGHT
    _add_rect_local(bm, col_layer, chute_u, 0.5 * (chute_v0 + CHUTE_END_V), 0.5 * TRACK_WIDTH, 0.5 * (CHUTE_END_V - chute_v0), z_track, c_track)
    z_lane = z_top + LAYER_3
    _add_lanes(bm, col_layer, z_lane, c_lane)
    for i in range(9):
        u = chute_u - 0.5 * TRACK_WIDTH + 0.3 + (TRACK_WIDTH - 0.6) * i / 8
        _add_thin_line_local(bm, col_layer, u, chute_v0, u, CHUTE_END_V, 0.12, z_lane, c_lane)

    # 3. Goals (the pitches carry no chalk in the photos)
    for goals, width, height in ((PITCH_GOALS, 3.66, 2.44), (WEST_GOALS, 3.66, 2.44)):
        (ax, ay), (bx, by) = goals
        for (gx, gy), facing in ((goals[0], 1.0 if ay < by else -1.0), (goals[1], 1.0 if by < ay else -1.0)):
            gu, gv = _world_to_local(gx, gy)
            _add_goalpost(bm, col_layer, gu, gv, facing, z_top, c_goal, goal_hw=width, goal_h=height)
    for here, there in (HANDBALL_GOALS, HANDBALL_GOALS[::-1]):
        _add_handball_goal(bm, col_layer, here, there, z_top)

    # 4. White stand, north wall, poles; East labs frontage and trees
    _main_ground_stands.build_stands(bm, col_layer, terrain, z_top)
    _build_walk_and_signs(bm, col_layer, terrain)
    _build_south_fence(bm, col_layer, terrain, z_top, panel_segs)
    _build_east_labs_precinct(bm, col_layer, terrain, solid_colliders, hand_trees)
    _populate_ground_trees(terrain, hand_trees, road_colliders)

    bm.normal_update()
    mat = _make_vertex_color_material("MAT_MainGround", roughness=0.88)
    mesh = bpy.data.meshes.new(name="GROUND_MainSports")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("GROUND_MainSports", mesh)
    bpy.context.scene.collection.objects.link(obj)

    if panel_segs:
        fbm = bmesh.new()
        for (ax, ay), (bx, by), z0_f, z1_f in panel_segs:
            v0 = fbm.verts.new((ax, ay, z0_f))
            v1 = fbm.verts.new((bx, by, z0_f))
            v2 = fbm.verts.new((bx, by, z1_f))
            v3 = fbm.verts.new((ax, ay, z1_f))
            try:
                f = fbm.faces.new((v0, v1, v2, v3))
                f.smooth = False
            except ValueError:
                pass
        bmesh.ops.triangulate(fbm, faces=fbm.faces[:])
        fmesh = bpy.data.meshes.new("GROUND_MainGroundFence")
        fbm.to_mesh(fmesh)
        fbm.free()
        fmesh.materials.append(_make_fence_material())
        fobj = bpy.data.objects.new("GROUND_MainGroundFence", fmesh)
        bpy.context.scene.collection.objects.link(fobj)

    c_ring = get_main_ground_collider_ring()
    cx0, cy0 = min(p[0] for p in c_ring), min(p[1] for p in c_ring)
    cx1, cy1 = max(p[0] for p in c_ring), max(p[1] for p in c_ring)
    solid_colliders.append(((cx0, cy0, cx1, cy1), [c_ring]))
