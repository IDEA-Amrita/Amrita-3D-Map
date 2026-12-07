"""Modular hero: two volleyball courts on the open ground east of the Agastya/Gautama Mess.

Per the owner, the bare ground between the Mess and Gauthama Bhavanam holds two volleyball courts on
its road (north) side; Esri imagery shows the bare red-earth patches there. Each court is a level
red-earth pad (standard 9 x 18 m court plus run-off) with white boundary, centre and attack lines and a
net on two steel posts. The courts sit side by side along the road, long axis north-south.

Positions use Agasthya Bhavanam's local frame (u east along its south face, v north), like the night
canteen: the Mess spans u 17.5-48.5, v 55-109, Gauthama's west face is at u ~95, and the road north of
them runs v = 114 + 0.27 * (u - 13). Everything merges into `STATIC_HeroAccents` (no extra draw call),
and both pads are solid colliders so no scattered trees grow on them. Each court has a chain-link cage
(dark-green posts and rails, gate on the south side); the see-through panels append into the tennis
courts' `GROUND_TennisFence` mesh, which is why this module is named to load after `tennis_courts`.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models import agasthya_hero as ah
from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba

from .yagnavalkya_courts import _Frame, _make_vcol_material

COURT_CENTRES = ((64.5, 110.0), (83.5, 110.0))  # (u, v) in Agasthya's frame
COURT_HW, COURT_HL = 4.5, 9.0  # standard 9 x 18 m court, long axis along v
PAD_HW, PAD_HL = 7.5, 12.0  # red-earth pad incl. run-off
ATTACK_V = 3.0  # attack lines 3 m either side of the net
NET_Z0, NET_Z1 = 1.55, 2.43  # net band (men's height 2.43 m)
POST_OUT = 0.6  # posts stand this far outside the side lines
Z_LINES = 0.25  # lines float clear of the pad (the GLB's ~9 cm height quantisation)
LINE_W = 0.12
C_EARTH = "#B5754F"  # worn red-earth playing surface
C_SKIRT = "#8C5A3C"
C_LINE = "#F2F0EA"
C_POST = "#5E656B"
C_NET = "#26292D"
CAGE_INSET = 0.4  # fence runs this far inside the pad edge
CAGE_H = 3.6
POST_STEP = 3.0
GATE_W = 1.6  # gate gap in the middle of each cage's south (hostel-facing) side
C_CAGE = "#2A5A36"  # dark-green posts and rails, matching the other campus cages


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    host = bpy.data.objects.get("STATIC_HeroAccents")
    bm = bmesh.new()
    if host is not None:
        bm.from_mesh(host.data)
        col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    else:
        col = bm.loops.layers.color.new("Color")

    earth, skirt, line = (srgb_hex_to_linear_rgba(c) for c in (C_EARTH, C_SKIRT, C_LINE))
    post, net = srgb_hex_to_linear_rgba(C_POST), srgb_hex_to_linear_rgba(C_NET)
    cages = []
    for uc, vc in COURT_CENTRES:
        fr = _Frame(*ah.to_xy(uc, vc), ah.ROTATION_RAD)
        # Pad follows the ground as one gently tilted plane (least-squares fit to the terrain, lifted by
        # the largest residual), so it sits flush instead of perching on a tall level terrace.
        samples = [(-PAD_HW + 2 * PAD_HW * i / 4, -PAD_HL + 2 * PAD_HL * j / 6) for i in range(5) for j in range(7)]
        zs = [terrain.sample(*fr.w(u, v)) for u, v in samples]
        plane = _fit_plane(samples, zs)
        lift = max(z - plane(u, v) for (u, v), z in zip(samples, zs)) + 0.2  # clear of terrain after ~9 cm quantisation

        def zf(u: float, v: float, dz: float = 0.0) -> float:
            return plane(u, v) + lift + dz

        corners = [(-PAD_HW, -PAD_HL), (PAD_HW, -PAD_HL), (PAD_HW, PAD_HL), (-PAD_HW, PAD_HL)]
        top = [bm.verts.new((*fr.w(u, v), zf(u, v))) for u, v in corners]
        add_quad_vc(bm, col, top[0], top[1], top[2], top[3], earth)
        bot = [bm.verts.new((*fr.w(u, v), zf(u, v) - lift - 0.6)) for u, v in corners]
        for i in range(4):
            j = (i + 1) % 4
            add_quad_vc(bm, col, bot[i], bot[j], top[j], top[i], skirt)

        hw, hl = COURT_HW, COURT_HL
        for u0, v0, u1, v1 in ((-hw, -hl, hw, -hl), (-hw, hl, hw, hl), (-hw, -hl, -hw, hl), (hw, -hl, hw, hl),
                               (-hw, 0.0, hw, 0.0), (-hw, -ATTACK_V, hw, -ATTACK_V), (-hw, ATTACK_V, hw, ATTACK_V)):
            _line(bm, col, fr, zf, u0, v0, u1, v1, line)

        # net on two posts just outside the side lines, across the court at the centre line
        pu = hw + POST_OUT
        for sgn in (-1.0, 1.0):
            z0 = zf(sgn * pu, 0.0)
            add_box_vc(bm, col, *fr.w(sgn * pu, 0.0), z0, z0 + NET_Z1 + 0.05, 0.05, 0.05, post, post, rot_rad=fr.rot)
        nv = [bm.verts.new((*fr.w(uu, 0.0), zf(uu, 0.0, zz))) for uu, zz in ((-pu, NET_Z0), (pu, NET_Z0), (pu, NET_Z1), (-pu, NET_Z1))]
        add_quad_vc(bm, col, nv[0], nv[1], nv[2], nv[3], net)
        add_quad_vc(bm, col, nv[3], nv[2], nv[1], nv[0], net)

        runs = _cage_runs(PAD_HW - CAGE_INSET, PAD_HL - CAGE_INSET)
        _cage_posts(bm, col, fr, zf, runs, srgb_hex_to_linear_rgba(C_CAGE))
        cages.append((fr, zf, runs))

        ring = [fr.w(u, v) for u, v in corners]
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        context["solid_colliders"].append(((min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0), [ring]))
        print(f"  Mess volleyball court at u {uc}: terrain spread {max(zs) - min(zs):.2f} m, lift {lift:.2f} m")

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_MessVolleyball")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_MessVolleyball"))
        obj = bpy.data.objects.new("GROUND_MessVolleyball", mesh)
        bpy.context.scene.collection.objects.link(obj)
    for fr, zf, runs in cages:
        _chainlink(fr, zf, runs)


def _fit_plane(pts: list[tuple[float, float]], zs: list[float]):
    """Least-squares plane z = a + b*u + c*v through the samples (court frame)."""
    n = len(pts)
    su = sum(u for u, _ in pts); sv = sum(v for _, v in pts); sz = sum(zs)
    suu = sum(u * u for u, _ in pts); svv = sum(v * v for _, v in pts); suv = sum(u * v for u, v in pts)
    suz = sum(u * z for (u, _), z in zip(pts, zs)); svz = sum(v * z for (_, v), z in zip(pts, zs))
    # samples are a symmetric grid around the centre, so su = sv = suv = 0 and the system decouples
    a = sz / n
    b = (suz - su * a) / suu if suu else 0.0
    c = (svz - sv * a) / svv if svv else 0.0
    return lambda u, v: a + b * u + c * v


def _line(bm: bmesh.types.BMesh, col: Any, fr: _Frame, zf, u0: float, v0: float, u1: float, v1: float, rgba: Any) -> None:
    """White line strip floating Z_LINES above the tilted pad."""
    du, dv = u1 - u0, v1 - v0
    ln = math.hypot(du, dv)
    nu, nv = -dv / ln * LINE_W / 2, du / ln * LINE_W / 2
    pts = [(u0 - nu, v0 - nv), (u1 - nu, v1 - nv), (u1 + nu, v1 + nv), (u0 + nu, v0 + nv)]
    v = [bm.verts.new((*fr.w(u, w), zf(u, w, Z_LINES - 0.02))) for u, w in pts]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)


def _cage_runs(hw: float, hl: float) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Fence runs (court frame) around the pad, leaving a gate gap in the middle of the south side."""
    g = GATE_W / 2.0
    return [((-hw, -hl), (-g, -hl)), ((g, -hl), (hw, -hl)), ((hw, -hl), (hw, hl)),
            ((hw, hl), (-hw, hl)), ((-hw, hl), (-hw, -hl))]


