"""Modular hero: outdoor courts along Yagnavalkiya Bhavanam Road (between Yagnavalkya & Amriteshwari Hall).

Layout traced from `pipeline/refs/yagnavalkya_courts_sat.png`, `gmaps26_courts_zoom.png`, and 2026 walkthrough video.
Replaces the generic orange OSM pitch slabs (`way/380926242`, `way/531088166`, `way/380926245`,
`way/380926247`, listed in `overrides.json` `exclude_ids`).

South of the road (west -> east):
  1. Acrylic basketball court: single-plane edge-to-edge teal play area, terracotta-red surround, red keys and
     red centre circle (zero coplanar z-fighting), FIBA markings, two hoops, and full 4-side open-top
     ~4.2 m chain-link perimeter cage with roadside blue steel entrance gate.
  2. Middle dirt volleyball court: warm earth court with volleyball markings, net/posts, and north/south fencing.
  3. Artificial-turf futsal pitch (~18.5 x 35 m inside a 20 x 37 m turf) with mowing stripes, futsal markings,
     3 x 2 m goals, and full 4-side open-top ~4.2 m chain-link perimeter cage with blue entrance gate.
North of the road, west of KB Mess (`way/380925373`):
  4. Renovated red-clay volleyball court (9 x 18 m, attack lines, mesh net with white band, posts) with west/north fence.
  5. Grey earth basketball court (FIBA lines, two hoops) with south roadside & west chain-link perimeter fence.

All court surfaces/lines/cages emit into a dedicated local-bounds `GROUND_YagnavalkyaCourts` mesh (`+1` draw call,
tight ~100 x 110 x 8 m bbox -> sub-millimetre Draco Z precision, eliminating Z-fighting in WebGL), while
translucent chain-link wire panels append into `GROUND_TennisFence` (alpha BLEND, no shadow).
"""

from __future__ import annotations

import math
from typing import Any, Callable

import bmesh

from hero_models.geom_helpers import add_box_vc, add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

REPLACED_OSM_SPORTS_IDS: tuple[str, ...] = (
    "way/380926242",
    "way/531088166",
    "way/380926245",
    "way/380926247",
)

# Courts as oriented rectangles: center (lat, lon), width (E-W m), length (N-S m); CCW rotation (deg)
COURT_ROT_DEG = 1.3
COURTS: dict[str, dict[str, Any]] = {
    "teal_basketball": {"center": (10.900774, 76.904064), "w": 17.3, "l": 34.5, "surface": "acrylic"},
    "dirt_court": {"center": (10.900793, 76.904236), "w": 19.9, "l": 32.0, "surface": "dirt"},
    "turf_pitch": {"center": (10.900788, 76.904422), "w": 20.1, "l": 37.0, "surface": "turf"},
    "clay_volleyball_yard": {"center": (10.901524, 76.904054), "w": 30.6, "l": 23.0, "surface": "clay"},
    "earth_basketball_yard": {"center": (10.90123, 76.904057), "w": 30.1, "l": 42.5, "surface": "earth"},
}
VOLLEYBALL_LINES_CENTER = (10.90153, 76.90399)  # OSM way/380926247 centroid
NORTH_BASKETBALL_LINES_CENTER = (10.90123, 76.904005)  # OSM way/380926245 centroid

C_LINE = "#F4F1EA"
C_LINE_FAINT = "#E2DACB"
C_ACRYLIC_TEAL = "#3D968A"
C_ACRYLIC_RED = "#A95149"
C_TURF_A = "#4F9545"
C_TURF_B = "#44873C"
C_DIRT = "#B37C52"
C_CLAY = "#B8673F"
C_EARTH = "#A59682"
C_SKIRT = "#B8B2A6"
C_POLE = "#4E555C"
C_FENCE_POST = "#565E66"
C_FENCE_CHAINLINK = "#2F3D34"
C_GATE_BLUE = "#245C9E"
C_BOARD = "#F2F0EA"
C_RIM = "#E0662A"
C_NET = "#C9CCC8"
C_NET_BAND = "#F7F6F2"
C_GOAL = "#F6F4EE"

LINE_W = 0.10
GRID_CELL_M = 7.0
Z_LINES = 0.045  # safely clear of <1 mm local-mesh Draco quantisation, flush visually
CAGE_H = 4.2
CAGE_KICK_H = 0.35
FENCE_POST_STEP = 6.6
KEY_HW, KEY_FT, CIRCLE_R, CIRCLE_SEGS = 2.45, 8.2, 1.8, 16


