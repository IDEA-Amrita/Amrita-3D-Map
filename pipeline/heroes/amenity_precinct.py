"""West-of-Main-Road Amenities Precinct: Ambulance Yard, Amrita Ashram Rd, Sidewalks & Canopy.

Complements `hero_models/amenity_area_hero.py`, `hero_models/maitheyi_hero.py` and `heroes/ab1_precinct.py`:
  1. Ambulance Yard & Stores Parking Lot draped charcoal asphalt courtyard behind Amenity Complex
     (`way/380702842`), curved NE exit driveway to Amrita Ashram Rd, and 2 low-poly parked ambulances.
  2. Curved `Amrita Ashram Rd` + footbridge walkway link past Ambulance Yard toward Shrine (`way/531394576`).
  3. Paved streetfront sidewalks along Amrita Univ main Rd fronting Amenity Complex, General Store,
     Amrita Clinic / Pharmacy, Anokha Hub, Boys Gym, and Guest House Rd -> Central Kitchen service path.
  4. Slender pale green-grey Car Park canopy along West Car Park west edge (replacing excluded `way/380926302`).
  5. Collision-checked Ettimadai tropical canopy (`0` GLB tris via `trees.json`), strictly clear of
     buildings, paved yards, roads, and Maitheyi Bhavanam + garden.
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

YARD_ASPHALT_HEX = "#52565D"
ASHRAM_ROAD_HEX = "#686E78"
PAVER_HEX = "#B6B2AA"
PAVER_TRIM_HEX = "#C27856"
CURB_HEX = "#9C968D"
CANOPY_GREEN_HEX = "#7F9B86"
CANOPY_CREAM_HEX = "#EAE5DC"
POST_HEX = "#555C63"
AMBULANCE_WHITE_HEX = "#F4F2EC"
AMBULANCE_RED_HEX = "#C63B32"
AMBULANCE_GLASS_HEX = "#2B3744"
TYRE_HEX = "#23262A"


class _AmenityPrecinctBuilder:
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
        self.col = self.bm.loops.layers.color.new("Color")
        self.walk_segs: list[tuple[float, float, float, float, float]] = []
        self.yard_boxes: list[tuple[float, float, float, float]] = []

    def _rgba(self, h: str) -> tuple[float, float, float, float]:
        return srgb_hex_to_linear_rgba(h)

    def _add_rect_collider(self, cx: float, cy: float, hx: float, hy: float, rot: float = 0.0) -> None:
        ring = [local_to_world_2d(cx, cy, lx, ly, rot) for lx, ly in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        self.colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))
        self.yard_boxes.append((min(xs) - 1.5, min(ys) - 1.5, max(xs) + 1.5, max(ys) + 1.5))

    def _add_strip_collider(self, pts: list[tuple[float, float]], half_w: float) -> None:
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            if ln < 0.05:
                continue
            nx, ny = -dy / ln, dx / ln
            ring = [
                (ax + nx * half_w, ay + ny * half_w),
                (bx + nx * half_w, by + ny * half_w),
                (bx - nx * half_w, by - ny * half_w),
                (ax - nx * half_w, ay - ny * half_w),
            ]
            xs = [p[0] for p in ring]
            ys = [p[1] for p in ring]
            self.colliders.append(((min(xs), min(ys), max(xs), max(ys)), [ring]))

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

    def draped_strip(
        self,
        pts: list[tuple[float, float]],
        half_w: float,
        lift: float,
        hex_col: str,
        step_m: float = 4.2,
        trim_w: float = 0.0,
        trim_hex: str = PAVER_TRIM_HEX,
    ) -> None:
        if len(pts) < 2:
            return
        self._add_strip_collider(pts, max(0.3, half_w + trim_w + 0.35))
        dense: list[tuple[float, float]] = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            if seg < 0.05:
                continue
            n_sub = max(1, int(math.ceil(seg / step_m)))
            for k in range(1, n_sub + 1):
                t = k / n_sub
                dense.append((ax + t * (bx - ax), ay + t * (by - ay)))
            self.walk_segs.append((ax, ay, bx, by, half_w + trim_w + 1.8))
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
                lvo.append(self.bm.verts.new((lx1, ly1, self.terrain.sample(lx1, ly1) + lift - 0.02)))
                rvo.append(self.bm.verts.new((rx1, ry1, self.terrain.sample(rx1, ry1) + lift - 0.02)))

        for i in range(n - 1):
            add_quad_vc(self.bm, self.col, rv[i], rv[i + 1], lv[i + 1], lv[i], rgba_main)
            if trim_w > 0.0:
                add_quad_vc(self.bm, self.col, lv[i], lv[i + 1], lvo[i + 1], lvo[i], rgba_trim)
                add_quad_vc(self.bm, self.col, rvo[i], rvo[i + 1], rv[i + 1], rv[i], rgba_trim)

    def _parked_ambulance(self, cx: float, cy: float, rot: float) -> None:
        """Low-poly campus ambulance (~18 tris) parked in Ambulance Yard."""
        gz = self.terrain.sample(cx, cy) + 0.18
        c_body = self._rgba(AMBULANCE_WHITE_HEX)
        c_red = self._rgba(AMBULANCE_RED_HEX)
        c_glass = self._rgba(AMBULANCE_GLASS_HEX)
        c_tyre = self._rgba(TYRE_HEX)
        # Main van body + hood nose + side medical red stripe
        add_box_vc(self.bm, self.col, cx, cy, gz + 0.25, gz + 1.85, 2.25, 0.95, c_body, c_body, rot_rad=rot, emit_bottom=False)
        add_box_vc(self.bm, self.col, cx, cy, gz + 0.92, gz + 1.12, 2.27, 0.97, c_red, c_red, rot_rad=rot, emit_bottom=False)
        fx, fy = local_to_world_2d(cx, cy, 1.45, 0.0, rot)
        add_box_vc(self.bm, self.col, fx, fy, gz + 1.15, gz + 1.72, 0.85, 0.88, c_glass, c_body, rot_rad=rot, emit_bottom=False)
        for sx in (-1.35, 1.35):
            wx, wy = local_to_world_2d(cx, cy, sx, 0.0, rot)
            add_box_vc(self.bm, self.col, wx, wy, gz, gz + 0.30, 0.32, 0.98, c_tyre, c_tyre, rot_rad=rot, emit_bottom=False)

    def build_ambulance_yard_and_ashram_road(self) -> None:
        """Ambulance Yard asphalt courtyard + NE exit driveway + 2 ambulances + Amrita Ashram Rd."""
        # Draped charcoal asphalt courtyard behind Amenity Complex L-wing
        self.draped_rect(114.8, -94.0, 15.8, 11.2, -0.055, 0.18, YARD_ASPHALT_HEX, nx=3, ny=3)
        self._add_rect_collider(114.8, -94.0, 15.8, 11.2, rot=-0.055)
        # North extension up to Stores Parking Lot shed (`overture/92ed51bd-ee0` at 110.4, -80.0)
        self.draped_rect(118.0, -83.5, 12.5, 4.5, -0.055, 0.18, YARD_ASPHALT_HEX, nx=2, ny=2)
        self._add_rect_collider(118.0, -83.5, 12.5, 4.5, rot=-0.055)
        # NE driveway apron connecting Ambulance Yard out to Amrita Ashram Rd & Amrita Univ main Rd
        self.draped_strip(
            [(126.0, -84.0), (138.0, -79.5), (147.0, -73.5), (154.0, -71.0)],
            half_w=3.2,
            lift=0.18,
            hex_col=YARD_ASPHALT_HEX,
            step_m=4.0,
        )
        # Two parked campus ambulances visible in 2026 satellite (gmaps26_amenity_north.png)
        self._parked_ambulance(104.5, -91.5, 1.50)
        self._parked_ambulance(109.8, -90.5, 1.50)

        # Curved `Amrita Ashram Rd` from Amrita Univ main Rd north-west past Stores Parking & Shrine into Guest House Rd
        self.draped_strip(
            [
                (154.0, -71.0), (144.0, -68.5), (129.0, -58.0), (105.0, -49.0),
                (80.0, -44.0), (62.0, -54.0), (49.0, -73.0), (40.0, -108.0), (38.4, -126.8),
            ],
            half_w=2.15,
            lift=0.18,
            hex_col=ASHRAM_ROAD_HEX,
            step_m=5.5,
        )
        # Connector from Shrine (`way/531394576`) front porch up to Amrita Ashram Rd & bridge footway
        self.draped_strip(
            [(52.5, -62.5), (60.5, -52.5), (68.3, -52.2)],
            half_w=1.25,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )

    def build_precinct_sidewalks_and_carpark_canopy(self) -> None:
        """Store Junction roadside sidewalks, Kitchen service paths & slender Car Park west canopy."""
        # West sidewalk along Amrita Univ main Rd fronting Amenity Complex, Anokha Hub & Cycle Repair Shop
        self.draped_strip(
            [(147.0, -85.0), (148.0, -118.0), (146.0, -148.0), (145.5, -180.5)],
            half_w=1.45,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )
        # East sidewalk along Boys Gym (`way/531088134` & `531088132`) facing Main Ground / main road
        self.draped_strip(
            [(156.5, -111.5), (153.5, -75.0), (150.5, -32.0)],
            half_w=1.35,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )
        # Guest House Rd -> Central Kitchen & Anokha Hub paved courtyard spine + East branch (split cleanly so inner corner never folds)
        self.draped_strip(
            [(101.0, -124.0), (101.0, -174.0)],
            half_w=1.50,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )
        self.draped_strip(
            [(102.45, -173.3), (116.5, -175.8)],
            half_w=1.40,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )
        # Covered pedestrian walk link between Central Kitchen North & South wings
        self.draped_strip(
            [(73.0, -152.0), (73.0, -162.0)],
            half_w=1.80,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )
        # Link from Amenity South wing along Guest House Rd north curb to Central Kitchen & Dean's link
        self.draped_strip(
            [(136.0, -116.5), (110.0, -118.2), (73.0, -121.0)],
            half_w=1.30,
            lift=0.18,
            hex_col=PAVER_HEX,
            step_m=5.0,
        )

        # Slender open-sided pale green-grey Car Park shade canopy along West edge of West Car Park
        # (replaces excluded phantom OSM barn `way/380926302`, matching gmaps26_amenity_south.png)
        sx, sy, srot = 136.2, -206.5, 0.5 * math.pi + 0.08
        shx, shy = 13.5, 2.2
        c_post = self._rgba(POST_HEX)
        c_roof = self._rgba(CANOPY_GREEN_HEX)
        c_gable = self._rgba(CANOPY_CREAM_HEX)
        corners = [local_to_world_2d(sx, sy, lx, ly, srot) for lx, ly in ((-shx, -shy), (shx, -shy), (shx, shy), (-shx, shy))]
        zs = [self.terrain.sample(wx, wy) for wx, wy in corners]
        z_eave = max(zs) + 2.45
        z_peak = z_eave + 0.70
        add_gabled_roof_vc(
            self.bm, self.col, sx, sy, z_eave, z_peak, shx + 0.3, shy + 0.3, c_roof, c_gable,
            rot_rad=srot, ridge_along_x=True, soffit_rgba=c_gable,
        )
        for bi in range(4):
            lx = -shx + 1.0 + (2.0 * (shx - 1.0) * bi) / 3.0
            for side_y in (-(shy - 0.3), shy - 0.3):
                px, py = local_to_world_2d(sx, sy, lx, side_y, srot)
                gz = self.terrain.sample(px, py)
                add_box_vc(self.bm, self.col, px, py, gz - 0.5, z_eave + 0.05, 0.10, 0.10, c_post, c_post, rot_rad=srot, emit_bottom=False)
        self._add_rect_collider(sx, sy, shx + 1.2, shy + 1.2, rot=srot)

    def populate_precinct_trees(self) -> None:
        """Restore lush Ettimadai shade canopy across Amenity / Central Kitchen / Shrine precinct (`0` GLB tris)."""
        from hero_models import maitheyi_hero

        existing_xy: list[tuple[float, float]] = [
            (float(t[0]), float(t[1])) for t in self.hand_trees
        ]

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

        # Keep clear of Guest House Rd (`y ~ -124`), Amrita Univ main Rd (`x ~ 153`), Amenity NE awning & Maitheyi footpaths
        self._add_rect_collider(138.5, -100.8, 7.2, 15.8, rot=-0.055)
        road_lines: list[tuple[float, float, float, float, float]] = [
            (15.0, -130.0, 155.0, -119.9, 5.0),
            (155.0, -119.9, 162.0, -240.0, 5.0),
            (155.0, -119.9, 146.0, -30.0, 5.0),
            (132.0, -50.0, 68.3, -52.2, 3.2),
            *self.walk_segs,
        ]
        for r_pts, hw, cw in self.road_colliders:
            pad = max(3.6, hw + cw + 2.2)
            for ra, rb in zip(r_pts, r_pts[1:]):
                if min(ra[0], rb[0]) <= 165.0 and max(ra[0], rb[0]) >= 10.0 and min(ra[1], rb[1]) <= -25.0 and max(ra[1], rb[1]) >= -230.0:
                    road_lines.append((ra[0], ra[1], rb[0], rb[1], pad))

        def _ok(tx: float, ty: float, min_sep: float) -> bool:
            if not maitheyi_hero.keep_scattered_tree(tx, ty):
                return False
            for x0, y0, x1, y1 in self.yard_boxes:
                if x0 <= tx <= x1 and y0 <= ty <= y1:
                    return False
            for (x0, y0, x1, y1), rings in self.colliders:
                if (x0 - 2.4) <= tx <= (x1 + 2.4) and (y0 - 2.4) <= ty <= (y1 + 2.4):
                    if _point_in_ring(tx, ty, rings[0]):
                        return False
                    r0 = rings[0]
                    for i in range(len(r0)):
                        if _dist_seg(tx, ty, r0[i][0], r0[i][1], r0[(i + 1) % len(r0)][0], r0[(i + 1) % len(r0)][1]) < 2.4:
                            return False
            for ax, ay, bx, by, pad in road_lines:
                if _dist_seg(tx, ty, ax, ay, bx, by) < pad:
                    return False
            s2 = min_sep * min_sep
            return all((tx - ex) ** 2 + (ty - ey) ** 2 >= s2 for ex, ey in existing_xy)

        candidates: list[tuple[float, float, int, tuple[float, float], int]] = []

        def add_grid(x0: float, y0: float, x1: float, y1: float, sx: float, sy: float, palm_mod: int = 6) -> None:
            idx = 0
            iy = 0
            y = y0
            while y <= y1 + 0.01:
                ix = 0
                x = x0 + (1.6 if idx % 2 else 0.0)
                while x <= x1 + 0.01:
                    h = ((ix * 73856093) ^ (iy * 19349663) ^ int(abs(x0 * 17 + y0 * 31))) & 0xFFFF
                    dx = ((h % 45) - 22) / 10.0
                    dy = (((h // 47) % 45) - 22) / 10.0
                    ttype = 0 if (palm_mod > 0 and idx % palm_mod == 2) else 1
                    candidates.append((round(x + dx, 1), round(y + dy, 1), ttype, (0.80, 1.30), (h >> 3) % 4))
                    x += sx
                    ix += 1
                    idx += 1
                y += sy
                iy += 1

        # 1. Shrine / Ashram wooded grove & north of Central Kitchen
        add_grid(22.0, -118.0, 98.0, -56.0, sx=7.4, sy=7.2, palm_mod=7)
        # 2. Between Amenity Complex / Anokha Hub / Central Kitchen / Guest House Rd
        add_grid(98.0, -182.0, 146.0, -124.0, sx=7.0, sy=7.0, palm_mod=6)
        # 3. Amrita Ashram Rd north-east verge
        add_grid(98.0, -76.0, 144.0, -40.0, sx=7.2, sy=7.0, palm_mod=5)

        for tx, ty, ttype, sc_rng, shade in candidates:
            if _ok(tx, ty, min_sep=5.4):
                self.hand_trees.append((tx, ty, ttype, sc_rng, shade))
                existing_xy.append((tx, ty))

    def finish(self, context: dict[str, Any]) -> None:
        self.bm.normal_update()
        mesh = bpy.data.meshes.new("SITE_amenity_precinct")
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(context.get("mat_road_network") or context["mat_body"])
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)


def build_hero(context: dict[str, Any]) -> None:
    """Build Ambulance Yard, Amrita Ashram Rd, Store/Clinic/Anokha sidewalks, Car Park canopy & trees."""
    builder = _AmenityPrecinctBuilder(context)
    builder.build_ambulance_yard_and_ashram_road()
    builder.build_precinct_sidewalks_and_carpark_canopy()
    builder.populate_precinct_trees()
    builder.finish(context)
