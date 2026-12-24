"""The AB-2 front as it is on site: royal palms massed round the Nataraja fountain, a paved apron ringed by
big flowering bushes, shade trees along the roads, and the planted lawns against the building (site photos of
21 Dec 2026: `150933`, `151022`, `151046`, `151159`, `151310`).
"""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, Polygon, box

from hero_models.ab2_hero import SOUTH_PORCH, STATUE_UV
from hero_models.garden_kit import PALM, TREE, Garden, asphalt_uv, union
from hero_models.site_kit import seen

# garden in front of the building, between the roads
FRONT = [(-83.0, -69.0), (9.0, -69.0), (-1.0, -77.0), (-2.5, -97.0), (-16.0, -103.0), (-50.0, -100.0), (-64.0, -92.0)]
EAST_LAWN = [(-27.5, -61.5), (8.0, -61.5), (8.0, -50.6), (-27.5, -50.6)]
WEST_LAWN = [(-89.0, -61.0), (-47.0, -61.5), (-47.0, -50.6), (-89.0, -50.6)]
POOLS = ((-59.5, -83.0, 3.8), (-55.0, -93.5, 3.0))  # drawn by ab2_details
DISH = (-85.5, -55.5)
APRON_R = (9.1, 13.7)
DEEP = (0, 3, 3)      # canopy shades: the darker greens
FRESH = (1, 2, 4)


def _round(radius: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return (STATUE_UV[0] + radius * math.cos(a), STATUE_UV[1] + radius * math.sin(a))


def _arc(radius: float, start: float, stop: float, step: float = 6.0) -> list[tuple[float, float]]:
    n = max(1, round((stop - start) / step))
    return [_round(radius, start + (stop - start) * i / n) for i in range(n + 1)]


def _paving(garden: Garden, road: Any) -> None:
    """Granite apron round the fountain and the walk up to it from the south road."""
    centre = Point(*STATUE_UV)
    apron = centre.buffer(APRON_R[1], 16).difference(centre.buffer(APRON_R[0], 16))
    walk = box(-39.2, -103.0, -35.4, -83.5 - APRON_R[1] + 0.3)
    garden.chequer(apron.union(walk), 0.36, seen("#B4B2AA"), seen("#9C9A95"), cell=1.6)
    for u in (-40.2, -34.4):
        garden.row([(u, -102.0), (u, -97.8)], 1.9, 0.8, (1,), clear=0.6)


def _ring_planting(garden: Garden) -> None:
    for start, stop in ((14, 60), (120, 170), (190, 256), (284, 350)):  # gaps for the walks and the porch
        garden.row(_arc(15.4, start, stop), 2.1, 0.9, (1, 4, 0, 5, 3, 6))
    for deg in (20, 75, 105, 160, 205, 335):
        u, v = _round(14.2, deg)
        if garden.free(u, v, 0.4):
            garden.lamp(u, v, garden.ground(u, v))
    for deg in (40, 140, 215, 325):
        garden.bench(*_round(18.6, deg), facing=math.radians(deg + 180))


def _front_trees(garden: Garden) -> None:
    lawn = Polygon(FRONT)
    for u in (-49.5, -26.0):  # tall palms framing the porch
        for v in (-72.6, -76.0):
            garden.plant(u, v, PALM, (1.2, 1.35), (0, 2), spacing=2.5, clear=0.8)
    # two arcs of royal palms round the fountain, open towards the porch and the south walk
    for radius, step, phase in ((17.3, 30.0, 12.0), (22.0, 21.0, 2.0)):
        deg = phase
        while deg < 360.0:
            if not (58 < deg < 122 or 242 < deg < 298):
                u, v = _round(radius, deg)
                if lawn.contains(Point(u, v)):
                    garden.plant(u, v, PALM, (1.1, 1.35), (0, 1, 2), spacing=3.4, clear=1.0)
            deg += step
    rest = lawn.difference(Point(*STATUE_UV).buffer(24.0))
    garden.scatter(rest, 26, TREE, (0.9, 1.3), DEEP, spacing=5.0, clear=1.6)
    garden.scatter(rest, 6, PALM, (0.95, 1.2), (0, 2, 3), spacing=4.5, clear=1.0)
    for line in ([(-78.0, -70.4), (-52.0, -70.4)], [(-22.0, -70.4), (4.0, -70.4)], [(-4.8, -79.0), (-5.8, -95.0)],
                 [(-48.0, -97.6), (-41.0, -98.2)], [(-33.0, -99.0), (-18.0, -100.2)]):
        garden.row(line, 2.2, 0.95, (0, 3, 1))
    garden.zone(FRONT)


def _east_lawn(garden: Garden) -> None:
    for u in (-24.5, -15.5, -6.5, 2.5):
        garden.plant(u, -57.4, TREE, (1.0, 1.3), DEEP, spacing=4.0, clear=1.5)
    for u in (-20.0, -11.0, -2.0, 6.0):
        garden.plant(u, -52.8, PALM, (0.9, 1.15), (0, 2), spacing=2.5, clear=0.6)
    garden.row([(-26.0, -52.2), (6.0, -52.2)], 2.3, 0.85, (1, 0, 4))
    garden.row([(-26.0, -59.0), (6.0, -59.0)], 2.4, 0.8, (0, 3))
    garden.zone(EAST_LAWN)


def _west_lawn(garden: Garden) -> None:
    """Behind the No Entry board: a bank of bushes, slim palms beside the dish and big trees towards the west."""
    du, dv = DISH
    garden.row([(du - 4.6, -59.6), (du + 6.5, -59.6)], 1.8, 0.8, (2, 0), clear=0.5)
    for u, v, scale in ((du + 3.9, dv - 1.6, 0.62), (du + 5.4, dv + 1.4, 0.8), (du + 3.6, dv + 3.2, 0.7)):
        garden.plant(u, v, PALM, (scale, scale), (3, 4), spacing=1.5, clear=0.2)
    for u, v in ((-75.0, -57.0), (-68.0, -53.5), (-62.0, -57.5), (-55.0, -53.5), (-50.0, -58.0)):
        garden.plant(u, v, TREE, (0.95, 1.25), DEEP, spacing=4.0, clear=1.5)
    for u in (-71.5, -65.0, -58.5, -52.0):
        garden.plant(u, -59.0, PALM, (0.9, 1.1), (0, 1), spacing=2.4, clear=0.6)
    garden.row([(du + 8.0, -52.2), (-48.0, -52.2)], 2.3, 0.9, (0, 5, 1))
    garden.zone(WEST_LAWN)


def build_hero(context: dict[str, Any]) -> None:
    road = asphalt_uv(context["config"])
    u0, u1, v0, _ = SOUTH_PORCH
    keep_off = union([road, box(u0, v0, u1, -50.0), Point(*STATUE_UV).buffer(APRON_R[1]),
                      box(-39.2, -103.0, -35.4, -96.0), Point(*DISH).buffer(3.0),
                      box(-67.5, -89.0, -63.0, -83.0),  # rain-water board
                      *(Point(u, v).buffer(r + 0.4) for u, v, r in POOLS)])
    garden = Garden(context, "ab2-front", keep_off)
    _paving(garden, road)
    _ring_planting(garden)
    _front_trees(garden)
    _east_lawn(garden)
    _west_lawn(garden)
    print(f"  AB-2 front garden: {garden.finish('GROUND_Ab2FrontGarden', context['mat_hero_accents'])} faces")
