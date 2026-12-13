"""Amrita Guest House East Front Garden & Forecourt Plaza (2026 Ettimadai layout).

Built directly from the owner's 2026 front-garden photos, `pipeline/refs/guest_house_sat.jpg`,
`pipeline/refs/guest_house_irl.jpg`, and P4Panorama 360 views:
- Wide square-tiled foreground plaza on the East (`X in [-138.8, -127.0]`) + North parking court.
- Two terraced manicured emerald lawns (Lower East & Upper West) whose curved boundaries follow
  the inside of `way/546394552`/`553` with >= 3.2m driveway clearance, retained by low red-brick walls.
- Central axial stepped stone walkway aligned dead-center onto the rotunda & portico (`Y = -138.4`),
  with two flights of granite steps, concrete curbs, capped cream balustrade piers, and upper landing
  with carved dark-granite Tulasi pedestal.
- Iconic twin rows of 10 tall slender Araucaria (Cook pine) conifers flanking the central walk.
- South lawn multi-tiered green fountain basin with water & spray + North symmetrical garden bed
  + 6 black heritage lamp posts on cream/terracotta masonry pedestals.
- Controlled `tree_zones` entry replacing scattered generic blobs inside the Guest House precinct
  (placing 1 large mature shade tree inside the North Courtyard + framing perimeter canopy trees,
  and clearing stray palms clipping the Annexe east porte-cochere).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from hero_models.geom_helpers import add_box_vc, add_cylinder_vc, add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

# 2026 Front Garden Palette (linear RGBA via srgb_hex_to_linear_rgba for mat_body)
_PLAZA_TILE = "#B8B9B4"
_PLAZA_GROUT = "#838683"
_PARKING_CONCRETE = "#BEB9AE"
_WALKWAY_STONE = "#C9CAC6"
_WALKWAY_CURB = "#E7E3DA"
_PIER_CREAM = "#F1ECE3"
_BRICK_WALL = "#8E4332"
_BRICK_COPING = "#AA5843"
_LAWN_LOWER = "#5A9937"
_LAWN_UPPER = "#64A53E"
_FOUNTAIN_GREEN = "#3D6E47"
_FOUNTAIN_WATER = "#5FAAC7"
_FOUNTAIN_SPRAY = "#F3F7F9"
_GRANITE_DARK = "#4E5257"
_LAMP_POST = "#24282D"
_LAMP_GLOW = "#F6E9C8"
_TERRACOTTA_BAND = "#B95641"
_PINE_TRUNK = "#4E3B2B"
_PINE_DARK = "#2E5430"
_PINE_MID = "#3C6B3E"
_SHRUB_GREEN = "#4C8732"
_FLOWER_CORAL = "#E06353"
_FLOWER_GOLD = "#ECC444"

# Precinct ring clearing random scattered trees (`X in [-214, -125], Y in [-171, -95]`)
_GARDEN_CLEAR_RING: list[tuple[float, float]] = [
    (-214.0, -170.5),
    (-125.0, -170.5),
    (-125.0, -95.0),
    (-214.0, -95.0),
]

# Extra small ring clearing stray trees inside/touching the Annexe east porte-cochere
_ANNEXE_PORCH_CLEAR_RING: list[tuple[float, float]] = [
    (-192.0, -85.5),
    (-181.5, -85.5),
    (-181.5, -69.5),
    (-192.0, -69.5),
]

# Controlled instanced trees around the Guest House precinct:
# (x, y, type [0=palm, 1=canopy], scale, shade)
_CONTROLLED_TREES: tuple[tuple[float, float, int, float, int], ...] = (
    # Large mature shade tree inside the Guest House North Courtyard rising above 2-storey eaves (satellite)
    (-193.2, -125.2, 1, 1.95, 5),
    # Framing perimeter shade trees along South, North, and East edges (clear of axial vista & driveway)
    (-167.0, -169.5, 1, 1.05, 1),
    (-156.0, -169.8, 1, 1.12, 0),
    (-144.0, -169.5, 1, 1.08, 2),
    (-132.5, -166.5, 1, 1.05, 1),
    (-129.5, -156.5, 1, 1.10, 0),
    (-128.5, -121.0, 1, 1.15, 1),
    (-133.5, -108.5, 1, 1.05, 2),
    (-170.0, -102.0, 1, 1.05, 0),
    (-180.0, -103.5, 1, 1.15, 1),
    (-192.0, -102.5, 1, 1.05, 0),
    (-206.0, -104.0, 1, 1.10, 1),
    (-211.0, -165.0, 1, 1.05, 2),
)

# Axial geometry constants (aligned dead-center onto `_ROTUNDA_XY` & East Portico `Y = -138.4`)
_AXIS_Y = -138.4
_WALK_HALF_W = 1.85
_EAST_X = -138.8
_MID_X = -154.0


def _rgba(hex_col: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(hex_col)


def _draped_rect_box(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    lift: float,
    top_rgba: tuple[float, float, float, float],
    side_rgba: tuple[float, float, float, float],
    nx: int = 4,
    ny: int = 4,
    skirt_depth: float = 0.55,
) -> None:
    """Terrain-following subdivided slab with vertical side skirts."""
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    grid: list[list[bmesh.types.BMVert]] = []
    for x in xs:
        col_v = []
        for y in ys:
            col_v.append(bm.verts.new((x, y, terrain.sample(x, y) + lift)))
        grid.append(col_v)
    for i in range(nx):
        for j in range(ny):
            add_quad_vc(bm, col, grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1], top_rgba)

    def _skirt_edge(edge_verts: list[bmesh.types.BMVert]) -> None:
        bot = [bm.verts.new((v.co.x, v.co.y, v.co.z - skirt_depth)) for v in edge_verts]
        for k in range(len(edge_verts) - 1):
            add_quad_vc(bm, col, bot[k], bot[k + 1], edge_verts[k + 1], edge_verts[k], side_rgba)

    _skirt_edge([grid[i][0] for i in range(nx + 1)])
    _skirt_edge([grid[nx][j] for j in range(ny + 1)])
    _skirt_edge([grid[i][ny] for i in range(nx, -1, -1)])
    _skirt_edge([grid[0][j] for j in range(ny, -1, -1)])


def _draped_polygon_box(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    ring_ccw: list[tuple[float, float]],
    lift: float,
    top_rgba: tuple[float, float, float, float],
    side_rgba: tuple[float, float, float, float],
    skirt_depth: float = 0.70,
    max_edge_m: float = 7.0,
) -> None:
    """Tessellate a curved CCW polygon, subdivide long edges for terrain slope, and add vertical perimeter skirts."""
    tris = tessellate_polygon([[Vector((x, y, 0.0)) for x, y in ring_ccw]])

    def _emit_tri(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> None:
        edges = ((a, b, c), (b, c, a), (c, a, b))
        for p, q, r in edges:
            if math.dist(p, q) > max_edge_m:
                mid = (0.5 * (p[0] + q[0]), 0.5 * (p[1] + q[1]))
                _emit_tri(p, mid, r)
                _emit_tri(mid, q, r)
                return
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
            b, c = c, b
        va = bm.verts.new((a[0], a[1], terrain.sample(a[0], a[1]) + lift))
        vb = bm.verts.new((b[0], b[1], terrain.sample(b[0], b[1]) + lift))
        vc = bm.verts.new((c[0], c[1], terrain.sample(c[0], c[1]) + lift))
        add_tri_vc(bm, col, (va, vb, vc), top_rgba)

    for i, j, k in tris:
        _emit_tri(ring_ccw[i], ring_ccw[j], ring_ccw[k])

    # Vertical perimeter skirts around polygon ring
    for p0, p1 in zip(ring_ccw, ring_ccw[1:] + ring_ccw[:1]):
        n_seg = max(1, int(math.ceil(math.dist(p0, p1) / 5.0)))
        for s in range(n_seg):
            t0, t1 = s / n_seg, (s + 1) / n_seg
            ax, ay = p0[0] + (p1[0] - p0[0]) * t0, p0[1] + (p1[1] - p0[1]) * t0
            bx, by = p0[0] + (p1[0] - p0[0]) * t1, p0[1] + (p1[1] - p0[1]) * t1
            za = terrain.sample(ax, ay) + lift
            zb = terrain.sample(bx, by) + lift
            va0 = bm.verts.new((ax, ay, za - skirt_depth))
            vb0 = bm.verts.new((bx, by, zb - skirt_depth))
            vb1 = bm.verts.new((bx, by, zb))
            va1 = bm.verts.new((ax, ay, za))
            add_quad_vc(bm, col, va0, vb0, vb1, va1, side_rgba)


def _retaining_wall_poly(
    bm: bmesh.types.BMesh,
    col: Any,
    terrain: Any,
    pts: list[tuple[float, float]],
    half_t: float,
    z_bot_off: float,
    z_top_off: float,
) -> None:
    """Low red-brick retaining wall with brick coping following a polyline and terrain slope."""
    brick = _rgba(_BRICK_WALL)
    coping = _rgba(_BRICK_COPING)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dist = math.hypot(x1 - x0, y1 - y0)
        if dist < 0.2:
            continue
        segs = max(1, int(math.ceil(dist / 5.5)))
        ang = math.atan2(y1 - y0, x1 - x0)
        for k in range(segs):
            t0, t1 = k / segs, (k + 1) / segs
            ax, ay = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
            bx, by = x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1
            mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
            zm = 0.5 * (terrain.sample(ax, ay) + terrain.sample(bx, by))
            seg_hl = 0.5 * math.hypot(bx - ax, by - ay) + 0.03
            add_box_vc(bm, col, mx, my, zm + z_bot_off, zm + z_top_off - 0.08, seg_hl, half_t, brick, brick, rot_rad=ang)
            add_box_vc(bm, col, mx, my, zm + z_top_off - 0.08, zm + z_top_off, seg_hl, half_t + 0.04, coping, coping, rot_rad=ang)


def _step_flight(
    bm: bmesh.types.BMesh,
    col: Any,
    x_east: float,
    x_west: float,
    y_center: float,
    half_w: float,
    z_low: float,
    z_high: float,
    n_steps: int = 5,
) -> None:
    """Wide grey stone step flight rising East -> West with cream curb cheek walls."""
    stone = _rgba(_WALKWAY_STONE)
    curb = _rgba(_WALKWAY_CURB)
    dx = (x_east - x_west) / n_steps
    dz = (z_high - z_low) / n_steps
    for s in range(n_steps):
        sx1 = x_east - s * dx
        sx0 = sx1 - dx
        sz = z_low + (s + 1) * dz
        add_box_vc(bm, col, 0.5 * (sx0 + sx1), y_center, z_low - 0.35, sz, 0.5 * abs(dx) + 0.02, half_w, stone, stone)
    for side in (-1.0, 1.0):
        cy = y_center + side * (half_w + 0.20)
        add_box_vc(bm, col, 0.5 * (x_east + x_west), cy, z_low - 0.35, z_high + 0.12, 0.5 * abs(x_east - x_west), 0.20, curb, curb)


def _balustrade_pier(bm: bmesh.types.BMesh, col: Any, x: float, y: float, z_base: float) -> None:
    """Square cream stone pier with stepped cap flanking axial walkway steps."""
    cream = _rgba(_PIER_CREAM)
    brick = _rgba(_BRICK_COPING)
    add_box_vc(bm, col, x, y, z_base - 0.25, z_base + 0.95, 0.32, 0.32, cream, cream)
    add_box_vc(bm, col, x, y, z_base + 0.95, z_base + 1.12, 0.38, 0.38, brick, cream)


def _araucaria_pine(bm: bmesh.types.BMesh, col: Any, x: float, y: float, z0: float, height: float) -> None:
    """Iconic tall slender columnar Araucaria (Cook pine) with 6 conical evergreen whorl tiers."""
    trunk = _rgba(_PINE_TRUNK)
    dark = _rgba(_PINE_DARK)
    mid = _rgba(_PINE_MID)
    add_cylinder_vc(bm, col, x, y, z0 - 0.2, z0 + height * 0.92, 0.22, 0.08, 5, trunk)
    n_tiers = 6
    z_start = z0 + 3.5
    span = height - 3.5
    for t in range(n_tiers):
        frac = t / n_tiers
        tz0 = z_start + frac * span * 0.84
        tz1 = tz0 + span * 0.27
        rad = (1.0 - 0.72 * frac) * (height * 0.092)
        shade = dark if t % 2 == 0 else mid
        add_cylinder_vc(bm, col, x, y, tz0, tz1, rad, max(0.05, rad * 0.16), 6, shade, shade, emit_bottom=True)


def _heritage_lamp_post(bm: bmesh.types.BMesh, col: Any, x: float, y: float, z0: float) -> None:
    """Black Victorian-style lamp post atop a cream masonry pedestal with terracotta inset."""
    cream = _rgba(_PIER_CREAM)
    terra = _rgba(_TERRACOTTA_BAND)
    post = _rgba(_LAMP_POST)
    glow = _rgba(_LAMP_GLOW)
    add_box_vc(bm, col, x, y, z0 - 0.25, z0 + 0.65, 0.30, 0.30, cream, cream)
    add_box_vc(bm, col, x, y, z0 + 0.25, z0 + 0.50, 0.31, 0.31, terra, terra)
    add_cylinder_vc(bm, col, x, y, z0 + 0.65, z0 + 3.05, 0.07, 0.05, 5, post)
    add_cylinder_vc(bm, col, x, y, z0 + 3.05, z0 + 3.45, 0.16, 0.24, 6, glow, post)
    add_cylinder_vc(bm, col, x, y, z0 + 3.45, z0 + 3.68, 0.27, 0.02, 6, post)


def _south_fountain(bm: bmesh.types.BMesh, col: Any, cx: float, cy: float, z0: float) -> None:
    """Multi-tiered green circular fountain basin with bright water and central spray column."""
    green = _rgba(_FOUNTAIN_GREEN)
    water = _rgba(_FOUNTAIN_WATER)
    spray = _rgba(_FOUNTAIN_SPRAY)
    hedge = _rgba(_SHRUB_GREEN)
    add_cylinder_vc(bm, col, cx, cy, z0 - 0.15, z0 + 0.48, 3.25, 3.25, 12, green, water)
    add_cylinder_vc(bm, col, cx, cy, z0 - 0.15, z0 + 0.54, 3.40, 3.32, 12, green, green)
    add_cylinder_vc(bm, col, cx, cy, z0 + 0.42, z0 + 0.49, 2.90, 2.90, 12, water, water)
    add_cylinder_vc(bm, col, cx, cy, z0 + 0.48, z0 + 1.25, 0.38, 0.28, 8, green, green)
    add_cylinder_vc(bm, col, cx, cy, z0 + 1.25, z0 + 1.48, 1.05, 1.15, 10, green, water)
    add_cylinder_vc(bm, col, cx, cy, z0 + 1.48, z0 + 2.35, 0.18, 0.42, 6, spray, spray)
    for ang in (0.78, 2.35, 3.92, 5.49):
        sx, sy = cx + 3.85 * math.cos(ang), cy + 3.85 * math.sin(ang)
        add_cylinder_vc(bm, col, sx, sy, z0 - 0.1, z0 + 0.55, 0.52, 0.28, 6, hedge, hedge)


def _north_ornamental_bed(bm: bmesh.types.BMesh, col: Any, cx: float, cy: float, z0: float) -> None:
    """Symmetrical circular stone-edged planter bed on the north lawn."""
    curb = _rgba(_WALKWAY_CURB)
    hedge = _rgba(_SHRUB_GREEN)
    coral = _rgba(_FLOWER_CORAL)
    gold = _rgba(_FLOWER_GOLD)
    add_cylinder_vc(bm, col, cx, cy, z0 - 0.15, z0 + 0.35, 3.05, 3.05, 12, curb, hedge)
    add_cylinder_vc(bm, col, cx, cy, z0 + 0.35, z0 + 0.72, 2.25, 1.65, 10, hedge, hedge)
    add_cylinder_vc(bm, col, cx, cy, z0 + 0.72, z0 + 1.15, 0.95, 0.45, 8, coral, gold)


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")

    # 1. East Foreground Square-Tiled Plaza (centered on `_AXIS_Y = -138.4`, clear of N/S road bends)
    _draped_rect_box(
        bm, col, terrain, -138.8, -127.0, -148.5, -128.3,
        0.285, _rgba(_PLAZA_TILE), _rgba(_PLAZA_GROUT), nx=5, ny=6, skirt_depth=0.55,
    )
    grout = _rgba(_PLAZA_GROUT)
    for gx in (-136.8, -134.8, -132.8, -130.8, -128.8):
        _draped_rect_box(bm, col, terrain, gx - 0.04, gx + 0.04, -148.4, -128.4, 0.296, grout, grout, nx=1, ny=4, skirt_depth=0.05)
    for gy in (-146.0, -143.5, -141.0, -138.4, -135.8, -133.3, -130.8):
        _draped_rect_box(bm, col, terrain, -138.7, -127.1, gy - 0.04, gy + 0.04, 0.296, grout, grout, nx=4, ny=1, skirt_depth=0.05)

    # 2. North Paved Parking Court (cleanly north of `way/546394553` centerline Y ~ -102.3)
    _draped_rect_box(
        bm, col, terrain, -161.0, -139.0, -98.8, -92.5,
        0.275, _rgba(_PARKING_CONCRETE), _rgba(_PLAZA_GROUT), nx=5, ny=2, skirt_depth=0.5,
    )

    # 3. Curved Terraced Manicured Lawns (cleanly >= 3.2m inside `way/546394552` & `way/546394553` loop)
    lower_lawn = _rgba(_LAWN_LOWER)
    upper_lawn = _rgba(_LAWN_UPPER)
    brick_side = _rgba(_BRICK_WALL)

    # Lower East Terraces (X from `_MID_X = -154.0` to `_EAST_X = -138.8`)
    lower_south_ring = [
        (-154.0, -169.0), (-145.5, -169.2), (-139.5, -168.4), (-138.8, -165.0),
        (-138.8, _AXIS_Y - _WALK_HALF_W), (-154.0, _AXIS_Y - _WALK_HALF_W),
    ]
    lower_north_ring = [
        (-154.0, _AXIS_Y + _WALK_HALF_W), (-138.8, _AXIS_Y + _WALK_HALF_W),
        (-138.8, -108.0), (-139.8, -106.2), (-148.5, -106.4), (-154.0, -107.0),
    ]
    for ring in (lower_south_ring, lower_north_ring):
        _draped_polygon_box(bm, col, terrain, ring, 0.52, lower_lawn, brick_side, skirt_depth=0.65)

    # Upper West Terraces (X from curved driveway-safe inner arc to `_MID_X = -154.0`)
    upper_south_ring = [
        (-159.0, -166.8), (-154.0, -169.0), (-154.0, _AXIS_Y - _WALK_HALF_W),
        (-168.8, _AXIS_Y - _WALK_HALF_W), (-168.8, -145.5), (-166.5, -153.5), (-163.0, -161.0),
    ]
    upper_north_ring = [
        (-168.8, _AXIS_Y + _WALK_HALF_W), (-154.0, _AXIS_Y + _WALK_HALF_W),
        (-154.0, -107.0), (-160.8, -107.6), (-164.6, -111.8), (-167.8, -118.2), (-169.2, -125.0),
        (-169.0, -131.5),
    ]
    for ring in (upper_south_ring, upper_north_ring):
        _draped_polygon_box(bm, col, terrain, ring, 0.94, upper_lawn, brick_side, skirt_depth=0.80)

    # 4. Low Red-Brick Retaining Walls along East edge, Mid-terrace step, and West curved driveway edge
    _retaining_wall_poly(bm, col, terrain, [(-138.8, -165.0), (-138.8, _AXIS_Y - 2.1)], 0.16, 0.15, 0.62)
    _retaining_wall_poly(bm, col, terrain, [(-138.8, _AXIS_Y + 2.1), (-138.8, -108.0)], 0.16, 0.15, 0.62)
    _retaining_wall_poly(bm, col, terrain, [(-154.0, -168.8), (-154.0, _AXIS_Y - 2.1)], 0.18, 0.42, 1.04)
    _retaining_wall_poly(bm, col, terrain, [(-154.0, _AXIS_Y + 2.1), (-154.0, -107.2)], 0.18, 0.42, 1.04)
    _retaining_wall_poly(
        bm, col, terrain,
        [(-159.0, -166.8), (-163.0, -161.0), (-166.5, -153.5), (-168.8, -145.5), (-168.8, _AXIS_Y - 2.1)],
        0.15, 0.20, 1.00,
    )
    _retaining_wall_poly(
        bm, col, terrain,
        [(-168.8, _AXIS_Y + 2.1), (-169.0, -131.5), (-169.2, -125.0), (-167.8, -118.2), (-164.6, -111.8), (-160.8, -107.6)],
        0.15, 0.20, 1.00,
    )

    # 5. Central Axial Stepped Stone Walkway (`Y = -138.4`, `X = -138.8 -> -171.6`)
    stone = _rgba(_WALKWAY_STONE)
    curb = _rgba(_WALKWAY_CURB)
    z_e = terrain.sample(-138.8, _AXIS_Y) + 0.285
    z_l = terrain.sample(-146.0, _AXIS_Y) + 0.54
    _step_flight(bm, col, -138.8, -141.0, _AXIS_Y, _WALK_HALF_W, z_e, z_l, n_steps=4)
    _draped_rect_box(bm, col, terrain, -154.0, -141.0, _AXIS_Y - _WALK_HALF_W, _AXIS_Y + _WALK_HALF_W, 0.54, stone, curb, nx=4, ny=2, skirt_depth=0.5)
    z_u = terrain.sample(-161.0, _AXIS_Y) + 0.96
    _step_flight(bm, col, -154.0, -156.6, _AXIS_Y, _WALK_HALF_W, z_l, z_u, n_steps=5)
    _draped_rect_box(bm, col, terrain, -167.2, -156.6, _AXIS_Y - _WALK_HALF_W, _AXIS_Y + _WALK_HALF_W, 0.96, stone, curb, nx=4, ny=2, skirt_depth=0.7)
    z_drv = terrain.sample(-172.0, _AXIS_Y) + 0.265
    _step_flight(bm, col, -169.6, -167.2, _AXIS_Y, 2.1, z_drv, z_u, n_steps=4)
    # Flat upper tiled landing (`X in [-172.2, -169.6]`, strictly west of step flight) & Tulasi pedestal
    _draped_rect_box(bm, col, terrain, -172.2, -169.6, _AXIS_Y - 4.2, _AXIS_Y + 4.2, 0.275, _rgba(_PLAZA_TILE), curb, nx=2, ny=3, skirt_depth=0.45)
    t_z = terrain.sample(-170.9, _AXIS_Y) + 0.275
    add_box_vc(bm, col, -170.9, _AXIS_Y, t_z - 0.1, t_z + 0.78, 0.48, 0.48, _rgba(_GRANITE_DARK), _rgba(_PLAZA_TILE))
    add_cylinder_vc(bm, col, -170.9, _AXIS_Y, t_z + 0.78, t_z + 1.32, 0.38, 0.18, 6, _rgba(_SHRUB_GREEN), _rgba(_SHRUB_GREEN))

    # Capped cream balustrade piers flanking the walkway step entrances
    for px, dz in ((-138.9, 0.29), (-154.1, 0.55), (-167.1, 0.95)):
        for sy in (_AXIS_Y - 2.15, _AXIS_Y + 2.15):
            _balustrade_pier(bm, col, px, sy, terrain.sample(px, sy) + dz)

    # 6. Iconic 2026 Twin Rows of Tall Slender Araucaria (Cook Pine) Trees
    pine_xs = (-142.4, -148.2, -154.2, -160.2, -165.8)
    pine_heights = (13.6, 15.4, 14.2, 16.0, 13.0)
    for idx, (px, ph) in enumerate(zip(pine_xs, pine_heights)):
        for row_idx, py in enumerate((_AXIS_Y + 4.55, _AXIS_Y - 4.55)):
            z_off = 0.52 if px > -154.0 else 0.94
            h_var = ph + (0.6 if (idx + row_idx) % 2 == 0 else -0.5)
            _araucaria_pine(bm, col, px, py, terrain.sample(px, py) + z_off, h_var)

    # 7. South Lawn Fountain + North Symmetrical Garden Bed (centered symmetrically around _AXIS_Y = -138.4)
    _south_fountain(bm, col, -148.5, _AXIS_Y - 15.2, terrain.sample(-148.5, _AXIS_Y - 15.2) + 0.52)
    _north_ornamental_bed(bm, col, -148.5, _AXIS_Y + 15.2, terrain.sample(-148.5, _AXIS_Y + 15.2) + 0.52)

    # 8. Heritage Lamp Posts on Cream Pedestals (symmetric around _AXIS_Y = -138.4)
    for lx, ly, z_off in (
        (-139.8, _AXIS_Y + 9.2, 0.52),
        (-139.8, _AXIS_Y - 9.2, 0.52),
        (-154.8, _AXIS_Y + 6.8, 0.94),
        (-154.8, _AXIS_Y - 6.8, 0.94),
        (-168.8, _AXIS_Y + 6.4, 0.275),
        (-168.8, _AXIS_Y - 6.4, 0.275),
    ):
        _heritage_lamp_post(bm, col, lx, ly, terrain.sample(lx, ly) + z_off)

    # Emit single batched mesh on mat_body
    bm.normal_update()
    mesh = bpy.data.meshes.new("SITE_guest_house_garden")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_body"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))

    # 9. Replace scattered random tree blobs inside the Guest House precinct & Annexe porch
    zones = context.setdefault("tree_zones", [])
    zones.append({"ring": _GARDEN_CLEAR_RING, "trees": list(_CONTROLLED_TREES)})
    zones.append({"ring": _ANNEXE_PORCH_CLEAR_RING, "trees": []})
    print("  Guest House garden: curved terraced lawns, axial steps, 10 Araucaria pines, fountain & forecourt built")
