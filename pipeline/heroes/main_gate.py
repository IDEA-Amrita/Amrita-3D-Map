"""Modular Hero generator for Amrita Coimbatore Main Gate, Security Office & Parking Zone.

Replaces the undersized arch overlapping the railway corridor and generic cubes with:
1. `GROUND_MainGateSite`: railway level-crossing shoulders, campus compound wall, the crossing-side
   brick piers / AMRITA signage wings, and the white-piered
   iron-grille fence along the south verge of the approach road.
2. `BLDG_hero_main_gate` (`hero/main-gate`): the Kerala-style timber gatehouse over `way/128964701`
   (`refs/main_gate_irl_user.jpg`) -- 2-storey tower with tiled skirt roof and road balcony, one long
   terracotta hipped roof spanning the road onto timber posts with a west `mukhappu` gable, and a small
   tiled security cabin on the south kerb.
3. `BLDG_hero_security_office` (`hero/security-office`): the white mural-panelled visitor / security
   check shelter on the north kerb west of the gatehouse, with kerb railing and drop-off cone line.
4. `BLDG_hero_students_parking` (`hero/students-parking`): two open-sided covered two-wheeler sheds
   with slim steel pillars and light corrugated gable canopies (NO enclosed window boxes).
5. `BLDG_hero_visitor_parking` (`hero/visitor-parking`): paved Visitor / Car Parking lot with white
   parking bay lines, connector driveway, and minimal low-poly parked cars.
"""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from gate_signage import append_wall_sign
from hero_models.geom_helpers import (
    HERO_PALETTE,
    add_box_vc,
    add_cylinder_vc,
    add_gabled_roof_vc,
    add_hipped_roof_vc,
    add_quad_vc,
    add_tri_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)

# Perimeter compound wall runs ~12.3m north of north rail (-55.4, -408.3), tilted +2.15 deg E-W
WALL_ANCHOR_X = -55.5
WALL_ANCHOR_Y = -396.0
WALL_SLOPE = 0.0375  # dy/dx parallel to northern railway line
WALL_ROT_RAD = math.atan(WALL_SLOPE)

# Landmark coordinates calibrated directly from `pipeline/refs/main_gate_sat.jpg`
GATE_CX = -55.5
GATE_CY = -395.2

SEC_CX = -18.6
SEC_CY = -382.2

# Office Building, Dhanlaxmi Bank & Amrita Nagar Post Office (way/531088187 + way/531088194)
# Calibrated from `pipeline/refs/main_gate_postoffice_sat.jpg` (2026) & `main_gate_postoffice_irl.jpg` (Feb 2026)
OFFICE_CX = -26.8
OFFICE_CY = -338.0
OFFICE_ROT = 0.19

POST_ANNEX_CX = -35.6
POST_ANNEX_CY = -333.4
POST_ANNEX_ROT = 0.19

# Cycle sheds (centre x, centre y, half width, half length, rotation), their dirt yard and roadside wall
CYCLE_SHEDS = ((-51.7, -328.6, 2.3, 10.2, 0.164), (-42.1, -331.4, 2.3, 10.6, 0.21))
CYCLE_YARD = ((-62.1, -321.3), (-57.0, -317.3), (-42.0, -312.6), (-34.6, -315.7), (-35.0, -327.8),
              (-35.5, -345.1), (-38.1, -350.8), (-48.1, -345.6), (-59.4, -329.9))
CYCLE_WALL = (((-70.5, -317.8), (-62.8, -326.2)), ((-57.2, -332.8), (-47.5, -344.2)))

CAR_LOT_CX = 11.1
CAR_LOT_CY = -327.1
CAR_LOT_ROT = 0.20


def _wall_y(x: float) -> float:
    return WALL_ANCHOR_Y + (x - WALL_ANCHOR_X) * WALL_SLOPE


def _blender_to_gltf_xyz(x: float, y: float, z: float) -> list[float]:
    return [round(float(x), 2), round(float(z), 2), round(float(-y), 2)]


