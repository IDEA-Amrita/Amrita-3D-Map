import type { BuildingCategory, BuildingMeta, FilterCategory } from "@/types/campus";

const STOPWORDS = new Set(["of", "and", "for", "the", "in", "at", "to", "a", "an"]);

/** Nicknames and abbreviations students actually type. Matched against the building name. */
const KNOWN_ALIAS_RULES: Array<[RegExp, string[]]> = [
  [/academic block\s*1/i, ["ab1", "ab-1", "ab 1", "soe", "engineering", "school of engineering", "block 1", "mechanical", "civil", "chemical", "aerospace"]],
  [/academic block\s*2/i, ["ab2", "ab-2", "ab 2", "block 2", "ece", "eee", "sandeepani", "physical sciences", "mass comm", "it lab"]],
  [/academic block\s*3/i, ["ab3", "ab-3", "ab 3", "computing", "cse", "computer science", "cyber", "data science", "ai", "isl", "law", "block 3"]],
  [/academic block\s*4/i, ["ab4", "ab-4", "ab 4", "artificial intelligence", "ai", "robotics", "block 4"]],
  [/school of business/i, ["asb", "mba", "mba block", "business", "business school", "management"]],
  [/corporate and industry relations/i, ["cir", "placement", "placements", "training and placement"]],
  [/pandh?al/i, ["pandal", "pandhal", "convocation", "events"]],
  [/mba canteen/i, ["asb canteen", "mba canteen", "prasada", "prasada canteen"]],
  [/central library/i, ["cl", "lib", "library", "books", "reading room", "study"]],
  [/amriteshwari hall/i, ["hall", "auditorium", "amriteshwari", "seminar hall", "ganga mess", "staff mess"]],
  [/amenity complex|clinic/i, ["clinic", "campus clinic", "hospital", "doctor", "medical", "pharmacy", "general store", "store", "stationery", "grocery"]],
  [/anokha hub/i, ["parcel", "delivery", "parcel delivery", "parcel pickup", "amazon", "flipkart", "courier", "anokha"]],
  [/ashram(?!\s*(?:office|annex))/i, ["temple", "ashram", "prayer", "meditation"]],
  [/automative|automotive/i, ["aartc", "automotive", "automative", "auto", "vehicle lab"]],
  [/aroyga|arogya/i, ["arogya", "aroyga", "arogya sadhanam", "gym", "fitness", "badminton", "indoor badminton"]],
  [/boys gym/i, ["gym", "fitness", "workout"]],
  [/dhanlaxmi/i, ["bank", "atm", "dlb", "post office", "cash", "money", "cheque"]],
  [/agastya|agasthya/i, ["agastya", "agasthya"]],
  [/gautama|gauthama/i, ["gautama", "gauthama"]],
  [/adithi/i, ["adithi", "aditi", "girls hostel"]],
  [/maitheyi|maitreyi|mythreyi/i, ["maitreyi", "maitheyi", "mythreyi", "girls hostel"]],
  [/gargi/i, ["gargi", "girls hostel"]],
  [/kashyapa/i, ["kashyapa", "kasyapa", "first year hostel", "fresher hostel", "1st year hostel"]],
  [/yagnavalkya/i, ["yb", "yagnavalkya", "yagnavalkiya"]],
  [/nachiketas/i, ["nb", "nachiketas"]],
  [/kb\s*mess/i, ["kb mess", "yagnavalkya mess"]],
  [/aerospace/i, ["aero", "aerospace", "aero labs", "wind tunnel", "hangar", "aircraft", "mig"]],
  [/fabrication/i, ["fab", "workshop"]],
  [/lathe|mechanical workshop/i, ["workshop", "machine shop", "lathe", "mech workshop"]],
  [/chemical labs/i, ["chem lab", "foundry", "chemical", "sae shed", "amrita racing", "materials lab"]],
  [/guest house/i, ["gh", "guest", "guest house", "visitors"]],
  [/main gate/i, ["gate", "entrance", "main entrance", "security"]],
  [/parking/i, ["parking", "car park", "bike parking"]],
  [/it canteen/i, ["it canteen", "ab2 canteen", "samudra", "samudra canteen", "samudra it canteen"]],
  [/main canteen/i, ["mc", "main canteen", "sopanam", "sopanam canteen"]],
  [/mess/i, ["mess", "dining"]],
];

