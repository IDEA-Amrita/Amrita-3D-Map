"""Modular hero: east sector landscape (retention pond + coconut palm grove) between Kashyapa and Vyasa.

Positions are in the repo's Blender frame (x = East, y = North, metres) and were measured from Google Earth
screenshots georeferenced against OSM building centres (hangar, Lab 2, south lab, Yagnavalkya, KB Mess, Vyasa
all agree with the screenshots to ~5 m):

  * Retention pond: concrete-edged rectangular basin, ~48 x 20 m, centre (587, -57), just north of Vyasa.
  * Palm grove: four rough rows of coconut palms filling the strip between the Kashyapa Bhavan south wall and
    Vyasa, E 462-556, N -78..-42 (the pond sits to its east).

The pond is drawn on a solid concrete pad (no holes in terrain), with a raised rim and a dark-green water
surface, merged into the existing `STATIC_HeroAccents` mesh so it adds no draw call. The palms are a
`tree_zones` entry, i.e. instanced trees, so they add no triangles.
"""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh

from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba
from water_colours import WATER_HEX

POND_CENTER = (587.0, -57.0)
POND_W, POND_L = 48.0, 20.0  # E-W x N-S, outer edge of the concrete rim
POND_ROT_DEG = 4.0
RIM_W = 1.1
RIM_H = 0.55
APRON = 1.8
C_RIM = "#B9B6AE"
C_APRON = "#A9A69E"
C_WATER = WATER_HEX["pond"]

PALM_X = (464.0, 554.0)
PALM_ROWS_N = (-47.0, -55.0, -63.0, -71.0)
PALM_STEP = 5.6
PALM_RING = [(460.0, -42.0), (556.0, -42.0), (556.0, -78.0), (460.0, -78.0)]


def _rot(cx: float, cy: float, u: float, v: float, a: float) -> tuple[float, float]:
    return (cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a))


def _pond(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    cx, cy = POND_CENTER
    a = math.radians(POND_ROT_DEG)
    hw, hl = POND_W / 2.0, POND_L / 2.0
    aw, al = hw + APRON, hl + APRON

    samples = [
        terrain.sample(*_rot(cx, cy, -aw + 2 * aw * i / 8, -al + 2 * al * j / 4, a))
        for i in range(9) for j in range(5)
    ]
    z_apron = max(samples) + 0.08
    z_floor = z_apron + 0.05  # water plane sits just above the apron pad so it never z-fights it
    z_rim = z_apron + RIM_H
    z_base = min(samples) - 1.5

    host = bpy.data.objects.get("STATIC_HeroAccents")
    bm = bmesh.new()
    if host is not None:
        bm.from_mesh(host.data)
        col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    else:
        col = bm.loops.layers.color.new("Color")

    rim, apron, water = (srgb_hex_to_linear_rgba(c) for c in (C_RIM, C_APRON, C_WATER))
    # solid pad: walls down below the lowest terrain, top at apron height
    add_box_vc(bm, col, cx, cy, z_base, z_apron, aw, al, apron, apron, rot_rad=a)
    # water plane (slightly inset so the rim's inner face is visible)
    iw, il = hw - RIM_W, hl - RIM_W
    pts = [bm.verts.new((*_rot(cx, cy, u, v, a), z_floor)) for u, v in ((-iw, -il), (iw, -il), (iw, il), (-iw, il))]
    add_quad_vc(bm, col, pts[0], pts[1], pts[2], pts[3], water)
    # four rim walls
    for (u, v, w, h) in (
        (0.0, -(hl - RIM_W / 2), hw, RIM_W / 2),
        (0.0, (hl - RIM_W / 2), hw, RIM_W / 2),
        (-(hw - RIM_W / 2), 0.0, RIM_W / 2, hl - RIM_W),
        ((hw - RIM_W / 2), 0.0, RIM_W / 2, hl - RIM_W),
    ):
        x, y = _rot(cx, cy, u, v, a)
        add_box_vc(bm, col, x, y, z_apron, z_rim, w, h, rim, rim, rot_rad=a)

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_EastPond")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context["mat_hero_accents"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_EastPond", mesh))

    ring = [_rot(cx, cy, u, v, a) for u, v in ((-aw, -al), (aw, -al), (aw, al), (-aw, al))]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0), [ring]))
    print(f"  East pond: terrain spread {max(samples) - min(samples):.2f} m, rim top z={z_rim:.2f}")


def _palms(context: dict[str, Any]) -> None:
    rng = random.Random(4207)
    trees = []
    for ri, n in enumerate(PALM_ROWS_N):
        x = PALM_X[0] + (2.8 if ri % 2 else 0.0)
        while x < PALM_X[1]:
            jx, jy = rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9)
            if rng.random() > 0.08:  # a few gaps, as in the aerial view
                trees.append((x + jx, n + jy, 0, rng.uniform(1.15, 1.55), rng.randrange(0, 4)))
            x += PALM_STEP * rng.uniform(0.9, 1.1)
    context.setdefault("tree_zones", []).append({"ring": PALM_RING, "trees": trees, "clear_lines": []})
    print(f"  East palm grove: {len(trees)} palms")


def build_hero(context: dict[str, Any]) -> None:
    _pond(context)
    _palms(context)
