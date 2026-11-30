/**
 * Optional, sourced enrichment for building info cards.
 *
 * Only add facts that come from a citable source (university pages, official PDFs) or the project's own
 * verified references. Every field is optional and the card hides sections that have no data, so leave a
 * field out rather than guessing. Photos go in web/public/photos/ and must be ones you have rights to use.
 */

export interface FloorEntry {
  level: string; // e.g. "Ground", "1st floor"
  items: string[];
}

export interface BuildingDetails {
  highlights?: string[];
  hours?: string;
  photo?: { src: string; alt: string; credit?: string };
  floorDirectory?: FloorEntry[];
  source?: { label: string; url?: string };
}

const AEROSPACE: BuildingDetails = {
  highlights: [
    "Department of Aerospace Engineering labs",
    "Department facilities include wind tunnels and an aircraft training hangar",
    "Training aircraft: MiG-23 fighter and Kamov Ka-25 helicopter, plus jet engines for study",
  ],
  source: { label: "Amrita Department of Aerospace Engineering (amrita.edu)" },
};

const SPORTS_SHEET = {
  label: "Amrita sports facilities, Coimbatore (2026)",
  url: "https://webfiles.amrita.edu/2026/03/sports-facility-cbr.pdf",
};

export const BUILDING_DETAILS: Record<string, BuildingDetails> = {
  "way/380925379": AEROSPACE,
  "way/380925380": AEROSPACE,
  "custom/aerospace-labs-south": AEROSPACE,
  "place/main-ground": {
    highlights: ["400 m athletics track", "Natural-grass football field", "Cricket field on the west side"],
    source: SPORTS_SHEET,
  },
  "place/tennis-courts": {
    highlights: ["Two hard courts side by side", "Synthetic surface with floodlights"],
    source: SPORTS_SHEET,
  },
  "place/swimming-pool": {
    highlights: ["Olympic-standard swimming pool"],
    source: SPORTS_SHEET,
  },
  "place/yagnavalkya-courts": {
    highlights: [
      "Acrylic basketball court, dirt court and futsal turf south of the road",
      "Renovated volleyball court and an earth basketball court to the north",
    ],
    source: { label: "Satellite imagery (project reference)" },
  },
};

export function getBuildingDetails(id: string): BuildingDetails | null {
  return BUILDING_DETAILS[id] ?? null;
}
