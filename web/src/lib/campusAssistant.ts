import { getBuildingDetails } from "../data/buildingDetails";
import { TOURS } from "../data/tourStops";
import { getCategoryPlaces } from "./categories";
import { checkQuerySafety } from "./safetyGuard";
import { destinationQuery, searchBuildings, suggestBuildings, wantsFood } from "./search";
import { confirmsWalk } from "./voice";
import type { TimePreset } from "./solar";
import type { BuildingCategory, BuildingMeta, FilterCategory, RouteResult } from "../types/campus";

export interface AssistantPlaceCard {
  id: string;
  name: string;
  subtitle?: string;
  category: BuildingCategory;
  floors: number;
  distanceM?: number;
  minutes?: number;
  elevationGainM?: number;
  highlights?: string[];
  isClosest?: boolean;
}

export interface AssistantRouteOffer {
  fromId: string | null;
  fromName: string;
  toId: string;
  toName: string;
  distanceM: number;
  minutes: number;
  elevationGainM: number;
}

export type AssistantMapEffect =
  | { type: "start_route"; toId: string; fromId?: string | null; useGps: boolean }
  | { type: "focus_place"; id: string }
  | { type: "filter_category"; category: FilterCategory }
  | { type: "start_tour"; tourId: string }
  | { type: "set_time"; preset: Exclude<TimePreset, "custom"> };

export interface AssistantTourCard {
  id: string;
  title: string;
  description: string;
  stopCount: number;
}

export interface AssistantMemory {
  lastPlaceId: string | null;
  lastChoices: AssistantPlaceCard[];
  lastCategory: FilterCategory | null;
  pendingRoute: AssistantRouteOffer | null;
}

export interface AssistantContext {
  buildings: BuildingMeta[];
  origin: BuildingMeta | null;
  originIsGps: boolean;
  walk: (from: BuildingMeta, to: BuildingMeta) => RouteResult | null;
}

export interface AssistantReply {
  reply: string;
  spokenReply: string;
  intent: string;
  places?: AssistantPlaceCard[];
  routeOffer?: AssistantRouteOffer;
  tours?: AssistantTourCard[];
  mapEffect?: AssistantMapEffect;
  followUps: string[];
  memory: AssistantMemory;
}

export function createInitialMemory(): AssistantMemory {
  return {
    lastPlaceId: null,
    lastChoices: [],
    lastCategory: null,
    pendingRoute: null,
  };
}

const TOUR_NARRATIONS = new Map<string, string>();
for (const tour of TOURS) {
  for (const stop of tour.stops) {
    if (stop.buildingId && !TOUR_NARRATIONS.has(stop.buildingId)) {
      TOUR_NARRATIONS.set(stop.buildingId, stop.narration);
    }
  }
}

const CATEGORY_LABELS: Record<Exclude<FilterCategory, "all">, string> = {
  academic: "academic",
  hostel: "hostel",
  food: "food & dining",
  sports: "sports & fitness",
};

const NEED_RULES: Array<{
  pattern: RegExp;
  label: string;
  query: string;
  filter?: (b: BuildingMeta) => boolean;
}> = [
  { pattern: /\b(parcel|delivery|amazon|flipkart|courier|anokha)\b/i, label: "parcel pickup & Anokha Hub", query: "anokha hub" },
  { pattern: /\b(atm|bank|cash|withdraw|post office|postal|mail|stamps?)\b/i, label: "bank, ATM & post office", query: "dhanlaxmi" },
  { pattern: /\b(clinic|doctor|medical|hospital|sick|first aid|medicine|pharmacy)\b/i, label: "campus clinic & general store", query: "amenity complex" },
  {
    pattern: /\b(stationery|grocer(?:y|ies)|general\s+store|departmental\s+store|supermarket|provision\s+store|amenity\s+complex|toiletries|notebooks?|pens?|pencils?|soap|shampoo|toothpaste|toothbrush|comb|brush|towel|bucket|mug|padlock|umbrella|hanger|charger|cable|batter(?:y|ies)|water\s+bottle|mosquito|repellent|cream|lotion|powder|razor|deodorant|perfume|sanitary|pads?|tissues?|slippers?|chappal|detergent|daily\s+essentials|campus\s+store|campus\s+shop)\b|\bwhere\s+(?:can\s+i|do\s+i|to)\s+buy\b/i,
    label: "general store & amenity complex",
    query: "amenity complex",
  },
  { pattern: /\b(temple|ashram|pray|prayer|meditation)\b/i, label: "temple & ashram", query: "ashram" },
  { pattern: /\b(first[\s-]?year|fresher)\b.*\b(hostel|bhavan|stay|room)\b|\b(hostel|bhavan)\b.*\b(first[\s-]?year|fresher)\b/i, label: "first-year hostel", query: "kashyapa" },
  { pattern: /\b(girls?|women|female)\b.*\b(hostel|bhavan|stay|room)\b/i, label: "girls' hostels", query: "girls hostel" },
  { pattern: /\b(placement|placements|cir|interview|corporate)\b/i, label: "placements office (CIR)", query: "cir" },
  { pattern: /\b(study|books?|read|reading|quiet place)\b/i, label: "library", query: "central library" },
  { pattern: /\b(swim|swimming|pool)\b/i, label: "swimming pool", query: "swimming pool" },
  { pattern: /\b(tennis)\b/i, label: "tennis courts", query: "tennis courts" },
  { pattern: /\b(basketball|volleyball|futsal|turf)\b/i, label: "basketball, volleyball & futsal courts", query: "yagnavalkya courts" },
  { pattern: /\b(badminton)\b/i, label: "indoor badminton", query: "arogya" },
  { pattern: /\b(football|cricket|track|running|athletics|stadium|playground)\b/i, label: "Main Sports Ground", query: "main sports ground" },
  { pattern: /\b(gym|workout|fitness)\b/i, label: "gyms", query: "gym" },
];

