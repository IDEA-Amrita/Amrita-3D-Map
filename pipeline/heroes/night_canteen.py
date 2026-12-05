"""Modular hero: the night canteen between Agasthya and Gauthama Bhavanams.

A single-storey kiosk by the road at the south ends of the two hostels, located from its green roof in
Esri imagery (a ~9 x 7 m teal patch in the tree gap) and styled from the owner's ground photo:
salmon-pink walls under a white band, grilled serving windows and a door facing the road, a green
corrugated-metal hip roof with deep overhangs on slim pink posts, and a brick-paved plaza from the
kerb with round concrete tables ringed by curved red bench seats, plus a green umbrella. The plaza
stops ~3 m short of Gauthama's south wall (a grass strip), and a paved walkway leads from it north
through the gap beside Agasthya, then west along Agasthya's north side to the Agastya/Gautama Mess.
At that corner a second branch turns east and north along Gauthama's west side, past the volleyball
courts, then east along Gauthama's north side to the main road.

Positions use Agasthya Bhavanam's local frame (u east along its south face, v north), since the
canteen sits ~15-25 m east of that building's south-east corner. Everything is merged into the existing
`STATIC_HeroAccents` mesh, so no draw call is added; the plaza is a solid collider so no trees grow on it.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models import agasthya_hero as ah
from hero_models.geom_helpers import add_box_vc, add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

from .yagnavalkya_courts import _Frame, _make_vcol_material, _shade, _skirt

KIOSK = (84.5, 92.5, 0.0, 4.5)  # walls (u0, u1, v0, v1)
ROOF = (83.3, 93.7, -1.2, 5.7)  # green roof eave line incl. overhang
PLAZA_U = (77.0, 118.0)
PLAZA_V_TOP = 7.0  # ~3 m of grass before Gauthama's south wall (v ~ 10)
# Walkway to the Mess (rectangles in Agasthya's frame, 3 m wide, draped on the ground). Agasthya's east
# face is at u 74 and Gauthama's west face at u ~96; Agasthya's north face is at v 45.5, the Mess's south
# face at v 55 (u 18.6-48.5).
PATH_RECTS = (
    (78.5, 81.5, PLAZA_V_TOP, 49.0),  # north through the Agasthya-Gauthama gap
    (78.5, 81.5, 49.0, 52.0),  # corner
    (45.5, 78.5, 49.0, 52.0),  # west along Agasthya's north side
    (42.5, 45.5, 49.0, 52.0),  # corner
    (42.5, 45.5, 52.0, 55.3),  # into the Mess
    # branch east at the same corner: along Gauthama's west side (past the volleyball courts), then east
    # along Gauthama's north side (north face at v ~101.4) to the main road's kerb at u ~190
    (81.5, 91.5, 49.0, 52.0),  # east to Gauthama's side
    (91.5, 94.5, 49.0, 103.0),  # north between the volleyball courts and Gauthama's west face (u ~95-97)
    (91.5, 94.5, 103.0, 106.0),  # corner
    (94.5, 190.0, 103.0, 106.0),  # east along Gauthama's north side to the main road
)
PATH_STEP = 8.0  # coarse enough to save GLB bytes, fine enough to follow the slope
PATH_LIFT = 0.25  # clear of the terrain mesh after the GLB's ~9 cm height quantisation
WALL_H, BAND_H, EAVE_H, ROOF_RISE = 2.2, 0.7, 2.75, 1.3
C_PAVERS = "#B9A39B"  # pink/grey interlocking brick pavers, one tone (a single plane cannot z-fight)
C_KERB = "#8E8A84"
C_PINK = "#E3A08E"
C_WHITE = "#ECE8E0"
C_ROOF = "#2E8B6E"  # green corrugated sheet
C_OPENING = "#2A2C30"
C_CONCRETE = "#C9C4BA"
C_SEAT = "#A2343A"  # red bench seats
C_UMBRELLA = "#2C9A7E"
TABLES = ((79.5, -5.0), (80.0, -0.5), (103.5, -5.5), (104.0, -0.5),  # six tables (GLB size budget)
          (109.0, 2.5), (113.5, -0.5))
UMBRELLA = (82.2, -3.2)


def _road_v(u: float) -> float:
    """North kerb of the road in Agasthya's frame (sampled from roads_merged.json)."""
    return -13.0 + (u - 80.0) * 0.14


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    fr = _Frame(*ah.to_xy(0.0, 0.0), ah.ROTATION_RAD)

    host = bpy.data.objects.get("STATIC_HeroAccents")
    bm = bmesh.new()
    if host is not None:
        bm.from_mesh(host.data)
        col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    else:
        col = bm.loops.layers.color.new("Color")

    u0, u1 = PLAZA_U
    us = [u0 + (u1 - u0) * i / 8 for i in range(9)]
    edge = [(u, _road_v(u) + 0.5) for u in us]
    zs = [terrain.sample(*fr.w(u, v)) for u, v in edge] + [terrain.sample(*fr.w(u, PLAZA_V_TOP)) for u in us]
    z = max(zs) + 0.08
    rgb = lambda h: srgb_hex_to_linear_rgba(h)  # noqa: E731

    # plaza: strips from the kerb to the back edge, all in one plane
    pav = rgb(C_PAVERS)
    for (ua, va), (ub, vb) in zip(edge, edge[1:]):
        _quad(bm, col, fr, [(ua, va, z), (ub, vb, z), (ub, PLAZA_V_TOP, z), (ua, PLAZA_V_TOP, z)], pav)
    ring = [fr.w(u, v) for u, v in edge] + [fr.w(u1, PLAZA_V_TOP), fr.w(u0, PLAZA_V_TOP)]
    _skirt(bm, col, ring, z, min(zs) - 0.6, rgb(C_KERB))

    for rect in PATH_RECTS:
        _path_rect(bm, col, fr, rect, terrain, pav, rgb(C_KERB), context)
    _kiosk(bm, col, fr, z)
    for u, v in TABLES:
        _table(bm, col, fr, u, v, z)
    _umbrella(bm, col, fr, *UMBRELLA, z)

    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0), [ring]))
    print(f"  Night canteen: plaza terrain spread {max(zs) - min(zs):.2f} m")

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_NightCanteen")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_NightCanteen"))
        obj = bpy.data.objects.new("GROUND_NightCanteen", mesh)
        bpy.context.scene.collection.objects.link(obj)


