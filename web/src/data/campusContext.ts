/**
 * Verified Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai) campus context for the AI Guide.
 * Full reference document: docs/CAMPUS_AI_CONTEXT.md
 */

export const TRANSCRIPTION_HINTS =
  "AB-1, AB-2, AB-3, AB-4, ASB, Sopanam, Samudra, Prasada, CIR, Pandal, Anokha Hub, " +
  "Amriteshwari Hall, Central Library, Kashyapa, Bhrigu, Yagnavalkya, Nachiketas, Vyasa, " +
  "Agasthya, Gauthama, Vasishta, Gargi, Maitheyi, Adithi, Arogya Sadhanam, Dhanlaxmi Bank, " +
  "KB Mess, Ganga Mess, Main Gate, Ettimadai";

/**
 * Compact, high-signal routing & disambiguation reference injected into TRIP_SYSTEM_PROMPT.
 * Kept short so free-tier and fast Gemini calls stay crisp and well under token budgets.
 */
export const CAMPUS_ROUTING_CONTEXT = [
  "Campus layout & key buildings (Ettimadai, Coimbatore):",
  "- Academic: AB-1 (School of Engineering: Mech/Aero/Civil/Chem, Student Affairs; SE — NOT ASB), AB-2 (ECE/EEE/Physical Sciences; NW, skybridge to Central Library, footbridge to IT Canteen), AB-3 (School of Computing/CSE & International School of Law; far NW), AB-4 (School of AI; NE near Main Sports Ground & Bhrigu), ASB (Amrita School of Business / MBA; N-central, 50m W of MBA Canteen), CIR (Placements; N of ASB), Aerospace Hangar / Lab 2 / Aerospace South (E lab strip).",
  "- Public pure-veg canteens: Main Canteen (Sopanam; best for AB-1/Main Gate/east hostels), IT Canteen (Samudra; best for AB-2/AB-3/Library/Swimming Pool/west), MBA Canteen (Prasada/ASB Canteen; best for ASB/CIR/AB-4/Pandal, 50m from ASB), Night Canteen (late snacks near Agasthya/Gauthama).",
  "- Dining rules: NEVER route hungry students to Central Kitchen or Ashram Annex & Coconut Store. Prefer public canteens over resident hostel messes (KB Mess, Agastya/Gautama Mess, Ganga Mess).",
  "- Services & landmarks: Central Library, Amriteshwari Hall (auditorium + Ganga Mess GF), Amrita Pandal (convocation), Anokha Hub (techfest/parcels), Amenity Complex (General Store, Amrita Clinic/pharmacy/stationery), Dhanlaxmi Bank & Post Office (Main Gate), SBI ATM (AB-1 north), Main Sports Ground, Tennis Courts, Swimming Pool, Yagnavalkya Courts, Arogya Sadhanam (west boys gym/badminton), Amrita Boys Gym (PE dept).",
  "- Hostels: Boys (Kashyapa, Bhrigu, Yagnavalkya, Nachiketas, Vyasa Maharishi, Agasthya, Gauthama, Vasishta); Girls (Gargi, Maitheyi/Maitreyi, Adithi). Ignore stale OSM tags (Yagnavalkya & Gauthama are hostels, NOT Mass Comm).",
  '- Speech stutters: normalize repeated/spaced acronyms ("ab ab 3" -> "AB-3", "ab 2" -> "AB-2", "a b 4" -> "AB-4"). "eat at ASB" -> {"kind":"category_near","category":"food","subtype":"canteen","anchor":"ASB"} (resolves to MBA Canteen / Prasada).',
].join("\n");

export interface CampusKbEntry {
  id?: string;
  title: string;
  aliases: string[];
  quadrant: string;
  summary: string;
}

