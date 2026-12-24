"""Corporate and Industry Relations (CIR): a three-storey pink block with a glazed barrel-vault atrium.

Plan traced from Google satellite (roof features moved back to the ground for the camera tilt): a deep
square block with bays projecting east, a curved ribbed vault over the central garden atrium, a small
open light well north of it, a single-storey front block with a red tiled roof on the west side and a
red-paved south entrance. Walls follow the Google Maps photos: pink plaster with darker pink floor
lines and brown wooden windows; the west front block has pale pillars and the blue
"CORPORATE AND INDUSTRY RELATIONS" sign. Local frame: `campus_frame.cir_to_xy` (u east, v north).
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from campus_frame import cir_to_xy

from . import cir_facade
from .block_text import block_text
from .facade_kit import Kit, Rect, along_segment, bay_centres, color
from .site_kit import seen

FLOORS = 3
FLOOR_STEP_M = 3.6
PARAPET_M = 0.9
PARAPET_THICK_M = 0.25
PLINTH_M = 0.7
FOUNDATION_M = 1.2
WINDOW_PITCH_M = 3.7

# Main block outline, counter-clockwise from the south-west corner (Google satellite z20). The south front steps back
# 3.7 m between two wings to make the entrance court, the west front 4.1 m behind the tiled porch.
SOUTH_V, COURT_V = -20.7, -17.0
COURT_U = (-8.0, 19.9)
WEST_U, HALL_U = -23.3, -19.2
WEST_V = (-6.5, 15.5)
MAIN: tuple[tuple[float, float], ...] = (
    (WEST_U, SOUTH_V), (COURT_U[0], SOUTH_V), (COURT_U[0], COURT_V), (COURT_U[1], COURT_V), (COURT_U[1], SOUTH_V),
    (36.1, SOUTH_V), (36.1, -8.2), (44.4, -8.2), (44.4, 12.3), (36.1, 12.3), (36.1, 29.8),
    (WEST_U, 29.8), (WEST_U, WEST_V[1]), (HALL_U, WEST_V[1]), (HALL_U, WEST_V[0]), (WEST_U, WEST_V[0]),
)
FRONT_BLOCK: Rect = (-33.3, WEST_U, -1.4, 15.3)
FRONT_EAVE_M, FRONT_RISE_M = 5.2, 3.0
FOOTPRINT: tuple[tuple[float, float], ...] = (*MAIN[:12], (WEST_U, 15.3), (-33.3, 15.3), (-33.3, -1.4), (WEST_U, -1.4))
ENTRANCE_U = (2.6, 9.8)
LIGHT_WELL: Rect = (0.6, 9.2, 14.9, 23.4)
VAULT: Rect = (-6.3, 16.1, -3.2, 13.4)  # ridge runs east-west
VAULT_RISE_M = 4.4
VAULT_SEGMENTS = 6
VAULT_RIBS = 5


def normalize_cir_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[cir_to_xy(*p) for p in FOOTPRINT]]


def cir_tree_spots() -> list[tuple[float, float, int, tuple[float, float], int]]:
    """A tree in the light well and palms either side of the west front block (world XY)."""
    spots = (
        (4.9, 19.2, 1, (0.75, 0.9)), (-39.0, -6.0, 0, (0.9, 1.05)), (-39.0, 20.5, 0, (0.9, 1.05)),
    )
    return [(*cir_to_xy(u, v), kind, scale, 5 if kind == 0 else 4) for u, v, kind, scale in spots]


FRONT_TREES: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    # as filmed: big shade trees behind the hedge, tall palms by the porch, a mango in the corner of the wing
    (-45.6, -6.2, 1, (1.15, 1.25)), (-39.4, -5.6, 1, (0.8, 0.9)), (-26.4, -7.4, 1, (0.85, 0.95)), (-47.0, 16.5, 1, (0.7, 0.8)),
    (-40.4, 16.6, 1, (0.5, 0.55)), (-36.4, 18.6, 0, (0.9, 1.05)), (-35.6, -3.6, 0, (0.85, 0.95)), (-21.4, 13.0, 0, (1.0, 1.15)),
    (-21.2, -4.6, 0, (1.0, 1.15)), (-45.0, 31.5, 1, (0.95, 1.05)), (-37.5, 31.0, 1, (0.9, 1.0)), (-29.0, 28.0, 1, (0.8, 0.9)),
)


def cir_front_tree_spots() -> list[tuple[float, float, int, float]]:
    """Front-garden trees in world XY, hand placed without drawing from the scatter `rng`."""
    return [(*cir_to_xy(u, v), kind, round(sum(scale) / 2.0, 2)) for u, v, kind, scale in FRONT_TREES]


def in_front_garden(x: float, y: float) -> bool:
    """True inside the front-garden patch the paths cross (scattered trees are cleared from it)."""
    from campus_frame import CIR_ORIGIN_XY, CIR_ROT_RAD
    dx, dy = x - CIR_ORIGIN_XY[0], y - CIR_ORIGIN_XY[1]
    c, s = math.cos(CIR_ROT_RAD), math.sin(CIR_ROT_RAD)
    u, v = dx * c + dy * s, -dx * s + dy * c
    return -55.5 <= u <= -19.0 and -27.0 <= v <= 32.0


def build_cir(
    bm: bmesh.types.BMesh,
    col_layer: Any,
    win_lit_bm: bmesh.types.BMesh | None,
    win_dark_bm: bmesh.types.BMesh | None,
    terrain: Any,
    offset_xyz: tuple[float, float, float],
) -> list[tuple[float, float, float]]:
    """Build walls, roof, vault, light well, front block and south entrance. Returns world vertices."""
    kit = Kit(bm, col_layer, win_lit_bm, win_dark_bm, offset_xyz, to_xy=cir_to_xy)
    zs = [terrain.sample(*cir_to_xy(*p)) for p in (*FOOTPRINT, (6.0, 6.0), (8.5, -25.0))]
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + PLINTH_M
    z_roof = z_floor + FLOORS * FLOOR_STEP_M

    ring = list(MAIN)
    heights = cir_facade.Heights(z_bottom, z_floor, z_roof, z_roof + PARAPET_M, FLOOR_STEP_M)
    _walls(kit, heights)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        _parapet(kit, a, b, z_roof)
    well = _rect_ring(LIGHT_WELL)[::-1]
    for a, b in zip(well, well[1:] + well[:1]):
        cir_facade.face(kit, a, b, heights, bay_centres(math.dist(a, b), WINDOW_PITCH_M, 1.6, 0.8), wall="blush")
    kit.polygon(ring, [well], z_roof, color("cir_roof"))
    _eaves(kit, ring, z_roof)
    _vault(kit, z_roof)
    _roof_plant(kit, z_roof)
    _front_block(kit, z_bottom, z_floor, terrain)
    court_z = terrain.sample(*cir_to_xy(sum(ENTRANCE_U) / 2.0, COURT_V - 3.0)) + 0.36
    cir_facade.entrance(kit, *ENTRANCE_U, COURT_V, heights, 2.95, court_z)
    _pond(kit, terrain)
    ground = terrain.sample(*cir_to_xy(4.9, 19.2))
    kit.flat(LIGHT_WELL, ground + 0.16, color("lawn_green"))
    return kit.world_pts


def _rect_ring(rect: Rect) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = rect
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _walls(kit: Kit, z: cir_facade.Heights) -> None:
    """Every outside wall. South and west follow the owner's photos; north and east were not filmed, so they repeat
    the same windows on an even pitch."""
    face, ring = cir_facade.face, list(MAIN)
    edges = list(zip(ring, ring[1:] + ring[:1]))
    west_wing, in_east, court, in_west, east_wing = edges[:5]
    # The court: singles either side of a group of three that shares one long hood, over the entrance
    columns = (2.6, 5.7, 8.9, 12.0, 14.1, 16.25, 19.4, 22.5, 25.8)
    face(kit, *court, z, columns, wall="blush", panel=(4.1, 24.4), plinth=("plinth", "plinth_red"),
         skip={(n, 0) for n in (3, 4, 5)}, hoods=((10.95, 17.3, 1),), hole=(ENTRANCE_U[0] - COURT_U[0], ENTRANCE_U[1] - COURT_U[0], 2.95))
    for d, level in ((19.4, 2), (25.0, 2), (19.4, 1)):
        cir_facade.ac_pair(kit, *court, d, z.floor + level * z.step + 0.62)
    for d, lo, hi in ((17.9, 2, 2.95), (21.2, 1, 1.95)):  # black refrigerant pipes
        kit.strip(*court, d - 0.06, d + 0.06, z.floor + lo * z.step + 0.6, z.floor + hi * z.step + 0.1, cir_facade.C["pipe"], proud=0.12)
    for wall_edge, piers, plinth in ((in_east, (1.1, 0.9), "plinth"), (in_west, (0.9, 1.1), "plinth_red")):
        face(kit, *wall_edge, z, (1.9,), wall="wing", piers=piers, half=0.6, plinth=plinth)
    face(kit, *west_wing, z, (2.6, 5.9, 9.2, 12.4), wall="wing", panel=(4.2, 10.8), piers=(1.0, 1.3), skip={(2, 0)})
    cir_facade.side_door(kit, *west_wing, 9.2, z)
    face(kit, *east_wing, z, (3.1, 6.5, 9.9, 13.3), wall="wing", panel=(4.8, 11.6), piers=(1.3, 1.0), skip={(1, 0)}, plinth="plinth_red")
    cir_facade.side_door(kit, *east_wing, 6.5, z)
    for a, b in edges[5:]:
        length = math.dist(a, b)
        hall = a[0] == b[0] == HALL_U
        columns = bay_centres(length, WINDOW_PITCH_M, 1.6, 1.6)
        piers = (0.0, 0.0) if length < 5.0 or hall else (1.0, 1.0)
        face(kit, a, b, z, columns, wall="blush" if hall else "white", piers=piers, skip={(n, 0) for n in range(len(columns))} if hall else ())


def _parapet(kit: Kit, a: tuple[float, float], b: tuple[float, float], z_roof: float) -> None:
    length, z_top = math.dist(a, b), z_roof + PARAPET_M
    kit.strip(a, b, 0.0, length, z_top - 0.2, z_top, color("cir_line"))
    kit.strip(b, a, 0.0, length, z_roof, z_top, color("cir_pink", 0.85), proud=PARAPET_THICK_M)
    tu, tv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    inner = (tv * -PARAPET_THICK_M, tu * PARAPET_THICK_M)  # towards the roof (left of a->b)
    kit.quad([(*a, z_top), (*b, z_top), (b[0] + inner[0], b[1] + inner[1], z_top),
              (a[0] + inner[0], a[1] + inner[1], z_top)], color("cir_line"))


def _eaves(kit: Kit, ring: list[tuple[float, float]], z_roof: float) -> None:
    """Weathered sloping eave round the roof edge with a salmon underside, as in the front photo."""
    reach, n = 1.15, len(ring)
    outer = []
    for i in range(n):  # corners pushed out along both walls (every corner is a right angle)
        prev, here, nxt = ring[i - 1], ring[i], ring[(i + 1) % n]
        out = [0.0, 0.0]
        for p, q in ((prev, here), (here, nxt)):
            length = math.dist(p, q)
            out[0] += (q[1] - p[1]) / length * reach
            out[1] -= (q[0] - p[0]) / length * reach
        outer.append((here[0] + out[0], here[1] + out[1]))
    z_in, z_out = z_roof + PARAPET_M + 0.02, z_roof + 0.12
    eave, soffit, edge = seen("#8F8D86"), seen("#C66E5B"), seen("#CFCBC2")
    for i in range(n):
        j = (i + 1) % n
        kit.quad([(*outer[i], z_out), (*outer[j], z_out), (*ring[j], z_in), (*ring[i], z_in)], eave)
        kit.quad([(*ring[i], z_out - 0.75), (*ring[j], z_out - 0.75), (*outer[j], z_out - 0.12), (*outer[i], z_out - 0.12)], soffit)
        kit.quad([(*outer[i], z_out - 0.12), (*outer[j], z_out - 0.12), (*outer[j], z_out), (*outer[i], z_out)], edge)


def _vault(kit: Kit, z_roof: float) -> None:
    """Curved glazed vault on the roof with pale ribs."""
    u0, u1, v0, v1 = VAULT
    profile = [(v0 + (v1 - v0) * i / VAULT_SEGMENTS, z_roof + VAULT_RISE_M * math.sin(math.pi * i / VAULT_SEGMENTS))
               for i in range(VAULT_SEGMENTS + 1)]
    for (va, za), (vb, zb) in zip(profile, profile[1:]):
        kit.quad([(u1, va, za), (u1, vb, zb), (u0, vb, zb), (u0, va, za)], color("cir_vault"))
    for (va, za), (vb, zb) in zip(profile, profile[1:]):
        kit.tri([(u0, va, za), (u0, vb, zb), (u0, (v0 + v1) / 2.0, z_roof)], color("cir_vault", 0.8))
        kit.tri([(u1, vb, zb), (u1, va, za), (u1, (v0 + v1) / 2.0, z_roof)], color("cir_vault", 0.8))
    for i in range(VAULT_RIBS):
        u = u0 + (u1 - u0) * (i + 0.5) / VAULT_RIBS
        for (va, za), (vb, zb) in zip(profile, profile[1:]):
            kit.quad([(u + 0.25, va, za + 0.1), (u + 0.25, vb, zb + 0.1), (u - 0.25, vb, zb + 0.1),
                      (u - 0.25, va, za + 0.1)], color("cir_vault_rib"))


def _roof_plant(kit: Kit, z_roof: float) -> None:
    """Stair/lift head with two black water tanks, and a row of AC condensers on the flat roof."""
    head: Rect = (27.0, 33.0, 22.0, 27.5)
    kit.box(head, z_roof, z_roof + 2.8, color("cir_pink"), color("cir_roof"))
    kit.panel(head, "s", 2.2, 3.8, z_roof, z_roof + 2.1, color("cir_wood"), proud=0.05)
    for u in (28.2, 31.2):
        kit.box((u, u + 1.6, 23.2, 24.8), z_roof + 2.8, z_roof + 4.5, color("cir_tank"), color("cir_tank", 1.2))
    for i in range(4):
        u = -18.0 + i * 2.2
        kit.box((u, u + 1.4, 24.0, 25.0), z_roof, z_roof + 0.9, color("cir_ac"), color("cir_ac", 0.9))


POND_CENTRE = (-43.5, 6.95)
POND_RADII = (2.4, 5.0)  # u, v half-axes
ROCKS = tuple(seen(c) for c in ("#8F897C", "#A59E8F", "#7D776B"))


def _pond(kit: Kit, terrain: Any) -> None:
    """Rock-edged lily pond in the lawn before the entrance (after the photo from under the verandah): teal water,
    flat lily pads with pink blooms, and clipped bushes, palms' ferns and shrubs around it."""
    cu, cv = POND_CENTRE
    ru, rv = POND_RADII
    ring = [(cu + ru * math.cos(t), cv + rv * math.sin(t)) for t in (2.0 * math.pi * i / 18 for i in range(18))]
    ground = max(terrain.sample(*cir_to_xy(*p)) for p in ring)
    zw = ground + 0.28
    kit.flat((cu - ru - 0.6, cu + ru + 0.6, cv - rv - 0.6, cv + rv + 0.6), ground + 0.2, color("cir_pad"))
    kit.polygon(ring, [], zw, color("cir_water"))
    for i in range(18):  # rock rim
        t = 2.0 * math.pi * (i + 0.3 * (i % 2)) / 18
        u, v = cu + (ru + 0.3) * math.cos(t), cv + (rv + 0.3) * math.sin(t)
        size = 0.32 + 0.09 * (i % 3)
        kit.box((u - size, u + size, v - size * 1.2, v + size * 1.2), ground - 0.05, zw + 0.12 + 0.08 * (i % 3),
                ROCKS[i % 3], ROCKS[1])
    pads = ((-0.8, -2.8), (0.9, -1.4), (-0.6, 0.2), (0.7, 1.6), (-0.9, 2.8), (0.2, -0.6), (0.4, 3.3), (-0.2, -3.6))
    for i, (du, dv) in enumerate(pads):  # lily pads with pink blooms
        u, v = cu + du, cv + dv
        kit.polygon([(u + 0.42 * math.cos(a), v + 0.42 * math.sin(a)) for a in (k * math.pi / 3 for k in range(6))],
                    [], zw + 0.06, color("cir_shrub2", 0.9))
        if i % 2 == 0:
            kit.pyramid((u - 0.14, u + 0.14, v - 0.14, v + 0.14), zw + 0.06, zw + 0.4, color("cir_lily"))