export const CAMPUS_ALIASES = KNOWN_ALIAS_RULES.flatMap(([, names]) => names);

/** Known stale/erroneous raw OSM tags in campus_meta.json that must never pollute search aliases. */
const STALE_OSM_TAGS_BY_ID: Record<string, RegExp[]> = {
  "way/380925364": [/amrita\s+school\s+of\s+business/i], // AB-1 is NOT ASB
  "way/380925366": [/mass\s+communication/i], // Yagnavalkya Bhavanam is a hostel
  "way/380829420": [/mass\s+communication/i], // Gauthama Bhavanam is a hostel
};

/** Intent words: typing these surfaces every building of a category (e.g. "eat" -> canteens). */
const CATEGORY_SYNONYMS: Record<Exclude<BuildingCategory, "default">, string[]> = {
  food: ["food", "canteen", "canteens", "cafeteria", "cafe", "mess", "eat", "lunch", "dinner", "breakfast", "snacks", "coffee", "tea", "juice"],
  hostel: ["hostel", "hostels", "bhavan", "bhavanam", "dorm", "room", "stay"],
  sports: ["sports", "sport", "gym", "play", "games", "court", "courts"],
  academic: ["academic", "class", "classes", "lecture", "department", "dept", "lab", "labs", "block"],
  admin: ["admin", "office", "administration"],
  landmark: ["landmark", "landmarks"],
};

function normalize(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9\s-]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function tokenize(text: string): string[] {
  return normalize(text)
    .split(/[\s-]+/)
    .filter((t) => t.length > 0 && !STOPWORDS.has(t));
}

const aliasCache = new WeakMap<BuildingMeta, string[]>();

export function getBuildingAliases(building: BuildingMeta): string[] {
  const cached = aliasCache.get(building);
  if (cached) {
    return cached;
  }
  const aliases = new Set<string>();
  const lowerName = building.name.toLowerCase();

  for (const [pattern, extras] of KNOWN_ALIAS_RULES) {
    if (pattern.test(lowerName)) {
      for (const alias of extras) {
        aliases.add(alias);
      }
    }
  }

  // Word-initial acronym (e.g., "Central Kitchen" -> "ck")
  const tokens = tokenize(lowerName);
  if (tokens.length >= 2) {
    const acronym = tokens.map((t) => (/^\d+$/.test(t) ? t : t[0])).join("");
    if (acronym.length >= 2) {
      aliases.add(acronym);
    }
  }

  const stalePatterns = STALE_OSM_TAGS_BY_ID[building.id] ?? [];
  const isStaleTag = (val: string) => stalePatterns.some((re) => re.test(val));

  for (const tag of building.tags) {
    if (!isStaleTag(tag)) aliases.add(normalize(tag));
  }
  for (const dept of building.departments) {
    if (!isStaleTag(dept)) aliases.add(normalize(dept));
  }
  for (const place of building.places ?? []) {
    aliases.add(normalize(place.name));
  }
  if (building.subtitle) {
    aliases.add(normalize(building.subtitle));
  }

  const out = Array.from(aliases).filter(Boolean);
  aliasCache.set(building, out);
  return out;
}

/** Optimal string alignment distance (Damerau-Levenshtein with adjacent transpositions). */
export function editDistance(a: string, b: string, max = 3): number {
  if (a === b) {
    return 0;
  }
  if (Math.abs(a.length - b.length) > max) {
    return max + 1;
  }
  const rows = a.length + 1;
  const cols = b.length + 1;
  const d: number[][] = Array.from({ length: rows }, () => new Array<number>(cols).fill(0));
  for (let i = 0; i < rows; i++) {
    d[i][0] = i;
  }
  for (let j = 0; j < cols; j++) {
    d[0][j] = j;
  }
  for (let i = 1; i < rows; i++) {
    let rowMin = Infinity;
    for (let j = 1; j < cols; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let v = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        v = Math.min(v, d[i - 2][j - 2] + 1);
      }
      d[i][j] = v;
      rowMin = Math.min(rowMin, v);
    }
    if (rowMin > max) {
      return max + 1;
    }
  }
  return d[rows - 1][cols - 1];
}

