import { findMultiStopRoute, type StopInput } from "./multiStopRoute";
import { findWalkingRoute, type AdjacencyList } from "./pathfinding";
import { destinationQuery, searchBuildings } from "./search";
import type {
  AbstractTripPlan,
  ResolvedTripPlan,
  StudentProfile,
  TripStopSpec,
} from "@/types/aiTrip";
import type { BuildingCategory, BuildingMeta, WalkGraph } from "@/types/campus";

export interface TripPlannerContext {
  buildings: BuildingMeta[];
  origin: BuildingMeta | null;
  profile?: StudentProfile;
  graph: WalkGraph;
  adj: AdjacencyList;
  source?: ResolvedTripPlan["source"];
}

type DynamicSubtype = Extract<TripStopSpec, { kind: "category_near" }>["subtype"];

const MAIN_GATE_ID = "hero/main-gate";

/** Standalone canteen branding + alias lookup so Member 1 works cleanly prior to integration. */
const CANTEEN_LOOKUP: Array<{ id: string; subtitle: string; pattern: RegExp }> = [
  { id: "way/546394562", subtitle: "Sopanam", pattern: /\b(?:sopanam|main\s*canteen)\b/i },
  { id: "way/1080744354", subtitle: "Samudra", pattern: /\b(?:samudra|it\s*canteen|ab\s*-?\s*2\s*canteen)\b/i },
  { id: "way/380829760", subtitle: "Prasada", pattern: /\b(?:prasada|mba\s*canteen|asb\s*canteen)\b/i },
];

const CANTEEN_SUBTITLE_BY_ID = new Map(CANTEEN_LOOKUP.map((c) => [c.id, c.subtitle]));

function subtitleFor(building: BuildingMeta): string | undefined {
  const official = CANTEEN_SUBTITLE_BY_ID.get(building.id);
  if (!official) {
    return building.subtitle;
  }
  if (!building.subtitle) {
    return official;
  }
  return building.subtitle.toLowerCase().includes(official.toLowerCase())
    ? building.subtitle
    : `${official} · ${building.subtitle}`;
}

/**
 * Resolve a free-text campus place query to a BuildingMeta.
 * Checks exact ID, official canteen names (Sopanam / Samudra / Prasada), and alias-aware search.
 */
export function resolvePlaceQuery(buildings: BuildingMeta[], rawQuery: string): BuildingMeta | null {
  const query = rawQuery.trim();
  if (!query) {
    return null;
  }

  const byId = buildings.find((b) => b.id === query);
  if (byId) {
    return byId;
  }

  // Prefer exact normalized building name match before fuzzy/alias search
  // (avoids e.g. "main gate" resolving to "Main Gate Visitor Parking").
  const qNorm = query.toLowerCase().replace(/[^a-z0-9\s-]/g, " ").replace(/\s+/g, " ").trim();
  const named = buildings.filter((b) => b.isNamed);
  const exactName = named.find(
    (b) => b.name.toLowerCase().replace(/[^a-z0-9\s-]/g, " ").replace(/\s+/g, " ").trim() === qNorm,
  );
  if (exactName) {
    return exactName;
  }

  for (const canteen of CANTEEN_LOOKUP) {
    if (canteen.pattern.test(query)) {
      const hit = buildings.find((b) => b.id === canteen.id);
      if (hit) {
        return hit;
      }
    }
  }

  const cleaned = destinationQuery(query);
  if (cleaned) {
    const cleanedHit = searchBuildings(named, cleaned, "all", 3)[0];
    if (cleanedHit) {
      return cleanedHit;
    }
  }
  return searchBuildings(named, query, "all", 3)[0] ?? null;
}

