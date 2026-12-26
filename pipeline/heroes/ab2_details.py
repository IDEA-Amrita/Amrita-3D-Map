"""AB-2 and its surroundings, dressed from the December 2026 site photos.

Spine courtyard (X railings, stone channel, benches, multi-stem palms), the lane under the sky bridge,
parked vehicles in the courts, the rain-water pools and front garden by the Nataraja fountain, the dish
and sign at the west gate, and the Central Library's tiled porch verandahs. Positions are in the
`campus_frame` (u east, v north).
"""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy

from campus_frame import rect_uv, ring_to_xy, uv_to_xy
from heroes.guest_house_garden import _araucaria_pine, _heritage_lamp_post  # noqa: PLC2701
from hero_models import ab2_hero
from hero_models.facade_kit import Kit, Rect, along_segment, color
from hero_models.geom_helpers import as_seen, srgb_hex_to_linear_rgba
from hero_models.lettering import draw_text
from water_colours import WATER_HEX

CORAL, BLACK = "#E0A78D", "#141519"
PAVED_LIFT_M, AVENUE_LIFT_M = 0.25, 0.33
CAR_COLOURS = ("#B9BDC2", "#B4342C", "#24272D", "#ECEBE6", "#34507F", "#8E9298")
BIKE_COLOURS = ("#23262B", "#A33029", "#2A4C8C", "#1F1F1F")


def _c(value: str) -> tuple[float, float, float, float]:
    return srgb_hex_to_linear_rgba(value)