def _cage_posts(bm: bmesh.types.BMesh, col: Any, fr: _Frame, zf, runs, rgba: Any) -> None:
    """Posts every few metres plus a top rail and a low kick rail on each run, following the pad's tilt."""
    for (u0, v0), (u1, v1) in runs:
        n = max(1, round(math.hypot(u1 - u0, v1 - v0) / POST_STEP))
        for k in range(n + 1):
            f = k / n
            u, v = u0 + (u1 - u0) * f, v0 + (v1 - v0) * f
            z = zf(u, v)
            add_box_vc(bm, col, *fr.w(u, v), z, z + CAGE_H, 0.05, 0.05, rgba, rgba, rot_rad=fr.rot)
        a, b = fr.w(u0, v0), fr.w(u1, v1)
        za0, zb0 = zf(u0, v0), zf(u1, v1)
        for lo, hi in ((CAGE_H - 0.12, CAGE_H), (0.25, 0.35)):
            q = [bm.verts.new((a[0], a[1], za0 + lo)), bm.verts.new((b[0], b[1], zb0 + lo)),
                 bm.verts.new((b[0], b[1], zb0 + hi)), bm.verts.new((a[0], a[1], za0 + hi))]
            add_quad_vc(bm, col, q[0], q[1], q[2], q[3], rgba)
            add_quad_vc(bm, col, q[3], q[2], q[1], q[0], rgba)


def _chainlink(fr: _Frame, zf, runs) -> None:
    """See-through mesh panels, appended to the tennis cage's alpha-blended fence object (no new draw call)."""
    import bpy

    host = bpy.data.objects.get("GROUND_TennisFence")
    if host is None:
        return  # tennis cage absent: skip the mesh rather than add a draw call
    fbm = bmesh.new()
    fbm.from_mesh(host.data)
    faces = []
    for (u0, v0), (u1, v1) in runs:
        a, b = fr.w(u0, v0), fr.w(u1, v1)
        za, zb = zf(u0, v0), zf(u1, v1)
        faces.append(fbm.faces.new([fbm.verts.new((a[0], a[1], za + 0.35)), fbm.verts.new((b[0], b[1], zb + 0.35)),
                                    fbm.verts.new((b[0], b[1], zb + CAGE_H - 0.12)),
                                    fbm.verts.new((a[0], a[1], za + CAGE_H - 0.12))]))
    bmesh.ops.triangulate(fbm, faces=faces)
    fbm.to_mesh(host.data)
    host.data.update()
    fbm.free()