function candidatesFor(
  named: BuildingMeta[],
  category: Exclude<BuildingCategory, "default">,
  subtype?: DynamicSubtype,
): BuildingMeta[] {
  let pool: BuildingMeta[];
  switch (subtype) {
    case "canteen":
      pool = named.filter((b) => /\bcanteen\b/i.test(b.name));
      break;
    case "mess":
      pool = named.filter((b) => /\bmess\b/i.test(b.name));
      break;
    case "gym":
      pool = named.filter((b) => /\b(?:gym|arogya|physical education)\b/i.test(b.name));
      break;
    case "court":
      pool = named.filter((b) => {
        const hay = `${b.name} ${b.tags.join(" ")}`;
        return /\b(?:court|courts|tennis|basketball|volleyball|futsal|ground)\b/i.test(hay);
      });
      break;
    case "hostel":
      pool = named.filter(
        (b) => b.category === "hostel" && !/\b(?:staff quarters|guest house)\b/i.test(b.name),
      );
      break;
    case "bank":
      pool = named.filter((b) => /\b(?:bank|atm|dhanlaxmi|post office)\b/i.test(b.name));
      break;
    case "clinic":
      pool = named.filter((b) => /\b(?:clinic|amenity|general store)\b/i.test(b.name));
      break;
    case "parcel":
      pool = named.filter((b) => /\b(?:anokha|parcel)\b/i.test(b.name));
      break;
    default:
      pool = named.filter((b) => b.category === category);
      break;
  }
  return pool.length > 0 ? pool : named.filter((b) => b.category === category);
}

function slotBuildingId(
  slot: "my_hostel" | "my_block" | "favorite_canteen",
  profile?: StudentProfile,
): string | null {
  if (!profile) {
    return null;
  }
  switch (slot) {
    case "my_hostel":
      return profile.myHostelId;
    case "my_block":
      return profile.myBlockId;
    case "favorite_canteen":
      return profile.favoriteCanteenId;
  }
}

/**
 * Resolve an AbstractTripPlan into a concrete multi-leg walking route using the real walk graph.
 * Returns `missingSlot` immediately if a required personal slot (e.g. `my_hostel`) is not saved.
 */
