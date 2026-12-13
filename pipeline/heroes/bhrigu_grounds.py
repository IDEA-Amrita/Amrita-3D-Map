"""Bhrigu Bhavanam's front grounds, from the owner's ground photo (refs/bhrigu_irl_front.webp).

Facing the building: a lawn strip along the wall, then a rubble-stone kerb, then a wide plaza of grey stone
slabs in running bond. A concrete path runs from the canopied entrance across the lawn and through a gap in
the kerb to the plaza. Dust bins stand in the white gaps beside the entrance and areca palms along the wall;
everything is mirrored about the entrance centre line so the left and right halves of the front are equal.

Ground layers sit 4-6 cm apart on the level pad (terrain_utils.bhrigu_grade) and live in two small objects,
so Draco keeps its position grid at ~1 cm (the campus-wide accents object has a 13 cm grid and flickers).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import BHRIGU_LEVEL_M, bhrigu_to_xy
from hero_models.geom_helpers import add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

GROUND_OBJ = "GROUND_BhriguPlaza"
CASTER_OBJ = "STATIC_HeroAccents_Bhrigu"

G = BHRIGU_LEVEL_M
LENGTH_U = 79.2
CENTRE_U = LENGTH_U / 2.0
KERB_V = -10.5
KERB_W = 0.5
PLAZA = (-4.0, LENGTH_U + 4.0, -23.0, KERB_V - KERB_W / 2.0)
PATH_HALF = 3.2
APRON_HALF = 5.4
APRON_FRONT_V = -8.6

_HEX = {
    "joint": "#9B978D",
    "slab_a": "#BDB8AD", "slab_b": "#B2ADA2", "slab_c": "#C5C0B4",
    "path": "#CBC7BD", "apron": "#D3CFC5",
    "kerb_a": "#85807A", "kerb_b": "#9A9387", "kerb_c": "#736E68", "kerb_d": "#A39B8C",
    "bin_green": "#2F6B3C", "bin_blue": "#2A5FA3", "bin_lid": "#233A2A",
    "palm_a": "#4F8B3B", "palm_b": "#62A046", "palm_trunk": "#7A6A55",
}


def _hash(i: int) -> float:
    return ((i * 2654435761) % 1000) / 1000.0


def _open(name: str, context: dict[str, Any]) -> tuple[Any, Any, Any]:
    import bpy

    obj = bpy.data.objects.get(name)
    if obj is None:
        mesh = bpy.data.meshes.new(name)
        mesh.materials.append(context["mat_hero_accents"])
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    col = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")
    return obj, bm, col


def _close(bm: Any, obj: Any) -> None:
    bm.normal_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


class _Draw:
    def __init__(self, bm: Any, col: Any) -> None:
        self.bm, self.col = bm, col

    def _v(self, u: float, v: float, z: float) -> Any:
        x, y = bhrigu_to_xy(u, v)
        return self.bm.verts.new((x, y, z))

    def quad(self, pts: list[tuple[float, float, float]], rgba: Any) -> None:
        a, b, c, d = (self._v(*p) for p in pts)
        add_quad_vc(self.bm, self.col, a, b, c, d, rgba)

    def tri(self, pts: list[tuple[float, float, float]], rgba: Any) -> None:
        a, b, c = (self._v(*p) for p in pts)
        add_tri_vc(self.bm, self.col, (a, b, c), rgba)

    def flat(self, u0: float, u1: float, v0: float, v1: float, z: float, rgba: Any) -> None:
        self.quad([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], rgba)

    def box(self, u0: float, u1: float, v0: float, v1: float, z0: float, z1: float, side: Any, top: Any,
            faces: str = "senw") -> None:
        if "s" in faces:
            self.quad([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], side)
        if "e" in faces:
            self.quad([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], side)
        if "n" in faces:
            self.quad([(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)], side)
        if "w" in faces:
            self.quad([(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)], side)
        self.flat(u0, u1, v0, v1, z1, top)


def build_hero(context: dict[str, Any]) -> None:
    c = {k: srgb_hex_to_linear_rgba(h) for k, h in _HEX.items()}
    g_obj, g_bm, g_col = _open(GROUND_OBJ, context)
    ground = _Draw(g_bm, g_col)
    _plaza(ground, c)
    _path_and_apron(ground, c)
    _close(g_bm, g_obj)

    k_obj, k_bm, k_col = _open(CASTER_OBJ, context)
    caster = _Draw(k_bm, k_col)
    _kerb(caster, c)
    _bins(caster, c)
    _palms(caster, c)
    _close(k_bm, k_obj)


def _plaza(d: _Draw, c: dict[str, Any]) -> None:
    """Joint-coloured base with stone slabs 4 cm... above it, in running bond (2.4 x 1.2 m, 5 cm joints)."""
    u0, u1, v0, v1 = PLAZA
    d.flat(u0, u1, v0, v1, G + 0.06, c["joint"])
    tones = (c["slab_a"], c["slab_b"], c["slab_c"])
    sl, sw, gap = 2.4, 1.2, 0.05
    row = 0
    v = v0
    while v < v1 - 1e-6:
        v_hi = min(v + sw, v1)
        off = (sl / 2.0) if row % 2 else 0.0
        u = u0 - off
        n = 0
        while u < u1 - 1e-6:
            a, b = max(u, u0), min(u + sl, u1)
            if b - a > 0.2 and v_hi - v > 0.2:
                d.flat(a + gap, b - gap, v + gap, v_hi - gap, G + 0.12, tones[int(_hash(row * 97 + n * 31 + 7) * 3) % 3])
            u += sl
            n += 1
        v += sw
        row += 1


def _path_and_apron(d: _Draw, c: dict[str, Any]) -> None:
    """Concrete path to the plaza, and the raised entrance apron under the canopy at floor level."""
    d.flat(CENTRE_U - PATH_HALF, CENTRE_U + PATH_HALF, -13.5, APRON_FRONT_V, G + 0.17, c["path"])
    z_floor = G + 0.2
    d.box(CENTRE_U - APRON_HALF, CENTRE_U + APRON_HALF, APRON_FRONT_V, 0.0, G - 0.05, z_floor, c["path"], c["apron"], faces="sew")


def _kerb(d: _Draw, c: dict[str, Any]) -> None:
    """Rubble-stone kerb: irregular blocks 0.5-1.0 m long, tops 28-40 cm up, split by the path gap."""
    tones = (c["kerb_a"], c["kerb_b"], c["kerb_c"], c["kerb_d"])
    u0, u1 = PLAZA[0], PLAZA[1]
    gap0, gap1 = CENTRE_U - PATH_HALF, CENTRE_U + PATH_HALF
    stones: list[tuple[float, float]] = []
    u, i = u0, 0
    while u < u1 - 0.3:
        ln = 0.55 + 0.45 * _hash(i * 13 + 5)
        a, b = u, min(u + ln, u1)
        # keep every block clear of the path gap, symmetric about the centre line
        if b > gap0 and a < gap1:
            if a < gap0 - 0.2:
                stones.append((a, gap0))
            u = gap1
            i += 1
            continue
        stones.append((a, b))
        u = b
        i += 1
    for k, (a, b) in enumerate(stones):
        top = G + 0.28 + 0.12 * _hash(k * 29 + 3)
        wv = 0.06 * (_hash(k * 17 + 11) - 0.5)
        v0, v1 = KERB_V - KERB_W / 2.0 + wv, KERB_V + KERB_W / 2.0 + wv
        tone = tones[int(_hash(k * 7 + 1) * 4) % 4]
        d.box(a + 0.01, b - 0.01, v0, v1, G - 0.1, top, tone, tones[(k + 1) % 4], faces="sn")


def _bins(d: _Draw, c: dict[str, Any]) -> None:
    """Dust bins in the white gaps beside the entrance, mirrored left/right."""
    for sgn in (-1.0, 1.0):
        def m(u: float) -> float:
            return CENTRE_U + sgn * (u - CENTRE_U)

        g0, g1 = sorted((m(CENTRE_U + 10.05), m(CENTRE_U + 10.6)))
        b0, b1 = sorted((m(CENTRE_U + 10.7), m(CENTRE_U + 11.3)))
        d.box(g0, g1, -0.95, -0.4, G + 0.0, G + 0.95, c["bin_green"], c["bin_lid"])
        d.box(b0, b1, -0.95, -0.35, G + 0.0, G + 0.85, c["bin_blue"], c["bin_lid"])


def _palms(d: _Draw, c: dict[str, Any]) -> None:
    """Small areca palms in the lawn strip, a few paces from the wall (symmetric about the entrance)."""
    for sgn in (-1.0, 1.0):
        for du, dv in ((15.0, -4.2), (21.0, -5.0), (27.0, -4.4)):
            pu, pv = CENTRE_U + sgn * du, dv
            d.box(pu - 0.07, pu + 0.07, pv - 0.07, pv + 0.07, G, G + 1.2, c["palm_trunk"], c["palm_trunk"], faces="sn")
            for f in range(8):
                ang = f * math.pi / 4.0 + 0.3
                tu, tv = pu + 1.5 * math.cos(ang), pv + 1.5 * math.sin(ang)
                nu, nv = -math.sin(ang) * 0.2, math.cos(ang) * 0.2
                col = c["palm_a"] if f % 2 else c["palm_b"]
                tip = (tu, tv, G + 1.45)
                l_, r_ = (pu + nu, pv + nv, G + 1.2), (pu - nu, pv - nv, G + 1.2)
                d.tri([l_, r_, tip], col)
                d.tri([r_, l_, tip], col)
