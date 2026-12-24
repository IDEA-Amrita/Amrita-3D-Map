"""Configuration and coordinate helpers for the Amrita Campus 3D Map pipeline."""

from __future__ import annotations

import math
from pathlib import Path

# Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai)
BBOX: tuple[float, float, float, float] = (10.8965, 76.8935, 10.9095, 76.9075)  # (south, west, north, east)
ORIGIN: tuple[float, float] = (10.9027, 76.9006)  # local 3D world center (0, 0)

# Directory and file paths
PIPELINE_DIR: Path = Path(__file__).resolve().parent
REPO_ROOT: Path = PIPELINE_DIR.parent
DATA_DIR: Path = PIPELINE_DIR / "data"
RAW_OSM_PATH: Path = DATA_DIR / "raw_osm.json"
ELEVATION_PATH: Path = DATA_DIR / "elevation.json"
OVERRIDES_PATH: Path = PIPELINE_DIR / "overrides.json"
WEB_PUBLIC_DIR: Path = REPO_ROOT / "web" / "public"
CAMPUS_GLB_PATH: Path = WEB_PUBLIC_DIR / "models" / "campus.glb"
CAMPUS_META_PATH: Path = WEB_PUBLIC_DIR / "data" / "campus_meta.json"
WALK_GRAPH_PATH: Path = WEB_PUBLIC_DIR / "data" / "walk_graph.json"
TREES_JSON_PATH: Path = WEB_PUBLIC_DIR / "data" / "trees.json"
OVERTURE_PATH: Path = DATA_DIR / "overture_campus.json"
ROADS_MERGED_PATH: Path = DATA_DIR / "roads_merged.json"
STREETLAMP_JSON_PATH: Path = WEB_PUBLIC_DIR / "data" / "streetlamps.json"
DEBUG_BLEND_PATH: Path = PIPELINE_DIR / "debug_campus.blend"
HEROES_DIR: Path = PIPELINE_DIR / "heroes"
HERO_MODELS_DIR: Path = PIPELINE_DIR / "hero_models"
RENDERS_DIR: Path = PIPELINE_DIR / "renders"
REFS_DIR: Path = PIPELINE_DIR / "refs"

# Export budget limits
MAX_TRIANGLES: int = 320_000
MAX_GLB_BYTES: int = 2560 * 1024  # 2.5 MB (2,560 KB)

# External API settings
OVERTURE_STAC_URL: str = "https://stac.overturemaps.org/catalog.json"
OVERPASS_ENDPOINTS: list[str] = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
OPEN_METEO_ELEVATION_URL: str = "https://api.open-meteo.com/v1/elevation"
ELEVATION_GRID_SIZE: int = 25
ELEVATION_BATCH_SIZE: int = 80

USER_AGENT: str = "AmritaCampus3DMapPipeline/1.0 (Ettimadai Campus 3D Map; Python/requests)"

# Allowed override categories
VALID_CATEGORIES: tuple[str, ...] = (
    "academic",
    "hostel",
    "food",
    "sports",
    "admin",
    "landmark",
)

EARTH_RADIUS_M: float = 6378137.0

# Front-yard OSM paths & stray ponds suppressed inside AB-1's custom scalloped plaza clear_zone
AB1_FRONT_SUPPRESS_IDS: frozenset[str] = frozenset({
    "way/546394550",  # Old skinny striped fountain loop
    "way/528944019",  # Old striped entry stem (replaced by flared plaza entry road)
    "way/531088149",  # Stray footpath east of AB-1
    "way/531088154",  # Stray footpath east lawn
    "way/531088176",  # Stray footpath SE lawn
    "way/531088179",  # Stray footpath SW lawn
    "way/531088181",  # Stray footpath south-west lawn
    "way/531288690",  # Stray footpath west lawn
})
AB1_FRONT_WATER_SUPPRESS_IDS: frozenset[str] = frozenset({
    "way/531088129",  # Stray light-blue pond blob NE of plaza
    "way/531088183",  # Stray light-blue pond blob east of plaza
})


