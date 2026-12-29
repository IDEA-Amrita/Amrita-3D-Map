import { MY_LOCATION_TOKEN, type SlugIndex } from "./urlState";
import type { ResolvedTripStop, RouteLeg } from "@/types/aiTrip";
import type { BuildingMeta } from "@/types/campus";

function slugFor(id: string, index: SlugIndex): string {
  if (id === MY_LOCATION_TOKEN) {
    return MY_LOCATION_TOKEN;
  }
  return index.slugById.get(id) ?? id;
}

function resolveToken(
  token: string,
  index: SlugIndex,
  byId: Map<string, BuildingMeta>,
): BuildingMeta | null {
  const cleaned = token.trim();
  if (!cleaned) {
    return null;
  }
  const bySlugId = index.idBySlug.get(cleaned.toLowerCase());
  if (bySlugId) {
    return byId.get(bySlugId) ?? null;
  }
  return byId.get(cleaned) ?? null;
}

/**
 * Serialize an ordered list of stop IDs into a shareable query string:
 * `?from=<first>&via=<mid1>,<mid2>&to=<last>` (preserving `debug=1` when requested).
 */
export function encodeMultiStopSearch(
  stopIds: string[],
  index: SlugIndex,
  keepDebug = false,
): string {
  const cleaned = stopIds.map((id) => id.trim()).filter(Boolean);
  if (cleaned.length < 2) {
    return "";
  }
  const params = new URLSearchParams();
  if (keepDebug) {
    params.set("debug", "1");
  }
  params.set("from", slugFor(cleaned[0], index));
  if (cleaned.length > 2) {
    const vias = cleaned.slice(1, -1).map((id) => slugFor(id, index));
    params.set("via", vias.join(","));
  }
  params.set("to", slugFor(cleaned[cleaned.length - 1], index));
  return `?${params.toString()}`;
}

/**
 * Parse `?from=...&via=...&to=...` back into an ordered array of BuildingMeta stops.
 * Drops unknown/empty `via` slugs gracefully, collapses consecutive duplicates, and returns
 * `null` if `from` or `to` is missing/invalid or fewer than 2 distinct valid stops remain.
 */
export function decodeMultiStopSearch(
  search: string,
  buildings: BuildingMeta[],
  index: SlugIndex,
): BuildingMeta[] | null {
  const params = new URLSearchParams(search);
  const rawFrom = params.get("from");
  const rawTo = params.get("to");
  if (!rawFrom || !rawTo) {
    return null;
  }

  const byId = new Map(buildings.map((b) => [b.id, b]));
  const from = resolveToken(rawFrom, index, byId);
  const to = resolveToken(rawTo, index, byId);
  if (!from || !to) {
    return null;
  }

  const viaRaw = params.get("via");
  const viaStops: BuildingMeta[] = [];
  if (viaRaw) {
    for (const part of viaRaw.split(",")) {
      const hit = resolveToken(part, index, byId);
      if (hit) {
        viaStops.push(hit);
      }
    }
  }

  const ordered = [from, ...viaStops, to];
  const deduped: BuildingMeta[] = [];
  for (const stop of ordered) {
    if (deduped[deduped.length - 1]?.id === stop.id) {
      continue;
    }
    deduped.push(stop);
  }
  return deduped.length >= 2 ? deduped : null;
}

const OFFICIAL_CANTEEN_NAMES = ["Sopanam", "Samudra", "Prasada"];

function spokenStopName(stop: ResolvedTripStop): string {
  const sub = stop.subtitle?.trim();
  if (!sub) {
    return stop.name;
  }
  const official = OFFICIAL_CANTEEN_NAMES.find(
    (name) =>
      sub.toLowerCase().includes(name.toLowerCase()) &&
      !stop.name.toLowerCase().includes(name.toLowerCase()),
  );
  return official ? `${stop.name}, ${official}` : stop.name;
}

/**
 * Natural spoken announcement for VoiceGuide when arriving at a stop in a multi-stop trip.
 */
export function buildLegTransitionCue(
  completedLeg: RouteLeg,
  nextLeg: RouteLeg | null,
): string {
  const arrived = spokenStopName(completedLeg.to);
  if (!nextLeg) {
    return `You’ve reached your final destination, ${arrived}.`;
  }
  const nextName = spokenStopName(nextLeg.to);
  const minutes = Math.max(1, Math.round(nextLeg.route.estimatedSeconds / 60));
  return `You’ve reached ${arrived}. Next stop: ${nextName}, about a ${minutes}-minute walk.`;
}
