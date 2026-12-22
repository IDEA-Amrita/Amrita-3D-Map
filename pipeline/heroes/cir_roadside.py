"""Places beside Circle Rd and the main road near CIR, from the owner's photos of 21 Dec 2026 (151834-152133).

- C.V.N. Kalari: thatched practice hall on orange block walls (Google Maps: "Kalari Temple").
- Roadside hut painted black with a temple front and a sunset mural.
- Campus map board and the maroon CIR direction sign on Circle Rd.
- CIR's south forecourt: red paving between low cream walls, and the divided drive up from the road between stone
  walls. Tree cover hides most of the drive in satellite view, so its exact line is estimated.
"""

from __future__ import annotations

import math
import random
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from campus_frame import cir_to_xy
from hero_models.geom_helpers import local_to_world_2d
from hero_models.site_kit import ASPHALT, LIFT_M, Site, seen

C = {k: seen(v) for k, v in {
    "orange": "#C4532F", "orange_dark": "#A94526", "strap": "#3A2C28", "dark": "#1F1A19", "slat": "#38302C",
    "thatch_a": "#86705A", "thatch_b": "#75614D", "tarp": "#4A5058", "beam": "#9A9A95", "door": "#3A2420",
    "photo": "#D9DBC8", "photo_frame": "#4C5653", "granite": "#6F7470", "earth": "#A98563", "kerb": "#9C968A",
    "step": "#A39C90", "hut": "#1E1C26", "hut_roof": "#8E897F", "temple": "#C9B48F", "temple_shade": "#8D7858",
    "dusk": "#4B4470", "violet": "#A4667F", "sun": "#D08B4A", "field": "#8A8B45", "hill": "#33324A",
    "horse": "#E8E6E0", "wing": "#4E86B4", "board": "#EDF1F5", "map_blue": "#3F5FA6", "map_red": "#B23A3A",
    "map_line": "#A9BDD0", "maroon": "#8B2A45", "white": "#E8E6E0", "post": "#6B4238", "bin": "#2C7F73",
    "stone_a": "#A2937B", "stone_b": "#8B806F", "coping": "#CFC6B2", "cream_wall": "#D8CBB0", "lawn": "#74A03C",
    "red_paving": "#A8705F", "leaf": "#9B6A58",
}.items()}

KALARI = ((70.0, 190.0), math.radians(5.0))  # hall centre, u points east at the road
HUT = ((74.1, 136.9), math.radians(9.7))
BOARD = ((92.0, 169.5), math.radians(94.0))  # u runs along Circle Rd, -v faces it


def _frame(origin: tuple[float, float], rot: float) -> Any:
    return lambda u, v: local_to_world_2d(*origin, u, v, rot)