class _Frame:
    """Local court frame: u = across (east), v = along (north), rotated by COURT_ROT_DEG."""

    def __init__(self, cx: float, cy: float, rot_rad: float) -> None:
        self.cx, self.cy = cx, cy
        self.ca, self.sa = math.cos(rot_rad), math.sin(rot_rad)
        self.rot = rot_rad

    def w(self, u: float, v: float) -> tuple[float, float]:
        return (self.cx + u * self.ca - v * self.sa, self.cy + u * self.sa + v * self.ca)


def _rect(frame: _Frame, hw: float, hl: float) -> list[tuple[float, float]]:
    return [frame.w(-hw, -hl), frame.w(hw, -hl), frame.w(hw, hl), frame.w(-hw, hl)]


def _hash01(x: float, y: float) -> float:
    """Deterministic per-vertex value noise in [0, 1)."""
    s = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
    return s - math.floor(s)


def _shade(rgba: Any, k: float) -> tuple[float, float, float, float]:
    return (min(1.0, rgba[0] * k), min(1.0, rgba[1] * k), min(1.0, rgba[2] * k), 1.0)


def _face_vc(bm: bmesh.types.BMesh, col: Any, verts: list[Any], cols: list[Any]) -> None:
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return
    f.smooth = False
    for loop, rgba in zip(f.loops, cols):
        loop[col] = rgba


def _flat_quad(bm: bmesh.types.BMesh, col: Any, pts: list[tuple[float, float]], z: float, rgba: Any) -> None:
    v = [bm.verts.new((x, y, z)) for x, y in pts]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)


def _quad_uv(bm: bmesh.types.BMesh, col: Any, fr: _Frame, pts: list[tuple[float, float]], z: float, rgba: Any) -> None:
    _flat_quad(bm, col, [fr.w(u, w) for u, w in pts], z, rgba)


def _vquad2(bm: bmesh.types.BMesh, col: Any, a: tuple[float, float], b: tuple[float, float], z0: float, z1: float, rgba: Any) -> None:
    """Double-sided vertical quad between 2D endpoints."""
    v = [bm.verts.new((a[0], a[1], z0)), bm.verts.new((b[0], b[1], z0)), bm.verts.new((b[0], b[1], z1)), bm.verts.new((a[0], a[1], z1))]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)
    add_quad_vc(bm, col, v[3], v[2], v[1], v[0], rgba)


def _grid_surface(
    bm: bmesh.types.BMesh,
    col: Any,
    fr: _Frame,
    hw: float,
    hl: float,
    z: float,
    color_fn: Callable[[float, float], tuple[float, float, float, float]],
) -> None:
    """Subdivided flat surface with per-vertex colours (low-poly mottled earth/clay)."""
    nu = max(2, int(round(2 * hw / GRID_CELL_M)))
    nv = max(2, int(round(2 * hl / GRID_CELL_M)))
    verts: list[list[Any]] = []
    cols: list[list[Any]] = []
    for j in range(nv + 1):
        v = -hl + 2 * hl * j / nv
        row_v, row_c = [], []
        for i in range(nu + 1):
            u = -hw + 2 * hw * i / nu
            row_v.append(bm.verts.new((*fr.w(u, v), z)))
            row_c.append(color_fn(u, v))
        verts.append(row_v)
        cols.append(row_c)
    for j in range(nv):
        for i in range(nu):
            _face_vc(
                bm, col,
                [verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]],
                [cols[j][i], cols[j][i + 1], cols[j + 1][i + 1], cols[j + 1][i]],
            )


def _turf_stripes(bm: bmesh.types.BMesh, col: Any, fr: _Frame, hw: float, hl: float, z: float, bands: int = 8) -> None:
    """Crisp low-poly striped futsal turf without dense grid triangles."""
    a = srgb_hex_to_linear_rgba(C_TURF_A)
    b = srgb_hex_to_linear_rgba(C_TURF_B)
    for i in range(bands):
        v0 = -hl + (2.0 * hl * i) / bands
        v1 = -hl + (2.0 * hl * (i + 1)) / bands
        _quad_uv(bm, col, fr, [(-hw, v0), (hw, v0), (hw, v1), (-hw, v1)], z, a if i % 2 == 0 else b)


