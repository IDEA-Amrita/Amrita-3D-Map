"""South side of the main ground, from the owner's photos of 21 Dec 2026 (152901, 153200).

An open steel-roofed pavilion stands on a white store with four rolling shutters. Painted boards close its front and
west end, a wide terracotta stair climbs beside it, a slate wall with two dugouts runs west and a stone-paved slope
runs east. The portrait on the real banner is left out. Runs after `main_ground.py`, which sets the turf level.
"""

from __future__ import annotations

from typing import Any

from hero_models.ab3_hero import wall_lettering
from hero_models.geom_helpers import local_to_world_2d
from hero_models.site_kit import Site, seen

from .main_ground import HERO_PLAYGROUND_ID

ORIGIN, ROT = (316.0, -90.4), 0.13  # u runs east, v north towards the turf; the front stands on the turf's south edge
HALF_U, HALF_V = 9.8, 5.0
DECK_M = 2.4
STAIR_W = 8.0

C = {k: seen(v) for k, v in {
    "white": "#E4E3DE", "deck": "#B9B2A6", "shutter": "#A39A86", "shutter_b": "#8C8471", "post": "#C9CBC6",
    "steel": "#A7A294", "roof": "#A9584A", "roof_b": "#9A4D41", "under": "#5C524D", "yellow": "#E3C64B",
    "blue": "#5FA5CB", "pink": "#DDA6C0", "ink": "#2B2F45", "green": "#B9C552", "teal": "#4DA99B", "red": "#C4523C",
    "runner": "#2C3F8F", "stair": "#BE7850", "stair_b": "#A8633F", "slate": "#5A6168", "slate_b": "#4E545B",
    "stone": "#8F8B82", "stone_b": "#7F7B73", "mesh": "#3A3B3C", "sheet": "#B7BCC0",
}.items()}


