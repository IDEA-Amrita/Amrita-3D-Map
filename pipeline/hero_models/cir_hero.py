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

from .facade_kit import Kit, Rect, along_segment, bay_centres, color

FLOORS = 3
FLOOR_STEP_M = 3.6
PARAPET_M = 0.9
PARAPET_THICK_M = 0.25
FOUNDATION_M = 1.2
WINDOW_PITCH_M = 4.2

# Main block outline, counter-clockwise (east bays project out past u = 36.1)
MAIN: tuple[tuple[float, float], ...] = (
    (-23.3, -17.0), (36.1, -17.0), (36.1, -8.2), (44.4, -8.2), (44.4, 12.3), (36.1, 12.3), (36.1, 29.8),
    (-23.3, 29.8),
)
FRONT_BLOCK: Rect = (-33.3, -23.3, -1.4, 15.3)
FRONT_EAVE_M, FRONT_RISE_M = 5.2, 3.0
FOOTPRINT: tuple[tuple[float, float], ...] = (
    *MAIN[:7], (-23.3, 29.8), (-23.3, 15.3), (-33.3, 15.3), (-33.3, -1.4), (-23.3, -1.4),
)
LIGHT_WELL: Rect = (0.6, 9.2, 14.9, 23.4)
VAULT: Rect = (-6.3, 16.1, -3.2, 13.4)  # ridge runs east-west
VAULT_RISE_M = 4.4
VAULT_SEGMENTS = 6
VAULT_RIBS = 5
SOUTH_PORCH: Rect = (3.5, 11.5, -21.0, -17.0)
FORECOURT: Rect = (-12.0, 28.0, -27.0, -17.0)


def normalize_cir_footprint_rings() -> list[list[tuple[float, float]]]:
    return [[cir_to_xy(*p) for p in FOOTPRINT]]


def cir_tree_spots() -> list[tuple[float, float, int, tuple[float, float], int]]:
    """A tree in the light well and palms either side of the west front block (world XY)."""
    spots = (
        (4.9, 19.2, 1, (0.75, 0.9)), (-39.0, -6.0, 0, (0.9, 1.05)), (-39.0, 20.5, 0, (0.9, 1.05)),
    )
    return [(*cir_to_xy(u, v), kind, scale, 5 if kind == 0 else 4) for u, v, kind, scale in spots]


