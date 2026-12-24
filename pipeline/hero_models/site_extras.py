"""Planting, rubble walls, slab paving and road furniture for the ground heroes, on top of `site_kit.Site`.

Shapes and colours come from the owner's walk round CIR (video of 21 Dec 2026). Surfaces are double-sided on the map.
"""

from __future__ import annotations

import copy
import math
import random
from typing import Any, Callable

from shapely.geometry import LineString, Polygon

from .facade_kit import along_segment
from .site_kit import Site, seen

STONES = [seen(c) for c in ("#B9A583", "#A8926F", "#C6B592", "#94846A", "#B0997A", "#A29884")]
MORTAR, WALL_TOP = seen("#857D69"), seen("#A9A38C")
SLABS = [seen(c) for c in ("#C6BFA9", "#BBB5A2", "#CDC7B4", "#B3AE9D")]
GRANITE = [seen(c) for c in ("#C9C9C1", "#BEBFB8", "#D3D2C9", "#B7B8B1")]
JOINT = seen("#8C8673")
HEDGE = [seen(c) for c in ("#6E9338", "#7BA03E", "#628533", "#87AC48")]
LEAVES = [seen(c) for c in ("#76A044", "#86AE46", "#5E8C3C", "#93B94F")]
BARK, BARK_LIGHT = seen("#7A5F49"), seen("#97785A")
WHITE, BLACK, RED = seen("#F1EFE8"), seen("#2A2B2E"), seen("#C2382F")
BRONZE, BRONZE_DARK = seen("#A98A4B"), seen("#4A3E2C")


def with_ground(site: Site, height: Callable[[float, float], float]) -> Site:
    """Same mesh and frame, but `ground` answers with a graded surface instead of the terrain."""
    other = copy.copy(site)
    other.ground = height  # type: ignore[method-assign]
    return other


# -- paving -----------------------------------------------------------------
def smooth(points: tuple[tuple[float, float, float], ...], step: float) -> list[tuple[float, float, float]]:
    """Catmull-Rom curve through (u, v, half width) points, resampled about every `step` metres."""
    pts, out = [points[0], *points, points[-1]], []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        n = max(1, round(math.dist(p1[:2], p2[:2]) / step))
        for i in range(n):
            t = i / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return [*out, points[-1]]


def slab_lane(site: Site, centre: list, lanes: int, lift: float, tones: list, rng: random.Random, gap: float = 0.05,
              skirt: bool = False) -> tuple[list, list]:
    """Stone slabs laid in rows across a lane of varying width, with dark joints. Returns its left and right edges.
    `skirt` closes both sides down to the ground."""
    left, right = [], []
    for i, (u, v, half) in enumerate(centre):
        a, b = centre[max(0, i - 1)], centre[min(len(centre) - 1, i + 1)]
        tu, tv = b[0] - a[0], b[1] - a[1]
        n = math.hypot(tu, tv) or 1.0
        left.append((u - tv / n * half, v + tu / n * half))
        right.append((u + tv / n * half, v - tu / n * half))

    def at(i: int, s: float, up: float) -> tuple[float, float, float]:
        u, v = (r + (l - r) * s for r, l in zip(right[i], left[i]))
        return (u, v, site.ground(u, v) + lift + up)
    for i in range(len(centre) - 1):
        run = max(0.1, math.dist(centre[i][:2], centre[i + 1][:2]))
        half = (centre[i][2] + centre[i + 1][2]) / 2
        e, g = gap / 2 / run, gap / 2 / (2 * half)
        for k in range(lanes):
            s0, s1 = k / lanes, (k + 1) / lanes
            site.kit.quad([at(i, s0, 0.0), at(i + 1, s0, 0.0), at(i + 1, s1, 0.0), at(i, s1, 0.0)], JOINT)
            p = [at(i, s0 + g, 0.025), at(i + 1, s0 + g, 0.025), at(i + 1, s1 - g, 0.025), at(i, s1 - g, 0.025)]
            q = [tuple(m + (n - m) * t for m, n in zip(p[x], p[y])) for x, y, t in ((0, 1, e), (0, 1, 1 - e), (3, 2, 1 - e), (3, 2, e))]
            site.kit.quad(q, rng.choice(tones))
        for s in ((0.0, 1.0) if skirt else ()):
            p, q = at(i, s, 0.02), at(i + 1, s, 0.02)
            site.kit.quad([(*p[:2], p[2] - lift - 0.1), (*q[:2], q[2] - lift - 0.1), q, p], tones[-1])
    return left, right


