"""The walk from the Main Gate to the Guest House, from the owner's video and marks (2026-12-24).

South to north along Staff Quarters Rd: the compound wall with its iron gate and the bougainvillea wall
opposite, the building under works behind green netting, the car shed and water tanker, the small white
office, the children's playground, and the Guest House's brick wall and gate. Also the trees the owner
marked around the Bank & Post Office.
"""

from __future__ import annotations

import math
from typing import Any

from heroes.ab1_water_garden import _Draw

# Trees the owner marked around the cycle parking and the Bank & Post Office forecourt
MARKED_TREES = (
    (-70.7, -287.0), (-45.9, -289.7), (-72.5, -292.2), (29.2, -288.2), (-11.3, -291.8), (33.8, -289.9),
    (7.1, -292.2), (-42.6, -296.3), (-16.7, -297.0), (-19.4, -299.4), (-74.8, -301.0), (14.7, -297.0),
    (-61.9, -301.1), (37.6, -298.7), (-65.7, -303.2), (-42.1, -302.6), (-80.1, -305.5), (-31.4, -303.4),
    (-72.1, -308.3), (18.9, -304.9), (31.2, -304.2), (-58.8, -308.5), (24.9, -306.6), (-24.2, -309.7),
    (-64.8, -313.0), (-66.9, -316.5), (-26.7, -317.4), (-68.3, -322.6), (-23.8, -322.5), (44.4, -332.2),
    (45.7, -336.0), (43.5, -342.6), (4.9, -346.9), (26.7, -346.8), (10.1, -347.1), (18.2, -347.3),
    (19.9, -349.4), (-13.6, -348.1), (35.5, -347.1), (43.7, -348.0), (-30.0, -352.1), (-30.7, -354.8),
    (-17.5, -352.8), (10.5, -351.5), (16.3, -351.4), (2.9, -353.0), (31.3, -352.2), (28.3, -353.0),
    (25.3, -353.8), (-2.1, -353.0), (12.9, -353.9), (-16.5, -357.0), (-23.3, -357.1), (39.2, -354.8),
    (20.4, -356.0), (36.7, -357.0), (33.5, -356.8), (3.1, -358.4), (-2.3, -359.1), (14.1, -359.4),
    (42.3, -358.4), (7.5, -360.7), (34.9, -360.1), (27.3, -360.4), (18.7, -361.5), (11.5, -364.0),
    (31.3, -363.3), (22.9, -363.6), (38.1, -363.7), (0.6, -365.6), (8.1, -366.7),
)

# footprints traced from the map data they replace (overture 312f40d8 and 0f6451bf)
CAR_SHED = (-98.85, -244.8, 2.9, 11.0, 0.106)  # centre x, y, half width, half length, rotation
WORKS = (-104.8, -268.9, 6.0, 5.0, 0.07)
OFFICE = (-81.8, -244.0, 3.0, 3.8)
NET_FENCE = ((-84.4, -261.0), (-84.8, -268.0), (-87.6, -283.0), (-87.0, -286.5))
STONE_WALL = ((-86.4, -289.0), (-81.0, -305.5))
COMPOUND_WALL = ((-97.9, -288.0), (-91.2, -308.5))
PLAY = (-123.5, -101.0, -168.0, -141.0)  # x0, x1, y0, y1
GATE_X, GATE_Y, GATE_HALF = -126.3, -135.0, 4.7
GH_WALL_Y = (-166.0, -105.0)


