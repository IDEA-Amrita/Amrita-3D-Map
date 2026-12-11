"""Hostel garden with shade-net sheds north of the tennis courts (the user's marked map, 2026-12-02).

References: refs/maitheyi_overview_marked.webp (green box) and refs/maitheyi_garden_top.webp (close top
view), checked against the Esri tile, where the same blue structure shows at x 111-139, y -296...-317.
It replaces OSM way/380925361, which was extruded as a three-floor block.

Layout, in the tennis-court frame (u east, v north, origin at the courts' centre, rotated 4.2 deg):
  - A shade-net structure shaped like an "E" lying on its back: a 28 m bar along the north, legs down
    the west and east sides and a central covered walk running south.
  - Four polythene tunnel sheds (half-round, running north-south) tucked under the bar, two in each bay.
  - Below the sheds, two plots: the west one bare soil with a round planting bed, the east one with a
    round lawn.
  - North of the structure, a nursery terrace with raised bed rows either side of a central aisle that
    meets the new garden path from the loop road.
Both terraces sit on levelled pads (the ground falls ~1 m southward), edged in laterite. They are not
scatter-time tree colliders (that would reshuffle the campus trees); `maitheyi_hero.keep_scattered_tree`
clears trees off them after the scatter instead.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from hero_models.geom_helpers import add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

from . import tennis_courts as tennis

# Pads (u0, u1, v0, v1) in the tennis frame
PAD_STRUCTURE = (-15.5, 15.5, 29.5, 52.5)
PAD_NURSERY = (-15.5, 15.5, 52.5, 69.0)
PADS = (PAD_STRUCTURE, PAD_NURSERY)

NET_H = 3.0
BAR = (-13.8, 13.8, 46.5, 51.5)
LEGS = ((-13.3, -10.3, 34.5, 46.5), (9.8, 13.3, 39.3, 46.5), (-2.2, 2.2, 31.5, 46.5))
TUNNELS = ((-10.3, -7.1), (-7.1, -3.0), (2.2, 5.6), (5.6, 9.6))
TUNNEL_V = (40.2, 46.5)
PLOTS = ((-10.3, -2.2, 33.7, 40.2), (2.2, 9.6, 34.5, 40.2))
ROUND_BED = (-6.3, 37.0, 2.3)
ROUND_LAWN = (5.9, 37.3, 2.6)

_HEX = {
    "pad": "#7D9A5A",        # garden ground between the beds
    "edge": "#A9714F",       # laterite pad edge
    "soil": "#B69B78",
    "nursery_soil": "#A88966",
    "bed": "#5E8F45",
    "round_bed": "#4C7A3A",
    "lawn": "#8DBB5E",
    "paving": "#9A958A",
    "aisle": "#CFC3AE",
    "net": "#46677B",        # blue-grey shade net, as in both top views
    "post": "#5C656D",
    "poly": "#7E9FAE",
    "poly_end": "#5D7C8A",
}


class _Fr:
    def __init__(self) -> None:
        self.cx, self.cy = tennis.CENTER_XY
        r = math.radians(tennis.ROT_DEG)
        self.ca, self.sa = math.cos(r), math.sin(r)

    def w(self, u: float, v: float) -> tuple[float, float]:
        return (self.cx + u * self.ca - v * self.sa, self.cy + u * self.sa + v * self.ca)

    def uv(self, x: float, y: float) -> tuple[float, float]:
        dx, dy = x - self.cx, y - self.cy
        return (dx * self.ca + dy * self.sa, -dx * self.sa + dy * self.ca)


FR = _Fr()


def in_garden(x: float, y: float, margin: float = 1.5) -> bool:
    """True inside either terrace (plus margin): tennis belt trees and scatter skip it."""
    u, v = FR.uv(x, y)
    return any(p[0] - margin <= u <= p[1] + margin and p[2] - margin <= v <= p[3] + margin for p in PADS)


def garden_tree_spots() -> list[tuple[float, float, int, float]]:
    """Ornamental palms at the garden corners and along the nursery edge, world (x, y, type, scale)."""
    spots = ((-17.5, 33.0, 0, 0.9), (17.5, 33.0, 0, 0.9), (-17.5, 47.0, 1, 0.95), (17.5, 47.0, 1, 0.9),
             (-17.5, 62.0, 0, 0.85), (17.5, 62.0, 0, 0.85))
    return [(*FR.w(u, v), t, s) for u, v, t, s in spots]


def _pad_z(terrain: Any, pad: tuple[float, float, float, float]) -> tuple[float, float]:
    u0, u1, v0, v1 = pad
    zs = [terrain.sample(*FR.w(u0 + (u1 - u0) * i / 4.0, v0 + (v1 - v0) * j / 4.0)) for i in range(5) for j in range(5)]
    return max(zs) + 0.08, min(zs) - 0.6


def build_hero(context: dict[str, Any]) -> None:
    """Terraces and beds go into the tennis courts' ground object, nets/posts/tunnels into their caster
    object (see tennis_courts.GROUND_OBJ): small objects keep Draco's position grid at ~1 cm, where the
    campus-wide STATIC_HeroAccents (13 cm) made the paving, soil, beds and net roofs z-fight."""
    terrain = context["terrain"]
    ground_obj, caster_obj = tennis.get_precinct_objects(context)
    c = {k: srgb_hex_to_linear_rgba(h) for k, h in _HEX.items()}

    def flat(bm, col, r, z, rgba):
        u0, u1, v0, v1 = r
        v = [bm.verts.new((*FR.w(u, vv), z)) for u, vv in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        add_quad_vc(bm, col, v[0], v[1], v[2], v[3], rgba)

    def sides(bm, col, r, z0, z1, rgba, skip=()):
        u0, u1, v0, v1 = r
        corners = [FR.w(u0, v0), FR.w(u1, v0), FR.w(u1, v1), FR.w(u0, v1)]
        for i in range(4):  # outward faces; edge i runs from corner i to corner i + 1 (0 = south, 2 = north)
            if i in skip:
                continue
            a, b = corners[i], corners[(i + 1) % 4]
            q = [bm.verts.new((*a, z0)), bm.verts.new((*b, z0)), bm.verts.new((*b, z1)), bm.verts.new((*a, z1))]
            add_quad_vc(bm, col, q[0], q[1], q[2], q[3], rgba)

    def disc(bm, col, cu, cv, r, z, rgba, n=10):
        ctr = bm.verts.new((*FR.w(cu, cv), z))
        ring = [bm.verts.new((*FR.w(cu + r * math.cos(2 * math.pi * i / n), cv + r * math.sin(2 * math.pi * i / n)), z)) for i in range(n)]
        for i in range(n):
            add_tri_vc(bm, col, (ctr, ring[i], ring[(i + 1) % n]), rgba)

    pad_z = {pad: _pad_z(terrain, pad) for pad in PADS}
    z_s, z_n = pad_z[PAD_STRUCTURE][0], pad_z[PAD_NURSERY][0]

    # -- Ground: terraces, paving, plots, beds. Layers step 5 cm apart; nothing overlaps within a layer.
    bm, col = tennis.open_bmesh(ground_obj)
    for pad in PADS:
        z_top, z_bot = pad_z[pad]
        # The terraces share the v = 52.5 edge: only the higher one skirts it (no back-to-back faces there)
        lower_shared = (2,) if pad is PAD_STRUCTURE and z_s <= z_n else (0,) if pad is PAD_NURSERY and z_n < z_s else ()
        sides(bm, col, pad, z_bot, z_top, c["edge"], skip=lower_shared)
        flat(bm, col, pad, z_top, c["pad"] if pad is PAD_STRUCTURE else c["nursery_soil"])
    for r in (BAR, *LEGS):
        flat(bm, col, r, z_s + 0.05, c["paving"])
    for r in PLOTS:
        flat(bm, col, r, z_s + 0.05, c["soil"])
    disc(bm, col, *ROUND_BED, z_s + 0.10, c["round_bed"])
    disc(bm, col, *ROUND_LAWN, z_s + 0.10, c["lawn"])
    flat(bm, col, (-1.2, 1.2, PAD_NURSERY[2], PAD_NURSERY[3]), z_n + 0.05, c["aisle"])
    vv = PAD_NURSERY[2] + 1.6
    while vv + 1.3 <= PAD_NURSERY[3] - 1.0:
        for u0, u1 in ((-14.0, -2.2), (2.2, 14.0)):
            bed = (u0, u1, vv, vv + 1.3)
            sides(bm, col, bed, z_n - 0.02, z_n + 0.15, c["nursery_soil"])  # raised bed, not a floating sheet
            flat(bm, col, bed, z_n + 0.15, c["bed"])
        vv += 2.6
    tennis.close_bmesh(bm, ground_obj)

    # -- Caster: shade-net roofs on posts, polythene tunnels ------------------------------------------
    bm, col = tennis.open_bmesh(caster_obj)

    def post(u, v, z0, z1):
        h = 0.07
        pts = [FR.w(u - h, v - h), FR.w(u + h, v - h), FR.w(u + h, v + h), FR.w(u - h, v + h)]
        for i in range(4):
            a, b = pts[i], pts[(i + 1) % 4]
            q = [bm.verts.new((*a, z0)), bm.verts.new((*b, z0)), bm.verts.new((*b, z1)), bm.verts.new((*a, z1))]
            add_quad_vc(bm, col, q[0], q[1], q[2], q[3], c["post"])

    z = z_s
    for r in (BAR, *LEGS):
        # One roof layer only: the material is double-sided, so it also reads from below. (A separate
        # underside 2 cm lower used to z-fight with it from above.)
        flat(bm, col, r, z + NET_H, c["net"])
        u0, u1, v0, v1 = r
        nu = max(1, round((u1 - u0) / 5.0))
        nv = max(1, round((v1 - v0) / 5.0))
        for i in range(nu + 1):
            for j in (0, nv) if nu > 1 else range(nv + 1):
                post(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv, z - 0.02, z + NET_H)
    # Polythene tunnel sheds: half-round, axis north-south, ends closed
    segs, rise = 6, 2.5
    v0, v1 = TUNNEL_V
    for u0, u1 in TUNNELS:
        half, uc = (u1 - u0) / 2.0 - 0.1, (u0 + u1) / 2.0
        arc = [(uc - half * math.cos(math.pi * i / segs), z - 0.02 + (rise + 0.02) * math.sin(math.pi * i / segs)) for i in range(segs + 1)]
        for i in range(segs):
            (ua, za), (ub, zb) = arc[i], arc[i + 1]
            q = [bm.verts.new((*FR.w(ua, v0), za)), bm.verts.new((*FR.w(ub, v0), zb)),
                 bm.verts.new((*FR.w(ub, v1), zb)), bm.verts.new((*FR.w(ua, v1), za))]
            add_quad_vc(bm, col, q[0], q[1], q[2], q[3], c["poly"])
        ctr = bm.verts.new((*FR.w(uc, v0), z - 0.02))
        for i in range(segs):  # south end (the north end is under the net bar)
            (ua, za), (ub, zb) = arc[i], arc[i + 1]
            add_tri_vc(bm, col, (ctr, bm.verts.new((*FR.w(ub, v0), zb)), bm.verts.new((*FR.w(ua, v0), za))), c["poly_end"])
    tennis.close_bmesh(bm, caster_obj)
    print("  Maitheyi garden: shade-net sheds, tunnels, plots and nursery beds")
