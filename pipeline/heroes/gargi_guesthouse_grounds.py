"""Gargi / Guest House / Staff Quarters / Ashram grounds: ground cover, woodland and the west boundary track.

The precinct between Gargi Bhavanam, the Guest House, the Link Road staff cottages and the Ashram woodland is
mostly landscape, and the generic scatter got it wrong (an even sprinkle of trees on uniform bright lawn with
pale halos round the houses). Everything here is traced from Google Earth imagery of the area (supplied by the
owner, Dec 2026) plus the Esri hi-res Ashram reference, georeferenced onto the OSM footprints (residual ~2 m):
`pipeline/refs/gargi_guesthouse_sat.jpg`. The tracing lives in `pipeline/data/gargi_guesthouse_grounds.json`:

  - `trees`: one canopy tree per crown in the imagery (crown size from how deep it sits in the canopy, crown
    colour sampled from the imagery: dark/mid/light greens, flame-tree red, dry-season olive), plus a few
    coconut palms on open lawn beside the houses. Registered as a `tree_zones` entry, so every scattered tree
    inside `ring` is replaced (`build_scene.generate_trees_data`).
  - `patch_polys`: outlines traced from the imagery (classified per pixel, smoothed, simplified with rounded
    corners): dry scrub (khaki) and bare earth (ochre). Draped on the terrain a few cm up, clear of courts,
    plazas and hero ground pieces (roads sit 0.23 m up, so they stay on top).
  - `tint_grid`: canopy and dry-ground fractions on a 16 m grid. The terrain vertices inside `ring` (~32 m
    apart) are tinted from it: deep shade under the dense groves, khaki where the ground is dry. It costs no
    triangles, so the large-scale tone comes from the terrain and only the crisp outlines are extra geometry.
  - `west_track`: the dirt track along the tree line between the campus and the fields, from the west road
    past the Guest House to the south-west bungalows.

That terrain tint replaces the generic plaza/footpath tints inside `ring`, which drew pale blobs round the
cottages that are not in the imagery.

Colours: the pipeline writes linear floats into byte colour layers, which store them as sRGB bytes, so a value
written here is the colour the viewer shows. `_display()` takes the on-screen hex directly.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import bmesh
import bpy
import mathutils

from hero_models.geom_helpers import add_quad_vc
from terrain_utils import point_in_ring_2d

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "gargi_guesthouse_grounds.json"

# On-screen colours (before lighting) of the draped ground cover
PATCH_HEX = {
    1: "#5E6327",  # dry scrub / dry grass (khaki-olive)
    2: "#8A6A42",  # bare earth (ochre, a touch paler than the Ashram dirt roads)
}
PATCH_LIFT = {1: 0.07, 2: 0.08}
SHADE_GROUND_HEX = "#1E4A16"  # terrain tint under the dense groves
DRY_GROUND_HEX = "#55602A"    # terrain tint where the ground is mostly dry
TRACK_HEX, TRACK_EDGE_HEX = "#8E7048", "#76603F"
TRACK_HALF_W, TRACK_LIFT = 1.7, 0.11
MAX_EDGE_M = 18.0  # subdivide long triangles; the clearance pass handles terrain folds inside them
# barycentric probes (5-step lattice) for the clearance lift
_BARY = tuple((i / 5.0, j / 5.0, (5 - i - j) / 5.0) for i in range(6) for j in range(6 - i))


def _display(hex_col: str) -> tuple[float, float, float, float]:
    c = hex_col.lstrip("#")
    return (int(c[0:2], 16) / 255.0, int(c[2:4], 16) / 255.0, int(c[4:6], 16) / 255.0, 1.0)


def load_data() -> dict[str, Any]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def _drape_polygon(bm: bmesh.types.BMesh, col: Any, terrain: Any, rings: list[list[tuple[float, float]]],
                   lift: float, rgba: tuple[float, float, float, float]) -> int:
    """Triangulate an outline (outer ring + holes), subdivide to MAX_EDGE_M, drape `lift` m over the terrain."""
    vecs = [[mathutils.Vector((x, y, 0.0)) for x, y in r] for r in rings]
    tris = mathutils.geometry.tessellate_polygon(vecs)
    flat = [v for r in vecs for v in r]
    sub = bmesh.new()
    sv = [sub.verts.new((v.x, v.y, 0.0)) for v in flat]
    for i0, i1, i2 in tris:
        a, b, c = flat[i0], flat[i1], flat[i2]
        cz = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
        if abs(cz) < 1e-6:
            continue
        try:
            sub.faces.new((sv[i0], sv[i1], sv[i2]) if cz > 0 else (sv[i0], sv[i2], sv[i1]))
        except ValueError:
            pass
    for _ in range(5):
        long_edges = [e for e in sub.edges if e.calc_length() > MAX_EDGE_M]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(sub, edges=long_edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(sub, faces=sub.faces[:])
    for v in sub.verts:
        v.co.z = terrain.sample(v.co.x, v.co.y) + lift
    # clearance: no point of a triangle may dip below lift - 2 cm over the terrain (folds between vertices)
    for _ in range(3):
        raise_by: dict[Any, float] = {}
        for f in sub.faces:
            c0, c1, c2 = (v.co for v in f.verts)
            worst = 0.0
            for w0, w1, w2 in _BARY:
                x = w0 * c0.x + w1 * c1.x + w2 * c2.x
                y = w0 * c0.y + w1 * c1.y + w2 * c2.y
                need = terrain.sample(x, y) + lift - 0.02 - (w0 * c0.z + w1 * c1.z + w2 * c2.z)
                worst = max(worst, need)
            if worst > 0.0:
                for v in f.verts:
                    raise_by[v] = max(raise_by.get(v, 0.0), worst + 0.01)
        if not raise_by:
            break
        for v, dz in raise_by.items():
            v.co.z += dz
    vmap = {v: bm.verts.new(v.co.copy()) for v in sub.verts}
    n = 0
    for f in sub.faces:
        try:
            nf = bm.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            continue
        nf.smooth = False
        for lp in nf.loops:
            lp[col] = rgba
        n += 1
    sub.free()
    return n


def _track(bm: bmesh.types.BMesh, col: Any, terrain: Any, pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    dense: list[tuple[float, float]] = [pts[0]]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay) / 4.0)))
        dense.extend((ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(1, n + 1))
    main, edge = _display(TRACK_HEX), _display(TRACK_EDGE_HEX)
    rows: list[list[bmesh.types.BMVert]] = []
    for i, (px, py) in enumerate(dense):
        p0, p1 = dense[max(0, i - 1)], dense[min(len(dense) - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        tx, ty = dx / ln, dy / ln
        row = []
        for off in (-TRACK_HALF_W - 0.5, -TRACK_HALF_W, TRACK_HALF_W, TRACK_HALF_W + 0.5):
            x, y = px + nx * off, py + ny * off
            lift = TRACK_LIFT if abs(off) <= TRACK_HALF_W else TRACK_LIFT - 0.02
            # highest ground within half a segment / half a lane: the strip never dips under a terrain fold
            z = max(
                terrain.sample(x + tx * a + nx * c, y + ty * a + ny * c)
                for a in (-2.0, -1.0, 0.0, 1.0, 2.0) for c in (-0.9, 0.0, 0.9)
            )
            row.append(bm.verts.new((x, y, z + lift)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        add_quad_vc(bm, col, a[0], b[0], b[1], a[1], edge)
        add_quad_vc(bm, col, a[1], b[1], b[2], a[2], main)
        add_quad_vc(bm, col, a[2], b[2], b[3], a[3], edge)
    return dense


def _grid_sample(grid: dict[str, Any], key: str, x: float, y: float) -> float:
    step, nx, ny = float(grid["step"]), int(grid["nx"]), int(grid["ny"])
    fu = min(max((x - float(grid["x0"])) / step, 0.0), nx - 1.001)
    fv = min(max((float(grid["y_top"]) - y) / step, 0.0), ny - 1.001)
    i, j = int(fu), int(fv)
    a, b = fu - i, fv - j
    vals = grid[key]
    v00, v10 = vals[j * nx + i], vals[j * nx + i + 1]
    v01, v11 = vals[(j + 1) * nx + i], vals[(j + 1) * nx + i + 1]
    return (v00 * (1 - a) + v10 * a) * (1 - b) + (v01 * (1 - a) + v11 * a) * b


def _tint_terrain(ring: list[tuple[float, float]], grid: dict[str, Any]) -> int:
    """Tint terrain vertices inside the ring from the imagery: grove shade and dry ground on campus green."""
    obj = bpy.data.objects.get("TERRAIN_Campus")
    if obj is None or not obj.data.color_attributes:
        return 0
    me = obj.data
    attr = me.color_attributes.get("Color") or me.color_attributes[0]
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    inside_v = {
        v.index for v in me.vertices
        if bx0 <= v.co.x <= bx1 and by0 <= v.co.y <= by1 and point_in_ring_2d(v.co.x, v.co.y, ring)
    }
    if not inside_v:
        return 0
    loops = [lp for lp in me.loops if lp.vertex_index in inside_v]
    greens = [attr.data[lp.index].color_srgb for lp in loops]
    greens = [c for c in greens if c[1] > 1.6 * c[0] and c[1] > 1.6 * c[2]]  # untinted lawn green
    if not greens:
        return 0
    base = [sorted(c[k] for c in greens)[len(greens) // 2] for k in range(3)]
    shade, dry = _display(SHADE_GROUND_HEX), _display(DRY_GROUND_HEX)
    vcol: dict[int, tuple[float, float, float, float]] = {}
    for vi in inside_v:
        co = me.vertices[vi].co
        fc = min(1.0, 1.1 * _grid_sample(grid, "canopy", co.x, co.y))
        fd = min(1.0, 1.4 * _grid_sample(grid, "dry", co.x, co.y))
        c = [base[k] + (shade[k] - base[k]) * 0.7 * fc for k in range(3)]
        c = [c[k] + (dry[k] - c[k]) * 0.75 * fd for k in range(3)]
        vcol[vi] = (c[0], c[1], c[2], 1.0)
    for lp in loops:
        attr.data[lp.index].color_srgb = vcol[lp.vertex_index]
    return len(inside_v)


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    data = load_data()
    ring = [(float(x), float(y)) for x, y in data["ring"]]

    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    n_pieces = 0
    for poly in data["patch_polys"]:
        cls = int(poly["cls"])
        rings = [[(float(x), float(y)) for x, y in r] for r in poly["rings"]]
        n_pieces += _drape_polygon(bm, col, terrain, rings, PATCH_LIFT[cls], _display(PATCH_HEX[cls]))
    track = _track(bm, col, terrain, [(float(x), float(y)) for x, y in data["west_track"]])

    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_GargiGuestHouseGrounds")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_GargiGuestHouseGrounds", mesh))

    trees = [(float(x), float(y), int(t), float(s), int(sh)) for x, y, t, s, sh in data["trees"]]
    # The track runs along the ring edge: also clear scattered trees just outside the ring that stand on it
    context.setdefault("tree_zones", []).append(
        {"ring": ring, "trees": trees, "clear_lines": [(track, TRACK_HALF_W + 1.2)]}
    )
    n_terrain = _tint_terrain(ring, data["tint_grid"])
    print(
        f"  Gargi/Guest House grounds: {n_pieces} ground-cover tris, {len(track)}-pt west track, "
        f"{len(trees)} traced trees, {n_terrain} terrain verts re-tinted"
    )