FRONT_TREES: tuple[tuple[float, float, int, tuple[float, float]], ...] = (
    # palms between the west road and the paths, shade trees on the outer lawn (cir frame u, v)
    (-48.8, 2.0, 0, (0.95, 1.1)), (-48.8, 12.5, 0, (0.95, 1.1)), (-47.0, -9.0, 1, (0.7, 0.85)),
    (-47.0, 29.0, 1, (0.7, 0.85)), (-40.0, -18.5, 1, (0.65, 0.8)), (-40.0, 30.5, 1, (0.65, 0.8)),
    (-34.5, 22.5, 0, (0.9, 1.05)), (-34.5, -8.0, 0, (0.9, 1.05)),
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
    return -55.5 <= u <= -22.0 and -16.0 <= v <= 27.0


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
    z_bottom, z_floor = min(zs) - FOUNDATION_M, max(zs) + 0.25
    z_roof = z_floor + FLOORS * FLOOR_STEP_M

    ring = list(MAIN)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        _wall(kit, a, b, z_bottom, z_floor, z_roof, front_block=a[0] == b[0] == -23.3)
    well = _rect_ring(LIGHT_WELL)[::-1]
    for a, b in zip(well, well[1:] + well[:1]):
        _wall(kit, a, b, z_floor, z_floor, z_roof, front_block=False, parapet_back=False)
    kit.polygon(ring, [well], z_roof, color("cir_roof"))
    _eaves(kit, ring, z_roof)
    _vault(kit, z_roof)
    _roof_plant(kit, z_roof)
    _front_block(kit, z_bottom, z_floor, terrain)
    _south_entrance(kit, z_bottom, z_floor, terrain)
    _front_paths(kit, terrain)
    ground = terrain.sample(*cir_to_xy(4.9, 19.2))
    kit.flat(LIGHT_WELL, ground + 0.16, color("lawn_green"))
    return kit.world_pts


def _rect_ring(rect: Rect) -> list[tuple[float, float]]:
    u0, u1, v0, v1 = rect
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _hood(kit: Kit, a, b, d0: float, d1: float, z: float, depth: float = 0.55) -> None:
    """Slim pink sun-hood (chajja) over a window: sloping top, thin front face."""
    p0, p1 = along_segment(a, b, d0, 0.0), along_segment(a, b, d1, 0.0)
    q0, q1 = along_segment(a, b, d0, depth), along_segment(a, b, d1, depth)
    kit.quad([(*p0, z + 0.12), (*q0, z), (*q1, z), (*p1, z + 0.12)], color("cir_line"))
    kit.quad([(*q0, z - 0.14), (*q1, z - 0.14), (*q1, z), (*q0, z)], color("cir_line", 0.85))


def _wall(
    kit: Kit, a, b, z_bottom: float, z_floor: float, z_roof: float, front_block: bool, parapet_back: bool = True,
) -> None:
    """Pale pink plaster, deep pink floor bands, tall honey-brown three-leaf windows (pink sun-hoods on the
    lower two floors, plain on the top floor) and a few wall-hung AC units, after the courtyard photo."""
    length = math.dist(a, b)
    z_top = z_roof + PARAPET_M
    kit.strip(a, b, 0.0, length, z_bottom, z_top - 0.2, color("cir_pink"))
    kit.strip(a, b, 0.0, length, z_bottom, z_floor + 0.5, color("cir_step"), proud=0.06)  # plinth
    kit.strip(a, b, 0.0, length, z_top - 0.2, z_top, color("cir_line"))
    if parapet_back:  # deep pink piers at every corner
        for d0, d1 in ((0.0, 1.1), (length - 1.1, length)):
            kit.strip(a, b, d0, d1, z_floor + 0.5, z_roof + 0.1, color("cir_accent"), proud=0.05)
    if parapet_back:
        kit.strip(b, a, 0.0, length, z_roof, z_top, color("cir_pink", 0.85), proud=PARAPET_THICK_M)
        tu, tv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        inner = (tv * -PARAPET_THICK_M, tu * PARAPET_THICK_M)  # towards the roof (left of a->b)
        kit.quad([(*a, z_top), (*b, z_top), (b[0] + inner[0], b[1] + inner[1], z_top),
                  (a[0] + inner[0], a[1] + inner[1], z_top)], color("cir_line"))
    for level in range(1, FLOORS + 1):
        z = z_floor + level * FLOOR_STEP_M
        band = 0.5 if level == 1 else 0.16
        kit.strip(a, b, 0.0, length, z - band, z, color("cir_line"), proud=0.07)
    for n, d in enumerate(bay_centres(length, WINDOW_PITCH_M, 1.8, 1.0)):
        for level in range(1 if front_block else 0, FLOORS):
            south = a[1] == b[1] == -17.0
            if south and 1.6 <= a[0] + d <= 13.4 and level == 0:
                continue  # the entrance recess takes the place of the ground-floor windows
            za = z_floor + level * FLOOR_STEP_M
            lo, hi = za + (0.85 if level == 0 else 0.6), za + (2.75 if level == 0 else 2.85)
            kit.strip(a, b, d - 0.85, d + 0.85, lo, hi, color("cir_wood"), proud=0.09)
            kit.strip_window(a, b, d - 0.72, d + 0.72, lo + 0.1, hi - 0.1, proud=0.15)
            for m in (-0.24, 0.24):  # two mullions make the three leaves
                kit.strip(a, b, d + m - 0.04, d + m + 0.04, lo + 0.1, hi - 0.1, color("cir_wood"), proud=0.21)
            if level < FLOORS - 1:
                _hood(kit, a, b, d - 1.05, d + 1.05, hi + 0.25)
            if level == 1 and n % 4 == 2 and not front_block and not south:  # AC pair on a small rack
                for dd in (d - 0.55, d + 0.55):
                    p = along_segment(a, b, dd, 0.5)
                    kit.box((p[0] - 0.4, p[0] + 0.4, p[1] - 0.4, p[1] + 0.4), lo - 1.1, lo - 0.3,
                            color("cir_ac"), color("cir_ac", 0.9))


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
    for i in range(n):
        j = (i + 1) % n
        kit.quad([(*outer[i], z_out), (*outer[j], z_out), (*ring[j], z_in), (*ring[i], z_in)], color("cir_eave"))
        kit.quad([(*ring[i], z_out - 0.12), (*ring[j], z_out - 0.12), (*outer[j], z_out - 0.12), (*outer[i], z_out - 0.12)], color("cir_soffit"))
        kit.quad([(*outer[i], z_out - 0.12), (*outer[j], z_out - 0.12), (*outer[j], z_out), (*outer[i], z_out)], color("cir_cream"))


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


# Grey-pink garden roads: from the west road straight east, then a rounded turn along the wing front
PATH_WIDTH_M = 4.6
PATH_CORNER_R = 5.5
FRONT_PATHS: tuple[tuple[tuple[float, float], ...], ...] = (
    # one drive: in from the west road on the north side, straight through the open porch, out on the south side
    ((-52.0, 25.0), (-29.0, 25.0), (-29.0, -14.0), (-52.0, -14.0)),
    # walk from the porch floor straight to the pond edge (attached at both ends)
    ((-34.6, 6.95), (-40.6, 6.95)),
)
POND_CENTRE = (-43.5, 6.95)
POND_RADII = (2.4, 5.0)  # u, v half-axes


def _rounded(points: tuple[tuple[float, float], ...], radius: float, steps: int = 7) -> list[tuple[float, float]]:
    """Polyline with every interior corner replaced by a smooth circular-ish arc (quadratic Bezier)."""
    out = [points[0]]
    for p0, p1, p2 in zip(points, points[1:], points[2:]):
        l0, l1 = math.dist(p0, p1), math.dist(p1, p2)
        r = min(radius, l0 * 0.5, l1 * 0.5)
        a = (p1[0] + (p0[0] - p1[0]) * r / l0, p1[1] + (p0[1] - p1[1]) * r / l0)
        b = (p1[0] + (p2[0] - p1[0]) * r / l1, p1[1] + (p2[1] - p1[1]) * r / l1)
        for i in range(steps + 1):
            t = i / steps
            out.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * p1[0] + t * t * b[0],
                        (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * p1[1] + t * t * b[1]))
    out.append(points[-1])
    return out