def kerb_stones(site: Site, line: tuple, top: float = 0.44, width: float = 0.2, block: float = 1.25) -> None:
    """Painted kerb blocks along a road; the road lies right of the line. Only the faces that show are built."""
    path = LineString(line)
    count = max(1, round(path.length / block))
    for i in range(count):
        a, b = (path.interpolate(path.length * t / count).coords[0] for t in (i, i + 1))
        length, colour = math.dist(a, b), BLACK if i % 2 else WHITE
        r0, r1 = along_segment(a, b, 0.0, width / 2), along_segment(a, b, length, width / 2)
        l0, l1 = along_segment(a, b, 0.0, -width / 2), along_segment(a, b, length, -width / 2)
        z0, z1 = site.ground(*a) + top, site.ground(*b) + top
        site.kit.quad([(*r0, z0 - 0.3), (*r1, z1 - 0.3), (*r1, z1), (*r0, z0)], colour)
        site.kit.quad([(*r0, z0), (*r1, z1), (*l1, z1), (*l0, z0)], colour)


def dashes(site: Site, line: tuple, period: float = 6.0, length: float = 2.4, lift: float = 0.29) -> None:
    """White centre-line dashes."""
    path = LineString(line)
    for i in range(int(path.length / period)):
        a, b = (path.interpolate(i * period + d).coords[0] for d in (1.0, 1.0 + length))
        r0, r1, l1, l0 = (along_segment(a, b, d, s) for d, s in ((0.0, 0.08), (length, 0.08), (length, -0.08), (0.0, -0.08)))
        site.kit.quad([(*p, site.ground(*p) + lift) for p in (r0, r1, l1, l0)], WHITE)


# -- walls ------------------------------------------------------------------
def rubble_wall(site: Site, line: tuple, rng: random.Random, height: float = 0.95, half: float = 0.22, tail: float | None = None,
                both: bool = False) -> None:
    """Rubble-stone retaining wall; its stones face right of the line (`both` for either side). `tail` is the height at the far end."""
    path = LineString(line)
    tail = height if tail is None else tail
    corners = [0.0, *(path.project(_point(p)) for p in line[1:])]
    for start, end in zip(corners, corners[1:]):
        count = max(1, round((end - start) / 2.6))
        for i in range(count):
            d0, d1 = (start + (end - start) * t / count for t in (i, i + 1))
            a, b = path.interpolate(d0).coords[0], path.interpolate(d1).coords[0]
            h0, h1 = (height + (tail - height) * d / path.length for d in (d0, d1))
            _rubble_piece(site, a, b, h0, h1, half, rng, both)


def _point(p: Any) -> Any:
    from shapely.geometry import Point
    return Point(p)