def _paint_acrylic_basketball_floor(bm: bmesh.types.BMesh, col: Any, fr: _Frame, hw: float, hl: float, z: float) -> None:
    """Single coplanar edge-to-edge tiled floor: red surround, teal court, red keys & red centre circle."""
    red = srgb_hex_to_linear_rgba(C_ACRYLIC_RED)
    teal = srgb_hex_to_linear_rgba(C_ACRYLIC_TEAL)
    pw, pl = 7.5, 14.0
    # Red surround: 4 strips around play rectangle
    _quad_uv(bm, col, fr, [(-hw, -hl), (hw, -hl), (hw, -pl), (-hw, -pl)], z, red)
    _quad_uv(bm, col, fr, [(-hw, pl), (hw, pl), (hw, hl), (-hw, hl)], z, red)
    _quad_uv(bm, col, fr, [(-hw, -pl), (-pw, -pl), (-pw, pl), (-hw, pl)], z, red)
    _quad_uv(bm, col, fr, [(pw, -pl), (hw, -pl), (hw, pl), (pw, pl)], z, red)
    # Teal play columns + mid-column strips outside keys & centre circle
    _quad_uv(bm, col, fr, [(-pw, -pl), (-KEY_HW, -pl), (-KEY_HW, pl), (-pw, pl)], z, teal)
    _quad_uv(bm, col, fr, [(KEY_HW, -pl), (pw, -pl), (pw, pl), (KEY_HW, pl)], z, teal)
    _quad_uv(bm, col, fr, [(-KEY_HW, CIRCLE_R), (KEY_HW, CIRCLE_R), (KEY_HW, KEY_FT), (-KEY_HW, KEY_FT)], z, teal)
    _quad_uv(bm, col, fr, [(-KEY_HW, -KEY_FT), (KEY_HW, -KEY_FT), (KEY_HW, -CIRCLE_R), (-KEY_HW, -CIRCLE_R)], z, teal)

    def edge(a: float) -> tuple[float, float]:
        c, sn = math.cos(a), math.sin(a)
        k = min(KEY_HW / abs(c) if abs(c) > 1e-9 else 1e9, CIRCLE_R / abs(sn) if abs(sn) > 1e-9 else 1e9)
        return (c * k, sn * k)

    corner = math.atan2(CIRCLE_R, KEY_HW)
    angs = sorted({2 * math.pi * i / CIRCLE_SEGS for i in range(CIRCLE_SEGS)}
                  | {corner, math.pi - corner, math.pi + corner, 2 * math.pi - corner})
    circ = [(CIRCLE_R * math.cos(a), CIRCLE_R * math.sin(a)) for a in angs]
    n = len(angs)
    for i in range(n):
        j = (i + 1) % n
        _quad_uv(bm, col, fr, [circ[i], edge(angs[i]), edge(angs[j]), circ[j]], z, teal)
    # Inlaid red keys and red centre circle (coplanar)
    for sgn in (-1.0, 1.0):
        _quad_uv(bm, col, fr, [(-KEY_HW, sgn * pl), (KEY_HW, sgn * pl), (KEY_HW, sgn * KEY_FT), (-KEY_HW, sgn * KEY_FT)], z, red)
    c = bm.verts.new((*fr.w(0.0, 0.0), z))
    ring = [bm.verts.new((*fr.w(u, w), z)) for u, w in circ]
    for i in range(n):
        add_tri_vc(bm, col, (c, ring[i], ring[(i + 1) % n]), red)


def _skirt(bm: bmesh.types.BMesh, col: Any, ring: list[tuple[float, float]], z_top: float, z_bot: float, rgba: Any) -> None:
    """Retaining skirt walls around a CCW ring (court terraces are level; terrain falls away)."""
    t = [bm.verts.new((x, y, z_top)) for x, y in ring]
    b = [bm.verts.new((x, y, z_bot)) for x, y in ring]
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        add_quad_vc(bm, col, b[i], b[j], t[j], t[i], rgba)


def _line(bm: bmesh.types.BMesh, col: Any, fr: _Frame, u0: float, v0: float, u1: float, v1: float, z: float, rgba: Any, width: float = LINE_W) -> None:
    du, dv = u1 - u0, v1 - v0
    ln = math.hypot(du, dv)
    if ln < 1e-4:
        return
    nu, nv = -dv / ln * width * 0.5, du / ln * width * 0.5
    pts = [fr.w(u0 - nu, v0 - nv), fr.w(u1 - nu, v1 - nv), fr.w(u1 + nu, v1 + nv), fr.w(u0 + nu, v0 + nv)]
    _flat_quad(bm, col, pts, z, rgba)