def _path_rect(bm: bmesh.types.BMesh, col: Any, fr: _Frame, rect: tuple[float, float, float, float],
               terrain: Any, rgba: Any, edge_rgba: Any, context: dict[str, Any]) -> None:
    """Walkway piece draped on the terrain (lifted a little), with low side skirts; also a tree collider."""
    u0, u1, v0, v1 = rect
    nu = max(1, round((u1 - u0) / PATH_STEP))
    nv = max(1, round((v1 - v0) / PATH_STEP))
    us = [u0 + (u1 - u0) * i / nu for i in range(nu + 1)]
    vs = [v0 + (v1 - v0) * j / nv for j in range(nv + 1)]
    zg = [[terrain.sample(*fr.w(u, v)) + PATH_LIFT for u in us] for v in vs]
    for j in range(nv):
        for i in range(nu):
            _quad(bm, col, fr, [(us[i], vs[j], zg[j][i]), (us[i + 1], vs[j], zg[j][i + 1]),
                                (us[i + 1], vs[j + 1], zg[j + 1][i + 1]), (us[i], vs[j + 1], zg[j + 1][i])], rgba)
    # skirts along the four edges, facing outward
    border = ([(us[i], v0, zg[0][i]) for i in range(nu + 1)],  # south, west -> east
              [(u1, vs[j], zg[j][nu]) for j in range(nv + 1)],  # east, south -> north
              [(us[i], v1, zg[nv][i]) for i in range(nu, -1, -1)],  # north, east -> west
              [(u0, vs[j], zg[j][0]) for j in range(nv, -1, -1)])  # west, north -> south
    for run in border:
        for a, b in zip(run, run[1:]):
            _quad(bm, col, fr, [(a[0], a[1], a[2] - 0.6), (b[0], b[1], b[2] - 0.6), b, a], edge_rgba)
    ring = [fr.w(u0, v0), fr.w(u1, v0), fr.w(u1, v1), fr.w(u0, v1)]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs) - 0.5, min(ys) - 0.5, max(xs) + 0.5, max(ys) + 0.5), [ring]))


def _quad(bm: bmesh.types.BMesh, col: Any, fr: _Frame, pts: list[tuple[float, float, float]], rgba: Any) -> None:
    v = [bm.verts.new((*fr.w(u, w), zz)) for u, w, zz in pts]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)


def _box(bm: bmesh.types.BMesh, col: Any, fr: _Frame, rect: tuple[float, float, float, float],
         z0: float, z1: float, rgba: Any, top: Any | None = None) -> None:
    u0, u1, v0, v1 = rect
    add_box_vc(bm, col, *fr.w((u0 + u1) / 2, (v0 + v1) / 2), z0, z1, (u1 - u0) / 2, (v1 - v0) / 2,
               rgba, top or rgba, rot_rad=fr.rot)