def _rubble_piece(site: Site, a: Any, b: Any, h0: float, h1: float, half: float, rng: random.Random, both: bool) -> None:
    k, length = site.kit, math.dist(a, b)
    g0, g1 = site.ground(*a), site.ground(*b)
    for s in (1, -1):
        p, q = along_segment(a, b, 0.0, half * s), along_segment(a, b, length, half * s)
        k.quad([(*p, g0 - 0.5), (*q, g1 - 0.5), (*q, g1 + h1), (*p, g0 + h0)], MORTAR)
    corner = [along_segment(a, b, d, s * half) for d, s in ((0.0, 1), (length, 1), (length, -1), (0.0, -1))]
    k.quad([(*c, g + h) for c, g, h in zip(corner, (g0, g1, g1, g0), (h0, h1, h1, h0))], WALL_TOP)
    for d, g, h in ((0.0, g0, h0), (length, g1, h1)):
        p, q = along_segment(a, b, d, half), along_segment(a, b, d, -half)
        k.quad([(*p, g - 0.5), (*q, g - 0.5), (*q, g + h), (*p, g + h)], STONES[3])
    rows = max(2, round(max(h0, h1) / 0.3))
    for s in ((1, -1) if both else (1,)):
        for r in range(rows):
            d = -rng.uniform(0.0, 0.3)
            while d < length:
                e = d + rng.uniform(0.38, 0.85)
                x0, x1 = max(0.0, d) + 0.025, min(length, e) - 0.025
                d = e
                if x1 - x0 < 0.1:
                    continue
                wob = [rng.uniform(0.02, 0.06) / rows for _ in range(4)]
                pts = []
                for x, t in ((x0, r / rows + wob[0]), (x1, r / rows + wob[1]), (x1, (r + 1) / rows - wob[2]), (x0, (r + 1) / rows - wob[3])):
                    m = x / length
                    g, h = g0 + (g1 - g0) * m, h0 + (h1 - h0) * m
                    pts.append((*along_segment(a, b, x, s * (half + 0.035)), g + h * t))
                k.quad(pts, rng.choice(STONES))


def coped_edge(site: Site, ring: list, base: float, height: float, wall: Any, cap: Any, half: float = 0.14, lip: float = 0.05) -> None:
    """Low plastered wall with an overhanging coping along a line of points."""
    for a, b in zip(ring, ring[1:]):
        if math.dist(a, b) > 0.02:
            site.wall(a, b, base, height - 0.08, half, wall)
            site.wall(a, b, height - 0.08, height, half + lip, cap)


# -- planting ---------------------------------------------------------------
def hedge(site: Site, line: tuple, height: float, half: float, rng: random.Random, piece: float = 1.3) -> None:
    """Clipped hedge, uneven along its top and sides."""
    path = LineString(line)
    count = max(1, round(path.length / piece))
    for i in range(count):
        a, b = (path.interpolate(path.length * t / count).coords[0] for t in (i, i + 1))
        h, w, side = height * rng.uniform(0.9, 1.06), half * rng.uniform(0.88, 1.12), rng.choice(HEDGE[:3])
        site.wall(a, b, -0.1, h, w, side, rng.choice(HEDGE[1:]))
        for _ in range(2):  # shoots over the clipped top
            t, o = rng.random(), rng.uniform(-0.6, 0.6) * w
            u, v = along_segment(a, b, t * math.dist(a, b), o)
            z = site.ground(u, v) + h
            site.kit.pyramid((u - 0.2, u + 0.2, v - 0.2, v + 0.2), z - 0.03, z + rng.uniform(0.12, 0.26), rng.choice(HEDGE))


def blob(site: Site, u: float, v: float, z: float, r: float, h: float, colours: list, rng: random.Random, sides: int = 7) -> None:
    """Rounded leafy mass centred at height z, lighter towards the top."""
    rings = ((0.05, -1.0), (0.72, -0.62), (1.0, -0.05), (0.78, 0.55), (0.05, 1.0))
    grid = [[(u + r * f * rng.uniform(0.86, 1.12) * math.cos(math.tau * i / sides), v + r * f * rng.uniform(0.86, 1.12) * math.sin(math.tau * i / sides),
              z + h * (t + rng.uniform(-0.08, 0.08))) for i in range(sides)] for f, t in rings]
    for k, (low, high) in enumerate(zip(grid, grid[1:])):
        for i in range(sides):
            j = (i + 1) % sides
            colour = tuple(min(1.0, c * (0.62 + 0.17 * k)) if n < 3 else c for n, c in enumerate(rng.choice(colours)))
            if k == 0:
                site.kit.tri([low[i], high[j], high[i]], colour)
            elif k == 3:
                site.kit.tri([low[i], low[j], high[i]], colour)
            else:
                site.kit.quad([low[i], low[j], high[j], high[i]], colour)
    if r > 0.95:  # loose sprays round a tree crown, so it does not read as a boulder
        for i in range(int(12 * r)):
            t, e = i * 2.39996, rng.uniform(-0.55, 0.9)
            f = math.sqrt(max(0.0, 1.0 - e * e))
            p = (u + r * f * math.cos(t), v + r * f * math.sin(t), z + h * e)
            s = r * rng.uniform(0.22, 0.4)
            q = [(p[0] + s * math.cos(t + d), p[1] + s * math.sin(t + d), p[2] + s * rng.uniform(-0.5, 0.6)) for d in (0.0, 1.9, -1.9)]
            site.kit.tri(q, rng.choice(colours))