# OSM paths whose first N vertices are dropped (map way id -> N)
PATH_HEAD_TRIM: dict[str, int] = {
    "way/531088202": 1,  # Footpath drawn straight through the AB-2 Nataraja fountain
}

# OSM paths whose last N vertices are dropped (map way id -> N)
PATH_TAIL_TRIM: dict[str, int] = {
    "way/128964700": 1,  # Dead-end asphalt stub cutting into AB-2's paved north-middle courtyard (Gap 2)
}


# OSM paths whose wobbly vertices are replaced by one clean bend: id ->
#   (a0, a1, b0, b1, radius_m, step_m). The straight line through OSM vertices a0 -> a1 is extended until it meets
#   the straight line through b0 -> b1; the vertices strictly between a1 and b1 are dropped and the corner is
#   rounded with a circular arc of `radius_m` (sampled every `step_m`). The legs on both sides stay on their
#   original lines, so the road joins the rest of the network exactly where it did before.
PATH_FILLET: dict[str, tuple[int, int, int, int, float, float]] = {
    # Road along AB-3's East front: five OSM kinks (vertices 2-4) became one straight run + one gentle bend
    "way/380702781": (1, 2, 4, 5, 45.0, 3.0),
}

# OSM vertices surveyed in the wrong place: id -> {vertex index: (x, y) in Blender metres}. Junction vertices are
# listed under every way that shares them. PATH_INSERT_XY adds vertices after the given index.
# The road along the south of the Main Ground runs behind the sports pavilion (satellite and the owner's photos
# of 21 Dec 2026); the OSM line passes through it.
PATH_MOVE_XY: dict[str, dict[int, tuple[float, float]]] = {
    "way/528938315": {1: (298.4, -105.0), 2: (340.1, -102.3), 3: (345.3, -101.5)},
    "way/528938320": {10: (298.4, -105.0)},
    "way/528938983": {1: (345.3, -101.5)},
}
PATH_INSERT_XY: dict[str, tuple[int, list[tuple[float, float]]]] = {
    "way/528938315": (0, [(214.0, -108.5)]),
}


def _lonlat_to_xy(coord: list) -> tuple[float, float]:
    x_east, z_south = latlon_to_local_xz(float(coord[1]), float(coord[0]))
    return (x_east, -z_south)


def _xy_to_lonlat(x: float, y: float) -> list[float]:
    origin_lat, origin_lon = ORIGIN
    lat = origin_lat + math.degrees(y / EARTH_RADIUS_M)
    lon = origin_lon + math.degrees(x / (EARTH_RADIUS_M * math.cos(math.radians(origin_lat))))
    return [lon, lat]


