"""The built edges of the Main Ground, surveyed from the owner's photos and video of 21 Dec 2026.

East: a white stand 178 m long and ten tiers high (four terracotta stairs, the India map on a rounded rostrum in
the middle). North: a dark stone wall with low white benches, ending in a planted bank with two smaller walls.
Positions were solved from the photos (goals and pavilion as fixed points, satellite for scale) and agree
between two viewpoints to within about a metre.

Everything is drawn in the ground's (u, v) frame (`terrain_utils.MG_*`): u across to the east, v north.
Not a hero of its own (leading underscore): `main_ground.py` calls `build_stands` into its mesh.
"""

from __future__ import annotations

from typing import Any

from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import terrain_utils as tu
from hero_models.site_kit import Site, seen

FRONT_U, BACK_U = tu.MG_STAND_FRONT_U, tu.MG_STAND_BACK_U
SOUTH_V, NORTH_V = tu.MG_STAND_V
TOP_M = tu.MG_STAND_TOP_M
TIERS = 10
STAIRS_V = (-57.0, -15.25, 26.25, 68.0)
STAIR_HALF = 1.3
ROSTRUM_V = 5.6
WALL_V = tu.MG_NORTH_WALL_V
WALL_U = (-45.0, 32.0)
BENCHES_U = ((-44.3, -30.5), (-28.4, -2.5), (0.7, 26.6))

C = {k: seen(v) for k, v in {
    "tread": "#ECE9E0", "riser": "#CFCBC0", "side": "#C4C0B5", "parapet": "#E3E0D6",
    "stair": "#C0764E", "stair_b": "#9F5C3B",
    "slate": "#4C5259", "slate_b": "#575E66", "cap": "#D9D6CD", "earth": "#A57F57", "earth_b": "#8F6D4A",
    "deck": "#A48C6C", "verge": "#35592F", "sea": "#62B0DA", "land": "#C79A52", "land_g": "#6FA353", "saffron": "#D98536",
    "white": "#F0EFEA", "steel": "#8C9299", "lamp": "#E8E6DF",
}.items()}

# Outline of India for the rostrum panel, (right, up) as fractions of the panel
INDIA = [(0.34, 0.97), (0.44, 0.93), (0.42, 0.84), (0.55, 0.74), (0.66, 0.72), (0.76, 0.76), (0.94, 0.74),
         (0.86, 0.60), (0.74, 0.62), (0.66, 0.54), (0.55, 0.42), (0.47, 0.28), (0.42, 0.10), (0.37, 0.24),
         (0.28, 0.42), (0.22, 0.54), (0.08, 0.58), (0.20, 0.64), (0.14, 0.70), (0.30, 0.80), (0.28, 0.90)]


def _face_west(k: Any, u: float, v0: float, v1: float, z0: float, z1: float, rgba: Any) -> None:
    k.quad([(u, v1, z0), (u, v0, z0), (u, v0, z1), (u, v1, z1)], rgba)


def _face_south(k: Any, v: float, u0: float, u1: float, z0: float, z1: float, rgba: Any) -> None:
    k.quad([(u0, v, z0), (u1, v, z0), (u1, v, z1), (u0, v, z1)], rgba)


def _face_north(k: Any, v: float, u0: float, u1: float, z0: float, z1: float, rgba: Any) -> None:
    k.quad([(u1, v, z0), (u0, v, z0), (u0, v, z1), (u1, v, z1)], rgba)


def _top(k: Any, u0: float, u1: float, v0: float, v1: float, z: float, rgba: Any) -> None:
    k.quad([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], rgba)