def _make_vcol_material(name: str, roughness: float = 0.80) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new(type="ShaderNodeBsdfPrincipled")
    vcol = nt.nodes.new(type="ShaderNodeVertexColor")
    vcol.layer_name = "Color"
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def _link_bmesh_object(
    mesh_name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bm.normal_update()
    mesh = bpy.data.meshes.new(name=mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(mesh_name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _add_ground_quad_offset(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    cx: float,
    cy: float,
    hx: float,
    hy: float,
    z_top: float,
    rgba: tuple[float, float, float, float],
    rot_rad: float = 0.0,
    offset_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    ox, oy, oz = offset_xyz
    ca, sa = math.cos(rot_rad), math.sin(rot_rad)
    corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    verts = [
        bm.verts.new((cx + lx * ca - ly * sa - ox, cy + lx * sa + ly * ca - oy, z_top - oz))
        for lx, ly in corners
    ]
    add_quad_vc(bm, col_layer, verts[0], verts[1], verts[2], verts[3], rgba)


def _add_boom_barrier(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    ped_x: float,
    ped_y: float,
    arm_dir_rad: float,
    arm_len: float,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> None:
    """Emit a checkpoint pedestal and horizontal red-and-white striped boom barrier."""
    c_post = srgb_hex_to_linear_rgba("#D69E2E")
    c_base = srgb_hex_to_linear_rgba("#2D333B")
    c_red = srgb_hex_to_linear_rgba("#D63333")
    c_white = srgb_hex_to_linear_rgba("#F6F4EE")

    pz = terrain.sample(ped_x, ped_y)
    add_box_vc(
        bm, col_layer, ped_x, ped_y, pz - 0.5, pz + 0.16,
        0.34, 0.34, c_base, c_base, rot_rad=arm_dir_rad, offset_xyz=offset_xyz,
    )
    add_box_vc(
        bm, col_layer, ped_x, ped_y, pz + 0.16, pz + 1.08,
        0.20, 0.20, c_post, c_base, rot_rad=arm_dir_rad, offset_xyz=offset_xyz,
    )
    # 5 alternating red/white arm segments
    segs = 5
    seg_len = arm_len / segs
    for i in range(segs):
        dist = 0.25 + (i + 0.5) * seg_len
        sx = ped_x + dist * math.cos(arm_dir_rad)
        sy = ped_y + dist * math.sin(arm_dir_rad)
        col = c_red if i % 2 == 0 else c_white
        add_box_vc(
            bm, col_layer, sx, sy, pz + 0.88, pz + 1.00,
            seg_len * 0.49, 0.06, col, col, rot_rad=arm_dir_rad, emit_bottom=True, offset_xyz=offset_xyz,
        )


# OSM `way/128964701` south of the level crossing down to the flared T-junction at Ettimadai Railway Station Rd
EW_ROAD_PTS: list[tuple[float, float]] = [
    (-86.0, -570.8),
    (-68.0, -570.0),
    (-54.3, -569.0),
    (-36.0, -567.8),
    (-18.0, -566.2),
    (0.0, -563.6),
    (18.0, -560.6),
    (44.0, -555.6),
]
EW_HALF_W = 2.75

SOUTH_ROAD_PTS = [(-55.7, -417.2), (-54.9, -454.2), (-54.3, -554.5)]
SOUTH_ROAD_START_Y = -417.7   # just south of the concrete crossing plate
SOUTH_GATE_FLARE_Y = -554.5   # twin entrance pillars sit at y = -556.5; flared mouth starts at -554.5


def _ew_road_y(x: float) -> float:
    """Interpolated centerline Y of E-W Ettimadai Railway Station Rd (`way/85242110`)."""
    if x <= EW_ROAD_PTS[0][0]:
        return EW_ROAD_PTS[0][1]
    for (ax, ay), (bx, by) in zip(EW_ROAD_PTS[:-1], EW_ROAD_PTS[1:]):
        if x <= bx:
            t = (x - ax) / ((bx - ax) or 1e-6)
            return ay + (by - ay) * t
    return EW_ROAD_PTS[-1][1]


def _quad_facing(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    pts: list[tuple[float, float, float]],
    out_dir: tuple[float, float, float],
    rgba: tuple[float, float, float, float],
) -> None:
    """Emit a quad from 4 ordered world points, flipped if needed so its normal points along out_dir."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts[0], pts[1], pts[2]
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    if nx * out_dir[0] + ny * out_dir[1] + nz * out_dir[2] < 0:
        pts = list(reversed(pts))
    v = [bm.verts.new(p) for p in pts]
    add_quad_vc(bm, col_layer, v[0], v[1], v[2], v[3], rgba)


def _add_beam(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    half_w: float,
    rgba: tuple[float, float, float, float],
) -> None:
    """Square-section beam between two world points (4 sides + far end cap)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = dx / length, dy / length, dz / length
    sx, sy, sz = dy, -dx, 0.0                     # horizontal side vector
    sl = math.hypot(sx, sy) or 1.0
    sx, sy = sx / sl, sy / sl
    ux, uy, uz = sy * dz - sz * dy, sz * dx - sx * dz, sx * dy - sy * dx
    corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

    def c(p: tuple[float, float, float], a: int, b: int) -> tuple[float, float, float]:
        return (p[0] + (sx * a + ux * b) * half_w, p[1] + (sy * a + uy * b) * half_w, p[2] + (sz * a + uz * b) * half_w)

    for i in range(4):
        a0, b0 = corners[i]
        a1, b1 = corners[(i + 1) % 4]
        out = (sx * (a0 + a1) + ux * (b0 + b1), sy * (a0 + a1) + uy * (b0 + b1), sz * (a0 + a1) + uz * (b0 + b1))
        _quad_facing(bm, col_layer, [c(p0, a0, b0), c(p0, a1, b1), c(p1, a1, b1), c(p1, a0, b0)], out, rgba)
    _quad_facing(bm, col_layer, [c(p1, a, b) for a, b in corners], (dx, dy, dz), rgba)


def _add_level_crossing_gate(
    bm: bmesh.types.BMesh, col_layer: Any, terrain: Any, px: float, py: float, span_dir: float,
) -> None:
    """Indian Railways lifting-barrier gate: striped pedestal with counterweight and a red/white boom.

    The boom is shown raised (open, ~78 deg) over the carriageway it closes, with a rest post opposite.
    """
    c_yellow = srgb_hex_to_linear_rgba("#E5C544")
    c_black = srgb_hex_to_linear_rgba("#2C3035")
    c_red = srgb_hex_to_linear_rgba("#D63333")
    c_white = srgb_hex_to_linear_rgba("#F6F4EE")
    c_lamp = srgb_hex_to_linear_rgba("#E04A3A")

    pz = terrain.sample(px, py)
    add_box_vc(bm, col_layer, px, py, pz - 0.5, pz + 0.25, 0.42, 0.42, c_black, c_black)
    add_box_vc(bm, col_layer, px, py, pz + 0.25, pz + 0.75, 0.26, 0.26, c_yellow, c_yellow)
    add_box_vc(bm, col_layer, px, py, pz + 0.75, pz + 1.25, 0.26, 0.26, c_black, c_black)
    add_box_vc(bm, col_layer, px, py, pz + 1.25, pz + 1.45, 0.26, 0.26, c_yellow, c_black)

    pivot = (px, py, pz + 1.35)
    ang = math.radians(78.0)
    arm_len, segs = 6.6, 6
    dir3 = (span_dir * math.cos(ang), 0.0, math.sin(ang))
    for i in range(segs):
        a = 0.3 + i * arm_len / segs
        b = 0.3 + (i + 1) * arm_len / segs
        p0 = (pivot[0] + dir3[0] * a, pivot[1], pivot[2] + dir3[2] * a)
        p1 = (pivot[0] + dir3[0] * b, pivot[1], pivot[2] + dir3[2] * b)
        _add_beam(bm, col_layer, p0, p1, 0.07, c_red if i % 2 == 0 else c_white)
    # Counterweight stub behind the pivot
    _add_beam(bm, col_layer, pivot, (pivot[0] - dir3[0] * 0.9, pivot[1], pivot[2] - dir3[2] * 0.9), 0.16, c_black)
    # Rest post on the far kerb and a red warning lamp head on the pedestal side
    rx = px + span_dir * 7.3
    rz = terrain.sample(rx, py)
    add_box_vc(bm, col_layer, rx, py, rz - 0.4, rz + 0.95, 0.09, 0.09, c_black, c_yellow)
    add_box_vc(bm, col_layer, px - span_dir * 0.6, py, pz - 0.3, pz + 2.6, 0.06, 0.06, c_black, c_black)
    add_box_vc(bm, col_layer, px - span_dir * 0.6, py, pz + 2.35, pz + 2.65, 0.16, 0.12, c_lamp, c_black)


def _append_south_approach_road(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Asphalt carriageway, black/yellow kerbs, flared T-junction mouth, speed hump & gate barricade."""
    c_asphalt = srgb_hex_to_linear_rgba("#9EA4AB")
    c_kerbs = (srgb_hex_to_linear_rgba("#2C3035"), srgb_hex_to_linear_rgba("#ECE9E0"))
    c_stripe = srgb_hex_to_linear_rgba("#ECE9E0")
    c_hump = srgb_hex_to_linear_rgba("#3A3F45")
    half_w, kerb_w = 2.40, 0.42
    z_road, z_kerb, z_mark = 0.270, 0.320, 0.320

    # Resample the N-S run down to SOUTH_GATE_FLARE_Y (-554.5)
    poly = [(SOUTH_ROAD_PTS[0][0], SOUTH_ROAD_START_Y)] + list(SOUTH_ROAD_PTS[1:])
    samples: list[tuple[float, float]] = [poly[0]]
    for (ax, ay), (bx, by) in zip(poly[:-1], poly[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay) / 4.2)))
        for k in range(1, n + 1):
            samples.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))

    def normal(i: int) -> tuple[float, float]:
        a = samples[max(0, i - 1)]
        b = samples[min(len(samples) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy) or 1.0
        return (dy / d, -dx / d)  # right-hand side when heading south (-y) is west (-x)

    def pt(i: int, off: float, dz: float) -> tuple[float, float, float]:
        x, y = samples[i]
        nx, ny = normal(i)
        wx, wy = x + nx * off, y + ny * off
        return (wx, wy, terrain.sample(wx, wy) + dz)

    for i in range(len(samples) - 1):
        _quad_facing(bm, col_layer, [pt(i, -half_w, z_road), pt(i, half_w, z_road), pt(i + 1, half_w, z_road),
                                      pt(i + 1, -half_w, z_road)], (0.0, 0.0, 1.0), c_asphalt)
        my = 0.5 * (samples[i][1] + samples[i + 1][1])
        col = c_kerbs[i % 2]
        for side in (-1.0, 1.0):
            # Stop kerbs cleanly at gate entrance (-555.0) and leave West Parking driveway break on East side (side = -1)
            if my < -555.0:
                continue
            if side < 0.0 and -502.5 <= my <= -488.5:
                continue
            a_in, a_out = side * half_w, side * (half_w + kerb_w)
            _quad_facing(bm, col_layer, [pt(i, a_in, z_kerb), pt(i, a_out, z_kerb), pt(i + 1, a_out, z_kerb),
                                          pt(i + 1, a_in, z_kerb)], (0.0, 0.0, 1.0), col)
            nx, ny = normal(i)
            skirt = (col[0] * 0.72, col[1] * 0.72, col[2] * 0.72, 1.0)
            q0, q1 = pt(i, a_out, z_kerb), pt(i + 1, a_out, z_kerb)
            _quad_facing(bm, col_layer, [(q0[0], q0[1], q0[2] - 0.45), (q1[0], q1[1], q1[2] - 0.45), q1, q0],
                         (nx * side, ny * side, 0.0), skirt)

    # Dashed white centerline along Amrita Univ Main Rd (y = -424 .. -554)
    for dash_y in range(-425, -553, -9):
        cx0 = -55.6 + (-54.3 + 55.6) * ((dash_y + 417.2) / (-554.5 + 417.2))
        _add_ground_quad_offset(bm, col_layer, cx0, float(dash_y), 0.08, 1.65, terrain.sample(cx0, dash_y) + z_mark, c_stripe)

    # Smooth flared asphalt mouth from SOUTH_GATE_FLARE_Y (-554.5) down to exact N edge of Ettimadai Rd
    cx_end, cy_end = samples[-1]
    nx_end, ny_end = normal(len(samples) - 1)
    # Left (west) & right (east) edges at t=0 match last straight row; at t=1 snap to [-60.3, -48.3] on _ew_road_y + EW_HALF_W
    w_x0, w_y0 = cx_end + nx_end * half_w, cy_end + ny_end * half_w
    e_x0, e_y0 = cx_end - nx_end * half_w, cy_end - ny_end * half_w
    w_x1, w_y1 = -60.3, _ew_road_y(-60.3) + EW_HALF_W
    c_x1, c_y1 = -54.3, _ew_road_y(-54.3) + EW_HALF_W
    e_x1, e_y1 = -48.3, _ew_road_y(-48.3) + EW_HALF_W

    def _flare_pts(t: float) -> list[tuple[float, float, float]]:
        ease = t ** 1.45
        wlx = w_x0 + (w_x1 - w_x0) * ease
        elx = e_x0 + (e_x1 - e_x0) * ease
        wly = w_y0 + (w_y1 - w_y0) * t
        ely = e_y0 + (e_y1 - e_y0) * t
        mx = 0.5 * (wlx + elx)
        my = 0.5 * (wly + ely) if t < 0.999 else c_y1
        if t >= 0.999:
            mx = c_x1
        return [
            (wlx, wly, terrain.sample(wlx, wly) + z_road),
            (mx, my, terrain.sample(mx, my) + z_road),
            (elx, ely, terrain.sample(elx, ely) + z_road),
        ]

    prev_row = _flare_pts(0.0)
    for k in range(1, 5):
        row = _flare_pts(k / 4.0)
        _quad_facing(bm, col_layer, [prev_row[0], prev_row[1], row[1], row[0]], (0.0, 0.0, 1.0), c_asphalt)
        _quad_facing(bm, col_layer, [prev_row[1], prev_row[2], row[2], row[1]], (0.0, 0.0, 1.0), c_asphalt)
        prev_row = row

    # White-striped speed hump inside the gate (Street View)
    hz = terrain.sample(-54.3, -552.0) + z_mark
    for si in range(7):
        sx = -56.4 + si * 0.70
        _add_ground_quad_offset(bm, col_layer, sx, -552.0, 0.35, 0.40, hz, c_stripe if si % 2 == 0 else c_hump)


def _emit_organic_mound(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    cx: float,
    cy: float,
    z0: float,
    rx: float,
    ry: float,
    h: float,
    rgba: tuple[float, float, float, float],
    rot_rad: float = 0.0,
) -> None:
    """Emit a 6-sided soft-domed shrub/bougainvillea mound rooted below z0."""
    ca, sa = math.cos(rot_rad), math.sin(rot_rad)
    n_sides = 6
    base_ring: list[bmesh.types.BMVert] = []
    mid_ring: list[bmesh.types.BMVert] = []
    for i in range(n_sides):
        ang = (2.0 * math.pi * i) / n_sides
        lx, ly = math.cos(ang), math.sin(ang)
        wx_b = cx + (lx * rx * 0.96) * ca - (ly * ry * 0.96) * sa
        wy_b = cy + (lx * rx * 0.96) * sa + (ly * ry * 0.96) * ca
        wx_m = cx + (lx * rx * 1.03) * ca - (ly * ry * 1.03) * sa
        wy_m = cy + (lx * rx * 1.03) * sa + (ly * ry * 1.03) * ca
        base_ring.append(bm.verts.new((wx_b, wy_b, z0 - 0.22)))
        mid_ring.append(bm.verts.new((wx_m, wy_m, z0 + h * 0.54)))
    apex = bm.verts.new((cx, cy, z0 + h))
    shade_bot = (rgba[0] * 0.80, rgba[1] * 0.80, rgba[2] * 0.80, 1.0)
    for i in range(n_sides):
        j = (i + 1) % n_sides
        add_quad_vc(bm, col_layer, base_ring[i], base_ring[j], mid_ring[j], mid_ring[i], shade_bot)
        add_tri_vc(bm, col_layer, (mid_ring[i], mid_ring[j], apex), rgba)


def _append_wall_verge_and_flora(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Red-brown Coimbatore laterite dirt verge along the compound wall with irregular shrubs & bougainvillea."""
    c_dirts = (
        srgb_hex_to_linear_rgba("#9B7553"),
        srgb_hex_to_linear_rgba("#8D6848"),
        srgb_hex_to_linear_rgba("#A88663"),
    )
    c_dirt_edge = srgb_hex_to_linear_rgba("#6E5138")
    c_shrubs = (
        srgb_hex_to_linear_rgba("#2E5B2D"),
        srgb_hex_to_linear_rgba("#3F6F36"),
        srgb_hex_to_linear_rgba("#51803B"),
        srgb_hex_to_linear_rgba("#356130"),
    )
    c_boug = (
        srgb_hex_to_linear_rgba("#C83268"),
        srgb_hex_to_linear_rgba("#DF4F84"),
        srgb_hex_to_linear_rgba("#B52B5C"),
    )

    def _w_south(x: float) -> float:
        return 3.0 + 0.70 * math.sin(0.085 * x) + 0.40 * math.cos(0.19 * x)

    def _w_north(x: float) -> float:
        return 0.95 + 0.25 * math.sin(0.14 * x + 1.0)

    # 1. Draped organic red-brown laterite dirt verge along both spans (broken cleanly across crossing road)
    for x0, x1 in ((-158.0, -61.8), (-49.2, 118.0)):
        n_strips = max(2, int(round((x1 - x0) / 5.5)))
        dx = (x1 - x0) / n_strips
        prev_s: bmesh.types.BMVert | None = None
        prev_n: bmesh.types.BMVert | None = None
        for i in range(n_strips + 1):
            vx = x0 + i * dx
            yc = _wall_y(vx)
            ys = yc - _w_south(vx)
            yn = yc + _w_north(vx)
            vs = bm.verts.new((vx, ys, terrain.sample(vx, ys) + 0.11))
            vn = bm.verts.new((vx, yn, terrain.sample(vx, yn) + 0.11))
            if prev_s is not None and prev_n is not None:
                add_quad_vc(bm, col_layer, prev_s, vs, vn, prev_n, c_dirts[(i * 7) % len(c_dirts)])
                bs0 = bm.verts.new((prev_s.co.x, prev_s.co.y, prev_s.co.z - 0.30))
                bs1 = bm.verts.new((vs.co.x, vs.co.y, vs.co.z - 0.30))
                add_quad_vc(bm, col_layer, bs0, bs1, vs, prev_s, c_dirt_edge)
                bn0 = bm.verts.new((prev_n.co.x, prev_n.co.y, prev_n.co.z - 0.30))
                bn1 = bm.verts.new((vn.co.x, vn.co.y, vn.co.z - 0.30))
                add_quad_vc(bm, col_layer, vn, bn1, bn0, prev_n, c_dirt_edge)
            prev_s, prev_n = vs, vn

    # 2. Irregular shrubs & climbing bougainvillea (non-uniform strides + natural clusters, NOT evenly spaced)
    rng = random.Random(20261212)
    for x0, x1 in ((-148.0, -63.0), (-47.5, 110.0)):
        cx = x0 + rng.uniform(0.5, 3.0)
        while cx <= x1:
            n_clump = 2 if rng.random() < 0.42 else 1
            for ci in range(n_clump):
                sx = cx + (0.0 if ci == 0 else rng.uniform(1.2, 2.3))
                if sx > x1:
                    break
                # Most mounds sit along the south dirt verge; some hug the north wall foot away from the kerb fence
                on_south = (rng.random() < 0.78) or (-48.5 <= sx <= -17.5)
                off_y = -rng.uniform(0.55, 2.05) if on_south else rng.uniform(0.55, 1.25)
                sy = _wall_y(sx) + off_y
                sz = terrain.sample(sx, sy)
                rx = rng.uniform(0.65, 1.38)
                ry = rng.uniform(0.58, 1.15)
                sh = rng.uniform(0.68, 1.50)
                _emit_organic_mound(bm, col_layer, sx, sy, sz, rx, ry, sh, rng.choice(c_shrubs), rng.uniform(0.0, math.pi))

                # ~45% of clumps carry climbing magenta-pink bougainvillea anchored into a grounded green bush against the wall
                if rng.random() < 0.48:
                    bx = sx + rng.uniform(-0.30, 0.30)
                    spills_over = rng.random() < 0.35
                    side_sign = -1.0 if on_south else 1.0
                    by_green = _wall_y(bx) + side_sign * 0.42
                    gz_base = terrain.sample(bx, by_green)
                    stem_h = rng.uniform(2.05, 2.45) if spills_over else rng.uniform(1.45, 1.95)
                    _emit_organic_mound(
                        bm, col_layer, bx, by_green, gz_base,
                        rng.uniform(0.75, 1.15), rng.uniform(0.48, 0.72), stem_h,
                        rng.choice(c_shrubs), WALL_ROT_RAD,
                    )
                    # 2 overlapping asymmetrical magenta-pink flower lobes nestled directly into the green climber & wall
                    bcol = rng.choice(c_boug)
                    for lobe_i in range(2):
                        lx = bx + (-0.32 if lobe_i == 0 else 0.36) + rng.uniform(-0.08, 0.08)
                        ly = _wall_y(lx) + (side_sign * 0.12 if (spills_over and lobe_i == 0) else side_sign * 0.32)
                        lz_base = terrain.sample(lx, ly) + (
                            rng.uniform(1.85, 2.15) if (spills_over and lobe_i == 0) else rng.uniform(0.68, 1.22)
                        )
                        _emit_organic_mound(
                            bm, col_layer, lx, ly, lz_base,
                            rng.uniform(0.52, 0.88), rng.uniform(0.36, 0.56), rng.uniform(0.42, 0.68),
                            bcol, WALL_ROT_RAD + rng.uniform(-0.20, 0.20),
                        )
            cx += rng.uniform(3.2, 9.8)

    # Irregular shrubs & bougainvillea spilling against the inner approach kerb fence (`main_gate_irl_user.jpg`)
    for kx, ky, rx, ry, sh, has_boug in (
        (-43.6, -389.8, 1.05, 0.72, 1.35, True),
        (-34.2, -389.2, 0.92, 0.65, 1.10, False),
        (-25.9, -388.6, 1.15, 0.78, 1.45, True),
    ):
        kz = terrain.sample(kx, ky)
        _emit_organic_mound(bm, col_layer, kx, ky, kz, rx, ry, sh, c_shrubs[1], 0.15)
        if has_boug:
            _emit_organic_mound(bm, col_layer, kx + 0.25, ky - 0.12, kz + 0.62, 0.68, 0.48, 0.65, c_boug[0], 0.25)
            _emit_organic_mound(bm, col_layer, kx - 0.28, ky + 0.08, kz + 0.75, 0.52, 0.42, 0.55, c_boug[1], 0.05)


def _append_gate_lamp_posts(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Campus galvanized steel arched streetlamps near the gate + west railway-crossing floodlight mast."""
    c_conc = srgb_hex_to_linear_rgba("#989DA3")
    c_steel = srgb_hex_to_linear_rgba("#B2B8BE")
    c_sleeve = srgb_hex_to_linear_rgba("#2B3036")
    c_head = srgb_hex_to_linear_rgba("#D8DCE0")
    c_lens = srgb_hex_to_linear_rgba("#FFF2CC")

    # 1. Four campus streetlamps on chamfered grey concrete pedestals near the crossing gate & approach
    for lx, ly, arm_ang in (
        (-60.6, -390.8, 0.0),
        (-48.6, -391.2, math.pi),
        (-34.8, -387.5, 0.5 * math.pi),
        (-10.2, -386.6, 0.5 * math.pi),
    ):
        lz = terrain.sample(lx, ly)
        add_box_vc(bm, col_layer, lx, ly, lz - 0.5, lz + 0.58, 0.24, 0.24, c_conc, c_conc, rot_rad=arm_ang)
        add_cylinder_vc(bm, col_layer, lx, ly, lz + 0.58, lz + 6.15, 0.08, 0.055, 6, c_steel, c_steel)
        p_top = (lx, ly, lz + 5.95)
        p_arm = (lx + 1.35 * math.cos(arm_ang), ly + 1.35 * math.sin(arm_ang), lz + 6.55)
        _add_beam(bm, col_layer, p_top, p_arm, 0.045, c_steel)
        add_box_vc(bm, col_layer, p_arm[0], p_arm[1], p_arm[2] - 0.06, p_arm[2] + 0.08, 0.24, 0.13, c_head, c_head, rot_rad=arm_ang, emit_bottom=True)
        add_box_vc(bm, col_layer, p_arm[0], p_arm[1], p_arm[2] - 0.09, p_arm[2] - 0.05, 0.19, 0.10, c_lens, c_lens, rot_rad=arm_ang, emit_bottom=True)

    # 2. Heavy railway-crossing floodlight mast on outer west verge (`ptMO2l2Tn2o` 2:03 & 2:08)
    mx, my = -63.8, -399.8
    mz = terrain.sample(mx, my)
    add_box_vc(bm, col_layer, mx, my, mz - 0.6, mz + 0.75, 0.42, 0.42, c_conc, c_conc, rot_rad=WALL_ROT_RAD)
    add_cylinder_vc(bm, col_layer, mx, my, mz + 0.75, mz + 1.65, 0.16, 0.16, 6, c_sleeve, c_sleeve)
    add_cylinder_vc(bm, col_layer, mx, my, mz + 1.65, mz + 8.55, 0.11, 0.075, 6, c_steel, c_steel)
    add_box_vc(bm, col_layer, mx + 0.2, my - 0.2, mz + 8.35, mz + 8.65, 0.45, 0.16, c_head, c_lens, rot_rad=-0.25 * math.pi, emit_bottom=True)


def _build_site_crossing_and_wall(terrain: Any, mat: bpy.types.Material) -> None:
    """Build railway level-crossing road apron/shoulders and solid warm-cream campus perimeter compound wall."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    c_stripe = srgb_hex_to_linear_rgba("#E8D24A")
    c_dark = srgb_hex_to_linear_rgba("#25292E")
    c_stone = srgb_hex_to_linear_rgba("#5E5A54")
    c_brick = srgb_hex_to_linear_rgba("#9C5840")
    c_cream = srgb_hex_to_linear_rgba("#DFD2BC")
    c_pillar = srgb_hex_to_linear_rgba("#D7C8AE")
    c_tile = srgb_hex_to_linear_rgba("#B45A3C")
    c_tile_dk = srgb_hex_to_linear_rgba("#88412A")

    # 1. Railway level crossing (rails at y -408.3 / -417.2): warning posts, lifting-barrier gates on both
    #    approaches, and the approach road extended south of the tracks (campus roads stop at the rails)
    south = bmesh.new()
    south_col = south.loops.layers.color.new("Color")
    _append_south_approach_road(south, south_col, terrain)
    _append_south_rail_corridor(south, south_col, terrain)
    _link_bmesh_object("GROUND_SouthEntrance", south, mat)
    _add_level_crossing_gate(bm, col_layer, terrain, -51.85, -403.0, -1.0)  # north approach, arm spans west
    _add_level_crossing_gate(bm, col_layer, terrain, -59.35, -422.4, 1.0)   # south approach, arm spans east
    for lx, ly in ((-55.55, -420.5), (-55.55, -404.2)):
        for side in (-1.0, 1.0):
            bx, by = lx + side * 4.4, ly
            bz = terrain.sample(bx, by)
            add_box_vc(bm, col_layer, bx, by, bz - 0.4, bz + 0.9, 0.16, 0.16, c_dark, c_stripe)
            add_box_vc(bm, col_layer, bx, by, bz + 0.9, bz + 1.45, 0.18, 0.18, c_stripe, c_dark)

    # 2. Solid 2.4 m Warm-Cream Campus Compound Wall parallel to northern railway tracks (gap [-61.8 .. -49.2] at Main Gate)
    for x0, x1, bay_w in ((-165.0, -61.8, 5.5), (-49.2, 122.0, 5.5), (122.0, 415.0, 6.0)):
        span = x1 - x0
        steps = max(2, int(round(span / bay_w)))
        dx_step = span / steps
        for i in range(steps):
            xa = x0 + i * dx_step
            xb = x0 + (i + 1) * dx_step
            xm = 0.5 * (xa + xb)
            ym = _wall_y(xm)
            zm = terrain.sample(xm, ym)
            half_seg = math.hypot(xb - xa, _wall_y(xb) - _wall_y(xa)) * 0.5
            # Rough stone base + brick reveal course (in hero range) + thick warm-cream body + terracotta tiled coping
            if xm <= 122.0:
                add_box_vc(bm, col_layer, xm, ym, zm - 1.5, zm + 0.52, half_seg, 0.35, c_stone, c_stone, rot_rad=WALL_ROT_RAD)
                add_box_vc(bm, col_layer, xm, ym, zm + 0.52, zm + 0.78, half_seg, 0.32, c_brick, c_brick, rot_rad=WALL_ROT_RAD)
            else:
                add_box_vc(bm, col_layer, xm, ym, zm - 1.5, zm + 0.78, half_seg, 0.35, c_stone, c_stone, rot_rad=WALL_ROT_RAD)
            add_box_vc(bm, col_layer, xm, ym, zm + 0.78, zm + 2.38, half_seg, 0.28, c_cream, c_cream, rot_rad=WALL_ROT_RAD)
            add_gabled_roof_vc(
                bm, col_layer, xm, ym, zm + 2.38, zm + 2.62, half_seg + 0.04, 0.38,
                c_tile, c_tile_dk, rot_rad=WALL_ROT_RAD, ridge_along_x=True, soffit_rgba=c_tile_dk,
            )

        # Capped masonry pillars every 5.5-6.0 m along the compound wall (skipping the big crossing gate piers)
        for i in range(steps + 1):
            px = x0 + i * dx_step
            if abs(px + 61.8) < 0.2 or abs(px + 49.2) < 0.2:
                continue
            py = _wall_y(px)
            pz = terrain.sample(px, py)
            add_box_vc(bm, col_layer, px, py, pz - 1.5, pz + 0.78, 0.44, 0.44, c_stone, c_stone, rot_rad=WALL_ROT_RAD)
            add_box_vc(bm, col_layer, px, py, pz + 0.78, pz + 2.62, 0.38, 0.38, c_pillar, c_pillar, rot_rad=WALL_ROT_RAD)
            add_box_vc(bm, col_layer, px, py, pz + 2.62, pz + 2.74, 0.48, 0.48, c_brick, c_brick, rot_rad=WALL_ROT_RAD)
            add_hipped_roof_vc(
                bm, col_layer, px, py, pz + 2.74, pz + 3.06, 0.52, 0.52,
                c_tile, rot_rad=WALL_ROT_RAD, soffit_rgba=c_tile_dk,
            )

    _append_wall_verge_and_flora(bm, col_layer, terrain)
    _append_crossing_gate(bm, col_layer, terrain)
    _append_gate_lamp_posts(bm, col_layer, terrain)
    _append_south_kerb_fence(bm, col_layer, terrain)

    _link_bmesh_object("GROUND_MainGateSite", bm, mat)


def _south_wing_y(x: float) -> float:
    """South face Y of the south compound wall / entrance forecourt north boundary."""
    if x <= -39.3:
        return -559.9
    t = (x + 39.3) / (6.4 + 39.3)
    base_y = -559.9 + (-554.6 + 559.9) * max(0.0, min(1.0, t))
    # Subtle concave alcove jog around x in [-3.0, +1.0] (verified Street View)
    if -3.0 <= x <= 1.0:
        return base_y + 1.15 * math.sin(math.pi * (x + 3.0) / 4.0)
    return base_y


def _append_south_rail_corridor(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """South-of-railway entrance corridor: E-W Ettimadai Rd, paver apron & benches, traditional compound wall,
    sandy Bus & Student Parking Compound with West vehicle driveway, covered shelter, and parked buses/scooters.
    """
    c_asphalt = srgb_hex_to_linear_rgba("#9EA4AB")
    c_shoulder = srgb_hex_to_linear_rgba("#7E848A")
    c_shoulder_dk = srgb_hex_to_linear_rgba("#5E646A")
    c_paver = srgb_hex_to_linear_rgba("#B4B6B8")
    c_paver_edge = srgb_hex_to_linear_rgba("#8E9296")
    c_stripe = srgb_hex_to_linear_rgba("#ECE9E0")
    c_bench = srgb_hex_to_linear_rgba("#D6D2C9")
    c_bench_leg = srgb_hex_to_linear_rgba("#6E7276")
    c_sand = srgb_hex_to_linear_rgba("#C8BC9F")
    c_sand_wear = srgb_hex_to_linear_rgba("#B2A68C")
    c_skirt = srgb_hex_to_linear_rgba("#8F8571")
    c_stone_plinth = srgb_hex_to_linear_rgba("#4A4E52")
    c_wall = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_brick = srgb_hex_to_linear_rgba("#B86042")
    c_coping = srgb_hex_to_linear_rgba("#9E5B42")
    c_grille = srgb_hex_to_linear_rgba("#252A30")
    c_lantern = srgb_hex_to_linear_rgba("#ECECE6")
    c_lantern_cap = srgb_hex_to_linear_rgba("#4A4F55")
    c_metal_roof = srgb_hex_to_linear_rgba("#C2C7CC")
    c_metal_under = srgb_hex_to_linear_rgba("#8C9299")
    c_steel = srgb_hex_to_linear_rgba("#383E46")
    c_pad = srgb_hex_to_linear_rgba("#B2AEA6")
    c_bus_yellow = srgb_hex_to_linear_rgba("#E2A822")
    c_bus_roof = srgb_hex_to_linear_rgba("#F4F2EC")
    c_glass = srgb_hex_to_linear_rgba("#232930")
    c_dark = srgb_hex_to_linear_rgba("#1B1E23")
    c_scoot = srgb_hex_to_linear_rgba("#B84839")
    c_scoot2 = srgb_hex_to_linear_rgba("#3E5B75")

    # 1. E-W Ettimadai Railway Station Rd (`EW_ROAD_PTS`) using exact N-S junction x-anchors so there is zero clash
    ew_xs = sorted({p[0] for p in EW_ROAD_PTS} | {-60.3, -48.3, -43.5, -39.0, -28.0, -8.0, 8.0, 28.0})
    for xa, xb in zip(ew_xs[:-1], ew_xs[1:]):
        ya_c, yb_c = _ew_road_y(xa), _ew_road_y(xb)
        ya_s, ya_n = ya_c - EW_HALF_W, ya_c + EW_HALF_W
        yb_s, yb_n = yb_c - EW_HALF_W, yb_c + EW_HALF_W
        vs0 = bm.verts.new((xa, ya_s, terrain.sample(xa, ya_s) + 0.270))
        vn0 = bm.verts.new((xa, ya_n, terrain.sample(xa, ya_n) + 0.270))
        vs1 = bm.verts.new((xb, yb_s, terrain.sample(xb, yb_s) + 0.270))
        vn1 = bm.verts.new((xb, yb_n, terrain.sample(xb, yb_n) + 0.270))
        add_quad_vc(bm, col_layer, vs0, vs1, vn1, vn0, c_asphalt)

        mx = 0.5 * (xa + xb)
        # Low grey concrete shoulder edgestones; break north shoulder across the flared entrance mouth [-60.3, -48.3]
        for side, y_edge0, y_edge1 in ((-1.0, ya_s, yb_s), (1.0, ya_n, yb_n)):
            if side > 0.0 and -60.3 <= mx <= -48.3:
                continue
            sh_w = 0.26 * side
            k0 = bm.verts.new((xa, y_edge0, terrain.sample(xa, y_edge0) + 0.282))
            k1 = bm.verts.new((xb, y_edge1, terrain.sample(xb, y_edge1) + 0.282))
            k2 = bm.verts.new((xb, y_edge1 + sh_w, terrain.sample(xb, y_edge1 + sh_w) + 0.282))
            k3 = bm.verts.new((xa, y_edge0 + sh_w, terrain.sample(xa, y_edge0 + sh_w) + 0.282))
            b2 = bm.verts.new((xb, y_edge1 + sh_w, terrain.sample(xb, y_edge1 + sh_w) - 0.18))
            b3 = bm.verts.new((xa, y_edge0 + sh_w, terrain.sample(xa, y_edge0 + sh_w) - 0.18))
            if side > 0:
                add_quad_vc(bm, col_layer, k0, k1, k2, k3, c_shoulder)
                add_quad_vc(bm, col_layer, k3, k2, b2, b3, c_shoulder_dk)
            else:
                add_quad_vc(bm, col_layer, k3, k2, k1, k0, c_shoulder)
                add_quad_vc(bm, col_layer, k2, k3, b3, b2, c_shoulder_dk)

    # Speed-breaker white rumble stripes on Ettimadai Rd just east of junction
    for rx in (-43.8, -43.1, -42.4):
        ry = _ew_road_y(rx)
        _add_ground_quad_offset(bm, col_layer, rx, ry, 0.16, EW_HALF_W - 0.25, terrain.sample(rx, ry) + 0.320, c_stripe)

    # 2. Interlocking Concrete-Block Paver Entrance Apron & South-Wall Pedestrian Walkway (at z = 0.200, clear below the asphalt)
    apron_xs = [-67.6, -64.0, -60.3, -59.2, -49.4, -48.3, -44.0, -39.3, -30.0, -20.0, -10.0, -6.5, -3.0, 1.0, 6.4]
    for xa, xb in zip(apron_xs[:-1], apron_xs[1:]):
        # Tuck south edge 0.10m under E-W road north edge, and north edge cleanly under wing/compound wall
        ya_s = _ew_road_y(xa) + EW_HALF_W - 0.10
        yb_s = _ew_road_y(xb) + EW_HALF_W - 0.10
        if xb <= -59.0:
            # West forecourt under English wing wall & planter
            def _w_north(px: float) -> float:
                u = max(0.0, min(1.0, (-59.2 - px) / (-59.2 + 67.4)))
                return -556.2 - 4.2 * (u ** 1.45)
            ya_n, yb_n = _w_north(xa), _w_north(xb)
        elif xa >= -49.5 and xb <= -39.0:
            # East forecourt under Tamil wing wall & planter
            def _e_north(px: float) -> float:
                u = max(0.0, min(1.0, (px + 49.4) / (-39.3 + 49.4)))
                return -556.2 - 3.5 * (u ** 1.45)
            ya_n, yb_n = _e_north(xa), _e_north(xb)
        elif xa >= -39.5:
            ya_n, yb_n = _south_wing_y(xa) + 0.05, _south_wing_y(xb) + 0.05
        else:
            # Under the flared road mouth [-59.2, -49.4], extend north to gate pillar line
            ya_n, yb_n = -556.2, -556.2

        p0 = bm.verts.new((xa, ya_s, terrain.sample(xa, ya_s) + 0.200))
        p1 = bm.verts.new((xb, yb_s, terrain.sample(xb, yb_s) + 0.200))
        p2 = bm.verts.new((xb, yb_n, terrain.sample(xb, yb_n) + 0.200))
        p3 = bm.verts.new((xa, ya_n, terrain.sample(xa, ya_n) + 0.200))
        add_quad_vc(bm, col_layer, p0, p1, p2, p3, c_paver)
        if xa == apron_xs[0]:
            b0 = bm.verts.new((xa, ya_s, terrain.sample(xa, ya_s) - 0.25))
            b3 = bm.verts.new((xa, ya_n, terrain.sample(xa, ya_n) - 0.25))
            add_quad_vc(bm, col_layer, b3, b0, p0, p3, c_paver_edge)
        if xb == apron_xs[-1]:
            b1 = bm.verts.new((xb, yb_s, terrain.sample(xb, yb_s) - 0.25))
            b2 = bm.verts.new((xb, yb_n, terrain.sample(xb, yb_n) - 0.25))
            add_quad_vc(bm, col_layer, p1, b1, b2, p2, c_paver_edge)

    # 3 concrete/stone park benches on the paver walkway east of the east wing wall (verified Street View)
    for bx_bench in (-31.5, -26.5, -21.5):
        by_bench = _south_wing_y(bx_bench) - 1.15
        bz = terrain.sample(bx_bench, by_bench) + 0.245
        rot_b = 0.115
        for lx_l in (-0.65, 0.65):
            px_l, py_l = local_to_world_2d(bx_bench, by_bench, lx_l, 0.0, rot_b)
            add_box_vc(bm, col_layer, px_l, py_l, bz - 0.05, bz + 0.42, 0.08, 0.24, c_bench_leg, c_bench_leg, rot_rad=rot_b)
        add_box_vc(bm, col_layer, bx_bench, by_bench, bz + 0.42, bz + 0.52, 0.85, 0.28, c_bench, c_bench, rot_rad=rot_b, emit_bottom=True)

    # 3. Draped Sandy/Gravel Bus & Student Parking Compound strictly south of `way/1327801976` rail -> south compound wall
    x0, x1 = -46.5, -3.5
    def _north_wall_y(wx: float) -> float:
        return -421.5 - 0.095 * (wx - x0)  # -421.5 on west -> -425.6 on east (clear of southern track)

    def _south_lot_y(wx: float) -> float:
        return _south_wing_y(max(-39.3, wx)) if wx >= -39.3 else -559.9 + (-556.5 + 559.9) * ((-39.3 - wx) / 10.0)

    nx_g, ny_g = 3, 8
    grid_t: list[list[bmesh.types.BMVert]] = []
    grid_b: list[list[bmesh.types.BMVert]] = []
    for ix in range(nx_g + 1):
        gx = x0 + (x1 - x0) * (ix / nx_g)
        ys_col = _south_lot_y(gx)
        yn_col = _north_wall_y(gx)
        col_t: list[bmesh.types.BMVert] = []
        col_b: list[bmesh.types.BMVert] = []
        for iy in range(ny_g + 1):
            gy = ys_col + (yn_col - ys_col) * (iy / ny_g)
            gz = terrain.sample(gx, gy) + 0.13
            col_t.append(bm.verts.new((gx, gy, gz)))
            if ix in (0, nx_g) or iy in (0, ny_g):
                col_b.append(bm.verts.new((gx, gy, gz - 0.95)))
            else:
                col_b.append(col_t[-1])
        grid_t.append(col_t)
        grid_b.append(col_b)

    for ix in range(nx_g):
        for iy in range(ny_g):
            col_sq = c_sand_wear if (ix == 1 and 2 <= iy <= 6) else c_sand
            add_quad_vc(bm, col_layer, grid_t[ix][iy], grid_t[ix + 1][iy], grid_t[ix + 1][iy + 1], grid_t[ix][iy + 1], col_sq)
    for ix in range(nx_g):
        add_quad_vc(bm, col_layer, grid_b[ix][0], grid_b[ix + 1][0], grid_t[ix + 1][0], grid_t[ix][0], c_skirt)
        add_quad_vc(bm, col_layer, grid_t[ix][ny_g], grid_t[ix + 1][ny_g], grid_b[ix + 1][ny_g], grid_b[ix][ny_g], c_skirt)
    for iy in range(ny_g):
        add_quad_vc(bm, col_layer, grid_b[0][iy + 1], grid_b[0][iy], grid_t[0][iy], grid_t[0][iy + 1], c_skirt)
        add_quad_vc(bm, col_layer, grid_t[nx_g][iy], grid_b[nx_g][iy], grid_b[nx_g][iy + 1], grid_t[nx_g][iy + 1], c_skirt)

    # Real West Vehicle Driveway Apron off Amrita Univ Main Rd into Student's Parking (`y in [-501.0, -489.5]`)
    prev_vt = None
    for si in range(5):
        wx_d = -52.2 + 6.2 * (si / 4.0)
        z_lift = 0.255 * (1.0 - si / 4.0) + 0.145 * (si / 4.0)
        vl = bm.verts.new((wx_d, -489.5, terrain.sample(wx_d, -489.5) + z_lift))
        vr = bm.verts.new((wx_d, -501.0, terrain.sample(wx_d, -501.0) + z_lift))
        if prev_vt is not None:
            add_quad_vc(bm, col_layer, prev_vt[1], vr, vl, prev_vt[0], c_sand_wear)
        prev_vt = (vl, vr)

    # 4. Perimeter & Sub-Enclosure Walls
    def _wall_run(pa: tuple[float, float], pb: tuple[float, float], h: float = 1.65, n_bays: int = 3) -> None:
        dx, dy = pb[0] - pa[0], pb[1] - pa[1]
        rot = math.atan2(dy, dx)
        for bi in range(n_bays):
            xa = pa[0] + dx * (bi / n_bays)
            ya = pa[1] + dy * (bi / n_bays)
            xb = pa[0] + dx * ((bi + 1) / n_bays)
            yb = pa[1] + dy * ((bi + 1) / n_bays)
            xm, ym = 0.5 * (xa + xb), 0.5 * (ya + yb)
            zm = terrain.sample(xm, ym)
            half = 0.5 * math.hypot(xb - xa, yb - ya)
            add_box_vc(bm, col_layer, xm, ym, zm - 1.0, zm + 0.55, half, 0.18, c_stone_plinth, c_stone_plinth, rot_rad=rot)
            add_box_vc(bm, col_layer, xm, ym, zm + 0.55, zm + h, half, 0.16, c_wall, c_coping, rot_rad=rot)
        for pi in range(n_bays + 1):
            px = pa[0] + dx * (pi / n_bays)
            py = pa[1] + dy * (pi / n_bays)
            pz = terrain.sample(px, py)
            add_box_vc(bm, col_layer, px, py, pz - 1.0, pz + h + 0.25, 0.26, 0.26, c_brick, c_coping, rot_rad=rot)

    # North wall, East wall, and West wall (with vehicle driveway break at y = -501.5 .. -489.0; stops behind East wing)
    _wall_run((-46.5, _north_wall_y(-46.5)), (-3.5, _north_wall_y(-3.5)), h=1.75, n_bays=2)
    _wall_run((-3.5, _north_wall_y(-3.5)), (-3.5, _south_wing_y(-3.5)), h=1.75, n_bays=5)
    _wall_run((-46.5, _north_wall_y(-46.5)), (-46.5, -489.0), h=1.75, n_bays=2)
    _wall_run((-46.5, -501.5), (-46.5, -556.2), h=1.75, n_bays=2)

    # Continuous Traditional Amrita Decorative South Compound Wall (from East Entrance End Pier (-39.3, -559.9) to (+6.4, -554.6))
    wall_pts = [(-39.3, _south_wing_y(-39.3))]
    for wx_s in (-34.6, -29.9, -25.2, -20.5, -15.8, -11.1, -6.5, -3.0, -1.0, 1.0, 6.4):
        wall_pts.append((wx_s, _south_wing_y(wx_s)))
    for (xa, ya), (xb, yb) in zip(wall_pts[:-1], wall_pts[1:]):
        xm, ym = 0.5 * (xa + xb), 0.5 * (ya + yb)
        zm = terrain.sample(xm, ym)
        rot = math.atan2(yb - ya, xb - xa)
        half = 0.5 * math.hypot(xb - xa, yb - ya)
        # Dark grey rough stone plinth + cream wall body + terracotta upper frieze & coping
        add_box_vc(bm, col_layer, xm, ym, zm - 0.8, zm + 0.72, half, 0.20, c_stone_plinth, c_stone_plinth, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 0.72, zm + 2.05, half, 0.17, c_wall, c_wall, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 2.05, zm + 2.38, half + 0.03, 0.22, c_brick, c_coping, rot_rad=rot)
        # Recessed black ornamental iron grille window inset in straight wall bays (length > 3.5 m)
        if half >= 1.8:
            add_box_vc(bm, col_layer, xm, ym, zm + 1.15, zm + 1.85, min(1.05, half * 0.45), 0.20, c_grille, c_brick, rot_rad=rot)

    # Traditional terracotta-and-cream square piers with lantern boxes along the south wall
    for px, py in wall_pts[1:]:
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 0.8, pz + 0.72, 0.30, 0.30, c_stone_plinth, c_stone_plinth, rot_rad=0.115)
        add_box_vc(bm, col_layer, px, py, pz + 0.72, pz + 2.65, 0.26, 0.26, c_wall, c_brick, rot_rad=0.115)
        add_box_vc(bm, col_layer, px, py, pz + 2.65, pz + 2.86, 0.32, 0.32, c_brick, c_coping, rot_rad=0.115)
        add_box_vc(bm, col_layer, px, py, pz + 2.86, pz + 3.22, 0.18, 0.18, c_lantern, c_lantern_cap, rot_rad=0.115)

    # Internal walled sub-enclosure around `overture/a4893af1-a13` & `overture/a3e0a9c6-956` (`south_of_rail_sat.jpg`)
    _wall_run((-35.5, -531.5), (-18.5, -531.5), h=1.40, n_bays=1)
    _wall_run((-18.5, -531.5), (-18.5, -509.8), h=1.40, n_bays=1)
    _wall_run((-35.5, -509.8), (-35.5, -531.5), h=1.40, n_bays=1)
    _wall_run((-35.5, -509.8), (-27.5, -509.8), h=1.40, n_bays=1)
    _wall_run((-22.0, -509.8), (-18.5, -509.8), h=1.40, n_bays=1)

    # 5. Open-Sided Covered West Bus Parking Shelter (replaces crude `overture/aff9d5b9-a85` box)
    scx, scy, shx, shy, srot = -39.7, -459.6, 2.8, 10.1, -0.025
    szs = [terrain.sample(*local_to_world_2d(scx, scy, lx, ly, srot)) for lx in (-shx, shx) for ly in (-shy, shy)]
    sz_bot = min(szs) - 1.2
    sz_pad = max(szs) + 0.16
    add_box_vc(bm, col_layer, scx, scy, sz_bot, sz_pad, shx + 0.25, shy + 0.25, c_skirt, c_pad, rot_rad=srot)
    for bi in range(5):
        ly = -shy + 0.9 + (2.0 * (shy - 0.9) * bi) / 4.0
        for lx in (-shx + 0.35, shx - 0.35):
            px, py = local_to_world_2d(scx, scy, lx, ly, srot)
            add_box_vc(bm, col_layer, px, py, sz_pad - 0.05, sz_pad + 3.15, 0.11, 0.11, c_steel, c_steel, rot_rad=srot)
    add_gabled_roof_vc(
        bm, col_layer, scx, scy, sz_pad + 3.12, sz_pad + 4.02,
        shx + 0.45, shy + 0.35, c_metal_roof, c_metal_under, rot_rad=srot, ridge_along_x=False, soffit_rgba=c_metal_under,
    )

    # 6. Low-Poly Yellow Amrita Campus Buses + parked student scooters in SW gravel lot (`south_of_rail_sat.jpg`)
    for bx, by, brot in ((-26.8, -441.5, 0.04), (-19.2, -452.0, 0.02), (-23.8, -478.0, -0.03)):
        bz = terrain.sample(bx, by) + 0.14
        add_box_vc(bm, col_layer, bx, by, bz, bz + 0.55, 1.15, 4.90, c_dark, c_dark, rot_rad=brot)
        add_box_vc(bm, col_layer, bx, by, bz + 0.42, bz + 2.75, 1.22, 5.15, c_bus_yellow, c_bus_roof, rot_rad=brot)
        add_box_vc(bm, col_layer, bx, by, bz + 1.45, bz + 2.28, 1.24, 4.45, c_glass, c_bus_yellow, rot_rad=brot)
        add_box_vc(bm, col_layer, bx, by, bz + 2.75, bz + 2.95, 1.18, 5.05, c_bus_roof, c_bus_roof, rot_rad=brot)

    for si in range(7):
        sx_m = -42.4 + (si % 2) * 2.2
        sy_m = -548.5 + si * 2.1
        sz_m = terrain.sample(sx_m, sy_m) + 0.14
        scol = c_scoot if si % 2 == 0 else c_scoot2
        add_box_vc(bm, col_layer, sx_m, sy_m, sz_m, sz_m + 0.85, 0.72, 0.25, scol, c_dark, rot_rad=0.15)


def _build_south_entrance_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Accurate South Main Entrance (Ettimadai Railway Station Rd T-junction) & Front Security Cabin.

    Verified via Aug 2026 Google Street View:
    - Open-sky twin russet stacked-stone lantern pillars (NO overhead arch, NO boom barrier).
    - Symmetrical concave-curved russet wing walls with gold Amrita crest + AMRITA VISHWA VIDYAPEETHAM
      (West/English) & Tamil (East) 3D lettering, curved stacked-stone front planters, and traditional
      terracotta-and-cream lantern end piers.
    - Double-leaf ornate black & gold wrought-iron swing gate folded open inward.
    - Front Kerala Mangalore-tile Security Cabin immediately north of the West pillar facing East onto road.
    """
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    zr = terrain.sample(-54.3, -556.5)
    offset_xyz = (-54.3, -555.0, zr)

    c_stone_main = srgb_hex_to_linear_rgba("#A2603F")
    c_stone_dk = srgb_hex_to_linear_rgba("#8A4F35")
    c_stone_cap = srgb_hex_to_linear_rgba("#6E4632")
    c_lantern = srgb_hex_to_linear_rgba("#ECECE6")
    c_lantern_frame = srgb_hex_to_linear_rgba("#4A4F55")
    c_soil = srgb_hex_to_linear_rgba("#4A3A2B")
    c_shrub = srgb_hex_to_linear_rgba("#5E9E3C")
    c_shrub_lt = srgb_hex_to_linear_rgba("#93C455")
    c_flower = srgb_hex_to_linear_rgba("#D94E6A")
    c_cream = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_terracotta = srgb_hex_to_linear_rgba("#B86042")
    c_plinth_grey = srgb_hex_to_linear_rgba("#4A4E52")
    c_iron = srgb_hex_to_linear_rgba("#23272C")
    c_iron_gold = srgb_hex_to_linear_rgba("#D6A844")
    c_cabin_wall = srgb_hex_to_linear_rgba("#945038")
    c_cabin_plinth = srgb_hex_to_linear_rgba("#6E5D4E")
    c_teak = srgb_hex_to_linear_rgba("#4E311E")
    c_teak_lt = srgb_hex_to_linear_rgba("#6E472C")
    c_glass = srgb_hex_to_linear_rgba("#252D35")
    c_tile = srgb_hex_to_linear_rgba("#BE5838")
    c_tile_dormer = srgb_hex_to_linear_rgba("#B55032")

    # 1. Twin central stacked-stone gate pillars with frosted-glass lantern caps
    for side in (-1.0, 1.0):
        px = -54.3 + side * 4.4  # -58.7 (West) and -49.9 (East)
        py = -556.5
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 0.8, pz + 0.55, 0.68, 0.68, c_stone_dk, c_stone_cap, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 0.55, pz + 3.45, 0.56, 0.56, c_stone_main, c_stone_main, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 3.45, pz + 3.72, 0.72, 0.72, c_stone_cap, c_stone_cap, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 3.72, pz + 3.84, 0.30, 0.30, c_lantern_frame, c_lantern_frame, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 3.84, pz + 4.30, 0.24, 0.24, c_lantern, c_lantern, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 4.30, pz + 4.42, 0.28, 0.28, c_lantern_frame, c_lantern_frame, offset_xyz=offset_xyz)

    # 2. Symmetrical concave-curved russet wing walls with crest and raised lettering, low planters and end piers
    n_seg = 5
    for is_east in (False, True):
        pts: list[tuple[float, float]] = []
        for k in range(n_seg + 1):
            u = k / n_seg
            if not is_east:
                wx = -59.2 - 8.2 * u
                wy = -556.5 - 4.1 * (u ** 1.45)
            else:
                wx = -49.4 + 10.1 * u
                wy = -556.5 - 3.4 * (u ** 1.45)
            pts.append((wx, wy))
        # Each wing stands level, like the real walls; its base reaches down into the slope
        zw = sum(terrain.sample(x, y) for x, y in pts) / len(pts)

        for i in range(n_seg):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            xm, ym = 0.5 * (ax + bx), 0.5 * (ay + by)
            dx, dy = bx - ax, by - ay
            seg_len = math.hypot(dx, dy)
            rot = math.atan2(dy, dx)
            # Outward south-facing normal
            nx, ny = -dy / seg_len, dx / seg_len
            if ny > 0.0:
                nx, ny = -nx, -ny

            # Main russet brick wall + coping
            add_box_vc(bm, col_layer, xm, ym, zw - 0.8, zw + 0.45, seg_len * 0.52, 0.24, c_stone_dk, c_stone_dk, rot_rad=rot, offset_xyz=offset_xyz)
            add_box_vc(bm, col_layer, xm, ym, zw + 0.45, zw + 2.52, seg_len * 0.52, 0.22, c_stone_main, c_stone_main, rot_rad=rot, offset_xyz=offset_xyz)
            add_box_vc(bm, col_layer, xm, ym, zw + 2.52, zw + 2.68, seg_len * 0.54, 0.29, c_stone_cap, c_stone_cap, rot_rad=rot, offset_xyz=offset_xyz)

            # Low brick planter in front of the wall, filled with rounded shrubs and a few flowers
            px_p = xm + nx * 0.85
            py_p = ym + ny * 0.85
            add_box_vc(bm, col_layer, px_p, py_p, zw - 0.6, zw + 0.45, seg_len * 0.53, 0.58, c_stone_dk, c_soil, rot_rad=rot, offset_xyz=offset_xyz)
            for k, along in enumerate((-0.32, 0.02, 0.34)):
                lx = px_p + dx * along - offset_xyz[0]
                ly = py_p + dy * along - offset_xyz[1]
                leaf = c_shrub_lt if (i + k) % 2 == 0 else c_shrub
                _emit_organic_mound(bm, col_layer, lx, ly, zw + 0.46 - offset_xyz[2], 0.34, 0.30,
                                    0.40 if k == 1 else 0.34, leaf, rot)
                if (i + k) % 3 == 1:
                    _emit_organic_mound(bm, col_layer, lx + nx * 0.30, ly + ny * 0.30, zw + 0.46 - offset_xyz[2],
                                        0.14, 0.14, 0.22, c_flower, rot)

        # Lettering reads left to right from the road: the west wing's points run outward from its pillar
        line = pts if is_east else list(reversed(pts))
        append_wall_sign(bm, col_layer, line, zw, "ta" if is_east else "en", offset_xyz)

        # Traditional South Indian terracotta-and-cream outer end pier with frosted-glass lantern box
        ex, ey = pts[-1]
        ez = terrain.sample(ex, ey)
        add_box_vc(bm, col_layer, ex, ey, ez - 0.8, ez + 0.72, 0.38, 0.38, c_plinth_grey, c_plinth_grey, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, ex, ey, ez + 0.72, ez + 2.65, 0.31, 0.31, c_cream, c_terracotta, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, ex, ey, ez + 2.65, ez + 2.90, 0.37, 0.37, c_terracotta, c_terracotta, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, ex, ey, ez + 2.90, ez + 3.30, 0.20, 0.20, c_lantern, c_lantern_frame, offset_xyz=offset_xyz)

    # 3. Double-leaf ornate black wrought-iron swing gate folded open inward along road edges
    for side in (-1.0, 1.0):
        gx = -54.3 + side * 3.85  # -58.15 (W) and -50.45 (E)
        gy = -554.6
        gz = terrain.sample(gx, gy)
        # Bottom & mid horizontal rails + sloped upper top rail
        add_box_vc(bm, col_layer, gx, gy, gz + 0.22, gz + 0.32, 0.04, 1.15, c_iron, c_iron, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, gx, gy, gz + 1.10, gz + 1.20, 0.04, 1.15, c_iron, c_iron, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, gx, gy, gz + 1.82, gz + 1.94, 0.045, 1.15, c_iron, c_iron, offset_xyz=offset_xyz)
        for pk in range(5):
            py_p = -555.6 + pk * 0.50
            h_pk = 1.90 if pk == 0 else (1.92 - pk * 0.04)
            add_box_vc(bm, col_layer, gx, py_p, gz + 0.20, gz + h_pk, 0.03, 0.03, c_iron, c_iron, offset_xyz=offset_xyz)
        # Gold scroll medallion center accent
        add_box_vc(bm, col_layer, gx, gy, gz + 0.88, gz + 1.42, 0.055, 0.28, c_iron_gold, c_iron_gold, offset_xyz=offset_xyz)

    # 4. Front Kerala Mangalore-Tile Security Cabin immediately behind West pillar (-60.2, -551.5), facing East
    kcx, kcy, khx, khy = -60.2, -551.5, 1.45, 1.80
    kz = terrain.sample(kcx, kcy)
    add_box_vc(bm, col_layer, kcx, kcy, kz - 0.8, kz + 0.38, khx + 0.12, khy + 0.12, c_cabin_plinth, c_cabin_plinth, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kcx, kcy, kz + 0.38, kz + 2.65, khx, khy, c_cabin_wall, c_cabin_wall, offset_xyz=offset_xyz)

    # East road-facing projecting dark-wood bay window / counter + vertical balusters + glazing
    ex_win = kcx + khx
    add_box_vc(bm, col_layer, ex_win + 0.18, kcy, kz + 0.96, kz + 1.08, 0.26, 1.22, c_teak, c_teak, emit_bottom=True, offset_xyz=offset_xyz)
    for bi in range(5):
        by_b = kcy - 0.95 + bi * 0.475
        add_box_vc(bm, col_layer, ex_win + 0.16, by_b, kz + 0.42, kz + 0.98, 0.05, 0.05, c_teak_lt, c_teak_lt, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, ex_win + 0.14, kcy, kz + 1.08, kz + 2.38, 0.16, 1.12, c_teak, c_teak, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, ex_win + 0.28, kcy, kz + 1.18, kz + 2.28, 0.04, 0.96, c_glass, c_glass, offset_xyz=offset_xyz)
    for my_m in (-0.34, 0.34):
        add_box_vc(bm, col_layer, ex_win + 0.30, kcy + my_m, kz + 1.14, kz + 2.32, 0.03, 0.03, c_teak, c_teak, offset_xyz=offset_xyz)

    # South observation window & North guard door
    _framed_window(bm, col_layer, (kcx - 0.85, kcy - khy), (kcx + 0.85, kcy - khy), kz + 1.10, kz + 2.22,
                   (0.0, -1.0), c_teak_lt, c_glass, offset_xyz)
    _framed_window(bm, col_layer, (kcx + 0.45, kcy + khy), (kcx - 0.55, kcy + khy), kz + 0.40, kz + 2.25,
                   (0.0, 1.0), c_teak, c_teak_lt, offset_xyz)

    # Sloped terracotta Mangalore-tile hipped roof + projecting East-facing gabled dormer over road counter
    add_hipped_roof_vc(
        bm, col_layer, kcx, kcy, kz + 2.60, kz + 4.15, khx + 0.72, khy + 0.68,
        c_tile, soffit_rgba=c_teak_lt, offset_xyz=offset_xyz,
    )
    add_cylinder_vc(bm, col_layer, kcx, kcy, kz + 4.05, kz + 4.42, 0.14, 0.03, 6, c_tile_dormer, c_tile_dormer, offset_xyz=offset_xyz)
    add_gabled_roof_vc(
        bm, col_layer, kcx + 0.95, kcy, kz + 2.55, kz + 3.62, 1.50, 1.48,
        c_tile_dormer, c_teak, ridge_along_x=True, soffit_rgba=c_teak_lt, offset_xyz=offset_xyz,
    )

    _link_bmesh_object("BLDG_hero_south_entrance", bm, mat, location=offset_xyz)
    return [
        (-68.5, -561.5, zr),
        (-39.0, -561.5, zr),
        (-39.0, -549.5, zr + 4.4),
        (-68.5, -549.5, zr + 4.4),
    ]


def _append_crossing_gate(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Railway-crossing entry: large warm-cream & stone gate piers with tiled caps, zebra speed-breaker & bollards."""
    offset_xyz = (0.0, 0.0, 0.0)

    c_stone = srgb_hex_to_linear_rgba("#5E5A54")
    c_brick = srgb_hex_to_linear_rgba("#9C5840")
    c_cream = srgb_hex_to_linear_rgba("#DFD2BC")
    c_tile = srgb_hex_to_linear_rgba("#B45A3C")
    c_tile_dk = srgb_hex_to_linear_rgba("#88412A")
    c_notice = srgb_hex_to_linear_rgba("#D9532F")
    c_white = srgb_hex_to_linear_rgba("#F2F0EA")
    c_dark = srgb_hex_to_linear_rgba("#25292E")

    # 1. Twin bigger stepped warm-cream gate piers flanking the railway crossing road opening (-61.8, -49.2)
    for side, px in ((-1.0, -61.8), (1.0, -49.2)):
        py = _wall_y(px)
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 1.5, pz + 0.78, 0.94, 0.94, c_stone, c_stone, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 0.78, pz + 1.04, 0.86, 0.86, c_brick, c_brick, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 1.04, pz + 3.42, 0.80, 0.80, c_cream, c_cream, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 3.42, pz + 3.58, 0.90, 0.90, c_brick, c_brick, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 3.58, pz + 3.74, 0.98, 0.98, c_cream, c_cream, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_hipped_roof_vc(
            bm, col_layer, px, py, pz + 3.74, pz + 4.40, 1.04, 1.04,
            c_tile, rot_rad=WALL_ROT_RAD, soffit_rgba=c_tile_dk, offset_xyz=offset_xyz,
        )
        add_cylinder_vc(bm, col_layer, px, py, pz + 4.32, pz + 4.64, 0.14, 0.04, 6, c_tile, c_tile_dk, offset_xyz=offset_xyz)
        if side < 0.0:
            # Small orange-red notice plaque on inner east face of West gate pier (`ptMO2l2Tn2o` 2:23)
            nx_p, ny_p = local_to_world_2d(px, py, 0.82, 0.0, WALL_ROT_RAD)
            add_box_vc(bm, col_layer, nx_p, ny_p, pz + 1.45, pz + 2.05, 0.03, 0.28, c_notice, c_notice, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)

    # 2. Raised white zebra-striped speed-breaker & paired bollards inside the crossing gate opening
    sz = terrain.sample(-55.5, -393.0) + 0.255
    for bi in range(5):
        bx = -57.3 + bi * 0.90
        _add_ground_quad_offset(bm, col_layer, bx, -393.0, 0.28, 0.42, sz, c_white if bi % 2 == 0 else c_dark)
    for bx, by in ((-58.9, -394.2), (-52.1, -393.7)):
        bz = terrain.sample(bx, by)
        add_box_vc(bm, col_layer, bx, by, bz - 0.3, bz + 0.55, 0.14, 0.14, c_dark, c_dark, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, bx, by, bz + 0.55, bz + 0.90, 0.14, 0.14, c_white, c_white, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, bx, by, bz + 0.90, bz + 1.05, 0.15, 0.15, c_dark, c_dark, offset_xyz=offset_xyz)


def _road_cy(x: float) -> float:
    """Centreline Y of `way/128964701` on its straight run from the bend (-48.1) to the gatehouse (0.9)."""
    if x <= -28.2:
        return -384.2 + (x + 48.1) * (1.3 / 19.9)
    return -382.9 + (x + 28.2) * (0.6 / 29.1)


def _wall_quad(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    a: tuple[float, float],
    b: tuple[float, float],
    z0: float,
    z1: float,
    rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
) -> None:
    """Vertical quad from a to b; its face points to the right of a->b (outward on a CCW ring)."""
    ox, oy, oz = offset_xyz
    v = [
        bm.verts.new((a[0] - ox, a[1] - oy, z0 - oz)),
        bm.verts.new((b[0] - ox, b[1] - oy, z0 - oz)),
        bm.verts.new((b[0] - ox, b[1] - oy, z1 - oz)),
        bm.verts.new((a[0] - ox, a[1] - oy, z1 - oz)),
    ]
    add_quad_vc(bm, col_layer, v[0], v[1], v[2], v[3], rgba)


def _framed_window(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    a: tuple[float, float],
    b: tuple[float, float],
    z0: float,
    z1: float,
    out_n: tuple[float, float],
    frame_rgba: tuple[float, float, float, float],
    glass_rgba: tuple[float, float, float, float],
    offset_xyz: tuple[float, float, float],
) -> None:
    """Light timber frame quad with an inset dark glass pane, both proud of the wall along out_n."""
    nx, ny = out_n
    ux, uy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(ux, uy)
    ux, uy = ux / length, uy / length
    f = 0.10
    _wall_quad(
        bm, col_layer, (a[0] + nx * 0.03, a[1] + ny * 0.03), (b[0] + nx * 0.03, b[1] + ny * 0.03),
        z0, z1, frame_rgba, offset_xyz,
    )
    _wall_quad(
        bm, col_layer,
        (a[0] + ux * f + nx * 0.05, a[1] + uy * f + ny * 0.05),
        (b[0] - ux * f + nx * 0.05, b[1] - uy * f + ny * 0.05),
        z0 + f, z1 - f, glass_rgba, offset_xyz,
    )


def _build_gatehouse_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Kerala-style timber gatehouse over `way/128964701` (`refs/main_gate_irl_user.jpg`).

    North of the road: a 2-storey timber tower (`way/546394580`) with a tiled skirt roof, upper-floor
    windows and a road-facing balcony. One long terracotta hipped roof (satellite: x -23.3..-13.7,
    y -368.7..-387.1) spans the road onto two timber posts and carries a gabled `mukhappu` on its
    west slope. South of the road: a small timber security cabin with its own tiled roof (`way/546394581`).
    """
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    zr = terrain.sample(-18.5, -382.7)
    offset_xyz = (-18.5, -378.0, zr)

    c_plinth = srgb_hex_to_linear_rgba(HERO_PALETTE["sandstone_plinth"])
    c_timber = srgb_hex_to_linear_rgba("#A8693B")
    c_timber_up = srgb_hex_to_linear_rgba("#B37243")
    c_timber_dk = srgb_hex_to_linear_rgba("#5C3A24")
    c_soffit = srgb_hex_to_linear_rgba("#6E472C")
    c_frame = srgb_hex_to_linear_rgba("#E6D6B8")
    c_glass = srgb_hex_to_linear_rgba("#2B3138")
    c_tile = srgb_hex_to_linear_rgba("#BE6440")
    c_tile_dk = srgb_hex_to_linear_rgba("#A9553A")
    c_gable_in = srgb_hex_to_linear_rgba("#3A2416")

    # Tower plan (OSM way/546394580, trimmed clear of the 5.6 m carriageway edge at y -379.9)
    tx0, tx1 = -22.2, -14.8
    ty0, ty1 = -379.2, -371.6
    tcx, tcy = 0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1)
    thx, thy = 0.5 * (tx1 - tx0), 0.5 * (ty1 - ty0)

    z_g = zr + 0.35      # ground floor level
    z_skirt = zr + 3.05  # skirt-roof eave
    z_up = zr + 3.9      # upper floor level
    z_eave = zr + 7.0    # main roof eave
    z_ridge = zr + 9.7

    # 1. Tower: laterite plinth, timber ground storey, tiled skirt roof, timber upper storey
    add_box_vc(bm, col_layer, tcx, tcy, zr - 1.0, z_g, thx + 0.12, thy + 0.12, c_plinth, c_plinth, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, tcx, tcy, z_g, z_skirt + 0.2, thx, thy, c_timber, c_timber, offset_xyz=offset_xyz)
    # Ground-storey windows: two on the west (approach) face, one beside the door on the road face
    for wy in (-377.4, -373.6):
        _framed_window(bm, col_layer, (tx0, wy + 0.7), (tx0, wy - 0.7), z_g + 0.9, z_g + 2.2,
                       (-1.0, 0.0), c_frame, c_glass, offset_xyz)
    _framed_window(bm, col_layer, (tx0 + 1.0, ty0), (tx0 + 2.4, ty0), z_g + 0.9, z_g + 2.2,
                   (0.0, -1.0), c_frame, c_glass, offset_xyz)
    _framed_window(bm, col_layer, (tx1 - 2.6, ty0), (tx1 - 1.4, ty0), z_g, z_g + 2.3,
                   (0.0, -1.0), c_timber_dk, c_glass, offset_xyz)
    # Skirt roof: a sloped tile ring, eaves 0.9 m out, rising 0.8 m to the wall line (tucked under the balcony
    # on the road side), with a flat timber soffit underneath
    ox, oy, oz = offset_xyz
    ring_out = [(tx0 - 0.9, ty0 - 0.9), (tx1 + 0.9, ty0 - 0.9), (tx1 + 0.9, ty1 + 0.9), (tx0 - 0.9, ty1 + 0.9)]
    ring_in = [(tx0, ty0), (tx1, ty0), (tx1, ty1), (tx0, ty1)]
    o_v = [bm.verts.new((x - ox, y - oy, z_skirt - oz)) for x, y in ring_out]
    i_v = [bm.verts.new((x - ox, y - oy, z_skirt + 0.8 - oz)) for x, y in ring_in]
    s_v = [bm.verts.new((x - ox, y - oy, z_skirt - oz)) for x, y in ring_in]
    for i in range(4):
        j = (i + 1) % 4
        add_quad_vc(bm, col_layer, o_v[i], o_v[j], i_v[j], i_v[i], c_tile)
        add_quad_vc(bm, col_layer, s_v[i], s_v[j], o_v[j], o_v[i], c_soffit)

    # Upper storey: enclosed rooms on the north, balcony facing the road on the south
    uy0 = -377.8
    add_box_vc(bm, col_layer, tcx, 0.5 * (uy0 + ty1), z_up - 0.1, z_eave, thx, 0.5 * (ty1 - uy0),
               c_timber_up, c_timber_up, offset_xyz=offset_xyz)
    for wy in (-376.6, -374.7, -372.8):
        _framed_window(bm, col_layer, (tx0, wy + 0.62), (tx0, wy - 0.62), z_up + 0.75, z_up + 2.35,
                       (-1.0, 0.0), c_frame, c_glass, offset_xyz)
        _framed_window(bm, col_layer, (tx1, wy - 0.62), (tx1, wy + 0.62), z_up + 0.75, z_up + 2.35,
                       (1.0, 0.0), c_frame, c_glass, offset_xyz)
    for wx in (-20.4, -16.6):
        _framed_window(bm, col_layer, (wx + 0.7, ty1), (wx - 0.7, ty1), z_up + 0.75, z_up + 2.35,
                       (0.0, 1.0), c_frame, c_glass, offset_xyz)
    # Balcony doors onto the road-facing balcony
    for wx in (-20.2, -16.8):
        _framed_window(bm, col_layer, (wx - 0.8, uy0), (wx + 0.8, uy0), z_up, z_up + 2.4,
                       (0.0, -1.0), c_frame, c_glass, offset_xyz)
    by0 = -379.6
    add_box_vc(bm, col_layer, tcx, 0.5 * (by0 + uy0), z_up - 0.2, z_up, thx + 0.1, 0.5 * (uy0 - by0),
               c_timber_dk, c_timber_dk, emit_bottom=True, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, tcx, by0 + 0.05, z_up, z_up + 1.0, thx + 0.05, 0.05,
               c_timber_dk, c_frame, offset_xyz=offset_xyz)
    for px in (tx0 + 0.12, tx1 - 0.12):
        add_box_vc(bm, col_layer, px, by0 + 0.12, z_up, z_eave, 0.12, 0.12,
                   c_timber_dk, c_timber_dk, offset_xyz=offset_xyz)

    # 2. Road span: two timber posts on stone bases, tie beams back to the tower
    sy = -386.3
    for px in (-22.6, -14.4):
        pz = terrain.sample(px, sy)
        add_box_vc(bm, col_layer, px, sy, pz - 0.6, pz + 0.55, 0.34, 0.34, c_plinth, c_plinth, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, sy, pz + 0.55, z_eave, 0.21, 0.21, c_timber_dk, c_timber_dk, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, 0.5 * (sy + ty0), z_eave - 0.42, z_eave, 0.16, 0.5 * (ty0 - sy),
                   c_timber_dk, c_timber_dk, emit_bottom=True, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, -18.5, sy, z_eave - 0.48, z_eave, 4.3, 0.17,
               c_timber_dk, c_timber_dk, emit_bottom=True, offset_xyz=offset_xyz)

    # 3. Main terracotta hipped roof across the road (fascia slab doubles as the timber soffit)
    rcx, rcy, rhx, rhy = -18.5, -378.3, 4.85, 8.85
    add_box_vc(bm, col_layer, rcx, rcy, z_eave - 0.22, z_eave, rhx, rhy, c_soffit, c_soffit,
               emit_bottom=True, offset_xyz=offset_xyz)
    add_hipped_roof_vc(bm, col_layer, rcx, rcy, z_eave, z_ridge, rhx, rhy, c_tile, offset_xyz=offset_xyz)

    # 4. Kerala `mukhappu` gable on the west slope, centred over the tower/road junction
    slope = (z_ridge - z_eave) / rhx
    gx0 = rcx - rhx + 1.45          # front face of the gable
    gz_roof = z_eave + 1.45 * slope  # main-roof surface under that face
    g_eave, g_peak, g_hy = gz_roof + 0.32, z_ridge - 0.22, 1.55
    gcx, ghx = 0.5 * (gx0 + rcx), 0.5 * (rcx - gx0)
    add_gabled_roof_vc(bm, col_layer, gcx, rcy, g_eave, g_peak, ghx, g_hy + 0.18,
                       c_tile_dk, c_timber, ridge_along_x=True, offset_xyz=offset_xyz)
    _wall_quad(bm, col_layer, (gx0, rcy + g_hy + 0.18), (gx0, rcy - g_hy - 0.18), gz_roof - 0.05, g_eave,
               c_timber_dk, offset_xyz)
    gi = [
        bm.verts.new((gx0 - 0.04 - ox, rcy + g_hy * 0.62 - oy, g_eave + 0.12 - oz)),
        bm.verts.new((gx0 - 0.04 - ox, rcy - g_hy * 0.62 - oy, g_eave + 0.12 - oz)),
        bm.verts.new((gx0 - 0.04 - ox, rcy - oy, g_peak - 0.32 - oz)),
    ]
    add_tri_vc(bm, col_layer, (gi[0], gi[1], gi[2]), c_gable_in)

    # 5. Toll gate under the span: staggered entry/exit boom barriers with face-scan posts on each kerb
    c_scan = srgb_hex_to_linear_rgba("#2F353C")
    c_screen = srgb_hex_to_linear_rgba("#7FB3D9")
    for bx, by, arm_dir in ((-20.6, -380.1, -0.5 * math.pi), (-16.4, -385.3, 0.5 * math.pi)):
        _add_boom_barrier(bm, col_layer, bx, by, arm_dir, 2.3, terrain, offset_xyz)
        sx = bx + (1.0 if by > -382.7 else -1.0)
        sz = terrain.sample(sx, by)
        add_box_vc(bm, col_layer, sx, by, sz - 0.3, sz + 1.45, 0.13, 0.13, c_scan, c_scan, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, sx, by, sz + 1.2, sz + 1.55, 0.17, 0.05, c_screen, c_scan, offset_xyz=offset_xyz)

    # 6. Security cabin on the south verge just in front of the west span post, under the big shade tree
    #    (`refs/main_gate_irl_user.jpg`), between the kerb (-385.6) and the white-pier fence (-389.1)
    kcx, kcy, khx, khy = -26.2, -387.4, 2.2, 1.35
    kz = terrain.sample(kcx, kcy)
    add_box_vc(bm, col_layer, kcx, kcy, kz - 0.8, kz + 0.3, khx + 0.1, khy + 0.1, c_plinth, c_plinth, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, kcx, kcy, kz + 0.3, kz + 2.8, khx, khy, c_timber, c_timber, offset_xyz=offset_xyz)
    _framed_window(bm, col_layer, (kcx + 0.6, kcy + khy), (kcx - 1.8, kcy + khy), kz + 1.1, kz + 2.25,
                   (0.0, 1.0), c_frame, c_glass, offset_xyz)
    _framed_window(bm, col_layer, (kcx - khx, kcy + 0.8), (kcx - khx, kcy - 0.8), kz + 1.1, kz + 2.25,
                   (-1.0, 0.0), c_frame, c_glass, offset_xyz)
    add_hipped_roof_vc(bm, col_layer, kcx, kcy, kz + 2.75, kz + 4.35, khx + 0.6, khy + 0.6,
                       c_tile, soffit_rgba=c_soffit, offset_xyz=offset_xyz)

    _link_bmesh_object("BLDG_hero_main_gate", bm, mat, location=offset_xyz)
    return [
        (kcx - khx - 0.6, rcy - rhy - 2.0, zr),
        (rcx + rhx, rcy - rhy - 2.0, zr),
        (rcx + rhx, rcy + rhy, z_ridge),
        (kcx - khx - 0.6, rcy + rhy, z_ridge),
    ]


def _build_visitor_shelter_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """White mural-panelled visitor & security-check shelter on the north kerb west of the gatehouse.

    `refs/main_gate_irl_user.jpg`: a flat-roofed white pavilion parallel to the road, its road side
    made of mural panels ("discover") with open bays between, a steel railing along the kerb and a
    line of traffic cones marking the visitor drop-off lane.
    """
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    rot = math.atan2(1.3, 19.9)  # parallel to the bend->gatehouse road segment
    lcx = -36.8
    lcy = _road_cy(lcx) + 7.0
    zs = terrain.sample(lcx, lcy) + 0.55  # raised walkway level
    offset_xyz = (lcx, lcy, zs)
    hx, hy = 9.0, 2.7

    c_slab = srgb_hex_to_linear_rgba("#B9B6AE")
    c_white = srgb_hex_to_linear_rgba("#F3F3F0")
    c_steel = srgb_hex_to_linear_rgba("#C4C9CE")
    c_dark = srgb_hex_to_linear_rgba("#3A3F46")
    c_cone = srgb_hex_to_linear_rgba("#EE5A1E")
    murals = [srgb_hex_to_linear_rgba(h) for h in ("#6F9AD8", "#5FB8A6", "#EE9A62", "#9C7FC8", "#E07A92", "#6F9AD8")]

    def at(lx: float, ly: float) -> tuple[float, float]:
        return local_to_world_2d(lcx, lcy, lx, ly, rot)

    def box(lx: float, ly: float, z0: float, z1: float, bhx: float, bhy: float, wall, cap=None, bottom=False) -> None:
        wx, wy = at(lx, ly)
        add_box_vc(bm, col_layer, wx, wy, z0, z1, bhx, bhy, wall, cap, rot_rad=rot, emit_bottom=bottom, offset_xyz=offset_xyz)

    # Floor slab and flat white roof with a light underside
    box(0.0, 0.0, zs - 0.7, zs, hx + 0.2, hy + 0.2, c_slab)
    box(0.0, 0.0, zs + 3.0, zs + 3.32, hx + 0.15, hy + 0.15, c_white, c_white, bottom=True)

    # Road-side mural panels with open bays between them, plus closed mural end walls
    panel_hw = 1.55
    for i, lx in enumerate((-6.75, -2.25, 2.25, 6.75)):
        box(lx, -hy, zs, zs + 3.0, panel_hw, 0.06, c_white)
        a = at(lx - panel_hw * 0.8, -hy - 0.07)
        b = at(lx + panel_hw * 0.8, -hy - 0.07)
        z_lo = zs + (0.7 if i % 2 == 0 else 1.25)
        _wall_quad(bm, col_layer, a, b, z_lo, z_lo + 0.85, murals[i], offset_xyz)
    for side, mural in ((-1.0, murals[4]), (1.0, murals[5])):
        box(side * hx, 0.0, zs, zs + 3.0, 0.06, hy, c_white)
        a = at(side * (hx + 0.07), -side * hy * 0.75)
        b = at(side * (hx + 0.07), side * hy * 0.75)
        _wall_quad(bm, col_layer, a, b, zs + 1.0, zs + 1.9, mural, offset_xyz)
    # Face-scan pedestals in the open bays between the mural panels
    for lx in (-4.5, 0.0, 4.5):
        box(lx, -hy + 0.5, zs, zs + 1.45, 0.14, 0.14, c_dark)
        box(lx, -hy + 0.5, zs + 1.2, zs + 1.55, 0.2, 0.05, srgb_hex_to_linear_rgba("#7FB3D9"), c_dark)
    # Slim back columns (open rear) and two long benches
    for lx in (-4.5, 0.0, 4.5):
        box(lx, hy - 0.1, zs, zs + 3.0, 0.08, 0.08, c_white)
    for lx in (-4.5, 4.5):
        box(lx, 0.9, zs, zs + 0.45, 3.2, 0.25, c_dark)

    # Raised walkway along the kerb (the shelter floor level) with a steel grille railing on its road edge,
    # an access step at the gate end, and the cone line marking the drop-off lane
    rail_y = -hy - 1.25
    box(0.0, -hy - 0.7, zs - 0.95, zs, hx + 0.6, 0.65, c_slab)
    box(hx + 1.0, -hy - 0.7, zs - 0.95, zs - 0.27, 0.4, 0.65, c_slab)
    box(0.0, rail_y, zs + 0.95, zs + 1.02, hx + 0.55, 0.03, c_steel, bottom=True)
    box(0.0, rail_y, zs + 0.1, zs + 0.15, hx + 0.55, 0.025, c_steel, bottom=True)
    n_bal = 17
    for k in range(n_bal):
        lx = -hx - 0.5 + k * (2 * hx + 1.0) / (n_bal - 1)
        box(lx, rail_y, zs, zs + 1.02, 0.025, 0.025, c_steel)
    for k in range(6):
        lx = -7.5 + k * 3.0
        cx_c, cy_c = at(lx, -hy - 2.6)
        cz = terrain.sample(cx_c, cy_c)
        add_cylinder_vc(bm, col_layer, cx_c, cy_c, cz - 0.05, cz + 0.72, 0.2, 0.03, 4, c_cone,
                        rot_rad=rot + math.pi / 4, offset_xyz=offset_xyz)

    _link_bmesh_object("BLDG_hero_security_office", bm, mat, location=offset_xyz)
    pts = [at(-hx - 0.6, -hy - 2.9), at(hx + 0.6, -hy - 2.9), at(hx + 0.2, hy + 0.2), at(-hx - 0.2, hy + 0.2)]
    return [(px, py, zs + (3.3 if i >= 2 else -0.2)) for i, (px, py) in enumerate(pts)]


def _append_south_kerb_fence(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Solid pierced off-white/stone compound fence with dark iron grille along south verge, bend -> security cabin."""
    c_stone = srgb_hex_to_linear_rgba("#5E5A54")
    c_cream = srgb_hex_to_linear_rgba("#EDEAE0")
    c_grille = srgb_hex_to_linear_rgba("#2A2F36")
    rot = math.atan2(1.3, 19.9)
    xs = [-46.0 + i * 3.75 for i in range(7)]  # -46.0 .. -23.5
    piers = [(x, _road_cy(x) - 6.3) for x in xs]
    for (xa, ya), (xb, yb) in zip(piers[:-1], piers[1:]):
        xm, ym = 0.5 * (xa + xb), 0.5 * (ya + yb)
        zm = terrain.sample(xm, ym)
        half = 0.5 * math.hypot(xb - xa, yb - ya)
        add_box_vc(bm, col_layer, xm, ym, zm - 0.5, zm + 0.50, half, 0.19, c_stone, c_stone, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 0.50, zm + 0.72, half, 0.16, c_cream, c_cream, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 0.72, zm + 1.25, half, 0.035, c_grille, c_grille, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 1.25, zm + 1.42, half, 0.15, c_cream, c_cream, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 1.42, zm + 2.15, half, 0.03, c_grille, c_grille, rot_rad=rot)
    for px, py in piers:
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 0.5, pz + 0.55, 0.30, 0.30, c_stone, c_stone, rot_rad=rot)
        add_box_vc(bm, col_layer, px, py, pz + 0.55, pz + 2.35, 0.28, 0.28, c_cream, c_cream, rot_rad=rot)
        add_hipped_roof_vc(bm, col_layer, px, py, pz + 2.35, pz + 2.60, 0.34, 0.34, c_cream, rot_rad=rot, soffit_rgba=c_stone)


def _build_students_parking_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Cycle parking by the Main Gate, as the owner marked it (2026-12-24): a dirt yard with two long
    maroon-roofed sheds on thin steel posts, and a low grey block wall on the road side."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")
    offset_xyz = (-47.0, -330.0, terrain.sample(-47.0, -330.0) + 1.8)
    ox, oy, oz = offset_xyz
    c_dirt = srgb_hex_to_linear_rgba("#A9876A")
    c_steel = srgb_hex_to_linear_rgba("#4A5058")
    c_roof = srgb_hex_to_linear_rgba("#8E4038")
    c_under = srgb_hex_to_linear_rgba("#6C3A34")
    c_block = (srgb_hex_to_linear_rgba("#9C968C"), srgb_hex_to_linear_rgba("#ABA59A"))

    def v(x: float, y: float, lift: float):
        return bm.verts.new((x - ox, y - oy, terrain.sample(x, y) + lift - oz))

    def patch(a, b, c, n: int = 4) -> None:
        def at(i: int, k: int):
            return (a[0] + (b[0] - a[0]) * i / n + (c[0] - a[0]) * k / n,
                    a[1] + (b[1] - a[1]) * i / n + (c[1] - a[1]) * k / n)
        for i in range(n):
            for k in range(n - i):
                add_tri_vc(bm, col_layer, (v(*at(i, k), 0.14), v(*at(i + 1, k), 0.14), v(*at(i, k + 1), 0.14)), c_dirt)
                if i + k < n - 1:
                    add_tri_vc(bm, col_layer, (v(*at(i + 1, k), 0.14), v(*at(i + 1, k + 1), 0.14), v(*at(i, k + 1), 0.14)), c_dirt)

    for a, b, c in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in CYCLE_YARD]]):
        tri = [CYCLE_YARD[k] for k in (a, b, c)]
        if (tri[1][0] - tri[0][0]) * (tri[2][1] - tri[0][1]) - (tri[1][1] - tri[0][1]) * (tri[2][0] - tri[0][0]) < 0:
            tri = [tri[0], tri[2], tri[1]]
        patch(*tri)
    # way in from the road, through the gap in the wall
    patch((-67.0, -331.6), (-58.5, -329.6), (-59.5, -325.6))
    patch((-67.0, -331.6), (-59.5, -325.6), (-68.0, -327.8))

    for cx, cy, hx, hy, rot in CYCLE_SHEDS:
        zs = [terrain.sample(*local_to_world_2d(cx, cy, lx, ly, rot)) for lx in (-hx, hx) for ly in (-hy, 0.0, hy)]
        z_eave = max(zs) + 2.55
        for k in range(6):
            ly = -hy + 0.5 + (2.0 * hy - 1.0) * k / 5
            for lx in (-hx + 0.35, hx - 0.35):
                px, py = local_to_world_2d(cx, cy, lx, ly, rot)
                add_cylinder_vc(bm, col_layer, px, py, terrain.sample(px, py), z_eave + 0.05, 0.08, 0.08, 4,
                                c_steel, c_steel, offset_xyz=offset_xyz)
        add_gabled_roof_vc(bm, col_layer, cx, cy, z_eave, z_eave + 0.55, hx + 0.25, hy + 0.25, c_roof, c_under,
                           rot_rad=rot, ridge_along_x=False, soffit_rgba=c_under, offset_xyz=offset_xyz)

    for start, end in CYCLE_WALL:
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        pieces = max(1, round(length / 1.6))
        for k in range(pieces):
            x, y = start[0] + dx * (k + 0.5) / pieces, start[1] + dy * (k + 0.5) / pieces
            z = terrain.sample(x, y)
            add_box_vc(bm, col_layer, x, y, z - 0.4, z + 0.95, length / pieces / 2.0, 0.22, c_block[k % 2],
                       c_block[1], rot_rad=math.atan2(dy, dx), offset_xyz=offset_xyz)

    _link_bmesh_object("BLDG_hero_students_parking", bm, mat, location=offset_xyz)
    top = offset_xyz[2] + 1.6
    return [(x, y, z) for (x, y), z in zip(((-57.0, -343.0), (-37.0, -343.0), (-37.0, -318.0), (-57.0, -318.0)),
                                           (offset_xyz[2] - 2.0, top, top, offset_xyz[2] - 2.0))]


def _build_office_post_office_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Build 2-storey Office, Dhanlaxmi Bank & Amrita Nagar Post Office (`way/531088187`) + west Post annex."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    cx_b, cy_b, rot = OFFICE_CX, OFFICE_CY, OFFICE_ROT
    zs_base = [
        terrain.sample(*local_to_world_2d(cx_b, cy_b, lx, ly, rot))
        for lx in (-3.8, 3.8)
        for ly in (-12.2, 0.0, 12.2)
    ]
    z_bot = min(zs_base) - 2.0
    z_plinth = max(zs_base) + 0.38
    offset_xyz = (cx_b, cy_b, z_plinth + 3.2)

    c_plinth = srgb_hex_to_linear_rgba("#9B958B")
    c_step = srgb_hex_to_linear_rgba("#C2BBAE")
    c_cream = srgb_hex_to_linear_rgba("#EDE6D8")
    c_shade = srgb_hex_to_linear_rgba("#DDD5C5")
    c_frame = srgb_hex_to_linear_rgba("#F5F2EA")
    c_glass = srgb_hex_to_linear_rgba("#273038")
    c_roof = srgb_hex_to_linear_rgba("#B8B3AA")
    c_post_red = srgb_hex_to_linear_rgba("#B53226")
    c_post_gold = srgb_hex_to_linear_rgba("#E0B84C")
    c_bank_plum = srgb_hex_to_linear_rgba("#5C274C")
    c_steel = srgb_hex_to_linear_rgba("#2A2E33")
    c_tile = srgb_hex_to_linear_rgba("#A95B45")
    c_soffit = srgb_hex_to_linear_rgba("#8A533E")

    def box_l(lx: float, ly: float, z0: float, z1: float, hx: float, hy: float, wall, cap=None, bottom=False) -> None:
        wx, wy = local_to_world_2d(cx_b, cy_b, lx, ly, rot)
        add_box_vc(bm, col_layer, wx, wy, z0, z1, hx, hy, wall, cap, rot_rad=rot, emit_bottom=bottom, offset_xyz=offset_xyz)

    # 1. Foundation plinth + 2 east-facing front veranda steps
    hx, hy = 3.75, 12.2
    box_l(0.0, 0.0, z_bot, z_plinth, hx + 0.35, hy + 0.3, c_plinth, c_step)
    box_l(hx + 0.55, 0.0, z_bot, z_plinth - 0.16, 0.45, hy + 0.1, c_plinth, c_step)

    z_mid = z_plinth + 3.22
    z_up = z_mid + 0.30
    z_roof = z_up + 3.05

    # 2. Ground floor: enclosed west/rear core + recessed 2.0m east veranda porch
    box_l(-1.05, 0.0, z_plinth, z_mid, 2.7, hy, c_cream, c_cream)
    # Recessed shaded inner wall & counter bays inside veranda
    box_l(1.68, -6.5, z_plinth + 0.85, z_plinth + 2.35, 0.06, 2.8, c_glass, c_frame)  # Post office counter grille
    box_l(1.68, -1.6, z_plinth, z_plinth + 2.45, 0.07, 1.0, c_shade, c_frame)        # Post office entrance door
    box_l(1.68, 5.2, z_plinth + 0.85, z_plinth + 2.45, 0.06, 4.4, c_glass, c_frame)   # Bank counter windows
    # Red India Post wall postbox accent inside south veranda
    box_l(1.78, -3.1, z_plinth + 1.05, z_plinth + 1.65, 0.12, 0.20, c_post_red, c_post_red)

    # Ground-floor veranda columns + overhang fascia slab + side return header beams
    for py_col in (-11.5, -4.0, 3.6, 11.5):
        box_l(3.48, py_col, z_plinth, z_mid, 0.20, 0.20, c_cream, c_cream)
    box_l(2.65, 0.0, z_mid, z_up, 1.12, hy, c_shade, c_roof, bottom=True)
    for py_end in (-hy + 0.22, hy - 0.22):
        box_l(2.65, py_end, z_mid - 0.18, z_mid, 1.05, 0.22, c_cream, c_shade, bottom=True)

    # Authentic 2026 fascia signs on east veranda lintel (India Post upper red/gold + Dhanlaxmi Bank plum boards)
    box_l(3.79, -7.2, z_up - 0.12, z_up + 0.65, 0.06, 3.1, c_post_red, c_shade)       # Amritanagar Post Office red fascia (neutral top edge)
    box_l(3.83, -7.2, z_up + 0.22, z_up + 0.42, 0.05, 2.8, c_post_gold, c_post_gold)  # India Post emblem trim
    box_l(3.81, -7.2, z_mid - 0.65, z_mid + 0.05, 0.06, 3.2, c_bank_plum, c_bank_plum) # Dhanlaxmi Bank left sign
    box_l(3.81, 5.2, z_mid - 0.45, z_mid + 0.65, 0.06, 4.6, c_bank_plum, c_bank_plum)  # Dhanlaxmi Bank main sign
    box_l(3.84, 5.2, z_mid - 0.42, z_mid - 0.28, 0.05, 4.3, c_post_gold, c_post_gold)  # Dhanlaxmi gold accent band

    # Exterior dark-steel spiral staircase climbing outside veranda edge to 2nd-floor terrace opening (`lx = 3.92, ly = -2.5`)
    sx_w, sy_w = local_to_world_2d(cx_b, cy_b, 3.92, -2.5, rot)
    add_cylinder_vc(bm, col_layer, sx_w, sy_w, z_plinth, z_up + 1.02, 0.08, 0.08, 6, c_steel, c_steel, offset_xyz=offset_xyz)
    rail_pts: list[tuple[float, float, float]] = []
    for k in range(9):
        ang = rot - 0.35 + k * (math.pi / 3.8)
        tx = sx_w + 0.44 * math.cos(ang)
        ty = sy_w + 0.44 * math.sin(ang)
        tz = z_plinth + 0.34 + k * 0.40
        if k < 8:
            add_box_vc(bm, col_layer, tx, ty, tz, tz + 0.05, 0.40, 0.14, c_steel, c_steel, rot_rad=ang, emit_bottom=True, offset_xyz=offset_xyz)
        rx = sx_w + 0.80 * math.cos(ang)
        ry = sy_w + 0.80 * math.sin(ang)
        rz = tz + 0.88
        rail_pts.append((rx, ry, rz))
        if k in (0, 2, 4, 6, 8):
            add_box_vc(bm, col_layer, rx, ry, tz + 0.02, rz, 0.025, 0.025, c_steel, c_steel, rot_rad=ang, offset_xyz=offset_xyz)
    ox_loc, oy_loc, oz_loc = offset_xyz
    r_w = 0.032
    for k in range(len(rail_pts) - 1):
        p0, p1 = rail_pts[k], rail_pts[k + 1]
        dx_r, dy_r = p1[0] - p0[0], p1[1] - p0[1]
        ln_r = max(1e-4, math.hypot(dx_r, dy_r))
        px_n, py_n = -dy_r / ln_r * r_w, dx_r / ln_r * r_w
        v0a = bm.verts.new((p0[0] - px_n - ox_loc, p0[1] - py_n - oy_loc, p0[2] - r_w - oz_loc))
        v0b = bm.verts.new((p0[0] + px_n - ox_loc, p0[1] + py_n - oy_loc, p0[2] - r_w - oz_loc))
        v0c = bm.verts.new((p0[0] + px_n - ox_loc, p0[1] + py_n - oy_loc, p0[2] + r_w - oz_loc))
        v0d = bm.verts.new((p0[0] - px_n - ox_loc, p0[1] - py_n - oy_loc, p0[2] + r_w - oz_loc))
        v1a = bm.verts.new((p1[0] - px_n - ox_loc, p1[1] - py_n - oy_loc, p1[2] - r_w - oz_loc))
        v1b = bm.verts.new((p1[0] + px_n - ox_loc, p1[1] + py_n - oy_loc, p1[2] - r_w - oz_loc))
        v1c = bm.verts.new((p1[0] + px_n - ox_loc, p1[1] + py_n - oy_loc, p1[2] + r_w - oz_loc))
        v1d = bm.verts.new((p1[0] - px_n - ox_loc, p1[1] - py_n - oy_loc, p1[2] + r_w - oz_loc))
        add_quad_vc(bm, col_layer, v0d, v0c, v1c, v1d, c_steel)
        add_quad_vc(bm, col_layer, v0b, v0a, v1a, v1b, c_steel)
        add_quad_vc(bm, col_layer, v0c, v0b, v1b, v1c, c_steel)
        add_quad_vc(bm, col_layer, v0a, v0d, v1d, v1a, c_steel)
    # 2nd-floor semicircular steel landing & safety cage rail resting flush on overhang slab `z_up`
    box_l(3.55, -2.50, z_up - 0.04, z_up + 0.04, 0.55, 0.65, c_steel, c_steel, bottom=True)
    for k_c in range(4):
        cx_c = 4.05 if k_c in (1, 2) else 3.65
        cy_c = -3.12 + k_c * 0.42
        box_l(cx_c, cy_c, z_up + 0.04, z_up + 0.96, 0.03, 0.03, c_steel, c_steel)
    box_l(4.05, -2.50, z_up + 0.92, z_up + 0.98, 0.03, 0.58, c_steel, c_steel)
    box_l(3.85, -3.10, z_up + 0.92, z_up + 0.98, 0.24, 0.03, c_steel, c_steel)
    box_l(3.85, -1.90, z_up + 0.92, z_up + 0.98, 0.24, 0.03, c_steel, c_steel)

    # 3. Second floor office wing + stepped south-east upper terrace balcony parapet (`main_gate_postoffice_sat.jpg`)
    box_l(-0.55, 0.0, z_up, z_roof, 3.20, hy, c_cream, c_cream)
    # Upper terrace balcony parapet bounded cleanly to south-east wing (`ly = -12.0..-3.5`), leaving `-3.5..-1.8` open at landing
    box_l(3.62, -7.75, z_up, z_up + 0.98, 0.11, 4.25, c_cream, c_shade)
    box_l(3.15, -12.0, z_up, z_up + 0.98, 0.48, 0.11, c_cream, c_shade)
    box_l(3.15, -3.50, z_up, z_up + 0.98, 0.48, 0.11, c_cream, c_shade)
    # Second-floor framed windows (East & West facades + South/North ends)
    for wy_u in (-9.2, -5.0, 1.4, 5.4, 9.4):
        box_l(2.68, wy_u, z_up + 0.85, z_up + 2.25, 0.05, 1.05, c_glass, c_frame)
        box_l(-3.78, wy_u, z_up + 0.85, z_up + 2.25, 0.05, 1.05, c_glass, c_frame)
    for wx_u in (-1.9, 0.8):
        box_l(wx_u, -hy - 0.04, z_up + 0.90, z_up + 2.25, 0.85, 0.05, c_glass, c_frame)
        box_l(wx_u, hy + 0.04, z_up + 0.90, z_up + 2.25, 0.85, 0.05, c_glass, c_frame)

    # 4. Flat weathered concrete parapet terrace roof + compact rooftop stairhead (`main_gate_postoffice_sat.jpg`)
    box_l(-0.55, 0.0, z_roof, z_roof + 0.18, 3.35, hy + 0.15, c_cream, c_roof)
    box_l(-0.55, -hy - 0.02, z_roof + 0.18, z_roof + 0.62, 3.35, 0.13, c_cream, c_cream)
    box_l(-0.55, hy + 0.02, z_roof + 0.18, z_roof + 0.62, 3.35, 0.13, c_cream, c_cream)
    box_l(-3.76, 0.0, z_roof + 0.18, z_roof + 0.62, 0.13, hy + 0.15, c_cream, c_cream)
    box_l(2.66, 0.0, z_roof + 0.18, z_roof + 0.62, 0.13, hy + 0.15, c_cream, c_cream)
    # Compact terrace stairhead box near center-south (`main_gate_postoffice_sat.jpg`)
    box_l(-1.2, -3.8, z_roof + 0.18, z_roof + 1.55, 1.35, 1.45, c_cream, c_roof)

    # 5. Small terracotta-roofed Post Office service annex immediately west beside Staff Quarters Rd
    ax, ay, arot = POST_ANNEX_CX, POST_ANNEX_CY, POST_ANNEX_ROT
    az = terrain.sample(ax, ay)
    add_box_vc(bm, col_layer, ax, ay, az - 1.0, az + 0.25, 2.15, 3.75, c_plinth, c_step, rot_rad=arot, offset_xyz=offset_xyz)
    add_box_vc(bm, col_layer, ax, ay, az + 0.25, az + 2.80, 2.00, 3.60, c_cream, c_cream, rot_rad=arot, offset_xyz=offset_xyz)
    add_hipped_roof_vc(bm, col_layer, ax, ay, az + 2.78, az + 3.95, 2.50, 4.10, c_tile, soffit_rgba=c_soffit, rot_rad=arot, offset_xyz=offset_xyz)
    # Paved stone threshold link tying annex to main Bank/Post Office terrace
    add_box_vc(bm, col_layer, -31.8, -334.0, az - 0.8, az + 0.16, 3.4, 2.4, c_plinth, c_step, rot_rad=rot, offset_xyz=offset_xyz)

    _link_bmesh_object("BLDG_way_531088187", bm, mat, location=offset_xyz)
    return [
        (-39.5, -351.0, z_plinth),
        (-19.8, -350.0, z_plinth + 7.2),
        (-22.5, -324.5, z_plinth + 7.2),
        (-39.5, -325.5, z_plinth),
    ]


def _build_visitor_parking_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Build terrain-hugging sandy Bank & Post Office Forecourt, flush west veranda apron, and road driveway."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    cx_b, cy_b = CAR_LOT_CX, CAR_LOT_CY
    hx, hy, rot = 26.8, 11.4, CAR_LOT_ROT
    z_ref = terrain.sample(cx_b, cy_b)
    cz_b = z_ref + 0.7
    offset_xyz = (cx_b, cy_b, cz_b)
    ox, oy, oz = offset_xyz

    c_lot = srgb_hex_to_linear_rgba("#BEB39E")
    c_curb = srgb_hex_to_linear_rgba("#968C79")

    def _z_surf(wx: float, wy: float) -> float:
        return terrain.sample(wx, wy) + 0.14

    def _z_skirt(wx: float, wy: float) -> float:
        return terrain.sample(wx, wy) - 0.8

    # 1. Subdivided terrain-draped sandy forecourt grid (8x4 quads, hugs grade with zero cliff)
    nx_g, ny_g = 8, 4
    grid_top: list[list[bmesh.types.BMVert]] = []
    grid_bot: list[list[bmesh.types.BMVert]] = []
    for ix in range(nx_g + 1):
        lx = -hx + (2.0 * hx) * (ix / nx_g)
        col_top: list[bmesh.types.BMVert] = []
        col_bot: list[bmesh.types.BMVert] = []
        for iy in range(ny_g + 1):
            ly = -hy + (2.0 * hy) * (iy / ny_g)
            wx, wy = local_to_world_2d(cx_b, cy_b, lx, ly, rot)
            col_top.append(bm.verts.new((wx - ox, wy - oy, _z_surf(wx, wy) - oz)))
            if ix in (0, nx_g) or iy in (0, ny_g):
                col_bot.append(bm.verts.new((wx - ox, wy - oy, _z_skirt(wx, wy) - oz)))
            else:
                col_bot.append(col_top[-1])
        grid_top.append(col_top)
        grid_bot.append(col_bot)

    for ix in range(nx_g):
        for iy in range(ny_g):
            add_quad_vc(
                bm, col_layer,
                grid_top[ix][iy], grid_top[ix + 1][iy],
                grid_top[ix + 1][iy + 1], grid_top[ix][iy + 1], c_lot,
            )
    # Perimeter retaining skirt on S, E, N edges (full W edge grid_top[0][0..4] joins the veranda apron seamlessly)
    for ix in range(nx_g):
        add_quad_vc(bm, col_layer, grid_bot[ix][0], grid_bot[ix + 1][0], grid_top[ix + 1][0], grid_top[ix][0], c_curb)
        add_quad_vc(bm, col_layer, grid_top[ix][ny_g], grid_top[ix + 1][ny_g], grid_bot[ix + 1][ny_g], grid_bot[ix][ny_g], c_curb)
    for iy in range(ny_g):
        add_quad_vc(bm, col_layer, grid_top[nx_g][iy], grid_bot[nx_g][iy], grid_bot[nx_g][iy + 1], grid_top[nx_g][iy + 1], c_curb)

    # 2. Full-frontage west threshold apron running flush along the ENTIRE East plinth of Bank & Post Office
    nx_a = 3
    apron_top: list[list[bmesh.types.BMVert]] = []
    apron_bot: list[list[bmesh.types.BMVert]] = []
    # 5 stations matching ny_g+1 = 5 forecourt west-edge vertices, extending ~1.2m past S & N plinth corners
    office_ly_vals = [-13.4, -6.7, 0.0, 6.7, 13.4]
    for ix in range(nx_a + 1):
        u = ix / nx_a
        col_t: list[bmesh.types.BMVert] = []
        col_b: list[bmesh.types.BMVert] = []
        for iy in range(ny_g + 1):
            if ix == nx_a:
                col_t.append(grid_top[0][iy])
                col_b.append(grid_bot[0][iy])
            else:
                # Start tucked under east plinth/steps (lx = +2.6) so zero green gap appears at S or N step corners
                ox_e, oy_e = local_to_world_2d(OFFICE_CX, OFFICE_CY, 2.6, office_ly_vals[iy], OFFICE_ROT)
                fx_w, fy_w = local_to_world_2d(cx_b, cy_b, -hx, -hy + (2.0 * hy) * (iy / ny_g), rot)
                wx = ox_e * (1.0 - u) + fx_w * u
                wy = oy_e * (1.0 - u) + fy_w * u
                col_t.append(bm.verts.new((wx - ox, wy - oy, _z_surf(wx, wy) - oz)))
                col_b.append(bm.verts.new((wx - ox, wy - oy, _z_skirt(wx, wy) - oz)))
        apron_top.append(col_t)
        apron_bot.append(col_b)

    for ix in range(nx_a):
        for iy in range(ny_g):
            add_quad_vc(
                bm, col_layer,
                apron_top[ix][iy], apron_top[ix + 1][iy],
                apron_top[ix + 1][iy + 1], apron_top[ix][iy + 1], c_lot,
            )
        add_quad_vc(bm, col_layer, apron_bot[ix][0], apron_bot[ix + 1][0], apron_top[ix + 1][0], apron_top[ix][0], c_curb)
        add_quad_vc(bm, col_layer, apron_top[ix][ny_g], apron_top[ix + 1][ny_g], apron_bot[ix + 1][ny_g], apron_bot[ix][ny_g], c_curb)
    for iy in range(ny_g):
        add_quad_vc(bm, col_layer, apron_bot[0][iy + 1], apron_bot[0][iy], apron_top[0][iy], apron_top[0][iy + 1], c_curb)

    # 3. Seamless SW connector driveway sharing forecourt edge `grid_top[1][0]..grid_top[2][0]` down to way/85242112
    n_seg = 6
    x_s0, y_s0 = local_to_world_2d(cx_b, cy_b, -hx + (2.0 * hx) * (1 / nx_g), -hy, rot)
    x_s1, y_s1 = local_to_world_2d(cx_b, cy_b, -hx + (2.0 * hx) * (2 / nx_g), -hy, rot)
    x_e0, y_e0 = -14.6, -366.8
    x_e1, y_e1 = -7.9, -368.1
    prev_l = grid_top[1][0]
    prev_r = grid_top[2][0]
    prev_bl = grid_bot[1][0]
    prev_br = grid_bot[2][0]
    for si in range(1, n_seg + 1):
        t = si / n_seg
        lx_s = x_s0 * (1.0 - t) + x_e0 * t
        ly_s = y_s0 * (1.0 - t) + y_e0 * t
        rx_s = x_s1 * (1.0 - t) + x_e1 * t
        ry_s = y_s1 * (1.0 - t) + y_e1 * t
        vl = bm.verts.new((lx_s - ox, ly_s - oy, _z_surf(lx_s, ly_s) - oz))
        vr = bm.verts.new((rx_s - ox, ry_s - oy, _z_surf(rx_s, ry_s) - oz))
        vbl = bm.verts.new((lx_s - ox, ly_s - oy, _z_skirt(lx_s, ly_s) - oz))
        vbr = bm.verts.new((rx_s - ox, ry_s - oy, _z_skirt(rx_s, ry_s) - oz))
        add_quad_vc(bm, col_layer, prev_l, prev_r, vr, vl, c_lot)
        add_quad_vc(bm, col_layer, prev_bl, prev_l, vl, vbl, c_curb)
        add_quad_vc(bm, col_layer, prev_r, prev_br, vbr, vr, c_curb)
        prev_l, prev_r, prev_bl, prev_br = vl, vr, vbl, vbr
    add_quad_vc(bm, col_layer, prev_l, prev_bl, prev_br, prev_r, c_curb)

    # 4. Crisp stone perimeter kerb, light bank front apron, bay stripes, NE service stalls & parked vehicles
    c_apron = srgb_hex_to_linear_rgba("#CFC7B7")
    c_stripe = srgb_hex_to_linear_rgba("#EDEAE2")
    c_stone = srgb_hex_to_linear_rgba("#8A8171")
    c_tile = srgb_hex_to_linear_rgba("#A95B45")
    c_cream = srgb_hex_to_linear_rgba("#EFE8DC")
    c_dark = srgb_hex_to_linear_rgba("#2B3139")
    c_car1 = srgb_hex_to_linear_rgba("#D6DADE")
    c_car2 = srgb_hex_to_linear_rgba("#52687E")
    c_scoot = srgb_hex_to_linear_rgba("#B84839")

    # Light stone approach pad directly in front of Bank & Post Office steps
    ax_p, ay_p = local_to_world_2d(OFFICE_CX, OFFICE_CY, 5.6, 0.0, OFFICE_ROT)
    az_p = _z_surf(ax_p, ay_p)
    add_box_vc(bm, col_layer, ax_p, ay_p, az_p - 0.25, az_p + 0.025, 1.8, 12.6, c_stone, c_apron, rot_rad=OFFICE_ROT, offset_xyz=offset_xyz)

    # Kerb bumpers within North border [-26.8, 26.8] + parking bay lines skipping NE stall footprint
    for i in range(6):
        lx_k = -21.5 + i * 8.6
        wx_k, wy_k = local_to_world_2d(cx_b, cy_b, lx_k, hy - 0.25, rot)
        wkz = _z_surf(wx_k, wy_k)
        add_box_vc(bm, col_layer, wx_k, wy_k, wkz - 0.04, wkz + 0.16, 4.1, 0.22, c_stone, c_apron, rot_rad=rot, offset_xyz=offset_xyz)
    for lx_l in (-15.0, -9.0, 7.5, 13.5, 19.5, 25.5, 31.5):
        for ly_l in (-hy + 2.8, hy - 2.8):
            if ly_l > 0.0 and lx_l in (19.5, 25.5):
                continue
            wx_l, wy_l = local_to_world_2d(cx_b, cy_b, lx_l - 8.5, ly_l, rot)
            if -hx + 2.0 <= lx_l - 8.5 <= hx - 2.0:
                wlz = _z_surf(wx_l, wy_l)
                add_box_vc(bm, col_layer, wx_l, wy_l, wlz - 0.01, wlz + 0.025, 0.09, 2.2, c_stripe, c_stripe, rot_rad=rot, offset_xyz=offset_xyz)

    # Two small open/terracotta service stalls at North edge of sandy forecourt (`main_gate_postoffice_sat.jpg`)
    for st_lx, st_ly in ((10.5, hy - 1.5), (16.2, hy - 1.5)):
        sx_s, sy_s = local_to_world_2d(cx_b, cy_b, st_lx, st_ly, rot)
        sz_s = _z_surf(sx_s, sy_s)
        add_box_vc(bm, col_layer, sx_s, sy_s, sz_s - 0.2, sz_s + 2.15, 1.55, 1.05, c_cream, c_cream, rot_rad=rot, offset_xyz=offset_xyz)
        add_hipped_roof_vc(bm, col_layer, sx_s, sy_s, sz_s + 2.15, sz_s + 2.95, 1.85, 1.35, c_tile, soffit_rgba=c_stone, rot_rad=rot, offset_xyz=offset_xyz)

    # Low-poly parked cars + scooters in front of Dhanlaxmi Bank & Post Office (`main_gate_postoffice_irl.jpg` & `sat`)
    for clx, cly, crot_off, ccol in ((10.0, -7.8, 0.0, c_car1), (15.5, -7.8, 0.0, c_car2)):
        vx, vy = local_to_world_2d(cx_b, cy_b, clx, cly, rot)
        vz = _z_surf(vx, vy)
        add_box_vc(bm, col_layer, vx, vy, vz, vz + 0.65, 0.92, 2.05, ccol, ccol, rot_rad=rot + crot_off, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, vx, vy, vz + 0.65, vz + 1.22, 0.78, 1.05, c_dark, ccol, rot_rad=rot + crot_off, offset_xyz=offset_xyz)
    for sly, scol in ((-5.5, c_scoot), (-2.2, c_car1), (4.8, c_dark)):
        sx_m, sy_m = local_to_world_2d(OFFICE_CX, OFFICE_CY, 6.2, sly, OFFICE_ROT)
        mz = _z_surf(sx_m, sy_m)
        add_box_vc(bm, col_layer, sx_m, sy_m, mz, mz + 0.85, 0.75, 0.28, scol, c_dark, rot_rad=OFFICE_ROT - 0.35, offset_xyz=offset_xyz)

    _link_bmesh_object("BLDG_hero_visitor_parking", bm, mat, location=offset_xyz)
    return [
        (-17.8, -344.5, _z_surf(-17.8, -344.5)),
        (40.5, -333.0, _z_surf(40.5, -333.0)),
        (34.0, -309.5, _z_surf(34.0, -309.5) + 1.5),
        (-18.0, -322.0, _z_surf(-18.0, -322.0) + 1.5),
    ]


def _register_building_meta(
    context: dict[str, Any],
    fid: str,
    mesh_name: str,
    default_name: str,
    default_category: str,
    default_floors: int,
    default_tags: list[str],
    height_m: float,
    footprint_pts: list[tuple[float, float, float]],
    is_named: bool = True,
) -> None:
    """Append modular hero landmark to `meta_buildings` and `inspectables` using overrides metadata."""
    overrides = context["overrides"]
    config = context["config"]
    ov_entry = (overrides.get("rename_or_retag") or {}).get(fid) or {}

    xs = [p[0] for p in footprint_pts]
    ys = [p[1] for p in footprint_pts]
    zs = [p[2] for p in footprint_pts]
    cx_b = 0.5 * (min(xs) + max(xs))
    cy_b = 0.5 * (min(ys) + max(ys))
    cz_b = 0.5 * (min(zs) + max(zs))
    radius = max(8.0, max(math.hypot(px - cx_b, py - cy_b) for px, py, _ in footprint_pts))

    lat, lon = config.local_xz_to_latlon(cx_b, -cy_b)
    bounds_xz = [round(min(xs), 2), round(-max(ys), 2), round(max(xs), 2), round(-min(ys), 2)]
    footprint_xz = [[round(px, 2), round(-py, 2)] for px, py, _ in footprint_pts]

    tags_list = list(ov_entry.get("tags") or default_tags)
    entry: dict[str, Any] = {
        "id": fid,
        "meshName": mesh_name,
        "name": str(ov_entry.get("name") or default_name),
        "source": "hero",
        "isNamed": bool(is_named),
        "category": str(ov_entry.get("category") or default_category),
        "tags": tags_list,
        "departments": list(ov_entry.get("departments") or []),
        "floors": int(ov_entry.get("floors") or default_floors),
        "heightM": round(float(height_m), 2),
        "center": _blender_to_gltf_xyz(cx_b, cy_b, cz_b),
        "boundingRadius": round(float(radius), 2),
        "latLon": [round(lat, 6), round(lon, 6)],
        "rawTags": {"hero": fid},
    }
    if ov_entry.get("subtitle"):
        entry["subtitle"] = str(ov_entry["subtitle"])

    context["meta_buildings"].append(entry)
    context["inspectables"].append(
        {
            **entry,
            "kind": "building",
            "boundsXZ": bounds_xz,
            "footprintXZ": footprint_xz,
        }
    )


def get_main_gate_feature_trees() -> list[tuple[float, float, int, float]]:
    """Hand-placed (x, y, type, scale) shade trees from `refs/main_gate_irl_user.jpg` (type 1 = broadleaf).

    The big flowering tree whose canopy covers the security cabin on the south verge, a row of shade trees
    along the verge between the kerb and the white-pier fence, and trees behind the visitor shelter.
    """
    return [
        (-30.6, -387.1, 1, 1.42),  # clear canopy beside the security cabin
        (-38.9, -388.3, 1, 1.12),
        (-45.2, -388.8, 1, 1.28),
        (-43.0, -369.0, 1, 1.4),
        (-35.0, -369.0, 1, 1.3),
        (-27.5, -369.5, 1, 1.45),
    ]


def get_main_gate_shade_tree_belts() -> list[tuple[float, float, float, float, float]]:
    """Return rectangular (x0, y0, x1, y1, step) regions for natural shade trees around parking & gate perimeter."""
    return [
        (-86.0, -390.0, -67.0, -342.0, 9.0),  # West woodland buffer north of gate wall
        (-62.0, -304.0, 38.0, -288.0, 9.0),   # North shade belt behind sheds & Car Parking
        (43.0, -356.0, 62.0, -308.0, 9.0),    # East shade belt framing Car Parking lot
        (-6.0, -392.0, 56.0, -366.0, 10.0),   # South-East garden belt north of boundary wall
    ]


def build_hero(context: dict[str, Any]) -> None:
    """Build Main Gate site crossing, compound wall, entrance arch, Security Office & parking facilities."""
    terrain = context["terrain"]
    mat_body = context["mat_body"]
    mat_site = _make_vcol_material("MAT_MainGate", roughness=0.84)
    solid_colliders = context["solid_colliders"]

    _build_site_crossing_and_wall(terrain, mat_site)

    gate_pts = _build_gatehouse_object(terrain, mat_body)
    sec_pts = _build_visitor_shelter_object(terrain, mat_body)
    south_ent_pts = _build_south_entrance_object(terrain, mat_body)
    shed_pts = _build_students_parking_object(terrain, mat_body)
    office_pts = _build_office_post_office_object(terrain, mat_body)
    lot_pts = _build_visitor_parking_object(terrain, mat_body)

    _register_building_meta(
        context, "hero/main-gate", "BLDG_hero_main_gate",
        "Main Gate", "landmark", 2, ["main gate", "gate", "entrance", "gatehouse"], 9.7, gate_pts,
    )
    _register_building_meta(
        context, "hero/south-entrance", "BLDG_hero_south_entrance",
        "Amrita Main Entrance & Security Gate", "landmark", 1,
        ["main entrance", "south entrance", "amrita entrance", "security cabin", "ettimadai", "amrita vishwa vidyapeetham"],
        4.4, south_ent_pts,
    )
    _register_building_meta(
        context, "hero/security-office", "BLDG_hero_security_office",
        "Security Office", "admin", 1, ["security", "security office", "visitor pass"], 3.3, sec_pts,
    )
    _register_building_meta(
        context, "hero/students-parking", "BLDG_hero_students_parking",
        "Main Gate Cycle Parking", "landmark", 1, ["cycle parking", "bike parking", "main gate"], 3.2, shed_pts,
    )
    _register_building_meta(
        context, "way/531088187", "BLDG_way_531088187",
        "Office Building, Dhanlaxmi Bank & Post Office", "admin", 2,
        ["post office", "amrita nagar post office", "dhanlaxmi bank", "bank", "atm", "office", "admin"],
        7.3, office_pts,
    )
    _register_building_meta(
        context, "hero/visitor-parking", "BLDG_hero_visitor_parking",
        "Bank & Office Visitor Forecourt", "landmark", 1, ["forecourt", "main gate", "bank", "post office"], 2.0, lot_pts,
    )

    # Register strict tree-exclusion colliders for sheds, office/post office, forecourt, gate, south bus lot & wall
    extra_colliders = [
        [(-166.0, _wall_y(-166.0) - 1.3), (416.0, _wall_y(416.0) - 1.3),
         (416.0, _wall_y(416.0) + 1.1), (-166.0, _wall_y(-166.0) + 1.1)],        # Tight band along railway compound wall
        [(-64.0, -398.2), (-47.0, -398.2), (-47.0, -393.5), (-64.0, -393.5)],    # Crossing gate piers & speed-breaker
        [(-47.0, -380.5), (-26.5, -380.5), (-26.5, -372.0), (-47.0, -372.0)],    # Visitor shelter (Security Office)
        [(-47.0, -391.5), (-23.0, -391.5), (-23.0, -389.0), (-47.0, -389.0)],    # South kerb fence
        [(-29.0, -392.0), (-12.5, -392.0), (-12.5, -368.5), (-29.0, -368.5)],    # Gatehouse + cabin (Main Gate)
        [(-60.0, -346.0), (-37.0, -346.0), (-37.0, -315.0), (-60.0, -315.0)],    # Cycle parking sheds
        [(-41.0, -352.5), (-18.5, -352.5), (-18.5, -323.5), (-41.0, -323.5)],    # 2-storey Office, Bank & Post Office + annex
        [(-19.5, -346.5), (42.5, -346.5), (42.5, -307.5), (-19.5, -307.5)],      # Sandy forecourt lot
        [(-16.0, -370.0), (-4.5, -370.0), (-4.5, -340.0), (-16.0, -340.0)],      # Sloped forecourt driveway
        [(-43.5, -470.5), (-35.8, -470.5), (-35.8, -448.5), (-43.5, -448.5)],    # South bus compound covered shelter
        [(-30.5, -485.0), (-15.0, -485.0), (-15.0, -432.0), (-30.5, -432.0)],    # Parked bus bays in sandy compound
        [(-70.5, -568.5), (-37.0, -568.5), (-37.0, -554.0), (-70.5, -554.0)],    # South entrance gateway, wing walls & apron
        [(-63.0, -555.0), (-56.5, -555.0), (-56.5, -548.5), (-63.0, -548.5)],    # Front Kerala security cabin
        [(-54.5, -502.5), (-43.0, -502.5), (-43.0, -488.5), (-54.5, -488.5)],    # West parking driveway
        [(-40.0, -565.5), (7.5, -565.5), (7.5, -555.6), (-40.0, -555.6)],        # South decorative compound wall & paver walkway
    ]
    for ring in extra_colliders:
        x0, y0 = min(p[0] for p in ring), min(p[1] for p in ring)
        x1, y1 = max(p[0] for p in ring), max(p[1] for p in ring)
        solid_colliders.append(((x0, y0, x1, y1), [ring]))

    _populate_gate_and_maitheyi_trees(context)
    context.setdefault("tree_zones", []).append(south_entrance_tree_zone())


def south_entrance_tree_zone() -> dict[str, Any]:
    """Every tree between the junction road and the railway, from Street View and the satellite view.

    A leafy avenue lines the entrance road, big trees stand behind both name walls, and the coconut grove west
    of the road is kept set back. Shades 4 and 5 are the light greens; the camera mostly sees the shaded side.
    """
    rng = random.Random(7)
    trees: list[tuple[float, float, int, float, int]] = []

    # Avenue: broad crowns close to both kerbs, unevenly spaced (the east driveway stays open)
    for side, first_y, offset in ((1.0, -549.0, 5.7), (-1.0, -542.0, 5.9)):
        y = first_y
        while y < -424.0:
            road_x = -54.3 - 1.4 * (y + 554.5) / 137.3
            if not (side > 0 and -506.0 <= y <= -485.0):
                trees.append((round(road_x + side * offset + rng.uniform(-0.6, 0.6), 1), round(y, 1), 1,
                              round(rng.uniform(1.10, 1.45), 2), rng.choice((5, 5, 4, 4, 2))))
            y += rng.uniform(6.8, 9.6)

    # Big trees rising behind the two name walls, and a second loose line behind the west avenue
    trees += [
        (-65.4, -552.4, 1, 1.30, 4), (-64.2, -543.6, 1, 1.40, 5), (-66.4, -536.0, 1, 1.25, 4),
        (-46.4, -551.6, 1, 1.50, 5), (-42.0, -552.8, 1, 1.35, 4), (-37.6, -550.4, 1, 1.45, 2),
        (-44.0, -545.0, 1, 1.25, 4), (-36.4, -561.4, 1, 1.20, 5),
        (-66.0, -527.0, 1, 1.10, 4), (-67.5, -505.0, 1, 1.20, 5), (-65.5, -486.0, 1, 1.05, 2),
        (-67.0, -463.0, 1, 1.15, 4), (-66.0, -441.0, 1, 1.25, 5),
        # Shade over the paver walkway benches and the edges of the gravel compound
        (-31.5, -553.0, 1, 1.15, 4), (-24.0, -552.0, 1, 1.20, 5), (-15.0, -551.2, 1, 1.10, 4),
        (-39.0, -506.0, 1, 1.05, 4), (-13.8, -513.5, 1, 1.05, 2), (-13.8, -528.5, 1, 1.10, 5),
        (-38.0, -536.5, 1, 1.05, 4), (1.8, -546.5, 1, 1.15, 5),
    ]
    y = -538.0
    while y < -426.0:
        trees.append((round(-2.2 + rng.uniform(-1.8, 1.8), 1), round(y + rng.uniform(-2.0, 2.0), 1), 1,
                      round(rng.uniform(0.95, 1.30), 2), rng.choice((2, 4, 5))))
        y += rng.uniform(9.0, 14.0)

    # Coconut grove: a planted grid in the satellite view, loosened with jitter and a few gaps
    for row, gy in enumerate(range(-538, -424, 8)):
        for col, gx in enumerate(range(-74, -101, -7)):
            if rng.random() < 0.10:
                continue
            trees.append((round(gx + rng.uniform(-2.0, 2.0) - (row % 2) * 2.5, 1), round(gy + rng.uniform(-2.0, 2.0), 1),
                          0, round(rng.uniform(0.90, 1.18), 2), rng.choice((3, 4, 4, 5))))

    ring = [(-104.0, -563.5), (4.0, -563.5), (4.0, -421.0), (-104.0, -421.0)]
    return {"ring": ring, "trees": trees}


def _populate_gate_and_maitheyi_trees(context: dict[str, Any]) -> None:
    """Restore satellite-matched tropical canopy & palms south of rail, around Bank/Forecourt, Maitheyi, and Tennis Courts."""
    import json
    from pathlib import Path

    hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
    colliders = context.get("solid_colliders") or []

    # Stay cleanly outside `gargi_guesthouse_grounds` so we never fight its `tree_zones`
    gargi_ring: list[tuple[float, float]] = []
    gargi_path = Path(__file__).resolve().parent.parent / "data" / "gargi_guesthouse_grounds.json"
    if gargi_path.exists():
        gargi_ring = [(float(x), float(y)) for x, y in json.loads(gargi_path.read_text(encoding="utf-8")).get("ring", [])]

    def _pt_in_ring(px: float, py: float, ring: list[tuple[float, float]]) -> bool:
        inside = False
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / ((y2 - y1) or 1e-12) + x1):
                inside = not inside
        return inside

    def _seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 <= 1e-8:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    road_lines: list[tuple[float, float, float, float, float]] = [
        # Main Gate -> Maitheyi -> Tennis road (`way/128964701`)
        (-54.3, -569.0, -55.5, -392.2, 5.4),
        (-86.0, -570.8, 44.0, -555.6, 5.8),
        (-54.6, -495.5, -43.5, -495.5, 6.2),
        (-55.5, -392.2, -48.1, -384.2, 5.2),
        (-48.1, -384.2, 162.3, -374.1, 5.0),
        (-55.5, -392.2, -26.8, -338.0, 5.2),
        # Staff Quarters Rd (`way/85242112`)
        (-55.5, -392.2, -43.0, -314.0, 4.8),
        (-43.0, -314.0, -32.6, -260.5, 5.0),
        # Maitheyi Tennis Loop & Garden path & Entrance Walk
        (167.5, -263.0, 76.0, -266.3, 5.0),
        (72.0, -269.5, 79.0, -379.3, 5.0),
        (44.5, -261.8, 75.5, -266.3, 3.8),
        (120.6, -263.8, 120.6, -298.0, 4.2),
        # Railway tracks
        (-90.0, -408.5, 60.0, -404.0, 5.2),
        (-90.0, -417.5, 60.0, -412.5, 5.2),
    ]

    placed_xy: list[tuple[float, float]] = []

    def _ok(tx: float, ty: float, min_sep: float) -> bool:
        if gargi_ring and _pt_in_ring(tx, ty, gargi_ring):
            return False
        for (x0, y0, x1, y1), rings in colliders:
            if (x0 - 2.0) <= tx <= (x1 + 2.0) and (y0 - 2.0) <= ty <= (y1 + 2.0):
                if _pt_in_ring(tx, ty, rings[0]):
                    return False
                r0 = rings[0]
                for i in range(len(r0)):
                    if _seg_dist(tx, ty, r0[i][0], r0[i][1], r0[(i + 1) % len(r0)][0], r0[(i + 1) % len(r0)][1]) < 2.0:
                        return False
        for ax, ay, bx, by, pad in road_lines:
            if _seg_dist(tx, ty, ax, ay, bx, by) < pad:
                return False
        # Keep interior of south gravel bus compound clear (only perimeter trees along x=-3.5, sub-compound, & bench shade border)
        if -46.0 <= tx <= -6.2 and -556.0 <= ty <= -420.0:
            if not (-38.5 <= tx <= -16.0 and -538.0 <= ty <= -506.0) and not (-34.0 <= tx <= -12.0 and -554.5 <= ty <= -550.0):
                return False
        # Keep West parking driveway & entrance apron clear
        if -54.0 <= tx <= -44.0 and -503.0 <= ty <= -488.0:
            return False
        # Keep Maitheyi Garden terrace clear
        if 103.5 <= tx <= 137.5 and -323.0 <= ty <= -271.5:
            return False
        s2 = min_sep * min_sep
        for ex, ey in placed_xy:
            if (tx - ex) ** 2 + (ty - ey) ** 2 < s2:
                return False
        return True

    def _add(tx: float, ty: float, ttype: int, sc: tuple[float, float], shade: int, sep: float = 5.4) -> None:
        if _ok(tx, ty, sep):
            hand_trees.append((round(tx, 1), round(ty, 1), ttype, sc, shade))
            placed_xy.append((tx, ty))

    # 1. South-of-Rail coconut palm plantation (west of road) & road/compound borders (`south_of_rail_sat.jpg`)
    idx = 0
    yy = -538.0
    while yy <= -424.0:
        _add(-62.0 - (idx % 2) * 1.4, yy, 0, (1.05, 1.25), idx % 4, sep=6.5)
        _add(-71.5 - ((idx + 1) % 2) * 1.8, yy + 2.5, 0, (0.95, 1.20), (idx + 1) % 4, sep=6.5)
        if not (-504.0 <= yy <= -487.0):
            _add(-48.5 + (idx % 2) * 0.8, yy + 1.5, 1 if idx % 3 else 0, (0.95, 1.22), (idx + 2) % 4, sep=6.8)
        _add(-2.2 + (idx % 2) * 1.6, yy, 1, (1.05, 1.32), idx % 4, sep=6.8)
        yy += 11.5
        idx += 1
    for tx, ty, tt, sh in (
        (-39.0, -506.0, 1, 1), (-13.8, -513.5, 1, 2), (-13.8, -528.5, 1, 0),
        (-38.0, -536.5, 1, 3), (1.8, -546.5, 1, 1), (32.5, -544.0, 1, 2),
        (16.0, -492.0, 1, 0), (28.0, -455.0, 1, 3), (-62.5, -551.0, 1, 1),
        # Shade trees immediately behind the south decorative compound wall, overhanging the 3 concrete benches
        (-31.5, -553.0, 1, 0), (-24.0, -552.2, 1, 2), (-15.0, -551.4, 1, 1),
    ):
        _add(tx, ty, tt, (1.05, 1.28), sh, sep=6.0)

    # 2. North/East/West enclosure canopy around Bank/Post Office, West Shed & Visitor Parking (`main_gate_postoffice_sat.jpg`)
    belts: tuple[tuple[float, float, float, float, float, float, int], ...] = (
        (-48.5, -365.0, -28.0, -278.0, 7.2, 6.8, 0),   # West/NW behind Post Office & West Shed
        (-24.0, -305.5, 68.5, -268.5, 6.4, 6.4, 2),    # Canopy filling bare meadow south of Maitheyi up to Bank/Forecourt
        (43.5, -370.0, 68.5, -305.0, 6.8, 6.6, 1),     # Lush green grove east of Visitor Parking toward Tennis Loop Rd
        (81.5, -315.5, 102.5, -269.0, 6.2, 6.6, 3),    # Canopy NW of Tennis Courts & W of Maitheyi Garden
        (138.5, -314.0, 165.0, -269.0, 6.6, 6.8, 0),   # Canopy NE of Tennis Courts up to Amrita Univ main Rd
    )
    gi = 0
    for bx0, by0, bx1, by1, sx_step, sy_step, sh_off in belts:
        y = by0
        while y <= by1 + 0.01:
            x = bx0 + (1.5 if (gi % 2) else 0.0)
            while x <= bx1 + 0.01:
                tt = 0 if (gi % 11 == 5) else 1
                _add(x, y, tt, (0.98, 1.32) if tt == 1 else (0.95, 1.15), (gi + sh_off) % 4, sep=5.6)
                x += sx_step
                gi += 1
            y += sy_step

    # 3. Flowering orange-red gulmohar / flame trees (`shade=6`) framing Visitor Parking NE edge & Maitheyi Vault (`top_google` refs)
    for fx, fy, fsc in (
        (14.5, -311.5, 1.20), (22.0, -310.0, 1.24), (29.5, -308.5, 1.18), (36.8, -308.0, 1.15),
        (35.8, -267.5, 1.18), (40.5, -269.0, 1.15),
    ):
        _add(fx, fy, 1, (fsc, fsc), 6, sep=4.5)

    # 4. Unevenly spaced shade trees, palms & Gulmohar behind the railway-side campus compound wall (`ptMO2l2Tn2o` 1:58, 2:23, 2:33)
    for wx, dy_behind, tt, sc, sh in (
        (-136.0, 5.2, 1, (1.15, 1.38), 0),
        (-121.0, 4.1, 1, (0.92, 1.10), 2),
        (-104.5, 6.4, 0, (1.02, 1.18), 1),
        (-91.0, 4.4, 1, (1.25, 1.48), 1),
        (-77.5, 5.8, 1, (0.88, 1.05), 3),
        (-69.0, 4.2, 1, (1.12, 1.30), 2),
        (-4.5, 4.2, 1, (1.08, 1.32), 1),
        (6.5, 5.4, 1, (1.28, 1.50), 6),   # Bright orange-red Gulmohar east of gate
        (19.0, 4.1, 1, (0.90, 1.08), 0),
        (34.5, 5.8, 0, (1.05, 1.22), 2),
        (48.0, 4.5, 1, (1.20, 1.42), 3),
        (63.5, 6.2, 1, (0.95, 1.18), 6),  # Second Gulmohar east along railway corridor
        (82.0, 4.3, 1, (1.15, 1.38), 1),
        (103.5, 5.6, 1, (1.02, 1.25), 2),
    ):
        _add(wx, _wall_y(wx) + dy_behind, tt, sc, sh, sep=5.2)
