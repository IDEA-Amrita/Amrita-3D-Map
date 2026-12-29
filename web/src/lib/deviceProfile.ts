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

let gpuTierCap: QualityTier | null = null;
let gpuLabel = "GPU?";
let autoPenalty = 0;
const stateListeners = new Set<() => void>();

function notifyProfileListeners(): void {
  stateListeners.forEach((l) => l());
}

function subscribeProfileState(onChange: () => void): () => void {
  stateListeners.add(onChange);
  return () => stateListeners.delete(onChange);
}

/**
 * Inspect the active WebGL renderer once the Canvas context is created so integrated laptop
 * GPUs and software fallback rasterizers drop to an appropriate initial quality tier.
 */
export function reportWebGlRenderer(gl: WebGLRenderingContext | WebGL2RenderingContext): void {
  let detected: QualityTier = "high";
  let shortGpu = "Unknown GPU";
  try {
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = ext
      ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) ?? "")
      : String(gl.getParameter(gl.RENDERER) ?? "");
    if (/swiftshader|llvmpipe|softpipe|microsoft basic render/i.test(renderer)) {
      detected = "low";
      shortGpu = "Software";
    } else if (/intel.*(uhd|iris|hd\s*graphics|arc\(tm\)\s*graphics)|intel\(r\)\s*graphics/i.test(renderer)) {
      detected = "medium";
      shortGpu = "Intel iGPU";
    } else if (/nvidia|geforce|rtx|gtx/i.test(renderer)) {
      const m = renderer.match(/(RTX|GTX)\s*\d+\w*/i);
      shortGpu = m ? m[0] : "NVIDIA";
    } else if (renderer) {
      shortGpu = renderer.replace(/^ANGLE\s*\([^,]+,\s*/i, "").slice(0, 18);
    }
  } catch {
    detected = "high";
  }
  if (gpuTierCap !== detected || gpuLabel !== shortGpu) {
    gpuTierCap = detected;
    gpuLabel = shortGpu;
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
    if (autoPenalty < ORDER.length - 1) {
      autoPenalty += 1;
      notifyProfileListeners();
    }
  }, []);

  const cappedIdx = gpuCap
    ? Math.min(ORDER.indexOf(detected), ORDER.indexOf(gpuCap))
    : ORDER.indexOf(detected);
  const autoTier = ORDER[Math.max(0, cappedIdx - penalty)];
  const tier = preference === "auto" ? autoTier : preference;
  const base = PROFILES[tier];
  return {
    profile: reducedMotion ? { ...base, ambientMotion: false } : base,
    autoTier,
    stepDown,
  };
}
