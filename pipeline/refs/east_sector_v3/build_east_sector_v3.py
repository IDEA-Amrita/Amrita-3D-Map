#!/usr/bin/env python3
"""East residential & lab sector of Amrita Coimbatore - detailed rebuild (v2).

Everything is placed inside the yellow boundary of the Google Earth reference (clipped), 1:1 metres.
Local frame: origin = centre of the Kashyapa complex, +E east, +N north. GLB frame: x=E, y=up, z=-N.

Sources
  * plans (zip)            -> building shapes (Bhrigu, labs, Yagnavalkya, Vyasa)
  * close-up aerial        -> positions/footprints at ~0.25 m/px (calibrated on the Kashyapa GLB: 89.6 x 108.6 m)
  * Google Earth screenshot-> boundary polygon (~1.05 m/px) and everything south of the close-up
  * two ground photos      -> facade language: cream walls, salmon (peach) pilasters/slab bands, sliding-glass bays,
                              balcony railings (modern block) / brick-jali bands + salmon chajjas + grilled windows (classic block)
Run:  python3 build_east_sector_v2.py --kashyapa <glb> --out <dir> [--preview-ground] [--no-kashyapa-recolor]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
from pathlib import Path

import numpy as np
import trimesh
from shapely.affinity import rotate as s_rotate, translate as s_translate
from shapely.geometry import LineString, Point, Polygon, box as sbox
from shapely.ops import unary_union

from east_kit import HEX, M_TO_GLTF, MATS, Part, _outward, building_shell, facade, mat, srgb_to_linear_u8

ORIGIN_LATLON = (10.9027, 76.9006)
EARTH_R = 6378137.0


def P(px, py):          # Google Earth screenshot px -> local E,N  (1.05 m/px, Kashyapa centre at 955,424)
    return ((px - 955.0) * 1.05, -(py - 424.0) * 1.05)


def C(px, py):          # close-up aerial px -> local E,N  (0.25 m/px, Kashyapa centre at 1090,310)
    return ((px - 1090.0) * 0.25, -(py - 310.0) * 0.25)


BOUNDARY_PX = [(845, 339.5), (870, 337), (894.5, 335), (917.5, 337.5), (916, 350), (943, 339.5), (969, 329), (969.5, 265), (972.5, 206),
               (978, 196), (1035, 208), (1085.5, 218), (1099, 221), (1112.5, 224), (1115.5, 228), (1107, 249), (1099.5, 269), (1087.5, 296),
               (1076, 324.5), (1064, 356), (1052, 389), (1052, 421), (1052.5, 453), (1054, 481.5), (1056, 509), (1032, 536), (1008, 564),
               (987, 584), (966, 603), (940, 606.5), (913, 611), (900.5, 605.7), (887, 601), (882, 590), (877, 579), (876, 545.5),
               (875.7, 513), (862.5, 511.7), (849, 509.5), (849, 495), (847.5, 417.5)]
BND = Polygon([P(*p) for p in BOUNDARY_PX]).buffer(0)
LANE_E = -47.5
ANNEX_N = 11.0
ROUTE = [(75.3, 87.5), (62, 84.5), (20, 78.5), (-30, 72.0), (-62, 68.0), (-62, 40.0), (-62, ANNEX_N)]


def face_quad(p, cx, cy, nx, ny, w, z0, z1, m, off=0.04):
    """Vertical quad centred at (cx,cy) on a wall whose OUTWARD normal is (nx,ny) (winding always faces outward)."""
    ux, uy = -ny, nx
    hw = w / 2
    p0 = (cx - ux * hw + nx * off, cy - uy * hw + ny * off)
    p1 = (cx + ux * hw + nx * off, cy + uy * hw + ny * off)
    p.quad([(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)], m, [(0, 0), (1, 0), (1, 1), (0, 1)])


def _segments(poly):
    poly = poly.simplify(0.01)
    pts = list(poly.exterior.coords)
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 3.0:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = _outward(poly, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, uy, -ux)
        yield a, b, L, ux, uy, nx, ny, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def node_for(fid):
    return "BLDG_" + re.sub(r"[^A-Za-z0-9_]+", "_", fid).strip("_")


# ====================================================================== buildings
def build_cycle_shed():
    p = Part(node_for("custom/kashyapa-cycle-shed"), id="custom/kashyapa-cycle-shed", name="Kashyapa Cycle Shed", category="landmark",
             floors=1, height_m=3.7, roofColor=HEX["teal_roof"], tags=["cycle shed", "bicycle parking", "kashyapa"])
    cx, cy = C(871.5, 361)
    w, ln = 6.5, 38.0
    p.footprints.append(sbox(cx - w / 2, cy - ln / 2, cx + w / 2, cy + ln / 2))
    p.gable(cx, cy, w, ln, 2.8, 3.75, "teal_roof", rot=0.0, overhang=0.35)
    for yy in np.arange(cy - ln / 2 + 0.6, cy + ln / 2, 3.5):
        for xx in (cx - w / 2 + .2, cx + w / 2 - .2):
            p.box(xx, yy, 0.22, 0.22, 0.0, 2.85, "post")
    return p


def build_hangar():
    cx, cy = C(746, 347)
    p = Part(node_for("way/380925379"), id="way/380925379", name="Aerospace Hangar", category="academic", floors=2, height_m=11.4,
             roofColor=HEX["red_roof"], tags=["aerospace", "aircraft hangar"])
    w, d = 30.0, 24.0
    p.footprints.append(sbox(cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2))
    p.slab(sbox(cx - w / 2 - .1, cy - d / 2 - .1, cx + w / 2 + .1, cy + d / 2 + .1), 0, 0.7, "plinth")
    p.box(cx, cy, w, d, 0, 7.2, "cream")
    p.hip(cx, cy, d, w, 7.2, 9.0, "roof_tile", rot=90.0, overhang=0.5)                    # hipped terracotta roof
    for zc in (3.6, 7.2):
        p.box(cx, cy, w + 0.14, d + 0.14, zc - 0.11, zc + 0.11, "peach")
    # raised central monitor (clerestory) on the ridge
    mw, md = 16.0, 4.6
    p.box(cx, cy, mw, md, 7.6, 10.3, "cream")
    for ny_ in (1, -1):
        face_quad(p, cx, cy + ny_ * md / 2, 0, ny_, mw - 2.0, 9.25, 10.05, "glass_dark")
    p.gable(cx, cy, md, mw, 10.3, 11.4, "roof_tile", rot=90.0, overhang=0.35)
    # big door + grilled windows on the west (road) face, windows on the north/south faces
    face_quad(p, cx - w / 2, cy, -1, 0, 13.0, 0.7, 6.0, "glass_dark", 0.05)
    for yy in (-9.0, 9.0):
        for z0 in (1.0, 4.4):
            face_quad(p, cx - w / 2, cy + yy, -1, 0, 1.0, z0, z0 + 1.6, "win_grille")
    for ny_ in (1, -1):
        for xx in np.arange(-11, 12, 5.5):
            for z0 in (1.0, 4.4):
                face_quad(p, cx + xx, cy + ny_ * d / 2, 0, ny_, 1.0, z0, z0 + 1.6, "win_grille")
    return p


def build_lab2():
    cx, cy = C(769, 446)
    p = Part(node_for("way/380925380"), id="way/380925380", name="Mechanical & Robotics Lab (Lab 2)", category="academic", floors=3,
             height_m=14.2, roofColor=HEX["roof_light"], tags=["mechanical", "lab 2", "robotics", "mechatronics"])
    hw, hd, H = 17.0, 11.0, 10.8
    building_shell(p, sbox(cx - hw, cy - hd, cx + hw, cy + hd), 3, 3.6, "classic", roof="roof_conc")
    for sx in (-1, 1):                                                                 # 4 projecting corner stair/service towers
        for sy in (-1, 1):
            tx, ty = cx + sx * (hw - 1.5), cy + sy * (hd - 1.5)
            p.box(tx, ty, 5.0, 5.0, 0.0, H + 3.4, "cream")
            p.box(tx, ty, 5.4, 5.4, H + 3.4, H + 3.7, "peach")
            p.footprints.append(sbox(tx - 2.5, ty - 2.5, tx + 2.5, ty + 2.5))
            for nx_, ny_ in ((sx, 0), (0, sy)):
                for z0 in (1.2, 4.8, 8.4):
                    face_quad(p, tx + nx_ * 2.5, ty + ny_ * 2.5, nx_, ny_, 0.9, z0, z0 + 1.7, "win_grille", 0.05)
    for k in range(2):                                                                 # central plant boxes (H/I roof silhouette)
        p.box(cx - 5 + k * 10, cy, 4.5, 3.2, H + 0.25, H + 1.8, "cream")
    return p


def build_south_lab():
    cx, cy = C(780, 572)
    p = Part(node_for("custom/aerospace-labs-south"), id="custom/aerospace-labs-south", name="Aerospace & Mechanical Labs (South Block)",
             category="academic", floors=3, height_m=11.6, roofColor=HEX["red_roof"], tags=["aerospace", "mechanical", "aero labs"])
    hw, hd = 17.0, 12.5
    poly = sbox(cx - hw, cy - hd, cx + hw, cy + hd)
    p.footprints.append(poly)
    p.slab(poly.buffer(0.12), 0, 0.7, "plinth")
    p.slab(poly, 0, 9.0, "cream")
    facade(p, poly, 3, 3.0, "classic")
    for sx in (-1, 1):                                                                  # multi-hipped terracotta roof
        p.hip(cx + sx * hw / 2, cy, hw, 2 * hd, 9.0, 11.6, "roof_tile", rot=0.0, overhang=0.3)
    ann = sbox(cx - 6, cy + hd, cx + 6, cy + hd + 8)                                    # flat-roofed northern stair / annex
    building_shell(p, ann, 3, 3.0, "classic", roof="roof_conc")
    return p


def build_yagna():
    cx, cy = P(905, 541)
    h = Part(node_for("way/380925366"), id="way/380925366", name="Yagnavalkya Bhavanam", category="hostel", floors=3, height_m=10.8,
             roofColor=HEX["roof_concrete"], tags=["yagnavalkya", "hostel", "boys hostel"])
    half = 27.0
    outer = sbox(cx - half, cy - half, cx + half, cy + half)
    court = sbox(cx - 11, cy - 11, cx + 11, cy + 11)                                    # 22 x 22 m inner courtyard
    service = sbox(cx + half - 11.6, cy - half - 13, cx + half, cy - half + 1)
    poly = unary_union([outer, service]).difference(court)
    building_shell(h, poly, 3, 3.6, "classic", skip=lambda x, y: x < cx - half + 1 and abs(y - cy) < 8.5)
    # west entrance portico + signboard
    px = cx - half
    h.footprints.append(sbox(px - 6, cy - 7, px, cy + 7))
    for yy in (-5.5, 5.5):
        for xx in (px - 5.4,):
            h.box(xx, cy + yy, 0.55, 0.55, 0.0, 3.6, "peach")
    h.slab(sbox(px - 6.0, cy - 7.0, px, cy + 7.0), 3.6, 3.95, "cream"); h.slab(sbox(px - 6.15, cy - 7.15, px, cy + 7.15).difference(sbox(px - 6.0, cy - 7.0, px, cy + 7.0)), 3.6, 3.95, "peach")
    h.slab(sbox(px - 6.0, cy - 7.0, px, cy + 7.0), 0.0, 0.25, "kerb")
    face_quad(h, px, cy, -1, 0, 4.2, 0.3, 3.2, "glass_dark", 0.05)
    h.box(px - 0.2, cy, 0.4, 9.0, 4.3, 5.6, "sign_blue")
    face_quad(h, px - 0.4, cy, -1, 0, 9.0, 4.3, 5.6, "sign_yagna", 0.03)
    for x0, y0, x1, y1 in [(cx - half + 1, cy + 12, cx - 3, cy + half - 1), (cx - half + 1, cy - 8, cx - 12, cy + 12)]:
        _solar(h, x0, y0, x1, y1, 10.8 + 0.3)
    h.box(cx + 8.5, cy - 20.0, 3.4, 3.8, 10.8 + 0.25, 10.8 + 3.0, "cream"); h.box(cx + 8.5, cy - 20.0, 3.9, 4.3, 10.8 + 3.0, 10.8 + 3.25, "peach")
    for tx, ty in [(cx - 6, cy + 20.5), (cx + 4, cy + 20.5)]:
        h.cyl(tx, ty, 1.1, 10.8 + 0.25, 10.8 + 2.1, "cream", 10)
    mx, my = P(861, 555)
    mess = Part(node_for("way/380925373"), id="way/380925373", name="KB Mess", subtitle="Yagnavalkya Bhavanam dining hall", category="food", floors=1,
                height_m=8.0, roofColor=HEX["mess_roof"], tags=["kb mess", "mess", "yagnavalkya mess"])
    mw, ml = 20.0, 42.0
    mess.footprints.append(sbox(mx - mw / 2, my - ml / 2, mx + mw / 2, my + ml / 2))
    mess.slab(sbox(mx - mw / 2 - .1, my - ml / 2 - .1, mx + mw / 2 + .1, my + ml / 2 + .1), 0, 0.7, "plinth")
    mess.box(mx, my, mw, ml, 0, 5.2, "cream")
    mess.box(mx, my, mw + 0.14, ml + 0.14, 5.2 - 0.3, 5.2 - 0.05, "peach")
    mess.gable(mx, my, mw, ml, 5.2, 8.2, "roof_tile", rot=0.0, overhang=0.6)
    for yy in np.arange(my - ml / 2 + 3.0, my + ml / 2 - 2.0, 5.0):
        for sgn in (1, -1):
            xx = mx + sgn * (mw / 2 + 0.04)
            n = 1 if sgn > 0 else -1
            face_quad(mess, mx + sgn * mw / 2, yy, sgn, 0, 2.2, 1.3, 3.9, "win_grille")
            mess.box(xx + n * 0.3, yy, 0.6, 2.8, 3.9, 3.98, "chajja")
    mess.box(mx + mw / 2 + 2.0, my, 4.0, 10.0, 0, 3.4, "cream"); mess.box(mx + mw / 2 + 2.0, my, 4.8, 10.8, 3.4, 3.7, "peach")
    ax, ay = P(850, 525)
    ann = Part(node_for("custom/yagnavalkya-mess-annex"), id="custom/yagnavalkya-mess-annex", name="Yagnavalkya Mess Annex", category="food",
               floors=3, height_m=10.8, roofColor=HEX["annex_roof"], tags=["mess annex", "yagnavalkya mess"])
    building_shell(ann, sbox(ax - 15, ay - 10.5, ax + 15, ay + 10.5), 3, 3.6, "classic", roof="roof_conc")
    return h, mess, ann


def _solar(part, x0, y0, x1, y1, z, rot=0.0, origin=None):
    pw, pl, gap = 2.0, 1.1, 0.35
    y = y0 + 0.6
    while y + pl < y1 - 0.4:
        x = x0 + 0.6
        while x + pw < x1 - 0.4:
            poly = sbox(x, y, x + pw, y + pl)
            if rot:
                poly = s_rotate(poly, rot, origin=origin)
            c = list(poly.exterior.coords)[:4]
            c = c if Polygon(c).exterior.is_ccw else c[::-1]
            part.quad([(a, b, z) for a, b in c], "solar")
            x += pw + gap
        y += pl + gap


def build_vyasa():
    cx, cy, ang = 35.0, -117.0, 45.0
    p = Part(node_for("way/380925375"), id="way/380925375", name="Vyasa Maharishi Bhavanam", category="hostel", floors=3, height_m=10.8,
             roofColor=HEX["roof_concrete"], tags=["vyasa", "sri vyasa maharishi bhavanam", "hostel"])
    L, W = 86.0, 38.0
    outer = sbox(-L / 2, -W / 2, L / 2, W / 2)
    court = sbox(-L / 2 + 11, -W / 2 + 13, L / 2 - 11, W / 2 - 13)
    poly = s_translate(s_rotate(outer.difference(court), ang, origin=(0, 0)), cx, cy)
    building_shell(p, poly, 3, 3.6, "classic")
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    loc = lambda u, v: (cx + u * ca - v * sa, cy + u * sa + v * ca)
    for (u0, u1, v0, v1) in [(26.0, 38.0, 9.0, 17.0)]:                                 # solar only on ~12 x 8 m at the N end of the NW wing
        v = v0 + 0.5
        while v + 1.1 < v1 - 0.3:
            u = u0 + 0.5
            while u + 2.0 < u1 - 0.3:
                q = [loc(u, v), loc(u + 2.0, v), loc(u + 2.0, v + 1.1), loc(u, v + 1.1)]
                p.quad([(a, b, 11.1) for a, b in q], "solar")
                u += 2.35
            v += 1.45
    for u in (-L / 2 + 5, L / 2 - 5):
        x, y = loc(u, 0)
        p.slab(s_rotate(sbox(x - 2.2, y - 3, x + 2.2, y + 3), ang, origin=(x, y)), 10.8 + 0.25, 10.8 + 3.0, "cream")
        p.slab(s_rotate(sbox(x - 2.5, y - 3.3, x + 2.5, y + 3.3), ang, origin=(x, y)), 10.8 + 3.0, 10.8 + 3.25, "peach")
    return p


def build_bhrigu():
    S = 0.12
    PCX, PCY = 692.0, 452.0
    ox, oy = P(1021, 275)

    def T(x, y):
        return (ox + (y - PCY) * S, oy + (x - PCX) * S)     # plan -> local after 90 deg CCW

    def R(x0, y0, x1, y1):
        return Polygon([T(x0, y0), T(x1, y0), T(x1, y1), T(x0, y1)])

    fh = 3.6
    b = Part(node_for("custom/bhrigu-bhavanam"), id="custom/bhrigu-bhavanam", name="Bhrigu Bhavanam", subtitle="Four-court boys hostel (AC)", category="hostel",
             floors=4, height_m=14.4, roofColor=HEX["roof_concrete"], tags=["bhrigu", "bhrigu bhavanam", "hostel", "boys hostel"])
    wings = unary_union([R(390, 130, 995, 180), R(390, 180, 455, 745), R(935, 180, 995, 745), R(390, 665, 995, 775), R(688, 180, 706, 395),
                         R(688, 440, 706, 665), R(455, 395, 935, 440)])
    building_shell(b, wings, 4, fh, "modern", parapet=1.4)
    H = 4 * fh
    low = unary_union([R(540, 245, 684, 345), R(710, 245, 840, 345)])
    building_shell(b, low, 2, fh, "modern")
    outer_poly = max(wings.geoms, key=lambda g: g.area) if hasattr(wings, "geoms") else wings
    for a, bb, L, ux, uy, nx, ny, ang in _segments(outer_poly):                          # sawtooth room pods (9 per side) + parapet grilles
        if L >= 25:
            n, proj = 9, 1.0
            pw = L / n * 0.62
            for i in range(n):
                t = (i + 0.5) / n * L
                px, py = a[0] + ux * t, a[1] + uy * t
                b.box(px + nx * proj / 2, py + ny * proj / 2, pw, proj, 0.0, H, "cream", ang)
                b.box(px + nx * proj / 2, py + ny * proj / 2, pw + 0.3, proj + 0.2, H - 0.3, H + 0.1, "peach", ang)
                for f in range(4):
                    face_quad(b, px + nx * proj, py + ny * proj, nx, ny, pw - 0.9, f * fh + 0.6, f * fh + fh - 0.55, "win_slide", 0.04)
        nb = max(1, round(L / 3.0))
        for i in range(nb):
            t = (i + 0.5) / nb * L
            face_quad(b, a[0] + ux * t, a[1] + uy * t, nx, ny, L / nb, H + 0.55, H + 1.35, "parapet_grille", 0.03)
    for r in [(385, 120, 495, 165), (455, 365, 500, 400), (905, 375, 950, 430)]:       # 3 stair penthouses (SW, S-centre, N-centre)
        t = R(*r)
        b.slab(t, H, H + 3.4, "cream"); b.slab(t.buffer(0.15), H + 3.4, H + 3.7, "peach")
    for (x, y) in [(430, 300), (430, 640), (560, 155), (820, 155)]:                     # 4 skylight / vent curbs on the S and W decks
        cx_, cy_ = T(x, y)
        b.box(cx_, cy_, 2.4, 2.4, H + 0.25, H + 0.9, "cream"); b.box(cx_, cy_, 2.7, 2.7, H + 0.9, H + 1.0, "peach")
    for tx, ty in [(620, 700), (800, 700), (500, 220)]:
        x, y = T(tx, ty); b.cyl(x, y, 1.2, H + 0.25, H + 2.2, "cream", 10)
    st = Part("STATIC_bhrigu_site", id="static/bhrigu-site", name="Bhrigu site works")
    can = R(250, 470, 392, 535)
    for corner in [(262, 482), (262, 523), (360, 482), (360, 523)]:
        x, y = T(*corner); st.box(x, y, 0.5, 0.5, 0, 4.2, "cream")
    st.slab(can, 4.2, 4.7, "cream"); st.slab(can.buffer(0.15), 4.7, 4.9, "peach")
    for lawn in (R(160, 330, 378, 462), R(160, 545, 378, 680)):                           # raised front lawns with granite-rubble kerbs
        st.slab(lawn, 0.0, 0.28, "lawn"); st.slab(lawn.buffer(0.4, join_style=2).difference(lawn), 0.0, 0.38, "wall_stone")
        st.footprints.append(lawn.buffer(0.4))
    sx0, sy0, sx1, sy1 = 290, 770, 570, 835
    scx, scy = T((sx0 + sx1) / 2, (sy0 + sy1) / 2)
    st.footprints.append(R(sx0, sy0, sx1, sy1))
    st.box(scx, scy, (sy1 - sy0) * S, (sx1 - sx0) * S, 0, 3.4, "cream")
    st.gable(scx, scy, (sy1 - sy0) * S, (sx1 - sx0) * S, 3.4, 5.2, "roof_tile", rot=0.0, overhang=0.4)
    wall_outer = R(150, 40, 1110, 850)
    gx, gy = T(150, 502)
    gate = Point(gx, gy).buffer(4.0)
    wall = wall_outer.exterior.buffer(0.2, cap_style=2).difference(gate)
    st.slab(wall, 0, 2.4, "wall_stone"); st.slab(wall.buffer(0.1), 2.4, 2.6, "kerb")
    hx, hy = gx + 9.0, gy - 5.5                                                          # security gatehouse outside the gate
    st.footprints.append(sbox(hx - 2.2, hy - 2.2, hx + 2.2, hy + 2.2))
    st.box(hx, hy, 3.4, 3.4, 0, 2.8, "cream")
    st.gable(hx, hy, 3.4, 4.4, 2.8, 3.9, "roof_tile", rot=90.0, overhang=0.35)
    face_quad(st, hx - 1.7, hy, -1, 0, 1.2, 0.9, 2.2, "win_grille"); face_quad(st, hx, hy + 1.7, 0, 1, 1.2, 0.9, 2.2, "win_grille")
    return b, st, R, wall_outer


# ====================================================================== site works
def build_frame_block():
    raise RuntimeError('removed: out of scope')


def build_pond():
    """Chamfered rectangular concrete-lined basin, 32 x 15 m water, 3.5 m sloped light-grey embankment, olive-green water."""
    p = Part("STATIC_retention_pond", id="static/retention-pond", name="Retention Pond")
    cx, cy = C(1312, 572)
    L, W, ch, rim, depth = 32.0, 15.0, 3.0, 3.5, 0.4
    water = s_translate(Polygon([(-L / 2 + ch, -W / 2), (L / 2 - ch, -W / 2), (L / 2, -W / 2 + ch), (L / 2, W / 2 - ch), (L / 2 - ch, W / 2),
                                 (-L / 2 + ch, W / 2), (-L / 2, W / 2 - ch), (-L / 2, -W / 2 + ch)]), cx, cy)
    outer = water.buffer(rim, join_style=2)
    inn = np.array(water.exterior.coords)[:-1]
    out = np.array(outer.exterior.coords)[:-1]
    assert len(inn) == len(out)
    out = np.array([out[int(np.argmin(((out - v) ** 2).sum(1)))] for v in inn])
    for i in range(len(inn)):
        j = (i + 1) % len(inn)
        V = np.array([[*out[i], 0.05], [*out[j], 0.05], [*inn[j], -depth], [*inn[i], -depth]])
        F = np.array([[0, 1, 2], [0, 2, 3]])
        if np.cross(V[1] - V[0], V[2] - V[0])[2] < 0:
            F = F[:, ::-1]
        p.add(trimesh.Trimesh(V, F, process=False), "concrete_raw")
    p.flat(water, -depth, "water")
    cop = outer.buffer(0.3, join_style=2)
    p.slab(cop.difference(outer), 0.05, 0.32, "kerb")
    p.footprints.append(cop)
    return p, cop


def build_roads():
    """Ground layers by priority (non-overlapping, so no coplanar z-fighting). Returns (prio, name, poly, material)."""
    layers = []
    def line(pts, w, cap=2):
        return LineString(pts).buffer(w / 2, cap_style=cap, join_style=1)
    ring = line([(-106, 110), (-106, -110), (-104, -170)], 6.0)
    lane = line([(LANE_E, 58), (LANE_E, -56)], 8.5)
    plaza = sbox(LANE_E - 4.25, -32.0, LANE_E + 4.25, -3.0)                               # Kashyapa entrance forecourt (striped pavers)
    south = line([(LANE_E, -56), (LANE_E, -82), (-20, -84), (25, -81), (58, -88)], 5.0)
    yloop = line([(LANE_E, -82), (-32, -90), (-18, -97), (-18, -168), (-60, -169), (-104, -168)], 5.0)
    annex = line([(-106, ANNEX_N), (LANE_E, ANNEX_N)], 7.0)                              # Y.B. Annex Rd (E-W, north of the Aerospace Hangar)
    route = line(ROUTE, 6.0)                                                             # Bhrigu SW gate -> WSW -> south corridor -> Y.B. Annex Rd
    asph = unary_union([ring, annex, route, south, yloop])
    layers += [(97, "lane", plaza, "paver_striped"), (95, "lane", lane, "asphalt"), (90, "asphalt", asph, "asphalt"),
               (70, "shoulder", asph.union(lane).buffer(1.3).difference(asph.union(lane)), "soil_path")]
    soil = [line([(82, 78), (60, 40), (50, 2.5), (46, -27.5), (41, -55)], 3.5)]
    layers += [(60, "soilpath", unary_union(soil), "soil_path")]
    return layers


# ====================================================================== trees + props
def scatter(region, n, rnd, min_d=4.0, exclude=None, tries=4000):
    pts = []
    minx, miny, maxx, maxy = region.bounds
    while len(pts) < n and tries > 0:
        tries -= 1
        x, y = rnd.uniform(minx, maxx), rnd.uniform(miny, maxy)
        pt = Point(x, y)
        if not region.contains(pt) or (exclude is not None and exclude.contains(pt)):
            continue
        if any((x - a) ** 2 + (y - b) ** 2 < min_d ** 2 for a, b in pts):
            continue
        pts.append((x, y))
    return pts


def make_tree_plan(blockers, courts, bwall, seed=21):
    rnd = random.Random(seed)
    block = unary_union(blockers)
    inside = BND.buffer(-1.5)
    out = []                                                                           # (x, y, kind, scale)  kind 0 palm, 1/3/4 broadleaf, 2 gulmohar

    def broad():
        return rnd.choice([1, 1, 1, 3, 3, 4])

    def put(pts, kind=None, smin=0.9, smax=1.1, force=False):
        for x, y in pts:
            pt = Point(x, y)
            if not inside.contains(pt) or (not force and block.contains(pt)):
                continue
            out.append((x, y, broad() if kind is None else kind, rnd.uniform(smin, smax)))
    # coconut-palm grove south of Kashyapa: 4 staggered rows from the lane to the pond (~44 palms, 9-11 m)
    for ri, ny in enumerate((-62.5, -67.5, -72.5, -77.0)):
        x = -44.0 + (3.4 if ri % 2 else 0.0)
        while x < 32.0:
            put([(x + rnd.uniform(-.6, .6), ny + rnd.uniform(-.6, .6))], 0, 1.0, 1.15)
            x += 6.8
    put(scatter(sbox(*C(1250, 180), *C(1340, 90)), 9, rnd, 4.5, block), 0, 1.0, 1.15)
    # Play Ground Rd (ring road) avenue, both sides, plus a second row on the west
    for n in np.arange(-125, 108, 5.6):
        put([(-106 + 6.3 + rnd.uniform(-.8, .8), n + rnd.uniform(-1, 1))])
        put([(-106 - 6.3 + rnd.uniform(-.8, .8), n + rnd.uniform(-1, 1))])
        put([(-106 - 10.5 + rnd.uniform(-1, 1), n + 2.5 + rnd.uniform(-1, 1))])
    # Y.B. Annex Rd + the Bhrigu route corridor
    for x in np.arange(-100, -52, 7.0):
        put([(x + rnd.uniform(-1, 1), ANNEX_N + 6.5 + rnd.uniform(-.5, .5))])
    rl = LineString(ROUTE)
    for d in np.arange(4, rl.length, 8.5):
        pt = rl.interpolate(d); pt2 = rl.interpolate(min(d + 1.0, rl.length))
        dx, dy = pt2.x - pt.x, pt2.y - pt.y; l = math.hypot(dx, dy) or 1
        for sgn in (1, -1):
            put([(pt.x - dy / l * 6.8 * sgn + rnd.uniform(-.8, .8), pt.y + dx / l * 6.8 * sgn + rnd.uniform(-.8, .8))])
    # pockets east of the labs (between labs and cycle shed / lane) and around them
    put(scatter(sbox(-64, -86, -50, -30), 12, rnd, 3.0, block))
    put(scatter(sbox(-104, -100, -52, -80), 12, rnd, 3.4, block))
    put(scatter(sbox(-70, 14, -52, 60), 8, rnd, 4.0, block))
    # central woodland belt between the palm grove and Yagnavalkya / Vyasa, plus the Yagnavalkya - Vyasa road
    put(scatter(sbox(-24, -112, 72, -80), 62, rnd, 2.8, block))
    put(scatter(sbox(-24, -170, 4, -100), 30, rnd, 3.0, block))
    put(scatter(sbox(-70, -175, -10, -150), 14, rnd, 3.6, block))
    put(scatter(sbox(20, -175, 85, -135), 16, rnd, 3.8, block))
    put(scatter(sbox(30, -100, 88, -60), 12, rnd, 4.0, block))
    put(scatter(sbox(-24, -140, -6, -104), 9, rnd, 4.2, block), 2, 1.0, 1.15)          # red-flowering gulmohar east of Yagnavalkya
    put(scatter(sbox(-4, -126, 10, -100), 4, rnd, 4.2, block), 2, 1.0, 1.15)
    # courtyards
    put(scatter(courts["yagna"].buffer(-1.8), 9, rnd, 3.4), None, 0.75, 0.95, True)
    put(scatter(courts["vyasa"].buffer(-1.5), 5, rnd, 5.0), None, 0.5, 0.7, True)
    # Bhrigu: continuous north screen, west road, south and east edges
    x0, y0, x1, y1 = bwall.bounds
    for x in np.arange(x0 - 2, x1 + 3, 4.2):
        put([(x + rnd.uniform(-.7, .7), y1 + 4.0 + rnd.uniform(-.8, .8))])
    for x in np.arange(x0 + 1, x1 + 3, 6.0):
        put([(x + rnd.uniform(-1, 1), y1 + 8.8 + rnd.uniform(-1, 1))])
    for y in np.arange(y0 + 2, y1 + 2, 5.4):
        put([(x0 - 4.5 + rnd.uniform(-.8, .8), y + rnd.uniform(-1, 1))])
    gxm = (x0 + x1) / 2
    for x in np.arange(x0, x1, 5.5):
        if abs(x - 75.3) > 9:
            put([(x + rnd.uniform(-1, 1), y0 - 3.8 + rnd.uniform(-.6, .6))])
    for y in np.arange(y0 + 5, y1, 6.5):
        put([(x1 + 4.2 + rnd.uniform(-.8, .8), y + rnd.uniform(-1, 1))])
    return out


def tree_meshes(plan):
    """Low-poly palms (trunk + 9 fronds) and varied broadleaf canopies (trunk + 2 irregular blobs). Merged per material, Z-up."""
    acc = {}
    rnd = random.Random(5)
    nrs = np.random.RandomState(9)
    ico1 = trimesh.creation.icosphere(subdivisions=1)
    KM = {1: ("leaf_a", "leaf_b"), 3: ("leaf_c", "leaf_a"), 4: ("leaf_d", "leaf_b"), 2: ("leaf_a", "leaf_red")}

    def addmesh(name, V, F):
        vs, fs = acc.setdefault(name, ([], []))
        fs.append(np.asarray(F) + sum(len(v) for v in vs)); vs.append(np.asarray(V))

    for (x, y, kind, s) in plan:
        if kind == 0:
            h = rnd.uniform(8.6, 10.2) * s
            tr = trimesh.creation.cylinder(radius=0.2 * s, height=h, sections=6)
            tr.apply_translation([x, y, h / 2]); addmesh("bark", tr.vertices, tr.faces)
            for k in range(9):
                a = k / 9 * math.tau + rnd.uniform(-.2, .2)
                ca, sa = math.cos(a), math.sin(a)
                L = 3.8 * s
                base = np.array([x, y, h])
                tip = base + np.array([ca * L, sa * L, -1.9 * s])
                mid = base + np.array([ca * L * .5, sa * L * .5, 0.5 * s])
                perp = np.array([-sa, ca, 0]) * 0.55 * s
                addmesh("palm_leaf", np.array([base, mid + perp, tip, mid - perp]), [[0, 1, 2], [0, 2, 3], [0, 2, 1], [0, 3, 2]])
        else:
            h = rnd.uniform(2.2, 3.2) * s
            tr = trimesh.creation.cylinder(radius=0.22 * s, height=h, sections=6)
            tr.apply_translation([x, y, h / 2]); addmesh("bark", tr.vertices, tr.faces)
            r = rnd.uniform(2.5, 4.5) * s
            ma, mb = KM[kind]
            for (dx, dy, dz, rr, name) in [(0, 0, h + r * 0.75, r, ma), (rnd.uniform(-1.4, 1.4), rnd.uniform(-1.4, 1.4), h + r * 1.15, r * 0.72, mb)]:
                sp = ico1.copy()
                sp.vertices = sp.vertices * (1 + nrs.uniform(-0.13, 0.13, (len(sp.vertices), 1)))
                sp.vertices = sp.vertices * [rr, rr, rr * 0.85] + [x + dx, y + dy, dz]
                addmesh(name, sp.vertices, sp.faces)
    return {n: (np.vstack(vs), np.vstack(fs)) for n, (vs, fs) in acc.items()}


def build_props(lamp_pts, bike_rows):
    p = Part("STATIC_east_sector_props", id="static/props", name="Lamps, bikes and site furniture")
    for x, y in lamp_pts:
        p.cyl(x, y, 0.07, 0.0, 5.2, "lamp", 6)
        p.box(x + 0.5, y, 1.2, 0.12, 5.1, 5.2, "lamp"); p.box(x + 1.0, y, 0.5, 0.3, 4.98, 5.1, "lamp")
    for (cx, cy, n, ang) in bike_rows:                                                  # bikes parked under the cycle shed / by entrances
        for i in range(n):
            bx, by = cx + math.cos(math.radians(ang)) * i * 0.55, cy + math.sin(math.radians(ang)) * i * 0.55
            p.box(bx, by, 1.7, 0.04, 0.55, 0.62, "bike", ang + 90)
            for d in (-0.6, 0.6):
                wx, wy = bx + math.cos(math.radians(ang + 90)) * d, by + math.sin(math.radians(ang + 90)) * d
                p.cyl(wx, wy, 0.33, 0.0, 0.06, "bike", 8)
    return p


# ====================================================================== assembly
def recolor_kashyapa(scene):
    """Geometry is NOT touched. Only material colours are remapped to the photographed Kashyapa palette."""
    remap = {
        "Wall_Cream_Stucco": ("#F1EDD8", .9, 0), "Trim_Terracotta_Salmon": ("#E6A383", .85, 0), "Plinth_RedOxide": ("#C98466", .9, 0),
        "Interior_Recess_Shadow": ("#5A524C", .95, 0), "Window_DarkFrame": ("#6F8296", .2, .3), "Roof_Concrete_Slab": ("#D8D5CC", .9, 0),
        "Cloister_Brown_Fascia": ("#D8987A", .85, 0), "Accent_SlateBlue_Paint": ("#5B86C0", .7, 0), "Jaali_BrickRed": ("#B5604A", .9, 0),
        "Glass_Entrance_ClearBlue": ("#7F9DBD", .12, .2), "Glass_Room_Screened": ("#3C4752", .3, .1), "Glass_Corridor_SkyBlue": ("#7F9DBD", .12, .2),
        "Window_WhiteFrame": ("#E7E9E7", .35, .3), "Stone_Pillar_Dark": ("#6B6258", .9, 0), "Concrete_Curb_Grey": ("#A39E94", .9, 0),
        "Mat_Courtyard_Red": ("#B8756B", .9, 0), "Tree_Foliage_Green": ("#4E7A3A", .9, 0), "Tree_Trunk_Bark": ("#6B4E37", .9, 0),
        "Light_Corridor_CyanLED": ("#6FD3E6", .4, 0), "Signboard_Kashyapa_Blue": ("#2F5DA8", .4, 0), "NoticeBoard_GreenWhite": ("#4C8C4A", .5, 0)}
    seen = set()
    for g in scene.geometry.values():
        m = g.visual.material
        if id(m) in seen:
            continue
        seen.add(id(m))
        if m.name in remap:
            hexc, r, mt = remap[m.name]
            m.baseColorFactor = srgb_to_linear_u8(hexc); m.roughnessFactor = r; m.metallicFactor = mt; m.alphaMode = "OPAQUE"


def add_scene_group(sc, src, parent, matrix):
    sc.graph.update(frame_to=parent, frame_from=sc.graph.base_frame, matrix=matrix)
    for node in src.graph.nodes_geometry:
        T, gname = src.graph[node]
        sc.add_geometry(src.geometry[gname], node_name=node, geom_name=gname, parent_node_name=parent, transform=T)


def add_part(sc, part):
    sc.graph.update(frame_to=part.node_name, frame_from=sc.graph.base_frame, matrix=np.eye(4))
    for m, mesh in part.meshes_gltf().items():
        cn = "mesh_" + part.node_name.split("_", 1)[-1] + "_" + m
        sc.add_geometry(mesh, node_name=cn, geom_name=cn, parent_node_name=part.node_name)


def ground_part(layers, hole=None):
    g = Part("STATIC_east_sector_ground", id="static/ground", name="Ground, roads and paving")
    layers = sorted(layers, key=lambda t: -t[0])
    covered = None
    for prio, name, poly, m in layers:
        poly = poly.intersection(BND.buffer(1.0))
        if hole is not None:
            poly = poly.difference(hole)
        if covered is not None:
            poly = poly.difference(covered)
        if poly.is_empty:
            continue
        g.slab(poly, 0.0, 0.05, m)
        covered = poly if covered is None else unary_union([covered, poly])
    return g, covered


def local_to_latlon(e, n, off):
    wx, wz = e + off[0], -(n + off[1])
    lat0, lon0 = ORIGIN_LATLON
    lat = lat0 - math.degrees(wz / EARTH_R)
    lon = lon0 + math.degrees(wx / (EARTH_R * math.cos(math.radians(lat0))))
    return [round(lat, 7), round(lon, 7)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kashyapa", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview-ground", action="store_true")
    ap.add_argument("--no-kashyapa-recolor", action="store_true")
    ap.add_argument("--no-tree-meshes", action="store_true", help="skip TREES_* meshes (use east_sector_trees.json instances instead)")
    a = ap.parse_args()
    out = Path(a.out); (out / "parts").mkdir(parents=True, exist_ok=True)

    bhrigu, bsite, R, bwall = build_bhrigu()
    yag, mess, annex = build_yagna()
    parts = [bhrigu, build_cycle_shed(), build_hangar(), build_lab2(), build_south_lab(), yag, mess, annex, build_vyasa()]
    pond, pond_outer = build_pond()
    statics = [bsite, pond]

    # ---- ground layers (non-overlapping)
    foot = unary_union([f for pt in parts + statics for f in pt.footprints] + [sbox(-45, -54.5, 45, 54.5)])
    layers = build_roads()
    ycx, ycy = P(905, 541)
    layers.append((52, "yagna_plaza", sbox(ycx - 11, ycy + 27, ycx + 11, ycy + 39), "roof_conc"))
    layers.append((52, "yagna_service", sbox(-93, -146, -78, -100), "paver"))
    layers.append((52, "yagna_west", sbox(ycx - 27 - 7.5, ycy - 8.5, ycx - 27, ycy + 8.5), "paver"))
    layers.append((20, "scrub", sbox(-45, 58, 125, 232).union(sbox(-100, 14, -64, 70)), "scrub"))
    for pt in parts:                                                                     # paved aprons 3 m around buildings
        for f in pt.footprints:
            if pt.meta.get("category") in ("hostel", "academic", "food"):
                layers.append((50, "apron", f.buffer(3.2).difference(f), "paver"))
    layers.append((48, "kashyapa_apron", sbox(-45, -54.5, 45, 54.5).buffer(3.5).difference(sbox(-45, -54.5, 45, 54.5)), "paver"))
    bw_in = bwall.buffer(-0.4)
    layers.append((47, "bhrigu_apron", bw_in.difference(unary_union(bhrigu.footprints)), "soil_path"))
    y_court = [f for f in yag.footprints if f.interiors]
    for f in y_court:
        for ring in f.interiors:
            layers.append((55, "yagna_court", Polygon(ring).buffer(-0.5), "lawn"))
    vy = [f for f in parts[-1].footprints][0]
    for ring in vy.interiors:
        layers.append((55, "vyasa_court", Polygon(ring).buffer(-0.5), "lawn"))
    layers.append((10, "base", BND.buffer(1.0), "soil"))
    ground, covered = ground_part(layers, hole=pond_outer)
    # curbs along the lane and ring road
    ground_kerbs = Part("STATIC_east_sector_kerbs", id="static/kerbs", name="Kerbs")
    lane_poly = LineString([(LANE_E, 58), (LANE_E, -56)]).buffer(4.25, cap_style=2)
    ring_poly = LineString([(-106, 110), (-106, -110), (-104, -170)]).buffer(3.0, cap_style=2)
    for poly in (lane_poly, ring_poly):
        ground_kerbs.slab(poly.buffer(0.18).difference(poly).intersection(BND), 0.0, 0.16, "kerb")
    statics.append(ground); statics.append(ground_kerbs)

    # ---- trees, lamps, bikes
    road_block = unary_union([l[2] for l in layers if l[1] in ("asphalt", "lane", "shoulder", "soilpath")] + [BND.exterior.buffer(0.01)])
    cxs, cys = C(871.5, 361)
    courts = {"yagna": Polygon(list(yag.footprints[0].interiors[0].coords)), "vyasa": Polygon(list(parts[-1].footprints[0].interiors[0].coords))}
    plan = make_tree_plan([foot.buffer(2.5), road_block.buffer(0.3), bwall.buffer(1.0), pond_outer.buffer(1.5), sbox(cxs - 9, cys - 25, cxs + 9, cys + 25)], courts, bwall)
    lamps = [(LANE_E + 5.2, y) for y in np.arange(50, -55, -22)] + [(-102, y) for y in np.arange(95, -105, -28)] + [(-30 + i * 22, -78.5) for i in range(5)]
    lamps = [l for l in lamps if BND.contains(Point(*l))]
    cx_s, cy_s = C(871.5, 361)
    props = build_props(lamps, [(cx_s - 1.2, cy_s - 14, 50, 90), (cx_s + 1.2, cy_s - 14, 50, 90)])
    statics.append(props)

    # ---- Kashyapa (as-is geometry; optional colour remap) + scene assembly
    k = trimesh.load(a.kashyapa, force="scene")
    if not a.no_kashyapa_recolor:
        recolor_kashyapa(k)
    kn = "BLDG_custom_kashyapa_bhavan_and_annexe"
    Rk = trimesh.transformations.rotation_matrix(math.radians(90), [0, 1, 0])
    sc = trimesh.Scene()
    add_scene_group(sc, k, kn, Rk)
    for pt in parts + statics:
        add_part(sc, pt)
    if not a.no_tree_meshes:
        tm = tree_meshes(plan)
        tp = Part("STATIC_east_sector_trees", id="static/trees", name="Trees")
        sc.graph.update(frame_to="STATIC_east_sector_trees", frame_from=sc.graph.base_frame, matrix=np.eye(4))
        for name, (V, F) in tm.items():
            mesh = trimesh.Trimesh(V, F, process=False); mesh.apply_transform(M_TO_GLTF)
            mesh.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)), material=mat(name))
            sc.add_geometry(mesh, node_name=f"mesh_trees_{name}", geom_name=f"mesh_trees_{name}", parent_node_name="STATIC_east_sector_trees")
    if a.preview_ground:
        g = trimesh.creation.box([480, 0.2, 560]); g.apply_translation([0, -0.7, 0])
        g.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(g.vertices), 2)), material=mat("soil_path"))
        sc.add_geometry(g, node_name="PREVIEW_ground")
    sc.export(out / "east_sector_rebuild.glb")

    # ---- world offset (least squares on OSM centres), parts, meta, trees.json
    anchors = {"way/380925366": (460.302, -144.804), "way/380925373": (407.357, -148.323), "way/380925375": (565.76, -115.514),
               "way/380925379": (406.221, 19.318), "way/380925380": (413.686, -14.576), "custom/aerospace-labs-south": (412.974, -56.495)}
    diffs, loc = [], {}
    for pt in parts:
        if pt.meta["id"] in anchors:
            c = unary_union(pt.footprints).centroid; loc[pt.meta["id"]] = (c.x, c.y)
            diffs.append((anchors[pt.meta["id"]][0] - c.x, anchors[pt.meta["id"]][1] - c.y))
    off = (float(np.mean([d[0] for d in diffs])), float(np.mean([d[1] for d in diffs])))
    resid = {i: (round(anchors[i][0] - loc[i][0] - off[0], 1), round(anchors[i][1] - loc[i][1] - off[1], 1)) for i in loc}
    print("world offset (E,N):", [round(v, 1) for v in off], "\nresiduals vs OSM centres (m):", resid)
    for pt in parts + statics:
        s = trimesh.Scene(); add_part(s, pt); s.export(out / "parts" / f"{pt.node_name}.glb")
    ks = trimesh.Scene(); add_scene_group(ks, k, kn, Rk); ks.export(out / "parts" / f"{kn}.glb")
    meta = [{"id": "custom/kashyapa-bhavan-and-annexe", "name": "Kashyapa Bhavan & Annexe", "category": "hostel", "floors": 5, "height_m": 19.3, "meshName": kn,
             "centerLocalEN": [0.0, 0.0], "tags": ["Kashyapa Bhavan", "Kashyapa Bhavanam", "Kasyapa", "Kashyapa Annexe"]}]
    for pt in parts:
        fp = unary_union(pt.footprints); c = fp.centroid
        poly = fp.convex_hull if fp.geom_type != "Polygon" else fp
        ring = list(poly.exterior.coords)
        meta.append({**pt.meta, "meshName": pt.node_name, "centerLocalEN": [round(c.x, 2), round(c.y, 2)],
                     "footprintLocalEN": [[round(x, 2), round(y, 2)] for x, y in ring], "footprint": [local_to_latlon(x, y, off) for x, y in ring]})
    (out / "east_sector_meta.json").write_text(json.dumps(meta, indent=2))
    trees_json = [[round(x, 1), 0.0, round(-y, 1), round(s, 2), round(random.Random(int(x * 7 + y)).uniform(0, 6.28), 2), 0 if kind == 0 else 1, {0: 0, 1: 0, 3: 1, 4: 2, 2: 3}[kind]] for x, y, kind, s in plan]
    (out / "east_sector_trees.json").write_text(json.dumps({"frame": "local; [x=E, y, z=-N, scale, rotY, type(0 palm,1 canopy), shade]", "count": len(trees_json), "trees": trees_json}))
    (out / "east_sector_boundary.json").write_text(json.dumps({"local_EN": [[round(x, 2), round(y, 2)] for x, y in BND.exterior.coords],
                                                                "latlon": [local_to_latlon(x, y, off) for x, y in BND.exterior.coords]}))
    (out / "east_sector_rebuild.json").write_text(json.dumps({"x": round(off[0], 1), "y": round(off[1], 1), "z_offset": 0.0, "scale": 1.0, "rot_z_deg": 0.0,
                                                              "_note": "Blender XY (East, North) of the local origin (Kashyapa centre); LSQ fit to OSM centres, residuals in the build log."}, indent=2))
    final = trimesh.load(out / "east_sector_rebuild.glb", force="scene")
    tris = sum(len(g.faces) for g in final.geometry.values())
    print(f"triangles total {tris}; trees {len(plan)}; textures {sum(1 for m in MATS.values() if getattr(m,'baseColorTexture',None) is not None)}")


if __name__ == "__main__":
    main()
