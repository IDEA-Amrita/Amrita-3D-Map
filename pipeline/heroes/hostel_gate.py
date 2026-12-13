"""Modular hero: entrance gate and security checkpost for the Vasishta / Agasthya / Gauthama hostel zone.

Per the owner: coming from Academic Block 2 down to the road and turning right (west), the hostel
zone starts with a gate and a security checkpost. Heading out from the hostels towards AB2, both stand
just after the first road cut - the junction at u 178 (Agasthya's frame) where the road along
Gauthama's east side leaves to the south: the gate across `way/313120155` at u 185.8 (carriageway
~4.8 m wide, centred on v ~137.0), before the fork at u 199 where `way/380829424` leaves to the north,
and the cabin in the corner south of the road, east of the Gauthama road.

- Gate: two square white pillars with salmon-pink bands and caps either side of the carriageway,
  joined overhead by a cross beam (pink band) that is clear of buses and trucks.
- Boom barrier: striped pedestal on the south kerb with a red/white boom lowered across the road
  and a rest post on the north kerb, just outside (east of) the gate.
- Security cabin: small white guard room just past the first road cut (towards AB2), south of the road, with a pink band,
  dark windows on every side, a door facing the road and an overhanging flat roof on a raised plinth.

Everything merges into `STATIC_HeroAccents` (no extra draw call); the cabin plinth is a tree collider.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models import agasthya_hero as ah
from hero_models.geom_helpers import add_box_vc, add_quad_vc, srgb_hex_to_linear_rgba

from .yagnavalkya_courts import _Frame, _make_vcol_material

GATE_UV = (185.8, 137.0)  # carriageway centre at the gate, Agasthya frame
ROAD_DIR_UV = (20.9, 1.2)  # road heading east (towards AB2) along way/313120155
ROAD_Z = 0.23  # campus asphalt sits this far above the terrain
PILLAR_Y = 3.35  # pillar centres either side of the road axis (asphalt half-width ~2.4 m)
PILLAR_HW = 0.45
PILLAR_H = 5.6
BEAM_Z0, BEAM_Z1 = 4.9, 5.6
BOOM_X = 1.6  # boom just outside (east of) the gate line
BOOM_Z = 1.0
# The cabin stands on its own spot: just past the first road cut as you leave the gate towards AB2 - in the
# corner south of the road and east of the road that runs south along Gauthama - facing the road.
CABIN_UV = (189.8, 131.3)
CABIN_DIR_UV = (20.9, 1.2)  # aligned with the road east of the junction
CABIN_X = (-1.35, 1.35)
CABIN_Y = (-1.2, 1.2)  # +y faces the road
CABIN_H = 2.7
PLINTH = 0.35

C_WALL = "#F2EFE8"
C_PINK = "#D9786A"
C_ROOF = "#B5523B"
C_GLASS = "#2E3B46"
C_DOOR = "#6B4A35"
C_PLINTH = "#A9A39A"
C_RED = "#D63333"
C_WHITE = "#F6F4EE"
C_DARK = "#2C3035"
C_YELLOW = "#E5C544"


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
    fr = _Frame(*ah.to_xy(*GATE_UV), rot)  # x along the road (east), y across it (north)

    def ground(x: float, y: float) -> float:
        return terrain.sample(*fr.w(x, y))

    # --- gate: two pillars and an overhead beam -------------------------------------------------
    zr = max(ground(0.0, -PILLAR_Y), ground(0.0, PILLAR_Y)) + ROAD_Z
    for s in (-1.0, 1.0):
        y = s * PILLAR_Y
        z0 = ground(0.0, y) - 0.4
        add_box_vc(bm, col, *fr.w(0.0, y), z0, zr + 2.2, PILLAR_HW, PILLAR_HW, rgb(C_WALL), rgb(C_WALL), rot_rad=rot)
        add_box_vc(bm, col, *fr.w(0.0, y), zr + 2.2, zr + 2.6, PILLAR_HW + 0.03, PILLAR_HW + 0.03,
                   rgb(C_PINK), rgb(C_PINK), rot_rad=rot)
        add_box_vc(bm, col, *fr.w(0.0, y), zr + 2.6, zr + PILLAR_H - 0.25, PILLAR_HW, PILLAR_HW,
                   rgb(C_WALL), rgb(C_WALL), rot_rad=rot)
        add_box_vc(bm, col, *fr.w(0.0, y), zr + PILLAR_H - 0.25, zr + PILLAR_H, PILLAR_HW + 0.12, PILLAR_HW + 0.12,
                   rgb(C_PINK), rgb(C_PINK), rot_rad=rot)
    add_box_vc(bm, col, *fr.w(0.0, 0.0), zr + BEAM_Z0, zr + BEAM_Z1, 0.3, PILLAR_Y - PILLAR_HW,
               rgb(C_PINK), rgb(C_WALL), rot_rad=rot)

    # --- boom barrier lowered across the road -----------------------------------------------------
    py = -PILLAR_Y + 0.15
    pz = ground(BOOM_X, py) + ROAD_Z
    add_box_vc(bm, col, *fr.w(BOOM_X, py), pz - 0.3, pz + 0.6, 0.22, 0.22, rgb(C_YELLOW), rgb(C_DARK), rot_rad=rot)
    add_box_vc(bm, col, *fr.w(BOOM_X, py), pz + 0.6, pz + 1.15, 0.22, 0.22, rgb(C_DARK), rgb(C_DARK), rot_rad=rot)
    segs = 6
    y0, y1 = py + 0.25, PILLAR_Y - 0.5
    for i in range(segs):
        a = y0 + (y1 - y0) * i / segs
        b = y0 + (y1 - y0) * (i + 1) / segs
        c = rgb(C_RED) if i % 2 == 0 else rgb(C_WHITE)
        add_box_vc(bm, col, *fr.w(BOOM_X, (a + b) / 2), pz + BOOM_Z - 0.06, pz + BOOM_Z + 0.06, 0.06, (b - a) / 2,
                   c, c, rot_rad=rot)
    rz = ground(BOOM_X, PILLAR_Y - 0.3) + ROAD_Z
    add_box_vc(bm, col, *fr.w(BOOM_X, PILLAR_Y - 0.3), rz - 0.3, rz + BOOM_Z - 0.06, 0.07, 0.07,
               rgb(C_DARK), rgb(C_YELLOW), rot_rad=rot)

    # --- security cabin ---------------------------------------------------------------------------
    rot = ah.ROTATION_RAD + math.atan2(CABIN_DIR_UV[1], CABIN_DIR_UV[0])
    fr = _Frame(*ah.to_xy(*CABIN_UV), rot)
    (xa, xb), (ya, yb) = CABIN_X, CABIN_Y
    corners = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
    zs = [ground(x, y) for x, y in corners]
    zf = max(zs) + PLINTH
    cx, cy, hx, hy = (xa + xb) / 2, (ya + yb) / 2, (xb - xa) / 2, (yb - ya) / 2
    add_box_vc(bm, col, *fr.w(cx, cy), min(zs) - 0.4, zf, hx + 0.4, hy + 0.4, rgb(C_PLINTH), rgb(C_PLINTH), rot_rad=rot)
    add_box_vc(bm, col, *fr.w(cx, cy), zf, zf + CABIN_H, hx, hy, rgb(C_WALL), rgb(C_WALL), rot_rad=rot)
    add_box_vc(bm, col, *fr.w(cx, cy), zf + CABIN_H - 0.45, zf + CABIN_H - 0.2, hx + 0.02, hy + 0.02,
               rgb(C_PINK), rgb(C_PINK), rot_rad=rot)
    add_box_vc(bm, col, *fr.w(cx, cy), zf + CABIN_H, zf + CABIN_H + 0.18, hx + 0.45, hy + 0.45,
               rgb(C_ROOF), rgb(C_ROOF), rot_rad=rot)
    glass, door = rgb(C_GLASS), rgb(C_DOOR)
    wz0, wz1 = zf + 1.0, zf + 1.9
    # windows: wide one on each long side (the north one looks onto the road), small ones at the ends
    road_y, back_y, s = (ya, yb, -1.0) if ya > 0 else (yb, ya, 1.0)  # wall facing the road, and the far wall
    _pane(bm, col, fr, (xa + 0.35, road_y), (xb - 1.3, road_y), wz0, wz1, (0.0, s), glass)  # road side
    _pane(bm, col, fr, (xb - 0.95, road_y), (xb - 0.2, road_y), zf + 0.05, zf + 2.05, (0.0, s), door)  # door
    _pane(bm, col, fr, (xb - 0.35, back_y), (xa + 0.35, back_y), wz0, wz1, (0.0, -s), glass)
    _pane(bm, col, fr, (xb, ya + 0.5), (xb, yb - 0.5), wz0, wz1, (1.0, 0.0), glass)  # faces the gate
    _pane(bm, col, fr, (xa, yb - 0.5), (xa, ya + 0.5), wz0, wz1, (-1.0, 0.0), glass)

    ring = [fr.w(x, y) for x, y in ((xa - 0.6, ya - 0.6), (xb + 0.6, ya - 0.6), (xb + 0.6, yb + 0.6), (xa - 0.6, yb + 0.6))]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    context["solid_colliders"].append(((min(xs), min(ys), max(xs), max(ys)), [ring]))
    print(f"  Hostel gate at u {GATE_UV[0]}: road z {zr:.2f}, cabin floor {zf:.2f}")

    bm.normal_update()
    if host is not None:
        bm.to_mesh(host.data)
        host.data.update()
        bm.free()
    else:
        mesh = bpy.data.meshes.new("GROUND_HostelGate")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(context.get("mat_hero_accents") or _make_vcol_material("MAT_HostelGate"))
        obj = bpy.data.objects.new("GROUND_HostelGate", mesh)
        bpy.context.scene.collection.objects.link(obj)


def _pane(bm: bmesh.types.BMesh, col: Any, fr: _Frame, a: tuple[float, float], b: tuple[float, float],
          z0: float, z1: float, out: tuple[float, float], rgba: Any) -> None:
    """Flat window/door quad 2 cm proud of a cabin wall, wound to face `out` (frame axes)."""
    off = 0.02
    if (b[1] - a[1]) * out[0] - (b[0] - a[0]) * out[1] < 0:  # (b - a) x up must point along `out`
        a, b = b, a
    (ax, ay), (bx, by) = (a[0] + out[0] * off, a[1] + out[1] * off), (b[0] + out[0] * off, b[1] + out[1] * off)
    v = [bm.verts.new((*fr.w(ax, ay), z0)), bm.verts.new((*fr.w(bx, by), z0)),
         bm.verts.new((*fr.w(bx, by), z1)), bm.verts.new((*fr.w(ax, ay), z1))]
    add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)