def _pavilion(site: Site, z: float) -> None:
    k = site.kit
    deck = z + DECK_M
    k.box((-HALF_U, HALF_U, -HALF_V, HALF_V), z - 1.0, deck, C["white"], C["deck"])
    k.box((-HALF_U - 0.35, HALF_U + 0.35, HALF_V, HALF_V + 0.8), deck - 0.22, deck, C["white"])
    front = ((HALF_U, HALF_V), (-HALF_U, HALF_V))  # reads left to right seen from the turf
    for i in range(4):
        d = 1.3 + i * 4.8
        for s in range(6):
            k.strip(*front, d, d + 2.8, z + 0.1 + s * 0.31, z + 0.1 + (s + 1) * 0.31, C["shutter" if s % 2 else "shutter_b"], proud=0.04)

    # Banner: yellow field, blue and pink waves, the campus quotation
    lo, hi, w = deck + 0.05, deck + 4.8, 2 * HALF_U
    k.box((-HALF_U, HALF_U, HALF_V - 0.15, HALF_V), lo, hi, C["yellow"])

    def wave(points: list[tuple[float, float]], key: str, proud: float) -> None:
        pts = [(HALF_U - d * w, HALF_V + proud, lo + h * (hi - lo)) for d, h in points]
        for i in range(1, len(pts) - 1):
            k.tri([pts[0], pts[i], pts[i + 1]], C[key])
            k.tri([pts[0], pts[i + 1], pts[i]], C[key])

    wave([(0.0, 0.0), (0.27, 0.0), (0.2, 0.22), (0.1, 0.42), (0.0, 0.55)], "pink", 0.02)
    wave([(0.66, 0.0), (1.0, 0.0), (1.0, 1.0), (0.72, 1.0), (0.62, 0.7), (0.6, 0.3)], "blue", 0.02)
    wave([(0.36, 1.0), (0.5, 1.0), (0.44, 0.72), (0.36, 0.8)], "blue", 0.02)
    wave([(0.3, 0.0), (0.46, 0.0), (0.4, 0.16)], "blue", 0.02)
    for key, h in (("ground1", 3.3), ("ground2", 2.2), ("ground3", 1.1)):
        wall_lettering(k, *front, key, w * 0.34, lo + h, 0.86, 10.4, C["ink"], proud=0.06)

    # West end: the runner board, then corrugated sheet
    k.box((-HALF_U, -HALF_U + 0.15, -1.0, HALF_V), lo, hi, C["green"])
    k.box((-HALF_U, -HALF_U + 0.12, -HALF_V, -1.0), lo, hi, C["sheet"])

    def paint(points: list[tuple[float, float]], key: str) -> None:
        pts = [(-HALF_U - 0.05, HALF_V - d * 0.85, lo + h * 1.37) for d, h in points]
        for i in range(1, len(pts) - 1):
            k.tri([pts[0], pts[i], pts[i + 1]], C[key])
            k.tri([pts[0], pts[i + 1], pts[i]], C[key])

    paint([(0.2, 3.3), (2.4, 3.3), (2.0, 2.6), (0.9, 2.9)], "blue")
    paint([(0.3, 2.3), (0.8, 2.5), (1.2, 1.4), (0.5, 1.2)], "teal")
    paint([(3.6, 1.2), (7.0, 0.9), (7.0, 0.1), (4.6, 0.7)], "red")
    for shape in ([(3.2, 2.6), (3.6, 2.7), (3.6, 3.0), (3.2, 3.0)], [(2.6, 1.7), (3.4, 1.5), (3.5, 2.6), (2.9, 2.6)],
                  [(2.9, 1.7), (3.4, 1.6), (4.6, 0.8), (4.3, 0.6)], [(2.6, 1.7), (3.0, 1.6), (2.2, 0.5), (1.9, 0.6)],
                  [(3.4, 2.4), (4.4, 2.0), (4.3, 1.8), (3.4, 2.1)], [(2.9, 2.4), (2.0, 2.1), (2.1, 1.9), (3.0, 2.1)]):
        paint(shape, "runner")

    # Steel posts, trusses and the red roof: a short drop at the front, a long shallow fall to the back
    eave, ridge, back = z + 8.7, z + 10.3, z + 9.6
    v_eave, v_ridge, v_back = HALF_V + 2.0, HALF_V - 0.6, -HALF_V - 1.2
    ru = HALF_U + 0.9
    for u in (-HALF_U + 0.1, HALF_U - 0.1):
        for v in (HALF_V - 0.1, 0.0, -HALF_V + 0.1):
            site.box(u, v, 0.11, 0.11, z, z + 9.4, C["post"])
        chord = [(u, v_ridge + (v_back - v_ridge) * i / 8) for i in range(9)]
        for i, ((_, p), (_, q)) in enumerate(zip(chord, chord[1:])):
            zp, zq = (ridge - 0.1 + (back - ridge) * n / 8 for n in (i, i + 1))
            site.rod((u, p, zp - 0.75 * (1 - i / 9)), (u, q, zq - 0.75 * (1 - (i + 1) / 9)), 0.05, C["steel"])
            site.rod((u, p, zp - 0.75 * (1 - i / 9)), (u, q, zq), 0.035, C["steel"])
    for u in (-HALF_U / 3, HALF_U / 3):
        site.box(u, -HALF_V + 0.1, 0.09, 0.09, deck, back - 0.1, C["post"])
    site.rod((-HALF_U, HALF_V, z + 9.2), (HALF_U, HALF_V, z + 9.2), 0.07, C["steel"])
    ribs = 20
    for i in range(ribs):
        a, b = (-ru + 2 * ru * t / ribs for t in (i, i + 1))
        rgba = C["roof" if i % 2 else "roof_b"]
        k.quad([(b, v_eave, eave), (a, v_eave, eave), (a, v_ridge, ridge), (b, v_ridge, ridge)], rgba)
        k.quad([(b, v_ridge, ridge), (a, v_ridge, ridge), (a, v_back, back), (b, v_back, back)], rgba)
    for (v0, z0), (v1, z1) in (((v_eave, eave), (v_ridge, ridge)), ((v_ridge, ridge), (v_back, back))):
        k.quad([(-ru, v0, z0 - 0.05), (ru, v0, z0 - 0.05), (ru, v1, z1 - 0.05), (-ru, v1, z1 - 0.05)], C["under"])


