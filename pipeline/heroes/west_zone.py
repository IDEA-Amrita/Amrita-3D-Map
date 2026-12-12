"""West workshops / Automotive zone: woodland, bare-earth yards, dirt tracks and the sheds OSM does not have.

Everything is traced from `pipeline/refs/west_zone_sat.jpg` by `pipeline/refs/west_zone/trace_west_zone.py`
into `pipeline/data/west_zone_grounds.json` (see that script for the method). The OSM buildings themselves are
rebuilt in `hero_models/west_zone_hero.py`.

  - `trees` -> a `tree_zones` entry: the zone was bare lawn; now it is the dense woodland of the imagery, with
    coconut palms in the plantation strip to the east. Tracks clear the trees along them.
  - `patch_polys` -> bare-earth yards and clearings draped on the terrain (`GROUND_WestZoneGrounds`).
  - `tracks` -> laterite dirt tracks (same object). They sit 9 cm above the patches, so Draco's position grid
    on this ~400 m object (~5 cm) can never merge the two layers.
  - `tint_grid` -> terrain vertex tint (woodland shade, dry ground), no triangles.
  - `sheds` -> roofs with no OSM outline (the big grey workshop shed, the teal long shed, the white block with
    its water tank, the south-east cluster) and the two rows of polyhouses, in `STATIC_HeroAccents_WestZone` so they cast shadows on the web.

Nothing here is added to `solid_colliders`: the campus tree scatter must see the same inputs as before (see
`scatter_legacy.py`); the tree zone owns every tree inside the ring instead.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models import west_zone_hero
from hero_models.geom_helpers import add_quad_vc
from heroes.gargi_guesthouse_grounds import _display, _drape_polygon, _tint_terrain

EARTH_HEX = "#8F6B43"
PATCH_LIFT = 0.07
TRACK_HEX, TRACK_EDGE_HEX = "#94704A", "#7A6242"
TRACK_HALF_W, TRACK_LIFT = 1.6, 0.16

# kind -> (roof hex, style, eave height, ridge rise, doors)
SHED_KINDS: dict[str, tuple[str, str, float, float, int]] = {
    "grey_shed": ("#8E9396", "gable", 6.2, 1.9, 4),
    "teal_shed": ("#2F5F74", "gable", 4.6, 1.2, 2),
    "white_block": ("#D9D6CF", "flat", 3.4, 0.0, 1),
    "white_block2": ("#D3D0C8", "flat", 6.6, 0.0, 1),
    "red_house": ("#C0563A", "hip", 3.6, 1.8, 1),
    "pale_shed": ("#C9C6BE", "gable", 4.0, 1.1, 2),
    "grey_shed_low": ("#7D8287", "gable", 3.2, 0.9, 1),
}


def _track(bm: bmesh.types.BMesh, col: Any, terrain: Any, pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """A dirt track draped on the terrain (a 3-lane strip: darker edges, lighter wheel-worn middle)."""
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
        nx, ny, tx, ty = -dy / ln, dx / ln, dx / ln, dy / ln
        row = []
        for off in (-TRACK_HALF_W - 0.5, -TRACK_HALF_W, TRACK_HALF_W, TRACK_HALF_W + 0.5):
            x, y = px + nx * off, py + ny * off
            lift = TRACK_LIFT if abs(off) <= TRACK_HALF_W else TRACK_LIFT - 0.04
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


def _ground(context: dict[str, Any], data: dict[str, Any]) -> list[list[tuple[float, float]]]:
    terrain = context["terrain"]
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    earth = _display(EARTH_HEX)
    n = 0
    for poly in data["patch_polys"]:
        rings = [[(float(x), float(y)) for x, y in r] for r in poly["rings"]]
        n += _drape_polygon(bm, col, terrain, rings, PATCH_LIFT, earth)
    tracks = [_track(bm, col, terrain, [(float(x), float(y)) for x, y in pts]) for pts in data["tracks"].values()]
    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_WestZoneGrounds")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_WestZoneGrounds", mesh))
    print(f"  West zone ground: {len(data['patch_polys'])} earth patches ({n} tris), {len(tracks)} tracks")
    return tracks


def _sheds(context: dict[str, Any], data: dict[str, Any]) -> None:
    terrain = context["terrain"]
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    for sh in data["sheds"]:
        roof_hex, style, eave_h, rise, doors = SHED_KINDS[sh["kind"]]
        cx, cy, hx, hy = float(sh["cx"]), float(sh["cy"]), float(sh["hx"]), float(sh["hy"])
        rot = math.radians(float(sh["rot_deg"]))
        west_zone_hero.industrial_shed(
            bm, col, terrain, (0.0, 0.0, 0.0), cx, cy, hx, hy, rot, roof_hex, eave_h, rise,
            style=style, doors_face=-1, n_doors=doors,
        )
        if sh["kind"] == "white_block2":
            _, z_gnd = west_zone_hero.ground_levels(terrain, cx, cy, hx, hy, rot)
            west_zone_hero.append_water_tank(bm, col, cx + 1.5, cy + 4.0, z_gnd + eave_h + 0.05, (0.0, 0.0, 0.0))
    for row in (west_zone_hero.GREENHOUSES_N, west_zone_hero.GREENHOUSES_S):
        west_zone_hero.polyhouse_row(row, bm, col, terrain, (0.0, 0.0, 0.0))
    bm.normal_update()
    mesh = bpy.data.meshes.new("STATIC_HeroAccents_WestZone")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("STATIC_HeroAccents_WestZone", mesh))
    n_gh = sum(len(v) for v in data["greenhouses"].values())
    print(f"  West zone sheds: {len(data['sheds'])} unmapped roofs, {n_gh} polyhouses")


def build_hero(context: dict[str, Any]) -> None:
    data = west_zone_hero.load_data()
    ring = [(float(x), float(y)) for x, y in data["ring"]]
    tracks = _ground(context, data)
    _sheds(context, data)
    tinted = _tint_terrain(ring, data["tint_grid"])
    trees = [(float(x), float(y), int(t), float(s), int(sh)) for x, y, t, s, sh in data["trees"]]
    context.setdefault("tree_zones", []).append(
        {"ring": ring, "trees": trees, "clear_lines": [(t, TRACK_HALF_W + 1.2) for t in tracks]}
    )
    print(f"  West zone: {len(trees)} traced trees, {tinted} terrain vertices tinted")