def shrub(site: Site, u: float, v: float, r: float, h: float, colours: list, rng: random.Random) -> None:
    blob(site, u, v, site.ground(u, v) + h * 0.45, r, h * 0.55, colours, rng, sides=6)


def flowering(site: Site, u: float, v: float, r: float, h: float, greens: list, petals: list, rng: random.Random) -> None:
    """Green shrub dotted with small blossoms."""
    shrub(site, u, v, r, h, greens, rng)
    z = site.ground(u, v) + h * 0.45
    for i in range(16):
        t, e = i * 2.39996, rng.uniform(-0.3, 0.95)
        f = math.sqrt(1.0 - e * e)
        p = (u + r * f * math.cos(t), v + r * f * math.sin(t), z + h * 0.57 * e)
        s = rng.uniform(0.1, 0.17)
        site.kit.tri([(p[0] - s * math.sin(t), p[1] + s * math.cos(t), p[2] - s), (p[0] + s * math.sin(t), p[1] - s * math.cos(t), p[2] - s * 0.6),
                      (p[0], p[1], p[2] + s)], rng.choice(petals))


def fronds(site: Site, u: float, v: float, z: float, reach: float, rise: float, count: int, colours: list, rng: random.Random) -> None:
    """Spray of arching strap leaves (spider plants, sago palms)."""
    for i in range(count):
        t = math.tau * (i + rng.uniform(-0.25, 0.25)) / count
        du, dv, r = math.cos(t), math.sin(t), reach * rng.uniform(0.8, 1.1)
        w, top, colour = reach * 0.09, z + rise * rng.uniform(0.7, 1.15), rng.choice(colours)
        mid = [(u + du * r * 0.55 + s * dv * w, v + dv * r * 0.55 - s * du * w, top) for s in (1, -1)]
        site.kit.tri([(u, v, z), *mid], colour)
        site.kit.tri([mid[1], mid[0], (u + du * r, v + dv * r, top - rise * 0.45)], colour)


def pot(site: Site, u: float, v: float, z: float, rng: random.Random) -> None:
    """Red clay pot with a pale-striped spider plant."""
    site.drum(u, v, z, z + 0.4, 0.17, 0.26, 7, seen("#A5432C"), seen("#5A4433"))
    site.drum(u, v, z + 0.34, z + 0.42, 0.29, 0.29, 7, seen("#B4513A"))
    fronds(site, u, v, z + 0.4, 0.62, 0.42, 9, [seen(c) for c in ("#8FB454", "#C3D386", "#6F9A42")], rng)


