"""Highlighted North-West campus precinct hero module (grounds, terrain re-tint, walls, quarters, trees).

Auto-discovered by pipeline/heroes/__init__.py BEFORE zz_tidy_site.py.
Every edit is strictly confined inside NW_HIGHLIGHT_RING (matching the user's highlighted NW polygon):
  - STATIC_Build_NWPrecinct: North Residential Quarters duplexes/villas, carport annex, pale-blue & NE guard
    cottages, Adithi perimeter retaining walls + SE/east utility sheds, missing NW foothill green-roofed hall,
    minor AB-3 sheds & sunken tank pad, AB-3 East front Gautama Buddha, blue campus signboard, and hedges.
  - GROUND_NWPrecinct: Adithi East ochre yard & outdoor courts, SW entry courtyard, softer laterite/gravel
    hill-track overlay north of Adithi, wide stone-paved sidewalk on AB-3 road's east side, bare red-earth
    clearing south of AB-3, cultivated banana/orchard beds NW of AB-2, sandy service apron east of Swimming Pool,
    North Quarters driveways, and foothill earth apron/footpaths.
  - TERRAIN_Campus vertex re-tint strictly inside NW_HIGHLIGHT_RING (removes pale beige halos inside the
    highlighted polygon; halos south of AB-2 and SE/east of Central Library sit outside scope).
  - Modest hand-placed foliage (~115 trees, zero MAX_TREE_COUNT increase, keeps total <= 4,500): eastern coconut
    palm row + tasteful framing around North Quarters (previously 0 trees), NW foothill hall, Adithi, and Pool.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
import mathutils

from hero_models.geom_helpers import add_quad_vc, local_to_world_2d, srgb_hex_to_linear_rgba
from hero_models.north_quarters_hero import build_nw_structures
from terrain_utils import point_in_ring_2d

# Exact polygon matching the user's highlighted NW area (excludes bare playground way/380702782 on west side).
NW_HIGHLIGHT_RING: list[tuple[float, float]] = [
    (-162.0, 196.0), (-150.0, 232.0), (-145.0, 290.0), (-139.0, 355.0),
    (-132.0, 410.0), (-118.0, 465.0), (-96.0, 515.0), (-96.0, 578.0),
    (-110.0, 634.0), (-170.0, 636.0), (-255.0, 636.0), (-335.0, 636.0),
    (-382.0, 646.0), (-412.0, 634.0), (-412.0, 565.0), (-332.0, 562.0),
    (-332.0, 470.0), (-392.0, 456.0), (-404.0, 405.0), (-390.0, 345.0),
    (-368.0, 275.0), (-352.0, 215.0), (-310.0, 195.0), (-235.0, 188.0),
]

MAX_EDGE_M = 12.0
_BARY = tuple((i / 4.0, j / 4.0, (4 - i - j) / 4.0) for i in range(5) for j in range(5 - i))

# Bare earth / dry scrub / woodland zones for terrain vertex re-tint inside NW_HIGHLIGHT_RING.
# (cx, cy, rx, ry)
_DRY_ZONES: tuple[tuple[float, float, float, float], ...] = (
    (-282.0, 336.0, 42.0, 26.0),   # Bare red-earth clearing S of AB-3
    (-132.0, 520.0, 24.0, 40.0),   # Adithi East ochre yard
    (-139.0, 434.0, 18.0, 30.0),   # Sandy apron E of Swimming Pool
    (-388.0, 622.0, 28.0, 18.0),   # NW foothill earth apron
    (-342.0, 285.0, 34.0, 54.0),   # Cultivated orchard / garden zone
)
_WOODLAND_ZONES: tuple[tuple[float, float, float, float], ...] = (
    (-218.0, 420.0, 20.0, 52.0),   # Grove strip between AB-3 road & Swimming Pool
    (-124.0, 360.0, 20.0, 75.0),   # East boundary palm/tree belt
    (-295.0, 595.0, 40.0, 34.0),   # North-west slope between villas & foothill
    (-365.0, 600.0, 28.0, 32.0),   # Dense hillside east of foothill hall
    (-255.0, 472.0, 18.0, 20.0),   # SW grove outside Adithi wall
    (-255.0, 250.0, 26.0, 35.0),   # Canopy north-west of AB-2 / Library
)

# Subtle hand-placed foliage inside NW_HIGHLIGHT_RING (~115 trees; zero MAX_TREE_COUNT increase).
# (x, y, type[0=palm, 1=canopy], (s_min, s_max))
NW_HAND_TREES: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    # Eastern coconut palm strip (south -> north along boundary road edge)
    (-150.5, 224.0, 0, (0.88, 1.04)),
    (-147.0, 246.0, 0, (0.92, 1.08)),
    (-144.5, 268.0, 0, (0.86, 1.02)),
    (-143.0, 292.0, 0, (0.94, 1.12)),
    (-140.5, 316.0, 0, (0.88, 1.06)),
    (-138.0, 340.0, 0, (0.90, 1.05)),
    (-134.5, 366.0, 0, (0.95, 1.10)),
    (-130.0, 392.0, 0, (0.86, 1.02)),
    (-124.5, 418.0, 0, (0.90, 1.08)),
    (-119.5, 444.0, 0, (0.88, 1.05)),
    (-114.0, 466.0, 0, (0.92, 1.06)),
    (-107.0, 492.0, 0, (0.88, 1.02)),
    (-104.0, 535.0, 0, (0.86, 1.00)),
    (-104.5, 551.0, 0, (0.90, 1.04)),
    (-106.0, 588.0, 0, (0.88, 1.04)),
    (-110.0, 616.0, 0, (0.90, 1.06)),
    # North Quarters villa/duplex gardens (previously 0 trees!)
    (-265.0, 622.0, 1, (0.86, 1.08)),
    (-266.0, 598.0, 1, (0.90, 1.14)),
    (-265.0, 578.0, 0, (0.84, 0.98)),
    (-225.0, 626.0, 1, (0.82, 1.02)),
    (-221.0, 611.0, 0, (0.86, 1.00)),
    (-218.0, 578.0, 1, (0.78, 0.96)),
    (-204.0, 586.0, 0, (0.82, 0.96)),
    (-184.0, 626.0, 1, (0.78, 0.96)),
    (-184.0, 603.0, 0, (0.86, 1.00)),
    (-170.0, 590.0, 1, (0.82, 1.00)),
    (-154.0, 627.0, 1, (0.76, 0.94)),
    (-154.0, 604.0, 0, (0.84, 0.98)),
    (-152.0, 582.0, 1, (0.80, 0.98)),
    (-128.0, 580.0, 0, (0.86, 1.00)),
    (-119.0, 624.0, 1, (0.82, 1.00)),
    (-196.0, 574.0, 1, (0.72, 0.88)),
    (-230.0, 572.0, 1, (0.74, 0.90)),
    (-138.0, 573.0, 1, (0.72, 0.88)),
    # NW foothill hall & slope framing (sparse woodland, not dense wall)
    (-358.0, 632.0, 1, (0.94, 1.18)),
    (-342.0, 614.0, 1, (0.90, 1.12)),
    (-330.0, 628.0, 1, (0.88, 1.10)),
    (-312.0, 620.0, 1, (0.92, 1.14)),
    (-292.0, 626.0, 1, (0.90, 1.12)),
    (-284.0, 604.0, 1, (0.94, 1.16)),
    (-305.0, 592.0, 1, (0.88, 1.10)),
    (-346.0, 586.0, 1, (0.96, 1.18)),
    (-368.0, 598.0, 1, (0.92, 1.15)),
    (-382.0, 584.0, 1, (0.90, 1.12)),
    (-402.0, 590.0, 1, (0.94, 1.16)),
    (-398.0, 638.0, 1, (0.88, 1.08)),
    (-372.0, 636.0, 1, (0.90, 1.10)),
    # Adithi Bhavanam outer perimeter & courtyard accents (clear of East yard court!)
    (-268.0, 545.0, 1, (0.86, 1.06)),
    (-266.0, 520.0, 1, (0.88, 1.08)),
    (-264.0, 495.0, 1, (0.86, 1.06)),
    (-262.0, 474.0, 1, (0.84, 1.04)),
    (-240.0, 463.0, 1, (0.78, 0.94)),
    (-216.0, 462.0, 0, (0.84, 0.98)),
    (-196.0, 463.0, 1, (0.76, 0.92)),
    (-160.0, 462.0, 0, (0.86, 1.00)),
    (-140.0, 468.0, 1, (0.80, 0.96)),
    (-140.0, 548.0, 0, (0.80, 0.94)),
    (-124.0, 550.0, 0, (0.84, 0.98)),
    (-198.0, 552.0, 1, (0.70, 0.84)),
    (-172.0, 552.0, 1, (0.72, 0.86)),
    (-228.0, 550.0, 1, (0.70, 0.84)),
    (-156.0, 550.0, 1, (0.72, 0.86)),
    (-242.0, 480.0, 1, (0.74, 0.90)),
    # Pool-to-AB-3 woodland strip & NE AB-3 framing (clear of pergola bridge & roads!)
    (-219.0, 444.0, 1, (0.86, 1.06)),
    (-224.0, 422.0, 1, (0.90, 1.12)),
    (-222.0, 398.0, 1, (0.86, 1.06)),
    (-218.0, 380.0, 1, (0.82, 1.02)),
    (-236.0, 452.0, 1, (0.84, 1.04)),
    (-256.0, 452.0, 1, (0.82, 1.02)),
    (-296.0, 452.0, 1, (0.86, 1.06)),
    (-318.0, 448.0, 1, (0.88, 1.10)),
    (-348.0, 446.0, 1, (0.90, 1.12)),
    (-374.0, 444.0, 1, (0.88, 1.08)),
    (-398.0, 426.0, 1, (0.86, 1.08)),
    (-396.0, 392.0, 1, (0.88, 1.08)),
    (-384.0, 362.0, 1, (0.84, 1.04)),
    (-360.0, 356.0, 1, (0.82, 1.02)),
    (-336.0, 354.0, 1, (0.80, 0.98)),
    # Orchard perimeter & red-earth clearing borders (keeps clearing & crop beds open)
    (-372.0, 326.0, 1, (0.82, 1.02)),
    (-368.0, 294.0, 1, (0.84, 1.02)),
    (-368.0, 260.0, 1, (0.82, 1.00)),
    (-352.0, 228.0, 1, (0.80, 0.98)),
    (-324.0, 225.0, 1, (0.78, 0.96)),
    (-300.0, 230.0, 1, (0.82, 1.00)),
    (-294.0, 256.0, 0, (0.84, 0.98)),
    (-296.0, 286.0, 1, (0.80, 0.98)),
    (-296.0, 306.0, 1, (0.76, 0.92)),
    (-246.0, 308.0, 1, (0.82, 1.00)),
    (-236.0, 328.0, 1, (0.80, 0.98)),
    (-204.0, 310.0, 1, (0.84, 1.04)),
    (-186.0, 296.0, 1, (0.86, 1.04)),
    (-168.0, 306.0, 1, (0.82, 1.00)),
    (-156.0, 324.0, 0, (0.84, 0.98)),
    (-154.0, 344.0, 1, (0.78, 0.96)),
    # Pool East apron border (keeps sandy service apron open)
    (-138.0, 392.0, 1, (0.80, 0.98)),
    (-146.0, 404.0, 0, (0.84, 0.98)),
    (-124.0, 456.0, 1, (0.80, 0.96)),
    # Central Library North / West grove edges (accent without crowding facade)
    (-274.0, 206.0, 1, (0.82, 1.00)),
    (-296.0, 206.0, 1, (0.84, 1.02)),
    (-176.0, 276.0, 1, (0.80, 0.98)),
    (-196.0, 278.0, 0, (0.84, 0.98)),
    (-216.0, 276.0, 1, (0.78, 0.96)),
    (-162.0, 274.0, 1, (0.80, 0.96)),
    (-160.0, 252.0, 0, (0.86, 1.00)),
    (-156.0, 210.0, 1, (0.78, 0.94)),
    (-218.0, 198.0, 1, (0.74, 0.90)),
    (-248.0, 198.0, 0, (0.82, 0.96)),
    # Light extra spacing around orchard / mid-west hillside
    (-342.0, 340.0, 0, (0.80, 0.96)),
    (-322.0, 338.0, 1, (0.72, 0.88)),
    (-316.0, 466.0, 1, (0.82, 1.00)),
    (-296.0, 474.0, 1, (0.84, 1.02)),
    (-306.0, 520.0, 1, (0.84, 1.02)),
    (-294.0, 538.0, 1, (0.82, 1.00)),
    (-280.0, 576.0, 1, (0.84, 1.04)),
    (-180.0, 574.0, 0, (0.82, 0.96)),
    (-112.0, 588.0, 1, (0.74, 0.90)),
    (-152.0, 444.0, 1, (0.76, 0.92)),
)


def _drape_polygon(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    ring: list[tuple[float, float]],
    lift: float,
    rgba: tuple[float, float, float, float],
) -> int:
    vecs = [[mathutils.Vector((x, y, 0.0)) for x, y in ring]]
    tris = mathutils.geometry.tessellate_polygon(vecs)
    flat = vecs[0]
    sub = bmesh.new()
    sv = [sub.verts.new((v.x, v.y, 0.0)) for v in flat]
    for i0, i1, i2 in tris:
        a, b, c = flat[i0], flat[i1], flat[i2]
        cz = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
        if abs(cz) < 1e-5:
            continue
        try:
            sub.faces.new((sv[i0], sv[i1], sv[i2]) if cz > 0 else (sv[i0], sv[i2], sv[i1]))
        except ValueError:
            pass
    for _ in range(4):
        long_edges = [e for e in sub.edges if e.calc_length() > MAX_EDGE_M]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(sub, edges=long_edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(sub, faces=sub.faces[:])
    for v in sub.verts:
        v.co.z = terrain.sample(v.co.x, v.co.y) + lift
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


def _rect_ring(cx: float, cy: float, lx: float, ly: float, rot_deg: float = 0.0) -> list[tuple[float, float]]:
    rot = math.radians(rot_deg)
    hx, hy = lx * 0.5, ly * 0.5
    return [local_to_world_2d(cx, cy, x, y, rot) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def _drape_strip(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    pts: list[tuple[float, float]],
    half_w: float,
    lift_mid: float,
    hex_mid: str,
    hex_edge: str | None = None,
    shoulder_w: float = 0.0,
    lift_edge: float | None = None,
) -> None:
    dense: list[tuple[float, float]] = [pts[0]]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay) / 3.5)))
        dense.extend((ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(1, n + 1))
    c_mid = srgb_hex_to_linear_rgba(hex_mid)
    c_edge = srgb_hex_to_linear_rgba(hex_edge or hex_mid)
    le = lift_mid - 0.03 if lift_edge is None else lift_edge
    offs = (
        (-half_w - shoulder_w, -half_w, half_w, half_w + shoulder_w)
        if shoulder_w > 0.05
        else (-half_w, half_w)
    )
    rows: list[list[bmesh.types.BMVert]] = []
    for i, (px, py) in enumerate(dense):
        p0, p1 = dense[max(0, i - 1)], dense[min(len(dense) - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        tx, ty = dx / ln, dy / ln
        row = []
        for off in offs:
            x, y = px + nx * off, py + ny * off
            z = max(
                terrain.sample(x + tx * a + nx * c, y + ty * a + ny * c)
                for a in (-1.5, 0.0, 1.5)
                for c in (-0.6, 0.0, 0.6)
            )
            lift = lift_mid if abs(off) <= half_w + 1e-4 else le
            row.append(bm.verts.new((x, y, z + lift)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        if len(offs) == 4:
            add_quad_vc(bm, col, a[0], b[0], b[1], a[1], c_edge)
            add_quad_vc(bm, col, a[1], b[1], b[2], a[2], c_mid)
            add_quad_vc(bm, col, a[2], b[2], b[3], a[3], c_edge)
        else:
            add_quad_vc(bm, col, a[0], b[0], b[1], a[1], c_mid)


def _add_court_lines(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    cx: float,
    cy: float,
    lx: float,
    ly: float,
    rot_deg: float,
    lift: float,
) -> None:
    rot = math.radians(rot_deg)
    hx, hy = lx * 0.5 - 1.2, ly * 0.5 - 1.1
    t = 0.16
    c_line = srgb_hex_to_linear_rgba("#EAE6DC")
    for ox, oy, sx, sy in (
        (0.0, -hy, hx * 2.0, t),
        (0.0, hy, hx * 2.0, t),
        (-hx, 0.0, t, hy * 2.0),
        (hx, 0.0, t, hy * 2.0),
        (0.0, 0.0, t, hy * 2.0),
    ):
        wx, wy = local_to_world_2d(cx, cy, ox, oy, rot)
        _drape_polygon(bm, col, terrain, _rect_ring(wx, wy, sx, sy, rot_deg), lift, c_line)


def _tint_nw_terrain() -> int:
    """Replace coarse pale beige terrain halos strictly inside NW_HIGHLIGHT_RING."""
    obj = bpy.data.objects.get("TERRAIN_Campus")
    if obj is None or not obj.data.color_attributes:
        return 0
    me = obj.data
    attr = me.color_attributes.get("Color") or me.color_attributes[0]
    xs = [p[0] for p in NW_HIGHLIGHT_RING]
    ys = [p[1] for p in NW_HIGHLIGHT_RING]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    inside_v = {
        v.index for v in me.vertices
        if bx0 <= v.co.x <= bx1 and by0 <= v.co.y <= by1 and point_in_ring_2d(v.co.x, v.co.y, NW_HIGHLIGHT_RING)
    }
    if not inside_v:
        return 0
    base = (0.145, 0.345, 0.102)     # natural campus lawn sRGB (softened slightly from neon green)
    shade = (0.098, 0.245, 0.072)    # woodland floor sRGB
    earth = (0.445, 0.352, 0.228)    # dry khaki / red-earth sRGB

    def _gauss(x: float, y: float, zones: tuple[tuple[float, float, float, float], ...]) -> float:
        w = 0.0
        for cx, cy, rx, ry in zones:
            d2 = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d2 < 2.5:
                w = max(w, math.exp(-d2 * 1.15))
        return min(1.0, w)

    vcol: dict[int, tuple[float, float, float, float]] = {}
    for vi in inside_v:
        co = me.vertices[vi].co
        fw = _gauss(co.x, co.y, _WOODLAND_ZONES)
        fe = _gauss(co.x, co.y, _DRY_ZONES)
        c = [base[k] + (shade[k] - base[k]) * 0.72 * fw for k in range(3)]
        c = [c[k] + (earth[k] - c[k]) * 0.78 * fe for k in range(3)]
        vcol[vi] = (c[0], c[1], c[2], 1.0)
    for lp in me.loops:
        if lp.vertex_index in vcol:
            attr.data[lp.index].color_srgb = vcol[lp.vertex_index]
    return len(inside_v)


def _add_ground_details(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    colliders: list[tuple[tuple[float, float, float, float], list[list[tuple[float, float]]]]],
) -> int:
    tris = 0
    c_ochre = srgb_hex_to_linear_rgba("#C3A682")
    c_red_earth = srgb_hex_to_linear_rgba("#C4A582")
    c_sandy = srgb_hex_to_linear_rgba("#C8B092")
    c_concrete = srgb_hex_to_linear_rgba("#C6C0B5")
    c_lawn = srgb_hex_to_linear_rgba("#5F8745")
    c_bed_dark = srgb_hex_to_linear_rgba("#9B7F60")
    c_crop_a = srgb_hex_to_linear_rgba("#5E8E3D")
    c_crop_b = srgb_hex_to_linear_rgba("#6C9846")
    c_olive_bed = srgb_hex_to_linear_rgba("#8A8B4E")

    def _keep_clear(ring: list[tuple[float, float]], margin: float = 0.8) -> None:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        colliders.append(((min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin), [ring]))

    # 1. Adithi East ochre yard apron strictly inside compound wall (uniform grid -> no shading crease)
    adithi_east_quad = [
        (-146.5, 476.0), (-116.2, 478.6), (-113.8, 504.0),
        (-112.8, 528.0), (-113.8, 555.6), (-145.5, 556.8),
    ]
    tris += _drape_polygon(bm, col, terrain, adithi_east_quad, 0.08, c_ochre)
    court_ring = _rect_ring(-127.0, 534.0, 17.5, 11.5, 2.5)
    tris += _drape_polygon(bm, col, terrain, court_ring, 0.13, c_concrete)
    _add_court_lines(bm, col, terrain, -127.0, 534.0, 17.5, 11.5, 2.5, 0.155)
    _keep_clear(court_ring, 1.8)
    tris += _drape_polygon(bm, col, terrain, _rect_ring(-139.5, 539.5, 8.6, 4.6, 2.5), 0.11, c_lawn)
    lower_pad = _rect_ring(-122.4, 500.0, 9.2, 9.2, 2.5)
    tris += _drape_polygon(bm, col, terrain, lower_pad, 0.12, c_concrete)
    _keep_clear(lower_pad, 1.4)

    # Short gravel spur out of Adithi East gate to way/85242111
    _drape_strip(
        bm, col, terrain,
        [(-112.5, 524.8), (-104.5, 525.2), (-96.8, 525.6)],
        half_w=1.8, lift_mid=0.095, hex_mid="#BCA07E",
    )

    sw_entry = _rect_ring(-232.0, 496.5, 17.0, 8.5, 3.0)
    tris += _drape_polygon(bm, col, terrain, sw_entry, 0.10, c_concrete)
    tris += _drape_polygon(bm, col, terrain, _rect_ring(-232.0, 496.5, 10.0, 4.4, 3.0), 0.125, c_lawn)
    _keep_clear(sw_entry, 1.0)

    # 2. Softer warm laterite/gravel overlay strictly between road junctions north of Adithi
    _drape_strip(
        bm, col, terrain,
        [(-301.8, 556.8), (-235.0, 562.8), (-165.0, 569.2), (-103.5, 574.8)],
        half_w=2.35, lift_mid=0.31, hex_mid="#B8936C", hex_edge="#9E7E5B",
        shoulder_w=0.25, lift_edge=0.14,
    )

    # 3. Wide stone-paved east sidewalk hugging the EXACT East curb of way/380702781 along AB-3
    _drape_strip(
        bm, col, terrain,
        [(-242.26, 376.94), (-248.47, 395.95), (-254.68, 414.96)],
        half_w=1.18, lift_mid=0.25, hex_mid="#C2BCB0", hex_edge="#8E8980",
        shoulder_w=0.18, lift_edge=0.15,
    )

    # 4. Bare sandy-tan clearing directly south of AB-3 (softer tone matching pool_ab3_sat.jpg)
    clearing = [
        (-312.0, 326.0), (-302.0, 320.0), (-282.0, 316.5), (-262.0, 317.5),
        (-250.5, 323.0), (-248.5, 336.5), (-256.5, 349.0), (-278.0, 350.5),
        (-302.0, 348.5), (-313.5, 339.0),
    ]
    tris += _drape_polygon(bm, col, terrain, clearing, 0.085, c_red_earth)
    _keep_clear(clearing, 1.0)

    # 5. Cultivated banana / orchard plots SW of AB-3 & clear west of IT Canteen (shared grid -> zero z-fighting)
    orchard_pads = (
        (-344.0, 316.0, 24.0, 21.0, 2.0, c_olive_bed),
        (-320.0, 306.0, 18.0, 25.0, 2.0, c_crop_a),
        (-330.0, 272.0, 16.0, 22.0, 2.0, c_crop_b),
        (-356.0, 264.0, 22.0, 28.0, 2.0, c_olive_bed),
    )
    for ox, oy, olx, oly, orot, base_c in orchard_pads:
        rot = math.radians(orot)
        hx, hy = olx * 0.5, oly * 0.5
        nx_g, ny_g = 4, 9
        u_stops = [-hx + olx * i / nx_g for i in range(nx_g + 1)]
        v_stops = [-hy + oly * j / ny_g for j in range(ny_g + 1)]
        grid_v = [
            [
                bm.verts.new((*local_to_world_2d(ox, oy, u, v, rot), terrain.sample(*local_to_world_2d(ox, oy, u, v, rot)) + 0.12))
                for v in v_stops
            ]
            for u in u_stops
        ]
        for i in range(nx_g):
            for j in range(ny_g):
                row_col = (base_c if (j // 2) % 2 == 0 else c_crop_a) if (j % 2 == 1) else c_bed_dark
                add_quad_vc(bm, col, grid_v[i][j], grid_v[i + 1][j], grid_v[i + 1][j + 1], grid_v[i][j + 1], row_col)
                tris += 2
        _keep_clear(_rect_ring(ox, oy, olx, oly, orot), 1.4)

    # 6. Sandy service clearing strictly WEST of way/85242111 east of Swimming Pool + path to Adithi SE gate
    pool_apron = [
        (-153.0, 412.0), (-142.0, 413.0), (-133.0, 434.0), (-124.0, 456.0),
        (-132.0, 464.0), (-150.0, 460.0), (-155.0, 434.0),
    ]
    tris += _drape_polygon(bm, col, terrain, pool_apron, 0.08, c_sandy)
    _keep_clear(pool_apron, 0.8)
    _drape_strip(
        bm, col, terrain,
        [(-136.0, 458.0), (-130.0, 467.0), (-126.3, 474.7), (-125.0, 481.0)],
        half_w=1.25, lift_mid=0.095, hex_mid="#C2A786",
    )

    # 7. NW foothill muted earth apron + continuous dirt trail to Adithi road + villa lane clear of sheds/annex
    foothill_apron = _rect_ring(-390.0, 622.0, 36.0, 23.0, 0.0)
    tris += _drape_polygon(bm, col, terrain, foothill_apron, 0.08, srgb_hex_to_linear_rgba("#BEA07C"))
    _drape_strip(
        bm, col, terrain,
        [(-303.5, 556.8), (-314.0, 568.0), (-323.0, 594.0), (-344.0, 614.0), (-372.0, 622.0)],
        half_w=1.3, lift_mid=0.095, hex_mid="#B8936C",
    )
    _drape_strip(
        bm, col, terrain,
        [(-256.0, 605.5), (-224.0, 608.0), (-208.0, 609.0), (-168.0, 611.5), (-126.0, 614.0)],
        half_w=1.45, lift_mid=0.095, hex_mid="#BEB09A",
    )
    return tris


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    colliders = context["solid_colliders"]
    hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])

    # 1. Structures + Adithi perimeter walls + AB-3 East front props (STATIC_Build_* skips zz_tidy_site tucking)
    bm_b = bmesh.new()
    col_b = bm_b.loops.layers.color.new("Color")
    rings = build_nw_structures(bm_b, col_b, terrain)
    bm_b.normal_update()
    mesh_b = bpy.data.meshes.new("STATIC_Build_NWPrecinct")
    bm_b.to_mesh(mesh_b)
    bm_b.free()
    mesh_b.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("STATIC_Build_NWPrecinct", mesh_b))

    for ring in rings:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        colliders.append(((min(xs) - 2.0, min(ys) - 2.0, max(xs) + 2.0, max(ys) + 2.0), [ring]))

    # 2. Ground cover: Adithi East yard/court, orchard beds, red-earth clearing, Pool sandy apron, tracks
    bm_g = bmesh.new()
    col_g = bm_g.loops.layers.color.new("Color")
    ground_tris = _add_ground_details(bm_g, col_g, terrain, colliders)
    bm_g.normal_update()
    mesh_g = bpy.data.meshes.new("GROUND_NWPrecinct")
    bm_g.to_mesh(mesh_g)
    bm_g.free()
    mesh_g.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_NWPrecinct", mesh_g))

    # 3. Re-tint TERRAIN_Campus strictly inside NW_HIGHLIGHT_RING (removes pale beige halos)
    n_retinted = _tint_nw_terrain()

    # 4. Add modest, well-spaced satellite-matched trees inside NW_HIGHLIGHT_RING
    for idx, (tx, ty, ttype, sc) in enumerate(NW_HAND_TREES):
        hand_trees.append((tx, ty, ttype, sc, idx % 4))

    print(
        f"  NW precinct: {len(rings)} structures/sheds + Adithi walls + AB-3 props, "
        f"{ground_tris} ground tris, {n_retinted} terrain verts re-tinted, {len(NW_HAND_TREES)} hand-placed trees"
    )
