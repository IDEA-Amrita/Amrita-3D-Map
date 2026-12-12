"""Last-pass tidy-up, run after every other hero module (the loader sorts by name).

1. Planting that was laid out on an exact lattice (rows and columns) is loosened: each such tree moves a few
   metres, some drop out to leave clearings and sizes vary. Designed gardens, avenues and courtyards, which
   are not lattices, are left alone.
2. Flat ground pieces (roads, paths, yards) that the terrain pokes through are raised just above it, and
   paving that lies level with a road (which flickers) is tucked just below the road surface. Heights only:
   nothing is deleted, so layered designs such as lawn islands stay as they are.

Both passes only post-process what other modules produced, so those files do not need editing.
"""

from __future__ import annotations

import json
import math
import random
from typing import Any

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# (x0, y0, x1, y1) of lattice planting that was already jittered slightly, so it cannot be detected by rows
JITTERED_GRIDS: tuple[tuple[float, float, float, float], ...] = ((95.0, -185.0, 149.0, -121.0),)
ROW_TOLERANCE_M = 0.06
ROW_MIN_TREES = 4
ROW_MAX_GAP_M = 16.0
SHIFT_M = 3.1
DROP_SHARE = 0.16
MIN_TREE_GAP_M = 3.2
ROAD_MARGIN_M = 1.6
BUILDING_MARGIN_M = 2.6
AREA_MARGIN_M = 1.0  # canopy room around paths, kiosks and other registered "no trees" areas

GROUND_SKIP = ("TERRAIN_", "BLDG_", "STATIC_Win", "STATIC_Build", "RAILWAY", "BRIDGE_")
GROUND_BAND_M = 1.0  # only surfaces lying this close to the terrain
CLEARANCE_M = 0.035
MAX_LIFT_M = 0.55  # anything buried deeper than this is meant to be
ROAD_FIGHT_M = 0.028
ROAD_TUCK_M = 0.06