def _run(d: _Draw, a, b, step: float):
    """Pieces of a straight run: (x, y, rotation, half length, index)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    n = max(1, round(length / step))
    for k in range(n):
        yield a[0] + dx * (k + 0.5) / n, a[1] + dy * (k + 0.5) / n, math.atan2(dy, dx), length / n / 2.0, k


def _turn(cx: float, cy: float, lx: float, ly: float, rot: float) -> tuple[float, float]:
    c, s = math.cos(rot), math.sin(rot)
    return cx + lx * c - ly * s, cy + lx * s + ly * c


def _ground_patch(d: _Draw, x0, x1, y0, y1, colour: str, lift: float = 0.13, step: float = 4.0) -> None:
    nx, ny = max(1, round((x1 - x0) / step)), max(1, round((y1 - y0) / step))
    for i in range(nx):
        for j in range(ny):
            xa, xb = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            ya, yb = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            d.quad([(x, y, d.ground(x, y) + lift) for x, y in ((xa, ya), (xb, ya), (xb, yb), (xa, yb))], colour)


def _car(d: _Draw, x: float, y: float, rot: float, body: str) -> None:
    z = d.ground(x, y) + 0.16
    d.box(x, y, z + 0.3, z + 0.92, 2.05, 0.86, body, rot=rot)
    cx, cy = _turn(x, y, -0.25, 0.0, rot)
    d.box(cx, cy, z + 0.92, z + 1.5, 1.15, 0.8, "#2B3238", body, rot=rot)
    for lx in (-1.35, 1.35):
        wx, wy = _turn(x, y, lx, 0.0, rot)
        d.box(wx, wy, z, z + 0.55, 0.3, 0.9, "#1E2024", rot=rot)


def _car_shed(d: _Draw) -> None:
    cx, cy, hx, hy, rot = CAR_SHED
    _ground_patch(d, cx - 4.6, cx + 3.4, cy - 12.0, cy + 15.5, "#A87A5C")
    z = max(d.ground(*_turn(cx, cy, lx, ly, rot)) for lx in (-hx, hx) for ly in (-hy, hy)) + 2.6
    for k in range(5):
        ly = -hy + 0.4 + (2 * hy - 0.8) * k / 4
        for lx in (-hx + 0.25, hx - 0.25):
            px, py = _turn(cx, cy, lx, ly, rot)
            d.box(px, py, d.ground(px, py), z + 0.1, 0.07, 0.07, "#565C62", rot=rot)
    # corrugated sheet roof, ridged along the length: alternate strips read as corrugation
    for k in range(14):
        ya, yb = -hy - 0.2 + (2 * hy + 0.4) * k / 14, -hy - 0.2 + (2 * hy + 0.4) * (k + 1) / 14
        shade = "#9A958E" if k % 2 else "#86817A"
        for edge in (-hx - 0.3, hx + 0.3):
            pts = [(*_turn(cx, cy, lx, ly, rot), zz) for lx, ly, zz in
                   ((edge, ya, z), (0.0, ya, z + 0.6), (0.0, yb, z + 0.6), (edge, yb, z))]
            if edge > 0:
                pts.reverse()
            d.quad(pts, shade)
            d.quad([(px, py, pz - 0.04) for px, py, pz in reversed(pts)], "#6E6A64")
    for ly, body in ((-7.0, "#E8E6E0"), (-2.5, "#C9CDD1"), (4.0, "#2F333A")):
        _car(d, *_turn(cx, cy, 0.0, ly, rot), rot, body)
    # water tanker trailer just north of the shed
    tx, ty = -99.4, -229.8
    tz = d.ground(tx, ty)
    ends = [(tx, ty - 2.0, tz + 1.55), (tx, ty + 2.0, tz + 1.55)]
    d.limb(ends[0], ends[1], 0.95, 0.95, "#7D848B", sides=10)
    for end in ends:
        ring = [(end[0] + 0.95 * math.cos(math.tau * k / 10), end[1], end[2] + 0.95 * math.sin(math.tau * k / 10))
                for k in range(10)]
        for k in range(10):
            pts = (end, ring[k], ring[(k + 1) % 10])
            d.tri(pts, "#5F656C")
            d.tri((pts[0], pts[2], pts[1]), "#5F656C")
    for side in (-0.85, 0.85):
        d.box(tx + side, ty, tz, tz + 0.75, 0.16, 0.42, "#1E2024")
    d.box(tx, ty, tz + 0.55, tz + 0.72, 0.55, 2.1, "#3A3F45")


def _office(d: _Draw) -> None:
    """Small white single-storey office with a terracotta cornice under its flat roof."""
    cx, cy, hx, hy = OFFICE
    base = max(d.ground(cx + sx * hx, cy + sy * hy) for sx in (-1, 1) for sy in (-1, 1))
    low = min(d.ground(cx + sx * hx, cy + sy * hy) for sx in (-1, 1) for sy in (-1, 1))
    d.box(cx, cy, low - 0.5, base + 0.35, hx + 0.1, hy + 0.1, "#B5654C")
    d.box(cx, cy, base + 0.35, base + 3.35, hx, hy, "#EFEBE1")
    d.box(cx, cy, base + 3.35, base + 3.5, hx + 0.45, hy + 0.45, "#B4624A")
    d.box(cx, cy, base + 3.5, base + 3.72, hx + 0.5, hy + 0.5, "#E6E2D8", "#B7B5AE")
    front = cx - hx - 0.02
    d.box(front, cy - 1.2, base + 0.35, base + 2.55, 0.05, 0.55, "#8A5632")
    for dy in (0.6, 2.4):
        d.box(front, cy + dy, base + 1.35, base + 2.45, 0.05, 0.6, "#46525C")
    d.box(cx, cy - hy - 0.02, base + 1.35, base + 2.45, 0.8, 0.05, "#46525C")


def _works(d: _Draw) -> None:
    """White building under works: outside stair on the road side and green shade netting."""
    cx, cy, hx, hy, rot = WORKS
    corners = [d.ground(*_turn(cx, cy, sx * hx, sy * hy, rot)) for sx in (-1, 1) for sy in (-1, 1)]
    base = max(corners)
    d.box(cx, cy, min(corners) - 0.5, base + 3.6, hx, hy, "#E4E1D9", "#B7B5AE", rot=rot)
    for k in range(8):  # stair climbing along the east face
        px, py = _turn(cx, cy, hx + 0.6, -hy + 0.8 + 0.6 * k, rot)
        d.box(px, py, d.ground(px, py) - 0.2, base + 0.42 * (k + 1), 0.6, 0.3, "#CFCBC1", rot=rot)
    for ly in (-2.0, 1.6):
        px, py = _turn(cx, cy, hx + 0.03, ly + 1.5, rot)
        d.box(px, py, base + 1.2, base + 2.3, 0.04, 0.6, "#4A545E", rot=rot)
    px, py = _turn(cx, cy, -0.6, 0.0, rot)
    d.box(px, py, base + 4.7, base + 4.8, hx - 0.8, hy + 0.3, "#2F8F72", rot=rot)
    for sx in (-1, 1):
        for sy in (-1, 1):
            qx, qy = _turn(px, py, sx * (hx - 1.0), sy * hy, rot)
            d.box(qx, qy, base + 3.6, base + 4.75, 0.06, 0.06, "#6B7178", rot=rot)


def _roadside(d: _Draw) -> None:
    for a, b in zip(NET_FENCE, NET_FENCE[1:]):  # green shade-net fence
        for x, y, rot, half, k in _run(d, a, b, 3.0):
            z = d.ground(x, y)
            d.box(x, y, z + 0.1, z + 1.9, half, 0.05, "#2E8B6E" if k % 2 else "#298066", rot=rot)
            px, py = _turn(x, y, -half, 0.0, rot)
            d.box(px, py, d.ground(px, py) - 0.2, d.ground(px, py) + 2.05, 0.06, 0.06, "#4E555C")
    for x, y, rot, half, k in _run(d, *STONE_WALL, 1.5):  # low rubble wall with bougainvillea
        z = d.ground(x, y)
        d.box(x, y, z - 0.4, z + 0.85, half, 0.26, "#8F877A" if k % 2 else "#A09787", rot=rot)
        if k % 2 == 0:
            d.blob(x + 0.5, y, z + 1.35, 0.95, 0.95, 0.75, "#4E7F3A", "#C9417F" if k % 4 == 0 else "#5E9145")
    for x, y, rot, half, k in _run(d, *COMPOUND_WALL, 2.6):  # grey compound wall with an iron gate
        z = d.ground(x, y)
        if k == 3:
            for bar in range(9):
                px, py = _turn(x, y, -half + 0.2 + bar * (2 * half - 0.4) / 8, 0.0, rot)
                d.box(px, py, z, z + 1.9, 0.035, 0.035, "#25282C", rot=rot)
            for zz in (0.35, 1.55):
                d.box(x, y, z + zz, z + zz + 0.08, half, 0.04, "#25282C", rot=rot)
            continue
        d.box(x, y, z - 0.4, z + 2.1, half, 0.18, "#A5A29B", "#8E8B84", rot=rot)
        px, py = _turn(x, y, -half, 0.0, rot)
        d.box(px, py, d.ground(px, py) - 0.4, d.ground(px, py) + 2.3, 0.22, 0.26, "#918E87", rot=rot)


def _playground(d: _Draw) -> None:
    x0, x1, y0, y1 = PLAY
    _ground_patch(d, x0, x1, y0, y1, "#B28260")
    corners = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    for a, b in zip(corners, corners[1:] + corners[:1]):  # chain-link fence: posts and two rails
        for x, y, rot, half, _ in _run(d, a, b, 3.2):
            px, py = _turn(x, y, -half, 0.0, rot)
            d.box(px, py, d.ground(px, py) - 0.2, d.ground(px, py) + 1.75, 0.05, 0.05, "#8B9096")
            (ax, ay), (bx, by) = _turn(x, y, -half, 0.0, rot), _turn(x, y, half, 0.0, rot)
            for h in (0.55, 1.6):
                d.limb((ax, ay, d.ground(ax, ay) + h), (bx, by, d.ground(bx, by) + h), 0.035, 0.035, "#7A8087", sides=3)

    def swing(cx: float, cy: float, frame: str) -> None:
        z = d.ground(cx, cy)
        for end in (-2.2, 2.2):
            for foot in (-0.9, 0.9):
                d.limb((cx + end, cy + foot, z), (cx + end, cy, z + 2.7), 0.07, 0.07, frame, sides=4)
        d.limb((cx - 2.2, cy, z + 2.7), (cx + 2.2, cy, z + 2.7), 0.07, 0.07, frame, sides=4)
        for sx in (-1.0, 1.0):
            for rope in (-0.25, 0.25):
                d.limb((cx + sx + rope, cy, z + 2.7), (cx + sx + rope, cy, z + 0.6), 0.02, 0.02, "#4A4F55", sides=3)
            d.box(cx + sx, cy, z + 0.54, z + 0.62, 0.34, 0.16, "#C8412F")

    swing(-117.0, -147.0, "#2E5FA8")
    swing(-108.5, -161.0, "#B7372C")
    # slide: ladder, deck and chute
    sx, sy = -110.0, -149.0
    z = d.ground(sx, sy)
    for px in (-0.6, 0.6):
        for py in (-0.6, 0.6):
            d.box(sx + px, sy + py, z, z + 2.6, 0.06, 0.06, "#C8412F")
    d.box(sx, sy, z + 1.7, z + 1.82, 0.75, 0.75, "#E3B22F")
    chute = [(sx + 0.75, sy - 0.4, z + 1.8), (sx + 3.6, sy - 0.4, z + 0.35),
             (sx + 3.6, sy + 0.4, z + 0.35), (sx + 0.75, sy + 0.4, z + 1.8)]
    d.quad(chute, "#2F8FC4")
    d.quad(list(reversed(chute)), "#27759F")
    for k in range(4):
        d.box(sx - 1.0 - 0.28 * (3 - k), sy, z + 0.4 * k + 0.3, z + 0.4 * k + 0.38, 0.14, 0.5, "#4A4F55")
    # climbing frame
    fx, fy = -117.0, -160.0
    z = d.ground(fx, fy)
    for i in range(3):
        for j in range(3):
            d.box(fx - 1.4 + 1.4 * i, fy - 1.4 + 1.4 * j, z, z + 2.1, 0.045, 0.045, "#E3B22F")
    for level in (1.0, 2.05):
        for i in range(3):
            d.box(fx - 1.4 + 1.4 * i, fy, z + level, z + level + 0.07, 0.04, 1.4, "#2F8F5A")
            d.box(fx, fy - 1.4 + 1.4 * i, z + level, z + level + 0.07, 1.4, 0.04, "#B7372C")
    for k, (px, py) in enumerate(((-106.0, -155.0), (-104.5, -155.0), (-107.5, -155.0))):  # see-saws
        z = d.ground(px, py)
        d.box(px, py, z, z + 0.55, 0.12, 0.12, "#4A4F55")
        lift = 0.3 if k % 2 else -0.3
        d.limb((px, py - 1.7, z + 0.55 - lift), (px, py + 1.7, z + 0.55 + lift), 0.09, 0.09,
               ("#2E5FA8", "#C8412F", "#E3B22F")[k], sides=4)


def _guest_house_wall(d: _Draw) -> None:
    """Brick wall with diamond motifs, two tall piers with lanterns and the iron gates standing open."""
    x = GATE_X
    for a, b in ((GH_WALL_Y[0], GATE_Y - GATE_HALF), (GATE_Y + GATE_HALF, GH_WALL_Y[1])):
        for px, py, rot, half, _ in _run(d, (x, a), (x, b), 3.0):
            z = d.ground(px, py)
            d.box(px, py, z - 0.5, z + 1.55, half, 0.18, "#B0583F", "#8F4632", rot=rot)
            qx, qy = _turn(px, py, -half, 0.0, rot)
            d.box(qx, qy, d.ground(qx, qy) - 0.5, d.ground(qx, qy) + 1.85, 0.24, 0.27, "#9A4A36", "#C9A48A", rot=rot)
            face = x + 0.19  # diamond on the road side
            diamond = [(face, py - 0.55, z + 0.8), (face, py, z + 0.25), (face, py + 0.55, z + 0.8), (face, py, z + 1.35)]
            d.quad(diamond, "#E0C08A")
            inner = [(face + 0.01, py - 0.3, z + 0.8), (face + 0.01, py, z + 0.5),
                     (face + 0.01, py + 0.3, z + 0.8), (face + 0.01, py, z + 1.1)]
            d.quad(inner, "#6E3426")
    for side in (-1.0, 1.0):
        py = GATE_Y + side * GATE_HALF
        z = d.ground(x, py)
        d.box(x, py, z - 0.5, z + 2.9, 0.48, 0.48, "#94432F")
        d.box(x, py, z + 2.9, z + 3.15, 0.62, 0.62, "#C9A48A")
        d.box(x, py, z + 3.15, z + 3.35, 0.07, 0.07, "#25282C")
        d.box(x, py, z + 3.35, z + 3.75, 0.2, 0.2, "#F3E2A6", "#25282C")
        # gate leaf swung open into the compound
        hinge = py - side * 0.55
        for bar in range(10):
            bx = x - 0.3 - 0.4 * bar
            top = 1.9 + 0.5 * math.sin(math.pi * bar / 9.0)
            d.box(bx, hinge, d.ground(bx, hinge) + 0.1, d.ground(bx, hinge) + top, 0.035, 0.035, "#24262A")
        for h in (0.3, 1.45):
            d.box(x - 2.1, hinge, d.ground(x - 2.1, hinge) + h, d.ground(x - 2.1, hinge) + h + 0.08, 1.85, 0.035, "#24262A")


def build_hero(context: dict[str, Any]) -> None:
    d = _Draw(context["terrain"])
    _car_shed(d)
    _office(d)
    _works(d)
    _roadside(d)
    _playground(d)
    _guest_house_wall(d)
    d.finish("SITE_guest_house_route", context["mat_hero_accents"])

    context["hand_tree_spots"].extend(
        (x, y, 1, (s, s), i % 4) for i, (x, y) in enumerate(MARKED_TREES) for s in (0.95 + 0.09 * (i % 4),))

    x0, x1, y0, y1 = PLAY
    play_trees = [(-121.0, -143.5, 1, 1.35, 1), (-103.5, -165.0, 1, 1.45, 2), (-113.0, -155.0, 1, 1.2, 0)]
    play_trees += [(x0 - 0.2 + 3.6 * k, y0 - 1.8, 1, 1.55 + 0.1 * (k % 3), 1) for k in range(7)]  # tall screen behind
    play_trees += [(x0 - 1.6, y0 + 2.0 + 4.6 * k, 1, 1.45, 2) for k in range(5)]
    context.setdefault("tree_zones", []).append({
        "ring": [(x0 - 2.5, y0 - 3.0), (x1 + 1.0, y0 - 3.0), (x1 + 1.0, y1 + 1.0), (x0 - 2.5, y1 + 1.0)],
        "trees": play_trees,
        "clear_lines": [
            ([(GATE_X, GH_WALL_Y[0]), (GATE_X, GH_WALL_Y[1])], 2.2),
            ([(CAR_SHED[0], CAR_SHED[1] - 12.0), (CAR_SHED[0] - 1.2, CAR_SHED[1] + 16.0)], 4.6),
            ([(OFFICE[0] - 1.0, OFFICE[1] - 3.0), (OFFICE[0] - 1.0, OFFICE[1] + 3.0)], 5.2),
            ([(WORKS[0], WORKS[1] - 2.0), (WORKS[0], WORKS[1] + 2.0)], 8.0),
            (list(NET_FENCE), 1.6),
            (list(STONE_WALL), 1.6),
            (list(COMPOUND_WALL), 1.8),
        ],
    })
    print(f"  Guest House route: playground, gate wall, car shed, office, fences and {len(MARKED_TREES)} marked trees")
