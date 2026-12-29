"use client";

import { useCallback, useSyncExternalStore } from "react";

/** Render quality, picked from the device and stepped down if the frame rate stays low. */
export type QualityTier = "low" | "medium" | "high";
export type QualityPreference = "auto" | QualityTier;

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
    tier: "high", dpr: [1, 1.5], shadowMapSize: 2048, staticShadows: false,
    treeShadows: true, simpleTrees: true, lushTrees: true, ambientMotion: true, postEffects: true,
  },
  medium: {
    tier: "medium", dpr: [1, 1.35], shadowMapSize: 2048, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: true, postEffects: false,
  },
  low: {
    tier: "low", dpr: [0.78, 0.8], shadowMapSize: 512, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: false, postEffects: false,
  },
};
const ORDER: QualityTier[] = ["low", "medium", "high"];
const MAX_AUTO_PENALTY = 1;
const STEP_DOWN_COOLDOWN_MS = 4000;
const STEP_UP_COOLDOWN_MS = 8000;

let gpuTierCap: QualityTier | null = null;
let gpuLabel = "GPU?";
let autoPenalty = 0;
let lastAutoAdjustMs = -Infinity;
const stateListeners = new Set<() => void>();

function notifyProfileListeners(): void {
  stateListeners.forEach((l) => l());
}

function subscribeProfileState(onChange: () => void): () => void {
  stateListeners.add(onChange);
  return () => stateListeners.delete(onChange);
}

/**
 * Classify a WebGL renderer string so software fallback rasterizers drop to "low",
 * while real hardware GPUs (including Intel Iris / Arc / UHD) start at "high" and let
 * sustained frame rate decide if they should step down to "medium".
 */
export function classifyGpuRenderer(renderer: string): { cap: QualityTier; label: string } {
  if (/swiftshader|llvmpipe|softpipe|microsoft basic render/i.test(renderer)) {
    return { cap: "low", label: "Software" };
  }
  if (/nvidia|geforce|rtx|gtx/i.test(renderer)) {
    const m = renderer.match(/(RTX|GTX)\s*\d+\w*/i);
    return { cap: "high", label: m ? m[0] : "NVIDIA" };
  }
  if (/intel/i.test(renderer)) {
    if (/arc\b|arc\(tm\)/i.test(renderer)) return { cap: "high", label: "Intel Arc" };
    if (/iris/i.test(renderer)) return { cap: "high", label: "Intel Iris" };
    return { cap: "high", label: "Intel iGPU" };
  }
  const cleaned = renderer.replace(/^ANGLE\s*\([^,]+,\s*/i, "").trim().slice(0, 18);
  return { cap: "high", label: cleaned || "Unknown GPU" };
}

/**
 * Resolve the active Auto quality tier from device heuristics, GPU cap, and FPS penalty.
 * Hardware GPUs floor at "medium" so Auto never drops a capable laptop into low-power mode.
 */
export function resolveAutoTier(
  detected: QualityTier,
  gpuCap: QualityTier | null,
  penalty: number,
): QualityTier {
  const baseIdx = gpuCap
    ? Math.min(ORDER.indexOf(detected), ORDER.indexOf(gpuCap))
    : ORDER.indexOf(detected);
  // Only allow Auto to pick "low" (lowPower mode) on detected software renderers
  // or ultra-low-spec devices (<= 3 GB RAM / < 4 cores). Hardware GPUs floor at "medium".
  const minIdx = detected === "low" || gpuCap === "low" ? 0 : 1;
  return ORDER[Math.max(minIdx, baseIdx - Math.max(0, penalty))];
}

/**
 * Inspect the active WebGL renderer once the Canvas context is created.
 */
export function reportWebGlRenderer(gl: WebGLRenderingContext | WebGL2RenderingContext): void {
  let result: { cap: QualityTier; label: string } = { cap: "high", label: "Unknown GPU" };
  try {
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = ext
      ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) ?? "")
      : String(gl.getParameter(gl.RENDERER) ?? "");
    result = classifyGpuRenderer(renderer);
  } catch {
    result = { cap: "high", label: "Unknown GPU" };
  }
  if (gpuTierCap !== result.cap || gpuLabel !== result.label) {
    gpuTierCap = result.cap;
    gpuLabel = result.label;
    notifyProfileListeners();
  }
}

export function useDetectedGpuLabel(): string {
  return useSyncExternalStore(subscribeProfileState, () => gpuLabel, () => "GPU?");
}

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

export function useRenderProfile(preference: QualityPreference = "auto"): {
  profile: RenderProfile;
  autoTier: QualityTier;
  stepDown: () => void;
  stepUp: () => void;
} {
  const detected = useSyncExternalStore(subscribe, detectTier, () => "medium" as QualityTier);
  const reducedMotion = useSyncExternalStore(
    subscribeMotion,
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false,
  );
  const gpuCap = useSyncExternalStore(subscribeProfileState, () => gpuTierCap, () => null);
  const penalty = useSyncExternalStore(subscribeProfileState, () => autoPenalty, () => 0);

  const stepDown = useCallback(() => {
    const now = performance.now();
    if (autoPenalty < MAX_AUTO_PENALTY && now - lastAutoAdjustMs >= STEP_DOWN_COOLDOWN_MS) {
      autoPenalty += 1;
      lastAutoAdjustMs = now;
      notifyProfileListeners();
    }
  }, []);

  const stepUp = useCallback(() => {
    const now = performance.now();
    if (autoPenalty > 0 && now - lastAutoAdjustMs >= STEP_UP_COOLDOWN_MS) {
      autoPenalty -= 1;
      lastAutoAdjustMs = now;
      notifyProfileListeners();
    }
  }, []);

  const autoTier = resolveAutoTier(detected, gpuCap, penalty);
  const tier = preference === "auto" ? autoTier : preference;
  const base = PROFILES[tier];
  return {
    profile: reducedMotion ? { ...base, ambientMotion: false } : base,
    autoTier,
    stepDown,
    stepUp,
  };
}