def _fillet_replace(coords: list, spec: tuple[int, int, int, int, float, float]) -> tuple[list, tuple[int, int]]:
    """Apply a PATH_FILLET spec. Returns (new coords, (first, last) indices of the rebuilt span)."""
    a0, a1, b0, b1, radius, step = spec
    pa0, pa1 = _lonlat_to_xy(coords[a0]), _lonlat_to_xy(coords[a1])
    pb0, pb1 = _lonlat_to_xy(coords[b0]), _lonlat_to_xy(coords[b1])
    da = (pa1[0] - pa0[0], pa1[1] - pa0[1])
    db = (pb1[0] - pb0[0], pb1[1] - pb0[1])
    la, lb = math.hypot(*da), math.hypot(*db)
    da, db = (da[0] / la, da[1] / la), (db[0] / lb, db[1] / lb)
    # corner = pa1 + s * da = pb0 + t * db
    det = da[0] * (-db[1]) - da[1] * (-db[0])
    if abs(det) < 1e-9:
        return coords, (a1, a1)
    rx, ry = pb0[0] - pa1[0], pb0[1] - pa1[1]
    s = (rx * (-db[1]) - ry * (-db[0])) / det
    corner = (pa1[0] + s * da[0], pa1[1] + s * da[1])
    turn = math.atan2(da[0] * db[1] - da[1] * db[0], da[0] * db[0] + da[1] * db[1])  # signed, + = left
    tan_len = radius * math.tan(abs(turn) / 2.0)
    t_in = (corner[0] - da[0] * tan_len, corner[1] - da[1] * tan_len)
    # arc centre sits on the inside of the bend, `radius` from both tangent points
    side = 1.0 if turn > 0.0 else -1.0
    centre = (t_in[0] - da[1] * side * radius, t_in[1] + da[0] * side * radius)
    ang0 = math.atan2(t_in[1] - centre[1], t_in[0] - centre[0])
    n_arc = max(2, int(math.ceil(radius * abs(turn) / step)))
    arc = []
    for k in range(n_arc + 1):
        ang = ang0 + turn * (k / n_arc)
        arc.append(_xy_to_lonlat(centre[0] + radius * math.cos(ang), centre[1] + radius * math.sin(ang)))
    out = list(coords[: a1 + 1]) + arc + list(coords[b1:])
    return out, (a0, a1 + len(arc) + 1)


def reshaped_path(feature: dict) -> tuple[list, tuple[int, int] | None]:
    """Trimmed/re-drawn coordinates of a path plus the (first, last) index of any PATH_FILLET span."""
    coords = list((feature.get("geometry") or {}).get("coordinates") or [])
    fid = str(feature.get("id", ""))
    for index, xy in PATH_MOVE_XY.get(fid, {}).items():
        if index < len(coords):
            coords[index] = _xy_to_lonlat(*xy)
    if fid in PATH_INSERT_XY:
        after, points = PATH_INSERT_XY[fid]
        coords[after + 1 : after + 1] = [_xy_to_lonlat(*p) for p in points]
    span = None
    spec = PATH_FILLET.get(fid)
    if spec and len(coords) > max(spec[:4]):
        coords, span = _fillet_replace(coords, spec)
    head = PATH_HEAD_TRIM.get(fid, 0)
    tail = PATH_TAIL_TRIM.get(fid, 0)
    end = len(coords) - tail if tail > 0 else len(coords)
    if span is not None:
        span = (max(span[0] - head, 0), span[1] - head)
    return coords[head:end], span


def path_coords(feature: dict) -> list:
    """GeoJSON line coordinates of a path feature with the campus-specific trims / re-draws applied."""
    return reshaped_path(feature)[0]


def overpass_bbox_str() -> str:
    """Return BBOX formatted as 'south,west,north,east' for Overpass QL."""
    south, west, north, east = BBOX
    return f"{south},{west},{north},{east}"


def latlon_to_local_xz(lat: float, lon: float) -> tuple[float, float]:
    """Project (lat, lon) to local Three.js XZ meters around ORIGIN.

    Convention (right-handed Y-up):
      +X -> East (meters)
      +Z -> South, -Z -> North (meters)
    """
    origin_lat, origin_lon = ORIGIN
    lat_rad = math.radians(origin_lat)
    x = math.radians(lon - origin_lon) * EARTH_RADIUS_M * math.cos(lat_rad)
    z = -math.radians(lat - origin_lat) * EARTH_RADIUS_M
    return (x, z)


def local_xz_to_latlon(x_east: float, z_south: float) -> tuple[float, float]:
    """Project local Three.js XZ meters back to (lat, lon) degrees around ORIGIN."""
    origin_lat, origin_lon = ORIGIN
    lat = origin_lat - math.degrees(z_south / EARTH_RADIUS_M)
    lon = origin_lon + math.degrees(x_east / (EARTH_RADIUS_M * math.cos(math.radians(origin_lat))))
    return (round(lat, 6), round(lon, 6))
