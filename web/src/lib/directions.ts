/**
 * Turn-by-turn walking instructions from a route polyline, referencing nearby named buildings.
 *
 * Coordinates are local Three.js space: +X east, +Z south. Looking down with north up, a positive 2D
 * cross product (d1.x * d2.z - d1.z * d2.x) is a right turn.
 */

import type { BuildingMeta, RouteResult, WalkGraphNode } from "@/types/campus";
import { formatMeters, walkingDistance } from "./geo";

export type StepKind = "start" | "straight" | "slight-left" | "slight-right" | "left" | "right" | "sharp-left" | "sharp-right" | "arrive";

export interface DirectionStep {
  kind: StepKind;
  text: string;
  distanceM: number; // distance walked after this instruction (0 for arrive)
  passing?: string; // optional "You’ll pass X on your left" clause for long runs
}

type P = [number, number]; // (x, z)

function perpDistance(p: P, a: P, b: P): number {
  const dx = b[0] - a[0];
  const dz = b[1] - a[1];
  const len2 = dx * dx + dz * dz;
  if (len2 === 0) {
    return Math.hypot(p[0] - a[0], p[1] - a[1]);
  }
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / len2));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dz));
}

function simplify(points: P[], tolerance: number): P[] {
  if (points.length <= 2) {
    return points;
  }
  let maxD = 0;
  let idx = 0;
  for (let i = 1; i < points.length - 1; i++) {
    const d = perpDistance(points[i], points[0], points[points.length - 1]);
    if (d > maxD) {
      maxD = d;
      idx = i;
    }
  }
  if (maxD <= tolerance) {
    return [points[0], points[points.length - 1]];
  }
  const left = simplify(points.slice(0, idx + 1), tolerance);
  const right = simplify(points.slice(idx), tolerance);
  return [...left.slice(0, -1), ...right];
}

function compassWord(dx: number, dz: number): string {
  // bearing clockwise from north; north is -Z
  const bearing = (Math.atan2(dx, -dz) * 180) / Math.PI;
  const b = (bearing + 360) % 360;
  const names = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];
  return names[Math.round(b / 45) % 8];
}

function turnKind(angleDeg: number, cross: number): StepKind {
  const right = cross > 0;
  if (angleDeg < 35) {
    return "straight";
  }
  if (angleDeg < 60) {
    return right ? "slight-right" : "slight-left";
  }
  if (angleDeg < 140) {
    return right ? "right" : "left";
  }
  return right ? "sharp-right" : "sharp-left";
}

const TURN_TEXT: Record<StepKind, string> = {
  start: "Start",
  straight: "Continue straight",
  "slight-left": "Bear left",
  "slight-right": "Bear right",
  left: "Turn left",
  right: "Turn right",
  "sharp-left": "Make a sharp left",
  "sharp-right": "Make a sharp right",
  arrive: "Arrive",
};

function shortName(b: BuildingMeta): string {
  return b.name.replace(/\s*\(.*?\)\s*/g, " ").replace(/\s+-\s+.*$/, "").trim();
}

function nearestLandmark(
  p: P,
  landmarks: BuildingMeta[],
  exclude: Set<string>,
  maxDist: number,
): BuildingMeta | null {
  let best: BuildingMeta | null = null;
  let bestD = maxDist;
  for (const b of landmarks) {
    if (exclude.has(b.id)) {
      continue;
    }
    const d = Math.hypot(b.center[0] - p[0], b.center[2] - p[1]) - Math.min(b.boundingRadius, 25);
    if (d < bestD) {
      bestD = d;
      best = b;
    }
  }
  return best;
}

