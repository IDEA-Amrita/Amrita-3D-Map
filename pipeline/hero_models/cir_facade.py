"""CIR's walls, from the owner's walk of 21 Dec 2026 (photos 152133-152136, video 3:28-4:26 and 5:34-6:26).

Three storeys of white plaster between pink wings with strong pink corner piers, brown three-leaf windows under
sloping pink sun-hoods (none on the top floor, whose panes are pale), a salmon soffit, condensers on wall racks and
a wood-panelled entrance hall set back behind marble steps in the middle of the south court.
"""

from __future__ import annotations

import math
from typing import Any, NamedTuple

from .block_text import block_text
from .facade_kit import Kit, along_segment
from .site_kit import seen

C = {k: seen(v) for k, v in {
    "white": "#F4EAE8", "blush": "#F1DBD9", "wing": "#EFCFD0", "pier": "#DB989D", "pier_side": "#CF888E",
    "band": "#DDA39F", "line": "#C7A5A0", "hood": "#E0AFA5", "hood_under": "#B98479", "wood": "#A87D4E",
    "wood_dark": "#6E442A", "wood_mid": "#83552F", "pale_glass": "#C3D9E0", "plinth": "#BDB4A6",
    "plinth_red": "#C46D51", "marble": "#DDD3BF", "marble_side": "#C2B59C", "marble_strip": "#7A4B36",
    "dark": "#1D1816", "stair": "#4A4440", "ac": "#EDECE6", "ac_fan": "#3C4246", "steel": "#8D9296",
    "pipe": "#2B2B2D", "red_sign": "#A33A33", "sign_text": "#F4EDE4", "blue_sign": "#3E6FA3", "paper": "#F2EFE6",
}.items()}

HALF_W = 0.75
LEVELS = ((0.75, 2.6), (0.7, 2.8), (0.75, 2.65))  # sill and head above each floor


class Heights(NamedTuple):
    bottom: float
    floor: float
    roof: float
    top: float
    step: float


def _pier(kit: Kit, a: Any, b: Any, d0: float, d1: float, z: Heights, proud: float = 0.14) -> None:
    kit.strip(a, b, d0, d1, z.bottom, z.roof + 0.1, C["pier"], proud=proud)
    for d, sign in ((d0, -1), (d1, 1)):
        p, q = along_segment(a, b, d, 0.0), along_segment(a, b, d, proud)
        p, q = (p, q) if sign < 0 else (q, p)
        kit.quad([(*p, z.bottom), (*q, z.bottom), (*q, z.roof + 0.1), (*p, z.roof + 0.1)], C["pier_side"])


def _hood(kit: Kit, a: Any, b: Any, d0: float, d1: float, z: float, depth: float = 0.6) -> None:
    (p0, p1), (q0, q1) = ([along_segment(a, b, d, out) for d in (d0, d1)] for out in (0.0, depth))
    kit.quad([(*q0, z), (*q1, z), (*p1, z + 0.2), (*p0, z + 0.2)], C["hood"])
    kit.quad([(*q0, z - 0.09), (*q1, z - 0.09), (*q1, z), (*q0, z)], C["hood"])
    kit.quad([(*p0, z - 0.09), (*p1, z - 0.09), (*q1, z - 0.09), (*q0, z - 0.09)], C["hood_under"])
    for p, q, turn in ((p0, q0, 1), (p1, q1, -1)):
        side = [(*p, z - 0.09), (*q, z - 0.09), (*q, z), (*p, z + 0.2)]
        kit.quad(side if turn > 0 else side[::-1], C["hood_under"])


def _window(kit: Kit, a: Any, b: Any, d: float, half: float, lo: float, hi: float, pale: bool, ajar: bool) -> None:
    kit.strip(a, b, d - half, d + half, lo, hi, C["wood"], proud=0.05)
    if pale:
        kit.strip(a, b, d - half + 0.1, d + half - 0.1, lo + 0.1, hi - 0.1, C["pale_glass"], proud=0.09)
    else:
        kit.strip_window(a, b, d - half + 0.1, d + half - 0.1, lo + 0.1, hi - 0.1, proud=0.09)
    third = (2 * half - 0.2) / 6
    for m in (-third, third):
        kit.strip(a, b, d + m - 0.045, d + m + 0.045, lo + 0.1, hi - 0.1, C["wood"], proud=0.13)
    kit.strip(a, b, d - half - 0.06, d + half + 0.06, lo - 0.08, lo, C["wood_dark"], proud=0.12)
    if ajar:  # leaves standing open, as most were
        for e in (-half + 0.08, -third, third, half - 0.08):
            p, q = along_segment(a, b, d + e, 0.08), along_segment(a, b, d + e + 0.12, 0.3)
            pts = [(*p, lo + 0.08), (*q, lo + 0.08), (*q, hi - 0.08), (*p, hi - 0.08)]
            kit.quad(pts, C["wood_mid" if e < 0 else "wood"])