def _arc(bm: bmesh.types.BMesh, col: Any, fr: _Frame, cu: float, cv: float, r: float, a0: float, a1: float, segs: int, z: float, rgba: Any, width: float = LINE_W) -> None:
    for i in range(segs):
        t0 = a0 + (a1 - a0) * i / segs
        t1 = a0 + (a1 - a0) * (i + 1) / segs
        _line(bm, col, fr, cu + r * math.cos(t0), cv + r * math.sin(t0), cu + r * math.cos(t1), cv + r * math.sin(t1), z, rgba, width)


def _outline(bm: bmesh.types.BMesh, col: Any, fr: _Frame, hw: float, hl: float, z: float, rgba: Any) -> None:
    _line(bm, col, fr, -hw, -hl, hw, -hl, z, rgba)
    _line(bm, col, fr, hw, -hl, hw, hl, z, rgba)
    _line(bm, col, fr, hw, hl, -hw, hl, z, rgba)
    _line(bm, col, fr, -hw, hl, -hw, -hl, z, rgba)


def _spot(bm: bmesh.types.BMesh, col: Any, fr: _Frame, u: float, v: float, z: float, rgba: Any, r: float = 0.12) -> None:
    _flat_quad(bm, col, [fr.w(u - r, v - r), fr.w(u + r, v - r), fr.w(u + r, v + r), fr.w(u - r, v + r)], z, rgba)


def _hoop(bm: bmesh.types.BMesh, col: Any, fr: _Frame, sgn: float, hl: float, z0: float) -> None:
    """Pole behind the baseline, overhanging arm, white backboard and an orange rim (FIBA heights)."""
    c_pole = srgb_hex_to_linear_rgba(C_POLE)
    c_board = srgb_hex_to_linear_rgba(C_BOARD)
    c_rim = srgb_hex_to_linear_rgba(C_RIM)
    pu, pv = fr.w(0.0, sgn * (hl + 1.0))
    add_box_vc(bm, col, pu, pv, z0, z0 + 3.45, 0.10, 0.10, c_pole, c_pole, rot_rad=fr.rot)
    au, av = fr.w(0.0, sgn * (hl - 0.05))
    add_box_vc(bm, col, au, av, z0 + 3.25, z0 + 3.40, 0.06, 1.05, c_pole, c_pole, rot_rad=fr.rot)
    bu, bv = fr.w(0.0, sgn * (hl - 1.2))
    add_box_vc(bm, col, bu, bv, z0 + 2.90, z0 + 3.95, 0.90, 0.03, c_board, c_board, rot_rad=fr.rot)
    _arc(bm, col, fr, 0.0, sgn * (hl - 1.575), 0.225, 0.0, 2 * math.pi, 8, z0 + 3.05, c_rim, width=0.05)


def _basketball(bm: bmesh.types.BMesh, col: Any, fr: _Frame, hw: float, hl: float, z_surf: float, rgba: Any, key_fill: Any | None, z_base: float | None = None) -> None:
    """FIBA markings and two hoops."""
    z = z_surf + 0.02
    z_hoop = z_base if z_base is not None else z_surf
    _outline(bm, col, fr, hw, hl, z, rgba)
    _line(bm, col, fr, -hw, 0.0, hw, 0.0, z, rgba)
    _arc(bm, col, fr, 0.0, 0.0, 1.8, 0.0, 2 * math.pi, 16, z, rgba)
    key_hw, key_d = 2.45, 5.8
    corner_u = hw - 0.9
    three_r = 6.75
    for sgn in (-1.0, 1.0):
        base = sgn * hl
        ft = sgn * (hl - key_d)
        hoop_v = sgn * (hl - 1.575)
        a_in = -sgn * math.pi / 2
        if key_fill is not None:
            _flat_quad(bm, col, [fr.w(-key_hw, base), fr.w(key_hw, base), fr.w(key_hw, ft), fr.w(-key_hw, ft)], z_surf + 0.01, key_fill)
        _line(bm, col, fr, -key_hw, base, -key_hw, ft, z, rgba)
        _line(bm, col, fr, key_hw, base, key_hw, ft, z, rgba)
        _line(bm, col, fr, -key_hw, ft, key_hw, ft, z, rgba)
        _arc(bm, col, fr, 0.0, ft, 1.8, a_in - math.pi / 2, a_in + math.pi / 2, 10, z, rgba)
        _arc(bm, col, fr, 0.0, hoop_v, 1.25, a_in - math.pi / 2, a_in + math.pi / 2, 8, z, rgba)
        if corner_u < three_r:
            dv = math.sqrt(three_r * three_r - corner_u * corner_u)
            v_meet = hoop_v - sgn * dv
            for su in (-1.0, 1.0):
                _line(bm, col, fr, su * corner_u, base, su * corner_u, v_meet, z, rgba)
            half_ang = math.atan2(dv, corner_u)
            span = math.pi / 2 - half_ang
            _arc(bm, col, fr, 0.0, hoop_v, three_r, a_in - span, a_in + span, 18, z, rgba)
        _hoop(bm, col, fr, sgn, hl, z_hoop)


