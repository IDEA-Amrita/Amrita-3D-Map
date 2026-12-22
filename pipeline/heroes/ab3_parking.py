"""The two open parking sheds north of AB-3, from the owner's photo of 21 Dec 2026 (20261221_145541).

Green corrugated gable roofs on thin steel posts, gable ends towards the road, with an earth lane between them and
cars parked nose to the south. Position, width and the south shed's length are from satellite view. A big tree hides
the north shed's west end there, so its length is an estimate. Local frame: u runs east along the ridges, v north.
"""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Polygon

from hero_models.geom_helpers import local_to_world_2d
from hero_models.site_kit import LIFT_M, Site, seen

ORIGIN = (-290.0, 444.0)
ROT = math.radians(2.5)
EAVE_M = 2.65
RISE_M = 1.05
BAY_M = 4.0
RIB_M = 1.15

C = {k: seen(v) for k, v in {
    "roof_a": "#6F9A84", "roof_b": "#5F8A75", "soffit": "#B9BDBC", "post": "#C9C6B6", "steel": "#6B6E6B",
    "earth": "#B99C79", "mouth": "#93938E", "fence_a": "#2F4038", "fence_b": "#26352E", "board": "#E9E8E2",
}.items()}

# (u west, u east, v south, v north) of each roof
SOUTH_SHED = (-13.7, 13.9, -8.9, -2.5)
NORTH_SHED = (-9.4, 10.6, 3.1, 9.1)
# Earth under both sheds and the lane between them, then the paved mouth over the kerb onto the road
YARD = ((-20.0, -3.2), (-14.2, -9.3), (14.6, -9.3), (14.8, 9.6), (-10.0, 9.6), (-20.0, 3.4))
MOUTH = ((13.6, -5.4), (17.6, -5.8), (19.6, -7.4), (21.5, -8.3), (20.4, -4.0), (19.4, 0.0), (18.3, 4.0), (17.5, 7.4), (16.2, 5.2), (13.6, 4.2))

# (u, v, colour); None marks an empty bay
CAR_ROWS = (
    (-5.9, (12.2, -2.55), ("#C9C8C2", "#2B2E33", "#23262C", None, "#8E9196", "#E4E3DE", "#5B2A2A", None, "#D8D7D2", "#3A4048")),
    (6.0, (8.9, -2.55), ("#4A4846", "#8FA0AC", "#1F2226", None, "#DAD9D4", "#6E7073", None)),
)
BIKES = ((15.4, -4.3, "#8E2430"), (16.3, -4.4, "#2E3B52"), (17.2, -4.5, "#3A3B3E"))
# (u, v, type, scale, shade): the rain tree over the north shed's west end, trees between AB-3 and the south shed
TREES = ((-15.8, 9.4, 1, 2.0, 1), (-20.5, -10.4, 1, 0.9, 2), (-28.5, -10.2, 1, 1.0, 0), (-25.0, 6.0, 1, 1.15, 3))
# Every tree in here comes from TREES. A zone draws no random numbers, so trees elsewhere stay where they are.
TREE_ZONE = ((-32.0, -13.0), (17.5, -13.0), (17.5, 13.5), (-32.0, 13.5))


def _to_xy(u: float, v: float) -> tuple[float, float]:
    return local_to_world_2d(*ORIGIN, u, v, ROT)