def ac_pair(kit: Kit, a: Any, b: Any, d: float, z: float) -> None:
    """Two condensers side by side on a steel rack bracketed off the wall."""
    for e in (-0.62, 0.62):
        p, q = along_segment(a, b, d + e - 0.45, 0.2), along_segment(a, b, d + e + 0.45, 0.62)
        rect = (min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]))
        kit.box(rect, z, z + 0.68, C["ac"])
        kit.strip(a, b, d + e - 0.36, d + e + 0.14, z + 0.09, z + 0.59, C["ac_fan"], proud=0.64)
    p, q = along_segment(a, b, d - 1.25, 0.05), along_segment(a, b, d + 1.25, 0.8)
    kit.box((min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1])), z - 0.08, z - 0.02, C["steel"])
    for e in (-1.0, 1.0):  # raking struts
        (p0, p1), (q0, q1) = ([along_segment(a, b, d + e + s, out) for s in (-0.03, 0.03)] for out in (0.03, 0.72))
        kit.quad([(*p0, z - 0.9), (*p1, z - 0.9), (*q1, z - 0.08), (*q0, z - 0.08)], C["steel"])


def face(
    kit: Kit, a: Any, b: Any, z: Heights, columns: Any, *, wall: str = "white", piers: tuple[float, float] = (0.0, 0.0),
    skip: Any = (), hoods: Any = (), panel: tuple[float, float] | None = None, plinth: Any = "plinth",
    hole: tuple[float, float, float] | None = None, half: float = HALF_W,
) -> None:
    """One wall a->b. `columns` are window centres; `skip` holds (column, level) left blank; `hoods` holds
    (d0, d1, level) for hoods shared by several windows; `hole` is (d0, d1, height) for the entrance."""
    length = math.dist(a, b)
    spans = [(0.0, length)] if hole is None else [(0.0, hole[0]), (hole[1], length)]
    for d0, d1 in spans:
        kit.strip(a, b, d0, d1, z.bottom, z.top - 0.2, C[wall])
        kit.strip(a, b, d0, d1, z.bottom, z.floor, C[plinth if isinstance(plinth, str) else plinth[d0 > 0.0]], proud=0.09)
        p0, p1 = along_segment(a, b, d0, 0.09), along_segment(a, b, d1, 0.09)
        q0, q1 = along_segment(a, b, d0), along_segment(a, b, d1)
        kit.quad([(*p0, z.floor), (*p1, z.floor), (*q1, z.floor), (*q0, z.floor)], C["marble_side"])
    if hole is not None:
        kit.strip(a, b, hole[0], hole[1], z.floor + hole[2], z.top - 0.2, C[wall])
    if panel is not None:  # the brighter middle of the front, one coat proud of the ends
        for lo, hi in ((z.floor + z.step, z.floor + 2 * z.step - 0.12), (z.floor + 2 * z.step, z.roof)):
            kit.strip(a, b, panel[0], panel[1], lo, hi, C["white"], proud=0.03)
    kit.strip(a, b, 0.0, length, z.floor + z.step - 0.42, z.floor + z.step - 0.08, C["band"], proud=0.06)
    kit.strip(a, b, 0.0, length, z.floor + 2 * z.step - 0.12, z.floor + 2 * z.step, C["line"], proud=0.06)
    for d0, d1 in ((0.0, piers[0]), (length - piers[1], length)):
        if d1 - d0 > 0.05:
            _pier(kit, a, b, d0, d1, z)
    shared = {(n, level) for d0, d1, level in hoods for n, d in enumerate(columns) if d0 < d < d1}
    for d0, d1, level in hoods:
        _hood(kit, a, b, d0, d1, z.floor + level * z.step + LEVELS[level][1] + 0.12)
    for n, d in enumerate(columns):
        for level, (lo, hi) in enumerate(LEVELS):
            if (n, level) in skip:
                continue
            base = z.floor + level * z.step
            _window(kit, a, b, d, half, base + lo, base + hi, level == 2 and n % 5 != 1, (n * 3 + level) % 4 == 2 and level < 2)
            if level < 2 and (n, level) not in shared:
                _hood(kit, a, b, d - half - 0.28, d + half + 0.28, base + hi + 0.12)


def side_door(kit: Kit, a: Any, b: Any, d: float, z: Heights) -> None:
    kit.strip(a, b, d - 0.75, d + 0.75, z.floor, z.floor + 2.4, C["wood_dark"], proud=0.06)
    for e in (-0.36, 0.36):
        for h in (0.25, 1.0, 1.7):
            kit.strip(a, b, d + e - 0.26, d + e + 0.26, z.floor + h, z.floor + h + 0.55, C["wood_mid"], proud=0.1)
    _hood(kit, a, b, d - 1.05, d + 1.05, z.floor + 2.62)
    p, q = along_segment(a, b, d - 1.1, 0.0), along_segment(a, b, d + 1.1, 0.7)
    kit.box((p[0], q[0], q[1], p[1]), z.bottom, z.floor - 0.12, C["marble_side"], C["marble"])


