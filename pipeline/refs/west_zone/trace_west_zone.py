"""Trace the west workshops / Automotive zone from `pipeline/refs/west_zone_sat.jpg` into
`pipeline/data/west_zone_grounds.json` (read by `heroes/west_zone.py` and `hero_models/west_zone_hero.py`).

Run from the repo root with the pipeline venv (no Blender needed):

    pipeline/.venv/bin/python pipeline/refs/west_zone/trace_west_zone.py

The satellite reference is the Esri World Imagery crop fetched with
`fetch_ref_sat.py --target west_zone --lat 10.90486 --lon 76.89520 --span 480`, i.e. a 480 m square centred
on Blender (x=-589.6, y=240.2). Its pixels map linearly to the Blender frame (x = East, y = North, metres).
OSM footprints of the three workshop sheds line up with their roofs to ~2 m, so no extra registration is used.

What it writes:
  - `ring`: the zone outline. Every scattered tree inside it is replaced by `trees` (a `tree_zones` entry).
  - `trees`: canopy trees on a jittered 7.5 m lattice wherever the imagery is canopy, crown size from the
    local canopy fraction and shade from the crown colour; coconut palms in the plantation strip to the east.
    No tree stands on a building, shed, greenhouse, track or asphalt.
  - `patch_polys`: bare-earth outlines (yards, clearings), from a strict earth mask, smoothed and simplified.
  - `tint_grid`: canopy / dry fractions on a 16 m grid for the terrain vertex tint (no triangles).
  - `tracks`: dirt tracks traced by hand from the imagery.
  - `sheds`: roofs that have no OSM footprint (traced by hand), drawn by `heroes/west_zone.py`.
  - `greenhouses`: the two rows of polyhouses (OSM way/385666041 and way/385666042 are rough outlines round
    them), drawn by `hero_models/west_zone_hero.py`.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

PIPELINE = Path(__file__).resolve().parents[2]
SAT_PATH = PIPELINE / "refs" / "west_zone_sat.jpg"
OUT_PATH = PIPELINE / "data" / "west_zone_grounds.json"
OSM_PATH = PIPELINE / "data" / "raw_osm.json"
ROADS_PATH = PIPELINE / "data" / "roads_merged.json"

ORIGIN = (10.9027, 76.9006)
EARTH_R = 6371008.8
SPAN = 480.0
X0, Y_TOP = -829.615, 480.181  # Blender coords of the image's top-left corner

# Terrain ends at x = -776, so the zone (and the greenhouses) stop short of it.
RING = [
    (-772.0, 112.0), (-640.0, 108.0), (-560.0, 104.0), (-470.0, 112.0), (-430.0, 118.0), (-385.0, 118.0),
    (-380.0, 160.0), (-380.0, 328.0), (-428.0, 330.0), (-432.0, 385.0), (-772.0, 385.0),
]

# OSM buildings rebuilt by hero_models/west_zone_hero.py (their outlines keep trees off them)
OSM_IDS = [
    "way/380829416", "way/380829417", "way/380829418", "way/380829419",
    "way/385666037", "way/385666038", "way/385666039", "way/385666040", "way/385666041",
    "way/385666042", "way/385666044", "way/385666045", "way/385666046", "way/385666047", "way/385666049",
]

# Overture boxes inside the zone that are real small sheds (restyled by the hero; keep trees off them)
OVERTURE_SHEDS = [
    "overture/35d40670-5ef", "overture/0ab3ec5b-515", "overture/07e73404-7a9", "overture/03dbbc1b-311",
    "overture/99993251-832",
]
OVERTURE_PATH = PIPELINE / "data" / "overture_campus.json"

# Roofs with no OSM footprint: (id, label, cx, cy, half_len, half_wid, rot_deg, kind)
SHEDS = [
    ("big_grey_shed", "Workshop shed", -479.5, 186.6, 26.0, 10.0, 7.0, "grey_shed"),
    ("big_grey_shed_annex", "Shed annex", -503.5, 194.2, 3.6, 3.0, 7.0, "white_block"),
    ("teal_shed", "Long shed", -484.8, 218.8, 7.0, 16.5, -4.0, "teal_shed"),
    ("white_block", "Two-storey block", -508.7, 217.6, 5.5, 10.0, 0.0, "white_block2"),
    ("se_red_house", "Red-roof building", -432.0, 153.5, 7.0, 4.0, -15.0, "red_house"),
    ("se_long_shed", "Shed", -418.0, 152.2, 11.0, 4.5, -50.0, "pale_shed"),
    ("se_small_shed", "Shed", -405.0, 160.5, 6.0, 4.0, -15.0, "grey_shed_low"),
    ("sw_white_shed", "Shed", -646.0, 127.0, 4.5, 6.0, 5.0, "white_block"),
]

# Real roofs of OSM buildings whose outline is offset from the roof in the imagery:
# id -> (cx, cy, half_len, half_wid, rot_deg). The hero builds these roofs instead of the OSM outline.
ROOF_RECTS = {
    "way/380829416": (-603.4, 306.3, 26.5, 4.6, 14.0),   # long workshop shed: roof in the south of the outline
    "way/380829419": (-538.0, 143.4, 23.0, 17.0, 10.0),  # Automotive Research & Testing Centre: green metal hall
    "way/385666047": (-553.2, 211.3, 12.5, 7.0, 5.0),    # red-tiled building on the north edge of its yard
}

# Polyhouses: (row, cx, y_south, y_north); all 6.4 m wide, long axis ~N-S tilted +5 deg
GREENHOUSES = {
    "way/385666041": [(-770.5, 166.0, 193.5), (-759.6, 174.7, 197.0), (-750.1, 177.0, 200.0), (-740.0, 180.0, 201.0)],
    "way/385666042": [(-767.7, 140.0, 163.0), (-757.1, 141.0, 164.5), (-746.3, 142.0, 165.0),
                      (-736.5, 146.0, 171.0), (-726.5, 152.0, 173.4)],
}
GREENHOUSE_HALF_W = 3.2
GREENHOUSE_ROT_DEG = 5.0

TRACKS = {
    "greenhouse_road": [(-726.6, 192.2), (-717.8, 179.6), (-709.0, 164.5), (-704.0, 134.4), (-701.4, 112.0)],
    "diagonal_track": [(-671.3, 205.0), (-656.2, 183.6), (-642.4, 158.5), (-631.0, 133.4), (-621.0, 113.3)],
    "workshop_yard_track": [(-584.6, 242.7), (-579.6, 228.9), (-568.2, 216.3)],
    "automotive_service_road": [(-514.2, 203.8), (-510.4, 178.6), (-505.4, 153.5), (-497.9, 130.9), (-494.1, 112.0)],
    "grey_shed_apron_track": [(-452.6, 186.2), (-437.6, 173.6), (-425.0, 163.6)],
}
TRACK_CLEAR = 3.0

# Coconut plantation strip east of the workshops (palms instead of canopy trees)
PALM_ZONE = Polygon([(-470, 200), (-380, 200), (-380, 328), (-470, 328)])

TREE_STEP = 7.5
SEED = 7319


def lonlat_to_xy(lon: float, lat: float) -> tuple[float, float]:
    x = math.radians(lon - ORIGIN[1]) * EARTH_R * math.cos(math.radians(ORIGIN[0]))
    y = math.radians(lat - ORIGIN[0]) * EARTH_R
    return x, y


def rect(cx: float, cy: float, hx: float, hy: float, rot_deg: float) -> Polygon:
    a = math.radians(rot_deg)
    ca, sa = math.cos(a), math.sin(a)
    return Polygon([(cx + u * ca - v * sa, cy + u * sa + v * ca) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))])


def greenhouse_polys() -> list[Polygon]:
    out = []
    for houses in GREENHOUSES.values():
        for cx, ys, yn in houses:
            out.append(rect(cx, 0.5 * (ys + yn), GREENHOUSE_HALF_W, 0.5 * (yn - ys), GREENHOUSE_ROT_DEG))
    return out


def main() -> None:
    src = Image.open(SAT_PATH).convert("RGB")
    W, H = src.size
    s = W / SPAN
    im = np.asarray(src.filter(ImageFilter.GaussianBlur(1.5))).astype(float)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    lum = (r + g + b) / 3.0
    earth = (r - g > 14) & (lum > 100)
    dry = (r - g > 8) & (lum > 86)
    canopy = (~dry) & (g >= r - 3) & (lum < 92)

    def px(x: float, y: float) -> tuple[int, int]:
        return int((x - X0) * s), int((Y_TOP - y) * s)

    def frac(mask: np.ndarray, x: float, y: float, rad_m: float) -> float:
        c, rr = px(x, y)
        k = max(1, int(rad_m * s))
        win = mask[max(0, rr - k):rr + k + 1, max(0, c - k):c + k + 1]
        return float(win.mean()) if win.size else 0.0

    def colour(x: float, y: float, rad_m: float = 3.0) -> np.ndarray:
        c, rr = px(x, y)
        k = max(1, int(rad_m * s))
        return im[max(0, rr - k):rr + k + 1, max(0, c - k):c + k + 1].reshape(-1, 3).mean(0)

    ring = Polygon(RING)

    osm = json.loads(OSM_PATH.read_text(encoding="utf-8"))
    footprints: list[Polygon] = []
    for ft in osm["features"]:
        if ft["id"] in OSM_IDS and ft["id"] not in GREENHOUSES:
            geom = ft["geometry"]
            coords = geom["coordinates"][0] if geom["type"] == "Polygon" else geom["coordinates"][0][0]
            if ft["id"] in ROOF_RECTS:
                footprints.append(rect(*ROOF_RECTS[ft["id"]]))
            else:
                footprints.append(Polygon([lonlat_to_xy(*c) for c in coords]))
    ov = json.loads(OVERTURE_PATH.read_text(encoding="utf-8"))
    for ft in ov["new_buildings"]:
        if ft["id"] in OVERTURE_SHEDS:
            footprints.append(Polygon([lonlat_to_xy(*c) for c in ft["geometry"]["coordinates"][0]]))
    sheds = [rect(cx, cy, hx, hy, rot) for _, _, cx, cy, hx, hy, rot, _ in SHEDS]
    gh = greenhouse_polys()
    roads = json.loads(ROADS_PATH.read_text(encoding="utf-8"))
    asphalt = unary_union([Polygon(p[0], p[1:]) for p in roads["asphaltPolygons"]]).intersection(ring.buffer(5))
    tracks = unary_union([LineString(pts).buffer(TRACK_CLEAR) for pts in TRACKS.values()])
    blocked = unary_union([p.buffer(3.0) for p in footprints + sheds] + [p.buffer(2.0) for p in gh] + [asphalt.buffer(2.0), tracks])

    # --- trees
    rng = random.Random(SEED)
    trees: list[list[float]] = []
    lums: list[tuple[float, int]] = []
    minx, miny, maxx, maxy = ring.bounds
    y = miny + 2.0
    row = 0
    while y < maxy:
        x = minx + 2.0 + (TREE_STEP * 0.5 if row % 2 else 0.0)
        while x < maxx:
            tx, ty = x + rng.uniform(-2.2, 2.2), y + rng.uniform(-2.2, 2.2)
            pt = Point(tx, ty)
            if ring.contains(pt) and not blocked.contains(pt):
                in_palms = PALM_ZONE.contains(pt)
                fc = frac(canopy, tx, ty, 3.8)
                if in_palms:
                    fg = 1.0 - frac(dry, tx, ty, 3.0)
                    if fg > 0.45 and rng.random() < 0.75:
                        trees.append([round(tx, 1), round(ty, 1), 0, round(rng.uniform(1.15, 1.5), 2), rng.randrange(0, 4)])
                elif fc > 0.5:
                    cr, cg, cb = colour(tx, ty)
                    shade = -1 if cr - cg <= 3 else 7   # 7 = dry-season olive; the rest by brightness rank below
                    lums.append(((cr + cg + cb) / 3.0, len(trees)))
                    scale = 1.25 + 0.6 * (fc - 0.5) / 0.5 + rng.uniform(-0.12, 0.12)
                    ttype = 0 if rng.random() < 0.06 else 1   # a few coconut palms stand in the woods
                    trees.append([round(tx, 1), round(ty, 1), ttype, round(min(1.9, max(1.0, scale)), 2), shade])
            x += TREE_STEP
        y += TREE_STEP * 0.87
        row += 1

    # crown shade by brightness rank in the imagery: darkest fifth deep shade (3/0), then mid (1), lighter (2),
    # brightest fresh green (4); olive crowns keep 7
    ranked = sorted(i for i in lums)
    for k, (_, idx) in enumerate(ranked):
        if trees[idx][4] != -1:
            continue
        q = k / max(1, len(ranked) - 1)
        trees[idx][4] = (3 if k % 2 else 0) if q < 0.2 else 1 if q < 0.55 else 2 if q < 0.88 else 4

    # --- bare earth patches (strict mask on a 2 m grid, opened + simplified)
    cells = []
    step = 2.0
    yy = miny
    while yy < maxy:
        xx = minx
        while xx < maxx:
            if frac(earth, xx + 1.0, yy + 1.0, 1.2) > 0.6:
                cells.append(box(xx, yy, xx + step, yy + step))
            xx += step
        yy += step
    earth_u = unary_union(cells).buffer(-2.0).buffer(3.0).buffer(-1.0)
    earth_u = earth_u.intersection(ring.buffer(-1.0)).difference(
        unary_union([p.buffer(0.6) for p in footprints + sheds + gh] + [asphalt.buffer(0.5)]))
    patch_polys = []
    for poly in getattr(earth_u, "geoms", [earth_u]):
        if poly.is_empty or poly.area < 140.0:
            continue
        poly = poly.simplify(0.9, preserve_topology=True)
        if not poly.is_valid or poly.area < 140.0:
            continue
        rings = [[[round(x, 1), round(y, 1)] for x, y in list(poly.exterior.coords)[:-1]]]
        rings += [[[round(x, 1), round(y, 1)] for x, y in list(h.coords)[:-1]] for h in poly.interiors if Polygon(h).area > 12.0]
        patch_polys.append({"cls": 2, "rings": rings})

    # --- terrain tint grid
    g_step = 16.0
    nx = int(math.ceil((maxx - minx) / g_step)) + 1
    ny = int(math.ceil((maxy - miny) / g_step)) + 1
    can_v, dry_v = [], []
    for j in range(ny):
        for i in range(nx):
            gx, gy = minx + i * g_step, maxy - j * g_step
            can_v.append(round(frac(canopy, gx, gy, 9.0), 3))
            dry_v.append(round(frac(dry, gx, gy, 9.0), 3))

    out = {
        "source": "Esri World Imagery (pipeline/refs/west_zone_sat.jpg), traced by trace_west_zone.py",
        "ring": [[x, y] for x, y in RING],
        "trees": trees,
        "patch_polys": patch_polys,
        "tint_grid": {"x0": minx, "y_top": maxy, "step": g_step, "nx": nx, "ny": ny, "canopy": can_v, "dry": dry_v},
        "tracks": {k: [[x, y] for x, y in v] for k, v in TRACKS.items()},
        "sheds": [
            {"id": i, "label": lb, "cx": cx, "cy": cy, "hx": hx, "hy": hy, "rot_deg": rot, "kind": kind}
            for i, lb, cx, cy, hx, hy, rot, kind in SHEDS
        ],
        "overture_sheds": OVERTURE_SHEDS,
        "roof_rects": {k: list(v) for k, v in ROOF_RECTS.items()},
        "greenhouses": {k: [[cx, ys, yn] for cx, ys, yn in v] for k, v in GREENHOUSES.items()},
        "greenhouse_half_w": GREENHOUSE_HALF_W,
        "greenhouse_rot_deg": GREENHOUSE_ROT_DEG,
    }
    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    n_palm = sum(1 for t in trees if t[2] == 0)
    area = sum(Polygon(p["rings"][0]).area for p in patch_polys)
    print(f"trees={len(trees)} (palms {n_palm}), earth patches={len(patch_polys)} ({area:.0f} m2) -> {OUT_PATH}")


if __name__ == "__main__":
    main()