def _kiosk(bm: bmesh.types.BMesh, col: Any, fr: _Frame, z: float) -> None:
    """Pink kiosk with a white top band, road-facing openings, pink posts and a green hip roof."""
    pink, white = srgb_hex_to_linear_rgba(C_PINK), srgb_hex_to_linear_rgba(C_WHITE)
    ku0, ku1, kv0, kv1 = KIOSK
    ru0, ru1, rv0, rv1 = ROOF
    _box(bm, col, fr, (ru0 + 0.2, ru1 - 0.2, rv0 + 0.2, rv1 - 0.2), z, z + 0.3, _shade(pink, 0.8))  # verandah floor
    zf = z + 0.3
    _box(bm, col, fr, KIOSK, zf, zf + WALL_H, pink)
    _box(bm, col, fr, KIOSK, zf + WALL_H, zf + WALL_H + BAND_H, white)
    dark = srgb_hex_to_linear_rgba(C_OPENING)
    for a, b, za, zb in ((ku0 + 0.7, ku0 + 4.1, 0.9, 2.0), (ku0 + 4.7, ku0 + 6.1, 0.0, 2.05),
                         (ku0 + 6.6, ku0 + 7.5, 0.9, 1.9)):
        _quad(bm, col, fr, [(a, kv0 - 0.03, zf + za), (b, kv0 - 0.03, zf + za), (b, kv0 - 0.03, zf + zb),
                            (a, kv0 - 0.03, zf + zb)], dark)  # serving window, door, small window
    ze = z + EAVE_H
    for u in (ru0 + 0.3, (ru0 + ru1) / 2, ru1 - 0.3):
        for v in (rv0 + 0.3, rv1 - 0.3):
            _box(bm, col, fr, (u - 0.07, u + 0.07, v - 0.07, v + 0.07), zf, ze, pink)
    # hip roof: ridge along u, four slopes, darker underside
    green = srgb_hex_to_linear_rgba(C_ROOF)
    h = (rv1 - rv0) / 2
    vm, zr = (rv0 + rv1) / 2, ze + ROOF_RISE
    c = {"sw": (ru0, rv0, ze), "se": (ru1, rv0, ze), "ne": (ru1, rv1, ze), "nw": (ru0, rv1, ze),
         "rw": (ru0 + h, vm, zr), "re": (ru1 - h, vm, zr)}
    faces = [("sw", "se", "re", "rw"), ("ne", "nw", "rw", "re")]
    tris = [("se", "ne", "re"), ("nw", "sw", "rw")]
    under = _shade(green, 0.55)
    for f in faces:
        _quad(bm, col, fr, [c[k] for k in f], green)
        _quad(bm, col, fr, [c[k] for k in f[::-1]], under)
    for t in tris:
        vs = [bm.verts.new((*fr.w(c[k][0], c[k][1]), c[k][2])) for k in t]
        add_tri_vc(bm, col, (vs[0], vs[1], vs[2]), green)
        add_tri_vc(bm, col, (vs[0], vs[2], vs[1]), under)


def _table(bm: bmesh.types.BMesh, col: Any, fr: _Frame, u: float, v: float, z: float) -> None:
    """Round concrete table on a pedestal, ringed by four curved red bench seats."""
    concrete, seat = srgb_hex_to_linear_rgba(C_CONCRETE), srgb_hex_to_linear_rgba(C_SEAT)
    _box(bm, col, fr, (u - 0.18, u + 0.18, v - 0.18, v + 0.18), z, z + 0.72, concrete)
    ztop = z + 0.75
    centre = bm.verts.new((*fr.w(u, v), ztop))
    rim = [bm.verts.new((*fr.w(u + 0.75 * math.cos(a), v + 0.75 * math.sin(a)), ztop))
           for a in (k * math.pi / 4 for k in range(8))]
    for k in range(8):
        add_tri_vc(bm, col, (centre, rim[k], rim[(k + 1) % 8]), concrete)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        x, y = fr.w(u + 1.3 * math.cos(a), v + 1.3 * math.sin(a))
        add_box_vc(bm, col, x, y, z, z + 0.48, 0.18, 0.42, seat, seat, rot_rad=fr.rot + a)  # solid seat block


def _umbrella(bm: bmesh.types.BMesh, col: Any, fr: _Frame, u: float, v: float, z: float) -> None:
    """Green patio umbrella: pole and an eight-sided canopy."""
    pole = srgb_hex_to_linear_rgba("#D8D8D2")
    canopy = srgb_hex_to_linear_rgba(C_UMBRELLA)
    _box(bm, col, fr, (u - 0.04, u + 0.04, v - 0.04, v + 0.04), z, z + 2.4, pole)
    apex = bm.verts.new((*fr.w(u, v), z + 2.55))
    rim = [bm.verts.new((*fr.w(u + 1.4 * math.cos(a), v + 1.4 * math.sin(a)), z + 2.05))
           for a in (k * math.pi / 4 for k in range(8))]
    for k in range(8):
        add_tri_vc(bm, col, (apex, rim[k], rim[(k + 1) % 8]), canopy)
        add_tri_vc(bm, col, (apex, rim[(k + 1) % 8], rim[k]), _shade(canopy, 0.6))