const TIME_RULES: Array<{ pattern: RegExp; preset: Exclude<TimePreset, "custom">; label: string }> = [
  { pattern: /\b(golden\s*hour|sunset|dusk|evening\s*light)\b/i, preset: "golden", label: "Golden Hour" },
  { pattern: /\b(night\s*mode|night\s*time|at\s*night|dark\s*mode|turn\s*(?:on\s*)?night|lights?\s*on)\b/i, preset: "night", label: "Night" },
  { pattern: /\b(sunrise|morning\s*light|dawn|early\s*morning)\b/i, preset: "sunrise", label: "Sunrise" },
  { pattern: /\b(midday|noon|afternoon|day\s*time|daylight|bright\s*day)\b/i, preset: "midday", label: "Midday" },
  { pattern: /\b(live\s*time|real\s*time|current\s*time|sync\s*time)\b/i, preset: "live", label: "Live IST time" },
];

function unitMeters(m: number): string {
  const rounded = Math.round(m);
  return `${rounded} ${rounded === 1 ? "meter" : "meters"}`;
}

function cleanText(raw: string): string {
  return raw.trim().replace(/\s+/g, " ").replace(/’/g, "'");
}

function originLabel(origin: BuildingMeta | null, originIsGps: boolean): string {
  if (!origin) return "Main Gate";
  return originIsGps ? "your location" : origin.name;
}

function toCard(
  building: BuildingMeta,
  ctx: AssistantContext,
  overrideOrigin?: BuildingMeta | null,
): AssistantPlaceCard {
  const start = overrideOrigin === undefined ? ctx.origin : overrideOrigin;
  const route = start && start.id !== building.id ? ctx.walk(start, building) : null;
  const details = getBuildingDetails(building.id);
  return {
    id: building.id,
    name: building.name,
    subtitle: building.subtitle,
    category: building.category,
    floors: building.floors,
    distanceM: route ? Math.round(route.distanceM) : undefined,
    minutes: route ? route.estimatedMinutes : undefined,
    elevationGainM: route ? Math.round(route.elevationGainM) : undefined,
    highlights: details?.highlights,
  };
}

function rankByDistance(
  candidates: BuildingMeta[],
  ctx: AssistantContext,
  limit = 4,
): AssistantPlaceCard[] {
  const cards = candidates.map((b) => toCard(b, ctx));
  cards.sort((a, b) => {
    if (a.distanceM !== undefined && b.distanceM !== undefined) {
      return a.distanceM - b.distanceM;
    }
    if (a.distanceM !== undefined) return -1;
    if (b.distanceM !== undefined) return 1;
    return a.name.localeCompare(b.name);
  });
  return cards.slice(0, limit).map((c, idx) => ({
    ...c,
    isClosest: idx === 0 && c.distanceM !== undefined,
  }));
}

