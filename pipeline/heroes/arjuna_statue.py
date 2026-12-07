"""Verdigris-bronze Arjuna drawing his bow, on a cream plinth in the lawn east of Amritanjali Hall.

References: `refs/arjuna_statue_top_google.webp` (Google Maps "Arjuna statue" pin), `refs/arjuna_statue_irl_close.jpg`
(front) and `refs/arjuna_statue_irl_road.jpg` (seen from the road south of it).

Site: about 21 m east of the junction of the N-S road beside Amritanjali Hall with the E-W road and 13 m north of
that road's centreline. The figure faces the road (south) and shoots east, along the road.

Proportions are measured off the front photo, with the figure scaled to 3.8 m from feet to crown tip:
- the plinth is 0.93 m tall and 2.8 m wide, with a 0.22 m teal pedestal on top;
- the arrow climbs about 22 degrees from the drawing hand at the chin to the bow hand above the crown base;
- the bow is a long drawn recurve, with its tips at 4.5 m and 1.7 m and curled ends;
- a wide ornamental dhoti with flowing side drapes reaches almost to the feet.

Local frame (same as `hero_models/saraswati_statue.py`): X = viewer's right when facing the statue, Y = into the
statue (behind it), Z = up. The frame is turned by `STATUE_YAW` so local -Y faces the road.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import srgb_hex_to_linear_rgba
from hero_models.saraswati_statue import Vec3, _Builder

STATUE_XY: tuple[float, float] = (-81.0, 131.0)
STATUE_YAW: float = 0.138  # E-W road heading here (rad, CCW from +X)
FIGURE_BASE_M = 1.08  # plinth + pedestal height under the feet

C_PATINA = "#3A8C82"
C_PATINA_DARK = "#286660"
C_PATINA_LIGHT = "#5DAEA2"
C_MARBLE = "#DAD5CA"
C_MARBLE_SHADE = "#B9B3A6"
C_SHRUB = "#3C6B2B"
C_SHRUB_LIGHT = "#5C8A36"
C_IXORA = "#C8382C"


class _YawBuilder(_Builder):
    """`_Builder` with the local frame turned by `yaw` about the origin."""

    def __init__(self, bm: bmesh.types.BMesh, col_layer: Any, origin: Vec3, yaw: float) -> None:
        super().__init__(bm, col_layer, origin, (0.0, 0.0, 0.0), 1.0)
        self.c, self.s = math.cos(yaw), math.sin(yaw)

    def v(self, p: Vec3) -> bmesh.types.BMVert:
        ox, oy, oz = self.origin
        return self.bm.verts.new((ox + p[0] * self.c - p[1] * self.s, oy + p[0] * self.s + p[1] * self.c, oz + p[2]))

    def box(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, side: Any, top: Any) -> None:
        b = [self.v((x, y, z0)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        t = [self.v((x, y, z1)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        for i in range(4):
            j = (i + 1) % 4
            self.face((b[i], b[j], t[j], t[i]), side, False)
        self.face((t[0], t[1], t[2], t[3]), top, False)

    def tube(self, rings: list[tuple[Vec3, float, float, float]], ref: Vec3, segs: int, rgba: Any,
             cap0: bool = True, cap1: bool = True) -> None:
        """One continuous skin through (centre, r_side, r_depth, depth_offset) rings. Ring axes: side = tangent x ref,
        depth = side x tangent (for a downward leg with ref = front, +depth points to the front)."""
        loops: list[list[bmesh.types.BMVert]] = []
        n = len(rings)
        for i, (c, rs, rd, off) in enumerate(rings):
            a, b = rings[max(i - 1, 0)][0], rings[min(i + 1, n - 1)][0]
            d = _norm((b[0] - a[0], b[1] - a[1], b[2] - a[2]))
            side = _norm(_cross(d, ref))
            dep = _cross(side, d)
            cc = _add(c, dep, off)
            loops.append([self.v(_add(_add(cc, side, rs * math.cos(2 * math.pi * j / segs)),
                                      dep, rd * math.sin(2 * math.pi * j / segs))) for j in range(segs)])
        for i in range(n - 1):
            lo, up = loops[i], loops[i + 1]
            for j in range(segs):
                k = (j + 1) % segs
                self.face((lo[j], lo[k], up[k], up[j]), rgba, True)
        for cap, lp, flip in ((cap0, loops[0], True), (cap1, loops[-1], False)):
            if cap:
                cv = self.bm.verts.new(tuple(sum(v.co[i] for v in lp) / segs for i in range(3)))  # ring centre
                for j in range(segs):
                    k = (j + 1) % segs
                    self.face((cv, lp[k], lp[j]) if flip else (cv, lp[j], lp[k]), rgba, True)

    def ribbon(self, pts: list[Vec3], widths: list[float], normal: Vec3, thick: float, rgba: Any) -> None:
        """Flat carved panel along `pts`: front/back faces facing `normal`, closed edges, per-point width
        (alternate wide/narrow widths give the scalloped edge of the carved drapes)."""
        n = _norm(normal)
        rows: list[tuple[bmesh.types.BMVert, ...]] = []
        for i, c in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            w = _norm(_cross(n, _norm((b[0] - a[0], b[1] - a[1], b[2] - a[2]))))
            h = 0.5 * widths[i]
            fl, fr = _add(_add(c, w, -h), n, 0.5 * thick), _add(_add(c, w, h), n, 0.5 * thick)
            bl, br = _add(_add(c, w, -h), n, -0.5 * thick), _add(_add(c, w, h), n, -0.5 * thick)
            rows.append(tuple(self.v(q) for q in (fl, fr, br, bl)))
        for i in range(len(rows) - 1):
            lo, up = rows[i], rows[i + 1]
            for j in range(4):
                k = (j + 1) % 4
                self.face((lo[j], lo[k], up[k], up[j]), rgba, False)
        self.face(tuple(reversed(rows[0])), rgba, False)
        self.face(rows[-1], rgba, False)

    def curve(self, pts: list[Vec3], radii: list[float], segs: int, rgba: Any) -> None:
        for i in range(len(pts) - 1):
            self.limb(pts[i], pts[i + 1], radii[i], radii[i + 1], segs, rgba, cap1=(i == len(pts) - 2))


def _add(a: Vec3, b: Vec3, k: float = 1.0) -> Vec3:
    return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2]))


def _leg(s: _YawBuilder, hip: Vec3, knee: Vec3, ankle: Vec3, toe_dir: tuple[float, float], base_z: float,
         inner: float, m: Any, lt: Any) -> None:
    """Anatomical leg under the wrapped dhoti: full thigh, narrow knee with kneecap, calf swelling behind the shin,
    slim ankle with anklets, and a bare foot (heel, arch, ball, toes)."""
    front: Vec3 = (0.0, -1.0, 0.0)
    rings = [
        (hip, 0.23, 0.23, 0.0),
        (_lerp(hip, knee, 0.25), 0.225, 0.22, 0.015),  # upper thigh, quadriceps fullness in front
        (_lerp(hip, knee, 0.55), 0.195, 0.20, 0.02),
        (_lerp(hip, knee, 0.85), 0.155, 0.16, 0.0),
        (knee, 0.135, 0.14, 0.0),
        (_lerp(knee, ankle, 0.12), 0.135, 0.145, -0.02),
        (_lerp(knee, ankle, 0.30), 0.15, 0.17, -0.05),  # calf belly behind the shin bone
        (_lerp(knee, ankle, 0.55), 0.125, 0.135, -0.035),
        (_lerp(knee, ankle, 0.80), 0.095, 0.095, -0.005),
        (ankle, 0.078, 0.082, 0.0),
    ]
    s.tube(rings, front, 10, m, cap0=False)
    s.ellipsoid(_add(knee, (0.0, -0.12, 0.03)), (0.08, 0.05, 0.09), 6, 3, m)  # kneecap
    # Rippled wrapped cloth: thin slanted fold ridges just proud of the thigh and shin skin
    for t, r in ((0.30, 0.222), (0.55, 0.205), (0.78, 0.17)):
        c = _lerp(hip, knee, t)
        s.limb(_add(c, (0.0, -0.06, 0.035)), _add(c, (0.0, 0.06, -0.035)), r, r, 10, lt)
    s.limb(_add(knee, (0.0, 0.0, 0.07)), _add(knee, (0.0, 0.0, -0.01)), 0.16, 0.145, 10, lt, smooth=False)  # knee frill
    for t, r in ((0.28, 0.16), (0.55, 0.13)):
        c = _lerp(knee, ankle, t)
        s.limb(_add(c, (0.0, -0.08, 0.03)), _add(c, (0.0, 0.04, -0.03)), r, r, 10, lt)
    for dz in (0.03, 0.10):  # double anklet
        s.limb(_add(ankle, (0.0, 0.0, dz)), _add(ankle, (0.0, 0.0, dz + 0.04)), 0.09, 0.09, 10, lt, smooth=False)

    # Bare foot: tube from heel to toe tips, flattened and widening to the ball of the foot
    fx, fy = toe_dir
    up: Vec3 = (0.0, 0.0, 1.0)
    gx, gy, gz = ankle[0], ankle[1], base_z  # ground under the ankle (top of the pedestal)

    def f(dist: float, z: float) -> Vec3:
        return (gx + fx * dist, gy + fy * dist, gz + z)

    s.tube([
        (f(-0.10, 0.055), 0.055, 0.045, 0.0),  # heel
        (f(-0.04, 0.075), 0.068, 0.07, 0.0),
        (f(0.06, 0.07), 0.075, 0.06, 0.0),  # instep / arch
        (f(0.17, 0.045), 0.082, 0.04, 0.0),  # ball of the foot
        (f(0.25, 0.03), 0.07, 0.028, 0.0),
        (f(0.29, 0.025), 0.045, 0.02, 0.0),  # toe tips
    ], up, 8, m)
    sx, sy = -fy * inner, fx * inner  # towards the inner (big-toe) side of the foot
    s.ellipsoid((gx + fx * 0.28 + sx * 0.035, gy + fy * 0.28 + sy * 0.035, gz + 0.03), (0.035, 0.032, 0.026), 6, 3, m)
    s.limb(ankle, f(0.02, 0.11), 0.072, 0.07, 10, m)  # ankle into the instep


def _norm(d: Vec3) -> Vec3:
    ln = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1e-6
    return (d[0] / ln, d[1] / ln, d[2] / ln)


def _plinth(s: _YawBuilder, z_foot: float, marble: Any, shade: Any, patina: Any, dark: Any) -> None:
    """Moulded base step, cream plinth body, teal cornice and the ornamented teal pedestal."""
    s.box(-1.50, 1.50, -0.88, 0.88, z_foot, 0.14, shade, marble)
    s.box(-1.36, 1.36, -0.74, 0.74, 0.14, 0.78, marble, marble)
    s.box(-1.45, 1.45, -0.81, 0.81, 0.78, 0.86, patina, dark)
    s.box(-0.97, 0.97, -0.57, 0.57, 0.86, 0.96, dark, patina)
    s.box(-0.92, 0.92, -0.53, 0.53, 0.96, FIGURE_BASE_M, patina, dark)


def _figure(s: _YawBuilder, m: Any, dk: Any, lt: Any) -> None:
    z0 = FIGURE_BASE_M

    def p(x: float, y: float, z: float) -> Vec3:
        return (x, y, z0 + z)

    # ---- Legs (measured off the front photo): straight right leg with the foot forward, left leg braced out
    # towards the shot with the foot turned out. Each is wrapped in the pant-like dhoti, so thigh, knee and calf
    # read through the rippled cloth.
    _leg(s, p(-0.22, 0.02, 1.66), p(-0.22, -0.02, 0.96), p(-0.19, 0.0, 0.17), (0.12, -0.99), z0, 1.0, m, lt)
    _leg(s, p(0.24, 0.02, 1.66), p(0.36, -0.03, 1.00), p(0.44, 0.0, 0.17), (0.80, -0.60), z0, -1.0, m, lt)

    # ---- Dhoti: hip wrap with the scalloped apron, jewelled belt, central sash and side cascades ----
    s.loft([
        (p(0.01, 0.02, 1.48), 0.40, 0.25),
        (p(0.01, 0.02, 1.62), 0.47, 0.28),
        (p(0.01, 0.02, 1.82), 0.45, 0.27),
        (p(0.02, 0.02, 1.98), 0.36, 0.24),
    ], 12, m)
    # Garland swags looped across the front of the hip wrap (two rows, as carved on the photo)
    for row, (z_top, sag, y) in enumerate(((1.80, 0.12, -0.285), (1.62, 0.10, -0.30))):
        for x0, x1 in ((-0.42, -0.14), (-0.14, 0.14), (0.14, 0.42)):
            pts = []
            for k in range(5):
                t = k / 4.0
                pts.append(p(x0 + t * (x1 - x0), y - 0.03 * math.sin(math.pi * t), z_top - sag * math.sin(math.pi * t)))
            s.curve(pts, [0.028 - 0.006 * row] * 5, 5, lt)
    s.limb(p(0.02, 0.02, 1.96), p(0.02, 0.02, 2.10), 0.37, 0.33, 12, dk, smooth=False)  # jewelled belt
    # Central sash between the legs: a carved flat strap carrying stacked bell-shaped fringe tiers (pagoda-like)
    # and ending in a pointed tassel
    s.ribbon([p(0.03, -0.27, 1.86), p(0.03, -0.25, 1.60), p(0.03, -0.20, 1.46)], [0.20, 0.16, 0.12],
             (0.0, -1.0, 0.0), 0.04, lt)
    front: Vec3 = (0.0, -1.0, 0.0)
    for i, (z_top, h, r_bot) in enumerate(((1.46, 0.20, 0.15), (1.24, 0.19, 0.14), (1.03, 0.18, 0.125),
                                           (0.83, 0.17, 0.11), (0.64, 0.16, 0.09))):
        y = -0.20 + 0.025 * i
        s.tube([(p(0.03, y, z_top), 0.045, 0.03, 0.0), (p(0.03, y, z_top - 0.55 * h), 0.6 * r_bot, 0.35 * r_bot, 0.0),
                (p(0.03, y, z_top - h), r_bot, 0.45 * r_bot, 0.0)], front, 8, lt if i % 2 else m, cap0=False)
    s.limb(p(0.03, -0.09, 0.48), p(0.03, -0.08, 0.28), 0.06, 0.0, 6, lt, cap0=True)  # end tassel

    # Side drapes: flat carved scroll-work cascades hanging from the hip outside each leg, their scalloped edges
    # alternating wide/narrow and flaring out over the feet (front photo)
    for sx, z_top, x_bot in ((-1.0, 1.84, 0.74), (1.0, 1.78, 0.86)):
        pts, widths = [], []
        steps = 12
        for k in range(steps + 1):
            t = k / steps
            x = sx * (0.42 + (x_bot - 0.42) * t ** 1.6 + 0.035 * math.sin(t * 9.0))
            pts.append(p(x, -0.02 - 0.03 * math.sin(t * 7.0), z_top - (z_top - 0.08) * t))
            widths.append((0.15 + 0.22 * t) * (1.0 if k % 2 else 0.55))
        normal = (0.45 * sx, -1.0, 0.0)  # facing the front, turned outward
        s.ribbon(pts, widths, normal, 0.07, m)
        inner = [_add(q, _norm(normal), 0.045) for q in pts]  # raised scroll relief on the face of the drape
        s.ribbon(inner, [w * 0.45 for w in widths], normal, 0.03, lt)
        for k in (3, 7, 11):  # scroll curls rolling out and down from the scalloped edge
            c = _add(pts[k], (sx * 0.5 * widths[k] * 0.9, 0.0, 0.0))
            curl = [c, _add(c, (sx * 0.07, -0.02, 0.05)), _add(c, (sx * 0.13, -0.02, 0.0)),
                    _add(c, (sx * 0.10, -0.02, -0.06)), _add(c, (sx * 0.05, -0.02, -0.03))]
            s.curve(curl, [0.032, 0.03, 0.027, 0.024, 0.02], 5, lt)
    for sx in (-1.0, 1.0):  # waist sash fans flaring at the hips
        s.limb(p(0.36 * sx, 0.0, 2.02), p(0.62 * sx, -0.06, 1.78), 0.12, 0.05, 6, lt, cap1=True)

    # ---- Torso, collar jewellery and cross strap ----
    s.loft([
        (p(0.0, 0.02, 2.06), 0.31, 0.21),
        (p(0.0, 0.02, 2.36), 0.39, 0.24),
        (p(0.0, 0.02, 2.60), 0.46, 0.25),
        (p(0.0, 0.03, 2.76), 0.40, 0.22),
        (p(0.0, 0.03, 2.86), 0.15, 0.13),
    ], 12, m)
    s.limb(p(0.0, 0.0, 2.68), p(0.0, 0.0, 2.78), 0.29, 0.20, 10, dk, smooth=False)  # broad collar
    s.ellipsoid(p(0.02, -0.21, 2.45), (0.16, 0.06, 0.13), 8, 4, lt)  # pendant necklace on the chest
    s.limb(p(0.36, -0.20, 2.68), p(-0.30, -0.20, 2.10), 0.045, 0.045, 5, lt)  # sacred thread / strap
    s.limb(p(0.0, 0.02, 2.80), p(0.02, 0.01, 3.02), 0.10, 0.09, 8, m)  # neck

    # ---- Head turned along the arrow, ornaments behind it and the tall crown ----
    head = p(0.04, -0.02, 3.18)
    s.ellipsoid(head, (0.16, 0.17, 0.21), 10, 6, m)
    s.ellipsoid(_add(head, (0.15, -0.05, -0.02)), (0.05, 0.04, 0.06), 6, 3, m)  # nose / profile
    s.ellipsoid(_add(head, (-0.05, 0.04, -0.12)), (0.06, 0.06, 0.09), 6, 3, lt)  # kundala earring
    s.ellipsoid(p(-0.18, 0.13, 3.12), (0.26, 0.09, 0.32), 10, 5, dk)  # carved hair fan behind the head
    s.loft([
        (p(0.04, -0.02, 3.34), 0.165, 0.17),
        (p(0.04, -0.02, 3.44), 0.19, 0.19),
        (p(0.04, -0.02, 3.58), 0.15, 0.15),
        (p(0.04, -0.02, 3.70), 0.10, 0.10),
        (p(0.04, -0.02, 3.80), 0.02, 0.02),
    ], 10, m)
    s.limb(p(0.04, -0.02, 3.33), p(0.04, -0.02, 3.40), 0.18, 0.19, 10, lt, smooth=False)  # jewelled crown band
    s.ellipsoid(p(0.20, -0.02, 3.52), (0.05, 0.04, 0.12), 6, 3, lt)  # side crest

    # ---- Arms: bow arm raised along the shot, drawing arm with the elbow flung out and back ----
    grip: Vec3 = p(1.20, -0.35, 3.36)
    nock: Vec3 = p(-0.26, -0.04, 2.78)
    sh_l, el_l = p(0.42, 0.0, 2.70), p(0.82, -0.17, 3.03)
    sh_r, el_r = p(-0.42, 0.03, 2.68), p(-1.02, 0.30, 2.40)
    s.ellipsoid(sh_l, (0.15, 0.14, 0.14), 8, 4, m)
    s.ellipsoid(sh_r, (0.15, 0.14, 0.14), 8, 4, m)
    s.limb(sh_l, el_l, 0.12, 0.10, 8, m)
    s.limb(el_l, grip, 0.10, 0.08, 8, m)
    s.limb(sh_r, el_r, 0.12, 0.10, 8, m)
    s.limb(el_r, nock, 0.10, 0.08, 8, m)
    for a, b in ((sh_l, el_l), (sh_r, el_r), (el_l, grip), (el_r, nock)):  # armlets and wrist bangles
        mid = _add(a, _add(b, a, -1.0), 0.35 if a in (sh_l, sh_r) else 0.78)
        s.ellipsoid(mid, (0.12, 0.12, 0.12), 8, 3, lt)
    s.ellipsoid(grip, (0.09, 0.08, 0.10), 8, 4, m)
    s.ellipsoid(nock, (0.09, 0.08, 0.10), 8, 4, m)

    # ---- Drawn recurve bow through the grip, with curled tips, and its string ----
    top, bot = p(-0.30, -0.05, 4.50), p(1.22, -0.46, 1.72)
    ctrl = _add(_add(grip, grip), _add(top, bot), -0.5)
    stave = []
    for i in range(13):
        t = i / 12.0
        a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
        stave.append((a * top[0] + b * ctrl[0] + c * bot[0], a * top[1] + b * ctrl[1] + c * bot[1],
                      a * top[2] + b * ctrl[2] + c * bot[2]))
    radii = [0.035 + 0.035 * (1 - abs(2 * i / 12.0 - 1)) for i in range(13)]
    s.curve(stave, radii, 6, m)
    s.limb(_add(grip, (0.0, 0.0, -0.18)), _add(grip, (0.0, 0.0, 0.18)), 0.075, 0.075, 8, dk)  # bound grip
    aim = _norm(_add(grip, nock, -1.0))
    for tip, sgn in ((top, -1.0), (bot, 1.0)):  # scroll curls turning away from the string
        prev = tip
        for k in range(1, 4):
            ang = k * 1.1
            pt = _add(tip, (aim[0] * 0.09 * math.sin(ang), aim[1] * 0.09 * math.sin(ang),
                            sgn * 0.09 * (1 - math.cos(ang)) + aim[2] * 0.09 * math.sin(ang)))
            s.limb(prev, pt, 0.04, 0.04, 5, m, cap1=(k == 3))
            prev = pt
    s.limb(top, nock, 0.012, 0.012, 3, dk)
    s.limb(nock, bot, 0.012, 0.012, 3, dk)

    # ---- Arrow from behind the nock out past the bow, with a leaf head ----
    tail, head_base = _add(nock, aim, -0.12), _add(grip, aim, 0.62)
    s.limb(tail, head_base, 0.022, 0.022, 4, lt)
    s.limb(head_base, _add(head_base, aim, 0.24), 0.06, 0.0, 4, lt, cap0=True)
    for off in (-1.0, 1.0):  # fletching
        s.limb(_add(tail, (0.0, 0.0, 0.02 * off)), _add(_add(tail, aim, 0.18), (0.0, 0.0, 0.05 * off)), 0.012, 0.012, 3, dk)


def _shrubs(s: _YawBuilder, z_ground: float) -> None:
    """Clipped ixora and green shrubs behind the plinth (front photo)."""
    green, light, red = (srgb_hex_to_linear_rgba(c) for c in (C_SHRUB, C_SHRUB_LIGHT, C_IXORA))
    for x, y, rx, ry, rz, col in (
        (-2.25, 1.15, 0.95, 0.75, 0.80, green),
        (2.35, 1.35, 1.20, 0.85, 0.75, light),
        (0.45, 2.05, 1.40, 0.70, 0.85, green),
        (-1.10, 2.25, 0.80, 0.60, 0.65, light),
    ):
        s.ellipsoid((x, y, z_ground + 0.45 * rz), (rx, ry, rz), 8, 4, col)
    for x, y, z in ((-2.55, 0.55, 1.05), (-1.80, 0.50, 1.15), (1.85, 0.70, 0.98), (2.95, 0.95, 0.85), (0.20, 1.45, 1.20)):
        s.ellipsoid((x, y, z_ground + z), (0.08, 0.07, 0.06), 5, 3, red, smooth=False)


def build_hero(context: dict[str, Any]) -> None:
    terrain = context["terrain"]
    cx, cy = STATUE_XY
    c, sn = math.cos(STATUE_YAW), math.sin(STATUE_YAW)
    corners = [(cx + x * c - y * sn, cy + x * sn + y * c) for x in (-1.5, 1.5) for y in (-0.88, 0.88)]
    z_ground = min(terrain.sample(x, y) for x, y in corners)

    bm = bmesh.new()
    col = bm.loops.layers.color.new("Color")
    s = _YawBuilder(bm, col, (cx, cy, z_ground), STATUE_YAW)
    patina, dark, light = (srgb_hex_to_linear_rgba(h) for h in (C_PATINA, C_PATINA_DARK, C_PATINA_LIGHT))
    marble, shade = srgb_hex_to_linear_rgba(C_MARBLE), srgb_hex_to_linear_rgba(C_MARBLE_SHADE)

    _plinth(s, -0.35, marble, shade, patina, dark)
    _figure(s, patina, dark, light)
    _shrubs(s, -0.1)

    bm.normal_update()
    mesh = bpy.data.meshes.new("GROUND_ArjunaStatue")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(context["mat_hero_accents"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("GROUND_ArjunaStatue", mesh))
