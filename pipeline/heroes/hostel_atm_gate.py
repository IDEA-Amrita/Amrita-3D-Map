"""Modular hero: outer hostel gate (cream pillars, black iron gates) and the Dhanlaxmi Bank ATM kiosk.

From the owner's photos: before the boom-barrier gate and security cabin (`hostel_gate.py`), the road
in from Academic Block 2 passes an outer gate - two square cream pillars with terracotta plinths and
stepped terracotta caps, each holding a black iron gate leaf swung open against the kerb. Looking in
through it you see the road run straight to the boom gate, its cabin on the left. Just outside this
gate, on the right (north) side, stands the Dhanlaxmi Bank ATM: a small cream kiosk on a terracotta
plinth with a granite flight of steps, a dark glass door, an overhanging terracotta-edged flat roof and
a big purple sign box with "ATM" in white.

The gate stands on `way/313120155` between its junction near AB2 (u ~222 in Agasthya's frame) and the
fork at u ~199, where the asphalt is ~4.8 m wide (v 135.7-140.5 at u 205). A paver footpath runs from the
road just past the ATM, round behind it and up AB-2's west side and east along its north side to the ground-level foot of the
AB-2 <-> IT Canteen footbridge. Everything merges into `STATIC_HeroAccents` (no extra draw call); the kiosk is a tree collider.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models import agasthya_hero as ah
from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba
from hero_models.vasishta_hero import _FONT

from .hostel_gate import _pane
from .night_canteen import C_KERB, C_PAVERS, _path_rect
from .yagnavalkya_courts import _Frame, _make_vcol_material

GATE_UV = (205.0, 138.1)  # carriageway centre at the outer gate, Agasthya frame
ROAD_DIR_UV = (22.8, 1.5)  # road heading east (out towards AB2)
ROAD_Z = 0.23
PILLAR_Y = 3.05  # pillar centres either side of the road axis
PILLAR_HW = 0.42
PILLAR_H = 3.1
LEAF_LEN = 2.25  # each iron leaf, swung open inward (west) along the kerb
LEAF_H = 1.9
BAR_STEP = 0.28

ATM_X = (3.9, 7.4)  # kiosk along the road, just outside (east of) the gate, past the footpath
ATM_Y = (4.6, 7.6)  # north of the road; front (steps, door) faces the road
ATM_PLINTH = 0.8
ATM_WALL_H = 2.6
STEP_N = 4

# Footpath (Agasthya frame rects, like the night canteen walkway): from the road just past the ATM, round
# behind it, then north
# along AB-2's west side (west face u ~219 -> 211.7), past its north-west corner, then east between
# AB-2's north face (v ~256-263) and the IT Canteen (south edge v ~274) to the ground-level foot of the
# AB-2 <-> IT Canteen footbridge at (285.2, 265.0) (overrides.json -> footbridges).
FOOTPATH_RECTS = (
    (213.0, 215.4, 141.6, 150.9),  # starts at the road just past (east of) the ATM, north beside it
    (205.5, 213.0, 148.5, 150.9),  # west behind the ATM
    (205.5, 207.9, 150.9, 264.4),  # north along AB-2's west side
    (205.5, 207.9, 264.4, 266.8),  # corner
    (207.9, 284.0, 264.4, 266.8),  # east, clear of AB-2's north wall, to the side of the stair foot
)

C_CREAM = "#EFE8DC"
C_TERRA = "#C27856"
C_PLINTH = "#C8673A"
C_IRON = "#1E2124"
C_GRANITE = "#4B4F55"
C_GLASS = "#2E3B46"
C_POSTER = "#E9E2EE"
C_PURPLE = "#5E2B8C"
C_WHITE = "#F6F4EE"


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    host = bpy.data.objects.get("STATIC_HeroAccents")
    bm = bmesh.new()
    if host is not None:
        bm.from_mesh(host.data)
        col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    else:
        col = bm.loops.layers.color.new("Color")

    rgb = srgb_hex_to_linear_rgba
    rot = ah.ROTATION_RAD + math.atan2(ROAD_DIR_UV[1], ROAD_DIR_UV[0])
    fr = _Frame(*ah.to_xy(*GATE_UV), rot)  # x along the road (east = outside), y across it (north)

    def ground(x: float, y: float) -> float:
        return terrain.sample(*fr.w(x, y))

    def box(x: float, y: float, z0: float, z1: float, hx: float, hy: float, side: str, top: str | None = None) -> None:
        add_box_vc(bm, col, *fr.w(x, y), z0, z1, hx, hy, rgb(side), rgb(top or side), rot_rad=rot)

    # --- outer gate: two cream pillars with terracotta plinths and stepped caps --------------------
    zr = max(ground(0.0, -PILLAR_Y), ground(0.0, PILLAR_Y)) + ROAD_Z
    for s in (-1.0, 1.0):
        y = s * PILLAR_Y
        z0 = ground(0.0, y) - 0.4
        box(0.0, y, z0, zr + 0.45, PILLAR_HW + 0.06, PILLAR_HW + 0.06, C_TERRA)
        box(0.0, y, zr + 0.45, zr + PILLAR_H - 0.55, PILLAR_HW, PILLAR_HW, C_CREAM)
        box(0.0, y, zr + PILLAR_H - 0.55, zr + PILLAR_H - 0.3, PILLAR_HW + 0.1, PILLAR_HW + 0.1, C_TERRA)
        box(0.0, y, zr + PILLAR_H - 0.3, zr + PILLAR_H - 0.12, PILLAR_HW + 0.05, PILLAR_HW + 0.05, C_CREAM)
        box(0.0, y, zr + PILLAR_H - 0.12, zr + PILLAR_H + 0.1, PILLAR_HW - 0.12, PILLAR_HW - 0.12, C_TERRA)
        # iron leaf swung open inward, lying along the kerb: rails, end stile and vertical bars
        yl = s * (PILLAR_Y - PILLAR_HW - 0.08)
        xa, xb = -PILLAR_HW, -PILLAR_HW - LEAF_LEN
        za = ground(-PILLAR_HW - LEAF_LEN / 2, yl) + ROAD_Z
        iron = rgb(C_IRON)
        for z_lo, z_hi in ((za + 0.1, za + 0.18), (za + LEAF_H - 0.08, za + LEAF_H)):
            _plate(bm, col, fr, (xa, yl), (xb, yl), z_lo, z_hi, iron)
        n = max(2, round(LEAF_LEN / BAR_STEP))
        for k in range(n + 1):
            x = xa + (xb - xa) * k / n
            _plate(bm, col, fr, (x - 0.025, yl), (x + 0.025, yl), za + 0.1, za + LEAF_H, iron)

    # --- Dhanlaxmi Bank ATM kiosk ----------------------------------------------------------------
    (xa, xb), (ya, yb) = ATM_X, ATM_Y
    corners = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
    zs = [ground(x, y) for x, y in corners]
    zf = max(zs) + ATM_PLINTH  # kiosk floor on top of the plinth
    cx, cy, hx, hy = (xa + xb) / 2, (ya + yb) / 2, (xb - xa) / 2, (yb - ya) / 2
    box(cx, cy, min(zs) - 0.4, zf, hx + 0.08, hy + 0.08, C_PLINTH)
    box(cx, cy, zf, zf + ATM_WALL_H, hx, hy, C_CREAM)
    zr0 = zf + ATM_WALL_H
    box(cx, cy, zr0, zr0 + 0.22, hx + 0.6, hy + 0.6, C_TERRA, C_CREAM)  # overhanging roof, terracotta edge
    # front (road side, -y): dark glass door left of centre, light poster panel right of it
    glass, poster = rgb(C_GLASS), rgb(C_POSTER)
    _pane(bm, col, fr, (xa + 0.35, ya), (xa + 1.55, ya), zf + 0.05, zf + 2.3, (0.0, -1.0), glass)
    _pane(bm, col, fr, (xa + 1.85, ya), (xb - 0.35, ya), zf + 0.4, zf + 2.2, (0.0, -1.0), poster)
    _pane(bm, col, fr, (xb, ya + 0.5), (xb, yb - 0.6), zf + 0.9, zf + 2.0, (1.0, 0.0), poster)
    _pane(bm, col, fr, (xa, yb - 0.6), (xa, ya + 0.5), zf + 1.0, zf + 2.1, (-1.0, 0.0), glass)
    # granite steps down from the door towards the road
    sx = xa + 0.95
    tread = 0.32
    for k in range(STEP_N):
        top = zf - k * (ATM_PLINTH / STEP_N)
        y_front = ya - (k + 1) * tread
        box(sx, (ya + y_front) / 2 - 0.04, min(zs) - 0.3, top, 0.95, (ya - y_front) / 2 + 0.04, C_GRANITE)
    # purple sign box on the roof front with white "ATM"
    sz0, sz1 = zr0 + 0.22, zr0 + 1.35
    sy0 = ya - 0.45
    box(cx, sy0 + 0.22, sz0, sz1, hx - 0.1, 0.22, C_PURPLE)
    _letters(bm, col, fr, "ATM", cx, sy0 - 0.02, sz0 + 0.18, sz1 - 0.18, rgb(C_WHITE))

    # footpath from beside the ATM to the AB-2 <-> IT Canteen footbridge
    afr = _Frame(*ah.to_xy(0.0, 0.0), ah.ROTATION_RAD)
    for rect in FOOTPATH_RECTS:
        _path_rect(bm, col, afr, rect, terrain, rgb(C_PAVERS), rgb(C_KERB), context)

    ring = [fr.w(x, y) for x, y in ((xa - 0.8, ya - 1.6), (xb + 0.8, ya - 1.6), (xb + 0.8, yb + 0.8), (xa - 0.8, yb + 0.8))]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs), min(ys), max(xs), max(ys)), [ring]))
    print(f"  Hostel outer gate at u {GATE_UV[0]}: road z {zr:.2f}; ATM floor {zf:.2f}")

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_HostelAtmGate")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_HostelAtmGate"))
        obj = bpy.data.objects.new("GROUND_HostelAtmGate", mesh)
        bpy.context.scene.collection.objects.link(obj)


def _plate(bm: bmesh.types.BMesh, col: Any, fr: _Frame, a: tuple[float, float], b: tuple[float, float],
           z0: float, z1: float, rgba: Any) -> None:
    """Thin double-sided vertical strip from a to b (frame coords) - iron bars and rails."""
    v = [bm.verts.new((*fr.w(*a), z0)), bm.verts.new((*fr.w(*b), z0)),
         bm.verts.new((*fr.w(*b), z1)), bm.verts.new((*fr.w(*a), z1))]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)
    add_quad_vc(bm, col, v[3], v[2], v[1], v[0], rgba)


def _letters(bm: bmesh.types.BMesh, col: Any, fr: _Frame, text: str, x_mid: float, y_face: float,
             z0: float, z1: float, rgba: Any) -> None:
    """Block letters on a face looking towards -y, readable left-to-right from the road."""
    px = (z1 - z0) / 7.0
    cols = len(text) * 6 - 1
    x_start = x_mid - cols * px / 2.0
    for i, ch in enumerate(text):
        for r, row in enumerate(_FONT[ch]):
            c = 0
            while c < 5:
                if row[c] != "1":
                    c += 1
                    continue
                run = c
                while run < 5 and row[run] == "1":
                    run += 1
                xa = x_start + (i * 6 + c) * px
                xb = x_start + (i * 6 + run) * px
                zt = z1 - r * px
                _pane(bm, col, fr, (xa, y_face), (xb, y_face), zt - px, zt, (0.0, -1.0), rgba)
                c = run