def _futsal(bm: bmesh.types.BMesh, col: Any, fr: _Frame, hw: float, hl: float, z_surf: float, rgba: Any, z_lines: float | None = None) -> None:
    z = z_lines if z_lines is not None else z_surf + 0.02
    _outline(bm, col, fr, hw, hl, z, rgba)
    _line(bm, col, fr, -hw, 0.0, hw, 0.0, z, rgba)
    _arc(bm, col, fr, 0.0, 0.0, 3.0, 0.0, 2 * math.pi, 18, z, rgba)
    _spot(bm, col, fr, 0.0, 0.0, z, rgba)
    c_goal = srgb_hex_to_linear_rgba(C_GOAL)
    post_u = 1.58
    for sgn in (-1.0, 1.0):
        gl = sgn * hl
        left = (math.pi, 1.5 * math.pi) if sgn > 0 else (0.5 * math.pi, math.pi)
        right = (1.5 * math.pi, 2.0 * math.pi) if sgn > 0 else (0.0, 0.5 * math.pi)
        _arc(bm, col, fr, -post_u, gl, 6.0, left[0], left[1], 8, z, rgba)
        _arc(bm, col, fr, post_u, gl, 6.0, right[0], right[1], 8, z, rgba)
        _line(bm, col, fr, -post_u, gl - sgn * 6.0, post_u, gl - sgn * 6.0, z, rgba)
        _spot(bm, col, fr, 0.0, gl - sgn * 6.0, z, rgba)
        _spot(bm, col, fr, 0.0, gl - sgn * 10.0, z, rgba)
        for gu in (-1.5, 1.5):
            pu, pv = fr.w(gu, gl + sgn * 0.04)
            add_box_vc(bm, col, pu, pv, z_surf, z_surf + 2.0, 0.04, 0.04, c_goal, c_goal, rot_rad=fr.rot)
            ru, rv = fr.w(gu, gl + sgn * 0.9)
            add_box_vc(bm, col, ru, rv, z_surf, z_surf + 0.9, 0.03, 0.03, c_goal, c_goal, rot_rad=fr.rot)
        cu, cv = fr.w(0.0, gl + sgn * 0.04)
        add_box_vc(bm, col, cu, cv, z_surf + 1.96, z_surf + 2.04, 1.54, 0.04, c_goal, c_goal, rot_rad=fr.rot)
        bu, bv = fr.w(0.0, gl + sgn * 0.9)
        add_box_vc(bm, col, bu, bv, z_surf + 0.87, z_surf + 0.93, 1.53, 0.03, c_goal, c_goal, rot_rad=fr.rot)


def _volleyball(bm: bmesh.types.BMesh, col: Any, fr: _Frame, z_surf: float, rgba: Any, z_lines: float | None = None) -> None:
    z = z_lines if z_lines is not None else z_surf + 0.02
    _outline(bm, col, fr, 4.5, 9.0, z, rgba)
    _line(bm, col, fr, -4.5, 0.0, 4.5, 0.0, z, rgba)
    for sgn in (-1.0, 1.0):
        _line(bm, col, fr, -4.5, sgn * 3.0, 4.5, sgn * 3.0, z, rgba)
    c_pole = srgb_hex_to_linear_rgba(C_POLE)
    c_net = srgb_hex_to_linear_rgba(C_NET)
    c_band = srgb_hex_to_linear_rgba(C_NET_BAND)
    for su in (-1.0, 1.0):
        pu, pv = fr.w(su * 5.0, 0.0)
        add_box_vc(bm, col, pu, pv, z_surf, z_surf + 2.55, 0.05, 0.05, c_pole, c_pole, rot_rad=fr.rot)
    nu, nv = fr.w(0.0, 0.0)
    add_box_vc(bm, col, nu, nv, z_surf + 1.43, z_surf + 2.37, 4.95, 0.01, c_net, c_net, rot_rad=fr.rot)
    add_box_vc(bm, col, nu, nv, z_surf + 2.37, z_surf + 2.43, 4.95, 0.015, c_band, c_band, rot_rad=fr.rot)


