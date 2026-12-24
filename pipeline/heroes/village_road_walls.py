"""Modular hero: the campus compound walls and fences along the public village road and Station Road.

Reference: Google Street View (Aug 2026 capture), walked every ~12 m along the road that cuts through the
campus. Each stretch keeps the look seen there; the routes, gate and hut live in `overrides.json` under
`compound_walls` (local metres, x east, y north). Stretch letters match the pull request:

* `block_piers` (A)  grey concrete block, square piers about every 3 m, low rubble footing
* `block_wire`  (B)  grey block, strands of barbed wire on posts; `block_wire_stone` has the tall rubble base
* `block`            the same block with no wire (beside the staff-quarters steel gate)
* `wire_fence`  (C)  thin green posts with strands of wire and a few raking braces
* `chainlink`   (D)  chain-link on a low stone base (mesh goes into the tennis cage's alpha-blended object)
* `stone_tiers` (E)  stone wall in two set-back tiers with wire strands above
* `pillared`    (F)  pale block with cream pillars, on a stone-pitched bank where `bank` is given

Every solid follows the terrain in short segments with its foot below ground, layers differ by 10 cm or more
so they survive the 7-8 cm Draco grid, and a run is opened wherever a mapped road or path crosses it. This
module is named to load after `tennis_courts` (it appends to `GROUND_TennisFence`).
"""

from __future__ import annotations

import math
from typing import Any, Callable

import bmesh

from hero_models.geom_helpers import add_box_vc, add_quad_vc, add_tri_vc, srgb_hex_to_linear_rgba

SEGMENT_M = 6.0
SINK_M = 0.5            # how far footings reach below ground
RIBBON_M = 0.09         # height of one wire strand: thinner ones vanish on the Draco grid
TREE_CLEAR_M = 1.6
FOOT_PATH_GAP_M = 3.0
ROAD_GAP_M = 6.5

C_BLOCK = ("#B9B9B1", "#B0B0A8", "#C2C1B9")
C_COPE = "#A3A39C"
C_RUBBLE = ("#9C9285", "#91877A")
C_PIER = "#C6C5BB"
C_PALE = ("#D0CDC0", "#C7C4B7", "#D8D5C8")
C_CREAM = "#E8E1C2"
C_PITCH = ("#9C968A", "#A29C90", "#979185", "#A59F93")
C_STONE = ("#958E85", "#898379")
C_WIRE = "#5F615F"
C_POST_GREEN = "#40604A"
C_POST_GREY = "#8C8F8B"
C_GATE = ("#D3D8DA", "#C2C8CB")
C_HUT = "#E4E1D8"
C_HUT_ROOF = "#55524E"

Point = tuple[float, float]


