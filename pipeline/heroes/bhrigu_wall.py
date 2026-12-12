"""Compound wall round Bhrigu Bhavanam (the owner's red outline on the top view, 2026-12-13).

A 1.5-storey wall (1.5 x 3.2 m = 4.8 m) on a rectangle about 11 m outside the building and 30 m / 10 m out in
front / behind: grey panels between darker grey pillars with a cap, in the building frame (u along the front,
v north). One gate opening on the south side, towards the east end, as marked. The base and top follow the
terrain panel by panel, so the wall stays on the ground where the pad blends back into the hillside.
The plan is symmetric about the building's centre line; only the opening is off-centre, as marked.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import bhrigu_to_xy
from hero_models.geom_helpers import add_quad_vc, srgb_hex_to_linear_rgba

OBJ = "STATIC_HeroAccents_BhriguWall"
U0, U1, V0, V1 = -11.0, 90.2, -30.0, 79.0   # wall rectangle (building is u 0..79.2, v 0..69)
HEIGHT = 1.5 * 3.2                           # one and a half floors
THICK = 0.35
PILLAR = 0.7
PILLAR_EXTRA = 0.45
PITCH = 5.0
GATE_U0, GATE_U1 = 73.5, 84.5                # opening in the south side


def _hex(h: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(h)


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    terrain = context["terrain"]
    obj = bpy.data.objects.get(OBJ)
    if obj is None:
        mesh = bpy.data.meshes.new(OBJ)
        mesh.materials.append(context["mat_hero_accents"])
        obj = bpy.data.objects.new(OBJ, mesh)
        bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    panel_c, pillar_c, cap_c = _hex("#A7A8A5"), _hex("#8C8D8A"), _hex("#6E6F6C")

    def zg(u: float, v: float) -> float:
        return terrain.sample(*bhrigu_to_xy(u, v))

    def vert(u: float, v: float, z: float) -> Any:
        return bm.verts.new((*bhrigu_to_xy(u, v), z))

    def quad(p: list[tuple[float, float, float]], rgba: Any) -> None:
        a, b, c, d = (vert(*q) for q in p)
        add_quad_vc(bm, col, a, b, c, d, rgba)

    def post(uc: float, vc: float, extra: float) -> None:
        h = PILLAR / 2.0
        z0 = min(zg(uc + du, vc + dv) for du in (-h, h) for dv in (-h, h)) - 0.3
        z1 = zg(uc, vc) + HEIGHT + extra
        c4 = [(uc - h, vc - h), (uc + h, vc - h), (uc + h, vc + h), (uc - h, vc + h)]
        for i in range(4):
            (au, av), (bu, bv) = c4[i], c4[(i + 1) % 4]
            quad([(au, av, z0), (bu, bv, z0), (bu, bv, z1), (au, av, z1)], pillar_c)
        quad([(u, v, z1) for u, v in c4], cap_c)

    def panel(a: tuple[float, float], b: tuple[float, float]) -> None:
        """Panel from a to b (CCW rectangle walk, so outward is to the right), sloped to follow the ground."""
        za0, zb0 = zg(*a) - 0.3, zg(*b) - 0.3
        za1, zb1 = zg(*a) + HEIGHT, zg(*b) + HEIGHT
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy)
        nu, nv = dy / ln * THICK / 2.0, -dx / ln * THICK / 2.0     # outward half thickness
        ao, bo = (a[0] + nu, a[1] + nv), (b[0] + nu, b[1] + nv)
        ai, bi = (a[0] - nu, a[1] - nv), (b[0] - nu, b[1] - nv)
        quad([(*ao, za0), (*bo, zb0), (*bo, zb1), (*ao, za1)], panel_c)            # outer face
        quad([(*bi, zb0), (*ai, za0), (*ai, za1), (*bi, zb1)], panel_c)            # inner face
        quad([(*ai, za1), (*ao, za1), (*bo, zb1), (*bi, zb1)], cap_c)              # top

    corners = [(U0, V0), (U1, V0), (U1, V1), (U0, V1)]
    for i in range(4):
        (au, av), (bu, bv) = corners[i], corners[(i + 1) % 4]
        ln = math.hypot(bu - au, bv - av)
        n = max(1, round(ln / PITCH))
        nodes = [(au + (bu - au) * k / n, av + (bv - av) * k / n) for k in range(n + 1)]
        south = i == 0
        # snap nodes next to the gate onto it so the posts frame the opening
        if south:
            nodes = sorted({*nodes, (GATE_U0, V0), (GATE_U1, V0)}, key=lambda p: p[0])
            nodes = [p for p in nodes if not (GATE_U0 + 0.01 < p[0] < GATE_U1 - 0.01)]
        for k in range(len(nodes) - 1):
            a, b = nodes[k], nodes[k + 1]
            if south and abs(a[0] - GATE_U0) < 0.01 and abs(b[0] - GATE_U1) < 0.01:
                continue                                    # the opening
            panel(a, b)
        for k, p in enumerate(nodes):
            big = k in (0, len(nodes) - 1) or (south and (abs(p[0] - GATE_U0) < 0.01 or abs(p[0] - GATE_U1) < 0.01))
            post(p[0], p[1], PILLAR_EXTRA * (1.6 if big else 1.0))
    bm.normal_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()