SIGN_TEXT = "CORPORATE AND INDUSTRY RELATIONS"


def _pillar(kit: Kit, pu: float, pv: float, z_floor: float, z_top: float) -> None:
    """Ivory square pillar with a stepped grey base, two carved pink panels per face and a flared cream capital
    (after the photo taken from under the porch)."""
    kit.box((pu - 0.42, pu + 0.42, pv - 0.42, pv + 0.42), z_floor, z_floor + 0.22, color("cir_base"))
    kit.box((pu - 0.34, pu + 0.34, pv - 0.34, pv + 0.34), z_floor + 0.22, z_floor + 0.5, color("cir_base", 1.1))
    kit.box((pu - 0.26, pu + 0.26, pv - 0.26, pv + 0.26), z_floor + 0.5, z_top - 0.45, color("cir_pilaster", 1.05))
    for off in (-0.13, 0.13):  # carved pink panels on the west and south faces
        kit.box((pu - 0.32, pu - 0.24, pv + off - 0.07, pv + off + 0.07), z_floor + 0.8, z_top - 0.8, color("cir_wing", 0.97))
        kit.box((pu + off - 0.07, pu + off + 0.07, pv - 0.32, pv - 0.24), z_floor + 0.8, z_top - 0.8, color("cir_wing", 0.97))
    kit.box((pu - 0.5, pu + 0.5, pv - 0.5, pv + 0.5), z_top - 0.45, z_top, color("cir_cream"))


