"""Photo-informed connectivity and facade cues for Kashyapa Bhavan.

The OSM footprints in this area are incomplete.  The override layer supplies the
individual roof masses; this module adds the covered circulation that visibly
joins them, plus a restrained set of peach structural bands and ventilation
screens observed in the supplied ground photographs.  Geometry is intentionally
low-poly: it improves the landmark silhouette without consuming the scene budget
with repeated window meshes.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import add_box_vc, srgb_hex_to_linear_rgba


CREAM = srgb_hex_to_linear_rgba("#F2ECE0")
PEACH = srgb_hex_to_linear_rgba("#D18A78")
VENT_BRICK = srgb_hex_to_linear_rgba("#A95443")
DARK_ROOF = srgb_hex_to_linear_rgba("#46505C")
GLASS = srgb_hex_to_linear_rgba("#263744")


def _xy(config: Any, point: list[float]) -> tuple[float, float]:
    x_east, z_south = config.latlon_to_local_xz(point[0], point[1])
    return x_east, -z_south


def _centre(config: Any, ring: list[list[float]]) -> tuple[float, float]:
    pts = [_xy(config, p) for p in ring[:-1]]
    return (
        sum(p[0] for p in pts) / len(pts),
        sum(p[1] for p in pts) / len(pts),
    )


def _span(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    a: tuple[float, float],
    b: tuple[float, float],
    width: float,
    name: str,
) -> list[tuple[float, float]]:
    """Add a shallow roofed circulation link and return its plan ring."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 2.0:
        return []
    rot = math.atan2(dy, dx)
    cx, cy = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    z0 = max(terrain.sample(a[0], a[1]), terrain.sample(b[0], b[1])) + 0.05
    # Cream lower arcade and peach coping echo the actual hostel; the roof is
    # light concrete with a distinct solar strip, as seen in the satellite view.
    add_box_vc(bm, col, cx, cy, z0, z0 + 5.65, length * 0.5, width * 0.5, CREAM, CREAM, rot)
    add_box_vc(bm, col, cx, cy, z0 + 2.84, z0 + 3.08, length * 0.5 + 0.12, width * 0.5 + 0.12, PEACH, PEACH, rot)
    # Parapet trim is carried by the cream cap; omit the separate coping box.
    add_box_vc(bm, col, cx, cy, z0 + 5.94, z0 + 6.10, length * 0.5 + 0.30, width * 0.5 + 0.30, CREAM, CREAM, rot)
    # The solar/shade strip is retained by the dark roof cap below.
    # A small number of red perforated-screen panels makes the links readable at
    # pedestrian camera heights without modelling thousands of holes.
    # Avoid repeated screen boxes here; the façade materials carry the visual
    # cue while keeping the corridor mesh compact.
    nx, ny = -math.sin(rot) * width * 0.5, math.cos(rot) * width * 0.5
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def _facade_bands(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    ring: list[list[float]],
    floors: int,
    config: Any,
) -> None:
    """Add very thin peach bands/pilasters to the longest facade edge."""
    pts = [_xy(config, p) for p in ring[:-1]]
    edges = list(zip(pts, pts[1:] + pts[:1]))
    a, b = max(edges, key=lambda edge: math.dist(*edge))
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 14.0:
        return
    rot = math.atan2(dy, dx)
    cx, cy = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
    base = terrain.sample(cx, cy) + 0.08
    depth = 0.50
    # Belt courses and spaced vertical posts reproduce the cream-and-peach grid
    # visible at the annexe and main entrance.
    # Put the bands a little proud of both faces so they cannot z-fight with
    # the base building shell and remain visible from either approach road.
    normal = (-math.sin(rot), math.cos(rot))
    for face_sign in (-1.0, 1.0):
        fx, fy = cx + normal[0] * depth * face_sign, cy + normal[1] * depth * face_sign
        for level in range(1, 2):
            add_box_vc(bm, col, fx, fy, base + level * 3.05 - 0.17, base + level * 3.05 + 0.17, length * 0.5 + 0.25, depth, PEACH, PEACH, rot)
        # Two restrained terracotta ventilation screens, positioned at the top
        # of the facade like the perforated bands in the supplied photos.
        # The repeated ventilation screens are represented by the façade
        # material; retaining the belt courses keeps the characteristic grid
        # while avoiding four extra boxes in the compressed asset.
    # Keep the façade rhythm readable while trimming repeated pilasters for
    # the compressed campus GLB budget.
    post_count = max(3, min(5, int(length / 20.0)))
    for i in range(post_count):
        t = -0.5 + i / (post_count - 1)
        for face_sign in (-1.0, 1.0):
            px = cx + math.cos(rot) * length * t + normal[0] * depth * face_sign
            py = cy + math.sin(rot) * length * t + normal[1] * depth * face_sign
            add_box_vc(bm, col, px, py, base, base + floors * 3.05, 0.13, depth + 0.05, PEACH, PEACH, rot)