function allowedEdits(token: string): number {
  if (token.length <= 3) {
    return 0;
  }
  return token.length <= 6 ? 1 : 2;
}

/** Typo-tolerant token match: every query token must be close to some candidate token. */
function typoScore(queryTokens: string[], candidate: string): number {
  const candTokens = tokenize(candidate);
  if (candTokens.length === 0 || queryTokens.length === 0) {
    return 0;
  }
  let total = 0;
  for (const q of queryTokens) {
    const allowed = allowedEdits(q);
    let best = Infinity;
    for (const c of candTokens) {
      if (c.startsWith(q)) {
        best = 0;
        break;
      }
      const cut = c.length > q.length + 1 ? c.slice(0, q.length + 1) : c;
      best = Math.min(best, editDistance(q, c, allowed), editDistance(q, cut, allowed));
    }
    if (best > allowed) {
      return 0;
    }
    total += best;
  }
  return Math.max(45, 70 - total * 10);
}

function fuzzySubsequenceScore(query: string, target: string): number {
  let qi = 0;
  let score = 0;
  let consecutive = 0;

  for (let ti = 0; ti < target.length && qi < query.length; ti++) {
    if (target[ti] === query[qi]) {
      qi++;
      consecutive++;
      const isBoundary = ti === 0 || /[\s\-_/]/.test(target[ti - 1]);
      score += 4 + Math.min(consecutive * 3, 12) + (isBoundary ? 5 : 0);
    } else {
      consecutive = 0;
    }
  }

  if (qi < query.length) {
    return 0;
  }

  const compactnessPenalty = Math.max(0, (target.length - query.length) * 0.2);
  return Math.max(15, Math.min(45, Math.round(score - compactnessPenalty)));
}

function categoryIntent(normalizedQuery: string): BuildingCategory | null {
  for (const [cat, words] of Object.entries(CATEGORY_SYNONYMS)) {
    if (words.includes(normalizedQuery)) {
      return cat as BuildingCategory;
    }
  }
  return null;
}

function scoreBuilding(building: BuildingMeta, normalizedQuery: string, queryTokens: string[]): number {
  const nameLower = normalize(building.name);
  const aliases = getBuildingAliases(building);

  let best = 0;

  for (const alias of aliases) {
    if (alias === normalizedQuery) {
      best = Math.max(best, 100);
    } else if (alias.startsWith(normalizedQuery)) {
      best = Math.max(best, 92);
    } else if (alias.includes(normalizedQuery)) {
      best = Math.max(best, 72);
    }
  }

  if (nameLower === normalizedQuery) {
    best = Math.max(best, 100);
  } else if (nameLower.startsWith(normalizedQuery)) {
    best = Math.max(best, 94);
  } else if (nameLower.includes(normalizedQuery)) {
    best = Math.max(best, 84);
  }

  const intent = categoryIntent(normalizedQuery);
  if (intent && building.category === intent) {
    best = Math.max(best, 80);
  } else if (building.category.toLowerCase().includes(normalizedQuery)) {
    best = Math.max(best, 66);
  }

  if (best === 0) {
    best = Math.max(best, typoScore(queryTokens, building.name));
    for (const alias of aliases) {
      best = Math.max(best, typoScore(queryTokens, alias));
    }
  }

  if (best === 0) {
    best = Math.max(best, fuzzySubsequenceScore(normalizedQuery, nameLower));
    for (const alias of aliases) {
      best = Math.max(best, fuzzySubsequenceScore(normalizedQuery, alias));
    }
  }

  if (best > 0 && building.isNamed) {
    best += 4;
  }

  return best;
}

