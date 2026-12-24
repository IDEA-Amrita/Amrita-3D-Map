"""West workshops / Automotive zone: woodland only, kept clean around the mapped workshop halls.

`trees` (a `tree_zones` entry) and `tint_grid` (terrain vertex tint, no triangles) come from
`pipeline/data/west_zone_grounds.json`, traced from the satellite image. The file also traces dirt tracks, bare
yards, polyhouses and unmapped sheds; those are deliberately not built, to keep the area uncluttered. The
OSM workshop halls are rebuilt in `hero_models/west_zone_hero.py`.

Nothing here is added to `solid_colliders`: the campus tree scatter must see the same inputs as before (see
`scatter_legacy.py`); the tree zone owns every tree inside the ring instead.
"""

from __future__ import annotations

from typing import Any

from hero_models import west_zone_hero
from heroes.gargi_guesthouse_grounds import _tint_terrain


def build_hero(context: dict[str, Any]) -> None:
    data = west_zone_hero.load_data()
    ring = [(float(x), float(y)) for x, y in data["ring"]]
    tinted = _tint_terrain(ring, data["tint_grid"])
    trees = [(float(x), float(y), int(t), float(s), int(sh)) for x, y, t, s, sh in data["trees"]]
    context.setdefault("tree_zones", []).append({"ring": ring, "trees": trees, "clear_lines": []})
    print(f"  West zone: {len(trees)} traced trees, {tinted} terrain vertices tinted")