export function buildDirectionSteps(
  route: RouteResult,
  fromLabel: string,
  toLabel: string,
  landmarks: BuildingMeta[],
): DirectionStep[] {
  const raw: P[] = route.points.map((p: WalkGraphNode) => [p[0], p[2]]);
  const pts = simplify(raw, 6);
  if (pts.length < 2) {
    return [{ kind: "arrive", text: `${toLabel} is right here`, distanceM: 0 }];
  }

  const named = landmarks.filter((b) => b.isNamed);
  const exclude = new Set<string>([route.fromId, route.toId]);
  const used = new Set<string>(); // short names already mentioned (blocks of one complex share a name)
  const pick = (p: P, maxDist: number): BuildingMeta | null => {
    const candidates = named.filter((b) => !used.has(shortName(b)));
    const lm = nearestLandmark(p, candidates, exclude, maxDist);
    if (lm) {
      used.add(shortName(lm));
    }
    return lm;
  };
  const steps: DirectionStep[] = [];

  const legLen = (i: number) => Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
  const legDir = (i: number): P => {
    const l = legLen(i) || 1;
    return [(pts[i + 1][0] - pts[i][0]) / l, (pts[i + 1][1] - pts[i][1]) / l];
  };

  // Group the polyline into "runs" separated by real turns.
  let runDist = legLen(0);
  const firstDir = legDir(0);
  steps.push({
    kind: "start",
    text: `${fromLabel === "Your location" ? "Head" : `From ${fromLabel}, head`} ${compassWord(firstDir[0], firstDir[1])}`,
    distanceM: 0,
  });

  const passBy = (startIdx: number, endIdx: number): string => {
    // Mention one building passed along a long run, with its side.
    const a = pts[startIdx];
    const b = pts[endIdx];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len < 90) {
      return "";
    }
    const mid: P = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const lm = pick(mid, 45);
    if (!lm) {
      return "";
    }
    const d: P = [(b[0] - a[0]) / len, (b[1] - a[1]) / len];
    const cross = d[0] * (lm.center[2] - mid[1]) - d[1] * (lm.center[0] - mid[0]);
    const landmark = shortName(lm);
    return `You’ll pass ${landmark === "Tennis Courts" ? "the tennis courts" : landmark} on your ${cross > 0 ? "right" : "left"}.`;
  };

  let runStart = 0;
  for (let i = 1; i < pts.length - 1; i++) {
    const d1 = legDir(i - 1);
    const d2 = legDir(i);
    const dot = Math.max(-1, Math.min(1, d1[0] * d2[0] + d1[1] * d2[1]));
    const angle = (Math.acos(dot) * 180) / Math.PI;
    const cross = d1[0] * d2[1] - d1[1] * d2[0];
    const kind = turnKind(angle, cross);
    if (kind === "straight") {
      runDist += legLen(i);
      continue;
    }
    // Close the current run on the previous step.
    steps[steps.length - 1].distanceM += runDist;
    steps[steps.length - 1].passing = passBy(runStart, i) || undefined;
    const lm = pick(pts[i], 35);
    steps.push({
      kind,
      text: `${TURN_TEXT[kind]}${lm ? ` at ${shortName(lm)}` : ""}`,
      distanceM: 0,
    });
    runStart = i;
    runDist = legLen(i);
  }
  steps[steps.length - 1].distanceM += runDist;
  steps[steps.length - 1].passing = passBy(runStart, pts.length - 1) || undefined;

  steps.push({ kind: "arrive", text: `You’ve reached ${toLabel}.`, distanceM: 0 });

  // Fold short jogs (< 18 m) into the following instruction so long routes stay readable.
  const merged: DirectionStep[] = [];
  for (const s of steps) {
    const prev = merged[merged.length - 1];
    if (prev && prev.kind !== "start" && prev.distanceM < 18 && s.kind !== "arrive") {
      const keepLandmark = / at /.test(prev.text) && !/ at /.test(s.text);
      prev.kind = s.kind;
      prev.text = keepLandmark ? `${TURN_TEXT[s.kind]}${prev.text.slice(prev.text.indexOf(" at "))}` : s.text;
      prev.distanceM += s.distanceM;
      prev.passing = s.passing ?? prev.passing;
      continue;
    }
    merged.push({ ...s });
  }
  return merged.map((s) => {
    if (s.kind === "arrive" || s.distanceM <= 0) {
      return s;
    }
    const walk = s.kind === "start" ? "for" : "and walk";
    return { ...s, text: `${s.text} ${walk} ${walkingDistance(s.distanceM)}.${s.passing ? ` ${s.passing}` : ""}` };
  });
}

export function describeStepDistance(step: DirectionStep): string {
  return step.distanceM > 0 ? formatMeters(step.distanceM) : "";
}
