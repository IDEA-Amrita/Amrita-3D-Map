"""CIR's west front: the slab plaza that narrows from the main road to the tiled porch, and its garden.

Sources: photo 152319, video 5:27-6:27, Google satellite. CIR frame: u east, v north; the porch covers (-33.3..-23.3, -1.4..15.3).
"""

from __future__ import annotations

import random
from typing import Any

from shapely.geometry import Polygon

from campus_frame import cir_to_xy
from hero_models.site_extras import (
    BARK_LIGHT, GRANITE, blob, coped_edge, crooked_tree, flowering, fronds, garden_lamp, hedge, limb, pot, shrub, slab_lane, smooth,
)
from hero_models.site_kit import Site, seen

LAWN, KERB, KERB_TOP = seen("#8CA650"), seen("#A8A498"), seen("#C2BEB2")
GREENS = [seen(c) for c in ("#6B8B3C", "#7E9E48", "#5B7B35")]
FERN = [seen(c) for c in ("#55773A", "#658A43", "#486A33")]
# lanes as (u, v, half width): the wide south plaza curves up into the porch; the north one leaves it for the road
SOUTH_LANE = ((-52.7, -18.9, 8.2), (-46.0, -17.4, 6.0), (-39.5, -15.6, 4.6), (-33.2, -12.6, 3.7), (-29.6, -7.6, 3.5), (-28.6, -1.6, 3.9))
NORTH_LANE = ((-28.6, 15.4, 3.9), (-29.0, 19.6, 3.2), (-32.4, 23.6, 3.0), (-39.0, 25.6, 3.0), (-45.5, 26.4, 3.4), (-51.8, 27.0, 4.6))
GARDEN = ((-48.2, -9.6), (-41.0, -9.8), (-35.6, -7.2), (-33.4, -2.0), (-34.6, -1.8), (-34.6, 15.6), (-33.0, 19.0), (-36.0, 21.6), (-48.2, 22.4))


def _lane(site: Site, line: tuple, lanes: int, rng: random.Random, kerb_ends: tuple[int, int]) -> None:
    left, right = slab_lane(site, smooth(line, 1.25), lanes, 0.32, GRANITE, rng)
    for edge, every in ((left, 3), (right, 3)):
        inner = edge[kerb_ends[0]:len(edge) - kerb_ends[1]]
        coped_edge(site, inner[::2] + ([inner[-1]] if len(inner) % 2 == 0 else []), -0.2, 0.62, KERB, KERB_TOP, half=0.17, lip=0.04)
        for i, (u, v) in enumerate(inner):
            if i % every == 1:
                pot(site, u, v, site.ground(u, v) + 0.62, rng)


def _mouth(site: Site, v0: float, v1: float) -> None:
    """Paving that eases the end of a lane down over the kerb onto the main road."""
    count = 6
    for i in range(count):
        a, b = (v0 + (v1 - v0) * t / count for t in (i, i + 1))
        pts = [(_road_edge(v) + du, v, up) for v, du, up in ((a, -0.35, 0.25), (a, 1.7, 0.335), (b, 1.7, 0.335), (b, -0.35, 0.25))]
        site.kit.quad([(u, v, site.ground(u, v) + up) for u, v, up in pts[::-1]], GRANITE[i % 2])


def _road_edge(v: float) -> float:
    return -53.2 + (v + 49.6) * 0.02


