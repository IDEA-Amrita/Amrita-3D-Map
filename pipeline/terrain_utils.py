"""Pure-Python + NumPy terrain grading and campus/railway spatial helpers (Blender-safe)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

try:
    from . import campus_frame, config
except ImportError:
    import campus_frame
    import config

POOL_COMPLEX_ID = "way/1210976885"
PLAYGROUND_ID = "way/528938316"

# Playable sunken sports bowl (6 vertices `[sw, se, ne, nw, p_hill, p_wnw]` — leaves >= 11 m embankment
# outside Play Ground Rd on the North and East so 3.0-3.5 m descending galleries sit naturally).
MAIN_GROUND_BOWL_RING: list[tuple[float, float]] = [
    (174.0, -101.5),  # SW corner (east of Boys Gym)
    (373.4, -80.0),   # SE corner
    (350.6, 118.9),   # NE corner (back of the white stand carried up to the north wall line)
    (237.4, 105.4),   # NW end of the stone wall along the north road
    (206.0, 30.0),    # NW treeline diagonal (Oushadha vanam edge)
    (169.0, -14.0),   # West-NW corner north of Boys Gym
]

# Main Ground local frame: u across the ground (east), v along it (north). The track, the white stand and the
# north wall are all square to it.
MG_ORIGIN: tuple[float, float] = (307.2, 10.0)
MG_ROT_RAD: float = 0.1187
MG_STAND_FRONT_U, MG_STAND_BACK_U = 51.0, 56.0
MG_STAND_V = (-83.5, 94.5)  # south and north ends of the white stand
MG_STAND_TOP_M = 4.4        # top seat above the turf
MG_NORTH_WALL_V = 103.0
MG_NORTH_TOP_M = 3.0        # ground level behind the north wall, above the turf
MG_TURF_LIFT_M = 0.16       # turf slab above the graded bowl terrain


def main_ground_local_to_world(u: float, v: float) -> tuple[float, float]:
    ca, sa = math.cos(MG_ROT_RAD), math.sin(MG_ROT_RAD)
    return (MG_ORIGIN[0] + u * ca - v * sa, MG_ORIGIN[1] + u * sa + v * ca)


def main_ground_world_to_local(x: float, y: float) -> tuple[float, float]:
    dx, dy = x - MG_ORIGIN[0], y - MG_ORIGIN[1]
    ca, sa = math.cos(MG_ROT_RAD), math.sin(MG_ROT_RAD)
    return (dx * ca + dy * sa, -dx * sa + dy * ca)


def _step01(a: float, b: float, t: float) -> float:
    k = min(1.0, max(0.0, (t - a) / (b - a)))
    return k * k * (3.0 - 2.0 * k)


def main_ground_terrace(x: float, y: float, mesh: bool = False) -> tuple[float, float]:
    """(weight, metres above the turf) of the raised ground behind the white stand and the north wall.

    The terrain mesh (`mesh=True`) is sunk to turf level for one grid step behind both, so no triangle can
    slope up through the seats or in front of the wall; `main_ground.py` lays the real ground over that trench.
    """
    u, v = main_ground_world_to_local(x, y)
    south, _ = MG_STAND_V
    east = north = 0.0
    if u > MG_STAND_BACK_U + 0.01:
        east = (1.0 - _step01(73.5, 84.0, u)) * _step01(south - 16.0, south, v) * (1.0 - _step01(106.0, 122.0, v))
    if v > MG_NORTH_WALL_V + 0.01:
        north = _step01(-58.0, -48.0, u) * (1.0 - _step01(112.0, 138.0, v)) * (1.0 - _step01(73.5, 84.0, u))
    if east <= 0.0 and north <= 0.0:
        return 0.0, 0.0
    east_rise = MG_STAND_TOP_M - 0.05
    north_rise = MG_NORTH_TOP_M - 0.05 + (east_rise - MG_NORTH_TOP_M + 0.05) * _step01(30.0, 46.0, u)
    weight, rise, behind = (
        (east, east_rise, u - MG_STAND_BACK_U) if east >= north else (north, north_rise, v - MG_NORTH_WALL_V)
    )
    if mesh and behind < 6.5:
        rise = -0.3
    return weight, rise



def latlon_to_blender_xy(lat: float, lon: float) -> tuple[float, float]:
    """Convert (lat, lon) to Blender XY meters (+X East, +Y North)."""
    x_east, z_south = config.latlon_to_local_xz(lat, lon)
    return (x_east, -z_south)


def upsample_1d_catmull_rom(vals: np.ndarray) -> np.ndarray:
    """Upsample 1D grid axis (N -> 2N - 1) using clamped Catmull-Rom interpolation."""
    n = vals.shape[0]
    out = np.empty((2 * n - 1,) + vals.shape[1:], dtype=float)
    out[0::2] = vals
    for i in range(n - 1):
        p0 = vals[max(0, i - 1)]
        p1 = vals[i]
        p2 = vals[i + 1]
        p3 = vals[min(n - 1, i + 2)]
        mid = (-p0 + 9.0 * p1 + 9.0 * p2 - p3) / 16.0
        lo = np.minimum(p1, p2)
        hi = np.maximum(p1, p2)
        out[2 * i + 1] = np.clip(mid, lo, hi)
    return out


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    """Cubic Hermite interpolation clamped to [0, 1]."""
    if abs(edge1 - edge0) < 1e-9:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def signed_area_2d(ring: list[tuple[float, float]]) -> float:
    """Compute signed shoelace area of a 2D polygon ring (> 0 is CCW)."""
    n = len(ring)
    if n < 3:
        return 0.0
    area2 = 0.0
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return 0.5 * area2


def point_in_ring_2d(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-ring test."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _dist_point_to_segment_sq(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    dx, dy = bx - ax, by - ay
    len_sq = dx * dx + dy * dy
    if len_sq <= 1e-12:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / len_sq))
    return (px - (ax + t * dx)) ** 2 + (py - (ay + t * dy)) ** 2


def dist_point_to_ring_2d(x: float, y: float, ring: list[tuple[float, float]]) -> float:
    """Minimum Euclidean distance from (x, y) to any segment of closed ring."""
    n = len(ring)
    if n < 2:
        return float("inf")
    best = float("inf")
    for i in range(n):
        ax, ay = ring[i]
        bx, by = ring[(i + 1) % n]
        d2 = _dist_point_to_segment_sq(x, y, ax, ay, bx, by)
        if d2 < best:
            best = d2
    return math.sqrt(best)


def _sample_core_bilinear(
    xs: np.ndarray,
    ys: np.ndarray,
    zs: np.ndarray,
    x: float,
    y: float,
) -> float:
    nx, ny = len(xs), len(ys)
    min_x, max_x = float(xs[0]), float(xs[-1])
    min_y, max_y = float(ys[0]), float(ys[-1])
    cx = min(max(x, min_x), max_x)
    cy = min(max(y, min_y), max_y)
    c = min(max(int(np.searchsorted(xs, cx, side="right")) - 1, 0), nx - 2)
    r = min(max(int(np.searchsorted(ys, cy, side="right")) - 1, 0), ny - 2)
    u = (cx - float(xs[c])) / (float(xs[c + 1]) - float(xs[c]))
    v = (cy - float(ys[r])) / (float(ys[r + 1]) - float(ys[r]))
    z00, z10 = float(zs[r, c]), float(zs[r, c + 1])
    z01, z11 = float(zs[r + 1, c]), float(zs[r + 1, c + 1])
    if u >= v:
        return z00 + u * (z10 - z00) + v * (z11 - z10)
    return z00 + v * (z01 - z00) + u * (z11 - z01)


def _strip_closed_ring(coords: list[Any]) -> list[tuple[float, float]]:
    pts = [latlon_to_blender_xy(float(pt[1]), float(pt[0])) for pt in coords]
    if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-3:
        pts.pop()
    return pts


def _grade_building_terraces(core_xs: np.ndarray, core_ys: np.ndarray, zs: np.ndarray) -> None:
    """Level the building terraces (AB-2 / Central Library, IT Canteen) so ground floors sit on the ground."""
    for ring, level, apron, blend in campus_frame.terraces():
        for r, y in enumerate(core_ys):
            for c, x in enumerate(core_xs):
                inside = point_in_ring_2d(float(x), float(y), ring)
                d = 0.0 if inside else dist_point_to_ring_2d(float(x), float(y), ring)
                if d >= apron + blend:
                    continue
                w = 1.0 if d <= apron else 1.0 - smoothstep(apron, apron + blend, d)
                zs[r, c] = zs[r, c] * (1.0 - w) + level * w


def grade_core_terrain_pads(
    core_xs: np.ndarray,
    core_ys: np.ndarray,
    core_zs: np.ndarray,
    raw_osm: dict[str, Any] | None,
) -> np.ndarray:
    """Flatten pool, playground, and sports pads smoothly on the core elevation grid."""
    zs_out = np.array(core_zs, dtype=float, copy=True)
    if not raw_osm:
        return zs_out
    _grade_building_terraces(core_xs, core_ys, zs_out)

    pads: list[tuple[list[tuple[float, float]], float, float, float]] = []
    for feat in raw_osm.get("features", []):
        fid = str(feat.get("id", ""))
        props = feat.get("properties", {})
        if props.get("layer") != "sports":
            continue
        geom = feat.get("geometry", {})
        if geom.get("type") != "Polygon":
            continue
        coords = geom.get("coordinates", [])
        if not coords:
            continue
        ring = _strip_closed_ring(coords[0])
        if len(ring) < 3:
            continue
        area_m2 = abs(signed_area_2d(ring))
        if fid == POOL_COMPLEX_ID:
            pads.append((ring, 8.0, 24.0, area_m2))
        elif fid == PLAYGROUND_ID:
            pads.append((MAIN_GROUND_BOWL_RING, 0.0, 8.5, abs(signed_area_2d(MAIN_GROUND_BOWL_RING))))
        elif area_m2 >= 150.0:
            pads.append((ring, 4.0, 14.0, area_m2))

    # Grade larger pads before smaller courts so apron blending stays clean
    pads.sort(key=lambda item: item[3], reverse=True)
    ny, nx = zs_out.shape

    for ring, apron_m, blend_m, _ in pads:
        xs_r = [p[0] for p in ring]
        ys_r = [p[1] for p in ring]
        pad_r = apron_m + blend_m
        bx0, bx1 = min(xs_r) - pad_r, max(xs_r) + pad_r
        by0, by1 = min(ys_r) - pad_r, max(ys_r) + pad_r

        inside_zs: list[float] = []
        for r in range(ny):
            y = float(core_ys[r])
            if y < min(ys_r) or y > max(ys_r):
                continue
            for c in range(nx):
                x = float(core_xs[c])
                if min(xs_r) <= x <= max(xs_r) and point_in_ring_2d(x, y, ring):
                    inside_zs.append(float(zs_out[r, c]))

        if inside_zs:
            if apron_m == 0.0 and blend_m == 8.5:
                # Main Sports Ground sunken bowl: use the low 15th percentile minus 0.8 m and clamp
                # at least 3.1 m below East Play Ground Rd so descending concrete galleries fit naturally.
                sorted_zs = sorted(inside_zs)
                low_p15 = sorted_zs[max(0, int(0.15 * (len(sorted_zs) - 1)))]
                east_road_zs = [
                    _sample_core_bilinear(core_xs, core_ys, zs_out, rx, ry)
                    for rx, ry in ((375.5, 20.0), (379.5, -18.0), (383.5, -55.0))
                ]
                east_road_avg = sum(east_road_zs) / len(east_road_zs)
                target_z = min(low_p15 - 0.8, east_road_avg - 3.1)
            else:
                target_z = sum(inside_zs) / len(inside_zs)
        else:
            samples = [_sample_core_bilinear(core_xs, core_ys, zs_out, px, py) for px, py in ring]
            cx = sum(xs_r) / len(xs_r)
            cy = sum(ys_r) / len(ys_r)
            samples.append(_sample_core_bilinear(core_xs, core_ys, zs_out, cx, cy))
            target_z = sum(samples) / len(samples)

        for r in range(ny):
            y = float(core_ys[r])
            if y < by0 or y > by1:
                continue
            for c in range(nx):
                x = float(core_xs[c])
                if x < bx0 or x > bx1:
                    continue
                if point_in_ring_2d(x, y, ring):
                    d = 0.0
                else:
                    d = dist_point_to_ring_2d(x, y, ring)
                if d <= apron_m:
                    w = 1.0
                elif d < pad_r:
                    w = 1.0 - smoothstep(apron_m, pad_r, d)
                else:
                    continue
                zs_out[r, c] = zs_out[r, c] * (1.0 - w) + target_z * w

    return zs_out


def extract_campus_boundary_and_rail(raw_osm: dict[str, Any] | None) -> dict[str, Any]:
    """Extract campus boundary ring, railway lines, crossings, and stations in Blender XY."""
    boundary_ring: list[tuple[float, float]] = []
    best_boundary_area = 0.0
    rail_lines: list[list[tuple[float, float]]] = []
    level_crossings: list[tuple[float, float]] = []
    stations: list[tuple[str, float, float]] = []

    if not raw_osm:
        return {
            "boundary_ring": boundary_ring,
            "rail_lines": rail_lines,
            "level_crossings": level_crossings,
            "stations": stations,
        }

    for feat in raw_osm.get("features", []):
        props = feat.get("properties", {})
        layer = props.get("layer")
        geom = feat.get("geometry", {})
        gtype = geom.get("type")

        if layer == "boundary":
            polys = (
                [geom.get("coordinates", [])]
                if gtype == "Polygon"
                else geom.get("coordinates", [])
                if gtype == "MultiPolygon"
                else []
            )
            for poly_rings in polys:
                if not poly_rings:
                    continue
                ring = _strip_closed_ring(poly_rings[0])
                area = signed_area_2d(ring)
                if len(ring) >= 3 and abs(area) > best_boundary_area:
                    if area < 0:
                        ring.reverse()
                    boundary_ring = ring
                    best_boundary_area = abs(area)

        elif layer == "railway" and gtype == "LineString":
            pts = [latlon_to_blender_xy(float(pt[1]), float(pt[0])) for pt in geom.get("coordinates", [])]
            if len(pts) >= 2:
                rail_lines.append(pts)

        elif layer == "railway_node" and gtype == "Point":
            coords = geom.get("coordinates", [])
            if len(coords) >= 2:
                xy = latlon_to_blender_xy(float(coords[1]), float(coords[0]))
                subtype = str(props.get("subtype", ""))
                if subtype == "level_crossing":
                    level_crossings.append(xy)
                elif subtype == "station":
                    stations.append((str(props.get("name") or "Ettimadai"), xy[0], xy[1]))

    return {
        "boundary_ring": boundary_ring,
        "rail_lines": rail_lines,
        "level_crossings": level_crossings,
        "stations": stations,
    }


def rail_north_y_at_x(
    rail_lines: list[list[tuple[float, float]]],
    x: float,
) -> float | None:
    """Return the northernmost railway Y coordinate at given Blender X (linearly interpolated)."""
    if not rail_lines:
        return None

    hits_y: list[float] = []
    fallback_y: list[tuple[float, float]] = []

    for line in rail_lines:
        if len(line) < 2:
            continue
        # Record endpoints sorted by X for extrapolation outside polyline X span
        min_pt = min(line, key=lambda p: p[0])
        max_pt = max(line, key=lambda p: p[0])
        if x <= min_pt[0]:
            fallback_y.append((abs(min_pt[0] - x), min_pt[1]))
        elif x >= max_pt[0]:
            fallback_y.append((abs(x - max_pt[0]), max_pt[1]))

        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
            if lo <= x <= hi:
                dx = x1 - x0
                if abs(dx) < 1e-6:
                    hits_y.append(max(y0, y1))
                else:
                    t = (x - x0) / dx
                    hits_y.append(y0 + t * (y1 - y0))

    if hits_y:
        return max(hits_y)
    if fallback_y:
        # Closest endpoint distance -> largest Y among matching
        best_dist = min(d for d, _ in fallback_y)
        return max(y for d, y in fallback_y if abs(d - best_dist) < 5.0)
    return None


def is_in_south_gate_corridor(x: float, y: float) -> bool:
    """Bounded Main Entrance approach & Bus Compound corridor south of the railway line."""
    return (-80.0 <= x <= 42.0) and (-575.0 <= y <= -405.0)


def is_point_in_campus(
    x: float,
    y: float,
    boundary_ring: list[tuple[float, float]],
    rail_lines: list[list[tuple[float, float]]],
    pad_m: float = 8.0,
    rail_margin_m: float = 8.0,
    allow_south_gate_corridor: bool = False,
) -> bool:
    """Check whether Blender (x, y) lies inside campus boundary (+pad) and north of railway."""
    if allow_south_gate_corridor and is_in_south_gate_corridor(x, y):
        return True

    if boundary_ring:
        inside_bound = point_in_ring_2d(x, y, boundary_ring) or (
            dist_point_to_ring_2d(x, y, boundary_ring) <= pad_m
        )
        if not inside_bound:
            return False

    if rail_lines:
        ry = rail_north_y_at_x(rail_lines, x)
        if ry is not None and y <= ry + rail_margin_m:
            return False

    return True


# ---------------------------------------------------------------------------
# AB-1 Uphill Approach Road & Flat Fountain Roundabout Plateau Grading
# ---------------------------------------------------------------------------
# Scalloped AB-1 asphalt forecourt + straight South entry road (Blender XY)
AB1_PLAZA_RING: tuple[tuple[float, float], ...] = (
    (246.0, -364.85),
    (253.0, -364.29),
    (253.3, -318.8),
    (264.0, -318.5),
    (269.5, -318.0),
    (274.4, -309.2),
    (265.4, -299.0),
    (266.5, -291.0),
    (270.5, -284.5),
    (272.0, -278.5),
    (268.5, -271.2),
    (261.5, -268.9),
    (246.8, -268.9),
    (232.0, -268.9),
    (225.5, -273.6),
    (222.0, -279.5),
    (223.5, -286.5),
    (228.5, -293.5),
    (232.2, -297.5),
    (232.5, -305.0),
    (223.5, -312.0),
    (232.5, -323.5),
    (238.5, -321.0),
    (245.5, -320.0),
)

# Upper roundabout + forecourt + portico plateau (all strictly level at AB1_PORCH_LEVEL_XY height)
AB1_PLATEAU_RING: list[tuple[float, float]] = [
    (245.5, -321.5),
    (253.3, -321.5),
    *AB1_PLAZA_RING[2:],
]

AB1_PORCH_LEVEL_XY: tuple[float, float] = (246.8, -278.0)
AB1_JUNCTION_XY: tuple[float, float] = (249.5, -367.0)
AB1_RAMP_START_Y: float = -363.2
AB1_RAMP_END_Y: float = -323.6
AB1_GRADE_BBOX: tuple[float, float, float, float] = (186.0, -366.0, 304.0, -263.0)


def _ab1_south_road_north_edge(x: float) -> float:
    """North kerb line of the south main avenue (`way/528938320`) parallel to `ab1_garden.SOUTH_EDGE`."""
    return -363.6 + 0.0798 * (x - 249.5)


def _ab1_approach_half_profile(y: float) -> tuple[float, float]:
    """(center_x, half_width) of the straight palm-lined approach stem at Blender Y."""
    t = max(0.0, min(1.0, (y - (-367.0)) / ((-320.0) - (-367.0))))
    xl = 246.0 + t * (245.5 - 246.0)
    xr = 253.0 + t * (253.3 - 253.0)
    return 0.5 * (xl + xr), 0.5 * (xr - xl)


def _ab1_ramp_fraction(y: float) -> float:
    """Monotonic C1-smooth uphill profile 0->1 from main road junction to the flat roundabout plateau."""
    if y <= AB1_RAMP_START_Y:
        return 0.0
    if y >= AB1_RAMP_END_Y:
        return 1.0
    t = (y - AB1_RAMP_START_Y) / (AB1_RAMP_END_Y - AB1_RAMP_START_Y)
    e = 0.22
    if t < e:
        return (t * t) / (2.0 * e * (1.0 - e))
    if t > 1.0 - e:
        u = 1.0 - t
        return 1.0 - (u * u) / (2.0 * e * (1.0 - e))
    return (t - 0.5 * e) / (1.0 - e)


def ab1_approach_plateau_grade(
    x: float,
    y: float,
    plateau_z: float,
    junction_z: float,
) -> tuple[float, float]:
    """(weight, target_z) for the uphill AB-1 approach road, flat fountain/portico plateau, and lawn embankments."""
    gx0, _, gx1, gy1 = AB1_GRADE_BBOX
    if x <= gx0 or x >= gx1 or y >= gy1:
        return 0.0, 0.0
    y_edge = _ab1_south_road_north_edge(x)
    if y <= y_edge:
        return 0.0, 0.0

    in_plat = point_in_ring_2d(x, y, AB1_PLATEAU_RING)
    d_plat = 0.0 if in_plat else dist_point_to_ring_2d(x, y, AB1_PLATEAU_RING)

    xc, hw = _ab1_approach_half_profile(y)
    dx_app = max(0.0, abs(x - xc) - hw)
    dy_app = 0.0 if AB1_RAMP_START_Y <= y <= -320.0 else (AB1_RAMP_START_Y - y if y < AB1_RAMP_START_Y else y + 320.0)
    d_app = math.hypot(dx_app, dy_app)
    d = min(d_plat, d_app)

    target_z = junction_z + _ab1_ramp_fraction(y) * (plateau_z - junction_z)

    if d <= 0.001:
        w = 1.0
    else:
        apron = 2.6 if y >= -322.0 else 3.2
        blend = 22.0
        if d >= apron + blend:
            return 0.0, 0.0
        w = 1.0 if d <= apron else 1.0 - smoothstep(apron, apron + blend, d)
        if y > -268.5:
            w *= 1.0 - smoothstep(-268.5, -263.5, y)

    # Preserve SE wing corner (271.2, -267.5) natural elevation so AB-1 building plinth/height stays unchanged
    if y > -271.2 and x > 261.5:
        d_ne = ((x - 261.5) * 2.3 + (y + 268.9) * 7.0) / 7.368
        if d_ne > 0.4:
            w *= 1.0 - smoothstep(0.4, 3.6, d_ne)

    # Smooth fade to zero inside AB1_GRADE_BBOX so fine/coarse terrain boundaries stay watertight
    w *= smoothstep(gx0, gx0 + 10.0, x)
    w *= 1.0 - smoothstep(gx1 - 10.0, gx1, x)
    w *= smoothstep(0.0, 2.5 if d <= 3.2 else 10.0, y - y_edge)
    return w, target_z


def apply_ab1_grade(
    x: float,
    y: float,
    base_z: float,
    grid_sample_fn: Any,
    cache_owner: Any = None,
) -> float:
    """Apply the AB-1 approach road & flat plateau grade to a base grid sample."""
    gx0, gy0, gx1, gy1 = AB1_GRADE_BBOX
    if not (gx0 < x < gx1 and gy0 < y < gy1):
        return base_z
    if cache_owner is not None:
        cached = getattr(cache_owner, "_ab1_grade_refs", None)
        if cached is None:
            cached = (
                float(grid_sample_fn(*AB1_PORCH_LEVEL_XY)),
                float(grid_sample_fn(*AB1_JUNCTION_XY)),
            )
            cache_owner._ab1_grade_refs = cached
        plateau_z, junction_z = cached
    else:
        plateau_z = float(grid_sample_fn(*AB1_PORCH_LEVEL_XY))
        junction_z = float(grid_sample_fn(*AB1_JUNCTION_XY))
    w, target_z = ab1_approach_plateau_grade(x, y, plateau_z, junction_z)
    if w > 0.0:
        return base_z + w * (target_z - base_z)
    return base_z


MAIN_GROUND_GRADE_BLEND_M = 6.2
MAIN_GROUND_GRADE_BBOX = (160.0, -112.0, 400.0, 160.0)
MAIN_GROUND_BOWL_SAMPLE_XY = (307.2, 10.0)


def main_ground_bowl_grade_weight(x: float, y: float) -> float:
    """Return 1.0 inside MAIN_GROUND_BOWL_RING, concave 1->0 across the 6.2 m gallery rim, else 0.0."""
    gx0, gy0, gx1, gy1 = MAIN_GROUND_GRADE_BBOX
    if x <= gx0 or x >= gx1 or y <= gy0 or y >= gy1:
        return 0.0
    if point_in_ring_2d(x, y, MAIN_GROUND_BOWL_RING):
        return 1.0
    d = dist_point_to_ring_2d(x, y, MAIN_GROUND_BOWL_RING)
    if d >= MAIN_GROUND_GRADE_BLEND_M:
        return 0.0
    t = d / MAIN_GROUND_GRADE_BLEND_M
    return 1.0 - (t ** 1.7)


def apply_main_ground_bowl_grade(
    x: float,
    y: float,
    base_z: float,
    grid_sample_fn: Any,
    cache_owner: Any = None,
) -> float:
    """Pull fine terrain vertices down into the Main Sports Ground bowl so coarse ~30 m triangles cannot clip track/galleries."""
    gx0, gy0, gx1, gy1 = MAIN_GROUND_GRADE_BBOX
    if not (gx0 < x < gx1 and gy0 < y < gy1):
        return base_z
    w = main_ground_bowl_grade_weight(x, y)
    tw, rise = main_ground_terrace(x, y, mesh=getattr(cache_owner, "mg_mesh_pass", False))
    if w <= 0.0 and tw <= 0.0:
        return base_z
    if cache_owner is not None:
        bowl_z = getattr(cache_owner, "_mg_bowl_z", None)
        if bowl_z is None:
            bowl_z = float(grid_sample_fn(*MAIN_GROUND_BOWL_SAMPLE_XY))
            cache_owner._mg_bowl_z = bowl_z
    else:
        bowl_z = float(grid_sample_fn(*MAIN_GROUND_BOWL_SAMPLE_XY))
    z = base_z + w * (bowl_z - base_z)
    return z + tw * (bowl_z + MG_TURF_LIFT_M + rise - z)


AMH_CANTEEN_GRADE_BBOX: tuple[float, float, float, float] = (303.0, -327.0, 398.0, -225.0)
AMH_UPPER_Z: float = 3.25
CANTEEN_LOWER_Z: float = 1.55


def amriteshwari_canteen_grade(x: float, y: float) -> tuple[float, float]:
    """(weight, target_z) for Amriteshwari uphill terrace -> downhill bank -> flat Main Canteen & huts plateau."""
    gx0, gy0, gx1, gy1 = AMH_CANTEEN_GRADE_BBOX
    if x <= gx0 or x >= gx1 or y <= gy0 or y >= gy1:
        return 0.0, 0.0

    w_w = smoothstep(303.5, 311.5, x)
    w_e = 1.0 - smoothstep(374.0, 397.0, x)
    w_s = smoothstep(-326.5, -305.5, y)
    t_court = smoothstep(352.0, 360.0, x)
    y_n1 = -225.5 + (-232.0 - (-225.5)) * t_court
    w_n = 1.0 - smoothstep(-235.0, y_n1, y)
    w = w_w * w_e * w_s * w_n
    if w <= 0.0:
        return 0.0, 0.0

    t_x = smoothstep(321.5, 325.5, x)
    y_top = -266.6 + (-267.4 - (-266.6)) * t_x
    y_bot = -276.0 + (-273.6 - (-276.0)) * t_x
    s = smoothstep(y_bot, y_top, y)
    target_z = CANTEEN_LOWER_Z + s * (AMH_UPPER_Z - CANTEEN_LOWER_Z)
    return w, target_z


def apply_amriteshwari_canteen_grade(x: float, y: float, base_z: float) -> float:
    """Apply the Amriteshwari uphill -> downhill slope -> Main Canteen flat ground grade."""
    gx0, gy0, gx1, gy1 = AMH_CANTEEN_GRADE_BBOX
    if not (gx0 < x < gx1 and gy0 < y < gy1):
        return base_z
    w, target_z = amriteshwari_canteen_grade(x, y)
    if w > 0.0:
        return base_z + w * (target_z - base_z)
    return base_z


def kashyapa_grade_weight(x: float, y: float) -> float:
    """Keep the five Kashyapa meshes level and ease into the lower cycle shed and palm grove."""
    # The rotated GLB spans E 459.7..571.7, N -36.5..99.2. Allow one fine terrain cell at its edges.
    d = math.hypot(max(455.0 - x, 0.0, x - 577.0), max(-42.0 - y, 0.0, y - 104.0))
    return 1.0 - smoothstep(0.0, 16.0, d)


def apply_kashyapa_grade(x: float, y: float, base_z: float) -> float:
    # The original site elevation at the GLB pivot (516, 31) in east_sector_cropped_v2.
    return base_z + kashyapa_grade_weight(x, y) * (4.44 - base_z)


def bhrigu_grade_weight(x: float, y: float) -> float:
    """1 on Bhrigu Bhavanam's level pad (building, courtyards, front plaza), easing to 0 over the blend."""
    ox, oy = campus_frame.BHRIGU_ORIGIN_XY
    ca, sa = math.cos(campus_frame.BHRIGU_ROT_RAD), math.sin(campus_frame.BHRIGU_ROT_RAD)
    dx, dy = x - ox, y - oy
    u, v = dx * ca + dy * sa, -dx * sa + dy * ca
    u0, u1, v0, v1 = campus_frame.BHRIGU_FLAT_UV
    d = math.hypot(max(u0 - u, 0.0, u - u1), max(v0 - v, 0.0, v - v1))
    return 1.0 - smoothstep(0.0, campus_frame.BHRIGU_BLEND_M, d)


