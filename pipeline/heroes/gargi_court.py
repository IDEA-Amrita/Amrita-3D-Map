"""Basketball court beside the Gargi hall (`way/380702793`): terracotta surround, slate-blue court, full FIBA lines and hoops.

`way/380702793` is listed in `overrides.json` `exclude_ids` so this module emits the satellite-aligned
level terracotta slab + retaining skirt + slate-blue acrylic court + painted keys + full FIBA markings + hoops
cleanly inside a dedicated local-bounds mesh (zero z-fighting).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import add_quad_vc, srgb_hex_to_linear_rgba
from .yagnavalkya_courts import C_LINE, C_SKIRT, _arc, _Frame, _hoop, _line, _make_vcol_material, _outline, _rect, _skirt

PITCH_ID = "way/380702793"
SHIFT_XY = (3.0, 0.0)  # +3.0 m east to lock onto z20 satellite footprint
COURT_ROT_DEG = -3.0   # slight CCW tilt matching satellite court alignment
COURT_CENTER_XY = (-20.30 + SHIFT_XY[0], -43.04 + SHIFT_XY[1])  # (-17.30, -43.04)
SLAB_W, SLAB_L = 22.8, 38.2
PLAY_HW, PLAY_HL = 7.5, 14.0

C_SURROUND = "#B55D4B"  # weathered terracotta acrylic surround
C_PLAY = "#455973"      # slate-blue acrylic play area
C_KEY = "#B55D4B"       # terracotta painted keys
Z_LINES = 0.06          # flush visually, safely clear of local-mesh Draco quantisation
Z_KEYS = 0.03           # painted keys sit between the court and the lines (3 cm steps, no z-fighting)


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    cx, cy = COURT_CENTER_XY
    fr = _Frame(cx, cy, math.radians(COURT_ROT_DEG))
    hw, hl = SLAB_W * 0.5, SLAB_L * 0.5

    # 1 m probe grid: a coarse 5x7 grid missed a terrain vertex that came within 1 cm of the slab top
    nu, nv = int(math.ceil(2 * hw)), int(math.ceil(2 * hl))
    zs = [terrain.sample(*fr.w(-hw + 2 * hw * i / nu, -hl + 2 * hl * j / nv)) for i in range(nu + 1) for j in range(nv + 1)]
    z_top = max(zs) + 0.22
    ring = _rect(fr, hw, hl)

    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    c_surr = srgb_hex_to_linear_rgba(C_SURROUND)
    c_play = srgb_hex_to_linear_rgba(C_PLAY)
    c_key = srgb_hex_to_linear_rgba(C_KEY)
    c_line = srgb_hex_to_linear_rgba(C_LINE)

    _skirt(bm, col, ring, z_top, min(zs) - 1.5, srgb_hex_to_linear_rgba(C_SKIRT))

    # Non-overlapping surround strips + slate-blue inner court on single plane
    def _q(pts: list[tuple[float, float]], z: float, rgba: Any) -> None:
        v = [bm.verts.new((*fr.w(u, w), z)) for u, w in pts]
        add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)

    _q([(-hw, -hl), (hw, -hl), (hw, -PLAY_HL), (-hw, -PLAY_HL)], z_top, c_surr)
    _q([(-hw, PLAY_HL), (hw, PLAY_HL), (hw, hl), (-hw, hl)], z_top, c_surr)
    _q([(-hw, -PLAY_HL), (-PLAY_HW, -PLAY_HL), (-PLAY_HW, PLAY_HL), (-hw, PLAY_HL)], z_top, c_surr)
    _q([(PLAY_HW, -PLAY_HL), (hw, -PLAY_HL), (hw, PLAY_HL), (PLAY_HW, PLAY_HL)], z_top, c_surr)
    _q([(-PLAY_HW, -PLAY_HL), (PLAY_HW, -PLAY_HL), (PLAY_HW, PLAY_HL), (-PLAY_HW, PLAY_HL)], z_top, c_play)

    # Compact white FIBA markings (low-poly arcs) + terracotta keys + two hoops
    z_ln = z_top + Z_LINES
    _outline(bm, col, fr, PLAY_HW, PLAY_HL, z_ln, c_line)
    _line(bm, col, fr, -PLAY_HW, 0.0, PLAY_HW, 0.0, z_ln, c_line)
    _arc(bm, col, fr, 0.0, 0.0, 1.8, 0.0, 2 * math.pi, 10, z_ln, c_line)
    key_hw, key_d, three_r = 2.45, 5.8, 6.75
    corner_u = PLAY_HW - 0.9
    for sgn in (-1.0, 1.0):
        base = sgn * PLAY_HL
        ft = sgn * (PLAY_HL - key_d)
        hoop_v = sgn * (PLAY_HL - 1.575)
        a_in = -sgn * math.pi / 2
        _q([(-key_hw, base), (key_hw, base), (key_hw, ft), (-key_hw, ft)], z_top + Z_KEYS, c_key)
        _line(bm, col, fr, -key_hw, base, -key_hw, ft, z_ln, c_line)
        _line(bm, col, fr, key_hw, base, key_hw, ft, z_ln, c_line)
        _line(bm, col, fr, -key_hw, ft, key_hw, ft, z_ln, c_line)
        _arc(bm, col, fr, 0.0, ft, 1.8, a_in - math.pi / 2, a_in + math.pi / 2, 6, z_ln, c_line)
        dv = math.sqrt(three_r * three_r - corner_u * corner_u)
        v_meet = hoop_v - sgn * dv
        for su in (-1.0, 1.0):
            _line(bm, col, fr, su * corner_u, base, su * corner_u, v_meet, z_ln, c_line)
        span = math.pi / 2 - math.atan2(dv, corner_u)
        _arc(bm, col, fr, 0.0, hoop_v, three_r, a_in - span, a_in + span, 10, z_ln, c_line)
        _hoop(bm, col, fr, sgn, PLAY_HL, z_top)

    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0), [ring]))

    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_GargiCourt")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_GargiCourt"))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_GargiCourt", mesh))
