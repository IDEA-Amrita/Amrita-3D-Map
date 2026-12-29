/**
 * Single source of truth for Amrita Coimbatore (Ettimadai) canteen names & aliases.
 * Primary display names stay the ones students search for most (Main Canteen, IT Canteen, MBA Canteen),
 * while official campus names (Sopanam, Samudra, Prasada) serve as subtitles and search/AI aliases.
 */

export interface CanteenBrand {
  id: string;
  commonName: string;
  officialName: string;
  aliases: string[];
}

export const CANTEEN_BRANDING: readonly CanteenBrand[] = [
  {
    id: "way/546394562",
    commonName: "Main Canteen",
    officialName: "Sopanam",
    aliases: ["sopanam", "sopanam canteen", "sopanam main canteen", "main canteen", "mc"],
  },
  {
    id: "way/1080744354",
    commonName: "IT Canteen",
    officialName: "Samudra",
    aliases: ["samudra", "samudra canteen", "it canteen", "ab2 canteen"],
  },
  {
    id: "way/380829760",
    commonName: "MBA Canteen",
    officialName: "Prasada",
    aliases: ["prasada", "prasada canteen", "mba canteen", "asb canteen"],
  },
] as const;

const BRAND_BY_ID = new Map(CANTEEN_BRANDING.map((item) => [item.id, item]));

/** Drop-in alias rules ready to be spread into `KNOWN_ALIAS_RULES` inside `search.ts`. */
export const CANTEEN_ALIAS_RULES: Array<[RegExp, string[]]> = [
  [/main canteen/i, ["sopanam", "sopanam canteen", "sopanam main canteen", "main canteen", "mc"]],
  [/it canteen/i, ["samudra", "samudra canteen", "it canteen", "ab2 canteen"]],
  [/mba canteen/i, ["prasada", "prasada canteen", "mba canteen", "asb canteen"]],
];

/** Format a canteen name with its official name appended when helpful (e.g. `"Main Canteen (Sopanam)"`). */
export function formatCanteenLabel(id: string, fallbackName: string): string {
  const brand = BRAND_BY_ID.get(id);
  if (!brand) {
    return fallbackName;
  }
  if (fallbackName.toLowerCase().includes(brand.officialName.toLowerCase())) {
    return fallbackName;
  }
  return `${brand.commonName} (${brand.officialName})`;
}

/** Resolve any common or official canteen alias directly to its building ID. */
export function resolveCanteenIdByAlias(text: string): string | null {
  const normalized = text.toLowerCase().replace(/[^a-z0-9\s]/g, " ").replace(/\s+/g, " ").trim();
  if (!normalized) {
    return null;
  }
  for (const item of CANTEEN_BRANDING) {
    if (
      item.aliases.some((alias) => normalized === alias || normalized.includes(alias))
    ) {
      return item.id;
    }
  }
  return null;
}