class _Site:
    def __init__(self, context: dict[str, Any]) -> None:
        self.context = context
        self.terrain = context["terrain"]
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Color")
        self.kit = Kit(self.bm, self.col, None, None)
        self.rng = random.Random("ab2-details")

    def z(self, u: float, v: float) -> float:
        return self.terrain.sample(*uv_to_xy(u, v))

    def box(self, rect: Rect, z0: float, z1: float, wall: str, top: str | None = None) -> None:
        self.kit.box(rect, z0, z1, _c(wall), _c(top or wall))

    def clear(self, rect: Rect) -> None:
        """No tree may stand here. Applied after scattering, so trees elsewhere keep their places."""
        ring = ring_to_xy(rect_uv(*rect))
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        self.context["tree_clear_rects"].append((min(xs), min(ys), max(xs), max(ys)))

    def both_sides(self, pts: list[tuple[float, float, float]], rgba) -> None:
        self.kit.tri(pts, rgba)
        self.kit.tri([(u, v, z - 0.015) for u, v, z in pts[::-1]], rgba)

    # -- verandah dressing ---------------------------------------------------------
    def railings(self, a: tuple[float, float], b: tuple[float, float], z_floor: float, floors: int, step: float) -> None:
        """Coral slab edges and black X-braced railings over an open corridor face a->b (outward to the right)."""
        length = math.dist(a, b)
        bays = max(1, int(round(length / 2.0)))
        for i in range(floors):
            za = z_floor + i * step
            low, high = za + 0.14, za + 1.05
            self.kit.strip(a, b, 0.0, length, za - 0.12, za + 0.06, _c("#EDE9DF" if i == 0 else CORAL), proud=0.11)
            for z in (low, high - 0.07):
                self.kit.strip(a, b, 0.0, length, z, z + 0.07, _c(BLACK), proud=0.14)
            for k in range(bays + 1):
                d = min(length - 0.04, max(0.04, length * k / bays))
                self.kit.strip(a, b, d - 0.035, d + 0.035, low, high, _c(BLACK), proud=0.14)
            for k in range(bays):
                d0, d1 = length * k / bays, length * (k + 1) / bays
                for start, end in ((d0, d1 - 0.07), (d1 - 0.07, d0)):
                    self.kit.quad([(*along_segment(a, b, start, 0.13), low), (*along_segment(a, b, start + 0.07, 0.13), low),
                                   (*along_segment(a, b, end + 0.07, 0.13), high), (*along_segment(a, b, end, 0.13), high)],
                                  _c(BLACK))

    # -- planting and furniture ----------------------------------------------------
    def palm_clump(self, u: float, v: float, z0: float, stems: int = 6) -> None:
        """Slender multi-stem palm, as in the spine courtyard."""
        for k in range(stems):
            angle = math.tau * k / stems + self.rng.uniform(-0.3, 0.3)
            lean = self.rng.uniform(0.5, 1.4)
            height = self.rng.uniform(5.5, 8.5)
            du, dv = math.cos(angle), math.sin(angle)
            foot = (u + du * 0.18, v + dv * 0.18)
            head = (u + du * min(lean, 0.95), v + dv * lean)
            sides = [(math.cos(math.tau * i / 3) * 0.055, math.sin(math.tau * i / 3) * 0.055) for i in range(3)]
            for (ax, ay), (bx, by) in zip(sides, sides[1:] + sides[:1]):
                self.kit.quad([(foot[0] + ax, foot[1] + ay, z0), (foot[0] + bx, foot[1] + by, z0),
                               (head[0] + bx, head[1] + by, z0 + height), (head[0] + ax, head[1] + ay, z0 + height)],
                              _c("#7C7256"))
            top = (head[0], head[1], z0 + height)
            for j in range(5):
                spread = math.tau * j / 5 + angle
                fu, fv = math.cos(spread), math.sin(spread)
                mid = (head[0] + fu * 0.55, head[1] + fv * 0.55, z0 + height + 0.35)
                tip = (head[0] + fu * 1.15, head[1] + fv * 1.15, z0 + height - 0.3)
                left = (mid[0] - fv * 0.22, mid[1] + fu * 0.22, mid[2] - 0.08)
                right = (mid[0] + fv * 0.22, mid[1] - fu * 0.22, mid[2] - 0.08)
                leaf = _c("#5E8F3A" if (j + k) % 2 else "#73A244")
                self.both_sides([top, left, tip], leaf)
                self.both_sides([top, tip, right], leaf)

    def shrub(self, u: float, v: float, z0: float, size: float) -> None:
        peak = (u, v, z0 + size * 1.5)
        ring = [(u + size * math.cos(math.tau * i / 5), v + size * math.sin(math.tau * i / 5), z0 + size * 0.55)
                for i in range(5)]
        for i, a in enumerate(ring):
            b = ring[(i + 1) % 5]
            self.kit.tri([a, b, peak], _c("#4F8A38"))
            self.kit.tri([(u, v, z0), b, a], _c("#3C6E2C"))

    def bench(self, u: float, v: float, z0: float, along_u: bool) -> None:
        hu, hv = (0.8, 0.24) if along_u else (0.24, 0.8)
        for s in (-0.55, 0.55):
            du, dv = (s, 0.0) if along_u else (0.0, s)
            self.box((u + du - 0.1, u + du + 0.1, v + dv - 0.1, v + dv + 0.1), z0, z0 + 0.42, "#8D877D")
        self.box((u - hu, u + hu, v - hv, v + hv), z0 + 0.42, z0 + 0.56, "#B9B3A8", "#CBC6BB")

    # -- vehicles ------------------------------------------------------------------
    def car(self, u: float, v: float, facing: int, colour: str) -> None:
        """Hatchback parked across the court, nose towards `facing` (+1 north, -1 south)."""
        z0 = self.z(u, v) + (AVENUE_LIFT_M if v > 50 else PAVED_LIFT_M)
        for du in (-0.8, 0.8):
            for dv in (-1.25, 1.25):
                self.box((u + du - 0.09, u + du + 0.09, v + dv - 0.3, v + dv + 0.3), z0, z0 + 0.5, "#17181B")
        self.box((u - 0.86, u + 0.86, v - 1.9, v + 1.9), z0 + 0.26, z0 + 0.88, colour)
        mid = v - 0.3 * facing
        front, back = (1.25, 1.15) if facing > 0 else (1.15, 1.25)
        low = [(u - 0.82, mid - back), (u + 0.82, mid - back), (u + 0.82, mid + front), (u - 0.82, mid + front)]
        high = [(u - 0.68, mid - 0.78), (u + 0.68, mid - 0.78), (u + 0.68, mid + 0.7), (u - 0.68, mid + 0.7)]
        z1, z2 = z0 + 0.88, z0 + 1.46
        for k in range(4):
            n = (k + 1) % 4
            self.kit.quad([(*low[k], z1), (*low[n], z1), (*high[n], z2), (*high[k], z2)], _c("#31465A"))
        self.kit.quad([(*pt, z2) for pt in high], _c(colour))

    def two_wheeler(self, u: float, v: float, colour: str, lift: float = PAVED_LIFT_M) -> None:
        z0 = self.z(u, v) + lift
        for dv in (-0.62, 0.62):
            self.box((u - 0.06, u + 0.06, v + dv - 0.28, v + dv + 0.28), z0, z0 + 0.56, "#17181B")
        self.box((u - 0.17, u + 0.17, v - 0.55, v + 0.45), z0 + 0.34, z0 + 0.72, colour)
        self.box((u - 0.34, u + 0.34, v + 0.42, v + 0.52), z0 + 0.92, z0 + 1.0, "#3A3D42")

    def bicycle(self, u: float, v: float, colour: str) -> None:
        z0 = self.z(u, v) + PAVED_LIFT_M
        for dv in (-0.55, 0.55):
            rim = [(u, v + dv + 0.34 * math.cos(math.tau * i / 8), z0 + 0.36 + 0.34 * math.sin(math.tau * i / 8))
                   for i in range(8)]
            hub = (u, v + dv, z0 + 0.36)
            for i, p in enumerate(rim):
                q = rim[(i + 1) % 8]
                inner = [(u, hub[1] + (x[1] - hub[1]) * 0.78, hub[2] + (x[2] - hub[2]) * 0.78) for x in (p, q)]
                self.both_sides([p, q, inner[1]], _c("#1B1C1F"))
                self.both_sides([p, inner[1], inner[0]], _c("#1B1C1F"))
        self.box((u - 0.03, u + 0.03, v - 0.55, v + 0.55), z0 + 0.58, z0 + 0.66, colour)
        self.box((u - 0.03, u + 0.03, v - 0.2, v - 0.12), z0 + 0.36, z0 + 0.9, colour)
        self.box((u - 0.26, u + 0.26, v + 0.46, v + 0.52), z0 + 0.86, z0 + 0.92, "#2F3237")

    def finish(self) -> None:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("STATIC_Ab2Details")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(self.context["mat_body"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))


