import { buildDirectionSteps } from "./directions";
import { findWalkingRoute, type AdjacencyList } from "./pathfinding";
import type { MultiStopRouteResult, ResolvedTripStop, RouteLeg } from "@/types/aiTrip";
import type { BuildingMeta, WalkGraph } from "@/types/campus";

export interface StopInput {
  building: BuildingMeta;
  reason?: string;
  autoPicked?: boolean;
  displaySubtitle?: string;
}

function mergeBounds(legs: RouteLeg[]): { center: [number, number, number]; radius: number } {
  let minX = Infinity;
  let minY = Infinity;
  let minZ = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  let maxZ = -Infinity;

  for (const leg of legs) {
    for (const [px, py, pz] of leg.route.points) {
      if (px < minX) minX = px;
      if (py < minY) minY = py;
      if (pz < minZ) minZ = pz;
      if (px > maxX) maxX = px;
      if (py > maxY) maxY = py;
      if (pz > maxZ) maxZ = pz;
    }
  }

  const cx = 0.5 * (minX + maxX);
  const cy = 0.5 * (minY + maxY);
  const cz = 0.5 * (minZ + maxZ);
  const radius = Math.max(25, Math.hypot(maxX - cx, maxY - cy, maxZ - cz));
  return { center: [cx, cy, cz], radius };
}

/**
 * Chain hill-aware A* walking routes across an ordered sequence of campus stops.
 * Consecutive duplicate stop IDs are collapsed while preserving meaningful metadata.
 */
export function findMultiStopRoute(
  graph: WalkGraph,
  adj: AdjacencyList,
  allBuildings: BuildingMeta[],
  stopInputs: StopInput[],
): MultiStopRouteResult | null {
  const deduped: StopInput[] = [];
  for (const item of stopInputs) {
    const prev = deduped[deduped.length - 1];
    if (prev && prev.building.id === item.building.id) {
      // Preserve reason / autoPicked / displaySubtitle if the existing entry lacks them
      if (!prev.reason && item.reason) {
        prev.reason = item.reason;
      }
      if (prev.autoPicked === undefined && item.autoPicked !== undefined) {
        prev.autoPicked = item.autoPicked;
      }
      if (!prev.displaySubtitle && item.displaySubtitle) {
        prev.displaySubtitle = item.displaySubtitle;
      }
      continue;
    }
    deduped.push({ ...item });
  }

  if (deduped.length < 2) {
    return null;
  }

  const stops: ResolvedTripStop[] = deduped.map((entry, idx) => ({
    order: idx + 1,
    id: entry.building.id,
    name: entry.building.name,
    subtitle: entry.displaySubtitle ?? entry.building.subtitle,
    category: entry.building.category,
    center: entry.building.center,
    ...(entry.reason ? { reason: entry.reason } : {}),
    ...(entry.autoPicked ? { autoPicked: true } : {}),
  }));

  const legs: RouteLeg[] = [];
  let totalDistanceM = 0;
  let totalElevationGainM = 0;
  let totalElevationLossM = 0;
  let totalSeconds = 0;

  for (let i = 0; i < deduped.length - 1; i++) {
    const fromEntry = deduped[i];
    const toEntry = deduped[i + 1];
    const legRoute = findWalkingRoute(graph, adj, fromEntry.building, toEntry.building);
    if (!legRoute) {
      return null;
    }
    const steps = buildDirectionSteps(
      legRoute,
      fromEntry.building.name,
      toEntry.building.name,
      allBuildings,
    );
    legs.push({
      index: i,
      from: stops[i],
      to: stops[i + 1],
      route: legRoute,
      steps,
    });
    totalDistanceM += legRoute.distanceM;
    totalElevationGainM += legRoute.elevationGainM;
    totalElevationLossM += legRoute.elevationLossM;
    totalSeconds += legRoute.estimatedSeconds;
  }

  return {
    stops,
    legs,
    totalDistanceM: Math.round(totalDistanceM),
    totalElevationGainM: Math.round(totalElevationGainM),
    totalElevationLossM: Math.round(totalElevationLossM),
    totalSeconds: Math.round(totalSeconds),
    totalMinutes: Math.max(1, Math.round(totalSeconds / 60)),
    bounds: mergeBounds(legs),
  };
}