export const CAMPUS_KB_ENTRIES: ReadonlyArray<CampusKbEntry> = [
  {
    id: "way/380925364",
    title: "Academic Block 1 (AB-1)",
    aliases: ["ab1", "ab-1", "academic block 1", "soe", "school of engineering", "student affairs", "mechanical", "civil", "chemical", "aerospace"],
    quadrant: "South-East",
    summary: "4F flagship School of Engineering quadrangle (Mech, Aero, Civil, Chem, CAD/computing labs, Student Affairs & Admissions). Close to Main Canteen/Sopanam (115m SE), Amriteshwari Hall (110m E), Anokha Hub (140m NW), and Saraswati Statue. Ignore stale OSM tag 'Amrita School of Business' on AB-1.",
  },
  {
    id: "way/380702789",
    title: "Academic Block 2 (AB-2)",
    aliases: ["ab2", "ab-2", "academic block 2", "ece", "eee", "sandeepani", "physical sciences", "physics", "maths"],
    quadrant: "North-West terrace",
    summary: "4F complex for ECE, EEE, and School of Physical Sciences (Sandeepani Hall, IT Labs I & II). Linked to Central Library (77m E) via covered skybridge and to IT Canteen/Samudra (111m NW) via covered green footbridge.",
  },
  {
    id: "way/380829415",
    title: "Academic Block 3 (AB-3)",
    aliases: ["ab3", "ab-3", "academic block 3", "cse", "computing", "school of computing", "law", "isl", "mass comm"],
    quadrant: "Far North-West foothills",
    summary: "4F School of Computing (CSE/IT smart classrooms, PG labs) & International School of Law. 125m W of Swimming Pool, 145m N of IT Canteen/Samudra (closest food stop; Main Canteen is ~967m away).",
  },
  {
    id: "custom/academic-block-4",
    title: "Academic Block 4 (AB-4)",
    aliases: ["ab4", "ab-4", "academic block 4", "school of ai", "ai block", "artificial intelligence"],
    quadrant: "North-East",
    summary: "5F Amrita School of Artificial Intelligence (AI dean/faculty, workstations, round north tower). Closest food stop is MBA Canteen/Prasada (218m W). Near Main Sports Ground (221m SW) & Bhrigu Bhavanam (186m E).",
  },
  {
    id: "way/380829759",
    title: "Amrita School of Business (ASB)",
    aliases: ["asb", "mba", "mba block", "business school", "management"],
    quadrant: "North-East / Central ridge",
    summary: "4F management & MBA school around an open courtyard. Directly beside MBA Canteen/Prasada (50m E), Amrita Pandal (85m E), and south of CIR (111m N). Do NOT confuse with AB-1.",
  },
  {
    id: "way/546394562",
    title: "Main Canteen (Sopanam)",
    aliases: ["sopanam", "main canteen", "mc", "food", "eat", "lunch", "breakfast", "dinner", "canteen"],
    quadrant: "South-East",
    summary: "Primary pure-veg octagonal campus canteen (Sopanam) with pre-order counter pickup. Best food stop for AB-1 (115m SE), Amriteshwari Hall (45m S), Main Gate (381m NE), Maitheyi, and Nachiketas.",
  },
  {
    id: "way/1080744354",
    title: "IT Canteen (Samudra)",
    aliases: ["samudra", "it canteen", "ab2 canteen", "food", "eat", "lunch", "canteen"],
    quadrant: "North-West terrace",
    summary: "Pure-veg dining pavilion (Samudra) serving AB-2 (111m NW via covered footbridge), AB-3 (145m S), Central Library (153m NW), Swimming Pool (139m SW), and Adithi Bhavanam.",
  },
  {
    id: "way/380829760",
    title: "MBA Canteen (Prasada / ASB Canteen)",
    aliases: ["prasada", "mba canteen", "asb canteen", "food", "eat", "lunch", "canteen"],
    quadrant: "North-East academic corridor",
    summary: "Pure-veg canteen (Prasada) immediately beside ASB (50m E), Amrita Pandal (41m W), south of CIR (98m S), and closest canteen to AB-4 (218m W).",
  },
  {
    title: "Night Canteen (Hero Landmark)",
    aliases: ["night canteen", "late night", "snack", "snacks", "agasthya night canteen"],
    quadrant: "Western boys' hostels",
    summary: "Small pure-veg late-hours snack kiosk beside the SE corner of Agasthya Bhavanam and south of Gauthama Bhavanam. Not an interactive building ID yet; route near Agasthya/Gauthama.",
  },
  {
    id: "way/380702790",
    title: "Central Library",
    aliases: ["library", "central library", "books", "study", "digital library", "reading room"],
    quadrant: "North-West terrace",
    summary: "3F + basement flagship library (~1,000 seats, AC Digital Library, Amritanjali Hall, glass pyramid atrium). Linked to AB-2 (77m W) via covered skybridge; closest food stop is IT Canteen/Samudra (153m NW).",
  },
  {
    id: "way/380925370",
    title: "Amriteshwari Hall & Ganga Mess",
    aliases: ["amriteshwari", "auditorium", "seminar hall", "ganga mess", "staff mess"],
    quadrant: "South-East",
    summary: "4F campus auditorium/event block east of AB-1 (110m W) and north of Main Canteen/Sopanam (45m S). Ground floor houses Ganga Mess / Staff Mess (restricted dining; students should prefer Sopanam).",
  },
  {
    id: "way/380829758",
    title: "Amrita Pandal",
    aliases: ["pandal", "pandhal", "convocation", "event hall"],
    quadrant: "North-East corridor",
    summary: "Large open-sided convocation & mega-event shed immediately east of MBA Canteen/Prasada (41m W) and ASB (85m W), west of AB-4 (180m W).",
  },
  {
    id: "way/380926301",
    title: "Anokha Hub",
    aliases: ["anokha", "anokha hub", "parcel", "delivery", "amazon", "flipkart", "courier", "festival"],
    quadrant: "South-Central/East",
    summary: "Festival hall, student activity center, and parcel/delivery hub south of Amenity Complex (55m N), NW of AB-1 (140m NW), east of Central Kitchen.",
  },
  {
    id: "way/380829757",
    title: "Corporate and Industry Relations (CIR)",
    aliases: ["cir", "placement", "placements", "interview", "internship", "training"],
    quadrant: "North-East ridge",
    summary: "3F pink block with barrel-vaulted atrium handling placements, internships, and corporate recruitment. Directly north of ASB (111m S) and MBA Canteen/Prasada (98m S).",
  },
  {
    id: "way/380702842",
    title: "Amenity Complex, General Store & Amrita Clinic",
    aliases: ["amenity complex", "general store", "store", "stationery", "grocery", "clinic", "doctor", "pharmacy", "medical", "sick", "ambulance"],
    quadrant: "South-Central/East",
    summary: "2F student convenience & healthcare hub with General Store (stationery, toiletries, snacks) and Amrita Clinic/Dispensary (24h pharmacy/medical aid). Ambulance Yard is 32m NW behind it.",
  },
  {
    id: "way/531088187",
    title: "Office Building, Dhanlaxmi Bank & Post Office",
    aliases: ["bank", "dhanlaxmi", "dlb", "post office", "postal", "atm", "cash", "campus office"],
    quadrant: "South Entrance (Main Gate)",
    summary: "2F public service building right inside Main Gate (42m N) housing Dhanlaxmi Bank + ATM, Amrita Nagar Post Office, and admin offices. (A separate SBI ATM kiosk sits at AB-1 north courtyard.)",
  },
  {
    id: "way/380925379",
    title: "Aerospace Hangar, Lab 2 & Aerospace South",
    aliases: ["aerospace", "hangar", "hanger", "mig-23", "helicopter", "lab 2", "robotics", "mechatronics", "aero"],
    quadrant: "East lab strip",
    summary: "Three-building strip east across Play Ground Road from Main Sports Ground: Aerospace Hangar (MiG-23, Ka-25 helicopter, jet engines), Lab 2 (Robotics/Mechatronics), and South Lab Block.",
  },
  {
    id: "way/380926299",
    title: "Chemical Labs, Foundry & Lathe Workshops",
    aliases: ["chemical lab", "foundry", "sae shed", "amrita racing", "lathe", "workshop", "machine shop", "materials lab"],
    quadrant: "South-East workshop zone",
    summary: "Multi-shed practical labs & workshops behind AB-1: Chemical Lab, Foundry, Materials Lab, No. 5 SAE Shed / Amrita Racing, and Lathe/Mechanical Machine Shop.",
  },
  {
    id: "place/main-ground",
    title: "Main Sports Ground & Courts",
    aliases: ["main ground", "sports ground", "playground", "football", "cricket", "track", "tennis", "yagnavalkya courts", "basketball", "futsal", "volleyball"],
    quadrant: "East / South-East",
    summary: "400m athletics track, grass football pitch, cricket field (west). Also: floodlit twin Tennis Courts west of AB-1, and 5-court Yagnavalkya cluster (basketball, volleyball, futsal turf) near KB Mess.",
  },
  {
    id: "place/swimming-pool",
    title: "Swimming Pool Complex",
    aliases: ["swimming pool", "pool", "olympic pool", "swim"],
    quadrant: "North-West foothills",
    summary: "Open-air Olympic-standard 50m pool + toddler pool, 125m E of AB-3 (connected by arched bridge), 139m NE of IT Canteen/Samudra, 149m S of Adithi Bhavanam.",
  },
  {
    id: "way/380829426",
    title: "Arogya Sadhanam & Boys Gym",
    aliases: ["arogya", "aroyga", "badminton", "gym", "boys gym", "fitness", "workout", "physical education"],
    quadrant: "West & Central-East",
    summary: "Two boys' gyms: Arogya Sadhanam (2F gym + indoor badminton complex, far W near Vasishta) and Dept of Physical Education & Boys Gym (central-E beside Amenity Complex).",
  },
  {
    title: "Campus Hostels (Bhavanams)",
    aliases: ["hostel", "bhavanam", "kashyapa", "kasyapa", "bhrigu", "yagnavalkya", "yagnavalkiya", "nachiketas", "vyasa", "agasthya", "agastya", "gauthama", "gautama", "vasishta", "gargi", "maitheyi", "maitreyi", "mythreyi", "adithi", "aditi", "guest house"],
    quadrant: "East, West & Central",
    summary: "Boys: Kashyapa (1st-yr UG, far E), Bhrigu (AC, far NE), Yagnavalkya & Nachiketas & Vyasa Maharishi (E/SE), Agasthya & Gauthama & Vasishta (W). Girls: Gargi (central), Maitheyi/Maitreyi (S-central), Adithi (far N). Note: Yagnavalkya & Gauthama are hostels, NOT Mass Comm.",
  },
  {
    id: "way/380702809",
    title: "Central Kitchen & Non-Public Dining Note",
    aliases: ["central kitchen", "steam kitchen", "coconut store", "mess", "kb mess", "agastya mess", "gautama mess"],
    quadrant: "Various",
    summary: "Central Kitchen (S-central) and Ashram Annex & Coconut Store are back-of-house supply sites — NEVER recommend them to hungry students. Hostel messes (KB Mess, Agastya/Gautama Mess, Ganga Mess) mainly serve registered residents/staff; prefer public pure-veg canteens (Sopanam, Samudra, Prasada, Night Canteen).",
  },
];