def _front_paths(kit: Kit, terrain: Any) -> None:
    """Two grey-pink garden roads with soft corners, draped on the terrain, plus shrubs and flowering plants."""
    for n, line in enumerate(FRONT_PATHS):
        half = (1.3 if n == 1 else PATH_WIDTH_M / 2.0)
        pts = _rounded(line, PATH_CORNER_R)
        left, right = [], []
        for i, (u, v) in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            tu, tv = b[0] - a[0], b[1] - a[1]
            norm = math.hypot(tu, tv) or 1.0
            tu, tv = tu / norm, tv / norm
            left.append((u - tv * half, v + tu * half))
            right.append((u + tv * half, v - tu * half))

        def z_at(p: tuple[float, float]) -> float:
            # lifted 0.32 m so it clears both the coarse terrain grid and the asphalt (0.23 m) and kerb dashes
            return terrain.sample(*cir_to_xy(*p)) + 0.32 + 0.015 * n

        for i in range(len(pts) - 1):
            kit.quad([(*right[i], z_at(right[i])), (*right[i + 1], z_at(right[i + 1])),
                      (*left[i + 1], z_at(left[i + 1])), (*left[i], z_at(left[i]))], color("cir_path"))
    _pond(kit, terrain)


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
                color("cir_rock", 0.85 + 0.12 * (i % 3)), color("cir_rock", 1.05))
    pads = ((-0.8, -2.8), (0.9, -1.4), (-0.6, 0.2), (0.7, 1.6), (-0.9, 2.8), (0.2, -0.6), (0.4, 3.3), (-0.2, -3.6))
    for i, (du, dv) in enumerate(pads):  # lily pads with pink blooms
        u, v = cu + du, cv + dv
        kit.polygon([(u + 0.42 * math.cos(a), v + 0.42 * math.sin(a)) for a in (k * math.pi / 3 for k in range(6))],
                    [], zw + 0.06, color("cir_shrub2", 0.9))
        if i % 2 == 0:
            kit.pyramid((u - 0.14, u + 0.14, v - 0.14, v + 0.14), zw + 0.06, zw + 0.4, color("cir_lily"))
    # bushes round the pond: rounded shrubs and clipped hedge runs
    bushes = [(cu - ru - 1.6, cv + dv) for dv in (-4.4, -1.8, 1.4, 4.2)] + [(cu + ru + 1.5, cv + dv) for dv in (-4.0, 3.8)]
    bushes += [(cu - 0.5, cv - rv - 1.5), (cu + 0.8, cv + rv + 1.5), (-47.6, cv - 2.5), (-47.6, cv + 3.0)]
    for i, (u, v) in enumerate(bushes):
        size = 0.8 + 0.15 * (i % 3)
        g = terrain.sample(*cir_to_xy(u, v))
        kit.pyramid((u - size, u + size, v - size, v + size), g - 0.05, g + 1.0 + 0.3 * (i % 2),
                    color("cir_shrub" if i % 2 else "cir_shrub2"))
        if i % 3 == 0:
            kit.box((u - 0.12, u + 0.12, v - 0.12, v + 0.12), g + 0.95 + 0.3 * (i % 2), g + 1.2 + 0.3 * (i % 2),
                    color("cir_lily"))
    for dv0, dv1 in ((-5.8, -2.4), (2.8, 6.2)):  # clipped low hedge on the south-west and north-west sides
        g = terrain.sample(*cir_to_xy(cu - ru - 0.9, cv + (dv0 + dv1) / 2))
        kit.box((cu - ru - 1.3, cu - ru - 0.6, cv + dv0, cv + dv1), g - 0.05, g + 0.6, color("cir_clip"))
    # small flowering plants along the drives
    for i, (u, v) in enumerate([(-47.5, 21.5), (-40.0, 21.5), (-33.2, 21.5), (-47.5, -10.5), (-40.0, -10.5), (-33.2, -10.0)]):
        g = terrain.sample(*cir_to_xy(u, v))
        kit.pyramid((u - 0.5, u + 0.5, v - 0.5, v + 0.5), g - 0.05, g + 0.8, color("cir_shrub2"))
        kit.box((u - 0.14, u + 0.14, v - 0.14, v + 0.14), g + 0.75, g + 0.95, color("cir_lily" if i % 2 else "cir_flower"))