HALL_DEPTH = 1.7


def entrance(kit: Kit, u0: float, u1: float, v: float, z: Heights, head: float, court_z: float) -> None:
    """South entrance: a hall open to the court, panelled in wood, with the dark stair rising behind it."""
    zf, zt, back = z.floor, z.floor + head, v + HALL_DEPTH
    kit.flat((u0, u1, v, back), zf, C["marble"])
    kit.quad([(u0, back, zt), (u1, back, zt), (u1, v, zt), (u0, v, zt)], C["blush"])
    for a, b in (((u0, v), (u0, back)), ((u1, back), (u1, v))):
        kit.strip(a, b, 0.0, HALL_DEPTH, zf, zt, C["wood_mid"])
    a, b, width = (u0, back), (u1, back), u1 - u0
    s0, s1 = width * 0.36, width * 0.64  # the stair opening
    for d0, d1 in ((0.0, s0), (s1, width)):
        kit.strip(a, b, d0, d1, zf, zt, C["wood_mid"])
        leaves = 2
        for i in range(leaves):
            e0 = d0 + 0.12 + i * (d1 - d0 - 0.12) / leaves
            e1 = e0 + (d1 - d0 - 0.12) / leaves - 0.12
            kit.strip(a, b, e0, e1, zf + 0.15, zf + 1.1, C["wood_dark"], proud=0.03)
            kit.strip_window(a, b, e0, e1, zf + 1.3, zf + 2.35, proud=0.04)
            for t in (1 / 3, 2 / 3):
                x = e0 + (e1 - e0) * t
                kit.strip(a, b, x - 0.025, x + 0.025, zf + 1.3, zf + 2.35, C["wood"], proud=0.07)
                y = zf + 1.3 + 1.05 * t
                kit.strip(a, b, e0, e1, y - 0.025, y + 0.025, C["wood"], proud=0.07)
    kit.strip(a, b, s0, s1, zf + 2.4, zt, C["wood_mid"])
    stair_back = back + 2.6
    kit.strip((u0 + s0, stair_back), (u0 + s1, stair_back), 0.0, s1 - s0, zf, zt, C["dark"])
    for p, q in (((u0 + s0, back), (u0 + s0, stair_back)), ((u0 + s1, stair_back), (u0 + s1, back))):
        kit.strip(p, q, 0.0, 2.6, zf, zt, C["dark"])
    for i in range(7):
        r0 = back + 0.3 + i * 0.32
        kit.quad([(u0 + s0, r0, zf + i * 0.17), (u0 + s1, r0, zf + i * 0.17), (u0 + s1, r0, zf + (i + 1) * 0.17), (u0 + s0, r0, zf + (i + 1) * 0.17)], C["stair"])
        kit.flat((u0 + s0, u0 + s1, r0, r0 + 0.32), zf + (i + 1) * 0.17, C["steel"])
    # posters on the panelling, the red name strip and the small blue sign on the wall outside
    for d in (s0 - 0.55, s1 + 0.12, s1 + 0.85):
        kit.strip(a, b, d, d + 0.42, zf + 1.45, zf + 2.0, C["paper"], proud=0.1)
    front = ((u0, v), (u1, v))
    kit.strip(*front, s0 - 0.35, s1 + 0.35, zt - 0.05, zt + 0.2, C["red_sign"], proud=0.08)
    block_text(kit, *front, "CORPORATE AND INDUSTRY RELATIONS", s0 - 0.3, s1 + 0.3, zt - 0.03, zt + 0.18, C["sign_text"], proud=0.1)
    kit.strip((u0 - 1.0, v), (u0 - 0.2, v), 0.0, 0.8, zt - 0.32, zt - 0.1, C["blue_sign"], proud=0.06)
    # marble steps with two brown strips, a little east of the hall's middle
    e0, e1, rise = u0 + 0.35, u1 + 0.45, (zf - court_z) / 4
    for i in range(4):
        edge = v - 0.38 * (i + 1)
        top = zf - rise * i if i else zf - 0.01
        kit.box((e0, e1, edge, v), court_z - 0.4, top, C["marble_side"], C["marble"])
        for x in (e0 + (e1 - e0) * 0.17, e0 + (e1 - e0) * 0.58):
            kit.box((x, x + 0.18, edge - 0.012, v), court_z - 0.3, top + 0.012, C["marble_strip"])
    for bu, bv in ((u0 + 0.95, v + 0.75),):  # the white plastic chair
        kit.box((bu - 0.24, bu + 0.24, bv - 0.24, bv + 0.24), zf + 0.4, zf + 0.46, C["paper"])
        kit.box((bu - 0.24, bu + 0.24, bv + 0.2, bv + 0.25), zf + 0.46, zf + 0.92, C["paper"])
        for su in (-0.2, 0.2):
            for sv in (-0.2, 0.2):
                kit.box((bu + su - 0.03, bu + su + 0.03, bv + sv - 0.03, bv + sv + 0.03), zf, zf + 0.42, C["paper"])