def _inside(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    odd = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            odd = not odd
    return odd


class _Asphalt:
    """Point tests against the merged road polygons."""

    def __init__(self, config: Any) -> None:
        data = json.loads(config.ROADS_MERGED_PATH.read_text(encoding="utf-8"))
        self.polys = []
        for rings in data.get("asphaltPolygons", []):
            outer = [(float(p[0]), float(p[1])) for p in rings[0]]
            holes = [[(float(p[0]), float(p[1])) for p in r] for r in rings[1:]]
            self.polys.append((outer, holes))
        self.edges: dict[tuple[int, int], list[tuple[float, float, float, float]]] = {}
        for outer, holes in self.polys:
            for ring in (outer, *holes):
                for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                    for cx in range(int(min(ax, bx) // 20), int(max(ax, bx) // 20) + 1):
                        for cy in range(int(min(ay, by) // 20), int(max(ay, by) // 20) + 1):
                            self.edges.setdefault((cx, cy), []).append((ax, ay, bx, by))

    def contains(self, x: float, y: float) -> bool:
        return any(_inside(x, y, outer) and not any(_inside(x, y, h) for h in holes) for outer, holes in self.polys)

    def near(self, x: float, y: float, margin: float) -> bool:
        if self.contains(x, y):
            return True
        cx, cy = int(x // 20), int(y // 20)
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for ax, ay, bx, by in self.edges.get((i, j), ()):
                    dx, dy = bx - ax, by - ay
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0)))
                    if math.hypot(x - ax - t * dx, y - ay - t * dy) < margin:
                        return True
        return False


def _lattice_members(spots: list[tuple[Any, ...]]) -> set[int]:
    """Indices of trees that sit in evenly spaced, perfectly straight east-west rows."""
    rows: dict[int, list[tuple[float, int]]] = {}
    for i, spot in enumerate(spots):
        rows.setdefault(round(spot[1] / ROW_TOLERANCE_M), []).append((spot[0], i))
    members: set[int] = set()
    for row in rows.values():
        row.sort()
        run = [row[0]]
        for x, i in row[1:] + [(math.inf, -1)]:
            gap = x - run[-1][0]
            step = run[1][0] - run[0][0] if len(run) > 1 else gap
            if 0.0 < gap <= ROW_MAX_GAP_M and abs(gap - step) < 0.25:
                run.append((x, i))
                continue
            if len(run) >= ROW_MIN_TREES:
                members.update(index for _, index in run)
            run = [(x, i)]
    return members


def _loosen_planting(context: dict[str, Any], asphalt: _Asphalt) -> None:
    spots: list[tuple[Any, ...]] = context["hand_tree_spots"]
    if not spots:
        return
    grid = _lattice_members(spots)
    for i, spot in enumerate(spots):
        if any(x0 <= spot[0] <= x1 and y0 <= spot[1] <= y1 for x0, y0, x1, y1 in JITTERED_GRIDS):
            grid.add(i)
    footprints = [
        [(x, -z) for x, z in item["footprintXZ"]]
        for item in context["inspectables"]
        if len(item.get("footprintXZ", [])) > 2
    ]
    boxes = [(min(p[0] for p in f), min(p[1] for p in f), max(p[0] for p in f), max(p[1] for p in f), f)
             for f in footprints]

    def clear(x: float, y: float) -> bool:
        if asphalt.near(x, y, ROAD_MARGIN_M):
            return False
        for x0, y0, x1, y1, ring in boxes:
            if x0 - BUILDING_MARGIN_M < x < x1 + BUILDING_MARGIN_M and y0 - BUILDING_MARGIN_M < y < y1 + BUILDING_MARGIN_M:
                if any(_inside(x + dx, y + dy, ring) for dx in (-BUILDING_MARGIN_M, 0.0, BUILDING_MARGIN_M)
                       for dy in (-BUILDING_MARGIN_M, 0.0, BUILDING_MARGIN_M)):
                    return False
        return True

    colliders = context["solid_colliders"]

    def areas(x: float, y: float) -> set[int]:
        """Registered tree colliders (paths, kiosks, sheds...) that a canopy at (x, y) would reach into."""
        found: set[int] = set()
        for index, ((x0, y0, x1, y1), rings) in enumerate(colliders):
            if not (x0 - AREA_MARGIN_M < x < x1 + AREA_MARGIN_M and y0 - AREA_MARGIN_M < y < y1 + AREA_MARGIN_M):
                continue
            for dx, dy in ((0.0, 0.0), (AREA_MARGIN_M, 0.0), (-AREA_MARGIN_M, 0.0), (0.0, AREA_MARGIN_M), (0.0, -AREA_MARGIN_M)):
                px, py = x + dx, y + dy
                if _inside(px, py, rings[0]) and not any(_inside(px, py, hole) for hole in rings[1:]):
                    found.add(index)
                    break
        return found

    rng = random.Random(2117)
    kept = [spot for i, spot in enumerate(spots) if i not in grid]
    taken = [(s[0], s[1]) for s in kept]
    for i in sorted(grid):
        spot = spots[i]
        if rng.random() < DROP_SHARE:
            continue
        low, high = spot[3]
        vary = rng.uniform(0.72, 1.18)
        before = areas(spot[0], spot[1])
        for _ in range(6):
            angle, reach = rng.uniform(0.0, 2.0 * math.pi), SHIFT_M * math.sqrt(rng.random())
            x, y = spot[0] + reach * math.cos(angle), spot[1] + reach * math.sin(angle)
            if (clear(x, y) and areas(x, y) <= before
                    and all(abs(x - a) > MIN_TREE_GAP_M or abs(y - b) > MIN_TREE_GAP_M for a, b in taken)):
                kept.append((round(x, 1), round(y, 1), spot[2], (low * vary, high * vary), *spot[4:]))
                taken.append((x, y))
                break
    spots[:] = kept
    print(f"[zz_tidy_site] loosened {len(grid)} lattice trees; {len(spots)} hand-placed trees remain")


def _surface(prefix: str) -> BVHTree:
    """Upward faces of every mesh whose name starts with `prefix`, for height lookups."""
    verts: list[Vector] = []
    tris: list[list[int]] = []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.name.startswith(prefix):
            continue
        obj.data.calc_loop_triangles()
        base = len(verts)
        verts.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        for tri in obj.data.loop_triangles:
            a, b, c = (verts[base + i] for i in tri.vertices)
            normal = (b - a).cross(c - a)
            if normal.length > 1e-6 and normal.normalized().z > 0.85:
                tris.append([base + i for i in tri.vertices])
    return BVHTree.FromPolygons(verts, tris)


def _height(surface: BVHTree, x: float, y: float) -> float | None:
    hit = surface.ray_cast(Vector((x, y, 600.0)), Vector((0.0, 0.0, -1.0)))[0]
    return None if hit is None else hit.z


SAMPLES = [(i / 6.0 + 0.04, j / 6.0 + 0.04) for i in range(6) for j in range(6 - i)]


def _settle(obj: bpy.types.Object, terrain: BVHTree, road: BVHTree | None) -> tuple[int, int]:
    """Raise corners the terrain pokes through; with `road`, tuck paving that is level with it underneath."""
    mesh, matrix = obj.data, obj.matrix_world
    mesh.calc_loop_triangles()
    lift: dict[int, float] = {}
    tuck: dict[int, float] = {}
    for tri in mesh.loop_triangles:
        a, b, c = (matrix @ mesh.vertices[i].co for i in tri.vertices)
        normal = (b - a).cross(c - a)
        if normal.length < 0.4 or normal.normalized().z < 0.85:
            continue  # walls, kerb faces and slivers
        need, level = 0.0, 0
        for u, w in SAMPLES:
            q = a + (b - a) * u + (c - a) * w
            ground = _height(terrain, q.x, q.y)
            if ground is None or abs(q.z - ground) > GROUND_BAND_M:
                continue
            if ground > q.z + 0.005:
                need = max(need, ground - q.z + CLEARANCE_M)
            if road is not None:
                surface = _height(road, q.x, q.y)
                level += surface is not None and abs(q.z - surface) < ROAD_FIGHT_M
        if level >= 3:
            for i in tri.vertices:
                point = matrix @ mesh.vertices[i].co
                surface = _height(road, point.x, point.y)
                if surface is not None and point.z > surface - ROAD_TUCK_M:
                    tuck[i] = max(tuck.get(i, 0.0), point.z - surface + ROAD_TUCK_M)
        elif 0.0 < need <= MAX_LIFT_M:
            for i in tri.vertices:
                lift[i] = max(lift.get(i, 0.0), need)
    inverse = matrix.inverted()
    for i in set(lift) | set(tuck):
        point = matrix @ mesh.vertices[i].co
        point.z += lift.get(i, 0.0) - (0.0 if i in lift else tuck.get(i, 0.0))
        mesh.vertices[i].co = inverse @ point
    mesh.update()
    return len(lift), len(tuck)


def _settle_ground() -> None:
    bpy.context.view_layer.update()  # objects linked by earlier modules need their world matrices
    terrain = _surface("TERRAIN_")
    ground = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith(GROUND_SKIP)]
    # roads first, so paving is compared with where they end up
    for obj in [o for o in ground if o.name.startswith("ROADS_")]:
        for _ in range(2):
            raised, _unused = _settle(obj, terrain, None)
            print(f"[zz_tidy_site] {obj.name}: raised {raised} corners")
    road = _surface("ROADS_")
    for obj in [o for o in ground if not o.name.startswith("ROADS_")]:
        raised, tucked = _settle(obj, terrain, road)
        if raised or tucked:
            print(f"[zz_tidy_site] {obj.name}: raised {raised}, tucked {tucked} corners")


def build_hero(context: dict[str, Any]) -> None:
    asphalt = _Asphalt(context["config"])
    _settle_ground()
    _loosen_planting(context, asphalt)