def limb(site: Site, p: tuple, q: tuple, r0: float, r1: float, colour: Any, sides: int = 6) -> None:
    """Tapered branch between two points."""
    d = [b - a for a, b in zip(p, q)]
    n = math.sqrt(sum(c * c for c in d)) or 1.0
    d = [c / n for c in d]
    ref = (0.0, 0.0, 1.0) if abs(d[2]) < 0.85 else (1.0, 0.0, 0.0)
    s = (d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0])
    m = math.sqrt(sum(c * c for c in s))
    s = tuple(c / m for c in s)
    t = (s[1] * d[2] - s[2] * d[1], s[2] * d[0] - s[0] * d[2], s[0] * d[1] - s[1] * d[0])
    rings = [[tuple(c + r * (math.cos(math.tau * i / sides) * a + math.sin(math.tau * i / sides) * b) for c, a, b in zip(o, s, t)) for i in range(sides)]
             for o, r in ((p, r0), (q, r1))]
    for i in range(sides):
        j = (i + 1) % sides
        site.kit.quad([rings[0][j], rings[0][i], rings[1][i], rings[1][j]], colour)


def crooked_tree(site: Site, u: float, v: float, limbs: list, crowns: list, rng: random.Random, bark: Any = BARK) -> None:
    """Hand-shaped tree: `limbs` as (from, to, r0, r1) and `crowns` as (du, dv, z, radius, height), from its foot."""
    z = site.ground(u, v)
    for p, q, r0, r1 in limbs:
        limb(site, (u + p[0], v + p[1], z + p[2]), (u + q[0], v + q[1], z + q[2]), r0, r1, bark)
    for du, dv, h, r, t in crowns:
        blob(site, u + du, v + dv, z + h, r, t, LEAVES, rng)


def litter(site: Site, area: Polygon, count: int, lift: float, colours: list, rng: random.Random, size: float = 0.16) -> None:
    """Fallen leaves lying on the ground."""
    u0, v0, u1, v1 = area.bounds
    for _ in range(count * 4):
        if count <= 0:
            return
        u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
        if not area.contains(_point((u, v))):
            continue
        t, s = rng.uniform(0, math.tau), size * rng.uniform(0.7, 1.3)
        z = site.ground(u, v) + lift
        site.kit.tri([(u + s * math.cos(t + k), v + s * math.sin(t + k), z + rng.uniform(0.0, 0.06)) for k in (0.0, 2.3, 4.1)], rng.choice(colours))
        count -= 1


# -- furniture --------------------------------------------------------------
def garden_lamp(site: Site, u: float, v: float, lift: float = 0.0) -> None:
    """Fluted brass post with a glass bowl on a cream pedestal with terracotta base and cap (video 5:51)."""
    z, cream, clay = site.ground(u, v) + lift, seen("#EFE0C6"), seen("#C9744E")
    site.box(u, v, 0.46, 0.46, z - 0.3, z + 0.14, clay)
    site.box(u, v, 0.34, 0.34, z + 0.14, z + 0.92, cream)
    site.box(u, v, 0.24, 0.355, z + 0.24, z + 0.8, seen("#E3D0B0"))
    site.box(u, v, 0.44, 0.44, z + 0.92, z + 1.02, cream)
    site.drum(u, v, z + 1.02, z + 1.16, 0.32, 0.2, 8, clay, clay)
    for z0, z1, r0, r1 in ((1.16, 1.36, 0.17, 0.1), (1.36, 2.0, 0.085, 0.08), (2.0, 2.1, 0.12, 0.12), (2.1, 3.9, 0.07, 0.06), (3.9, 4.02, 0.1, 0.1)):
        site.drum(u, v, z + z0, z + z1, r0, r1, 6, BRONZE, BRONZE)
    site.drum(u, v, z + 4.02, z + 4.2, 0.07, 0.1, 6, BRONZE_DARK)
    site.drum(u, v, z + 4.2, z + 4.58, 0.12, 0.34, 8, seen("#F3EBD2"))
    site.drum(u, v, z + 4.58, z + 4.72, 0.37, 0.08, 8, BRONZE_DARK, BRONZE_DARK)