function summarizeFacts(building: BuildingMeta): string {
  const ensurePeriod = (s: string) => {
    const trimmed = s.trim();
    return trimmed && !/[.!?]$/.test(trimmed) ? `${trimmed}.` : trimmed;
  };
  const parts: string[] = [];
  if (building.subtitle) {
    parts.push(ensurePeriod(building.subtitle));
  }
  const details = getBuildingDetails(building.id);
  if (details?.highlights?.length) {
    parts.push(details.highlights.slice(0, 2).map(ensurePeriod).join(" "));
  } else {
    const narration = TOUR_NARRATIONS.get(building.id);
    if (narration) {
      parts.push(ensurePeriod(narration));
    }
  }
  if (building.departments.length > 0 && parts.join(" ").length < 180) {
    parts.push(`Departments: ${building.departments.slice(0, 4).join(", ")}.`);
  }
  if (building.floors > 0) {
    parts.push(`${building.floors} ${building.floors === 1 ? "floor" : "floors"}.`);
  }
  if (details?.floorDirectory?.length) {
    const levels = details.floorDirectory.map((f) => `${f.level}: ${f.items[0]}`).join(" · ");
    parts.push(`Key levels — ${levels}.`);
  }
  return parts.join(" ").replace(/\.\s*\./g, ".").trim();
}

function matchCategoryIntent(text: string): FilterCategory | null {
  if (/\b(clear|reset|remove|show all)\b.*\b(filter|highlight|category|categories|all places)\b|\ball buildings\b/i.test(text)) {
    return "all";
  }
  const wantsBrowse = /\b(show|highlight|filter|list|find|all|every|explore|where are|see)\b/i.test(text);
  const onlyCat = /^(sports?|food|canteens?|hostels?|academic|blocks?)\.?$/i.test(text.trim());
  if (!wantsBrowse && !onlyCat) {
    return null;
  }
  if (/\b(sports?|grounds?|courts?|gyms?|athletics|fitness)\b/i.test(text) && !/\b(nearest|closest|tennis|basketball|volleyball|futsal|badminton|cricket|football|swim|pool)\b/i.test(text)) {
    return "sports";
  }
  if (/\b(hostels?|bhavans?|bhavanams?|dorms?)\b/i.test(text) && !/\b(first[\s-]?year|fresher|girls?|boys?|women|female|kashyapa|gargi|adithi|bhrigu|vasishta|gauthama|agasthya|yagnavalkya|nachiketas|kapila|mythreyi)\b/i.test(text)) {
    return "hostel";
  }
  if (/\b(academic|departments?|all blocks?|academic blocks?)\b/i.test(text)) {
    return "academic";
  }
  if (/\b(all|show|highlight|list|filter)\b.*\b(food|dining|canteens?|mess(?:es)?)\b/i.test(text) || /^food\.?$/i.test(text.trim())) {
    return "food";
  }
  return null;
}

function parsePointToPoint(text: string): { fromText: string; toText: string } | null {
  const cleaned = text.replace(/[?.!]+$/g, "").trim();
  const patterns: Array<[RegExp, number, number]> = [
    [/^(?:walk|route|directions?|take me|guide me|go|how far|distance)?\s*(?:from)\s+(.+?)\s+(?:to|towards|->|→)\s+(.+)$/i, 1, 2],
    [/^(?:distance|walk|route|how far)\s+(?:is\s+)?(?:between)\s+(.+?)\s+(?:and|to)\s+(.+)$/i, 1, 2],
    [/^how far is\s+(.+?)\s+from\s+(.+)$/i, 2, 1],
    [/^([a-z0-9][a-z0-9\s\-&/]{1,40}?)\s+(?:to|->|→)\s+([a-z0-9][a-z0-9\s\-&/]{1,40})$/i, 1, 2],
  ];
  const VERB_PREFIX = /^(?:take me|go|walk|route|directions?|how do i get|way|guide me|navigate|switch|change|show(?: me)?|zoom|focus|pan|head|here|me)$/i;
  for (const [pattern, fromIdx, toIdx] of patterns) {
    const m = cleaned.match(pattern);
    if (m) {
      const fromText = m[fromIdx].trim();
      const toText = m[toIdx].trim();
      if (fromText && toText && !VERB_PREFIX.test(fromText) && !/^me$/i.test(toText)) {
        return { fromText, toText };
      }
    }
  }
  return null;
}

