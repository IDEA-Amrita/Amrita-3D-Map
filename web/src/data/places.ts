import type { BuildingMeta } from "@/types/campus";

/**
 * Searchable, selectable, routable outdoor places that are not buildings in campus_meta.json.
 * Positions are local Three.js coordinates (x east, z south) taken from the pipeline heroes:
 *   - Main Sports Ground: pipeline/heroes/main_ground.py TRACK_CENTER (310.6, 10.7 Blender XY)
 *   - Tennis courts: pipeline/heroes/tennis_courts.py CENTER_XY (124.4, -349.3)
 *   - Swimming pool: pipeline/heroes/swimming_pool.py forecourt area
 *   - Yagnavalkya roadside courts: pipeline/heroes/yagnavalkya_courts.py court centres
 * Each gets a unique meshName that matches no baked mesh, so the 3D model simply has nothing to highlight.
 */
function place(
  id: string,
  name: string,
  subtitle: string,
  center: [number, number, number],
  boundingRadius: number,
  tags: string[],
): BuildingMeta {
  return {
    id,
    meshName: `PLACE_${id.replace(/[^a-z0-9]/gi, "_")}`,
    name,
    subtitle,
    source: "custom",
    isNamed: true,
    category: "sports",
    tags,
    departments: [],
    floors: 0,
    heightM: 0,
    center,
    boundingRadius,
  };
}

export const OUTDOOR_PLACES: BuildingMeta[] = [
  place(
    "place/main-ground",
    "Main Sports Ground",
    "Athletics track, football and cricket field",
    [310.6, -2.6, -10.7],
    105,
    ["ground", "main ground", "playground", "sports ground", "track", "athletics", "football", "cricket", "stadium"],
  ),
  place(
    "place/tennis-courts",
    "Tennis Courts",
    "Twin floodlit hard courts west of AB-1",
    [124.4, -4.5, 349.3],
    30,
    ["tennis", "courts", "floodlit"],
  ),
  place(
    "place/swimming-pool",
    "Swimming Pool",
    "Campus swimming pool",
    [-215.0, 13.6, -365.0],
    40,
    ["pool", "swimming", "swim"],
  ),
  place(
    "place/yagnavalkya-courts",
    "Yagnavalkya Courts",
    "Basketball, volleyball and futsal courts by Yagnavalkya Bhavanam",
    [393.5, 0.1, 191.5],
    45,
    ["basketball", "volleyball", "futsal", "turf", "courts", "yagnavalkya courts"],
  ),
];

/**
 * Kashyapa's 3D model is a hand-made GLB merged into the map, so the pipeline emits no card for it.
 * CampusModel.tsx links its meshes to these entries.
 */
function hostel(
  id: string,
  name: string,
  subtitle: string,
  floors: number,
  center: [number, number, number],
  boundingRadius: number,
  tags: string[],
): BuildingMeta {
  return {
    ...place(id, name, subtitle, center, boundingRadius, tags),
    meshName: `BLDG_${id.replace(/[^a-z0-9]/gi, "_")}`,
    category: "hostel",
    floors,
    heightM: floors * 3.6,
  };
}

OUTDOOR_PLACES.push(
  hostel(
    "custom/kashyapa-bhavanam",
    "Kashyapa Bhavanam",
    "First-year UG boys' hostel",
    4,
    [608.5, 9.2, -62.0],
    95,
    ["Kashyapa Bhavan", "Kashyapa", "First-Year Boys Hostel", "UG Boys Hostel"],
  ),
  hostel(
    "custom/kashyapa-annexe",
    "Kashyapa Bhavan Annexe",
    "Annexe wing of Kashyapa Bhavanam",
    3,
    [543.0, 9.6, -21.0],
    55,
    ["Kashyapa Annexe", "Kashyapa", "Hostel Services"],
  ),
);

export const PLACE_IDS = new Set(OUTDOOR_PLACES.map((p) => p.id));

/** Shortcuts shown in the search dropdown before typing (replaces the old floating quick-jump bar). */
export const POPULAR_PLACES: Array<{ id: string; label: string }> = [
  { id: "hero/main-gate", label: "Main Gate" },
  { id: "way/380925364", label: "AB-1" },
  { id: "way/380702789", label: "AB-2" },
  { id: "way/380829415", label: "AB-3" },
  { id: "custom/academic-block-4", label: "AB-4" },
  { id: "way/380702790", label: "Central Library" },
  { id: "way/546394562", label: "Main Canteen" },
  { id: "place/main-ground", label: "Sports Ground" },
  { id: "way/380925366", label: "Hostels" },
];
