"""Planting around AB-3 and the swimming pool, and the paved ground east of the pool.

Runs after every other module (the loader sorts by name), so trees can be kept off whatever was actually built:
a ray is dropped onto the scene at each candidate spot and anything but open ground rejects it. The areas come
from `overrides.json` -> "pool_greening" (traced from the owner's marked-up map view).

Infill trees go into `context["infill_tree_spots"]`, which build_scene appends after all other planting with no
shared random stream, so trees elsewhere on campus do not move.
"""

from __future__ import annotations

import json
import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from hero_models.geom_helpers import srgb_hex_to_linear_rgba
from hero_models.road_mask import RoadMask
from heroes.nw_precinct import _drape_polygon
from terrain_utils import point_in_ring_2d

PAVING_HEX = "#BDB8AE"
PAVING_LIFT_M = 0.11
ROAD_GAP_M = 3.5  # trunk to asphalt, so crowns do not hang over the road
OBJECT_GAP_M = 3.0  # trunk to buildings, walls, courts, paving
PATH_GAP_M = 4.0  # trunk to a walking-route edge, so route lines stay readable
PAVING_GAP_M = 2.0
# ground meshes that are open earth inside the planting areas; their few paved parts lie beside roads or walls
PLANTABLE = ("TERRAIN_", "GROUND_NWPrecinct")


def _segment_dist(x: float, y: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def _near_ring(x: float, y: float, ring: list[tuple[float, float]], margin: float) -> bool:
    if point_in_ring_2d(x, y, ring):
        return True
    return any(_segment_dist(x, y, *a, *b) < margin for a, b in zip(ring, ring[1:] + ring[:1]))


def _built_surfaces(bounds: tuple[float, float, float, float]) -> BVHTree:
    """One BVH of everything standing on or laid over the ground inside `bounds`."""
    x0, y0, x1, y1 = bounds
    verts: list[Vector] = []
    polys: list[list[int]] = []
    for obj in bpy.context.scene.collection.all_objects:
        if obj.type != "MESH" or obj.name.startswith(PLANTABLE):
            continue
        world = obj.matrix_world
        co = [world @ v.co for v in obj.data.vertices]
        for poly in obj.data.polygons:
            pts = [co[i] for i in poly.vertices]
            if (max(p.x for p in pts) < x0 or min(p.x for p in pts) > x1
                    or max(p.y for p in pts) < y0 or min(p.y for p in pts) > y1):
                continue
            base = len(verts)
            verts.extend(pts)
            polys.append(list(range(base, len(verts))))
    return BVHTree.FromPolygons(verts, polys)


def _walk_edges(context: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    path = context["config"].TREES_JSON_PATH.with_name("walk_graph.json")
    if not path.exists():
        return []
    graph = json.loads(path.read_text(encoding="utf-8"))
    nodes = graph["nodes"]  # glTF [x, y up, z south]
    return [(nodes[e[0]][0], -nodes[e[0]][2], nodes[e[1]][0], -nodes[e[1]][2]) for e in graph["edges"]]


def _pave(context: dict[str, Any], ring: list[tuple[float, float]]) -> None:
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    _drape_polygon(bm, col, context["terrain"], ring, PAVING_LIFT_M, srgb_hex_to_linear_rgba(PAVING_HEX))
    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_PoolPaving")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))

    # no trees on the paving: cover it with 2 m strips for the final tree filter
    ys = [p[1] for p in ring]
    y = min(ys)
    while y < max(ys):
        mid = y + 1.0
        xs = sorted(
            ax + (bx - ax) * (mid - ay) / (by - ay)
            for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1])
            if (ay > mid) != (by > mid)
        )
        for x0, x1 in zip(xs[::2], xs[1::2]):
            context["tree_clear_rects"].append((x0 - 1.0, y, x1 + 1.0, y + 2.0))
        y += 2.0


def build_hero(context: dict[str, Any]) -> None:
    cfg = context["overrides"].get("pool_greening")
    if not cfg:
        return
    paving = [(float(x), float(y)) for x, y in cfg["pavement_ring"]]
    areas = [[(float(x), float(y)) for x, y in ring] for ring in cfg["planting_rings"]]
    step = float(cfg["tree_spacing_m"])

    xs = [p[0] for ring in areas for p in ring]
    ys = [p[1] for ring in areas for p in ring]
    built = _built_surfaces((min(xs) - 6.0, min(ys) - 6.0, max(xs) + 6.0, max(ys) + 6.0))
    asphalt = RoadMask(context["config"])
    edges = _walk_edges(context)
    offsets = [(0.0, 0.0)] + [
        (OBJECT_GAP_M * math.cos(k * math.pi / 4), OBJECT_GAP_M * math.sin(k * math.pi / 4)) for k in range(8)
    ]

    def open_ground(x: float, y: float) -> bool:
        if _near_ring(x, y, paving, PAVING_GAP_M) or asphalt.near(x, y, ROAD_GAP_M):
            return False
        if any(_segment_dist(x, y, *edge) < PATH_GAP_M for edge in edges):
            return False
        return all(
            built.ray_cast(Vector((x + dx, y + dy, 500.0)), Vector((0.0, 0.0, -1.0)))[0] is None
            for dx, dy in offsets
        )

    rng = random.Random(1225)
    spots: list[tuple[float, float, int, float, int]] = context.setdefault("infill_tree_spots", [])
    before = len(spots)
    row_h = step * math.sqrt(3.0) / 2.0
    for ring in areas:
        rx = [p[0] for p in ring]
        ry = [p[1] for p in ring]
        row, y = 0, min(ry)
        while y <= max(ry):
            x = min(rx) + (step / 2.0 if row % 2 else 0.0)
            while x <= max(rx):
                px = x + rng.uniform(-0.3, 0.3) * step
                py = y + rng.uniform(-0.3, 0.3) * step
                palm = rng.random() < 0.18
                scale = round(rng.uniform(0.82, 1.12), 2)
                shade = rng.randrange(4)
                if point_in_ring_2d(px, py, ring) and open_ground(px, py):
                    spots.append((px, py, 0 if palm else 1, scale, shade))
                x += step
            y += row_h
            row += 1

    _pave(context, paving)
    print(f"  Pool area: paving east of the pool + {len(spots) - before} infill tree spots")