def _spine_courtyard(site: _Site) -> None:
    z_corridor = ab2_hero._group_levels(site.terrain)["south"][1]  # noqa: SLF001
    z_floor = ab2_hero.south_ground(site.terrain)
    portal_step = ab2_hero.FLOOR_STEP_M + ab2_hero.PORTAL_EXTRA_M / 4.0
    for a, b, step in (((-43.0, -32.0), (-43.0, 2.0), ab2_hero.FLOOR_STEP_M), ((-36.0, 2.0), (-36.0, -32.0), ab2_hero.FLOOR_STEP_M),
                       ((-43.0, 2.0), (-36.0, 2.0), ab2_hero.FLOOR_STEP_M), ((-36.0, -34.0), (-43.0, -34.0), portal_step)):
        site.railings(a, b, z_corridor, 4, step)
    # dark palms banked against the entrance hall
    site.box((-42.7, -36.3, -33.6, -32.7), z_floor, z_floor + 2.0, "#33582F", "#4A7A3E")
    for k in range(7):
        site.shrub(-42.2 + k * 0.92, -32.9, z_floor + 0.9, 0.75)
    for v in (-24.5, -11.0, -3.0):  # small stone weirs across the dry channel
        site.box((-40.2, -38.8, v - 0.15, v + 0.15), z_floor, z_floor + 0.2, "#77736B", "#9A958B")
    for v in (-24.0, -8.0):
        for u in (-42.0, -37.0):
            site.bench(u, v, z_floor + 0.1, along_u=False)
    for v in (-28.5, -5.0):
        for u in (-42.1, -36.9):
            site.palm_clump(u, v, z_floor + 0.05)
    for v in (-29.0, -3.5):  # the clumps replace the single palms that stood here
        for u in (-41.8, -37.2):
            site.clear((u - 0.6, u + 0.6, v - 0.6, v + 0.6))