def _prism3_post(bm: bmesh.types.BMesh, col: Any, cx: float, cy: float, z0: float, z1: float, r: float, rgba: Any) -> None:
    """Open 3-sided fence post (6 tris instead of 10)."""
    pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in (0.0, 2.094, 4.189)]
    b = [bm.verts.new((x, y, z0)) for x, y in pts]
    t = [bm.verts.new((x, y, z1)) for x, y in pts]
    for i in range(3):
        j = (i + 1) % 3
        add_quad_vc(bm, col, b[i], b[j], t[j], t[i], rgba)


def _append_court_cage(
    bm: bmesh.types.BMesh,
    col: Any,
    fr: _Frame,
    z0: float,
    runs: list[tuple[tuple[float, float], tuple[float, float], bool]],
    gates: list[tuple[tuple[float, float], tuple[float, float]]] = (),
) -> list[tuple[tuple[float, float], tuple[float, float], float, float]]:
    """Open-top ~4.2 m chain-link perimeter cage: concrete curb, posts, 3 rails & blue entrance gates.

    `runs` items: (uv0, uv1, emit_kick_curb). Returns world (a_xy, b_xy, z_bot, z_top) for translucent mesh panels.
    """
    c_post = srgb_hex_to_linear_rgba(C_FENCE_POST)
    c_curb = srgb_hex_to_linear_rgba(C_SKIRT)
    c_gate = srgb_hex_to_linear_rgba(C_GATE_BLUE)
    panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]] = []

    for (u0, v0), (u1, v1), kick_curb in runs:
        seg_len = math.hypot(u1 - u0, v1 - v0)
        n = max(1, round(seg_len / FENCE_POST_STEP))
        for k in range(n + 1):
            f = k / n
            px, py = fr.w(u0 + (u1 - u0) * f, v0 + (v1 - v0) * f)
            _prism3_post(bm, col, px, py, z0, z0 + CAGE_H, 0.06, c_post)
        a, b = fr.w(u0, v0), fr.w(u1, v1)
        if kick_curb:
            _vquad2(bm, col, a, b, z0, z0 + CAGE_KICK_H, c_curb)
        for za, zb in (
            (z0 + CAGE_KICK_H, z0 + CAGE_KICK_H + 0.08),
            (z0 + 2.15, z0 + 2.23),
            (z0 + CAGE_H - 0.10, z0 + CAGE_H),
        ):
            _vquad2(bm, col, a, b, za, zb, c_post)
        panel_segs.append((a, b, z0 + CAGE_KICK_H + 0.08, z0 + CAGE_H - 0.10))

    # Blue steel entrance gates along roadside fences (Yagnavalkiya Bhavanam Rd)
    for (u0, v0), (u1, v1) in gates:
        a, b = fr.w(u0, v0), fr.w(u1, v1)
        for p_uv in ((u0, v0), (u1, v1)):
            px, py = fr.w(*p_uv)
            _prism3_post(bm, col, px, py, z0, z0 + 2.35, 0.07, c_gate)
        _vquad2(bm, col, a, b, z0 + 2.20, z0 + 2.35, c_gate)
        _vquad2(bm, col, a, b, z0 + 1.05, z0 + 1.15, c_gate)
        _vquad2(bm, col, a, b, z0 + 0.12, z0 + 0.22, c_gate)
        # Upper transom mesh panel above 2.35 m gate opening
        panel_segs.append((a, b, z0 + 2.35, z0 + CAGE_H - 0.10))

    return panel_segs