def _kalari(site: Site) -> None:
    k = site.kit
    hu, hv, wall = 8.2, 6.2, 3.0
    z = max(site.ground(u, v) for u in (-hu, hu) for v in (-hv, hv)) - 0.1
    tie, eave, ridge = z + 4.9, z + 4.2, z + 8.6
    site.box(0, 0, hu + 0.5, hv + 0.5, z - 2.0, z, C["kerb"])
    k.box((-hu, hu, -hv, hv), z, z + wall, C["orange"], C["dark"])
    # Side galleries: dark slats between posts, under the low eaves
    for v in (-hv, hv):
        a, b = ((-hu, v), (hu, v)) if v < 0 else ((hu, v), (-hu, v))
        k.strip(a, b, 0, 2 * hu, z + wall, z + 4.6, C["slat"], proud=-0.05)
        for i in range(7):
            d = 0.12 + i * (2 * hu - 0.24) / 6
            k.strip(a, b, d - 0.12, d + 0.12, z, z + 4.6, C["orange_dark"], proud=0.08)
    # Gable ends: open dark gallery with the photo boards, orange posts, grey tie beam
    slope = (ridge - eave) / (hv + 1.7)
    for u, sign in ((hu, 1.0), (-hu, -1.0)):
        a, b = ((u, -hv), (u, hv)) if sign > 0 else ((u, hv), (u, -hv))
        k.strip(a, b, 0, 2 * hv, z + wall, tie, C["dark"], proud=-0.25)
        apex = (u - sign * 0.25, 0.0, ridge - 0.45)
        k.tri([(*a, tie), (*b, tie), apex], C["dark"])
        for i in range(4):
            d = 0.15 + i * (2 * hv - 0.3) / 3
            k.strip(a, b, d - 0.17, d + 0.17, z, tie, C["orange"], proud=0.12)
        k.strip(a, b, 0, 2 * hv, tie - 0.12, tie + 0.08, C["beam"], proud=0.16)
        for h in (0.75, 1.6, 2.45):
            k.strip(a, b, 0.4, 2 * hv - 0.4, z + h, z + h + 0.09, C["strap"], proud=0.06)
        k.strip(a, b, 0, 2 * hv, z + wall - 0.18, z + wall, C["orange_dark"], proud=0.1)
        if sign < 0:
            continue
        for i in range(3):
            d = 0.75 + i * 4.05
            k.strip(a, b, d, d + 2.9, z + wall + 0.1, z + wall + 1.65, C["photo_frame"], proud=0.04)
            for e in (0.15, 1.52):
                k.strip(a, b, d + e, d + e + 1.23, z + wall + 0.22, z + wall + 1.25, C["photo"], proud=0.08)
                k.strip(a, b, d + e + 0.42, d + e + 0.78, z + wall + 0.3, z + wall + 1.0, C["photo_frame"], proud=0.1)
        k.strip(a, b, 6.45, 8.0, z, z + 2.4, C["orange_dark"], proud=0.1)
        k.strip(a, b, 6.62, 7.83, z, z + 2.25, C["door"], proud=0.14)
        k.strip(a, b, 7.2, 7.25, z, z + 2.25, C["dark"], proud=0.17)
        for e in (6.8, 7.42):
            for h in (0.25, 0.95, 1.6):
                k.strip(a, b, e, e + 0.24, z + h, z + h + 0.4, C["strap"], proud=0.17)
    # Thatch in overlapping courses, with the tarpaulin tied over the south slope
    ru, rv, courses = hu + 1.9, hv + 1.7, 6
    for sign in (-1.0, 1.0):
        for i in range(courses):
            v_lo, v_hi = rv * (1 - i / courses), rv * (1 - (i + 1) / courses)
            z_lo, z_hi = eave + slope * (rv - v_lo), eave + slope * (rv - v_hi) - 0.02
            rgba = C["tarp"] if sign < 0 and i in (1, 2, 3) else C["thatch_a" if i % 2 else "thatch_b"]
            top = [(-ru, sign * v_lo, z_lo + 0.16), (ru, sign * v_lo, z_lo + 0.16), (ru, sign * v_hi, z_hi + 0.08), (-ru, sign * v_hi, z_hi + 0.08)]
            k.quad(top if sign < 0 else top[::-1], rgba)
            lip = [(-ru, sign * v_lo, z_lo - 0.12), (ru, sign * v_lo, z_lo - 0.12), (ru, sign * v_lo, z_lo + 0.16), (-ru, sign * v_lo, z_lo + 0.16)]
            k.quad(lip if sign < 0 else lip[::-1], C["thatch_b"])
        under = [(-ru, 0.0, ridge - 0.12), (ru, 0.0, ridge - 0.12), (ru, sign * rv, eave - 0.12), (-ru, sign * rv, eave - 0.12)]
        k.quad(under if sign < 0 else under[::-1], C["slat"])
        for u, turn in ((ru, 1.0), (-ru, -1.0)):
            edge = [(u, sign * rv, eave - 0.14), (u, 0.0, ridge - 0.14), (u, 0.0, ridge + 0.1), (u, sign * rv, eave + 0.16)]
            k.quad(edge if sign * turn < 0 else edge[::-1], C["thatch_a"])
    # Tiered stone lamp and post lamp in front, steps down to the road
    g = site.ground(11.2, 3.4)
    site.box(11.2, 3.4, 0.8, 0.8, g - 0.3, g + 0.35, C["granite"])
    site.box(11.2, 3.4, 0.55, 0.55, g + 0.35, g + 1.0, C["granite"])
    site.drum(11.2, 3.4, g + 1.0, g + 3.7, 0.16, 0.1, 6, C["granite"])
    for i in range(6):
        site.drum(11.2, 3.4, g + 1.25 + i * 0.42, g + 1.4 + i * 0.42, 0.12, 0.44 - i * 0.05, 8, C["granite"], C["granite"])
    site.lamp(12.6, -1.0, site.ground(12.6, -1.0) - 0.1)
    for i in range(5):
        u = 14.0 + i * 0.75
        h = site.ground(u, 0.0)
        site.box(u, 0.0, 0.36, 1.5, h - 0.4, h + 0.2, C["step"])
    for a, b in (((9.6, -7.6), (9.6, 7.6)), ((9.6, 7.6), (-10.2, 7.6)), ((-10.2, -7.6), (9.6, -7.6))):
        site.wall(a, b, -0.2, 0.28, 0.14, C["kerb"])
    site.sheet(Polygon(((-11.0, -9.5), (17.6, -9.0), (18.2, 9.0), (-11.0, 9.5))), 0.07, C["earth"], cell=4.0)