def _lane(site: _Site) -> None:
    """The lane between AB-2's east wing and the library, under the sky bridge."""
    z_floor = ab2_hero._group_levels(site.terrain)["south"][1]  # noqa: SLF001
    site.railings((9.3, -24.5), (9.3, 2.0), z_floor, 4, ab2_hero.FLOOR_STEP_M)
    for v0 in (-22.5, -16.5, -10.5, -4.5):  # coral planter boxes along AB-2's foot
        z = site.z(9.7, v0 + 2.5)
        site.box((9.38, 9.98, v0, v0 + 5.0), z - 0.1, z + 0.55, CORAL, "#6E5844")
        for k in range(5):
            site.shrub(9.68, v0 + 0.6 + k * 0.95, z + 0.45, 0.34)
    for v0 in (-6.0, -1.0, 4.0):  # stone planter wall and weeds on the library side
        z = site.z(15.4, v0 + 2.5)
        site.box((15.15, 15.55, v0, v0 + 4.8), z - 0.2, z + 0.7, "#8D877C", "#A8A296")
        for k in range(4):
            site.shrub(15.75, v0 + 0.7 + k * 1.15, z + 0.3, 0.42)
    z = site.z(16.4, -1.0)  # green shade net slung off the library wall
    site.kit.quad([(16.75, -6.0, z + 3.3), (16.75, 4.0, z + 3.3), (15.5, 4.0, z + 1.9), (15.5, -6.0, z + 1.9)],
                  _c("#2F5A45"))
    site.kit.quad([(15.5, -6.0, z + 1.86), (15.5, 4.0, z + 1.86), (16.75, 4.0, z + 3.26), (16.75, -6.0, z + 3.26)],
                  _c("#244636"))
    z = site.z(15.6, -11.0)  # red sheet canopy at the foot of the wall
    site.kit.quad([(14.2, -13.5, z + 2.35), (16.8, -13.5, z + 2.75), (16.8, -8.5, z + 2.75), (14.2, -8.5, z + 2.35)], _c("#B9685C"))
    site.kit.quad([(14.2, -8.5, z + 2.31), (16.8, -8.5, z + 2.71), (16.8, -13.5, z + 2.71), (14.2, -13.5, z + 2.31)], _c("#7E4A42"))
    site.box((14.18, 14.26, -13.5, -8.5), z + 2.2, z + 2.38, "#A9564B")
    for v in (-13.3, -8.7):
        site.box((14.25, 14.35, v - 0.05, v + 0.05), z - 0.2, z + 2.3, "#8E8A84")
    z = site.z(15.4, 29.5)  # cream porch with a tile roof on the library's west side
    site.box((15.7, 18.1, 27.4, 31.4), z - 0.6, z + 2.7, "#EFE4D4")
    site.box((15.62, 15.7, 28.4, 30.4), z + 0.1, z + 2.2, "#7A5A4A")
    site.kit.quad([(14.9, 27.0, z + 2.55), (14.9, 31.8, z + 2.55), (18.1, 31.8, z + 3.5), (18.1, 27.0, z + 3.5)][::-1], color("library_tile"))
    site.kit.quad([(14.9, 27.0, z + 2.5), (14.9, 31.8, z + 2.5), (18.1, 31.8, z + 3.45), (18.1, 27.0, z + 3.45)], _c("#EFE4D4"))
    for v, flip in ((27.4, 1), (31.4, -1)):
        site.kit.tri([(15.7, v, z + 2.7), (18.1, v, z + 2.7), (18.1, v, z + 3.45)][::flip], _c("#EFE4D4"))
    for u, v, height in ((15.7, -19.0, 13.0), (16.2, -27.5, 11.0)):
        x, y = uv_to_xy(u, v)
        _araucaria_pine(site.bm, site.col, x, y, site.z(u, v), height)
        site.clear((u - 1.5, u + 1.5, v - 1.5, v + 1.5))