def _shed(site: Site, rect: tuple[float, float, float, float]) -> None:
    u0, u1, v0, v1 = rect
    mid = (v0 + v1) / 2.0
    k = site.kit
    frames = round((u1 - u0 - 1.0) / BAY_M)
    posts = [u0 + 0.5 + (u1 - u0 - 1.0) * i / frames for i in range(frames + 1)]
    eave = max(site.ground(u, v) for u in posts for v in (v0, v1)) + EAVE_M
    ridge = eave + RISE_M

    # Corrugated sheets: narrow strips in two close greens, with the bare underside just below
    ribs = round((u1 - u0) / RIB_M)
    for i in range(ribs):
        a, b = (u0 + (u1 - u0) * t / ribs for t in (i, i + 1))
        rgba = C["roof_a" if i % 2 else "roof_b"]
        k.quad([(a, v0, eave), (b, v0, eave), (b, mid, ridge), (a, mid, ridge)], rgba)
        k.quad([(a, mid, ridge), (b, mid, ridge), (b, v1, eave), (a, v1, eave)], rgba)
    drop = 0.07
    k.quad([(u0, mid, ridge - drop), (u1, mid, ridge - drop), (u1, v0, eave - drop), (u0, v0, eave - drop)], C["soffit"])
    k.quad([(u0, v1, eave - drop), (u1, v1, eave - drop), (u1, mid, ridge - drop), (u0, mid, ridge - drop)], C["soffit"])
    for (ua, va, za), (ub, vb, zb) in (
        ((u0, v0, eave), (u1, v0, eave)), ((u1, v1, eave), (u0, v1, eave)),
        ((u1, v0, eave), (u1, mid, ridge)), ((u1, mid, ridge), (u1, v1, eave)),
        ((u0, v1, eave), (u0, mid, ridge)), ((u0, mid, ridge), (u0, v0, eave)),
    ):
        k.quad([(ua, va, za - drop), (ub, vb, zb - drop), (ub, vb, zb), (ua, va, za)], C["roof_b"])

    for v in (v0 + 0.3, v1 - 0.3):
        for u in posts:
            site.box(u, v, 0.055, 0.055, site.ground(u, v) - 0.4, eave + 0.02, C["post"])
        site.rod((u0 + 0.1, v, eave - 0.06), (u1 - 0.1, v, eave - 0.06), 0.05, C["steel"])
    for u in posts:
        site.rod((u, v0 + 0.3, eave - 0.06), (u, v1 - 0.3, eave - 0.06), 0.04, C["steel"])
        site.rod((u, mid, eave - 0.06), (u, mid, ridge - 0.1), 0.035, C["steel"])


def _fence(site: Site) -> None:
    """Dark ribbed sheet fence closing the west part of the south shed's side towards AB-3."""
    u0, _, v0, _ = SOUTH_SHED
    end, count = 5.2, 16
    for i in range(count):
        a, b = (u0 + (end - u0) * t / count for t in (i, i + 1))
        site.wall((a, v0 + 0.05), (b, v0 + 0.05), -0.2, 2.1, 0.03, C["fence_a" if i % 2 else "fence_b"])


def build_hero(context: dict[str, Any]) -> None:
    site = Site(context["terrain"], _to_xy)
    mouth = Polygon(MOUTH)
    site.sheet(Polygon(YARD).difference(mouth), 0.14, C["earth"])
    site.sheet(mouth, LIFT_M + 0.05, C["mouth"], cell=1.5)
    for shed in (SOUTH_SHED, NORTH_SHED):
        _shed(site, shed)
    _fence(site)
    for v, (first, step), colours in CAR_ROWS:
        for i, colour in enumerate(colours):
            if colour:
                site.car(first + step * i, v, site.ground(first + step * i, v) + 0.12, colour)
    for u, v, colour in BIKES:
        site.bike(u, v, site.ground(u, v) + LIFT_M + 0.05, colour)
    u, v = 14.4, 8.8
    z = site.ground(u, v)
    site.box(u, v, 0.04, 0.04, z - 0.3, z + 2.3, C["post"])
    site.box(u, v, 0.05, 0.5, z + 1.8, z + 2.35, C["board"])

    trees = [(*_to_xy(u, v), kind, scale, shade) for u, v, kind, scale, shade in TREES]
    context.setdefault("tree_zones", []).append({"ring": [_to_xy(u, v) for u, v in TREE_ZONE], "trees": trees})

    print(f"  AB-3 parking sheds: {site.finish('STATIC_Build_Ab3Parking', context['mat_hero_accents'])} faces")
