"use client";

import { useCallback, useState, useSyncExternalStore } from "react";

/** Render quality, picked from the device and stepped down if the frame rate stays low. */
export type QualityTier = "low" | "medium" | "high";

export interface RenderProfile {
  tier: QualityTier;
  dpr: [number, number];
  shadowMapSize: number;
  /** One whole-campus shadow map that is only redrawn when the light changes. */
  staticShadows: boolean;
  treeShadows: boolean;
  simpleTrees: boolean;
  /** Fuller, lumpy tree crowns (several times the triangles, so strong devices only). */
  lushTrees: boolean;
  /** Tree sway, drifting cloud shadows and birds. */
  ambientMotion: boolean;
  /** Ambient occlusion, glow and colour grade (extra full-screen passes). */
  postEffects: boolean;
}

const PROFILES: Record<QualityTier, RenderProfile> = {
  high: {
    tier: "high", dpr: [1, 1.75], shadowMapSize: 2048, staticShadows: false,
    treeShadows: true, simpleTrees: true, lushTrees: true, ambientMotion: true, postEffects: true,
  },
  medium: {
    tier: "medium", dpr: [1, 1.5], shadowMapSize: 2048, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: true, postEffects: false,
  },
  low: {
    tier: "low", dpr: [1, 1], shadowMapSize: 1024, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: false, postEffects: false,
  },
};
const ORDER: QualityTier[] = ["low", "medium", "high"];

function detectTier(): QualityTier {
  const handheld = window.matchMedia("(pointer: coarse)").matches;
  const memoryGb = (navigator as Navigator & { deviceMemory?: number }).deviceMemory;
  const cores = navigator.hardwareConcurrency || 4;
  if ((memoryGb !== undefined && memoryGb <= 3) || cores < 4) return "low";
  if (handheld || cores <= 4 || (memoryGb !== undefined && memoryGb <= 4)) return "medium";
  return "high";
}

function subscribe(onChange: () => void): () => void {
  const media = window.matchMedia("(pointer: coarse)");
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

function subscribeMotion(onChange: () => void): () => void {
  const media = window.matchMedia("(prefers-reduced-motion: reduce)");
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

export function useRenderProfile(): { profile: RenderProfile; stepDown: () => void } {
  const detected = useSyncExternalStore(subscribe, detectTier, () => "medium" as QualityTier);
  const reducedMotion = useSyncExternalStore(
    subscribeMotion,
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false,
  );
  const [penalty, setPenalty] = useState(0);
  const stepDown = useCallback(() => setPenalty((p) => Math.min(p + 1, ORDER.length - 1)), []);
  const tier = ORDER[Math.max(0, ORDER.indexOf(detected) - penalty)];
  const base = PROFILES[tier];
  return {
    profile: reducedMotion ? { ...base, ambientMotion: false } : base,
    stepDown,
  };
}