def _front_block(kit: Kit, z_bottom: float, z_floor: float, terrain: Any) -> None:
    """The west porch is a hollow, open porte-cochere, not a room: a red-tiled hip roof on a cream fascia and
    carved pillars over a stone-slab floor, with the glazed entrance in the main wall behind it. The
    drive passes straight through under the roof (paved by `heroes/cir_front_garden.py`)."""
    u0, u1, v0, v1 = FRONT_BLOCK
    z_eave = z_floor + FRONT_EAVE_M
    length = v1 - v0
    reach = 1.3  # the front beam stands this far in front of the old wall line
    uf = u0 - reach  # front beam line
    # stone-slab floor with dark joints, laid at ground level so the drive crosses it
    zs = terrain.sample(*cir_to_xy(-29.0, (v0 + v1) / 2.0)) + 0.22
    kit.flat((uf - 0.3, HALL_U, v0 - 0.4, v1 - 0.1), zs, color("cir_slab"))
    for k in range(int((HALL_U - uf) // 1.6) + 1):
        u = uf - 0.3 + k * 1.6
        kit.flat((u, u + 0.05, v0 - 0.4, v1 - 0.1), zs + 0.05, color("cir_joint"))
    for k in range(int((length + 0.8) // 1.6) + 1):
        v = v0 - 0.4 + k * 1.6
        kit.flat((uf - 0.3, HALL_U, v, v + 0.05), zs + 0.05, color("cir_joint"))
    # glazed entrance in the main wall behind the porch: dark brown frame, doors with transom lights
    a, b = (HALL_U, v1), (HALL_U, v0)  # heading south -> outward is west
    kit.box((u1 - 0.4, HALL_U, 1.5, 12.4), z_eave - 0.6, z_eave - 0.15, color("cir_cream"))  # flat link from the porch to the hall
    span = math.dist(a, b)
    kit.strip(a, b, 1.0, span - 1.0, z_floor, z_eave - 1.5, color("cir_frame"), proud=0.08)
    for i in range(4):
        d0 = 1.6 + i * (span - 3.2) / 4.0
        d1 = d0 + (span - 3.2) / 4.0 - 0.25
        kit.strip_window(a, b, d0 + 0.15, d1 - 0.15, z_floor + 0.2, z_floor + 2.7, proud=0.15)
        kit.strip_window(a, b, d0 + 0.15, d1 - 0.15, z_floor + 2.95, z_eave - 1.7, proud=0.15)
    # fascia beams on the front and both open ends, then cream cornice
    kit.box((uf, uf + 1.3, v0 - 0.2, v1 + 0.2), z_eave - 1.5, z_eave, color("cir_wing", 0.97), color("cir_cream"))
    for vb in (v0 - 0.3, v1):
        kit.box((uf, u1, vb, vb + 0.3), z_eave - 1.5, z_eave, color("cir_wing", 0.97), color("cir_cream"))
    kit.panel((uf, uf + 1.3, v0, v1), "w", 0.0, length, z_eave - 1.5, z_eave - 1.15, color("cir_cream"), proud=0.04)
    sign_d0, sign_d1 = length * 0.3, length - 0.4  # sign sits right of centre, as in the photo
    sign_z0, sign_z1 = z_eave - 1.2, z_eave - 0.1
    kit.panel((uf, uf + 1.3, v0, v1), "w", sign_d0, sign_d1, sign_z0, sign_z1, color("cir_sign"), proud=0.10)
    block_text(kit, (uf, v1), (uf, v0), SIGN_TEXT, sign_d0 + 0.25, sign_d1 - 0.25, sign_z0 + 0.15, sign_z1 - 0.15, color("cir_sign_text"))
    # pillars: front row, and a pair at each open end leaving the middle clear for the drive
    for d in bay_centres(length, 3.2, 0.5, 0.4):
        _pillar(kit, uf + 0.15 + 0.4, v0 + d, zs, z_eave - 1.5)
    for vb in (v0 - 0.1, v1 + 0.1):
        for pu in (uf + 2.4, u1 - 0.9):
            if abs(pu - (-29.0)) > 2.4:
                _pillar(kit, pu, vb, zs, z_eave - 1.5)
    # cream cornice, then the tiled hip roof with tile courses and a ridge cap
    cornice: Rect = (uf - 0.2, u1, v0 - 0.2, v1 + 0.2)
    kit.box(cornice, z_eave, z_eave + 0.35, color("cir_cream"), color("cir_cream", 0.9))
    base: Rect = (uf - 0.2, u1, v0 - 0.2, v1 + 0.2)
    z_tile = z_eave + 0.35
    kit.hip_roof(base, z_tile, FRONT_RISE_M, color("cir_tile"), overhang=0.9)
    ru0, rv0, rv1 = base[0] - 0.9, base[2] - 0.9, base[3] + 0.9
    ru1 = base[1] + 0.9
    uc, half = (ru0 + ru1) / 2.0, max(0.05, ((rv1 - rv0) - (ru1 - ru0)) / 2.0)
    vc = (rv0 + rv1) / 2.0
    for k in range(1, 9):  # darker tile courses on the west slope
        t0, t1 = k / 9.0, k / 9.0 + 0.035
        row = []
        for t in (t0, t1):
            u = ru0 + (uc - ru0) * t - 0.07
            z = z_tile + FRONT_RISE_M * t + 0.07
            row.append((u, rv0 + (vc - half - rv0) * t, rv1 - (rv1 - vc - half) * t, z))
        (ua, va0, va1, za), (ub, vb0, vb1, zb) = row
        kit.quad([(ua, va0, za), (ua, va1, za), (ub, vb1, zb), (ub, vb0, zb)], color("cir_tile_dark"))
    kit.box((uc - 0.2, uc + 0.2, vc - half, vc + half), z_tile + FRONT_RISE_M, z_tile + FRONT_RISE_M + 0.25,
            color("cir_tile_dark"))