def _white_stand(site: Site, z: float) -> None:
    k = site.kit
    run, rise = (BACK_U - 0.3 - FRONT_U) / TIERS, TOP_M / TIERS
    cuts = [SOUTH_V, *(v + d for v in STAIRS_V for d in (-STAIR_HALF, STAIR_HALF)), NORTH_V]
    for v0, v1 in zip(cuts[::2], cuts[1::2]):  # the seating between two stairs
        for i in range(TIERS):
            u = FRONT_U + i * run
            z0, z1 = z + i * rise - (0.2 if i == 0 else 0.0), z + (i + 1) * rise
            _face_west(k, u, v0, v1, z0, z1, C["riser"])
            _top(k, u, u + run, v0, v1, z1, C["tread"])
            if v0 == SOUTH_V:  # stepped end walls; between sections the stairs fill the gap
                _face_south(k, v0, u, BACK_U - 0.3, z0, z1, C["side"])
            if v1 == NORTH_V:
                _face_north(k, v1, u, BACK_U - 0.3, z0, z1, C["side"])
        k.box((BACK_U - 0.3, BACK_U + 0.1, v0, v1), z - 0.2, z + TOP_M + 0.6, C["parapet"])
    steps = TIERS * 2
    for v in STAIRS_V:
        for i in range(steps):
            u = FRONT_U + i * run / 2
            z0, z1 = z + i * rise / 2 - (0.2 if i == 0 else 0.0), z + (i + 1) * rise / 2
            _face_west(k, u - 0.02, v - STAIR_HALF, v + STAIR_HALF, z0, z1, C["stair_b"])
            _top(k, u - 0.02, u + run / 2, v - STAIR_HALF, v + STAIR_HALF, z1, C["stair"])
        _top(k, BACK_U - 0.3, BACK_U + 0.1, v - STAIR_HALF, v + STAIR_HALF, z + TOP_M, C["stair"])


def _rostrum(site: Site, z: float) -> None:
    """Rounded white platform standing out of the middle of the stand, with the India map on its flat face."""
    k, v = site.kit, ROSTRUM_V
    face = FRONT_U + 1.1
    plan = [(BACK_U, -3.4), (face + 1.8, -3.2), (face + 0.6, -2.4), (face, -1.4),
            (face, 1.4), (face + 0.6, 2.4), (face + 1.8, 3.2), (BACK_U, 3.4)]  # (u, dv)
    deck = z + TOP_M + 0.2
    for (ua, a), (ub, b) in zip(plan, plan[1:]):  # south to north, seen from the turf
        k.quad([(ub, v + b, z - 0.2), (ua, v + a, z - 0.2), (ua, v + a, deck), (ub, v + b, deck)], C["white"])
        k.tri([(BACK_U, v, deck), (ua, v + a, deck), (ub, v + b, deck)], C["parapet"])
    for (ua, a), (ub, b) in zip(plan, plan[1:]):  # railing
        site.rod((ua, v + a, deck), (ua, v + a, deck + 0.9), 0.04, C["steel"])
        site.rod((ua, v + a, deck + 0.9), (ub, v + b, deck + 0.9), 0.04, C["steel"])
    site.rod((face + 0.5, v, deck), (face + 0.5, v, z + 10.5), 0.06, C["white"])  # flagpole

    # map panel: `right` runs south as seen from the turf
    lo, hi, half = z + 1.45, z + 4.25, 1.3
    u = face - 0.04
    _face_west(k, u, v - half, v + half, lo, hi, C["sea"])

    def at(right: float, up: float, proud: float) -> tuple[float, float, float]:
        return (u - proud, v + half - 2 * half * right, lo + (hi - lo) * up)

    def shape(points: list, rgba: Any, proud: float) -> None:
        for tri in tessellate_polygon([[Vector((a, b, 0.0)) for a, b in points]]):
            pts = [at(*points[i], proud) for i in tri]
            k.tri(pts, rgba)
            k.tri(pts[::-1], rgba)

    shape(INDIA, C["land_g"], 0.02)
    shape([(0.34, 0.95), (0.44, 0.90), (0.44, 0.80), (0.58, 0.68), (0.50, 0.46), (0.40, 0.34),
           (0.30, 0.56), (0.20, 0.62), (0.33, 0.79)], C["land"], 0.035)
    for i, key in enumerate(("land_g", "white", "saffron")):  # flag
        top = 0.78 + 0.05 * i
        shape([(0.66, top), (0.86, top), (0.86, top + 0.05), (0.66, top + 0.05)], C[key], 0.045)