const FOOD_QUESTION_RE = /\b(eat|food|lunch|breakfast|dinner|hungry|snack|canteen|mess|coffee|tea|chai|juice|sopanam|samudra|prasada)\b/i;

/**
 * Append the most relevant verified campus knowledge-base entries to the live `/api/ai-chat` context.
 */
export function buildCampusChatContext(question: string, existingContext = ""): string {
  const q = question.toLowerCase();
  const qTokens = new Set(q.match(/[a-z0-9-]+/g) ?? []);
  const wantFood = FOOD_QUESTION_RE.test(q);

  const scored = CAMPUS_KB_ENTRIES.map((entry) => {
    let score = 0;
    for (const alias of entry.aliases) {
      if (q.includes(alias)) score += alias.includes(" ") ? 4 : 3;
      else if (qTokens.has(alias)) score += 2;
    }
    if (wantFood && (entry.id === "way/546394562" || entry.id === "way/1080744354" || entry.id === "way/380829760" || entry.id === "way/380702809")) {
      score += 2;
    }
    return { entry, score };
  })
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 5)
    .map((item) => `- ${item.entry.title} (${item.entry.quadrant}): ${item.entry.summary}`);

  const parts: string[] = [];
  if (existingContext.trim()) parts.push(existingContext.trim());
  if (scored.length > 0) {
    parts.push(`Verified campus notes:\n${scored.join("\n")}`);
  }
  parts.push("Important: Do not fabricate room numbers, exam seating, fees, curfews, or exact opening hours — direct users to AUMS or the campus dining portal for live timings.");
  return parts.join("\n\n").slice(0, 2600);
}
