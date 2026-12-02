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
from typing import Any

import bmesh
import bpy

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

WEST_SHED_CX = -43.0
WEST_SHED_CY = -314.0
WEST_SHED_ROT = 0.15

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


# OSM `way/128964701` south of the level crossing, towards the Coimbatore-Palakkad highway
SOUTH_ROAD_PTS = [(-55.7, -417.2), (-54.9, -454.2), (-54.3, -562.7), (-51.3, -568.2)]
SOUTH_ROAD_START_Y = -417.7   # just south of the concrete crossing plate
SOUTH_ROAD_MAX_LEN = 160.0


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
    """Asphalt carriageway + black/yellow kerb dashes continuing `way/128964701` south of the rails."""
    c_asphalt = srgb_hex_to_linear_rgba("#9EA4AB")
    c_kerbs = (srgb_hex_to_linear_rgba("#2C3035"), srgb_hex_to_linear_rgba("#E5C544"))
    half_w, kerb_w = 2.4, 0.42
    z_road, z_kerb = 0.275, 0.305  # sits just above the campus road's rounded end cap & kerb (0.23 / 0.265)

    end_y = max(SOUTH_ROAD_START_Y - SOUTH_ROAD_MAX_LEN, terrain.core_min_y + 2.0)
    # Resample the centreline every ~4 m from the start point down to end_y
    poly = [(SOUTH_ROAD_PTS[0][0], SOUTH_ROAD_START_Y)] + list(SOUTH_ROAD_PTS[1:])
    samples: list[tuple[float, float]] = [poly[0]]
    for (ax, ay), (bx, by) in zip(poly[:-1], poly[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay) / 4.0)))
        done = False
        for k in range(1, n + 1):
            x, y = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
            if y <= end_y:
                t = (ay - end_y) / (ay - by)
                samples.append((ax + (bx - ax) * t, end_y))
                done = True
                break
            samples.append((x, y))
        if done:
            break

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
        col = c_kerbs[i % 2]
        for side in (-1.0, 1.0):
            a_in, a_out = side * half_w, side * (half_w + kerb_w)
            _quad_facing(bm, col_layer, [pt(i, a_in, z_kerb), pt(i, a_out, z_kerb), pt(i + 1, a_out, z_kerb),
                                          pt(i + 1, a_in, z_kerb)], (0.0, 0.0, 1.0), col)
            nx, ny = normal(i)
            skirt = (col[0] * 0.72, col[1] * 0.72, col[2] * 0.72, 1.0)
            q0, q1 = pt(i, a_out, z_kerb), pt(i + 1, a_out, z_kerb)
            _quad_facing(bm, col_layer, [(q0[0], q0[1], q0[2] - 0.45), (q1[0], q1[1], q1[2] - 0.45), q1, q0],
                         (nx * side, ny * side, 0.0), skirt)