def bin_green(site: Site, u: float, v: float, colour: str = "#2F7A52") -> None:
    z, c = site.ground(u, v) + 0.05, seen(colour)
    site.box(u, v, 0.27, 0.27, z + 0.08, z + 0.95, c)
    site.box(u, v, 0.3, 0.3, z + 0.95, z + 1.02, c)
    site.box(u, v, 0.27, 0.05, z + 1.02, z + 1.2, seen("#163B2A"))
    site.kit.frustum_roof((u - 0.3, u + 0.3, v - 0.3, v + 0.3), (u - 0.14, u + 0.14, v - 0.28, v + 0.28), z + 1.2, z + 1.36, c)
    site.kit.flat((u - 0.14, u + 0.14, v - 0.28, v + 0.28), z + 1.36, c)


def speed_sign(site: Site, u: float, v: float) -> None:
    """Round 30 limit on a black post, facing -v."""
    z = site.ground(u, v)
    site.box(u, v, 0.035, 0.035, z, z + 2.0, BLACK)
    for r, c, off in ((0.36, RED, 0.05), (0.28, WHITE, 0.06)):
        ring = [(u + r * math.cos(math.tau * i / 14), v - off, z + 2.25 + r * math.sin(math.tau * i / 14)) for i in range(14)]
        for i in range(1, 13):
            site.kit.tri([ring[0], ring[i], ring[i + 1]], c)
    for d, bars in ((-0.12, ((0, 1, .84, 1), (0, 1, .42, .58), (0, 1, 0, .16), (.72, 1, 0, 1))), (0.12, ((0, 1, .84, 1), (0, 1, 0, .16), (.72, 1, 0, 1), (0, .28, 0, 1)))):
        for x0, x1, y0, y1 in bars:
            xa, xb = u + d - 0.085 + 0.17 * x0, u + d - 0.085 + 0.17 * x1
            ya, yb = z + 2.12 + 0.27 * y0, z + 2.12 + 0.27 * y1
            site.kit.quad([(xa, v - 0.07, ya), (xb, v - 0.07, ya), (xb, v - 0.07, yb), (xa, v - 0.07, yb)], BLACK)


def _wheel(site: Site, u: float, v: float, z: float, r: float, half: float, sides: int = 9) -> None:
    """Upright wheel rolling along v."""
    ring = [(r * math.cos(math.tau * i / sides), r * math.sin(math.tau * i / sides)) for i in range(sides)]
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        site.kit.quad([(u - half, v + a, z + r + b), (u + half, v + a, z + r + b), (u + half, v + c, z + r + d), (u - half, v + c, z + r + d)], BLACK)
        for s in (-half, half):
            site.kit.tri([(u + s, v, z + r), (u + s, v + a, z + r + b), (u + s, v + c, z + r + d)], seen("#6E7276") if r < 0.3 else BLACK)