def _hut(site: Site) -> None:
    k, hu, hv = site.kit, 3.9, 1.8
    z = max(site.ground(u, v) for u in (-hu, hu) for v in (-hv, hv)) + 0.12
    k.box((-hu, hu, -hv, hv), z - 1.2, z + 2.6, C["hut"])
    k.quad([(-hu - 0.4, -hv - 0.4, z + 2.62), (hu + 0.4, -hv - 0.4, z + 2.62), (hu + 0.4, hv + 0.45, z + 2.95), (-hu - 0.4, hv + 0.45, z + 2.95)], C["hut_roof"])
    k.quad([(-hu - 0.4, hv + 0.45, z + 2.88), (hu + 0.4, hv + 0.45, z + 2.88), (hu + 0.4, -hv - 0.4, z + 2.55), (-hu - 0.4, -hv - 0.4, z + 2.55)], C["dark"])
    # Mural on the road side: night sky down to a sunset over fields, arches, hills and the winged horse
    a, b, w = (hu, hv), (-hu, hv), 2 * hu
    for z0, z1, key in ((1.35, 1.75, "dusk"), (1.0, 1.35, "violet"), (0.6, 1.0, "sun"), (0.12, 0.6, "field")):
        k.strip(a, b, 0.05, w - 0.05, z + z0, z + z1, C[key], proud=0.03)
    def poly(points: list, key: str) -> None:
        pts = [(hu - d, hv + 0.07, z + h) for d, h in points]
        for i in range(1, len(pts) - 1):
            k.tri([pts[0], pts[i], pts[i + 1]], C[key])
    poly([(0.2, 0.15), (1.7, 0.15), (1.7, 0.7), (1.1, 1.25), (0.2, 1.3)], "temple_shade")
    for row in range(3):
        for i in range(4 - row):
            poly([(0.3 + i * 0.34, 0.25 + row * 0.34), (0.5 + i * 0.34, 0.25 + row * 0.34), (0.5 + i * 0.34, 0.48 + row * 0.34), (0.3 + i * 0.34, 0.48 + row * 0.34)], "hut")
    poly([(5.9, 0.12), (7.7, 0.12), (7.7, 0.6), (7.0, 1.15)], "hill")
    poly([(4.55, 0.75), (5.2, 0.7), (5.3, 1.1), (4.6, 1.2)], "horse")
    poly([(4.4, 1.15), (4.65, 1.05), (4.75, 1.55), (4.5, 1.65)], "horse")
    poly([(4.7, 0.2), (4.8, 0.2), (4.85, 0.8), (4.7, 0.8)], "horse")
    poly([(5.1, 0.25), (5.2, 0.25), (5.2, 0.8), (5.08, 0.8)], "horse")
    poly([(4.95, 1.15), (5.25, 1.15), (5.4, 2.1), (4.75, 1.95)], "wing")
    # Temple front painted on the end wall facing the junction
    a, b, mid = (hu, -hv), (hu, hv), hv
    for d in (-1.05, -0.78, 0.78, 1.05):
        k.strip(a, b, mid + d - 0.1, mid + d + 0.1, z + 0.2, z + 1.75, C["temple"], proud=0.04)
    k.strip(a, b, mid - 1.25, mid + 1.25, z + 1.75, z + 1.95, C["temple"], proud=0.05)
    k.strip(a, b, mid - 1.25, mid + 1.25, z + 0.08, z + 0.2, C["temple_shade"], proud=0.05)
    k.tri([(hu + 0.05, -1.3, z + 1.95), (hu + 0.05, 1.3, z + 1.95), (hu + 0.05, 0.0, z + 2.45)], C["temple"])