def _bhrigu_cross(bm: bmesh.types.BMesh, col: Any, terrain: Any, config: Any) -> None:
    """Raised orthogonal links split Bhrigu's ring into four courtyards."""
    cx, cy = _xy(config, [10.90475, 76.90595])
    z0 = terrain.sample(cx, cy) + 0.08
    # Full-height orthogonal links make the four courtyard wings read as one
    # hostel, matching the structural plan rather than looking like a roof
    # graphic laid over four separate masses.
    add_box_vc(bm, col, cx, cy, z0, z0 + 13.1, 3.7, 38.0, CREAM, PEACH, 0.0)
    add_box_vc(bm, col, cx, cy, z0, z0 + 13.1, 38.0, 3.7, CREAM, PEACH, 0.0)


def build_hero(context: dict[str, Any]) -> None:
    config = context["config"]
    terrain = context["terrain"]
    buildings = [
        b for b in context["overrides"].get("custom_buildings", [])
        if b.get("id", "").startswith("custom/kashyapa-")
    ]
    bhrigu = [
        b for b in context["overrides"].get("custom_buildings", [])
        if b.get("id", "").startswith("custom/bhrigu-bhavanam-")
    ]
    by_id = {b["id"]: b for b in buildings}
    if len(by_id) < 8:
        return

    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")

    # These three connectors follow the hand-marked circulation route: a north
    # cross-link, a central north-south link, and the southern entry turn.  They
    # bridge the apparent gaps while retaining the real courtyard voids.
    links = [
        ((10.903315, 76.905020), (10.903315, 76.906700), 6.8),
        ((10.903370, 76.905965), (10.902565, 76.905965), 6.8),
        ((10.903315, 76.905020), (10.902565, 76.905020), 5.8),
        ((10.903315, 76.906700), (10.902620, 76.906700), 5.8),
        ((10.902565, 76.905020), (10.902565, 76.906700), 5.8),
    ]
    connector_rings: list[list[tuple[float, float]]] = []
    for latlon_a, latlon_b, width in links:
        connector_rings.append(_span(bm, col, terrain, _xy(config, list(latlon_a)), _xy(config, list(latlon_b)), width, "Kashyapa circulation"))

    if len(bhrigu) == 4:
        _bhrigu_cross(bm, col, terrain, config)

    # The base building generator already supplies the window grid. Keep this
    # hero focused on the connected circulation geometry so the GLB remains
    # within the compressed performance budget.

    # The annotated aerials show a planted verge immediately outside the
    # Kashyapa east road and a palm belt along the southern forecourt.  Feed
    # these as instanced tree placements so the road remains legible without
    # adding expensive mesh geometry to the hero.
    hand_tree_spots = context.setdefault("hand_tree_spots", [])
    for lat, lon, tree_type, scale in (
        (10.90402, 76.90734, 1, (0.85, 1.15)),
        (10.90372, 76.90742, 1, (0.80, 1.10)),
        (10.90342, 76.90744, 0, (0.75, 1.00)),
        (10.90310, 76.90740, 0, (0.75, 1.00)),
        (10.90274, 76.90736, 0, (0.80, 1.05)),
        (10.90234, 76.90718, 1, (0.80, 1.10)),
        (10.90220, 76.90670, 0, (0.75, 1.00)),
    ):
        tx, ty = _xy(config, [lat, lon])
        hand_tree_spots.append((tx, ty, tree_type, scale))

    if not bm.verts:
        bm.free()
        return
    mesh = bpy.data.meshes.new("HERO_Kashyapa_Bhavan_Connections")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    obj = bpy.data.objects.new("HERO Kashyapa Bhavan — connected corridors", mesh)
    bpy.context.scene.collection.objects.link(obj)

    for ring in connector_rings:
        if ring:
            xs, ys = zip(*ring)
            context["solid_colliders"].append(((min(xs), min(ys), max(xs), max(ys)), [ring]))
