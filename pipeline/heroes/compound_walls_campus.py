"""Modular hero: cream compound walls with a terracotta coping along the campus boundary and round the hostels (owner's request).

Runs are listed in `overrides.json` under `campus_compound_walls` (local metres, x east, y north):

* `boundary`: the OSM campus boundary (way/128964693) inside the map, left out wherever a wall already stands
  (village road, railway, main gate, guest house, Bhrigu) or a building, road or footpath is in the way.
* `hostel`: a compound round each hostel (Agasthya + Gauthama + Mess, Vasishta, Gargi with its basketball court,
  Maitheyi, Yagnavalkya, the Annexe, Nachiketas, Vyasa Maharishi), squared to the building about 8-12 m out from
  it and open where the roads and paths come in.

The look follows the railway wall at the main gate in the campus colours: a dark stone plinth, a 2.3 m cream
(#EFE8DC) body, a terracotta (#C27856) coping, and cream piers with terracotta tops every 24 m. Every piece
ends in a taller gate pier, where a road or path passes through. Solids follow the terrain in 12 m steps with
their feet below ground; layer heights differ by 10 cm or more so they survive the Draco grid.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh

from .village_road_walls import SINK_M, _Kit, _length, _offset, _resample, _stations

STEP_M = 12.0
TREE_CLEAR_M = 1.8

C_PLINTH = ("#77716A", "#6E6862")
C_BODY = ("#EFE8DC", "#ECE4D6", "#F1EBE0")
C_COPING = "#C27856"
C_COPING_TOP = "#B06A4A"
C_PIER = "#E6DCCB"
C_PIER_CAP = "#C27856"

PLINTH_TOP = 0.45
BODY_TOP = 2.25
COPING_TOP = 2.4
PIER_TOP = 2.6
GATE_PIER_TOP = 3.0

Point = tuple[float, float]


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    runs = (context["overrides"].get("campus_compound_walls") or {}).get("runs") or []
    if not runs:
        return
    host = bpy.data.objects.get("STATIC_HeroAccents")
    if host is None:
        print("  WARNING: no STATIC_HeroAccents; campus compound walls skipped")
        return
    bm = bmesh.new()
    bm.from_mesh(host.data)
    kit = _Kit(bm, bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color"), context["terrain"])

    clear_lines: list[tuple[list[Point], float]] = []
    built = {"boundary": 0.0, "hostel": 0.0}
    for run in runs:
        path = [(float(x), float(y)) for x, y in run["path"]]
        if len(path) < 2 or _length(path) < 3.0:
            continue
        _wall(kit, path)
        clear_lines.append((path, TREE_CLEAR_M))
        built[run.get("kind", "hostel")] = built.get(run.get("kind", "hostel"), 0.0) + _length(path)

    bm.normal_update()
    bm.to_mesh(host.data)
    host.data.update()
    bm.free()

    far = -1.0e5  # an empty zone far off the map: only its clear lines matter
    context["tree_zones"].append({"ring": [(far, far), (far + 1.0, far), (far, far + 1.0)], "trees": [],
                                  "clear_lines": clear_lines})
    print(f"  Campus compound walls: {built['boundary']:.0f} m on the boundary, "
          f"{built['hostel']:.0f} m round the hostels, {len(runs)} runs")


def _wall(kit: _Kit, path: list[Point]) -> None:
    """Plinth and body share each face (4 quads a side per step); the coping is a box run; piers every 2nd step."""
    nodes = _resample(path, STEP_M)
    g = [kit.ground(p) for p in nodes]
    for side in (1.0, -1.0):
        edge = _offset(nodes, side * 0.15)
        for i in range(len(nodes) - 1):
            j = i + 1
            a, b = (edge[i], edge[j]) if side > 0 else (edge[j], edge[i])
            za, zb = (g[i], g[j]) if side > 0 else (g[j], g[i])
            body = C_BODY[(i * 7 + len(nodes)) % len(C_BODY)]
            kit.quad([(*b, zb - SINK_M), (*a, za - SINK_M), (*a, za + PLINTH_TOP), (*b, zb + PLINTH_TOP)],
                     C_PLINTH[i % 2])
            kit.quad([(*b, zb + PLINTH_TOP), (*a, za + PLINTH_TOP), (*a, za + BODY_TOP), (*b, zb + BODY_TOP)], body)
    kit.solid(nodes, 0.21, lambda i: g[i] + BODY_TOP, lambda i: g[i] + COPING_TOP, (C_COPING,), C_COPING_TOP)
    stations = _stations(path, STEP_M)
    for k, (p, angle) in enumerate(stations):
        end = k in (0, len(stations) - 1)
        if not end and k % 2:
            continue
        z = kit.ground(p)
        if end:  # gate pier where a road or path passes, with a terracotta cap
            kit.block(p, angle, 0.42, 0.42, z - SINK_M, z + GATE_PIER_TOP, C_PIER, C_PIER)
            kit.block(p, angle, 0.5, 0.5, z + GATE_PIER_TOP, z + GATE_PIER_TOP + 0.16, C_PIER_CAP, C_PIER_CAP)
        else:
            kit.block(p, angle, 0.3, 0.3, z - SINK_M, z + PIER_TOP, C_PIER, C_PIER_CAP)