def _boards(site: Site) -> None:
    k = site.kit
    z = site.ground(0.0, 0.0)
    for u in (-0.9, 0.9):
        site.box(u, 0.0, 0.05, 0.05, z - 0.3, z + 1.1, C["post"])
    k.box((-1.6, 1.6, -0.05, 0.05), z + 0.95, z + 3.35, C["board"])
    a, b = (-1.6, -0.05), (1.6, -0.05)
    k.strip(a, b, 0.75, 0.78, z + 1.05, z + 3.25, C["map_line"], proud=0.02)
    for d0, d1, h0, h1, key in (
        (1.0, 1.5, 2.85, 2.9, "map_line"), (1.6, 1.64, 1.3, 3.1, "map_line"), (1.2, 2.9, 2.05, 2.09, "map_line"),
        (2.3, 2.34, 1.4, 2.6, "map_line"), (1.3, 1.5, 2.6, 2.7, "map_red"), (1.7, 1.95, 2.15, 2.4, "map_red"),
        (2.45, 2.6, 2.2, 2.45, "map_red"), (2.4, 2.6, 1.5, 1.66, "map_red"), (2.7, 2.95, 2.15, 2.42, "map_red"),
        (1.35, 1.55, 1.85, 2.0, "map_blue"), (1.75, 2.05, 1.8, 2.02, "map_blue"), (1.7, 1.86, 2.8, 2.95, "map_blue"),
        (2.75, 2.92, 1.7, 1.95, "map_blue"), (2.1, 2.24, 1.55, 1.72, "map_blue"),
    ):
        k.strip(a, b, d0, d1, z + h0, z + h1, C[key], proud=0.03)
    for i in range(14):
        k.strip(a, b, 0.1, 0.68, z + 1.75 + i * 0.1, z + 1.78 + i * 0.1, C["map_line"], proud=0.02)
    s = -4.4
    z = site.ground(s, 0.0)
    for u in (s - 0.7, s + 0.7):
        site.box(u, 0.0, 0.05, 0.05, z - 0.3, z + 2.35, C["white"])
    for i in range(5):
        h = z + 1.3 + i * 0.24
        k.box((s - 1.1, s + 1.1, -0.1, -0.04), h, h + 0.21, C["maroon"])
        k.strip((s - 1.1, -0.1), (s + 1.1, -0.1), 0.12, 1.75, h + 0.07, h + 0.13, C["white"], proud=0.02)
        k.strip((s - 1.1, -0.1), (s + 1.1, -0.1), 1.9, 2.1, h + 0.03, h + 0.18, C["white"], proud=0.02)
    z = site.ground(-2.5, 0.2)
    site.drum(-2.5, 0.2, z, z + 0.95, 0.3, 0.36, 8, C["bin"])
    site.drum(-2.5, 0.2, z + 0.95, z + 1.3, 0.4, 0.12, 8, C["bin"], C["bin"])


# CIR frame: u east along the south front, v north; the front stands on v = -17, the road's near edge on v = -49
APRON = ((-15.0, -31.5), (3.4, -34.0), (4.4, -40.0), (4.2, -48.4), (15.6, -48.4), (14.8, -40.0), (15.6, -34.0), (27.0, -31.0), (27.0, -20.5), (-15.0, -20.5))
FORECOURT = ((1.6, -27.0), (13.4, -27.0), (13.4, -18.9), (1.6, -18.9))
ISLAND = ((9.4, -45.0), (8.6, -32.5))


def _stone_wall(site: Site, line: tuple, height: float = 0.95) -> None:
    path = LineString(line)
    count = max(1, round(path.length / 1.9))
    for i in range(count):
        a, b = (path.interpolate(path.length * t / count).coords[0] for t in (i, i + 1))
        site.wall(a, b, -0.5, height, 0.22, C["stone_a" if i % 3 else "stone_b"], C["coping"])