def apply_bhrigu_grade(x: float, y: float, base_z: float) -> float:
    w = bhrigu_grade_weight(x, y)
    return base_z if w <= 0.0 else base_z + w * (campus_frame.BHRIGU_LEVEL_M - base_z)


class RoadBedGrade:
    """Level road bed along a smooth centreline: flat across the road, gently graded along it.

    The coarse (~30 m) terrain grid makes roads ripple and tilt sideways. This replaces the ground under a road
    with its own smooth long-section (the base terrain smoothed along the road) and a zero cross-fall, then eases
    back to the natural ground over `blend_m`. Weight is 0 at both ends so the bed fades into untouched terrain.
    """

    def __init__(
        self,
        centreline: list[tuple[float, float]],
        base_sampler: Any,
        flat_half_m: float = 4.8,
        blend_m: float = 10.0,
        end_taper_m: float = 32.0,
        smooth_sigma_m: float = 16.0,
        step_m: float = 3.0,
    ) -> None:
        pts: list[tuple[float, float]] = [centreline[0]]
        for (ax, ay), (bx, by) in zip(centreline, centreline[1:]):
            seg = math.hypot(bx - ax, by - ay)
            n = max(1, int(math.ceil(seg / step_m)))
            for k in range(1, n + 1):
                pts.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
        self.pts = pts
        self.s = [0.0]
        for p, q in zip(pts, pts[1:]):
            self.s.append(self.s[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        self.length = self.s[-1]
        self.flat_half_m, self.blend_m, self.end_taper_m = flat_half_m, blend_m, end_taper_m
        self.reach = flat_half_m + blend_m
        raw = [float(base_sampler(x, y)) for x, y in pts]
        # Gaussian-smoothed long-section (edge-clamped)
        sm: list[float] = []
        for i, si in enumerate(self.s):
            wsum = zsum = 0.0
            for j, sj in enumerate(self.s):
                d = sj - si
                if abs(d) > 3.0 * smooth_sigma_m:
                    continue
                w = math.exp(-0.5 * (d / smooth_sigma_m) ** 2)
                wsum += w
                zsum += w * raw[j]
            sm.append(zsum / wsum)
        self.z = sm
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.bbox = (min(xs) - self.reach, min(ys) - self.reach, max(xs) + self.reach, max(ys) + self.reach)

    def _nearest(self, x: float, y: float) -> tuple[float, float, float]:
        """(distance, arc-length s, bed z) of the closest point on the centreline."""
        best_d2, best_s, best_z = 1e18, 0.0, 0.0
        for i in range(len(self.pts) - 1):
            ax, ay = self.pts[i]
            bx, by = self.pts[i + 1]
            dx, dy = bx - ax, by - ay
            seg2 = dx * dx + dy * dy
            t = 0.0 if seg2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / seg2))
            px, py = ax + t * dx, ay + t * dy
            d2 = (x - px) ** 2 + (y - py) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_s = self.s[i] + t * (self.s[i + 1] - self.s[i])
                best_z = self.z[i] + t * (self.z[i + 1] - self.z[i])
        return math.sqrt(best_d2), best_s, best_z

    def weight_and_z(self, x: float, y: float) -> tuple[float, float]:
        x0, y0, x1, y1 = self.bbox
        if x < x0 or x > x1 or y < y0 or y > y1:
            return 0.0, 0.0
        d, s, z = self._nearest(x, y)
        if d >= self.reach:
            return 0.0, 0.0
        w = 1.0 if d <= self.flat_half_m else 1.0 - smoothstep(self.flat_half_m, self.reach, d)
        w *= smoothstep(0.0, self.end_taper_m, s) * smoothstep(0.0, self.end_taper_m, self.length - s)
        return w, z

    def apply(self, x: float, y: float, base_z: float) -> float:
        w, z = self.weight_and_z(x, y)
        return base_z if w <= 0.0 else base_z + w * (z - base_z)

    def touches_rect(self, x0: float, x1: float, y0: float, y1: float) -> bool:
        """True if any part of the bed's footprint (road + blend) can reach the rectangle."""
        bx0, by0, bx1, by1 = self.bbox
        if x1 < bx0 or x0 > bx1 or y1 < by0 or y0 > by1:
            return False
        for px, py in self.pts:
            dx = max(x0 - px, 0.0, px - x1)
            dy = max(y0 - py, 0.0, py - y1)
            if math.hypot(dx, dy) < self.reach + 1.0:
                return True
        return False


def build_reshaped_road_beds(raw_osm: dict[str, Any] | None, base_sampler: Any) -> list[RoadBedGrade]:
    """Road beds for every path re-drawn by config.PATH_FILLET (the smoothed span plus 60 m either side)."""
    beds: list[RoadBedGrade] = []
    if not raw_osm:
        return beds
    for feat in raw_osm.get("features", []):
        fid = str(feat.get("id", ""))
        if fid not in config.PATH_FILLET or feat.get("properties", {}).get("layer") != "path":
            continue
        coords, span = config.reshaped_path(feat)
        if span is None:
            continue
        a0 = span[0]
        b1 = min(span[1], len(coords) - 1)
        xy = [latlon_to_blender_xy(float(c[1]), float(c[0])) for c in coords[a0 : b1 + 1]]
        if len(xy) >= 2:
            beds.append(RoadBedGrade(xy, base_sampler))
    return beds