function parseOrdinal(text: string): number | null {
  const t = text.toLowerCase();
  if (/\b(first|1st|#1|option\s*1)\b/.test(t)) return 0;
  if (/\b(second|2nd|#2|option\s*2)\b/.test(t)) return 1;
  if (/\b(third|3rd|#3|option\s*3)\b/.test(t)) return 2;
  if (/\b(fourth|4th|#4|option\s*4)\b/.test(t)) return 3;
  return null;
}

function findOne(named: BuildingMeta[], raw: string): BuildingMeta | null {
  const q = destinationQuery(raw);
  if (!q) return null;
  const results = searchBuildings(named, q, "all", 3);
  return results[0] ?? null;
}

function buildRouteOffer(
  from: BuildingMeta,
  to: BuildingMeta,
  route: RouteResult,
  fromIsGps: boolean,
): AssistantRouteOffer {
  return {
    fromId: fromIsGps ? null : from.id,
    fromName: fromIsGps ? "your location" : from.name,
    toId: to.id,
    toName: to.name,
    distanceM: Math.round(route.distanceM),
    minutes: route.estimatedMinutes,
    elevationGainM: Math.round(route.elevationGainM),
  };
}

function distanceBetween(a: BuildingMeta, b: BuildingMeta): number {
  return Math.hypot(a.center[0] - b.center[0], a.center[2] - b.center[2]);
}

function isInfoQuestion(text: string): boolean {
  return /\b(tell me about|what(?:'s| is) (?:in|inside|at)|about|info(?:rmation)? (?:on|about)|details? (?:for|about|on)|describe|how many floors|floors in|departments? in|what does|explain)\b/i.test(text);
}

function isShowOnly(text: string): boolean {
  return /\b(show|focus|zoom|highlight|pan to|view|look at)\b/i.test(text) && !/\b(take me|route|walk|directions?|go to|guide me)\b/i.test(text);
}

function isWalkRequest(text: string): boolean {
  return /\b(take me|walk|route|directions?|navigate|guide me|go to|how do i get|way to|let'?s go)\b/i.test(text);
}

function isFollowUpOnLast(text: string): boolean {
  return /\b(there|it|that place|that building|this place)\b/i.test(text);
}

/**
 * Grounded, offline-first AI campus assistant for Amrita Vishwa Vidyapeetham, Coimbatore.
 * Works instantaneously with zero external API keys and returns structured map actions + facts.
 */
export function askCampusAssistant(
  rawText: string,
  ctx: AssistantContext,
  memory: AssistantMemory = createInitialMemory(),
): AssistantReply {
  const text = cleanText(rawText);
  const lower = text.toLowerCase();
  const named = ctx.buildings.filter((b) => b.isNamed);
  const startLabel = originLabel(ctx.origin, ctx.originIsGps);
  const byId = new Map(named.map((b) => [b.id, b]));

  if (!text) {
    return {
      reply: "Ask me about any building, department, food spot, sports court, walking route, or guided tour.",
      spokenReply: "Ask me about any campus building, route, food spot, or sports court.",
      intent: "empty",
      followUps: ["I'm hungry", "Highlight sports", "About Central Library", "Freshers tour"],
      memory,
    };
  }

  // 0. Safety & substance-free campus guardrail (never route prohibited/inappropriate requests to a building)
  const refusal = checkQuerySafety(text);
  if (refusal) {
    return {
      reply: refusal.reply,
      spokenReply: refusal.spokenReply,
      intent: "refusal",
      followUps: ["I'm hungry", "Highlight sports", "Central Library", "Freshers tour"],
      memory: { ...memory, pendingRoute: null },
    };
  }

  // 1. Confirm or cancel a pending route proposal
  if (memory.pendingRoute) {
    if (confirmsWalk(text) || /^(?:go|start walking|let'?s walk|yes please|yep sure)$/i.test(lower.replace(/[.!?]/g, ""))) {
      const offer = memory.pendingRoute;
      return {
        reply: `Starting walking directions from ${offer.fromName} to ${offer.toName} (${offer.minutes} min, ${unitMeters(offer.distanceM)}).`,
        spokenReply: `Starting walking directions to ${offer.toName}.`,
        intent: "confirm_route",
        mapEffect: {
          type: "start_route",
          toId: offer.toId,
          fromId: offer.fromId,
          useGps: offer.fromId === null,
        },
        followUps: ["What's near it?", "Highlight sports"],
        memory: { ...memory, lastPlaceId: offer.toId, pendingRoute: null },
      };
    }
    if (/^(?:no|nope|cancel|stop|never ?mind|no thanks|not now)[.!]?$/i.test(lower)) {
      return {
        reply: "Okay, cancelled that route. Where else would you like to explore?",
        spokenReply: "Okay, cancelled. Where else would you like to explore?",
        intent: "cancel_route",
        followUps: ["Highlight food", "Highlight sports", "Freshers tour"],
        memory: { ...memory, pendingRoute: null },
      };
    }
  }

  // 2. Greetings & help
  if (/^(?:hi|hello|hey|yo|sup|good\s*(?:morning|afternoon|evening)|help|what can you do|commands?)[.!?]*$/i.test(lower)) {
    return {
      reply:
        "I'm your Amrita Coimbatore AI Campus Guide. I can find the nearest canteen or sports court, calculate walking routes (e.g. \"AB-1 to AB-3\"), highlight whole categories on the 3D map, answer building & department questions, launch guided tours, or change the lighting to Golden Hour or Night.",
      spokenReply:
        "I'm your Amrita campus guide. Ask for directions, nearest canteens or sports courts, building facts, category highlights, or guided tours.",
      intent: "greeting",
      followUps: ["I'm hungry", "Highlight sports", "About Central Library", "AB-1 to AB-3", "Freshers tour", "Golden hour"],
      memory,
    };
  }

  // 3. 3D lighting / time presets
  for (const rule of TIME_RULES) {
    if (rule.pattern.test(text)) {
      return {
        reply: `Switching the 3D campus lighting to ${rule.label}.`,
        spokenReply: `Switching the map to ${rule.label}.`,
        intent: "set_time",
        mapEffect: { type: "set_time", preset: rule.preset },
        followUps: ["Highlight sports", "About AB-1", rule.preset === "night" ? "Midday" : "Night"],
        memory,
      };
    }
  }

  // 4. Guided tours
  if (/\b(tours?|show me around|orientation)\b/i.test(text)) {
    const specific =
      /fresher|orientation/i.test(text) ? TOURS.find((t) => t.id === "freshers")
        : /parent|visitor|family/i.test(text) ? TOURS.find((t) => t.id === "parents")
          : /sport|fitness/i.test(text) ? TOURS.find((t) => t.id === "sports")
            : /food|canteen|trail/i.test(text) ? TOURS.find((t) => t.id === "food")
              : undefined;
    if (specific) {
      return {
        reply: `Starting the ${specific.title} tour (${specific.stops.length} stops): ${specific.description}`,
        spokenReply: `Starting the ${specific.title} tour.`,
        intent: "start_tour",
        mapEffect: { type: "start_tour", tourId: specific.id },
        followUps: ["I'm hungry", "Highlight academic"],
        memory: { ...memory, pendingRoute: null },
      };
    }
    const tourCards = TOURS.map((t) => ({
      id: t.id,
      title: t.title,
      description: t.description,
      stopCount: t.stops.length,
    }));
    return {
      reply: `We have ${tourCards.length} guided 3D tours you can start right now:`,
      spokenReply: `There are ${tourCards.length} guided campus tours. Pick one to begin.`,
      intent: "list_tours",
      tours: tourCards,
      followUps: ["Freshers tour", "Sports tour", "Food trail"],
      memory: { ...memory, pendingRoute: null },
    };
  }

  // 5. Ordinal selection from last choices ("first one", "second one", "#2")
  const ordinal = parseOrdinal(text);
  if (ordinal !== null && memory.lastChoices[ordinal]) {
    const chosen = byId.get(memory.lastChoices[ordinal].id);
    if (chosen) {
      const card = toCard(chosen, ctx);
      const route = ctx.origin && ctx.origin.id !== chosen.id ? ctx.walk(ctx.origin, chosen) : null;
      const offer = route && ctx.origin ? buildRouteOffer(ctx.origin, chosen, route, ctx.originIsGps) : null;
      const reply = offer
        ? `${chosen.name} is ${offer.minutes} min (${unitMeters(offer.distanceM)}) from ${startLabel}. ${summarizeFacts(chosen)} Shall we walk there?`
        : `${chosen.name}. ${summarizeFacts(chosen)}`;
      return {
        reply: reply.trim(),
        spokenReply: offer ? `${chosen.name} is ${unitMeters(offer.distanceM)} from ${startLabel}. Shall we go?` : chosen.name,
        intent: "ordinal_pick",
        places: [card],
        routeOffer: offer ?? undefined,
        mapEffect: { type: "focus_place", id: chosen.id },
        followUps: ["Yes, let's go", `What's near ${chosen.name}?`],
        memory: { ...memory, lastPlaceId: chosen.id, pendingRoute: offer },
      };
    }
  }

  // 6. Follow-up referencing last discussed place ("take me there", "how many floors", "what's near it")
  const lastPlace = memory.lastPlaceId ? byId.get(memory.lastPlaceId) ?? null : null;
  if (lastPlace && isFollowUpOnLast(text)) {
    if (/\b(near|around|close to)\b/i.test(text)) {
      const nearby = named
        .filter((b) => b.id !== lastPlace.id)
        .map((b) => ({ b, d: distanceBetween(lastPlace, b) }))
        .sort((x, y) => x.d - y.d)
        .slice(0, 4)
        .map(({ b }) => toCard(b, ctx, lastPlace));
      return {
        reply: `Closest places around ${lastPlace.name}: ${nearby.map((c) => c.name).join(", ")}.`,
        spokenReply: `Near ${lastPlace.name}, you'll find ${nearby.slice(0, 3).map((c) => c.name).join(", ")}.`,
        intent: "nearby",
        places: nearby,
        followUps: ["First one", "Second one", `Take me to ${lastPlace.name}`],
        memory: { ...memory, lastChoices: nearby, pendingRoute: null },
      };
    }
    if (isWalkRequest(text) && ctx.origin) {
      const route = ctx.walk(ctx.origin, lastPlace);
      if (route) {
        const offer = buildRouteOffer(ctx.origin, lastPlace, route, ctx.originIsGps);
        return {
          reply: `${lastPlace.name} is ${offer.minutes} min (${unitMeters(offer.distanceM)}) from ${startLabel}. Starting walking directions!`,
          spokenReply: `Starting directions to ${lastPlace.name}.`,
          intent: "start_route_followup",
          routeOffer: offer,
          mapEffect: { type: "start_route", toId: lastPlace.id, fromId: offer.fromId, useGps: ctx.originIsGps },
          followUps: [`What's near ${lastPlace.name}?`],
          memory: { ...memory, lastPlaceId: lastPlace.id, pendingRoute: null },
        };
      }
    }
    if (/\b(floor|floors|detail|more|info|about|show)\b/i.test(text)) {
      const facts = summarizeFacts(lastPlace);
      return {
        reply: facts ? `${lastPlace.name}: ${facts}` : `${lastPlace.name} is on the campus map.`,
        spokenReply: facts ? `${lastPlace.name}. ${facts.slice(0, 220)}` : `Showing ${lastPlace.name}.`,
        intent: "info_followup",
        places: [toCard(lastPlace, ctx)],
        mapEffect: { type: "focus_place", id: lastPlace.id },
        followUps: ["Take me there", "What's near it?"],
        memory: { ...memory, lastPlaceId: lastPlace.id },
      };
    }
  }

  // 7. Point-to-point routes & distance queries ("from AB-1 to AB-3", "how far is Library from Main Gate")
  const p2p = parsePointToPoint(text);
  if (p2p) {
    const fromB = findOne(named, p2p.fromText);
    const toB = findOne(named, p2p.toText);
    if (fromB && toB && fromB.id !== toB.id) {
      const route = ctx.walk(fromB, toB);
      if (route) {
        const offer = buildRouteOffer(fromB, toB, route, false);
        const climb = offer.elevationGainM > 2 ? ` (+${offer.elevationGainM} m climb)` : "";
        return {
          reply: `Walking from ${fromB.name} to ${toB.name} takes about ${offer.minutes} min (${unitMeters(offer.distanceM)})${climb}. Want to start this route?`,
          spokenReply: `From ${fromB.name} to ${toB.name} is ${unitMeters(offer.distanceM)}, about ${offer.minutes} minutes on foot. Shall we go?`,
          intent: "point_to_point",
          places: [toCard(toB, ctx, fromB)],
          routeOffer: offer,
          followUps: ["Yes, let's go", `About ${toB.name}`, `What's near ${toB.name}?`],
          memory: { ...memory, lastPlaceId: toB.id, lastChoices: [toCard(toB, ctx, fromB)], pendingRoute: offer },
        };
      }
    }
  }

  // 8. Category highlight / browse ("Highlight sports", "Show all hostels", "Clear filter")
  const catIntent = matchCategoryIntent(text);
  if (catIntent !== null) {
    if (catIntent === "all") {
      return {
        reply: "Cleared the category filter — all campus landmarks are back on the map.",
        spokenReply: "Showing all campus landmarks.",
        intent: "filter_category",
        mapEffect: { type: "filter_category", category: "all" },
        followUps: ["Highlight sports", "Highlight food", "Highlight hostels", "Highlight academic"],
        memory: { ...memory, lastCategory: "all", pendingRoute: null },
      };
    }
    const allMatching = getCategoryPlaces(named, catIntent);
    const ranked = rankByDistance(allMatching, ctx, 4);
    const label = CATEGORY_LABELS[catIntent];
    const topNames = ranked.map((c) => c.name).join(", ");
    return {
      reply: `Highlighted ${allMatching.length} ${label} places on the 3D map. Closest from ${startLabel}: ${topNames}.`,
      spokenReply: `Highlighted ${allMatching.length} ${label} places on the map.`,
      intent: "filter_category",
      places: ranked,
      mapEffect: { type: "filter_category", category: catIntent },
      followUps: ["First one", "Second one", "Show all places"],
      memory: { ...memory, lastCategory: catIntent, lastChoices: ranked, lastPlaceId: ranked[0]?.id ?? null, pendingRoute: null },
    };
  }

  // 9. Food & dining (preserving exact Main Canteen pre-recorded offer sentence!)
  if (wantsFood(text) || /\b(nearest|closest)\s+mess\b|\bcoffee\b|\btea\b|\bjuice\b|\bcafeteria\b/i.test(text)) {
    const isMess = /\bmess\b/i.test(text);
    const candidates = isMess
      ? named.filter((b) => /\bmess\b/i.test(b.name))
      : named.filter((b) => /\bcanteen\b/i.test(b.name));
    const ranked = rankByDistance(candidates, ctx, 4);
    const closest = ranked[0];
    if (closest && closest.distanceM !== undefined && ctx.origin) {
      const target = byId.get(closest.id)!;
      const route = ctx.walk(ctx.origin, target);
      const offer = route ? buildRouteOffer(ctx.origin, target, route, ctx.originIsGps) : null;
      const exactOffer = `${closest.name} is the closest. It’s ${unitMeters(closest.distanceM)} from ${startLabel}. Shall we go?`;
      return {
        reply: exactOffer,
        spokenReply: exactOffer,
        intent: "food_nearest",
        places: ranked,
        routeOffer: offer ?? undefined,
        followUps: ["Yes, let's go", "Second one", "Highlight food"],
        memory: { ...memory, lastPlaceId: closest.id, lastChoices: ranked, pendingRoute: offer },
      };
    }
    return {
      reply: `Here are the campus ${isMess ? "messes" : "canteens"} on the map:`,
      spokenReply: `Here are the campus ${isMess ? "messes" : "canteens"}.`,
      intent: "food_list",
      places: ranked,
      followUps: ["Highlight food", "Main Canteen"],
      memory: { ...memory, lastChoices: ranked, pendingRoute: null },
    };
  }

  // 10. Nearby / around a named place ("what's near AB-2", "food near library")
  const nearMatch = text.match(/\b(?:near|around|close to|beside|next to)\s+(.+)$/i);
  if (nearMatch && !/\b(me|here|current)\b/i.test(nearMatch[1])) {
    const anchor = findOne(named, nearMatch[1]);
    if (anchor) {
      const wantsFoodNear = /\b(food|eat|canteen|mess|coffee|snacks?)\b/i.test(text);
      const pool = wantsFoodNear
        ? named.filter((b) => b.category === "food" && b.id !== anchor.id)
        : named.filter((b) => b.id !== anchor.id);
      const nearby = pool
        .map((b) => ({ b, d: distanceBetween(anchor, b) }))
        .sort((x, y) => x.d - y.d)
        .slice(0, 4)
        .map(({ b }) => toCard(b, ctx, anchor));
      return {
        reply: wantsFoodNear
          ? `Closest food options near ${anchor.name}: ${nearby.map((c) => c.name).join(", ")}.`
          : `Places closest to ${anchor.name}: ${nearby.map((c) => c.name).join(", ")}.`,
        spokenReply: `Closest places near ${anchor.name} include ${nearby.slice(0, 3).map((c) => c.name).join(", ")}.`,
        intent: "nearby",
        places: nearby,
        mapEffect: { type: "focus_place", id: anchor.id },
        followUps: ["First one", `Take me to ${anchor.name}`],
        memory: { ...memory, lastPlaceId: anchor.id, lastChoices: nearby, pendingRoute: null },
      };
    }
  }

  // 11. Need-based / campus life queries (sports, ATM, clinic, parcel, hostel types, etc.)
  for (const rule of NEED_RULES) {
    if (rule.pattern.test(text)) {
      const matches = rule.filter
        ? named.filter(rule.filter)
        : searchBuildings(named, rule.query, "all", 5);
      const ranked = rankByDistance(matches, ctx, 4);
      const closest = ranked[0];
      if (closest) {
        const target = byId.get(closest.id)!;
        const route = ctx.origin && ctx.origin.id !== target.id ? ctx.walk(ctx.origin, target) : null;
        const offer = route && ctx.origin ? buildRouteOffer(ctx.origin, target, route, ctx.originIsGps) : null;
        const facts = summarizeFacts(target);
        const distPart = offer ? ` It's ${offer.minutes} min (${unitMeters(offer.distanceM)}) from ${startLabel}.` : "";
        return {
          reply: `${closest.name} is the best match for ${rule.label}.${distPart}${facts ? ` ${facts}` : ""}${offer ? " Shall we walk there?" : ""}`,
          spokenReply: `${closest.name}.${distPart}${offer ? " Shall we go?" : ""}`,
          intent: "need_match",
          places: ranked,
          routeOffer: offer ?? undefined,
          mapEffect: { type: "focus_place", id: closest.id },
          followUps: offer ? ["Yes, let's go", `What's near ${closest.name}?`] : [`Take me to ${closest.name}`],
          memory: { ...memory, lastPlaceId: closest.id, lastChoices: ranked, pendingRoute: offer },
        };
      }
    }
  }

  // 12. Direct search / Q&A / navigation
  const cleanedDest = destinationQuery(text)
    .replace(/^(?:tell me about|what(?:'s| is) (?:in|inside|at)|about|info(?:rmation)? (?:on|about)|details? (?:for|about|on)|describe|how many floors (?:in|is|does|are in)|departments? in|where can i find|is there a|focus on|zoom to|highlight)\s+/i, "")
    .replace(/\s+(?:have|got|located|on the map)$/i, "")
    .trim();
  const lookupQuery = cleanedDest || text;
  const results = searchBuildings(named, lookupQuery, "all", 4);

  if (results.length === 0) {
    const didYouMean = suggestBuildings(named, lookupQuery, 3);
    const cards = didYouMean.map((b) => toCard(b, ctx));
    const reply = didYouMean.length > 0
      ? `I couldn't find an exact match for "${text}". Did you mean one of these?`
      : `I couldn't find "${text}" on the campus map yet. Try a building name like AB-3, Central Library, Main Canteen, or ask to highlight Sports or Hostels.`;
    return {
      reply,
      spokenReply: didYouMean.length > 0
        ? `I didn't find that exact name. Did you mean ${didYouMean[0].name}?`
        : "I couldn't find that place. Try another campus name.",
      intent: "no_match",
      places: cards.length > 0 ? cards : undefined,
      followUps: ["Highlight academic", "Highlight sports", "I'm hungry"],
      memory: { ...memory, lastChoices: cards, pendingRoute: null },
    };
  }

  const primary = results[0];
  const cards = results.map((b, i) => ({ ...toCard(b, ctx), isClosest: i === 0 }));
  const infoMode = isInfoQuestion(text);
  const showMode = isShowOnly(text);
  const route = ctx.origin && ctx.origin.id !== primary.id ? ctx.walk(ctx.origin, primary) : null;
  const offer = !infoMode && !showMode && route && ctx.origin
    ? buildRouteOffer(ctx.origin, primary, route, ctx.originIsGps)
    : null;
  const facts = summarizeFacts(primary);
  const distLine = route ? `${Math.round(route.distanceM)} ${Math.round(route.distanceM) === 1 ? "meter" : "meters"} (${route.estimatedMinutes} min) from ${startLabel}` : "";

  let reply: string;
  let spokenReply: string;
  if (infoMode) {
    reply = `${primary.name}${distLine ? ` — ${distLine}.` : "."}${facts ? ` ${facts}` : ""}`;
    spokenReply = `${primary.name}.${facts ? ` ${facts.slice(0, 220)}` : ""}`;
  } else if (showMode) {
    reply = `Focusing on ${primary.name}${distLine ? ` (${distLine})` : ""}.${facts ? ` ${facts}` : ""}`;
    spokenReply = `Showing ${primary.name} on the map.`;
  } else if (offer) {
    reply = `${primary.name} is ${offer.minutes} min (${unitMeters(offer.distanceM)}) from ${startLabel}.${facts ? ` ${facts}` : ""} Shall we walk there?`;
    spokenReply = `${primary.name} is ${unitMeters(offer.distanceM)} from ${startLabel}. Shall we go?`;
  } else {
    reply = `${primary.name}.${facts ? ` ${facts}` : ""}`;
    spokenReply = primary.name;
  }

  return {
    reply: reply.trim(),
    spokenReply: spokenReply.trim(),
    intent: infoMode ? "place_info" : showMode ? "focus_place" : "navigate_offer",
    places: cards,
    routeOffer: offer ?? undefined,
    mapEffect: infoMode || showMode ? { type: "focus_place", id: primary.id } : undefined,
    followUps: offer
      ? ["Yes, let's go", `What's near ${primary.name}?`, `About ${primary.name}`]
      : [`Take me to ${primary.name}`, `What's near ${primary.name}?`],
    memory: {
      ...memory,
      lastPlaceId: primary.id,
      lastChoices: cards,
      pendingRoute: offer,
    },
  };
}
