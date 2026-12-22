"""Red and grey paving on the Central Library's drop-off loop, with lamp posts along it (photos of 21 Dec 2026)."""

from __future__ import annotations

from typing import Any

from shapely.geometry import LineString

from hero_models.site_kit import Site, seen

LOOP_ID = "road/central-library-dropoff-link"
HALF_WIDTH_M = 2.35  # just inside the kerbs
LAMP_OFFSET_M = 3.9


def build_hero(context: dict[str, Any]) -> None:
    config = context["config"]
    road = next(r for r in context["overrides"]["custom_roads"] if r["id"] == LOOP_ID)
    line = LineString([(x, -z) for x, z in (config.latlon_to_local_xz(lat, lon) for lat, lon in road["points"])])
    site = Site(context["terrain"], lambda x, y: (x, y))
    strip = line.buffer(HALF_WIDTH_M, cap_style="flat", join_style="round", quad_segs=4)
    site.chequer(strip, 0.27, seen("#A9A49B"), seen("#A87466"), cell=2.0)
    for side in ("left", "right"):
        path = line.parallel_offset(LAMP_OFFSET_M, side)
        for t in (0.2, 0.8):
            x, y = path.interpolate(path.length * t).coords[0]
            site.lamp(x, y, site.ground(x, y))
    print(f"  Library forecourt: {site.finish('GROUND_LibraryForecourt', context['mat_hero_accents'])} faces")