export function searchBuildings(
  buildings: BuildingMeta[],
  query: string,
  category: FilterCategory,
  limit = 16,
): BuildingMeta[] {
  const filtered =
    category === "all"
      ? buildings
      : buildings.filter((b) => b.category === category);

  const normalized = normalize(query);
  if (!normalized) {
    return [...filtered]
      .sort((a, b) => {
        if (a.isNamed !== b.isNamed) {
          return a.isNamed ? -1 : 1;
        }
        return a.name.localeCompare(b.name);
      })
      .slice(0, limit);
  }

  const queryTokens = tokenize(normalized);
  const scored: Array<{ building: BuildingMeta; score: number }> = [];
  for (const building of filtered) {
    const score = scoreBuilding(building, normalized, queryTokens);
    if (score > 0) {
      scored.push({ building, score });
    }
  }

  scored.sort((a, b) => {
    if (b.score !== a.score) {
      return b.score - a.score;
    }
    if (a.building.isNamed !== b.building.isNamed) {
      return a.building.isNamed ? -1 : 1;
    }
    return a.building.name.localeCompare(b.building.name);
  });

  // When there is a strong match, drop weak fuzzy tail results that only add noise.
  const top = scored[0]?.score ?? 0;
  const floor = top >= 80 ? 40 : top >= 55 ? top - 12 : 0;
  return scored
    .filter((item) => item.score >= floor)
    .slice(0, limit)
    .map((item) => item.building);
}

/**
 * "Did you mean" candidates for a query with no matches: the named places whose name or aliases are
 * closest by edit distance, ignoring the category filter.
 */
export function suggestBuildings(buildings: BuildingMeta[], query: string, limit = 3): BuildingMeta[] {
  const normalized = normalize(query);
  if (normalized.length < 2) {
    return [];
  }
  const qTokens = tokenize(normalized);
  const ranked: Array<{ b: BuildingMeta; d: number }> = [];
  for (const b of buildings) {
    if (!b.isNamed) {
      continue;
    }
    let best = Infinity;
    for (const cand of [b.name, ...getBuildingAliases(b)]) {
      for (const c of tokenize(cand)) {
        for (const q of qTokens) {
          best = Math.min(best, editDistance(q, c.slice(0, Math.max(q.length, c.length)), 4));
        }
      }
    }
    if (best <= Math.max(2, Math.ceil(normalized.length / 3))) {
      ranked.push({ b, d: best });
    }
  }
  ranked.sort((x, y) => x.d - y.d || x.b.name.localeCompare(y.b.name));
  return ranked.slice(0, limit).map((r) => r.b);
}

export function destinationQuery(input: string) {
  const numbers: Record<string, string> = { one: "1", two: "2", three: "3", four: "4", to: "2", for: "4" };
  return input.toLowerCase().replace(/[.,?!]/g, "").trim()
    .replace(/^(?:.*\b(?:to|towards|where is|find|show me)\s+)(?!(?:please)?$)/, "")
    .replace(/^the\s+|\s+(?:please|from here)$/g, "")
    .replace(/\ba\s+b\b/g, "ab")
    .replace(/\b(ab|block)\s+(one|two|three|four|to|for)$/, (_, prefix, n) => prefix + " " + numbers[n]);
}

const FOOD_WORDS = ["hungry", "starving", "food", "eat", "lunch", "breakfast", "dinner", "snack", "snacks"];
const NEARBY_WORDS = ["nearest", "closest", "nearby"];

export function wantsFood(text: string) {
  const tokens = text.toLowerCase().match(/[a-z]+(?:['’][a-z]+)?/g) ?? [];
  if (tokens.some(token => /^(?:no|not|never|don['’]?t|isn['’]?t)$/.test(token))) return false;

  const destination = destinationQuery(text)
    .replace(/\s+(?:near me|nearby|please)$/i, "")
    .split(/\s+/);
  const [first, second] = destination;
  const canteen = destination.length === 1 ? first : second;
  const nearby = destination.length === 2 && NEARBY_WORDS.some(word => editDistance(word, first, 1) <= 1);
  if ((destination.length === 1 || nearby) &&
    ["canteen", "canteens"].some(word => editDistance(word, canteen, 1) <= 1)) return true;

  return tokens.some(token => FOOD_WORDS.includes(token) ||
    FOOD_WORDS.some(word => word.length >= 5 && editDistance(word, token, 1) <= 1)
  );
}