def _append_fence_mesh(panel_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]]) -> None:
    """Append translucent chain-link panels into `GROUND_TennisFence` (zero extra draw calls)."""
    if not panel_segs:
        return
    import bpy

    host = bpy.data.objects.get("GROUND_TennisFence")
    fbm = bmesh.new()
    if host is not None:
        fbm.from_mesh(host.data)
    new_faces = []
    for a, b, z_bot, z_top in panel_segs:
        if z_top <= z_bot + 0.15:
            continue
        new_faces.append(
            fbm.faces.new(
                [
                    fbm.verts.new((a[0], a[1], z_bot)),
                    fbm.verts.new((b[0], b[1], z_bot)),
                    fbm.verts.new((b[0], b[1], z_top)),
                    fbm.verts.new((a[0], a[1], z_top)),
                ]
            )
        )
    if new_faces:
        bmesh.ops.triangulate(fbm, faces=new_faces)
    if host is not None:
        fbm.to_mesh(host.data)
        host.data.update()
        fbm.free()
    else:
        mat = bpy.data.materials.get("MAT_TennisChainLink")
        if mat is None:
            mat = bpy.data.materials.new(name="MAT_TennisChainLink")
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) or nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(C_FENCE_CHAINLINK)
            bsdf.inputs["Alpha"].default_value = 0.35
            bsdf.inputs["Roughness"].default_value = 0.9
            mat.use_backface_culling = False
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
        fmesh = bpy.data.meshes.new("GROUND_TennisFence")
        fbm.to_mesh(fmesh)
        fbm.free()
        fmesh.materials.append(mat)
        fobj = bpy.data.objects.new("GROUND_TennisFence", fmesh)
        bpy.context.scene.collection.objects.link(fobj)


def _surface_fn(kind: str, hl: float) -> Callable[[float, float], tuple[float, float, float, float]]:
    """Per-vertex colour variation for earth/clay surfaces."""
    del hl
    base = srgb_hex_to_linear_rgba({"dirt": C_DIRT, "clay": C_CLAY, "earth": C_EARTH}[kind])
    amp = 0.14 if kind != "clay" else 0.09

    def earth(u: float, v: float) -> tuple[float, float, float, float]:
        broad = 0.5 + 0.5 * math.sin(u * 0.41 + 1.3) * math.cos(v * 0.33 - 0.7)
        worn = math.exp(-((u / 6.0) ** 2 + (v / 9.0) ** 2))
        k = 1.0 - amp * 0.5 + amp * (0.55 * _hash01(u, v) + 0.45 * broad) - 0.07 * worn
        return _shade(base, k)

    return earth