def _parking(site: _Site) -> None:
    pick = site.rng.choice
    for u in (-28.0, -25.0, -19.0, -16.0, -13.0, -7.0):  # court north of the east block
        site.car(u, 15.6, 1 if u % 2 else -1, pick(CAR_COLOURS))
    for k in range(7):
        site.bicycle(-6.0 + k * 0.62, 28.2, pick(("#20242A", "#2E7D7A", "#8C2F2A")))
    for u in (20.0, 23.0, 26.0, 32.0, 35.0, 41.0, 44.0, 47.0, 59.0, 62.0, 68.0):  # library side of the avenue
        site.car(u, 57.6, -1, pick(CAR_COLOURS))
    for k in range(34):  # two-wheelers along AB-2's north steps
        if k % 9 != 8:
            site.two_wheeler(12.5 + k * 0.85, 68.7, pick(BIKE_COLOURS), AVENUE_LIFT_M)


def _pool(site: _Site, u: float, v: float, radius: float) -> None:
    """Shallow rain-water pool with its yellow rim."""
    z = site.z(u, v)
    n = 20

    def ring(r: float) -> list[tuple[float, float]]:
        return [(u + r * math.cos(math.tau * i / n), v + r * math.sin(math.tau * i / n)) for i in range(n)]

    outer, inner = ring(radius), ring(radius - 0.34)
    gold, lip = _c("#C89A35"), _c("#DDB452")
    for i in range(n):
        j = (i + 1) % n
        site.kit.quad([(*outer[i], z - 0.1), (*outer[j], z - 0.1), (*outer[j], z + 0.44), (*outer[i], z + 0.44)], gold)
        site.kit.quad([(*outer[i], z + 0.44), (*outer[j], z + 0.44), (*inner[j], z + 0.44), (*inner[i], z + 0.44)], lip)
        site.kit.quad([(*inner[j], z + 0.2), (*inner[i], z + 0.2), (*inner[i], z + 0.44), (*inner[j], z + 0.44)], gold)
        site.kit.tri([(u, v, z + 0.3), (*inner[i], z + 0.3), (*inner[j], z + 0.3)], _c(WATER_HEX["stream"]))
    site.clear((u - radius - 1.0, u + radius + 1.0, v - radius - 1.0, v + radius + 1.0))