def _rgb(h: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(h)


def build_hero(context: dict[str, Any]) -> None:
    import bpy

    data = context["overrides"].get("compound_walls") or {}
    runs = data.get("runs") or []
    if not runs:
        return
    host = bpy.data.objects.get("STATIC_HeroAccents")
    if host is None:
        print("  WARNING: no STATIC_HeroAccents; compound walls skipped")
        return
    bm = bmesh.new()
    bm.from_mesh(host.data)
    kit = _Kit(bm, bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color"), context["terrain"])

    crossings = _road_lines(context)
    clear_lines: list[tuple[list[Point], float]] = []
    built = openings = 0.0
    for run in runs:
        path = [(float(x), float(y)) for x, y in run["path"]]
        pieces = _open_at_roads(path, crossings)
        openings += len(pieces) - 1
        for piece in pieces:
            STYLES[run["style"]](kit, piece, run)
            clear_lines.append((piece, TREE_CLEAR_M + (run.get("bank") or {}).get("width", 0.0)))
            built += _length(piece)
    for gate in data.get("gates") or []:
        _gate(kit, tuple(gate["from"]), tuple(gate["to"]))
        clear_lines.append(([tuple(gate["from"]), tuple(gate["to"])], 3.0))
    for hut in data.get("huts") or []:
        _hut(kit, *hut)

    bm.normal_update()
    bm.to_mesh(host.data)
    host.data.update()
    bm.free()
    _chainlink(kit.mesh_panels)

    far = -1.0e5  # an empty zone far off the map: only its clear lines matter
    context["tree_zones"].append({"ring": [(far, far), (far + 1.0, far), (far, far + 1.0)], "trees": [],
                                  "clear_lines": clear_lines})
    print(f"  Compound walls: {built:.0f} m in {len(runs)} runs, {int(openings)} road openings")


# --- geometry kit ------------------------------------------------------------------------------------------

class _Kit:
    def __init__(self, bm: Any, col: Any, terrain: Any) -> None:
        self.bm, self.col, self.terrain = bm, col, terrain
        self.mesh_panels: list[list[tuple[float, float, float]]] = []

    def ground(self, p: Point) -> float:
        return self.terrain.sample(*p)

    def quad(self, pts: list[tuple[float, float, float]], hex_colour: str) -> None:
        a, b, c, d = (self.bm.verts.new(p) for p in pts)
        add_quad_vc(self.bm, self.col, a, b, c, d, _rgb(hex_colour))

    def tri(self, pts: list[tuple[float, float, float]], hex_colour: str) -> None:
        add_tri_vc(self.bm, self.col, tuple(self.bm.verts.new(p) for p in pts), _rgb(hex_colour))

    def solid(self, nodes: list[Point], half: float, z0: Callable[[int], float], z1: Callable[[int], float],
              shades: tuple[str, ...], top: str) -> None:
        """One continuous mitred wall through `nodes`: two faces, a top and end caps (no bottom)."""
        left, right = _offset(nodes, half), _offset(nodes, -half)
        for i in range(len(nodes) - 1):
            j, c = i + 1, shades[(i * 7 + len(nodes)) % len(shades)]
            self.quad([(*left[j], z0(j)), (*left[i], z0(i)), (*left[i], z1(i)), (*left[j], z1(j))], c)
            self.quad([(*right[i], z0(i)), (*right[j], z0(j)), (*right[j], z1(j)), (*right[i], z1(i))], c)
            self.quad([(*right[i], z1(i)), (*right[j], z1(j)), (*left[j], z1(j)), (*left[i], z1(i))], top)
        for i, (a, b) in ((0, (left, right)), (len(nodes) - 1, (right, left))):
            self.quad([(*a[i], z0(i)), (*b[i], z0(i)), (*b[i], z1(i)), (*a[i], z1(i))], shades[0])

    def block(self, p: Point, angle: float, half_along: float, half_across: float, z0: float, z1: float,
              side: str, cap: str) -> None:
        add_box_vc(self.bm, self.col, p[0], p[1], z0, z1, half_along, half_across, _rgb(side), _rgb(cap),
                   rot_rad=angle)

    def post(self, p: Point, z0: float, z1: float, width: float, hex_colour: str) -> None:
        """Two crossed blades: four triangles, visible from every side."""
        h = width / 2.0
        for dx, dy in ((h, 0.0), (0.0, h)):
            self.quad([(p[0] - dx, p[1] - dy, z0), (p[0] + dx, p[1] + dy, z0),
                       (p[0] + dx, p[1] + dy, z1), (p[0] - dx, p[1] - dy, z1)], hex_colour)

    def strand(self, a: tuple[float, float, float], b: tuple[float, float, float], hex_colour: str) -> None:
        h = RIBBON_M / 2.0
        self.quad([(a[0], a[1], a[2] - h), (b[0], b[1], b[2] - h), (b[0], b[1], b[2] + h), (a[0], a[1], a[2] + h)],
                  hex_colour)

    def wires(self, nodes: list[Point], base: float, heights: tuple[float, ...]) -> None:
        for a, b in zip(nodes, nodes[1:]):
            za, zb = self.ground(a) + base, self.ground(b) + base
            for h in heights:
                self.strand((*a, za + h), (*b, zb + h), C_WIRE)


# --- styles ------------------------------------------------------------------------------------------------

def _wall(kit: _Kit, path: list[Point], footing: float, height: float, shades: tuple[str, ...] = C_BLOCK,
          footing_shades: tuple[str, ...] = C_RUBBLE) -> list[Point]:
    nodes = _resample(path, SEGMENT_M)
    g = [kit.ground(p) for p in nodes]
    kit.solid(nodes, 0.24, lambda i: g[i] - SINK_M, lambda i: g[i] + footing, footing_shades, footing_shades[0])
    kit.solid(nodes, 0.14, lambda i: g[i] + footing, lambda i: g[i] + height, shades, C_COPE)
    return nodes


def _block_piers(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    _wall(kit, path, 0.3, 2.1)
    for p, angle in _stations(path, 3.0):
        z = kit.ground(p)
        kit.block(p, angle, 0.25, 0.25, z + 0.3, z + 2.24, C_PIER, C_COPE)


def _block(kit: _Kit, path: list[Point], run: dict[str, Any], footing: float = 0.35, height: float = 2.2) -> list[Point]:
    nodes = _wall(kit, path, footing, height)
    for i in range(1, len(path) - 1):  # the stepped pilasters where the wall turns
        z = kit.ground(path[i])
        angle = math.atan2(path[i + 1][1] - path[i - 1][1], path[i + 1][0] - path[i - 1][0])
        kit.block(path[i], angle, 0.35, 0.34, z - SINK_M, z + height + 0.14, C_PIER, C_COPE)
    return nodes


def _block_wire(kit: _Kit, path: list[Point], run: dict[str, Any], footing: float = 0.35, height: float = 2.2) -> None:
    _block(kit, path, run, footing, height)
    nodes = _resample(path, 3.5)
    for p in nodes:
        z = kit.ground(p) + height
        kit.post(p, z, z + 0.72, 0.1, C_POST_GREY)
    kit.wires(nodes, height, (0.34, 0.66))


def _block_wire_stone(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    _block_wire(kit, path, run, 1.15, 2.45)


def _plain_block(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    _block(kit, path, run, 0.3, 2.1)


def _wire_fence(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    nodes = _resample(path, 3.0)
    for i, p in enumerate(nodes):
        z = kit.ground(p)
        kit.post(p, z - 0.3, z + 1.65, 0.12, C_POST_GREEN)
        if i % 5 == 2 and i + 1 < len(nodes):  # raking brace
            q = _lerp(p, nodes[i + 1], 0.35)
            kit.strand((*p, z + 1.4), (*q, kit.ground(q) + 0.02), C_POST_GREEN)
    kit.wires(nodes, 0.0, (0.55, 1.05, 1.55))


def _chain_run(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    nodes = _resample(path, 2.5)
    g = [kit.ground(p) for p in nodes]
    kit.solid(nodes, 0.2, lambda i: g[i] - SINK_M, lambda i: g[i] + 0.55, C_STONE, C_COPE)
    for p, z in zip(nodes, g):
        kit.post(p, z + 0.55, z + 2.65, 0.11, C_POST_GREY)
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        kit.mesh_panels.append([(*a, g[i] + 0.55), (*b, g[i + 1] + 0.55), (*b, g[i + 1] + 2.55), (*a, g[i] + 2.55)])
    kit.wires(nodes, 0.0, (2.58,))


def _stone_tiers(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    nodes = _resample(path, SEGMENT_M)
    g = [kit.ground(p) for p in nodes]
    kit.solid(nodes, 0.36, lambda i: g[i] - SINK_M, lambda i: g[i] + 0.75, C_STONE, C_RUBBLE[0])
    kit.solid(nodes, 0.18, lambda i: g[i] + 0.75, lambda i: g[i] + 1.18, C_STONE, C_COPE)
    posts = _resample(path, 3.0)
    for p in posts:
        z = kit.ground(p)
        kit.post(p, z + 1.18, z + 2.62, 0.1, C_POST_GREY)
    kit.wires(posts, 0.0, (1.6, 2.05, 2.5))


def _pillared(kit: _Kit, path: list[Point], run: dict[str, Any]) -> None:
    nodes = _resample(path, 3.0)
    g = [kit.ground(p) for p in nodes]
    bank = run.get("bank")
    rise = [0.0] * len(nodes)
    if bank:
        h0, h1 = bank["height"]
        rise = [h0 + (h1 - h0) * i / max(1, len(nodes) - 1) for i in range(len(nodes))]
        _pitched_bank(kit, nodes, g, rise, bank["width"] * (1.0 if bank["side"] == "left" else -1.0))
    kit.solid(nodes, 0.24, lambda i: g[i] - SINK_M, lambda i: g[i] + rise[i] + 0.2, C_STONE, C_STONE[0])
    kit.solid(nodes, 0.12, lambda i: g[i] + rise[i] + 0.2, lambda i: g[i] + rise[i] + 1.7, C_PALE, C_COPE)
    for p, angle in _stations(path, 3.0):
        base = kit.ground(p) + _rise_at(p, nodes, rise)
        kit.block(p, angle, 0.23, 0.23, base + 0.2, base + 1.88, C_CREAM, C_CREAM)


def _pitched_bank(kit: _Kit, nodes: list[Point], g: list[float], rise: list[float], width: float) -> None:
    """Sloping stone facing from the road verge up to the foot of the wall, in a two-row patchwork."""
    toe, crest = _offset(nodes, width), _offset(nodes, math.copysign(0.2, width))
    half = [_lerp(t, c, 0.5) for t, c in zip(toe, crest)]
    foot = [kit.ground(p) - 0.3 for p in toe]  # the toe sits on its own ground, not the wall's
    rows = (
        [(*p, foot[i]) for i, p in enumerate(toe)],
        [(*p, max(g[i] + rise[i] * 0.52, kit.ground(p) + 0.1)) for i, p in enumerate(half)],
        [(*p, g[i] + rise[i] + 0.1) for i, p in enumerate(crest)],
    )
    for r in range(2):
        for i in range(len(nodes) - 1):
            kit.quad([rows[r][i], rows[r][i + 1], rows[r + 1][i + 1], rows[r + 1][i]],
                     C_PITCH[(i * 3 + r * 2) % len(C_PITCH)])
    for i in (0, len(nodes) - 1):
        kit.tri([rows[0][i], rows[2][i], (*crest[i], foot[i])], C_PITCH[2])


STYLES: dict[str, Callable[[_Kit, list[Point], dict[str, Any]], None]] = {
    "block_piers": _block_piers,
    "block_wire": _block_wire,
    "block_wire_stone": _block_wire_stone,
    "block": _plain_block,
    "wire_fence": _wire_fence,
    "chainlink": _chain_run,
    "stone_tiers": _stone_tiers,
    "pillared": _pillared,
}


# --- gate, hut, chain-link mesh ----------------------------------------------------------------------------

def _gate(kit: _Kit, a: Point, b: Point) -> None:
    """Corrugated steel sheet gate, closed, between two square pillars."""
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    for p in (a, b):
        z = kit.ground(p)
        kit.block(p, angle, 0.34, 0.34, z - SINK_M, z + 2.5, C_PIER, C_COPE)
    sheets = 6
    for k in range(sheets):
        p, q = _lerp(a, b, k / sheets), _lerp(a, b, (k + 1) / sheets)
        mid = _lerp(p, q, 0.5)
        z = kit.ground(mid)
        kit.block(mid, angle, math.dist(p, q) / 2.0, 0.07 if k % 2 else 0.12, z + 0.12, z + 2.15,
                  C_GATE[k % 2], C_GATE[k % 2])


def _hut(kit: _Kit, x: float, y: float, angle: float) -> None:
    z = kit.ground((x, y))
    kit.block((x, y), angle, 1.1, 0.9, z - 0.3, z + 2.3, C_HUT, C_HUT)
    kit.block((x, y), angle, 1.3, 1.1, z + 2.3, z + 2.46, C_HUT_ROOF, C_HUT_ROOF)


def _chainlink(panels: list[list[tuple[float, float, float]]]) -> None:
    import bpy

    host = bpy.data.objects.get("GROUND_TennisFence")
    if host is None or not panels:
        return
    fbm = bmesh.new()
    fbm.from_mesh(host.data)
    faces = [fbm.faces.new([fbm.verts.new(p) for p in panel]) for panel in panels]
    bmesh.ops.triangulate(fbm, faces=faces)
    fbm.to_mesh(host.data)
    host.data.update()
    fbm.free()


# --- plan geometry (no Blender) ----------------------------------------------------------------------------

def _lerp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _length(path: list[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def _resample(path: list[Point], step: float) -> list[Point]:
    """The polyline with every leg split into equal parts no longer than `step` (corners kept)."""
    out = [path[0]]
    for a, b in zip(path, path[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out.extend(_lerp(a, b, k / n) for k in range(1, n + 1))
    return out


def _stations(path: list[Point], spacing: float) -> list[tuple[Point, float]]:
    """(point, heading of the wall) for piers: both ends of every leg and evenly between."""
    out: list[tuple[Point, float]] = []
    for a, b in zip(path, path[1:]):
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        n = max(1, round(math.dist(a, b) / spacing))
        out.extend((_lerp(a, b, k / n), angle) for k in range(0 if not out else 1, n + 1))
    return out


def _offset(nodes: list[Point], d: float) -> list[Point]:
    """Mitred offset of a polyline, `d` metres to the left of its direction of travel."""
    out = []
    for i, p in enumerate(nodes):
        normals = []
        for a, b in ((nodes[i - 1], p) if i else (p, nodes[1]), (p, nodes[i + 1]) if i + 1 < len(nodes) else (nodes[i - 1], p)):
            ln = math.dist(a, b) or 1.0
            normals.append((-(b[1] - a[1]) / ln, (b[0] - a[0]) / ln))
        (ax, ay), (bx, by) = normals
        k = d / max(0.35, 1.0 + ax * bx + ay * by)
        out.append((p[0] + (ax + bx) * k, p[1] + (ay + by) * k))
    return out


def _rise_at(p: Point, nodes: list[Point], rise: list[float]) -> float:
    return rise[min(range(len(nodes)), key=lambda i: math.dist(p, nodes[i]))]


def _road_lines(context: dict[str, Any]) -> list[tuple[list[Point], float]]:
    """Every mapped road and footpath as (polyline, width of the opening it needs)."""
    config = context["config"]

    def xy(lat: float, lon: float) -> Point:
        x, z = config.latlon_to_local_xz(lat, lon)
        return (x, -z)

    def gap(subtype: str) -> float:
        return FOOT_PATH_GAP_M if subtype in ("footway", "path", "steps", "pedestrian") else ROAD_GAP_M

    lines = []
    for f in context["raw_osm"]["features"]:
        if (f.get("properties") or {}).get("layer") == "path":
            pts = [xy(c[1], c[0]) for c in config.path_coords(f)]
            lines.append((pts, gap(str(f["properties"].get("subtype")))))
    for road in context["overrides"].get("custom_roads") or []:
        lines.append(([xy(lat, lon) for lat, lon in road.get("points") or []], gap(str(road.get("subtype")))))
    return lines


def _open_at_roads(path: list[Point], roads: list[tuple[list[Point], float]]) -> list[list[Point]]:
    """Cut `path` wherever a road or path crosses it."""
    cuts: list[tuple[float, float]] = []
    travelled = 0.0
    for a, b in zip(path, path[1:]):
        length = math.dist(a, b)
        rx, ry = b[0] - a[0], b[1] - a[1]
        for line, width in roads:
            for c, d in zip(line, line[1:]):
                sx, sy = d[0] - c[0], d[1] - c[1]
                det = rx * sy - ry * sx
                if abs(det) < 1e-9:
                    continue
                t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / det
                u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / det
                if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
                    s = travelled + t * length
                    cuts.append((s - width / 2.0, s + width / 2.0))
        travelled += length
    if not cuts:
        return [path]
    pieces, start = [], 0.0
    for lo, hi in [*sorted(cuts), (travelled, travelled)]:
        if lo - start > 1.0:
            pieces.append(_slice(path, start, lo))
        start = max(start, hi)
    return pieces


def _slice(path: list[Point], s0: float, s1: float) -> list[Point]:
    out: list[Point] = []
    travelled = 0.0
    for a, b in zip(path, path[1:]):
        length = math.dist(a, b) or 1.0
        lo, hi = max(s0, travelled), min(s1, travelled + length)
        if hi > lo:
            if not out:
                out.append(_lerp(a, b, (lo - travelled) / length))
            out.append(_lerp(a, b, (hi - travelled) / length))
        travelled += length
    return out
