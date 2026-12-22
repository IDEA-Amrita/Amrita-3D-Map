"""Small outdoor building blocks shared by the ground heroes: draped paving, kerbs, low walls, lamp posts, signs.

Works in any building-aligned (u, v) frame given by `to_xy`. Colours are written as they should look on the map.
"""

from __future__ import annotations

import copy
import math
from typing import Any, Callable

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from shapely.geometry import LineString, Polygon, box

from .facade_kit import Kit, along_segment
from .geom_helpers import as_seen, srgb_hex_to_linear_rgba

LIFT_M = 0.29  # just above the road's kerbs, so paving opens onto the road
ASPHALT = srgb_hex_to_linear_rgba("#9EA4AB")  # same as build_scene's roads


def seen(hex_color: str) -> Any:
    return srgb_hex_to_linear_rgba(as_seen(hex_color))


class Site:
    def __init__(self, terrain: Any, to_xy: Callable[[float, float], tuple[float, float]]) -> None:
        self.bm = bmesh.new()
        self.kit = Kit(self.bm, self.bm.loops.layers.color.new("Color"), None, None, to_xy=to_xy)
        self.terrain, self.to_xy = terrain, to_xy

    def at(self, to_xy: Callable[[float, float], tuple[float, float]]) -> Site:
        """Same mesh, another frame."""
        other = copy.copy(self)
        other.kit, other.to_xy = copy.copy(self.kit), to_xy
        other.kit.to_xy = to_xy
        return other

    def ground(self, u: float, v: float) -> float:
        return self.terrain.sample(*self.to_xy(u, v))

    def sheet(self, outline: Polygon, lift: float, rgba: Any, cell: float = 3.0) -> None:
        """Flat-shaded surface that follows the ground, cut into `cell` squares."""
        if outline.is_empty:
            return
        u0, v0, u1, v1 = outline.bounds
        for i in range(math.ceil((u1 - u0) / cell)):
            for j in range(math.ceil((v1 - v0) / cell)):
                piece = outline.intersection(box(u0 + i * cell, v0 + j * cell, u0 + (i + 1) * cell, v0 + (j + 1) * cell))
                for part in getattr(piece, "geoms", [piece]):
                    if part.geom_type != "Polygon" or part.area < 0.02:
                        continue
                    ring = list(part.exterior.coords)[:-1]
                    if not part.exterior.is_ccw:
                        ring.reverse()
                    self._fan(ring, lift, rgba)

    def chequer(self, outline: Polygon, lift: float, a: Any, b: Any, cell: float) -> None:
        """Paving in two alternating colours."""
        u0, v0, u1, v1 = outline.bounds
        for i in range(math.ceil((u1 - u0) / cell)):
            for j in range(math.ceil((v1 - v0) / cell)):
                square = box(u0 + i * cell, v0 + j * cell, u0 + (i + 1) * cell, v0 + (j + 1) * cell)
                self.sheet(outline.intersection(square), lift, a if (i + j) % 2 else b, cell=cell)

    def _fan(self, ring: list, lift: float, rgba: Any) -> None:
        for tri in tessellate_polygon([[Vector((u, v, 0.0)) for u, v in ring]]):
            a, b, c = (ring[i] for i in tri)
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
                b, c = c, b
            self.kit.tri([(u, v, self.ground(u, v) + lift) for u, v in (a, b, c)], rgba)

    def kerb(self, line: tuple, base: float = 0.02, height: float = 0.5, block: float = 1.5) -> None:
        """Low black-and-white kerb stones along a line."""
        path = LineString(line)
        count = max(1, round(path.length / block))
        for i in range(count):
            (a, b) = (path.interpolate(path.length * t).coords[0] for t in (i / count, (i + 1) / count))
            self.wall(a, b, base, height, 0.15, seen("#33353A" if i % 2 else "#E4E1D8"))

    def wall(self, a: Any, b: Any, base: float, height: float, half: float, rgba: Any, top: Any = None) -> None:
        """Straight low wall a->b between `base` and `height` above the ground."""
        length = math.dist(a, b)
        right = [along_segment(a, b, d, half) for d in (0.0, length)]
        left = [along_segment(a, b, d, -half) for d in (0.0, length)]
        g = [self.ground(*a), self.ground(*b)]
        lo, hi = [z + base for z in g], [z + height for z in g]
        k = self.kit
        k.quad([(*right[0], lo[0]), (*right[1], lo[1]), (*right[1], hi[1]), (*right[0], hi[0])], rgba)
        k.quad([(*left[1], lo[1]), (*left[0], lo[0]), (*left[0], hi[0]), (*left[1], hi[1])], rgba)
        k.quad([(*right[0], hi[0]), (*right[1], hi[1]), (*left[1], hi[1]), (*left[0], hi[0])], top or rgba)
        for p, q, i in ((left[0], right[0], 0), (right[1], left[1], 1)):
            k.quad([(*p, lo[i]), (*q, lo[i]), (*q, hi[i]), (*p, hi[i])], rgba)

    def lamp(self, u: float, v: float, z: float) -> None:
        """Bronze post with a flared white lantern on a salmon and white pedestal."""
        k = self.kit

        def block(h: float, z0: float, z1: float, rgb: str) -> None:
            k.box((u - h, u + h, v - h, v + h), z + z0, z + z1, seen(rgb))
        block(0.36, -0.3, 0.7, "#E4E1D8")
        block(0.42, 0.7, 0.8, "#E4E1D8")
        block(0.27, 0.8, 1.05, "#C98A72")
        block(0.08, 1.05, 3.9, "#8A6B3A")
        block(0.13, 2.2, 2.32, "#8A6B3A")
        k.frustum_roof((u - 0.12, u + 0.12, v - 0.12, v + 0.12), (u - 0.34, u + 0.34, v - 0.34, v + 0.34),
                       z + 3.9, z + 4.35, seen("#EFE6CC"))
        k.pyramid((u - 0.38, u + 0.38, v - 0.38, v + 0.38), z + 4.35, z + 4.62, seen("#3A3A40"))

    def box(self, u: float, v: float, hu: float, hv: float, z0: float, z1: float, rgba: Any, top: Any = None) -> None:
        self.kit.box((u - hu, u + hu, v - hv, v + hv), z0, z1, rgba, top)

    def drum(self, u: float, v: float, z0: float, z1: float, r0: float, r1: float, sides: int, rgba: Any,
             top: Any = None) -> None:
        """Tapered round drum; `top` closes it."""
        ring = [(math.cos(math.tau * i / sides), math.sin(math.tau * i / sides)) for i in range(sides)]
        for (ca, sa), (cb, sb) in zip(ring, ring[1:] + ring[:1]):
            self.kit.quad([(u + r0 * ca, v + r0 * sa, z0), (u + r0 * cb, v + r0 * sb, z0),
                           (u + r1 * cb, v + r1 * sb, z1), (u + r1 * ca, v + r1 * sa, z1)], rgba)
            if top is not None:
                self.kit.tri([(u, v, z1), (u + r1 * ca, v + r1 * sa, z1), (u + r1 * cb, v + r1 * sb, z1)], top)

    def rod(self, a: tuple[float, float, float], b: tuple[float, float, float], r: float, rgba: Any) -> None:
        """Thin three-sided bar between two points."""
        p, q = Vector(a), Vector(b)
        d = (q - p).normalized()
        side = d.cross(Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))).normalized()
        up = side.cross(d)
        off = [side * math.cos(t) * r + up * math.sin(t) * r for t in (0.5, 0.5 + math.tau / 3, 0.5 + 2 * math.tau / 3)]
        for o0, o1 in zip(off, off[1:] + off[:1]):
            pts = [tuple(p + o0), tuple(q + o0), tuple(q + o1), tuple(p + o1)]
            self.kit.quad(pts, rgba)

    def car(self, u: float, v: float, z: float, hex_color: str) -> None:
        """Parked hatchback, nose to -v."""
        k, body, dark, glass = self.kit, seen(hex_color), seen("#1B1C1F"), seen("#39424A")
        k.box((u - 0.78, u + 0.78, v - 1.45, v + 1.5), z, z + 0.4, dark)  # tyres
        k.box((u - 0.83, u + 0.83, v - 1.9, v + 1.9), z + 0.3, z + 0.88, body)
        k.frustum_roof((u - 0.79, u + 0.79, v - 1.05, v + 1.82), (u - 0.62, u + 0.62, v - 0.35, v + 1.5), z + 0.88, z + 1.44, glass)
        k.box((u - 0.63, u + 0.63, v - 0.36, v + 1.51), z + 1.44, z + 1.5, body)

    def bike(self, u: float, v: float, z: float, hex_color: str) -> None:
        """Parked two-wheeler, front wheel to -v."""
        k, dark = self.kit, seen("#24262B")
        for dv in (-0.62, 0.6):
            k.box((u - 0.06, u + 0.06, v + dv - 0.28, v + dv + 0.28), z, z + 0.56, dark)
        k.box((u - 0.13, u + 0.13, v - 0.45, v + 0.35), z + 0.35, z + 0.78, seen(hex_color))
        k.box((u - 0.12, u + 0.12, v + 0.0, v + 0.85), z + 0.78, z + 0.88, dark)
        k.box((u - 0.34, u + 0.34, v - 0.52, v - 0.45), z + 0.98, z + 1.04, dark)

    def finish(self, name: str, material: Any) -> int:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(material)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
        return len(mesh.polygons)
