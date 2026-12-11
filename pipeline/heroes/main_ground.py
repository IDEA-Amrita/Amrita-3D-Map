"""Modular Hero landmark for Amrita Main Sports Ground (`way/528938316`, "Main Playground")
and the facing East Aerospace / Mechanical Lab Precinct (`Play Ground Rd`).

Calibrated against:
- `pipeline/refs/main_ground_sat.jpg` (Esri World Imagery)
- Google Maps 2026 satellite & place pins (`Amrita FootBall Ground`, `Oushadha vanam`,
  `Aerospace Hanger`, `LAB2 MECHANICAL`, `Physical Education & Gym`)
- `pipeline/refs/main_ground_irl.jpg` (Google Maps eye-level ground view looking NW)
- `pipeline/refs/main_ground_gallery_irl.png` & `pipeline/refs/aerospace_labs_irl.png`
  (Vamsi Uppuluri walkthrough frames `26:12-29:35`)

Generates:
1. Sunken natural turf + red-earth playing bowl (`MAIN_GROUND_BOWL_RING`), clipped cleanly along
   the NW `Oushadha vanam` diagonal hillside (~3.1 m below East/North Play Ground Rd).
2. Satellite-calibrated 400 m red-earth athletics track + NW 100 m sprint chute, white chalk
   lanes, long jump runway & sand pit, regulation football pitch with twin full goals + two
   cross-pitch training goals, West cricket square + NW practice nets, NW square awards podium,
   and NW lattice floodlight/mast tower.
3. East Descending Embankment: 6-tier white/pale-concrete stepped spectator gallery with vertical
   stair aisles, SE stone-masonry retaining wing + stepped access entrance, crest parapet wall,
   NE team dugout, shaded red-earth top promenade with 8 concrete spectator benches & plinth
   lamps, concrete slab sidewalk along Play Ground Rd, SE chain-link ball-stop fence + directional
   signboards.
4. North Descending Embankment: 5-tier stepped pale concrete spectator/retaining gallery with 2
   stair flights and crest parapet/walkway along North Play Ground Rd.
5. South Pavilion Side: 2-storey terracotta-roofed covered Sports Pavilion (`(321.5, -87.2)`) on a
   stepped podium + South D-curve covered team dugout.
6. East Labs Precinct Frontage & Trees: paved concrete & terracotta-tiled forecourts linking Play
   Ground Rd east curb cleanly to Aerospace Hangar, Lab 2 Mechanical, and South Block, slender
   pale-teal rear covered shed, plus dense `Oushadha vanam`, East promenade, East Lab frontage,
   and South Ashoka shade trees (`0` GLB tris via `trees.json`).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

import terrain_utils
from hero_models.geom_helpers import (
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

HERO_PLAYGROUND_ID = "way/528938316"

# Satellite-calibrated sunken track geometry (Blender XY meters)
TRACK_CENTER_X = 307.2
TRACK_CENTER_Y = 10.0
TRACK_ROT_RAD = 0.1187  # 6.8 deg CCW (long axis NNW-SSE)
TRACK_HALF_STRAIGHT = 38.5
TRACK_INNER_RADIUS = 43.5
TRACK_WIDTH = 10.5
TRACK_OUTER_RADIUS = TRACK_INNER_RADIUS + TRACK_WIDTH  # 54.0 m

PITCH_HALF_W = 32.5
PITCH_HALF_L = 54.0

CRICKET_PITCH_U = -102.0
CRICKET_PITCH_V = -50.0

APRON_EAST_U = TRACK_OUTER_RADIUS + 2.0

# Flat markings sit on a 5 cm ladder above the turf. Draco quantises GROUND_MainSports (~275 m across) to a
# ~3.3 cm grid, and layers closer than one grid step collapse onto the same height and z-fight ("blink")
# while the camera moves; they also need a few cm of depth-buffer separation at overview distances.
# Keep the ladder steps above the grid step (object extent / 8191) if this object grows.
#   LAYER_1: wear patches, cricket run-up, practice-net strips, sprint chute
#   LAYER_2: track, football lines, cricket pitch, long-jump runway (all over LAYER_1 or turf)
#   LAYER_3: track lanes, cricket creases, sand pit (over LAYER_2)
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
        pts.append((radius * math.cos(ang), TRACK_HALF_STRAIGHT + radius * math.sin(ang)))
    for i in range(arc_segs + 1):
        ang = math.pi + math.pi * i / arc_segs
        pts.append((radius * math.cos(ang), -TRACK_HALF_STRAIGHT + radius * math.sin(ang)))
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


def _make_fence_material(name: str = "MAT_MainGroundFence", hex_col: str = "#55685A", alpha: float = 0.36) -> Any:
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
    c_apron = srgb_hex_to_linear_rgba("#84A154")
    c_apron_warm = srgb_hex_to_linear_rgba("#9AA65B")
    c_apron_deep = srgb_hex_to_linear_rgba("#73974A")
    c_infield = srgb_hex_to_linear_rgba("#8CA558")
    c_infield_earth = srgb_hex_to_linear_rgba("#AA9E60")
    c_outer_blend = srgb_hex_to_linear_rgba("#64913B")

    wave = 0.5 + 0.5 * math.sin(wx * 0.045 + 0.6) * math.cos(wy * 0.042 - 0.3)
    col = _lerp_rgba(c_apron_deep, c_apron_warm, wave)
    col = _lerp_rgba(col, c_apron, 0.35)

    u, v = _world_to_local(wx, wy)
    clamped_v = max(-TRACK_HALF_STRAIGHT, min(TRACK_HALF_STRAIGHT, v))
    d_oval = math.hypot(u, v - clamped_v)
    if d_oval < TRACK_INNER_RADIUS:
        in_t = max(0.0, min(1.0, (TRACK_INNER_RADIUS - d_oval) / 10.0))
        mow_band = 0.5 + 0.5 * math.sin(v * 0.24)
        pitch_col = _lerp_rgba(c_infield, c_infield_earth, 0.45 * mow_band)
        col = _lerp_rgba(col, pitch_col, in_t * 0.85)
    else:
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
        k = 0.78 + 0.22 * math.sin(3.0 * a + cu * 0.37) * math.cos(2.0 * a - cv * 0.23)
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


def _build_cricket_and_nets(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    z_top: float,
    panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]],
) -> None:
    """West cricket square + NW practice net bays (`main_ground_sat.jpg`)."""
    c_runup = srgb_hex_to_linear_rgba("#B9875C")
    c_pitch = srgb_hex_to_linear_rgba("#CFA77A")
    c_crease = srgb_hex_to_linear_rgba("#F2EEE4")
    c_stump = srgb_hex_to_linear_rgba("#E9D9B4")
    c_net_strip = srgb_hex_to_linear_rgba("#B8B4A8")
    c_post = srgb_hex_to_linear_rgba("#2B5536")

    cu, cv = CRICKET_PITCH_U, CRICKET_PITCH_V
    _add_rect_local(bm, col_layer, cu, cv, 2.0, 16.0, z_top + LAYER_1, c_runup)
    _add_rect_local(bm, col_layer, cu, cv, 1.53, 10.06, z_top + LAYER_2, c_pitch)
    zc = z_top + LAYER_3
    for sgn in (-1.0, 1.0):
        bowl_v = cv + sgn * 10.06
        pop_v = cv + sgn * (10.06 - 1.22)
        _add_thin_line_local(bm, col_layer, cu - 1.32, bowl_v, cu + 1.32, bowl_v, 0.08, zc, c_crease)
        _add_thin_line_local(bm, col_layer, cu - 1.9, pop_v, cu + 1.9, pop_v, 0.08, zc, c_crease)
        sx, sy = _local_to_world(cu, bowl_v)
        add_box_vc(bm, col_layer, sx, sy, z_top, z_top + 0.71, 0.115, 0.03, c_stump, c_stump, rot_rad=TRACK_ROT_RAD)

    # 2 enclosed cricket practice net bays along NW margin (~18 m x 6 m, 3.2 m high green mesh)
    nu0, nv0, nhw, nhl = -98.0, 10.0, 3.2, 8.8
    _add_rect_local(bm, col_layer, nu0 - 1.5, nv0, 0.85, 7.6, z_top + LAYER_1, c_net_strip)
    _add_rect_local(bm, col_layer, nu0 + 1.5, nv0, 0.85, 7.6, z_top + LAYER_1, c_net_strip)
    z0_n, z1_n = z_top, z_top + 3.1
    wall_pts = [
        ((nu0 - nhw, nv0 - nhl), (nu0 - nhw, nv0 + nhl)),
        ((nu0, nv0 - nhl), (nu0, nv0 + nhl)),
        ((nu0 + nhw, nv0 - nhl), (nu0 + nhw, nv0 + nhl)),
        ((nu0 - nhw, nv0 + nhl), (nu0 + nhw, nv0 + nhl)),
    ]
    for (u0, v0), (u1, v1) in wall_pts:
        pa, pb = _local_to_world(u0, v0), _local_to_world(u1, v1)
        for frac in (0.0, 0.5, 1.0):
            px, py = pa[0] + (pb[0] - pa[0]) * frac, pa[1] + (pb[1] - pa[1]) * frac
            _prism3_post(bm, col_layer, px, py, z_top - 0.1, z1_n, 0.06, c_post)
        panel_segs.append((pa, pb, z0_n + 0.05, z1_n))


def _build_east_embankment_and_gallery(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    z_top: float,
    panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]],
) -> None:
    """East descending 6-tier white spectator gallery, SE stone steps, promenade, benches, sidewalk & fence."""
    c_tread = srgb_hex_to_linear_rgba("#DDDAD2")
    c_riser = srgb_hex_to_linear_rgba("#C5C1B7")
    c_parapet = srgb_hex_to_linear_rgba("#CFCBC2")
    c_stone = srgb_hex_to_linear_rgba("#7B766C")
    c_earth = srgb_hex_to_linear_rgba("#A87D5C")
    c_pave = srgb_hex_to_linear_rgba("#BCB8AF")
    c_bench = srgb_hex_to_linear_rgba("#E4E0D8")
    c_bench_leg = srgb_hex_to_linear_rgba("#99948B")
    c_post = srgb_hex_to_linear_rgba("#6E747B")
    c_sign_blue = srgb_hex_to_linear_rgba("#24529E")
    c_sign_red = srgb_hex_to_linear_rgba("#9E342D")
    c_dugout = srgb_hex_to_linear_rgba("#383E46")

    v_start, v_end = -56.0, 52.0
    n_bays = 12
    u_inner = 55.8
    n_tiers = 6
    tier_d = 1.03

    def _crest_z(vv: float) -> float:
        wx, wy = _local_to_world(64.5, vv)
        return max(z_top + 2.75, terrain.sample(wx, wy) + 0.16)

    for bi in range(n_bays):
        va = v_start + (v_end - v_start) * (bi / n_bays)
        vb = v_start + (v_end - v_start) * ((bi + 1) / n_bays)
        vc = 0.5 * (va + vb)
        zc_bay = _crest_z(vc)
        step_h = (zc_bay - z_top) / n_tiers
        is_stair = bi in (0, 6, 11)
        if not is_stair:
            for ti in range(n_tiers):
                ua = u_inner + ti * tier_d
                ub = ua + tier_d + 0.04
                z_lo = z_top + ti * step_h
                z_hi = z_top + (ti + 1) * step_h
                pts_r0, pts_r1 = _local_to_world(ua, va), _local_to_world(ua, vb)
                r0b = bm.verts.new((*pts_r0, z_lo - 0.15))
                r1b = bm.verts.new((*pts_r1, z_lo - 0.15))
                r1t = bm.verts.new((*pts_r1, z_hi))
                r0t = bm.verts.new((*pts_r0, z_hi))
                add_quad_vc(bm, col_layer, r1b, r0b, r0t, r1t, c_riser)

                pts_t0, pts_t1 = _local_to_world(ub, va), _local_to_world(ub, vb)
                t0i = bm.verts.new((*pts_r0, z_hi))
                t1i = bm.verts.new((*pts_r1, z_hi))
                t1o = bm.verts.new((*pts_t1, z_hi))
                t0o = bm.verts.new((*pts_t0, z_hi))
                add_quad_vc(bm, col_layer, t1i, t0i, t0o, t1o, c_tread)
        else:
            n_sub = 12
            sub_h = (zc_bay - z_top) / n_sub
            sub_d = (n_tiers * tier_d) / n_sub
            for si in range(n_sub):
                ua = u_inner + si * sub_d
                ub = ua + sub_d + 0.03
                z_lo = z_top + si * sub_h
                z_hi = z_top + (si + 1) * sub_h
                pts_r0, pts_r1 = _local_to_world(ua, va), _local_to_world(ua, vb)
                pts_t0, pts_t1 = _local_to_world(ub, va), _local_to_world(ub, vb)
                add_quad_vc(
                    bm, col_layer,
                    bm.verts.new((*pts_r1, z_lo - 0.15)), bm.verts.new((*pts_r0, z_lo - 0.15)),
                    bm.verts.new((*pts_r0, z_hi)), bm.verts.new((*pts_r1, z_hi)),
                    c_riser,
                )
                add_quad_vc(
                    bm, col_layer,
                    bm.verts.new((*pts_r1, z_hi)), bm.verts.new((*pts_r0, z_hi)),
                    bm.verts.new((*pts_t0, z_hi)), bm.verts.new((*pts_t1, z_hi)),
                    c_pave,
                )

    for vend in (v_start, v_end):
        wx, wy = _local_to_world(u_inner + 3.1, vend)
        zc_e = _crest_z(vend)
        add_box_vc(bm, col_layer, wx, wy, z_top - 0.3, zc_e, 3.15, 0.22, c_riser, c_parapet, rot_rad=TRACK_ROT_RAD)

    for pv0, pv1 in ((-76.0, -56.0), (-56.0, 68.0)):
        n_seg = 4
        for si in range(n_seg):
            va = pv0 + (pv1 - pv0) * (si / n_seg)
            vb = pv0 + (pv1 - pv0) * ((si + 1) / n_seg)
            vc = 0.5 * (va + vb)
            hl = 0.5 * (vb - va) + 0.05
            wx, wy = _local_to_world(62.2, vc)
            gz = terrain.sample(wx, wy)
            col_w = c_stone if pv0 < -60.0 else c_parapet
            add_box_vc(bm, col_layer, wx, wy, gz - 1.2, gz + 0.52, 0.22, hl, col_w, c_parapet, rot_rad=TRACK_ROT_RAD)

    swx, swy = _local_to_world(59.2, -62.5)
    add_box_vc(bm, col_layer, swx, swy, z_top - 0.3, _crest_z(-62.5) + 0.15, 2.8, 0.35, c_stone, c_parapet, rot_rad=TRACK_ROT_RAD)
    for si in range(6):
        ua = 56.0 + si * 1.0
        step_x, step_y = _local_to_world(ua, -59.0)
        z_hi = z_top + (si + 1) * ((_crest_z(-59.0) - z_top) / 6.0)
        add_box_vc(bm, col_layer, step_x, step_y, z_top - 0.3, z_hi, 0.54, 2.8, c_riser, c_tread, rot_rad=TRACK_ROT_RAD)

    earth_pts = [_local_to_world(63.6, vv) for vv in (-80.0, -40.0, 0.0, 40.0, 88.0)]
    _draped_strip(bm, col_layer, terrain, earth_pts, half_w=1.30, lift=0.14, rgba=c_earth, step_m=12.0)

    # West curb sidewalk along Play Ground Rd `(372.9, 45.3) -> (385.8, -81.5)` (between road curb & promenade)
    sw_pts = [(368.8, 92.0), (369.3, 45.3), (373.3, 6.0), (377.4, -35.0), (381.9, -80.5)]
    _draped_strip(bm, col_layer, terrain, sw_pts, half_w=0.85, lift=0.21, rgba=c_pave, step_m=10.0)

    for bv in (-46.0, -30.0, -14.0, 2.0, 18.0, 34.0, 48.0, 62.0):
        bx, by = _local_to_world(63.4, bv)
        gz = terrain.sample(bx, by) + 0.14
        add_box_vc(bm, col_layer, bx, by, gz + 0.36, gz + 0.48, 0.28, 1.05, c_bench, c_bench, rot_rad=TRACK_ROT_RAD)
        for dv_l in (-0.75, 0.75):
            lx, ly = _local_to_world(63.4, bv + dv_l)
            add_box_vc(bm, col_layer, lx, ly, gz - 0.1, gz + 0.36, 0.22, 0.12, c_bench_leg, c_bench_leg, rot_rad=TRACK_ROT_RAD)

    for lv in (-22.0, 24.0):
        lx, ly = _local_to_world(64.2, lv)
        gz = terrain.sample(lx, ly) + 0.14
        add_box_vc(bm, col_layer, lx, ly, gz - 0.1, gz + 0.55, 0.35, 0.35, c_bench_leg, c_pave, rot_rad=TRACK_ROT_RAD)
        add_box_vc(bm, col_layer, lx, ly, gz + 0.55, gz + 4.8, 0.06, 0.06, c_post, c_post, rot_rad=TRACK_ROT_RAD)

    fence_pts = [_local_to_world(62.2, vv) for vv in (-84.0, -76.0, -68.0, -61.0, -56.0)]
    for fa, fb in zip(fence_pts, fence_pts[1:]):
        z_a = terrain.sample(*fa) + 0.18
        _prism3_post(bm, col_layer, fa[0], fa[1], z_a - 0.2, z_a + 3.6, 0.055, c_post)
        panel_segs.append((fa, fb, z_a + 0.1, z_a + 3.55))
    z_last = terrain.sample(*fence_pts[-1]) + 0.18
    _prism3_post(bm, col_layer, fence_pts[-1][0], fence_pts[-1][1], z_last - 0.2, z_last + 3.6, 0.055, c_post)

    for sx, sy, srot, scol in (
        (380.8, -76.2, -0.10, c_sign_blue),
        (381.6, -80.4, -0.10, c_sign_red),
    ):
        gz = terrain.sample(sx, sy) + 0.15
        add_box_vc(bm, col_layer, sx, sy, gz, gz + 2.2, 0.06, 0.95, scol, scol, rot_rad=srot)

    dx, dy = _local_to_world(55.2, 59.0)
    add_box_vc(bm, col_layer, dx + 0.6, dy, z_top, z_top + 2.1, 0.14, 3.8, c_dugout, c_dugout, rot_rad=TRACK_ROT_RAD)
    add_box_vc(bm, col_layer, dx, dy, z_top + 2.1, z_top + 2.32, 1.35, 4.0, c_parapet, c_dugout, rot_rad=TRACK_ROT_RAD)
    add_box_vc(bm, col_layer, dx, dy, z_top, z_top + 0.48, 0.55, 3.5, c_bench, c_bench, rot_rad=TRACK_ROT_RAD)


def _build_north_gallery(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any, z_top: float) -> None:
    """5-tier stepped pale concrete spectator gallery along North descending embankment."""
    c_tread = srgb_hex_to_linear_rgba("#DDDAD2")
    c_riser = srgb_hex_to_linear_rgba("#C5C1B7")
    c_parapet = srgb_hex_to_linear_rgba("#CFCBC2")
    c_pave = srgb_hex_to_linear_rgba("#BCB8AF")

    u_start, u_end = -38.0, 44.0
    v_inner = 94.8
    n_tiers = 5
    tier_d = 1.25
    n_bays = 7

    for bi in range(n_bays):
        ua = u_start + (u_end - u_start) * (bi / n_bays)
        ub = u_start + (u_end - u_start) * ((bi + 1) / n_bays)
        uc = 0.5 * (ua + ub)
        wx, wy = _local_to_world(uc, v_inner + n_tiers * tier_d + 2.0)
        zc = max(z_top + 2.55, terrain.sample(wx, wy) + 0.16)
        is_stair = bi in (1, 5)
        steps = 10 if is_stair else n_tiers
        sh = (zc - z_top) / steps
        sd = (n_tiers * tier_d) / steps
        for si in range(steps):
            va = v_inner + si * sd
            vb = va + sd + 0.04
            z_lo = z_top + si * sh
            z_hi = z_top + (si + 1) * sh
            p0, p1 = _local_to_world(ua, va), _local_to_world(ub, va)
            q0, q1 = _local_to_world(ua, vb), _local_to_world(ub, vb)
            add_quad_vc(
                bm, col_layer,
                bm.verts.new((*p0, z_lo - 0.15)), bm.verts.new((*p1, z_lo - 0.15)),
                bm.verts.new((*p1, z_hi)), bm.verts.new((*p0, z_hi)),
                c_riser,
            )
            add_quad_vc(
                bm, col_layer,
                bm.verts.new((*p0, z_hi)), bm.verts.new((*p1, z_hi)),
                bm.verts.new((*q1, z_hi)), bm.verts.new((*q0, z_hi)),
                c_pave if is_stair else c_tread,
            )

    px_c, py_c = _local_to_world(3.0, v_inner + n_tiers * tier_d + 0.35)
    gz_c = max(z_top + 2.4, terrain.sample(px_c, py_c))
    add_box_vc(bm, col_layer, px_c, py_c, gz_c - 1.2, gz_c + 0.55, 0.5 * (u_end - u_start), 0.22, c_riser, c_parapet, rot_rad=TRACK_ROT_RAD)
    n_sw = [_local_to_world(uu, v_inner + n_tiers * tier_d + 2.1) for uu in (-42.0, -14.0, 14.0, 48.0)]
    _draped_strip(bm, col_layer, terrain, n_sw, half_w=1.4, lift=0.20, rgba=c_pave, step_m=10.0)


def _build_south_pavilion_and_west_structures(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    terrain: Any,
    z_top: float,
) -> None:
    """South 2-storey red-roofed Sports Pavilion (`gmaps26_fb_photo_0.jpg`), South dugout, NW podium & tower."""
    c_wall = srgb_hex_to_linear_rgba("#EAE5DC")
    c_roof = srgb_hex_to_linear_rgba("#B6533B")
    c_podium = srgb_hex_to_linear_rgba("#C8C3B9")
    c_recess = srgb_hex_to_linear_rgba("#2B3540")
    c_col = srgb_hex_to_linear_rgba("#F2EFE8")
    c_steel = srgb_hex_to_linear_rgba("#6E7780")
    c_sand = srgb_hex_to_linear_rgba("#DFD0B2")
    c_runway = srgb_hex_to_linear_rgba("#BC7E55")

    px, py, prot = 320.5, -85.6, 0.165
    phx, phy = 8.0, 3.1
    gz_p = max(z_top, terrain.sample(px, py) - 0.05)
    add_box_vc(bm, col_layer, px, py, gz_p - 1.4, gz_p + 1.0, phx + 0.4, phy + 0.6, c_podium, c_podium, rot_rad=prot)
    for si in range(3):
        sx, sy = local_to_world_2d(px, py, 0.0, phy + 0.8 + si * 0.45, prot)
        add_box_vc(bm, col_layer, sx, sy, gz_p - 0.5, gz_p + 0.25 * (3 - si), 4.5, 0.25, c_podium, c_col, rot_rad=prot)
    add_box_vc(bm, col_layer, px, py, gz_p + 1.0, gz_p + 3.4, phx, phy, c_wall, c_wall, rot_rad=prot)
    bx_s, by_s = local_to_world_2d(px, py, 0.0, -phy * 0.42, prot)
    add_box_vc(bm, col_layer, bx_s, by_s, gz_p + 3.4, gz_p + 5.8, phx, phy * 0.55, c_wall, c_wall, rot_rad=prot)
    for sx in (-1.0, 1.0):
        ex, ey = local_to_world_2d(px, py, sx * (phx - 0.28), 0.25, prot)
        add_box_vc(bm, col_layer, ex, ey, gz_p + 3.4, gz_p + 5.8, 0.28, phy * 0.85, c_wall, c_wall, rot_rad=prot)
    rx, ry = local_to_world_2d(px, py, 0.0, 0.2, prot)
    add_box_vc(bm, col_layer, rx, ry, gz_p + 3.4, gz_p + 5.65, phx - 0.55, phy * 0.42, c_recess, c_recess, rot_rad=prot)
    for ci in (-6.5, -2.2, 2.2, 6.5):
        cx_p, cy_p = local_to_world_2d(px, py, ci, phy - 0.28, prot)
        add_box_vc(bm, col_layer, cx_p, cy_p, gz_p + 1.0, gz_p + 5.85, 0.22, 0.22, c_col, c_col, rot_rad=prot)
    fx_r, fy_r = local_to_world_2d(px, py, 0.0, phy - 0.18, prot)
    add_box_vc(bm, col_layer, fx_r, fy_r, gz_p + 4.15, gz_p + 4.30, phx - 0.3, 0.08, c_col, c_col, rot_rad=prot)
    add_gabled_roof_vc(bm, col_layer, px, py, gz_p + 5.8, gz_p + 7.6, phx + 1.1, phy + 1.1, c_roof, c_wall, rot_rad=prot, ridge_along_x=True, soffit_rgba=c_podium)

    dux, duy = _local_to_world(0.0, -61.5)
    add_box_vc(bm, col_layer, dux, duy - 0.65, z_top, z_top + 2.05, 4.2, 0.15, c_recess, c_recess, rot_rad=TRACK_ROT_RAD)
    add_box_vc(bm, col_layer, dux, duy, z_top + 2.05, z_top + 2.25, 4.4, 1.1, c_podium, c_steel, rot_rad=TRACK_ROT_RAD)
    add_box_vc(bm, col_layer, dux, duy, z_top, z_top + 0.45, 3.8, 0.45, c_col, c_col, rot_rad=TRACK_ROT_RAD)

    _add_rect_local(bm, col_layer, -58.5, -18.0, 0.7, 13.5, z_top + LAYER_2, c_runway)
    _add_rect_local(bm, col_layer, -58.5, -34.5, 1.65, 3.8, z_top + LAYER_3, c_sand)  # pit overlaps the runway end

    awx, awy = 232.0, 38.0
    add_box_vc(bm, col_layer, awx, awy, z_top - 0.1, z_top + 0.55, 2.3, 2.3, c_podium, c_col, rot_rad=TRACK_ROT_RAD)
    add_box_vc(bm, col_layer, awx, awy, z_top + 0.55, z_top + 6.5, 0.06, 0.06, c_col, c_col, rot_rad=TRACK_ROT_RAD)

    tx, ty = 240.0, 88.0
    tz0 = max(z_top, terrain.sample(tx, ty)) - 0.4
    add_cylinder_vc(bm, col_layer, tx, ty, tz0, tz0 + 18.0, 0.65, 0.18, 4, c_steel, c_steel)
    add_box_vc(bm, col_layer, tx, ty, tz0 + 17.8, tz0 + 18.4, 1.4, 0.14, c_col, c_col, rot_rad=TRACK_ROT_RAD)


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

    for i, vv in enumerate(range(-74, 94, 8)):
        wx, wy = _local_to_world(65.4, float(vv) + (1.5 if i % 2 else -1.0))
        if _clear_roads(wx, wy, 1.2):
            hand_trees.append((round(wx, 1), round(wy, 1), 1, (1.05, 1.38), i % 4))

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
            if tx < 152.0 or ty > 105.0 or (tx < 168.0 and ty < 12.0):
                continue
            if _clear_roads(tx, ty, 1.5):
                ttype = 0 if (idx % 9 == 4) else 1
                hand_trees.append((round(tx, 1), round(ty, 1), ttype, (0.95, 1.42), (h >> 2) % 4))
                idx += 1

    for i, (tx, ty) in enumerate((
        (184.0, -104.5), (192.0, -103.5), (200.0, -102.5), (208.0, -101.5), (216.0, -100.5),
        (225.0, -99.5), (234.0, -98.5), (244.0, -97.5), (254.0, -96.5), (264.0, -95.2),
        (274.0, -94.0), (284.0, -93.0), (294.0, -91.8), (304.0, -90.5),
        (337.0, -86.8), (345.5, -85.8), (354.5, -84.8), (363.5, -83.8),
    )):
        if _clear_roads(tx, ty, 1.0):
            ttype = 0 if i % 4 == 2 else 1
            hand_trees.append((tx, ty, ttype, (1.10, 1.48), i % 4))

    _ = terrain


def get_main_ground_collider_ring() -> list[tuple[float, float]]:
    """Return sunken bowl + East/North gallery ring so scattered trees populate Oushadha vanam cleanly."""
    return [
        (174.0, -102.0),
        (379.5, -77.5),
        (357.5, 116.5),
        (238.5, 102.5),
        (206.0, 30.0),
        (169.0, -14.0),
    ]


def get_main_ground_tree_belts() -> list[tuple[str, float, float, float, float, float]]:
    """Return local (belt_name, u0, u1, v0, v1, spacing) strips for North/East perimeter shade belts."""
    return [
        ("east_gallery_screen", APRON_EAST_U + 9.0, APRON_EAST_U + 15.0, -76.0, 96.0, 7.0),
        ("north_perimeter", -135.0, APRON_EAST_U + 10.0, 107.0, 138.0, 6.4),
    ]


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
    c_track = srgb_hex_to_linear_rgba("#BC7E55")
    c_track_edge = srgb_hex_to_linear_rgba("#9C6440")
    c_lane = srgb_hex_to_linear_rgba("#E6DCCB")
    c_wear = srgb_hex_to_linear_rgba("#AA9868")
    c_wear_light = srgb_hex_to_linear_rgba("#A2A064")
    c_pitch_line = srgb_hex_to_linear_rgba("#E4E6DC")
    c_goal = srgb_hex_to_linear_rgba("#F6F4EE")

    # 1. Subdivided sunken turf slab shaped strictly over MAIN_GROUND_BOWL_RING (keeps Oushadha vanam wooded!)
    ring = list(terrain_utils.MAIN_GROUND_BOWL_RING)
    grid_n = 10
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

    # 2. Bare red-earth wear + red-earth 400 m track + NW 100 m sprint chute + chalk lanes
    z_wear = z_top + LAYER_1
    _add_patch_local(bm, col_layer, -76.0, -18.0, 18.0, 26.0, z_wear, c_wear_light, segs=12)
    for end_s in (-1.0, 1.0):
        _add_patch_local(bm, col_layer, 0.0, end_s * (PITCH_HALF_L - 6.0), 8.5, 7.0, z_wear, c_wear, segs=8)
    _add_patch_local(bm, col_layer, 0.0, -6.0, 13.0, 18.0, z_wear, c_wear_light, segs=12)

    z_track = z_top + LAYER_2
    _add_stadium_strip(bm, col_layer, TRACK_INNER_RADIUS, TRACK_OUTER_RADIUS, z_track, c_track, skirt_z=z_top + 0.005, skirt_rgba=c_track_edge, arc_segs=14)
    _add_rect_local(bm, col_layer, -0.5 * (TRACK_INNER_RADIUS + TRACK_OUTER_RADIUS), 62.25, 0.5 * TRACK_WIDTH, 23.75, z_top + LAYER_1, c_track)  # chute runs under the bend
    z_lane = z_top + LAYER_3
    for lane_r in (TRACK_INNER_RADIUS + 0.35, TRACK_INNER_RADIUS + TRACK_WIDTH * 0.50, TRACK_OUTER_RADIUS - 0.35):
        _add_stadium_strip(bm, col_layer, lane_r - 0.08, lane_r + 0.08, z_lane, c_lane, arc_segs=14)

    # 3. Football pitch markings + twin main goals + 2 compact cross-pitch training goals (`gmaps26_fb_photo_0.jpg`)
    z_pitch = z_top + LAYER_2
    _add_thin_line_local(bm, col_layer, -PITCH_HALF_W, -PITCH_HALF_L, PITCH_HALF_W, -PITCH_HALF_L, 0.24, z_pitch, c_pitch_line)
    _add_thin_line_local(bm, col_layer, -PITCH_HALF_W, PITCH_HALF_L, PITCH_HALF_W, PITCH_HALF_L, 0.24, z_pitch, c_pitch_line)
    _add_thin_line_local(bm, col_layer, -PITCH_HALF_W, -PITCH_HALF_L, -PITCH_HALF_W, PITCH_HALF_L, 0.24, z_pitch, c_pitch_line)
    _add_thin_line_local(bm, col_layer, PITCH_HALF_W, -PITCH_HALF_L, PITCH_HALF_W, PITCH_HALF_L, 0.24, z_pitch, c_pitch_line)
    _add_thin_line_local(bm, col_layer, -PITCH_HALF_W, 0.0, PITCH_HALF_W, 0.0, 0.20, z_pitch, c_pitch_line)
    for end_s in (-1.0, 1.0):
        gv = end_s * PITCH_HALF_L
        bv = end_s * (PITCH_HALF_L - 16.0)
        _add_thin_line_local(bm, col_layer, -19.5, bv, 19.5, bv, 0.20, z_pitch, c_pitch_line)
        _add_thin_line_local(bm, col_layer, -19.5, bv, -19.5, gv, 0.20, z_pitch, c_pitch_line)
        _add_thin_line_local(bm, col_layer, 19.5, bv, 19.5, gv, 0.20, z_pitch, c_pitch_line)

    _add_goalpost(bm, col_layer, 0.0, -PITCH_HALF_L, 1.0, z_top, c_goal)
    _add_goalpost(bm, col_layer, 0.0, +PITCH_HALF_L, -1.0, z_top, c_goal)
    _add_goalpost(bm, col_layer, -PITCH_HALF_W - 2.0, 8.0, 1.0, z_top, c_goal, goal_hw=2.1, goal_h=1.9, rot_extra=-0.5 * math.pi)
    _add_goalpost(bm, col_layer, PITCH_HALF_W + 2.0, -14.0, 1.0, z_top, c_goal, goal_hw=2.1, goal_h=1.9, rot_extra=0.5 * math.pi)

    # 4. Cricket square + practice nets, East/North stepped descending galleries, South pavilion & East Labs Precinct
    _build_cricket_and_nets(bm, col_layer, z_top, panel_segs)
    _build_east_embankment_and_gallery(bm, col_layer, terrain, z_top, panel_segs)
    _build_north_gallery(bm, col_layer, terrain, z_top)
    _build_south_pavilion_and_west_structures(bm, col_layer, terrain, z_top)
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

    _ = add_tri_vc