def _make_vcol_material(name: str) -> Any:
    import bpy

    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) or nt.nodes.new("ShaderNodeBsdfPrincipled")
    vcol = nt.nodes.new(type="ShaderNodeVertexColor")
    vcol.layer_name = "Color"
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.84
    return mat


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    config = context["config"]
    solid_colliders = context["solid_colliders"]

    def ll2xy(lat: float, lon: float) -> tuple[float, float]:
        x, z = config.latlon_to_local_xz(lat, lon)
        return (x, -z)

    # Dedicated local-bounds mesh for sub-mm Draco precision (eliminates coplanar flicker in Three.js)
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")

    rot = math.radians(COURT_ROT_DEG)
    c_skirt = srgb_hex_to_linear_rgba(C_SKIRT)
    c_line = srgb_hex_to_linear_rgba(C_LINE)
    c_faint = srgb_hex_to_linear_rgba(C_LINE_FAINT)
    frames: dict[str, _Frame] = {}
    levels: dict[str, float] = {}
    extents: dict[str, tuple[float, float]] = {}

    for key, spec in COURTS.items():
        cx, cy = ll2xy(*spec["center"])
        fr = _Frame(cx, cy, rot)
        frames[key] = fr
        hw, hl = spec["w"] * 0.5, spec["l"] * 0.5
        extents[key] = (hw, hl)
        zs = [terrain.sample(*fr.w(-hw + 2 * hw * i / 4, -hl + 2 * hl * j / 4)) for i in range(5) for j in range(5)]
        z_top = max(zs) + 0.14
        levels[key] = z_top
        ring = _rect(fr, hw, hl)
        if spec["surface"] == "acrylic":
            _paint_acrylic_basketball_floor(bm, col, fr, hw, hl, z_top)
        elif spec["surface"] == "turf":
            _turf_stripes(bm, col, fr, hw, hl, z_top)
        else:
            _grid_surface(bm, col, fr, hw, hl, z_top, _surface_fn(spec["surface"], hl))
        _skirt(bm, col, ring, z_top, min(zs) - 1.2, c_skirt)
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        solid_colliders.append(((min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0), [ring]))

    # 1. Acrylic basketball court markings + hoops + 4-side open-top cage with blue gate
    z_tb = levels["teal_basketball"]
    _basketball(
        bm, col, frames["teal_basketball"], 7.5, 14.0, z_tb + Z_LINES - 0.02, c_line,
        key_fill=None, z_base=z_tb,
    )
    hw_b, hl_b = extents["teal_basketball"][0] - 0.22, extents["teal_basketball"][1] - 0.22
    panel_segs = _append_court_cage(
        bm, col, frames["teal_basketball"], z_tb,
        runs=[
            ((-hw_b, -hl_b), (hw_b, -hl_b), True),
            ((hw_b, -hl_b), (hw_b, hl_b), True),
            ((hw_b, hl_b), (-1.2, hl_b), True),
            ((-3.6, hl_b), (-hw_b, hl_b), True),
            ((-hw_b, hl_b), (-hw_b, -hl_b), True),
        ],
        gates=[((-3.6, hl_b), (-1.2, hl_b))],
    )

    # 2. Middle dirt court: volleyball net & court markings + north/south perimeter fencing
    z_dc = levels["dirt_court"]
    _volleyball(bm, col, frames["dirt_court"], z_dc, c_faint, z_lines=z_dc + Z_LINES)
    hw_d, hl_d = extents["dirt_court"][0] - 0.22, extents["dirt_court"][1] - 0.22
    panel_segs.extend(
        _append_court_cage(
            bm, col, frames["dirt_court"], z_dc,
            runs=[
                ((-hw_d, -hl_d), (hw_d, -hl_d), True),
                ((hw_d, hl_d), (1.2, hl_d), True),
                ((-1.2, hl_d), (-hw_d, hl_d), True),
            ],
            gates=[((-1.2, hl_d), (1.2, hl_d))],
        )
    )

    # 3. Futsal turf markings + goals + 4-side open-top cage with blue gate
    z_tp = levels["turf_pitch"]
    _futsal(bm, col, frames["turf_pitch"], 9.25, 17.7, z_tp, c_line, z_lines=z_tp + Z_LINES)
    hw_t, hl_t = extents["turf_pitch"][0] - 0.22, extents["turf_pitch"][1] - 0.22
    panel_segs.extend(
        _append_court_cage(
            bm, col, frames["turf_pitch"], z_tp,
            runs=[
                ((-hw_t, -hl_t), (hw_t, -hl_t), True),
                ((hw_t, -hl_t), (hw_t, hl_t), True),
                ((hw_t, hl_t), (1.2, hl_t), True),
                ((-1.2, hl_t), (-hw_t, hl_t), True),
                ((-hw_t, hl_t), (-hw_t, -hl_t), True),
            ],
            gates=[((-1.2, hl_t), (1.2, hl_t))],
        )
    )

    # 4. North clay volleyball court + 5. Earth basketball court (roadside & west perimeter fence)
    vcx, vcy = ll2xy(*VOLLEYBALL_LINES_CENTER)
    z_cv = levels["clay_volleyball_yard"]
    _volleyball(bm, col, _Frame(vcx, vcy, rot), z_cv, c_line, z_lines=z_cv + Z_LINES)
    hw_c, hl_c = extents["clay_volleyball_yard"][0] - 0.25, extents["clay_volleyball_yard"][1] - 0.25
    panel_segs.extend(
        _append_court_cage(
            bm, col, frames["clay_volleyball_yard"], z_cv,
            runs=[((-hw_c, hl_c), (-hw_c, -hl_c), True), ((-hw_c, hl_c), (hw_c, hl_c), False)],
        )
    )

    bcx, bcy = ll2xy(*NORTH_BASKETBALL_LINES_CENTER)
    z_eb = levels["earth_basketball_yard"]
    _basketball(bm, col, _Frame(bcx, bcy, rot), 7.5, 14.0, z_eb + Z_LINES - 0.02, c_faint, key_fill=None, z_base=z_eb)
    hw_e, hl_e = extents["earth_basketball_yard"][0] - 0.25, extents["earth_basketball_yard"][1] - 0.25
    panel_segs.extend(
        _append_court_cage(
            bm, col, frames["earth_basketball_yard"], z_eb,
            runs=[
                ((-hw_e, -hl_e), (-1.8, -hl_e), True),
                ((0.6, -hl_e), (hw_e, -hl_e), True),
                ((-hw_e, hl_e), (-hw_e, -hl_e), True),
            ],
            gates=[((-1.8, -hl_e), (0.6, -hl_e))],
        )
    )

    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_YagnavalkyaCourts")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_YagnavalkyaCourts"))
    obj = bpy.data.objects.new("GROUND_YagnavalkyaCourts", mesh)
    bpy.context.scene.collection.objects.link(obj)
    _append_fence_mesh(panel_segs)
