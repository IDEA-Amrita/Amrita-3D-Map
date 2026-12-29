import type { BuildingMeta, FilterCategory } from "@/types/campus";

function canonicalPlaceKey(name: string): string {
  return name
    .toLowerCase()
    .replace(/\s*\([^)]*(?:wing|annex|annexe|north|south|east|west)[^)]*\)\s*/g, " ")
    .replace(/\s*[-–]\s*(?:north|south|east|west)\s*$/g, "")
    .replace(/\bannexe?\b/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * Deduplicated named places (both buildings and outdoor venues) for a category filter.
 * Returns an empty array for `"all"`.
 */
export function getCategoryPlaces(
  buildings: BuildingMeta[],
  category: FilterCategory,
): BuildingMeta[] {
  if (category === "all") {
    return [];
  }
  const byKey = new Map<string, BuildingMeta>();
  for (const b of buildings) {
    if (!b.isNamed || b.category !== category) {
      continue;
    }
    const key = canonicalPlaceKey(b.name);
    const existing = byKey.get(key);
    if (!existing || b.boundingRadius > existing.boundingRadius) {
      byKey.set(key, b);
    }
  }
  return Array.from(byKey.values()).sort((a, b) => a.name.localeCompare(b.name));
}

const SHORT_LABEL_OVERRIDES: Array<[RegExp, string]> = [
  [/^academic block\s*1\b/i, "AB-1"],
  [/^academic block\s*2\b/i, "AB-2"],
  [/^academic block\s*3\b/i, "AB-3"],
  [/^academic block\s*4\b/i, "AB-4"],
  [/^amrita school of business\b/i, "ASB"],
  [/^aerospace\s*&\s*mechanical labs/i, "Aerospace Labs"],
  [/^amrita automotive research/i, "AARTC"],
  [/^chemical labs\s*&\s*foundry/i, "Chemical Labs"],
  [/^lathe\s*&\s*mechanical workshops/i, "Mech Workshops"],
  [/^mechanical\s*&\s*robotics lab/i, "Mech & Robotics"],
  [/^arogya sadhanam/i, "Arogya Sadhanam"],
  [/^department of physical education/i, "Boys Gym / PE"],
  [/^physical education annex/i, "PE Annex"],
  [/^agasthya\s*&\s*gauthama bhavanam mess/i, "Agasthya-Gauthama Mess"],
  [/^guest house dining hall/i, "Guest House Dining"],
  [/^ashram annex\s*&\s*coconut store/i, "Coconut Store"],
  [/^main sports ground$/i, "Sports Ground"],
  [/^new hostel\b/i, "New Hostel"],
  [/^staff quarters\s*\(link rd/i, "Staff Quarters"],
];

export function getCategoryShortLabel(building: BuildingMeta): string {
  const trimmed = building.name.trim();
  for (const [pattern, short] of SHORT_LABEL_OVERRIDES) {
    if (pattern.test(trimmed)) {
      return short;
    }
  }
  if (trimmed.length <= 24) {
    return trimmed;
  }
  return trimmed.replace(/\s*\([^)]*\)\s*/g, "").trim().slice(0, 24).trimEnd() + "…";
}

/**
 * Computes a camera target and overview offset that cleanly frames a set of campus places.
 */
export function computePlacesFraming(places: BuildingMeta[]): {
  center: [number, number, number];
  offset: [number, number, number];
} | null {
  if (places.length === 0) {
    return null;
  }
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let sumY = 0;

  for (const p of places) {
    const [x, y, z] = p.center;
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (z < minZ) minZ = z;
    if (z > maxZ) maxZ = z;
    sumY += y;
  }

  const cx = (minX + maxX) / 2;
  const cy = sumY / places.length;
  const cz = (minZ + maxZ) / 2;
  const span = Math.max(maxX - minX, maxZ - minZ, 120);
  const dist = Math.max(260, Math.min(1040, span * 1.18));

  return {
    center: [cx, cy, cz],
    offset: [dist * 0.36, dist * 0.84, dist * 0.68],
  };
}
