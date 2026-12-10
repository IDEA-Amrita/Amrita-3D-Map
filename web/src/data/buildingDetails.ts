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
  "way/380702789": {
    highlights: [
      "Three parallel E–W academic wings around landscaped courtyards with reflecting water channel",
      "Connected via covered skybridge directly to Central Library and Mass Communication wing",
      "Hosts Sandeepani Hall, IT Labs I & II, ECE, EEE, and School of Physical Sciences",
    ],
    floorDirectory: [
      { level: "Ground", items: ["Main Porte-Cochere & Nataraja Forecourt", "IT Lab-I & II", "Sandeepani Hall"] },
      { level: "1st floor", items: ["ECE & EEE Classrooms and Labs", "Skybridge link to Central Library"] },
      { level: "2nd floor", items: ["School of Physical Sciences", "Mass Communication Wing link"] },
    ],
    source: { label: "Amrita Vishwa Vidyapeetham, Coimbatore (amrita.edu)" },
  },
  "way/380702790": {
    highlights: [
      "Central atrium capped by a glass pyramid skylight overlooking the Library Mandapam",
      "Full lower-ground Basement floor with research labs, study/seminar rooms, archive stacks, and a separate accessible ramp entrance",
      "Includes Amritanjali Hall, Digital Library, and Group Discussion Rooms",
    ],
    floorDirectory: [
      { level: "Basement", items: ["Research & Bio-sensor Labs", "Archive Stacks, Seminar & Study Rooms", "Accessible West Ramp & Sunken Moat Entrances"] },
      { level: "Ground", items: ["Reading Hall 1 & 2", "Circulation & Acquisition Sections", "Periodical & Back Volumes (Stack G/GM)"] },
      { level: "1st floor", items: ["Digital Library & Reference Section", "Stacks A–D, Computer Science & Competitive Exams"] },
    ],
    source: {
      label: "Amrita Central Library Handbook (amrita.edu)",
      url: "https://www.amrita.edu/campus/coimbatore/library/",
    },
  },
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