def _front_garden(site: _Site) -> None:
    _pool(site, -59.5, -83.0, 3.8)
    _pool(site, -55.0, -93.5, 3.0)
    # blue rain-water harvesting board beside the pools, read from the road to the west
    z = site.z(-66.0, -86.0)
    for v in (-87.5, -84.5):
        site.box((-66.06, -65.94, v - 0.06, v + 0.06), z - 0.2, z + 2.0, "#C9CCCF")
    site.box((-66.02, -65.94, -87.9, -84.1), z + 1.9, z + 3.3, "#1F4FA8")
    a, b = (-66.02, -84.1), (-66.02, -87.9)
    draw_text(site.kit, a, b, "rain_title", 1.9, z + 2.72, 0.3, 3.5, _c("#F4F3EE"), proud=0.02)
    draw_text(site.kit, a, b, "rain_sub", 1.9, z + 2.22, 0.24, 3.2, _c("#F4F3EE"), proud=0.02)
    site.clear((-68.0, -63.0, -89.0, -83.0))

    # low stone wall, paved strip and benches along AB-2's east front lawn
    for k in range(7):
        u0 = -25.0 + k * 4.0
        z = site.z(u0 + 2.0, -60.3)
        site.box((u0, u0 + 3.7, -60.5, -60.1), z - 0.2, z + 0.55, "#77726A", "#96918A")
    for u in (-22.0, -17.0, -12.0, -7.0, -2.0):
        site.bench(u, -54.6, site.z(u, -54.6), along_u=True)
    for u, v in ((-25.5, -56.5), (-4.5, -56.5), (-47.0, -74.5), (-28.0, -74.5), (41.0, -19.5), (59.0, -19.5)):
        x, y = uv_to_xy(u, v)
        _heritage_lamp_post(site.bm, site.col, x, y, site.z(u, v))


def _corridor_foot(site: _Site) -> None:
    """Steps and a planter of spiky dracaenas along the open corridor on the lane, and palm clumps on the avenue."""
    face = ab2_hero.EAST_CORRIDOR[1]
    z_floor = ab2_hero._group_levels(site.terrain)["north"][1]  # noqa: SLF001
    z = site.z(face + 1.0, 42.0)
    count = max(2, round((z_floor - z) / 0.2))
    for i in range(count):
        out = 0.34 * (count - i)
        site.box((face, face + out, 40.6, 43.4), z - 0.2, z + (z_floor - z) * (i + 1) / count, "#CFC9BF", "#DDD8CE")
    for v0, v1 in ((44.0, 60.8), (67.2, 71.0)):
        z = site.z(face + 0.6, (v0 + v1) / 2.0)
        site.box((face, face + 0.95, v0, v1), z - 0.5, z + 0.6, "#E3D3C0", "#6E5844")
        n = round((v1 - v0) / 1.3)
        for k in range(n):
            v = v0 + (k + 0.5) * (v1 - v0) / n
            size = site.rng.uniform(0.75, 1.05)
            for j in range(6):
                angle = math.tau * j / 6 + k
                du, dv = math.cos(angle), math.sin(angle)
                site.both_sides([(face + 0.5 - dv * 0.09, v + du * 0.09, z + 0.55), (face + 0.5 + dv * 0.09, v - du * 0.09, z + 0.55),
                                 (face + 0.5 + du * 0.6 * size, v + dv * 0.6 * size, z + 0.7 + size * (0.75 if j % 2 else 1.15))],
                                _c("#8FA06A" if k % 3 else "#A07A78"))
    for u in (20.5, 37.5, 55.0, 71.5):
        site.palm_clump(u, 71.0, site.z(u, 71.0) + 0.45, stems=5)
    ground = ab2_hero.south_ground(site.terrain) - 0.15
    for u in (-46.9, -30.6):  # either side of the entrance steps
        site.palm_clump(u, -58.6 if u < -40 else -57.4, ground, stems=5)