def car(site: Site, u: float, v: float, z: float, hex_colour: str, suv: bool = False) -> None:
    """Parked car, nose to -v: shaped bonnet, glasshouse, pillars, wheels and lamps."""
    k, body, glass, trim = site.kit, seen(hex_colour), seen("#3B474F"), seen("#26282C")
    rise, belt, roof = (0.1, 1.02, 1.68) if suv else (0.0, 0.88, 1.46)
    for su in (-0.8, 0.8):
        for sv in (-1.25, 1.25):
            _wheel(site, u + su * 0.94, v + sv, z, 0.33 if suv else 0.3, 0.1)
    k.box((u - 0.84, u + 0.84, v - 1.86, v + 1.84), z + 0.24 + rise, z + 0.62 + rise, body)
    k.box((u - 0.86, u + 0.86, v - 1.92, v - 1.8), z + 0.24 + rise, z + 0.44 + rise, trim)
    k.box((u - 0.86, u + 0.86, v + 1.78, v + 1.9), z + 0.24 + rise, z + 0.44 + rise, trim)
    k.frustum_roof((u - 0.84, u + 0.84, v - 1.86, v + 1.84), (u - 0.8, u + 0.8, v - 1.68, v + 1.76), z + 0.62 + rise, z + belt, body)
    k.flat((u - 0.8, u + 0.8, v - 1.68, v + 1.76), z + belt, body)
    base, top = (u - 0.77, u + 0.77, v - 0.92, v + 1.72), (u - 0.62, u + 0.62, v - 0.28, v + 1.42)
    k.frustum_roof(base, top, z + belt, z + roof, glass)
    k.box((top[0], top[1], top[2], top[3]), z + roof, z + roof + 0.05, body)
    for s in (-1, 1):  # door pillars
        for f in (0.36, 0.7):
            y0, y1 = base[2] + (base[3] - base[2]) * f, top[2] + (top[3] - top[2]) * f
            k.quad([(u + s * 0.785, y0 - 0.05, z + belt), (u + s * 0.785, y0 + 0.05, z + belt), (u + s * 0.635, y1 + 0.05, z + roof), (u + s * 0.635, y1 - 0.05, z + roof)], body)
        k.quad([(u + s * 0.5 - 0.17, v - 1.875, z + 0.5 + rise), (u + s * 0.5 + 0.17, v - 1.875, z + 0.5 + rise), (u + s * 0.5 + 0.17, v - 1.85, z + 0.64 + rise), (u + s * 0.5 - 0.17, v - 1.85, z + 0.64 + rise)], WHITE)
        k.quad([(u + s * 0.6 - 0.13, v + 1.855, z + 0.48 + rise), (u + s * 0.6 + 0.13, v + 1.855, z + 0.48 + rise), (u + s * 0.6 + 0.13, v + 1.83, z + 0.7 + rise), (u + s * 0.6 - 0.13, v + 1.83, z + 0.7 + rise)], RED)


def motorbike(site: Site, u: float, v: float, z: float, hex_colour: str) -> None:
    """Parked motorbike, front wheel to -v."""
    k, body, steel = site.kit, seen(hex_colour), seen("#8D9296")
    for dv in (-0.66, 0.62):
        _wheel(site, u, v + dv, z, 0.3, 0.05)
    limb(site, (u, v - 0.66, z + 0.3), (u, v - 0.42, z + 0.98), 0.035, 0.035, steel, 4)
    k.box((u - 0.12, u + 0.12, v - 0.22, v + 0.26), z + 0.26, z + 0.56, steel)
    k.frustum_roof((u - 0.1, u + 0.1, v - 0.46, v + 0.12), (u - 0.13, u + 0.13, v - 0.4, v + 0.08), z + 0.56, z + 0.84, body)
    k.flat((u - 0.13, u + 0.13, v - 0.4, v + 0.08), z + 0.84, body)
    k.frustum_roof((u - 0.11, u + 0.11, v + 0.08, v + 0.86), (u - 0.12, u + 0.12, v + 0.06, v + 0.9), z + 0.62, z + 0.76, BLACK)
    k.flat((u - 0.12, u + 0.12, v + 0.06, v + 0.9), z + 0.76, BLACK)
    site.rod((u - 0.34, v - 0.38, z + 1.0), (u + 0.34, v - 0.38, z + 1.0), 0.02, BLACK)
    k.box((u - 0.08, u + 0.08, v - 0.62, v - 0.48), z + 0.8, z + 0.94, WHITE)


def handrail(site: Site, line: tuple, lift: float, colour: Any, posts: float = 1.1) -> None:
    """Steel railing with a top rail, two lower rails and round posts."""
    path = LineString(line)
    n = max(1, round(path.length / posts))
    pts = [path.interpolate(path.length * i / n).coords[0] for i in range(n + 1)]
    base = [site.ground(*p) + lift for p in pts]
    for p, z in zip(pts, base):
        site.drum(*p, z, z + 0.98, 0.035, 0.035, 5, colour, colour)
    for a, b, za, zb in zip(pts, pts[1:], base, base[1:]):
        for h, r in ((0.95, 0.035), (0.62, 0.02), (0.3, 0.02)):
            site.rod((*a, za + h), (*b, zb + h), r, colour)