def _flanks(site: Site, z: float) -> None:
    k = site.kit
    v0 = HALF_V - 0.3
    # Terracotta stair up the west side
    steps, u0, u1 = 13, -HALF_U - STAIR_W, -HALF_U
    crest = max(z + DECK_M, site.ground(-HALF_U - STAIR_W / 2, v0 - 5.2) + 0.1)
    for i in range(steps):
        v = v0 - i * 0.4
        h0, h1 = (z + (crest - z) * n / steps for n in (i, i + 1))
        k.quad([(u1, v, h0 - 0.1), (u0, v, h0 - 0.1), (u0, v, h1), (u1, v, h1)], C["stair_b"])
        k.quad([(u1, v, h1), (u0, v, h1), (u0, v - 0.42, h1), (u1, v - 0.42, h1)], C["stair"])
    # Slate wall with a white cap, and two arched dugouts in front of it
    count = 8
    for i in range(count):
        a, b = (u0 - 34.0 * t / count for t in (i + 1, i))
        top = max(z + 2.6, max(site.ground(u, v0 - 2.6) for u in (a, b)) + 0.45)
        for step, share in enumerate((0.4, 0.7, 1.0)):  # three stone tiers with white copings
            back = v0 - 0.3 - step * 0.8
            k.box((a, b, back - 0.8, back), z - 0.5, z + (top - z) * share, C["slate" if (i + step) % 2 else "slate_b"], C["white"])
    for u in (u0 - 14.0, u0 - 23.0):
        for d0, d1, h0, h1 in ((0.0, 0.0, 0.0, 1.5), (0.0, 0.6, 1.5, 2.1), (0.6, 1.6, 2.1, 2.25)):
            face = [(u - 3.8, v0 + d0, z + h0), (u + 3.8, v0 + d0, z + h0), (u + 3.8, v0 + d1, z + h1), (u - 3.8, v0 + d1, z + h1)]
            k.quad(face, C["mesh"])
            k.quad(face[::-1], C["mesh"])
        for du in (-3.8, -1.9, 0.0, 1.9, 3.8):
            site.rod((u + du, v0 + 1.6, z), (u + du, v0 + 1.6, z + 2.25), 0.04, C["post"])
        site.rod((u - 3.8, v0 + 1.6, z + 2.25), (u + 3.8, v0 + 1.6, z + 2.25), 0.04, C["post"])
    # Stone-paved slope to the east
    count = 16
    for i in range(count):
        a, b = (HALF_U + 45.0 * t / count for t in (i, i + 1))
        lo_v, hi_v = v0, v0 - 3.4
        za, zb = (max(z + 2.3, site.ground(u, hi_v) + 0.12) for u in (a, b))
        k.quad([(b, lo_v, z - 0.05), (a, lo_v, z - 0.05), (a, hi_v, za), (b, hi_v, zb)], C["stone" if i % 2 else "stone_b"])


def build_hero(context: dict[str, Any]) -> None:
    def to_xy(u: float, v: float) -> tuple[float, float]:
        return local_to_world_2d(*ORIGIN, u, v, ROT)

    site = Site(context["terrain"], to_xy)
    z = context["flat_pad_heights"][HERO_PLAYGROUND_ID]
    _pavilion(site, z)
    _flanks(site, z)
    pts = [to_xy(u, v) for u in (-HALF_U - STAIR_W - 0.8, HALF_U + 1.5) for v in (-HALF_V - 1.5, HALF_V + 2.0)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    context["tree_clear_rects"].append((min(xs), min(ys), max(xs), max(ys)))
    print(f"  Sports pavilion: {site.finish('STATIC_Build_GroundPavilion', context['mat_hero_accents'])} faces")