SIGN_TEXT = "CORPORATE AND INDUSTRY RELATIONS"
# 5 x 7 block capitals (the letters the sign needs), one string per pixel row
_FONT: dict[str, tuple[str, ...]] = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "N": ("10001", "11001", "10101", "10101", "10011", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
}


def _sign_text(kit: Kit, rect: Rect, text: str, d0: float, d1: float, z0: float, z1: float) -> None:
    """White block lettering on the blue sign, centred on the panel, read left to right from the west.
    Horizontal runs of lit pixels are merged into one quad each to keep the triangle count down."""
    advance = 6  # 5 pixel columns + 1 gap
    cols = advance * len(text) - 1
    px_w = min((d1 - d0 - 0.5) / cols, 0.055)
    px_h = (z1 - z0 - 0.3) / 7.0
    left = (d0 + d1) / 2.0 - px_w * cols / 2.0
    zbase = (z0 + z1) / 2.0 + 3.5 * px_h
    white = color("cir_sign_text")
    for ci, ch in enumerate(text):
        glyph = _FONT.get(ch)
        if glyph is None:
            continue
        for ri, row in enumerate(glyph):
            x = 0
            while x < 5:
                if row[x] != "1":
                    x += 1
                    continue
                start = x
                while x < 5 and row[x] == "1":
                    x += 1
                a = left + (ci * advance + start) * px_w
                b = left + (ci * advance + x) * px_w
                kit.panel(rect, "w", a, b, zbase - (ri + 1) * px_h, zbase - ri * px_h, white, proud=0.17)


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
    drive passes straight through under the roof (see `_front_paths`)."""
    u0, u1, v0, v1 = FRONT_BLOCK
    z_eave = z_floor + FRONT_EAVE_M
    length = v1 - v0
    reach = 1.3  # the front beam stands this far in front of the old wall line
    uf = u0 - reach  # front beam line
    # stone-slab floor with dark joints, laid at ground level so the drive crosses it
    zs = terrain.sample(*cir_to_xy(-29.0, (v0 + v1) / 2.0)) + 0.22
    kit.flat((uf - 0.3, u1, v0 - 0.4, v1 + 0.4), zs, color("cir_slab"))
    for k in range(int((u1 - uf) // 1.6) + 1):
        u = uf - 0.3 + k * 1.6
        kit.flat((u, u + 0.05, v0 - 0.4, v1 + 0.4), zs + 0.05, color("cir_joint"))
    for k in range(int((length + 0.8) // 1.6) + 1):
        v = v0 - 0.4 + k * 1.6
        kit.flat((uf - 0.3, u1, v, v + 0.05), zs + 0.05, color("cir_joint"))
    # glazed entrance in the main wall behind the porch: dark brown frame, doors with transom lights
    a, b = (u1, v1), (u1, v0)  # heading south -> outward is west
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
    _sign_text(kit, (uf, uf + 1.3, v0, v1), SIGN_TEXT, sign_d0, sign_d1, sign_z0, sign_z1)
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
    # hedge, shrubs and yellow flowers along the porch front
    ug = uf - 1.6
    for hv0, hv1 in ((v0 + 0.5, 5.4), (8.6, v1 - 0.5)):  # gap in the hedge where the walk meets the porch
        kit.box((ug - 1.0, ug, hv0, hv1), z_floor - 0.3, z_floor + 0.7, color("cir_hedge"))
    for v in (v0 + 2.0, v0 + 6.0, v0 + 10.5, v0 + 14.5):
        kit.box((ug - 2.1, ug - 1.2, v - 0.5, v + 0.5), z_floor - 0.3, z_floor + 0.55, color("cir_flower"))



def _south_entrance(kit: Kit, z_bottom: float, z_floor: float, terrain: Any) -> None:
    """Courtyard entrance after the photo: a recessed wooden-panelled double door with glazed grids, a wooden
    lintel, marble steps, two teal bins; no porch roof or paved forecourt."""
    u0, u1 = 2.5, 12.5
    door = ((u0, -17.0), (u1, -17.0))
    kit.strip(door[0], door[1], 0.0, u1 - u0, z_floor, z_floor + 3.1, color("cir_wood", 0.8), proud=0.1)
    for i in range(5):  # glazed grids and the dark opening between the leaves
        d0 = 0.5 + i * 1.8
        kit.strip_window(door[0], door[1], d0, d0 + 1.2, z_floor + 1.6, z_floor + 2.9, proud=0.16)
    kit.strip(door[0], door[1], 4.2, 5.8, z_floor, z_floor + 2.6, color("cir_frame"), proud=0.14)
    kit.strip(door[0], door[1], -0.3, u1 - u0 + 0.3, z_floor + 3.1, z_floor + 3.6, color("cir_wood", 0.65), proud=0.14)
    for i in range(4):
        kit.box((u0 - 0.5, u1 + 0.5, -17.0 - 0.45 * (i + 1), -17.0), z_floor - 0.2 * (i + 1) + 0.0, z_floor - 0.2 * i - 0.0,
                color("cir_step"), color("cir_step", 1.05))
    for u in (u0 - 1.4, u1 + 0.9):
        kit.box((u, u + 0.6, -18.6, -18.0), z_floor - 0.8, z_floor, color("cir_bin"))
