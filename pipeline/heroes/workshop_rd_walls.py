"""Modular hero: the compound wall, fence and glass security booth along Fabrication Workshop Rd.

Reference: Google Street View along Fabrication Workshop Rd (Aug 2026) - the west workshops zone is
closed off from the road by a grey concrete-block compound wall (~1.8 m, coping on top, weathered
stone footing) on the north side of the road, east of the AARTC entrance; west of the entrance, at
the bend where the road turns north, the boundary is a chain-link fence on a low rubble-stone base,
with a small glazed security booth (white base, glass all round, brown roof) just inside it.

Positions are in world metres (x east, y north), along OSM `way/380829424` (Fabrication Workshop Rd).
The wall leaves gaps for the AARTC entrance (`west_zone_hero._automotive_entrance`) and for the zone's
automotive service road (`west_zone_grounds.json` -> tracks). The chain-link panels append into the
tennis courts' alpha-blended `GROUND_TennisFence` mesh (this module is named to load after
`tennis_courts`); everything else merges into `STATIC_HeroAccents`.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba

from .yagnavalkya_courts import _make_vcol_material

# Fabrication Workshop Rd centreline (world x, y), west bend -> east, from OSM way/380829424
ROAD = [(-584.0, 94.2), (-575.2, 85.4), (-555.8, 83.0), (-533.6, 85.9), (-506.0, 89.5), (-482.0, 94.2),
        (-468.5, 92.4), (-354.1, 123.5)]
OFFSET = 4.0  # boundary line this far north of the centreline (asphalt half-width ~2.4 m)
WALL_X = (-508.5, -356.0)  # concrete-block wall, west -> east, east of the AARTC entrance walls
WALL_GAPS = ((-498.5, -489.5), (-409.0, -400.0))  # automotive service road; driveway seen in Street View
FENCE_X = (-581.0, -537.0)  # chain-link fence on a stone base, from the bend to the AARTC entrance
WALL_H = 1.8
WALL_T = 0.24
BASE_H = 0.55  # fence's rubble-stone base
FENCE_H = 2.1
POST_STEP = 3.0
BOOTH = (-576.0, 98.0, 1.3, 1.2)  # centre x, y, half-sizes: just inside the fence at the bend

C_BLOCK = "#A6A39B"
C_COPING = "#B9B6AE"
C_FOOTING = "#8A7662"
C_STONE = "#7C776D"
C_POST = "#3F4A45"
C_BOOTH_BASE = "#E9E6DE"
C_GLASS = "#9DB2BC"
C_FRAME = "#5B5F63"
C_ROOF = "#6B4A3A"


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
    rgb = srgb_hex_to_linear_rgba

    def ground(x: float, y: float) -> float:
        return terrain.sample(x, y)

    # --- concrete-block compound wall, in short runs that follow the ground --------------------------
    for x0, x1 in _split(WALL_X, WALL_GAPS):
        for (ax, ay), (bx, by) in _runs(x0, x1, 6.0):
            za, zb = ground(ax, ay), ground(bx, by)
            zlo = min(za, zb) - 0.5
            ztop = max(za, zb) + WALL_H
            mx, my, hl, rot = (ax + bx) / 2, (ay + by) / 2, math.hypot(bx - ax, by - ay) / 2, math.atan2(by - ay, bx - ax)
            add_box_vc(bm, col, mx, my, zlo, max(za, zb) + 0.35, hl, WALL_T / 2 + 0.06, rgb(C_FOOTING), rgb(C_FOOTING), rot_rad=rot)
            add_box_vc(bm, col, mx, my, max(za, zb) + 0.35, ztop - 0.1, hl, WALL_T / 2, rgb(C_BLOCK), rgb(C_BLOCK), rot_rad=rot)
            add_box_vc(bm, col, mx, my, ztop - 0.1, ztop, hl + 0.02, WALL_T / 2 + 0.05, rgb(C_COPING), rgb(C_COPING), rot_rad=rot)

    # --- chain-link fence on a rubble-stone base -------------------------------------------------------
    fence_runs = list(_runs(*FENCE_X, POST_STEP))
    mesh_quads = []
    for (ax, ay), (bx, by) in fence_runs:
        za, zb = ground(ax, ay), ground(bx, by)
        zbase = max(za, zb) + BASE_H
        mx, my, hl, rot = (ax + bx) / 2, (ay + by) / 2, math.hypot(bx - ax, by - ay) / 2, math.atan2(by - ay, bx - ax)
        add_box_vc(bm, col, mx, my, min(za, zb) - 0.4, zbase, hl, 0.22, rgb(C_STONE), rgb(C_STONE), rot_rad=rot)
        add_box_vc(bm, col, ax, ay, zbase, zbase + FENCE_H, 0.04, 0.04, rgb(C_POST), rgb(C_POST), rot_rad=rot)
        mesh_quads.append(((ax, ay), (bx, by), zbase))
    (lx, ly), _ = fence_runs[-1][1], None
    zl = ground(lx, ly) + BASE_H
    add_box_vc(bm, col, lx, ly, zl, zl + FENCE_H, 0.04, 0.04, rgb(C_POST), rgb(C_POST))

    # --- glazed security booth just inside the fence ---------------------------------------------------
    bx, by, hx, hy = BOOTH
    rot = math.atan2(ROAD[1][1] - ROAD[0][1], ROAD[1][0] - ROAD[0][0])
    zs = [ground(bx + sx * hx, by + sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
    zf = max(zs) + 0.1
    add_box_vc(bm, col, bx, by, min(zs) - 0.3, zf + 1.0, hx, hy, rgb(C_BOOTH_BASE), rgb(C_BOOTH_BASE), rot_rad=rot)
    add_box_vc(bm, col, bx, by, zf + 1.0, zf + 2.4, hx - 0.03, hy - 0.03, rgb(C_GLASS), rgb(C_GLASS), rot_rad=rot)
    for sx in (-1, 1):  # corner mullions
        for sy in (-1, 1):
            cxm = bx + (sx * (hx - 0.05)) * math.cos(rot) - (sy * (hy - 0.05)) * math.sin(rot)
            cym = by + (sx * (hx - 0.05)) * math.sin(rot) + (sy * (hy - 0.05)) * math.cos(rot)
            add_box_vc(bm, col, cxm, cym, zf + 1.0, zf + 2.4, 0.05, 0.05, rgb(C_FRAME), rgb(C_FRAME), rot_rad=rot)
    add_box_vc(bm, col, bx, by, zf + 2.4, zf + 2.55, hx + 0.35, hy + 0.35, rgb(C_ROOF), rgb(C_ROOF), rot_rad=rot)

    ring = [(bx - hx - 0.8, by - hy - 0.8), (bx + hx + 0.8, by - hy - 0.8), (bx + hx + 0.8, by + hy + 0.8), (bx - hx - 0.8, by + hy + 0.8)]
    context["solid_colliders"].append(((ring[0][0], ring[0][1], ring[2][0], ring[2][1]), [ring]))
    print(f"  Fabrication Workshop Rd: wall {WALL_X}, fence {FENCE_X}, booth at ({bx}, {by})")

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_WorkshopRdWalls")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_WorkshopRdWalls"))
        obj = bpy.data.objects.new("GROUND_WorkshopRdWalls", mesh)
        bpy.context.scene.collection.objects.link(obj)

    _chainlink(mesh_quads)


def _offset_point(x: float) -> tuple[float, float]:
    """Point on the boundary line (OFFSET north of the road centreline) at world x."""
    for (ax, ay), (bx, by) in zip(ROAD, ROAD[1:]):
        lo, hi = min(ax, bx), max(ax, bx)
        if lo <= x <= hi and bx != ax:
            t = (x - ax) / (bx - ax)
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            dx, dy = bx - ax, by - ay
            n = math.hypot(dx, dy)
            nx, ny = -dy / n, dx / n
            if ny < 0:
                nx, ny = -nx, -ny
            return px + nx * OFFSET, py + ny * OFFSET
    raise ValueError(f"x={x} is outside the mapped stretch of Fabrication Workshop Rd")


def _runs(x0: float, x1: float, step: float):
    """Consecutive boundary-line points between world x0 and x1, about `step` metres apart."""
    n = max(1, round(abs(x1 - x0) / step))
    pts = [_offset_point(x0 + (x1 - x0) * i / n) for i in range(n + 1)]
    return list(zip(pts, pts[1:]))


def _split(span: tuple[float, float], gaps) -> list[tuple[float, float]]:
    out, start = [], span[0]
    for g0, g1 in gaps:
        out.append((start, g0))
        start = g1
    out.append((start, span[1]))
    return [(a, b) for a, b in out if b - a > 1.0]


def _chainlink(quads) -> None:
    """See-through mesh panels, appended to the tennis cage's alpha-blended fence object (no new draw call)."""
    import bpy

    host = bpy.data.objects.get("GROUND_TennisFence")
    if host is None:
        return
    fbm = bmesh.new()
    fbm.from_mesh(host.data)
    faces = []
    for (ax, ay), (bx, by), zb in quads:
        faces.append(fbm.faces.new([fbm.verts.new((ax, ay, zb)), fbm.verts.new((bx, by, zb)),
                                    fbm.verts.new((bx, by, zb + FENCE_H - 0.05)), fbm.verts.new((ax, ay, zb + FENCE_H - 0.05))]))
    bmesh.ops.triangulate(fbm, faces=faces)
    fbm.to_mesh(host.data)
    host.data.update()
    fbm.free()