export function resolveAbstractTripPlan(
  plan: AbstractTripPlan,
  ctx: TripPlannerContext,
): ResolvedTripPlan {
  const source = ctx.source ?? "local-parser";
  const warnings: string[] = [];
  const byId = new Map(ctx.buildings.map((b) => [b.id, b]));
  const named = ctx.buildings.filter((b) => b.isNamed);

  // 1. Resolve start building
  let startBuilding: BuildingMeta | null = null;
  if (plan.originQuery) {
    startBuilding = resolvePlaceQuery(ctx.buildings, plan.originQuery);
    if (!startBuilding) {
      warnings.push(`Could not find starting point "${plan.originQuery}". Using default start.`);
    }
  }
  if (!startBuilding) {
    startBuilding = ctx.origin ?? byId.get(MAIN_GATE_ID) ?? null;
  }
  if (!startBuilding) {
    return {
      plan,
      route: null,
      source,
      warnings: [...warnings, "No starting point is available on the campus map."],
    };
  }

  // 2. Check personal slots first so the UI can immediately prompt the user (e.g. Hostel Picker)
  for (const stop of plan.stops) {
    if (stop.kind === "personal_slot") {
      const id = slotBuildingId(stop.slot, ctx.profile);
      if (!id || !byId.has(id)) {
        return {
          plan,
          route: null,
          missingSlot: stop.slot,
          source,
          warnings: warnings.length > 0 ? warnings : undefined,
        };
      }
    }
  }

  // 3. Pass 1: resolve fixed stops (`place` and `personal_slot`)
  const resolved: Array<StopInput | null> = new Array(plan.stops.length).fill(null);
  for (let i = 0; i < plan.stops.length; i++) {
    const stop = plan.stops[i];
    if (stop.kind === "place") {
      const hit = resolvePlaceQuery(ctx.buildings, stop.query);
      if (hit) {
        resolved[i] = {
          building: hit,
          reason: stop.reason,
          displaySubtitle: subtitleFor(hit),
        };
      } else {
        warnings.push(`Could not find "${stop.query}" on the campus map.`);
      }
    } else if (stop.kind === "personal_slot") {
      const id = slotBuildingId(stop.slot, ctx.profile);
      const hit = id ? byId.get(id) ?? null : null;
      if (hit) {
        resolved[i] = {
          building: hit,
          reason: stop.reason,
          displaySubtitle: subtitleFor(hit),
        };
      }
    }
  }

  // 4. Pass 2: resolve dynamic stops (`category_near` and `on_the_way`) using real walk times
  const walkSeconds = (from: BuildingMeta, to: BuildingMeta): number | null => {
    const r = findWalkingRoute(ctx.graph, ctx.adj, from, to);
    return r ? r.estimatedSeconds : null;
  };

  for (let i = 0; i < plan.stops.length; i++) {
    const stop = plan.stops[i];
    if (stop.kind !== "category_near" && stop.kind !== "on_the_way") {
      continue;
    }

    // Find nearest resolved stop before index `i` (falling back to startBuilding)
    let prev: BuildingMeta = startBuilding;
    for (let p = i - 1; p >= 0; p--) {
      if (resolved[p]) {
        prev = resolved[p]!.building;
        break;
      }
    }

    // Find nearest fixed/resolved stop after index `i` (if any)
    let next: BuildingMeta | null = null;
    for (let n = i + 1; n < plan.stops.length; n++) {
      if (resolved[n]) {
        next = resolved[n]!.building;
        break;
      }
    }

    const rawCandidates = candidatesFor(named, stop.category, stop.subtype);
    let best: BuildingMeta | null = null;
    let bestScore = Infinity;

    if (stop.kind === "category_near") {
      const anchor = stop.anchor ? resolvePlaceQuery(ctx.buildings, stop.anchor) : null;
      const filtered = rawCandidates.filter(
        (c) => c.id !== prev.id && (!anchor || c.id !== anchor.id),
      );
      const pool = filtered.length > 0 ? filtered : rawCandidates;

      for (const cand of pool) {
        let score: number | null = null;
        if (anchor) {
          const toAnchor = walkSeconds(cand, anchor);
          const fromPrev = walkSeconds(prev, cand);
          if (toAnchor !== null && fromPrev !== null) {
            // Primarily minimize distance to the anchor (e.g. closest canteen to AB-1),
            // using walk from previous stop as a gentle tie-breaker.
            score = toAnchor + 0.15 * fromPrev;
          }
        } else {
          score = walkSeconds(prev, cand);
        }
        if (score !== null && score < bestScore) {
          bestScore = score;
          best = cand;
        }
      }
    } else {
      // on_the_way: minimize total detour walk (prev -> candidate -> next)
      const filtered = rawCandidates.filter(
        (c) => c.id !== prev.id && (!next || c.id !== next.id),
      );
      const pool = filtered.length > 0 ? filtered : rawCandidates;

      for (const cand of pool) {
        const leg1 = walkSeconds(prev, cand);
        if (leg1 === null) {
          continue;
        }
        if (next) {
          const leg2 = walkSeconds(cand, next);
          if (leg2 === null) {
            continue;
          }
          const score = leg1 + leg2;
          if (score < bestScore) {
            bestScore = score;
            best = cand;
          }
        } else if (leg1 < bestScore) {
          bestScore = leg1;
          best = cand;
        }
      }
    }

    if (best) {
      resolved[i] = {
        building: best,
        reason: stop.reason,
        autoPicked: true,
        displaySubtitle: subtitleFor(best),
      };
    } else {
      warnings.push(`Could not find a reachable ${stop.subtype ?? stop.category} stop.`);
    }
  }

  // 5. Assemble ordered sequence: [start, ...resolvedStops]
  const orderedInputs: StopInput[] = [
    {
      building: startBuilding,
      displaySubtitle: subtitleFor(startBuilding),
    },
    ...resolved.filter((s): s is StopInput => s !== null),
  ];

  const route = findMultiStopRoute(ctx.graph, ctx.adj, ctx.buildings, orderedInputs);
  if (!route) {
    warnings.push("Could not compute a connected walking route across those stops.");
  }

  return {
    plan,
    route,
    source,
    warnings: warnings.length > 0 ? warnings : undefined,
  };
}
