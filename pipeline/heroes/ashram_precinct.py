"""Amrita Ashram / Gargi East / Store Shortcut Precinct (Amrita Coimbatore).

Replaces the conflicting OSM grey footway (`way/531088211`) and stray curved asphalt road with:
  1. Compacted sandy-ochre `Amrita Ashram Rd` from the north AB-2/ASB road past Ashram Office to a
     fork east of `Amrita Ashram` (Campus Temple), splitting cleanly into:
       - South branch down to Guest House Rd (completely clear of the Temple compound).
       - East-Southeast `Store Shortcut` trail past the Coconut Store to the pedestrian footbridge.
       - North-east dirt spur & staging clearing with small utility enclosure.
  2. `bridge for walking only`: concrete pedestrian footbridge with galvanized steel pipe handrails
     spanning the storm-drain channel onto the west sidewalk of `Amrita Univ main Rd`.
  3. Sunken concrete rainwater harvesting sump north of the Gargi basketball court (replacing the
     mis-detected `overture/a7905bc9-634` building footprint).
  4. Small rustic thatched ashram kutir hut tucked beside `Amrita Ashram Rd`.
  5. Collision-checked Ettimadai woodland & palm canopy (`0` GLB tris via `trees.json`), strictly
     clear of roads, clearings, buildings, the basketball court, and the water sump.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from hero_models.geom_helpers import (
    add_box_vc,
    add_gabled_roof_vc,
    add_quad_vc,
    local_to_world_2d,
    srgb_hex_to_linear_rgba,
)
from water_colours import WATER_HEX

DIRT_ROAD_HEX = "#C6A782"
DIRT_EDGE_HEX = "#B3936F"
DRAIN_DARK_HEX = "#4E473D"
CONCRETE_HEX = "#BDB8AE"
COPING_HEX = "#C7C2B8"
WATER_DARK_HEX = WATER_HEX["pond_deep"]
RAIL_STEEL_HEX = "#8A939B"
STAGING_WALL_HEX = "#EAE5DC"
STAGING_ROOF_HEX = "#B8BEC4"
KUTIR_WALL_HEX = "#D8CBB8"
KUTIR_THATCH_HEX = "#8E7758"

ASHRAM_NORTH_PTS = [
    (33.5, 132.5), (40.5, 117.0), (45.5, 102.0), (47.5, 86.0),
    (48.5, 64.0), (51.5, 22.0), (55.0, -10.0), (60.0, -38.0), (66.0, -56.0),
]
ASHRAM_NORTH_SPUR_PTS = [(45.5, 103.5), (65.0, 103.5), (82.0, 106.0)]
ASHRAM_SOUTH_PTS = [(66.0, -58.0), (67.5, -76.0), (66.0, -96.0), (54.0, -112.0), (41.0, -126.5)]
STORE_SHORTCUT_PTS = [(66.0, -56.0), (88.0, -60.5), (112.0, -65.0), (134.0, -69.5)]


class _AshramPrecinctBuilder:
    def __init__(self, context: dict[str, Any]) -> None:
        self.terrain = context["terrain"]
        self.colliders: list[tuple[tuple[float, float, float, float], list[list[tuple[float, float]]]]] = context[
            "solid_colliders"
        ]
        self.hand_trees: list[tuple[Any, ...]] = context.setdefault("hand_tree_spots", [])
        self.road_colliders: list[tuple[list[tuple[float, float]], float, float]] = list(
            context.get("road_colliders") or []
        )
        self.bm = bmesh.new()
        host = bpy.data.objects.get("SITE_amenity_precinct")
        if host is not None:
            self.bm.from_mesh(host.data)
            self.col = self.bm.loops.layers.color.get("Color") or self.bm.loops.layers.color.new("Color")
        else:
            self.col = self.bm.loops.layers.color.new("Color")
        self.walk_segs: list[tuple[float, float, float, float, float]] = []
        self.clear_boxes: list[tuple[float, float, float, float]] = []

    def _rgba(self, hex_col: str) -> tuple[float, float, float, float]:
        return srgb_hex_to_linear_rgba(hex_col)

    def _add_rect_collider(self, cx: float, cy: float, hx: float, hy: float, rot: float = 0.0) -> None:
        ring = [local_to_world_2d(cx, cy, lx, ly, rot) for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        self.colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))
        self.clear_boxes.append((min(xs) - 1.4, min(ys) - 1.4, max(xs) + 1.4, max(ys) + 1.4))

    def draped_rect(
        self,
        cx: float,
        cy: float,
        hx: float,
        hy: float,
        rot: float,
        lift: float,
        hex_col: str,
        nx: int = 3,
        ny: int = 3,
        add_collider: bool = True,
    ) -> None:
        rgba = self._rgba(hex_col)
        grid: list[list[bmesh.types.BMVert]] = []
        for iy in range(ny + 1):
            ly = -hy + (2.0 * hy * iy) / ny
            row: list[bmesh.types.BMVert] = []
            for ix in range(nx + 1):
                lx = -hx + (2.0 * hx * ix) / nx
                wx, wy = local_to_world_2d(cx, cy, lx, ly, rot)
                row.append(self.bm.verts.new((wx, wy, self.terrain.sample(wx, wy) + lift)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                add_quad_vc(
                    self.bm, self.col,
                    grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix],
                    rgba,
                )
        if add_collider:
            self._add_rect_collider(cx, cy, hx, hy, rot=rot)

    def draped_strip(
        self,
        pts: list[tuple[float, float]],
        half_w: float,
        lift: float,
        hex_col: str,
        step_m: float = 9.0,
        trim_w: float = 0.0,
        trim_hex: str = DIRT_EDGE_HEX,
    ) -> None:
        if len(pts) < 2:
            return
        dense: list[tuple[float, float]] = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            if seg < 0.05:
                continue
            n_sub = max(1, int(math.ceil(seg / step_m)))
            for k in range(1, n_sub + 1):
                t = k / n_sub
                dense.append((ax + t * (bx - ax), ay + t * (by - ay)))
            self.walk_segs.append((ax, ay, bx, by, half_w + trim_w + 1.9))
        if len(dense) < 2:
            return

        normals: list[tuple[float, float]] = []
        n = len(dense)
        for i in range(n):
            p0, p1 = dense[max(0, i - 1)], dense[min(n - 1, i + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dy) or 1.0
            normals.append((-dy / ln, dx / ln))

        rgba_main = self._rgba(hex_col)
        rgba_trim = self._rgba(trim_hex)
        lv, rv, lvo, rvo = [], [], [], []
        for (px, py), (nx_, ny_) in zip(dense, normals):
            lx0, ly0 = px + nx_ * half_w, py + ny_ * half_w
            rx0, ry0 = px - nx_ * half_w, py - ny_ * half_w
            lv.append(self.bm.verts.new((lx0, ly0, self.terrain.sample(lx0, ly0) + lift)))
            rv.append(self.bm.verts.new((rx0, ry0, self.terrain.sample(rx0, ry0) + lift)))
            if trim_w > 0.0:
                lx1, ly1 = px + nx_ * (half_w + trim_w), py + ny_ * (half_w + trim_w)
                rx1, ry1 = px - nx_ * (half_w + trim_w), py - ny_ * (half_w + trim_w)
                lvo.append(self.bm.verts.new((lx1, ly1, self.terrain.sample(lx1, ly1) + lift - 0.03)))
                rvo.append(self.bm.verts.new((rx1, ry1, self.terrain.sample(rx1, ry1) + lift - 0.03)))

        for i in range(n - 1):
            add_quad_vc(self.bm, self.col, rv[i], rv[i + 1], lv[i + 1], lv[i], rgba_main)
            if trim_w > 0.0:
                add_quad_vc(self.bm, self.col, lv[i], lv[i + 1], lvo[i + 1], lvo[i], rgba_trim)
                add_quad_vc(self.bm, self.col, rvo[i], rvo[i + 1], rv[i + 1], rv[i], rgba_trim)

    def build_ashram_roads_and_bridge(self) -> None:
        """Sandy-ochre Amrita Ashram Rd, north clearing/shed, Store Shortcut & pedestrian footbridge."""
        # 1. Main N-S compacted earth Amrita Ashram Rd + north-east staging spur & courtyard
        self.draped_strip(ASHRAM_NORTH_PTS, half_w=1.95, lift=0.14, hex_col=DIRT_ROAD_HEX, step_m=9.0)
        self.draped_strip(ASHRAM_NORTH_SPUR_PTS, half_w=1.80, lift=0.14, hex_col=DIRT_ROAD_HEX, step_m=9.0)
        self.draped_rect(76.0, 110.0, 12.5, 8.0, 0.0, 0.13, DIRT_ROAD_HEX, nx=1, ny=1)

        # Small white-walled / corrugated-sheet staging shed at north clearing (crop_north_track.jpg)
        sx, sy = 76.5, 114.5
        sgz = self.terrain.sample(sx, sy)
        c_wall = self._rgba(STAGING_WALL_HEX)
        c_roof = self._rgba(STAGING_ROOF_HEX)
        add_box_vc(self.bm, self.col, sx, sy, sgz - 0.8, sgz + 2.5, 2.7, 2.0, c_wall, c_wall, rot_rad=-0.12, emit_bottom=False)
        add_gabled_roof_vc(
            self.bm, self.col, sx, sy, sgz + 2.48, sgz + 3.15, 2.95, 2.25,
            c_roof, c_wall, rot_rad=-0.12, ridge_along_x=True, soffit_rgba=c_wall,
        )
        self._add_rect_collider(sx, sy, 3.2, 2.5, rot=-0.12)

        # Wide sandy courtyard east of Amrita Ashram (meets Temple east entrance gate at x=60.4, y=-67.1)
        self.draped_rect(65.6, -61.8, 5.8, 8.2, -0.08, 0.14, DIRT_ROAD_HEX, nx=1, ny=1)
        self.draped_strip(ASHRAM_SOUTH_PTS, half_w=1.75, lift=0.14, hex_col=DIRT_ROAD_HEX, step_m=9.0)
        self.draped_strip(STORE_SHORTCUT_PTS, half_w=1.65, lift=0.14, hex_col=DIRT_ROAD_HEX, step_m=9.0)

        # 2. Wooded storm-drain channel & `bridge for walking only` (134.0,-69.5 -> 150.0,-72.5)
        self.draped_strip(
            [(140.5, -54.0), (141.2, -78.0)],
            half_w=2.0, lift=0.05, hex_col=DRAIN_DARK_HEX, step_m=12.0, trim_w=0.0,
        )
        bx0, by0 = 134.0, -69.5
        bx1, by1 = 150.0, -72.5
        bcx, bcy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        blen = math.hypot(bx1 - bx0, by1 - by0)
        brot = math.atan2(by1 - by0, bx1 - bx0)
        z_bank = max(self.terrain.sample(bx0, by0), self.terrain.sample(bx1, by1))
        z_deck = z_bank + 0.42
        c_conc = self._rgba(CONCRETE_HEX)
        c_rail = self._rgba(RAIL_STEEL_HEX)
        # Concrete bridge deck + curb strips + galvanized pipe handrails
        add_box_vc(self.bm, self.col, bcx, bcy, z_deck - 0.30, z_deck, 0.5 * blen, 1.05, c_conc, c_conc, rot_rad=brot)
        for side in (-1.0, 1.0):
            kx, ky = local_to_world_2d(bcx, bcy, 0.0, side * 0.96, brot)
            add_box_vc(self.bm, self.col, kx, ky, z_deck, z_deck + 0.14, 0.5 * blen, 0.09, c_conc, c_conc, rot_rad=brot, emit_bottom=False)
            for k in range(4):
                lx = -0.45 * blen + (0.90 * blen * k) / 3.0
                px, py = local_to_world_2d(bcx, bcy, lx, side * 0.96, brot)
                add_box_vc(self.bm, self.col, px, py, z_deck + 0.12, z_deck + 1.06, 0.04, 0.04, c_rail, c_rail, rot_rad=brot, emit_bottom=False)
            for rz in (0.50, 0.98):
                add_box_vc(self.bm, self.col, kx, ky, z_deck + rz, z_deck + rz + 0.04, 0.48 * blen, 0.03, c_rail, c_rail, rot_rad=brot, emit_bottom=False)
        self.walk_segs.append((bx0, by0, bx1, by1, 3.2))
        self._add_rect_collider(bcx, bcy, 0.5 * blen + 0.5, 1.8, rot=brot)

    def build_sump_and_kutir(self) -> None:
        """Sunken rainwater sump north of basketball court + small thatched Ashram kutir hut."""
        # 1. Sunken rainwater harvesting sump replacing `overture/a7905bc9-634` at (-15.0, -7.8)
        cx, cy, rot = -15.0, -7.8, -0.16
        hx, hy = 4.9, 9.2
        corners = [local_to_world_2d(cx, cy, lx, ly, rot) for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        zs = [self.terrain.sample(wx, wy) for wx, wy in corners]
        z_bot = min(zs) - 0.8
        z_rim = max(zs) + 0.25
        c_coping = self._rgba(COPING_HEX)
        c_water = self._rgba(WATER_DARK_HEX)

        # Concrete perimeter coping strips enclosing recessed dark water surface
        ix, iy = 3.2, 7.1
        for px, py, shx, shy in (
            (0.0, -0.5 * (hy + iy), hx, 0.5 * (hy - iy)),
            (0.0, 0.5 * (hy + iy), hx, 0.5 * (hy - iy)),
            (-0.5 * (hx + ix), 0.0, 0.5 * (hx - ix), iy),
            (0.5 * (hx + ix), 0.0, 0.5 * (hx - ix), iy),
        ):
            wx, wy = local_to_world_2d(cx, cy, px, py, rot)
            add_box_vc(self.bm, self.col, wx, wy, z_bot, z_rim, shx, shy, c_coping, c_coping, rot_rad=rot, emit_bottom=False)
        add_box_vc(self.bm, self.col, cx, cy, z_bot, z_rim - 0.22, ix, iy, c_coping, c_water, rot_rad=rot, emit_bottom=False)
        self._add_rect_collider(cx, cy, hx + 0.8, hy + 0.8, rot=rot)

        # 2. Small rustic thatched ashram kutir hut east of Amrita Ashram Rd (yt_ep5_sheet_14.jpg)
        kx, ky, krot = 58.5, 42.0, 0.10
        kgz = self.terrain.sample(kx, ky)
        c_kw = self._rgba(KUTIR_WALL_HEX)
        c_kt = self._rgba(KUTIR_THATCH_HEX)
        add_box_vc(self.bm, self.col, kx, ky, kgz - 0.6, kgz + 2.0, 2.2, 1.7, c_kw, c_kw, rot_rad=krot, emit_bottom=False)
        add_gabled_roof_vc(
            self.bm, self.col, kx, ky, kgz + 1.98, kgz + 3.05, 2.55, 2.05,
            c_kt, c_kw, rot_rad=krot, ridge_along_x=True, soffit_rgba=c_kw,
        )
        self._add_rect_collider(kx, ky, 2.8, 2.3, rot=krot)

    def populate_ashram_woodland(self) -> None:
        """Dense Ettimadai tropical canopy & coconut palms across the Ashram / Gargi East woodland (0 GLB tris)."""
        existing_xy: list[tuple[float, float]] = [(float(t[0]), float(t[1])) for t in self.hand_trees]

        def _point_in_ring(px: float, py: float, ring: list[tuple[float, float]]) -> bool:
            inside = False
            n = len(ring)
            for i in range(n):
                x1, y1 = ring[i]
                x2, y2 = ring[(i + 1) % n]
                if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / ((y2 - y1) or 1e-12) + x1):
                    inside = not inside
            return inside

        def _dist_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 <= 1e-8:
                return math.hypot(px - ax, py - ay)
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

        road_lines: list[tuple[float, float, float, float, float]] = list(self.walk_segs)
        for r_pts, hw, cw in self.road_colliders:
            pad = max(3.6, hw + cw + 2.1)
            for ra, rb in zip(r_pts, r_pts[1:]):
                if min(ra[0], rb[0]) <= 160.0 and max(ra[0], rb[0]) >= -50.0 and min(ra[1], rb[1]) <= 150.0 and max(ra[1], rb[1]) >= -135.0:
                    road_lines.append((ra[0], ra[1], rb[0], rb[1], pad))

        def _ok(tx: float, ty: float, min_sep: float) -> bool:
            for x0, y0, x1, y1 in self.clear_boxes:
                if x0 <= tx <= x1 and y0 <= ty <= y1:
                    return False
            for (x0, y0, x1, y1), rings in self.colliders:
                if (x0 - 2.3) <= tx <= (x1 + 2.3) and (y0 - 2.3) <= ty <= (y1 + 2.3):
                    if _point_in_ring(tx, ty, rings[0]):
                        return False
                    r0 = rings[0]
                    for i in range(len(r0)):
                        if _dist_seg(tx, ty, r0[i][0], r0[i][1], r0[(i + 1) % len(r0)][0], r0[(i + 1) % len(r0)][1]) < 2.3:
                            return False
            for ax, ay, bx, by, pad in road_lines:
                if _dist_seg(tx, ty, ax, ay, bx, by) < pad:
                    return False
            s2 = min_sep * min_sep
            return all((tx - ex) ** 2 + (ty - ey) ** 2 >= s2 for ex, ey in existing_xy)

        candidates: list[tuple[float, float, int, tuple[float, float], int]] = []

        def add_grid(x0: float, y0: float, x1: float, y1: float, sx: float, sy: float, palm_mod: int = 6) -> None:
            idx, iy, y = 0, 0, y0
            while y <= y1 + 0.01:
                ix = 0
                x = x0 + (1.6 if idx % 2 else 0.0)
                while x <= x1 + 0.01:
                    h = ((ix * 73856093) ^ (iy * 19349663) ^ int(abs(x0 * 17 + y0 * 31))) & 0xFFFF
                    dx = ((h % 45) - 22) / 10.0
                    dy = (((h // 47) % 45) - 22) / 10.0
                    ttype = 0 if (palm_mod > 0 and idx % palm_mod == 2) else 1
                    candidates.append((round(x + dx, 1), round(y + dy, 1), ttype, (0.82, 1.28), (h >> 3) % 4))
                    x += sx
                    ix += 1
                    idx += 1
                y += sy
                iy += 1

        # 1. West of Amrita Ashram Rd: Gargi East grove, water sump verge, basketball/quarters woods
        add_grid(-35.0, -120.0, 46.0, 124.0, sx=7.2, sy=7.0, palm_mod=6)
        # 2. East of Amrita Ashram Rd (north woodland above Ashram Office)
        add_grid(54.0, 18.0, 142.0, 124.0, sx=7.4, sy=7.2, palm_mod=6)
        # 3. Ashram Office / Annex / Temple / Store Shortcut / Ambulance Yard grove
        add_grid(54.0, -118.0, 144.0, 18.0, sx=7.0, sy=6.8, palm_mod=5)

        for tx, ty, ttype, sc_rng, shade in candidates:
            if _ok(tx, ty, min_sep=5.3):
                self.hand_trees.append((tx, ty, ttype, sc_rng, shade))
                existing_xy.append((tx, ty))

    def finish(self, context: dict[str, Any]) -> None:
        self.bm.normal_update()
        host = bpy.data.objects.get("SITE_amenity_precinct")
        if host is not None:
            self.bm.to_mesh(host.data)
            host.data.update()
            self.bm.free()
        else:
            mesh = bpy.data.meshes.new("SITE_ashram_precinct")
            self.bm.to_mesh(mesh)
            self.bm.free()
            mesh.materials.append(context.get("mat_road_network") or context["mat_body"])
            obj = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.scene.collection.objects.link(obj)


def build_hero(context: dict[str, Any]) -> None:
    """Build compacted sandy Amrita Ashram Rd, pedestrian footbridge, water sump, kutir & woodland."""
    builder = _AshramPrecinctBuilder(context)
    builder.build_ashram_roads_and_bridge()
    builder.build_sump_and_kutir()
    builder.populate_ashram_woodland()
    builder.finish(context)