def _build_site_crossing_and_wall(terrain: Any, mat: bpy.types.Material) -> None:
    """Build railway level-crossing road apron/shoulders and campus brick-and-cream perimeter compound wall."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    c_stripe = srgb_hex_to_linear_rgba("#E8D24A")
    c_dark = srgb_hex_to_linear_rgba("#25292E")
    c_brick = srgb_hex_to_linear_rgba("#A65E44")
    c_cream = srgb_hex_to_linear_rgba("#EFE8DC")
    c_coping = srgb_hex_to_linear_rgba("#9E5B42")

    # 1. Railway level crossing (rails at y -408.3 / -417.2): warning posts, lifting-barrier gates on both
    #    approaches, and the approach road extended south of the tracks (campus roads stop at the rails)
    _append_south_approach_road(bm, col_layer, terrain)
    _add_level_crossing_gate(bm, col_layer, terrain, -51.85, -403.0, -1.0)  # north approach, arm spans west
    _add_level_crossing_gate(bm, col_layer, terrain, -59.35, -422.4, 1.0)   # south approach, arm spans east
    for lx, ly in ((-55.55, -420.5), (-55.55, -404.2)):
        for side in (-1.0, 1.0):
            bx, by = lx + side * 4.4, ly
            bz = terrain.sample(bx, by)
            add_box_vc(bm, col_layer, bx, by, bz - 0.4, bz + 0.9, 0.16, 0.16, c_dark, c_stripe)
            add_box_vc(bm, col_layer, bx, by, bz + 0.9, bz + 1.45, 0.18, 0.18, c_stripe, c_dark)

    # 2. Continuous Campus Compound Wall parallel to the northern railway tracks (gap [-63.2 .. -47.8] at Main Gate)
    for x0, x1 in ((-165.0, -63.2), (-47.8, 122.0)):
        span = x1 - x0
        steps = max(2, int(round(span / 14.0)))
        dx_step = span / steps
        for i in range(steps):
            xa = x0 + i * dx_step
            xb = x0 + (i + 1) * dx_step
            xm = 0.5 * (xa + xb)
            ym = _wall_y(xm)
            zm = terrain.sample(xm, ym)
            half_seg = math.hypot(xb - xa, _wall_y(xb) - _wall_y(xa)) * 0.5
            # Lower brick plinth + cream wall body + terracotta coping
            add_box_vc(
                bm, col_layer, xm, ym, zm - 1.5, zm + 0.70,
                half_seg, 0.22, c_brick, c_brick, rot_rad=WALL_ROT_RAD,
            )
            add_box_vc(
                bm, col_layer, xm, ym, zm + 0.70, zm + 2.05,
                half_seg, 0.19, c_cream, c_cream, rot_rad=WALL_ROT_RAD,
            )
            add_box_vc(
                bm, col_layer, xm, ym, zm + 2.05, zm + 2.24,
                half_seg + 0.04, 0.25, c_coping, c_coping, rot_rad=WALL_ROT_RAD,
            )

        # Brick masonry pilasters every ~14m along the compound wall
        for i in range(steps + 1):
            px = x0 + i * dx_step
            py = _wall_y(px)
            pz = terrain.sample(px, py)
            add_box_vc(
                bm, col_layer, px, py, pz - 1.5, pz + 2.48,
                0.34, 0.34, c_brick, c_coping, rot_rad=WALL_ROT_RAD,
            )

    _append_crossing_gate(bm, col_layer, terrain)
    _append_south_kerb_fence(bm, col_layer, terrain)

    _link_bmesh_object("GROUND_MainGateSite", bm, mat)


def _append_crossing_gate(bm: bmesh.types.BMesh, col_layer: Any, terrain: Any) -> None:
    """Railway-crossing entry: brick piers with lantern caps and AMRITA signage wing walls (no booth/barrier/canopy)."""
    offset_xyz = (0.0, 0.0, 0.0)

    c_brick = srgb_hex_to_linear_rgba("#A65E44")
    c_cream = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_cream"])
    c_white = srgb_hex_to_linear_rgba(HERO_PALETTE["stucco_white"])
    c_maroon = srgb_hex_to_linear_rgba(HERO_PALETTE["amrita_maroon"])
    c_dark = srgb_hex_to_linear_rgba(HERO_PALETTE["portico_dark"])
    c_glass = srgb_hex_to_linear_rgba("#384958")

    # 1. Twin tall terracotta-brick square entrance piers with cream cornice & modern lantern caps (main_gate_arch.jpg)
    for side in (-1.0, 1.0):
        px = GATE_CX + side * 6.2
        py = _wall_y(px)
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 1.5, pz + 0.65, 0.85, 0.85, c_cream, c_brick, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 0.65, pz + 4.35, 0.74, 0.74, c_brick, c_white, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 4.35, pz + 4.65, 0.84, 0.84, c_cream, c_brick, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, px, py, pz + 4.65, pz + 5.28, 0.44, 0.44, c_glass, c_dark, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)

        # Flanking wing walls with carved AMRITA signage marquee on south (approach) face
        wx = px + side * 3.8
        wy = _wall_y(wx)
        wz = terrain.sample(wx, wy)
        add_box_vc(bm, col_layer, wx, wy, wz - 1.5, wz + 2.65, 2.95, 0.28, c_brick, c_cream, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        sx, sy = local_to_world_2d(wx, wy, 0.0, -0.31, WALL_ROT_RAD)
        add_box_vc(bm, col_layer, sx, sy, wz + 1.15, wz + 2.15, 2.35, 0.05, c_maroon, c_maroon, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)
        add_box_vc(bm, col_layer, sx, sy - 0.03, wz + 1.45, wz + 1.88, 1.95, 0.04, c_white, c_white, rot_rad=WALL_ROT_RAD, offset_xyz=offset_xyz)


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
    """White-piered compound fence with dark iron grille along the south verge, bend -> security cabin."""
    c_white = srgb_hex_to_linear_rgba("#F1EFEA")
    c_grille = srgb_hex_to_linear_rgba("#454B53")
    rot = math.atan2(1.3, 19.9)
    xs = [-46.0 + i * 3.75 for i in range(7)]  # -46.0 .. -23.5
    piers = [(x, _road_cy(x) - 6.3) for x in xs]
    for (xa, ya), (xb, yb) in zip(piers[:-1], piers[1:]):
        xm, ym = 0.5 * (xa + xb), 0.5 * (ya + yb)
        zm = terrain.sample(xm, ym)
        half = 0.5 * math.hypot(xb - xa, yb - ya)
        add_box_vc(bm, col_layer, xm, ym, zm - 0.5, zm + 0.6, half, 0.13, c_white, c_white, rot_rad=rot)
        add_box_vc(bm, col_layer, xm, ym, zm + 0.6, zm + 1.85, half, 0.025, c_grille, c_grille, rot_rad=rot)
    for px, py in piers:
        pz = terrain.sample(px, py)
        add_box_vc(bm, col_layer, px, py, pz - 0.5, pz + 2.1, 0.24, 0.24, c_white, c_white, rot_rad=rot)
        add_box_vc(bm, col_layer, px, py, pz + 2.1, pz + 2.3, 0.31, 0.31, c_white, c_white, rot_rad=rot)


def _build_students_parking_object(terrain: Any, mat: bpy.types.Material) -> list[tuple[float, float, float]]:
    """Build single low-profile west covered utility shelter under the trees (circled east shed removed)."""
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Color")

    cx_b, cy_b, hx, hy, srot = WEST_SHED_CX, WEST_SHED_CY, 3.1, 7.6, WEST_SHED_ROT
    cz_b = terrain.sample(cx_b, cy_b) + 1.8
    offset_xyz = (cx_b, cy_b, cz_b)

    c_slab = srgb_hex_to_linear_rgba("#B2AEA6")
    c_curb = srgb_hex_to_linear_rgba("#8A8780")
    c_steel = srgb_hex_to_linear_rgba("#383E46")
    c_roof_top = srgb_hex_to_linear_rgba("#9E5B45")
    c_roof_under = srgb_hex_to_linear_rgba("#7A5244")

    zs = [
        terrain.sample(*local_to_world_2d(cx_b, cy_b, lx, ly, srot))
        for lx in (-hx, hx)
        for ly in (-hy, 0.0, hy)
    ]
    z_pad = max(zs) + 0.14
    z_bot = min(zs) - 1.5
    add_box_vc(bm, col_layer, cx_b, cy_b, z_bot, z_pad, hx, hy, c_curb, c_slab, rot_rad=srot, offset_xyz=offset_xyz)

    n_bays = 4
    for i in range(n_bays + 1):
        ly = -hy + 0.7 + (2.0 * hy - 1.4) * (i / n_bays)
        for lx in (-hx + 0.4, hx - 0.4):
            px, py = local_to_world_2d(cx_b, cy_b, lx, ly, srot)
            add_cylinder_vc(
                bm, col_layer, px, py, z_pad - 0.05, z_pad + 2.75,
                0.09, 0.09, 5, c_steel, c_steel, offset_xyz=offset_xyz,
            )

    z_eave = z_pad + 2.72
    z_peak = z_pad + 3.55
    add_gabled_roof_vc(
        bm, col_layer, cx_b, cy_b, z_eave, z_peak,
        hx + 0.45, hy + 0.35, c_roof_top, c_roof_under,
        rot_rad=srot, ridge_along_x=False, soffit_rgba=c_roof_under, offset_xyz=offset_xyz,
    )

    _link_bmesh_object("BLDG_hero_students_parking", bm, mat, location=offset_xyz)
    return [
        (-48.0, -323.0, cz_b - 2.0),
        (-38.0, -323.0, cz_b + 3.6),
        (-38.0, -305.0, cz_b + 3.6),
        (-48.0, -305.0, cz_b - 2.0),
    ]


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

    # Authentic 2026 fascia signs on east veranda lintel (India Post upper red + Dhanlaxmi Bank plum boards)
    box_l(3.79, -7.2, z_up - 0.12, z_up + 0.65, 0.06, 3.1, c_post_red, c_shade)       # Amritanagar Post Office red fascia (neutral top edge)
    box_l(3.81, -7.2, z_mid - 0.65, z_mid + 0.05, 0.06, 3.2, c_bank_plum, c_bank_plum) # Dhanlaxmi Bank left sign
    box_l(3.81, 5.2, z_mid - 0.45, z_mid + 0.65, 0.06, 4.6, c_bank_plum, c_bank_plum)  # Dhanlaxmi Bank main sign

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
        (-30.0, -387.0, 1, 1.85),  # big canopy over the security cabin
        (-37.5, -388.0, 1, 1.45),
        (-44.5, -388.6, 1, 1.35),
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
    shed_pts = _build_students_parking_object(terrain, mat_body)
    office_pts = _build_office_post_office_object(terrain, mat_body)
    lot_pts = _build_visitor_parking_object(terrain, mat_body)

    _register_building_meta(
        context, "hero/main-gate", "BLDG_hero_main_gate",
        "Main Gate", "landmark", 2, ["main gate", "gate", "entrance", "gatehouse"], 9.7, gate_pts,
    )
    _register_building_meta(
        context, "hero/security-office", "BLDG_hero_security_office",
        "Security Office", "admin", 1, ["security", "security office", "visitor pass"], 3.3, sec_pts,
    )
    _register_building_meta(
        context, "hero/students-parking", "BLDG_hero_students_parking",
        "Main Gate Covered Shelter", "landmark", 1, ["shelter", "main gate"], 3.55, shed_pts, is_named=False,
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

    # Register strict tree-exclusion colliders for sheds, office/post office, forecourt, gate & compound wall
    extra_colliders = [
        [(-166.0, -402.5), (124.0, -392.0), (124.0, -386.5), (-166.0, -397.0)],  # Tilted compound wall
        [(-67.0, -398.5), (-44.0, -398.5), (-44.0, -393.0), (-67.0, -393.0)],    # Crossing piers & wing walls
        [(-47.0, -380.5), (-26.5, -380.5), (-26.5, -372.0), (-47.0, -372.0)],    # Visitor shelter (Security Office)
        [(-47.0, -391.5), (-23.0, -391.5), (-23.0, -389.0), (-47.0, -389.0)],    # South kerb fence
        [(-29.0, -392.0), (-12.5, -392.0), (-12.5, -368.5), (-29.0, -368.5)],    # Gatehouse + cabin (Main Gate)
        [(-48.5, -324.0), (-36.5, -324.0), (-36.5, -304.5), (-48.5, -304.5)],    # West covered shelter
        [(-41.0, -352.5), (-18.5, -352.5), (-18.5, -323.5), (-41.0, -323.5)],    # 2-storey Office, Bank & Post Office + annex
        [(-19.5, -346.5), (42.5, -346.5), (42.5, -307.5), (-19.5, -307.5)],      # Sandy forecourt lot
        [(-16.0, -370.0), (-4.5, -370.0), (-4.5, -340.0), (-16.0, -340.0)],      # Sloped forecourt driveway
    ]
    for ring in extra_colliders:
        x0, y0 = min(p[0] for p in ring), min(p[1] for p in ring)
        x1, y1 = max(p[0] for p in ring), max(p[1] for p in ring)
        solid_colliders.append(((x0, y0, x1, y1), [ring]))
