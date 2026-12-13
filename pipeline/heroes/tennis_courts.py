"""Modular hero: the twin floodlit tennis courts south of the hostels, west of AB-1 (OSM `way/380925362`).

References:
  - `pipeline/refs/tennis_marked_map.webp`: the user's markup of the site (red) and the two courts (blue).
  - `pipeline/refs/tennis_irl_day_court.webp`, `tennis_irl_night_fence.jpg`, `tennis_irl_night_lights.jpg`:
    the user's own photos.
  - `pipeline/refs/tennis_courts_sat.jpg`: Esri imagery (older, pre-resurfacing), which confirms the enclosure
    position and that the two courts run north-south side by side.

What the photos show:
  - Two hard courts side by side, long axis north-south, nets parallel: blue playing area bounded by the
    white doubles lines, inside a green acrylic surround.
  - The enclosure is a dark-green chain-link fence (~4 m) on dark-green posts, standing on a low
    green-painted wall.
  - Tall slender light-grey floodlight poles with single LED heads along the side fences and in the gap
    between the courts.

The OSM polygon replaced here is excluded in `overrides.json`. Opaque parts go into two small objects
(`GROUND_TennisCourts`, `STATIC_HeroAccents_TennisGarden`, see GROUND_OBJ below) so Draco keeps them precise.
The see-through chain-link mesh is its own `GROUND_TennisFence` object with an alpha-blended material:
the web app only lets `STATIC_HeroAccents*` cast shadows, and three.js shadows ignore opacity, so keeping
the panels separate stops them throwing a solid shadow over the courts.

Flicker rules (each was a cause of the courts "blinking" while the camera moved):
  - No stacked coplanar layers: the floor is one layer, with lines and courts cut into it.
  - No coincident back-to-back faces (the material is double-sided): the wall has real thickness, the
    rail is a solid bar and the net is a single layer.
  - Parts that meet are overlapped (they start below the floor or end inside the next part), so no seam can open.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models.geom_helpers import add_box_vc, add_cylinder_vc, add_quad_vc, srgb_hex_to_linear_rgba

REPLACED_OSM_SPORTS_IDS: tuple[str, ...] = ("way/380925362",)

# Enclosure frame taken from the OSM polygon (local metres, +x east, +y north): the polygon's east-west edges
# are rotated ~4.2 deg counter-clockwise from the x axis.
CENTER_XY = (124.4, -349.3)
ROT_DEG = 4.2
ENC_HW = 17.6  # half width across the two courts (u, east)
ENC_HL = 17.6  # half length along the courts (v, north)

# ITF doubles court: 10.97 x 23.77 m, singles 8.23 m, service line 6.40 m from the net, net posts 0.914 m out.
COURT_HW = 10.97 / 2
COURT_HL = 23.77 / 2
SINGLES_HW = 8.23 / 2
SERVICE_V = 6.40
NET_POST_U = COURT_HW + 0.914
COURT_CENTERS_U = (-8.0, 8.0)

C_SURROUND = "#82BA67"   # light green acrylic run-off (photos; vertex colours render darker, so lighter here)
C_COURT = "#4C84C6"      # mid acrylic blue playing area (photos)
C_LINE = "#F4F3EE"
C_WALL = "#2E6B3A"       # low green wall under the fence
C_WALL_CAP = "#3B7A47"
C_POST = "#2A5A36"       # dark-green fence posts and rail
C_CHAINLINK = "#1E4A2C"  # chain-link mesh tint
CHAINLINK_ALPHA = 0.35
C_NET = "#3E4549"        # dark net mesh (photos), white headband above it
C_LIGHT_POLE = "#C9CCCF"
C_LAMP_HOUSING = "#5E6368"
C_LAMP = "#FFF6DA"

LINE_W = 0.1          # ITF allows 5-10 cm; 10 cm keeps the lines legible (no sub-pixel shimmer) at map distances
CENTRE_MARK_L = 0.10  # centre marks on the baselines
WALL_H = 0.9
WALL_T = 0.2          # the low wall is a real 20 cm wall (outer face, inner face, cap), never two coincident faces
FENCE_H = 4.2
RAIL_H = 0.12
RAIL_T = 0.08
FENCE_POST_STEP = 3.2  # post spacing along each side (photos: ~3 m bays)
NET_H_POST = 1.07
NET_H_CENTRE = 0.914
HEADBAND = 0.06

# Floodlight poles (u, v) in the enclosure frame: three along each side fence and two in the gap between
# the courts, matching the photos (poles stand just outside the doubles sidelines).
# web/src/components/TennisFloodlights.tsx hard-codes the lamp-head centres (pole u -/+ 0.35 towards the middle,
# z_top + POLE_H): keep both in step.
POLE_H = 10.0
POLES_UV: tuple[tuple[float, float], ...] = (
    (-ENC_HW + 0.4, -9.0), (-ENC_HW + 0.4, 0.0), (-ENC_HW + 0.4, 9.0),
    (ENC_HW - 0.4, -9.0), (ENC_HW - 0.4, 0.0), (ENC_HW - 0.4, 9.0),
    (0.0, -6.5), (0.0, 6.5),
)
LAMP_OFFSET_U = 0.35

# The courts are built in two small objects of their own instead of the campus-wide STATIC_HeroAccents.
# glTF Draco quantises positions per primitive to 13 bits of its bounding box: on the ~1.1 km
# STATIC_HeroAccents that is a 13 cm grid, which collapsed the court, line and surround layers onto the
# same heights and made them z-fight ("blink") as the camera moved. On a ~90 m object the grid is ~1 cm.
#   GROUND_TennisCourts: flat surfaces (court surface, nets). Receives shadows, casts none.
#   STATIC_HeroAccents_TennisGarden: walls, posts, rails, floodlights. The web app gives every
#   `STATIC_HeroAccents*` object cast + receive shadows.
# maitheyi_garden.py (the hostel garden just north) adds its parts to the same two objects.
GROUND_OBJ = "GROUND_TennisCourts"
CASTER_OBJ = "STATIC_HeroAccents_TennisGarden"


class _Frame:
    def __init__(self, cx: float, cy: float, rot_rad: float) -> None:
        self.cx, self.cy, self.rot = cx, cy, rot_rad
        self.ca, self.sa = math.cos(rot_rad), math.sin(rot_rad)

    def w(self, u: float, v: float) -> tuple[float, float]:
        return (self.cx + u * self.ca - v * self.sa, self.cy + u * self.sa + v * self.ca)


def _rect(fr: _Frame, u0: float, v0: float, u1: float, v1: float) -> list[tuple[float, float]]:
    return [fr.w(u0, v0), fr.w(u1, v0), fr.w(u1, v1), fr.w(u0, v1)]


def get_precinct_objects(context: dict[str, Any]) -> tuple[Any, Any]:
    """(ground, caster) objects shared by the tennis courts and the hostel garden, created on first use."""
    import bpy

    out = []
    for name in (GROUND_OBJ, CASTER_OBJ):
        obj = bpy.data.objects.get(name)
        if obj is None:
            mesh = bpy.data.meshes.new(name)
            mesh.materials.append(context["mat_hero_accents"])
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(obj)
        out.append(obj)
    return out[0], out[1]


def open_bmesh(obj: Any) -> tuple[bmesh.types.BMesh, Any]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    return bm, col


def close_bmesh(bm: bmesh.types.BMesh, obj: Any) -> None:
    bm.normal_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def _surface_layout() -> tuple[list[tuple[float, float, float, float]], list[tuple[float, float, float, float]]]:
    """Blue court rectangles and white line rectangles (u0, u1, v0, v1), ITF geometry.

    Lines lie inside the court dimensions: the outer edge of every sideline and baseline is on the court
    boundary, and the service lines' baseline-side edge is 6.40 m from the net.
    """
    L = LINE_W
    courts: list[tuple[float, float, float, float]] = []
    lines: list[tuple[float, float, float, float]] = []

    def span(a: float, b: float) -> tuple[float, float]:
        return (min(a, b), max(a, b))

    for cu in COURT_CENTERS_U:
        courts.append((cu - COURT_HW, cu + COURT_HW, -COURT_HL, COURT_HL))
        for s in (-1.0, 1.0):
            for edge in (COURT_HW, SINGLES_HW):
                e = cu + s * edge
                lines.append((*span(e, e - s * L), -COURT_HL, COURT_HL))
            b = s * COURT_HL
            lines.append((cu - COURT_HW, cu + COURT_HW, *span(b, b - s * L)))
            sv = s * SERVICE_V
            lines.append((cu - SINGLES_HW, cu + SINGLES_HW, *span(sv, sv - s * L)))
            lines.append((cu - L / 2, cu + L / 2, *span(b - s * L, b - s * (L + CENTRE_MARK_L))))
        lines.append((cu - L / 2, cu + L / 2, -SERVICE_V, SERVICE_V))
    return courts, lines


def _add_surface(bm: bmesh.types.BMesh, col: Any, fr: _Frame, z: float, c: dict[str, Any]) -> None:
    """The whole enclosure floor as ONE watertight layer: a shared-vertex grid cut at every line edge.

    Each cell is exactly one of line / court / surround, so nothing is stacked and nothing can z-fight at
    any camera distance. Shared vertices (no T-junctions) keep the surface free of sparkling cracks.
    The floor runs under the wall to its centreline, so the wall hides its edge.
    """
    courts, lines = _surface_layout()
    su, sv = ENC_HW - WALL_T / 2, ENC_HL - WALL_T / 2
    us = sorted({round(x, 5) for r in courts + lines for x in r[:2]} | {-su, su})
    vs = sorted({round(y, 5) for r in courts + lines for y in r[2:]} | {-sv, sv})
    grid = [[bm.verts.new((*fr.w(u, v), z)) for v in vs] for u in us]

    def inside(r: tuple[float, float, float, float], u: float, v: float) -> bool:
        return r[0] < u < r[1] and r[2] < v < r[3]

    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            uc, vc = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            if any(inside(r, uc, vc) for r in lines):
                rgba = c["line"]
            elif any(inside(r, uc, vc) for r in courts):
                rgba = c["court"]
            else:
                rgba = c["surround"]
            add_quad_vc(bm, col, grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1], rgba)


def _add_net(bm: bmesh.types.BMesh, col: Any, fr: _Frame, cu: float, z: float, c: dict[str, Any]) -> None:
    """Sagging net (1.07 m at the posts, 0.914 m at the centre) with a white headband; one double-sided layer."""
    us = (cu - NET_POST_U, cu, cu + NET_POST_U)
    tops = (NET_H_POST, NET_H_CENTRE, NET_H_POST)
    for k in range(2):
        (ua, ta), (ub, tb) = (us[k], tops[k]), (us[k + 1], tops[k + 1])
        a, b = fr.w(ua, 0.0), fr.w(ub, 0.0)
        for z0a, z0b, z1a, z1b, rgba in (
            (0.03, 0.03, ta - HEADBAND, tb - HEADBAND, c["net"]),
            (ta - HEADBAND, tb - HEADBAND, ta, tb, c["line"]),
        ):
            q = [bm.verts.new((*a, z + z0a)), bm.verts.new((*b, z + z0b)), bm.verts.new((*b, z + z1b)), bm.verts.new((*a, z + z1a))]
            add_quad_vc(bm, col, q[0], q[1], q[2], q[3], rgba)



def _make_chainlink_material() -> Any:
    """Double-sided, alpha-blended dark-green tint (exported as glTF alphaMode BLEND, doubleSided)."""
    import bpy

    mat = bpy.data.materials.get("MAT_TennisChainLink")
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name="MAT_TennisChainLink")
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) or nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(C_CHAINLINK)
    bsdf.inputs["Alpha"].default_value = CHAINLINK_ALPHA
    bsdf.inputs["Roughness"].default_value = 0.9
    mat.use_backface_culling = False
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


# Road centrelines next to the courts (OSM way/128964701 main road, way/128964700 N-S road to AB-1), local metres
_ROADS_XY: tuple[tuple[tuple[float, float], ...], ...] = (
    ((1.0, -382.0), (112.0, -378.0), (162.0, -374.0), (171.0, -373.0)),
    ((171.0, -373.0), (172.0, -354.0), (172.0, -321.0)),
    # Maitheyi - tennis loop road (overrides.json road/maitheyi-tennis-loop), west side of the courts
    ((84.0, -266.1), (76.0, -266.3), (73.2, -267.3), (72.0, -269.5), (71.8, -273.0), (73.68, -300.0), (75.77, -330.0), (77.86, -360.0), (78.69, -372.0), (79.0, -379.3)),
)
ROAD_CLEAR = 6.0  # tree trunk to road centreline (asphalt half-width ~3.5 m + canopy)

# Tree belts from the user's Google Earth view of the site (shared in chat, 2026-11-28): dense canopy boxes the courts in on
# the west, east and north, a strip between the fence and the main road, and a belt between road and railway.
_BELTS: tuple[tuple[float, float, float, float], ...] = (
    (78.0, -372.0, 104.0, -316.0),   # west
    (144.0, -370.0, 166.0, -314.0),  # east, up to the N-S road
    (102.0, -328.0, 146.0, -314.0),  # north, below the hostel yard
    (102.0, -373.0, 146.0, -368.0),  # thin strip between the fence and the main road
    (70.0, -394.0, 168.0, -383.0),   # between the main road and the railway
)
BELT_STEP = 5.2
MIN_TREE_GAP = 4.2


def _seg_dist(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def _hash01(i: int, j: int, k: int) -> float:
    """Deterministic 0..1 jitter (keeps the shared tree rng untouched)."""
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
    return ((h & 0xFFFF) / 65535.0)


def get_tennis_feature_trees(existing_xy: list[tuple[float, float]] | None = None) -> list[tuple[float, float, int, float]]:
    """(x, y, type, scale) trees around the enclosure (type 0 = palm, 1 = broadleaf).

    Hand-placed trees hug the fence (photos show areca palms and broadleaf trees on every side); a jittered
    grid then fills the belts from the Google view, skipping roads, the enclosure and any tree within
    MIN_TREE_GAP of an existing one.
    """
    fr = _Frame(CENTER_XY[0], CENTER_XY[1], math.radians(ROT_DEG))
    spots = [
        (-ENC_HW - 3.5, -12.0, 1, 1.35), (-ENC_HW - 3.0, 0.0, 0, 1.1), (-ENC_HW - 3.8, 12.5, 1, 1.4),
        (ENC_HW + 3.5, -11.0, 1, 1.3), (ENC_HW + 3.0, 1.5, 0, 1.05), (ENC_HW + 3.8, 13.0, 1, 1.45),
        (-11.0, ENC_HL + 3.5, 1, 1.3), (2.0, ENC_HL + 3.2, 0, 1.1), (12.5, ENC_HL + 3.8, 1, 1.35),
        (-7.0, -ENC_HL - 3.5, 0, 1.05), (-2.0, -ENC_HL - 3.8, 1, 1.4), (11.0, -ENC_HL - 3.3, 0, 1.1),
    ]
    out: list[tuple[float, float, int, float]] = []
    taken: list[tuple[float, float]] = list(existing_xy or [])

    from heroes.maitheyi_garden import in_garden  # lazy: the garden module imports this one

    def _clear(x: float, y: float) -> bool:
        if in_garden(x, y):
            return False
        if any(_seg_dist(x, y, a, b) < ROAD_CLEAR for road in _ROADS_XY for a, b in zip(road, road[1:])):
            return False
        dx, dy = x - CENTER_XY[0], y - CENTER_XY[1]
        u = dx * fr.ca + dy * fr.sa
        v = -dx * fr.sa + dy * fr.ca
        if abs(u) < ENC_HW + 2.2 and abs(v) < ENC_HL + 2.2:
            return False
        return all(math.hypot(x - tx, y - ty) >= MIN_TREE_GAP for tx, ty in taken)

    for u, v, t, sc in spots:
        x, y = fr.w(u, v)
        if all(math.hypot(x - tx, y - ty) >= MIN_TREE_GAP for tx, ty in taken):
            out.append((x, y, t, sc))
            taken.append((x, y))

    for bi, (x0, y0, x1, y1) in enumerate(_BELTS):
        nx = max(1, int((x1 - x0) / BELT_STEP))
        ny = max(1, int((y1 - y0) / BELT_STEP))
        for i in range(nx + 1):
            for j in range(ny + 1):
                x = x0 + (x1 - x0) * i / nx + (_hash01(i, j, bi) - 0.5) * 2.4
                y = y0 + (y1 - y0) * j / ny + (_hash01(j, i, bi + 7) - 0.5) * 2.4
                if not _clear(x, y):
                    continue
                r = _hash01(i, j, bi + 13)
                out.append((round(x, 2), round(y, 2), 0 if r < 0.22 else 1, round(1.05 + 0.45 * _hash01(i, j, bi + 29), 2)))
                taken.append((x, y))
    return out


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    solid_colliders = context["solid_colliders"]
    fr = _Frame(CENTER_XY[0], CENTER_XY[1], math.radians(ROT_DEG))

    zs = [terrain.sample(*fr.w(-ENC_HW + 2 * ENC_HW * i / 4, -ENC_HL + 2 * ENC_HL * j / 4)) for i in range(5) for j in range(5)]
    z_top, z_bot = max(zs) + 0.15, min(zs) - 1.5
    print(f"  Tennis courts: terrain spread {max(zs) - min(zs):.2f} m, surface z {z_top:.2f}")

    c = {k: srgb_hex_to_linear_rgba(h) for k, h in {
        "surround": C_SURROUND, "court": C_COURT, "line": C_LINE, "wall": C_WALL, "wall_cap": C_WALL_CAP,
        "post": C_POST, "net": C_NET, "pole": C_LIGHT_POLE, "housing": C_LAMP_HOUSING, "lamp": C_LAMP,
    }.items()}
    ground_obj, caster_obj = get_precinct_objects(context)

    # -- Ground object: single-layer floor + nets (no shadows cast) ------------------------------------
    bm, col = open_bmesh(ground_obj)
    _add_surface(bm, col, fr, z_top, c)
    for cu in COURT_CENTERS_U:
        _add_net(bm, col, fr, cu, z_top, c)
    close_bmesh(bm, ground_obj)

    # -- Caster object: wall, fence frame, net posts, floodlights --------------------------------------
    bm, col = open_bmesh(caster_obj)
    outer = _rect(fr, -ENC_HW, -ENC_HL, ENC_HW, ENC_HL)
    inner = _rect(fr, -ENC_HW + WALL_T, -ENC_HL + WALL_T, ENC_HW - WALL_T, ENC_HL - WALL_T)
    z_wall = z_top + WALL_H
    for k in range(4):
        j = (k + 1) % 4
        oa, ob, ia, ib = outer[k], outer[j], inner[k], inner[j]
        # Outer face: from below grade (retaining skirt on the falling side) up to the wall top
        q = [bm.verts.new((*oa, z_bot)), bm.verts.new((*ob, z_bot)), bm.verts.new((*ob, z_wall)), bm.verts.new((*oa, z_wall))]
        add_quad_vc(bm, col, q[0], q[1], q[2], q[3], c["wall"])
        # Inner face, facing the courts; it starts 2 cm under the floor so no seam can open
        q = [bm.verts.new((*ib, z_top - 0.02)), bm.verts.new((*ia, z_top - 0.02)), bm.verts.new((*ia, z_wall)), bm.verts.new((*ib, z_wall))]
        add_quad_vc(bm, col, q[0], q[1], q[2], q[3], c["wall"])
        # Cap
        q = [bm.verts.new((*oa, z_wall)), bm.verts.new((*ob, z_wall)), bm.verts.new((*ib, z_wall)), bm.verts.new((*ia, z_wall))]
        add_quad_vc(bm, col, q[0], q[1], q[2], q[3], c["wall_cap"])
    xs, ys = [p[0] for p in outer], [p[1] for p in outer]
    solid_colliders.append(((min(xs) - 2.0, min(ys) - 2.0, max(xs) + 2.0, max(ys) + 2.0), [outer]))

    # Fence posts on the wall centreline; caps stand 3 cm proud of the top rail (no coplanar tops)
    cl_u, cl_v = ENC_HW - WALL_T / 2, ENC_HL - WALL_T / 2
    cl = _rect(fr, -cl_u, -cl_v, cl_u, cl_v)
    n_bays = max(1, round(2 * cl_u / FENCE_POST_STEP))
    for k in range(4):
        a, b = cl[k], cl[(k + 1) % 4]
        for n in range(n_bays):  # the next side adds the closing corner post
            f = n / n_bays
            add_box_vc(bm, col, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, z_wall - 0.02, z_top + FENCE_H + 0.03,
                       0.05, 0.05, c["post"], rot_rad=fr.rot)
    # Top rail: solid 8 cm bar; the north/south runs are full length, the east/west runs butt against them
    zr0, zr1 = z_top + FENCE_H - RAIL_H, z_top + FENCE_H
    for s in (-1.0, 1.0):
        x, y = fr.w(0.0, s * cl_v)
        add_box_vc(bm, col, x, y, zr0, zr1, cl_u + RAIL_T / 2, RAIL_T / 2, c["post"], rot_rad=fr.rot, emit_bottom=True)
        x, y = fr.w(s * cl_u, 0.0)
        add_box_vc(bm, col, x, y, zr0, zr1, RAIL_T / 2, cl_v - RAIL_T / 2, c["post"], rot_rad=fr.rot, emit_bottom=True)

    # Net posts
    for cu in COURT_CENTERS_U:
        for su in (-NET_POST_U, NET_POST_U):
            px, py = fr.w(cu + su, 0.0)
            add_cylinder_vc(bm, col, px, py, z_top - 0.02, z_top + NET_H_POST + 0.03, 0.04, 0.04, 6, c["post"], c["post"])

    # Floodlights: tapered light-grey pole, flat LED head (dark housing, glowing underside)
    z_head = z_top + POLE_H
    for u, v in POLES_UV:
        px, py = fr.w(u, v)
        add_cylinder_vc(bm, col, px, py, z_top - 0.02, z_head - 0.05, 0.11, 0.07, 6, c["pole"])
        hu = u - math.copysign(LAMP_OFFSET_U, u) if abs(u) > 0.1 else u
        hx, hy = fr.w(hu, v)
        add_box_vc(bm, col, hx, hy, z_head - 0.05, z_head + 0.05, 0.30, 0.19, c["housing"], c["housing"], rot_rad=fr.rot)
        led = [fr.w(hu - 0.30, v + 0.19), fr.w(hu + 0.30, v + 0.19), fr.w(hu + 0.30, v - 0.19), fr.w(hu - 0.30, v - 0.19)]
        lv = [bm.verts.new((x, y, z_head - 0.05)) for x, y in led]
        add_quad_vc(bm, col, lv[0], lv[1], lv[2], lv[3], c["lamp"])  # faces down
    close_bmesh(bm, caster_obj)

    # See-through chain-link panels on the wall centreline: own object, no shadow (see module docstring).
    # They start 15 cm inside the wall and end half-way up the top rail, so no gap can open at either edge.
    fbm = bmesh.new()
    z_f0, z_f1 = z_wall - 0.15, z_top + FENCE_H - RAIL_H / 2
    for k in range(4):
        a, b = cl[k], cl[(k + 1) % 4]
        fbm.faces.new([fbm.verts.new((a[0], a[1], z_f0)), fbm.verts.new((b[0], b[1], z_f0)),
                       fbm.verts.new((b[0], b[1], z_f1)), fbm.verts.new((a[0], a[1], z_f1))])
    bmesh.ops.triangulate(fbm, faces=fbm.faces[:])
    fmesh = bpy.data.meshes.new("GROUND_TennisFence")
    fbm.to_mesh(fmesh)
    fbm.free()
    fmesh.materials.append(_make_chainlink_material())
    fobj = bpy.data.objects.new("GROUND_TennisFence", fmesh)
    bpy.context.scene.collection.objects.link(fobj)