def _west_gate(site: _Site) -> None:
    """Satellite dish in front of AB-2's west end and the No Entry board on the front road."""
    u, v = -85.5, -55.5
    z = site.z(u, v)
    n, radius, depth, tilt = 16, 2.9, 0.8, math.radians(24.0)
    site.kit.quad([(u - 0.45, v - 0.45, z - 0.2), (u + 0.45, v - 0.45, z - 0.2), (u + 0.45, v + 0.45, z - 0.2),
                   (u - 0.45, v + 0.45, z - 0.2)][::-1], _c("#8E8F8B"))
    site.box((u - 0.3, u + 0.3, v - 0.3, v + 0.3), z - 0.2, z + 3.0, "#B7B8B4")
    axis = (0.0, -math.sin(tilt), math.cos(tilt))  # faces up and a little south
    up = (0.0, math.cos(tilt), math.sin(tilt))
    centre = (u, v - 0.1, z + 3.7)

    def point(angle: float, r: float, d: float) -> tuple[float, float, float]:
        cu, cv = r * math.cos(angle), r * math.sin(angle)
        return (centre[0] + cu + axis[0] * d, centre[1] + up[1] * cv + axis[1] * d, centre[2] + up[2] * cv + axis[2] * d)

    for i in range(n):
        a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
        face = [centre, point(a0, radius, depth), point(a1, radius, depth)]
        site.kit.tri(face, _c("#DEDDD6"))
        site.kit.tri([(a, b - axis[1] * 0.08, c - axis[2] * 0.08) for a, b, c in face[::-1]], _c("#A6A59E"))
        lip = [point(a0, radius, depth), point(a1, radius, depth), point(a1, radius + 0.16, depth + 0.06),
               point(a0, radius + 0.16, depth + 0.06)]
        site.kit.quad(lip, _c("#B9B8B1"))
        if i % 2 == 0:  # open struts carrying the dish from the top of its post
            foot = (u, v, z + 2.6)
            rim = point(a0, radius * 0.72, depth * 0.5)
            site.both_sides([rim, (rim[0] + 0.1, rim[1], rim[2]), foot], _c("#D2D1CA"))
    feed = point(0.0, 0.0, 2.6)
    for angle in (math.radians(90), math.radians(210), math.radians(330)):
        rim = point(angle, radius, depth)
        site.both_sides([rim, (rim[0] + 0.09, rim[1], rim[2]), feed], _c("#8E908C"))
    site.box((feed[0] - 0.2, feed[0] + 0.2, feed[1] - 0.2, feed[1] + 0.2), feed[2] - 0.2, feed[2] + 0.2, "#C9CAC6")
    site.clear((u - 3.0, u + 3.0, v - 3.0, v + 3.0))

    z = site.z(-93.5, -61.0)
    for du in (-0.9, 0.9):
        site.box((-93.5 + du - 0.05, -93.5 + du + 0.05, -61.05, -60.95), z - 0.2, z + 1.0, "#B9BCBE")
    site.box((-94.7, -92.3, -61.04, -60.96), z + 0.85, z + 1.55, "#F1EFEA")
    draw_text(site.kit, (-94.7, -61.04), (-92.3, -61.04), "no_entry", 1.2, z + 1.04, 0.32, 2.1, _c("#B3231C"), proud=0.02)


def _porch_paving(site: _Site) -> None:
    """Grey granite flags with black joints under the porch, carried across the drive."""
    u0, u1, v0, v1 = ab2_hero.SOUTH_PORCH
    v1 -= 2.0
    nu, nv = 9, 7
    du, dv = (u1 - u0) / nu, (v1 - v0) / nv

    def lay(a0: float, a1: float, b0: float, b1: float, lift: float, rgba) -> None:
        site.kit.quad([(u, v, site.z(u, v) + lift) for u, v in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))], rgba)

    for i in range(3):
        for j in range(2):
            lay(u0 + (u1 - u0) * i / 3, u0 + (u1 - u0) * (i + 1) / 3, v0 + (v1 - v0) * j / 2, v0 + (v1 - v0) * (j + 1) / 2,
                0.27, _c(as_seen("#2B2C2E")))
    for i in range(nu):
        for j in range(nv):
            lay(u0 + i * du + 0.06, u0 + (i + 1) * du - 0.06, v0 + j * dv + 0.06, v0 + (j + 1) * dv - 0.06, 0.32,
                _c(as_seen("#8F918D" if (i + j) % 2 else "#868884")))


def build_hero(context: dict[str, Any]) -> None:
    site = _Site(context)
    _porch_paving(site)
    _spine_courtyard(site)
    _lane(site)
    _corridor_foot(site)
    _parking(site)
    _front_garden(site)
    _west_gate(site)
    site.finish()