def _garden(site: Site, rng: random.Random) -> None:
    site.sheet(Polygon(GARDEN), 0.1, LAWN, cell=3.5)
    pink = [seen(c) for c in ("#D0567C", "#DB7F9B", "#C24468")]
    hedge(site, ((-48.5, -9.4), (-48.1, 21.8)), 0.95, 0.55, rng)
    hedge(site, ((-48.7, -27.6), (-41.6, -24.6), (-35.0, -21.4)), 0.7, 0.45, rng)
    for u, v in ((-49.0, -8.4), (-48.8, 6.2), (-48.6, 20.6), (-43.0, -24.4), (-36.2, -8.6), (-35.4, 20.4)):
        garden_lamp(site, u, v)
    site.sheet(Polygon(((-40.8, 6.0), (-34.4, 6.0), (-34.4, 7.9), (-40.8, 7.9))), 0.3, GRANITE[0], cell=2.0)  # walk to the pond
    # frangipani by the pond: bare forked branches under a thin flat crown
    crooked_tree(site, -44.6, 14.6, [((0, 0, 0), (0.1, 0, 1.0), 0.17, 0.14), ((0.1, 0, 1.0), (-0.9, 0.4, 2.5), 0.11, 0.06), ((0.1, 0, 1.0), (1.0, -0.6, 2.6), 0.11, 0.06),
                                     ((0.1, 0, 1.0), (0.3, 1.1, 2.6), 0.1, 0.06), ((-0.9, 0.4, 2.5), (-1.7, 0.1, 3.4), 0.06, 0.04), ((1.0, -0.6, 2.6), (1.7, -1.3, 3.4), 0.06, 0.04)],
                 [(-1.6, 0.2, 3.6, 0.9, 0.35), (1.6, -1.2, 3.6, 0.9, 0.35), (0.3, 1.4, 3.1, 0.9, 0.35), (0.1, -0.1, 3.5, 0.8, 0.3)], rng, seen("#A79A85"))
    # sago palm in front of the sign, ponytail palms, the clipped topiary and flowering beds
    for u, v, h, reach in ((-39.4, 0.6, 1.2, 1.9), (-37.6, 12.6, 0.5, 1.3), (-46.0, 3.4, 0.4, 1.1)):
        z = site.ground(u, v)
        limb(site, (u, v, z), (u, v, z + h), 0.24, 0.18, seen("#6B5540"))
        fronds(site, u, v, z + h, reach, 0.75, 13, FERN, rng)
        fronds(site, u, v, z + h, reach * 0.7, 1.05, 9, FERN, rng)
    for u, v in ((-38.0, -6.0), (-36.0, 17.6)):
        z = site.ground(u, v)
        limb(site, (u, v, z), (u, v, z + 0.6), 0.42, 0.2, BARK_LIGHT)
        limb(site, (u, v, z + 0.6), (u + 0.1, v, z + 2.6), 0.18, 0.1, BARK_LIGHT)
        fronds(site, u + 0.1, v, z + 2.6, 0.9, 0.35, 12, GREENS, rng)
        fronds(site, u + 0.1, v, z + 2.4, 0.7, 0.1, 9, GREENS, rng)
    # lilies and orange flowers in front of the porch, bushes and low hedges round the pond
    orange = [seen(c) for c in ("#DE8632", "#E8A93C")]
    for v in (0.4, 2.2, 4.2, 9.6, 11.4, 13.4):
        flowering(site, -36.4, v, 0.6, 0.75, GREENS, orange, rng)
    for i, (u, v) in enumerate(((-47.3, 1.0), (-47.2, 5.0), (-47.2, 9.6), (-39.8, 3.2), (-39.6, 10.9), (-44.0, 0.2), (-42.6, 13.6))):
        if i % 3 == 0:
            flowering(site, u, v, 0.7, 1.0, GREENS, pink, rng)
        else:
            shrub(site, u, v, 0.7, 0.9 + 0.2 * (i % 2), GREENS, rng)
    for u, v in ((-44.4, -7.2), (-41.6, -7.6), (-46.4, 10.4), (-46.2, 19.8)):
        shrub(site, u, v, 0.6, 0.9, GREENS, rng)
    z = site.ground(-39.2, 18.6)
    limb(site, (-39.2, 18.6, z), (-39.2, 18.6, z + 0.9), 0.07, 0.06, BARK_LIGHT)
    blob(site, -39.2, 18.6, z + 1.25, 0.75, 0.42, GREENS, rng, sides=8)
    for u, v in ((-46.8, -12.2), (-37.2, -7.6), (-24.6, 21.6)):  # oleanders at the corners of the plaza
        flowering(site, u, v, 0.75, 1.9, GREENS, pink, rng)
    # planting along the wing: pots on the low wall and shrubs under the windows
    for i, v in enumerate((-19.6, -17.2, -14.8, -12.4, -10.0)):
        flowering(site, -24.1, v, 0.55, 0.8, GREENS, pink if i % 2 else orange, rng)
        pot(site, -25.0, v + 1.1, site.ground(-25.0, v + 1.1) + 0.1, rng)


def build_hero(context: dict[str, Any]) -> None:
    site, rng = Site(context["terrain"], cir_to_xy), random.Random(152319)
    _lane(site, SOUTH_LANE, 8, rng, (3, 6))
    _lane(site, NORTH_LANE, 5, rng, (6, 3))
    _mouth(site, -27.4, -10.4)
    _mouth(site, 21.8, 32.2)
    for corner in (((-52.4, -27.5), (-49.0, -27.5), (-45.0, -23.5), (-52.4, -23.5)), ((-52.2, -13.0), (-47.0, -13.0), (-47.0, -9.3), (-50.2, -9.3), (-50.2, -10.3), (-52.2, -10.3)),
                   ((-51.6, 21.7), (-48.4, 21.7), (-46.0, 24.0), (-51.6, 24.0)), ((-51.4, 29.8), (-48.0, 29.0), (-49.0, 32.3), (-51.4, 32.3))):
        site.sheet(Polygon(corner), 0.3, GRANITE[0], cell=3.0)  # paving between the lane mouths and the footpaths
    _garden(site, rng)
    print(f"  CIR front garden: {site.finish('STATIC_Build_CirFrontGarden', context['mat_hero_accents'])} faces")