def _north_wall(site: Site, z: float) -> None:
    k = site.kit
    u0, u1 = WALL_U
    count = 24
    for i in range(count):  # stone wall in slightly different panels, white coping
        a, b = (u0 + (u1 - u0) * t / count for t in (i, i + 1))
        _face_south(k, WALL_V, a, b, z - 0.2, z + 3.0, C["slate" if i % 2 else "slate_b"])
    _face_south(k, WALL_V - 0.05, u0, u1, z + 3.0, z + 3.18, C["cap"])
    _top(k, u0, u1, WALL_V - 0.05, WALL_V + 0.4, z + 3.18, C["cap"])
    for a, b in BENCHES_U:
        k.box((a, b, WALL_V - 1.4, WALL_V - 0.7), z - 0.1, z + 0.42, C["white"], C["tread"])
        k.box((a, b, WALL_V - 0.7, WALL_V), z - 0.1, z + 0.85, C["white"], C["tread"])
    for a, b in zip(BENCHES_U, BENCHES_U[1:]):  # little steps between the benches
        for i in range(3):
            k.box((a[1], b[0], WALL_V - 1.4 + i * 0.45, WALL_V), z - 0.1, z + 0.28 * (i + 1), C["stair_b"], C["stair"])

    # planted bank in the corner: low wall, earth, second wall, earth, then the upper wall
    b0, b1 = WALL_U[1], BACK_U
    _face_south(k, 96.5, b0, FRONT_U, z - 0.2, z + 1.1, C["slate_b"])
    _face_south(k, 100.0, b0, b1, z + 1.7, z + 2.6, C["slate"])
    for v_a, h_a, v_b, h_b, key in ((96.5, 1.1, 100.0, 1.7, "earth"), (100.0, 2.6, WALL_V, 3.2, "earth_b")):
        k.quad([(b0, v_a, z + h_a), (FRONT_U, v_a, z + h_a), (b1, v_b, z + h_b), (b0, v_b, z + h_b)], C[key])
    # upper wall climbs from the height of the north wall to the walk behind the stand
    k.quad([(b0, WALL_V, z + 3.0), (b1, WALL_V, z + 3.0), (b1, WALL_V, z + TOP_M + 0.1), (b0 + 12.0, WALL_V, z + TOP_M + 0.1)],
           C["slate_b"])
    _face_south(k, WALL_V - 0.02, b0 + 12.0, b1, z + TOP_M + 0.1, z + TOP_M + 0.28, C["cap"])
    for u, key in ((b0, "earth_b"),):  # west end of the bank
        k.quad([(u, WALL_V, z - 0.2), (u, 96.5, z - 0.2), (u, 96.5, z + 1.1), (u, WALL_V, z + 3.0)], C[key])


def _terrace(site: Site, z: float) -> None:
    """Ground behind the stand and the wall, laid over the trench the terrain mesh leaves there: a paved walk
    behind the seats, the earth verge between the wall and the north road, and grass beyond the road."""
    k = site.kit
    strips = (
        (BACK_U, 66.0, SOUTH_V, WALL_V, "deck"),
        (-48.0, 66.0, WALL_V + 0.3, WALL_V + 5.0, "deck"),
        (-48.0, 66.0, WALL_V + 5.0, WALL_V + 13.0, "verge"),
    )
    for u0, u1, v0, v1, key in strips:
        nu, nv = max(1, round((u1 - u0) / 6.0)), max(1, round((v1 - v0) / 8.0))
        grid = [[(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
        pts = [[(u, v, site.ground(u, v) + 0.02) for u, v in row] for row in grid]
        for j in range(nv):
            for i in range(nu):
                k.quad([pts[j][i], pts[j][i + 1], pts[j + 1][i + 1], pts[j + 1][i]], C[key])
    # retaining faces: the south end of the walk, and its west side past the north end of the seats
    _face_south(k, SOUTH_V, BACK_U, 66.0, z - 0.2, z + TOP_M, C["slate"])
    _face_west(k, BACK_U, NORTH_V, WALL_V, z - 0.2, z + TOP_M, C["slate_b"])


def _poles(site: Site, z: float) -> None:
    """Floodlight and lamp posts (world positions read off the photos)."""
    for (x, y), height in (((218.0, 72.0), 15.0), ((298.0, -99.0), 12.0), ((347.0, 113.0), 9.0)):
        u, v = tu.main_ground_world_to_local(x, y)
        base = min(site.ground(u, v), z) - 0.3
        site.rod((u, v, base), (u, v, z + height), 0.12, C["steel"])
        site.box(u, v, 0.55, 0.18, z + height, z + height + 0.3, C["lamp"])


def build_stands(bm: Any, col_layer: Any, terrain: Any, z: float) -> None:
    from hero_models.facade_kit import Kit

    site = Site(terrain, tu.main_ground_local_to_world)
    site.bm.free()
    site.bm = bm
    site.kit = Kit(bm, col_layer, None, None, to_xy=tu.main_ground_local_to_world)
    _white_stand(site, z)
    _rostrum(site, z)
    _north_wall(site, z)
    _terrace(site, z)
    _poles(site, z)