def _cir_forecourt(site: Site) -> None:
    red = Polygon(FORECOURT)
    island = LineString(ISLAND).buffer(1.15, quad_segs=5)
    site.sheet(Polygon(APRON).difference(red).difference(island.buffer(-0.1)), LIFT_M + 0.03, ASPHALT)
    site.sheet(red, LIFT_M + 0.12, C["red_paving"])
    for u in (1.6, 13.4):
        site.wall((u, -27.0), (u, -21.5), -0.3, 0.95, 0.2, C["cream_wall"], C["coping"])
    ring = list(island.exterior.coords)
    for a, b in zip(ring, ring[1:]):
        site.wall(a, b, -0.4, 0.85, 0.1, C["cream_wall"])
        site.wall(a, b, 0.85, 0.97, 0.2, C["coping"])
    site.sheet(island.buffer(-0.12), 0.9, C["lawn"], cell=4.0)
    _stone_wall(site, ((3.0, -47.9), (2.6, -40.0), (1.4, -35.2), (-15.0, -32.7)))
    _stone_wall(site, ((16.6, -47.9), (16.0, -40.0), (17.2, -35.2), (27.4, -32.2)))
    _stone_wall(site, ((3.0, -47.9), (-20.0, -48.7), (-42.0, -49.4)))
    _stone_wall(site, ((16.6, -47.9), (30.0, -46.6)))
    for i in range(5):  # brown-leaf shrubs above the wall
        u, v = -1.0 - i * 2.6, -34.0 + i * 0.35 - 1.2
        g = site.ground(u, v)
        site.drum(u, v, g, g + 1.0, 0.9, 0.45, 6, C["leaf"], C["leaf"])
    for u, v, colour in ((17.0, -23.0, "#24262B"), (19.0, -23.4, "#5B2A2A"), (-3.0, -24.0, "#2E3B52"), (-5.0, -24.2, "#24262B")):
        site.bike(u, v, site.ground(u, v) + LIFT_M + 0.05, colour)


def build_hero(context: dict[str, Any]) -> None:
    site = Site(context["terrain"], cir_to_xy)
    _cir_forecourt(site)
    for (origin, rot), build, reach in ((KALARI, _kalari, (-12.0, 18.0, -10.0, 10.0)), (HUT, _hut, (-5.5, 5.5, -3.0, 3.5)), (BOARD, _boards, (-6.5, 3.0, -3.5, 1.5))):
        to_xy = _frame(origin, rot)
        build(site.at(to_xy))
        _keep_clear(context, to_xy, reach)
    _plant(context)
    _keep_clear(context, cir_to_xy, (1.0, 18.0, -50.0, -18.0))
    _keep_clear(context, cir_to_xy, (-16.0, 28.0, -32.0, -18.0))
    print(f"  CIR roadside: {site.finish('STATIC_Build_CirRoadside', context['mat_hero_accents'])} faces")


# Shade trees seen in the photos: the lawn above CIR's stone wall, the wood round the hall, and along the main road
WOODS = (
    (((104.0, 252.5), (146.0, 257.5), (145.0, 271.5), (118.0, 270.0), (102.0, 266.0)), 13),
    (((163.5, 260.0), (186.0, 262.5), (184.0, 288.0), (170.0, 283.0), (160.5, 270.0)), 9),
    (((46.0, 172.0), (88.0, 168.0), (91.5, 214.0), (50.0, 218.0)), 20),
    (((44.0, 122.0), (68.0, 125.0), (69.0, 137.0), (44.0, 133.0)), 4),
    (((80.0, 124.0), (98.0, 127.0), (97.0, 142.0), (80.0, 138.5)), 4),
)
OPEN = ((58.0, 180.0, 95.0, 201.0), (86.0, 162.0, 95.0, 175.0))  # hall and its forecourt, map board


def _plant(context: dict[str, Any]) -> None:
    """Zones draw no random numbers from the main scatter, so trees elsewhere stay where they are."""
    rng = random.Random(2112)
    for ring, count in WOODS:
        shape, spots = Polygon(ring), []
        x0, y0, x1, y1 = shape.bounds
        for _ in range(count * 60):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            blocked = any(a <= x <= c and b <= y <= d for a, b, c, d in OPEN)
            if len(spots) < count and not blocked and shape.contains(Point(x, y)) and all(math.dist((x, y), q[:2]) > 5.2 for q in spots):
                spots.append((x, y, 1, round(rng.uniform(1.0, 1.55), 2), rng.randrange(4)))
        context.setdefault("tree_zones", []).append({"ring": list(ring), "trees": spots})


def _keep_clear(context: dict[str, Any], to_xy: Any, rect: tuple[float, float, float, float]) -> None:
    """No tree inside: applied after scattering, so trees elsewhere keep their places."""
    pts = [to_xy(u, v) for u in rect[:2] for v in rect[2:]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    context["tree_clear_rects"].append((min(xs), min(ys), max(xs), max(ys)))
