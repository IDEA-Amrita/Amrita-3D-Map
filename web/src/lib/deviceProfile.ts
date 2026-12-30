"use client";

import { useSyncExternalStore } from "react";
import type { WebGLRenderer } from "three";

/** Both post-processing and the sky reflection probe write to half-float targets. */
export function supportsHalfFloatTargets(gl: WebGLRenderer): boolean {
  return gl.extensions.has("EXT_color_buffer_float") || gl.extensions.has("EXT_color_buffer_half_float");
}

/** Render quality, picked from the device and stepped down if the frame rate stays low. */
export type QualityTier = "low" | "medium" | "high";
export type QualityPreference = "auto" | QualityTier;

export interface RenderProfile {
  tier: QualityTier;
  dpr: [number, number];
  movingDpr: number;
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
    tier: "high", dpr: [1, 1.5], movingDpr: 0.95, shadowMapSize: 2048, staticShadows: false,
    treeShadows: true, simpleTrees: true, lushTrees: true, ambientMotion: true, postEffects: true,
  },
  medium: {
    tier: "medium", dpr: [1, 1.35], movingDpr: 0.85, shadowMapSize: 1536, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: true, postEffects: false,
  },
  low: {
    tier: "low", dpr: [0.78, 0.8], movingDpr: 0.72, shadowMapSize: 512, staticShadows: true,
    treeShadows: false, simpleTrees: true, lushTrees: false, ambientMotion: false, postEffects: false,
  },
};
export interface MotionQuality {
  moving: boolean;
  penalty: number;
  settledPenalty: number;
}

// Change pixel count immediately. Rebuilding geometry and shadow maps during
// a drag costs a long frame, so apply those changes only when motion ends.
export function setMotion(state: MotionQuality, moving: boolean): MotionQuality {
  if (state.moving === moving) return state;
  return { ...state, moving, settledPenalty: state.penalty };
}

export function adjustMotion(state: MotionQuality, direction: -1 | 1, ceiling: number): MotionQuality {
  const penalty = Math.min(ceiling, Math.max(0, state.penalty - direction));
  return penalty === state.penalty ? state : { ...state, penalty };
}

const ORDER: QualityTier[] = ["low", "medium", "high"];
const MAX_AUTO_PENALTY = 1;
const STEP_DOWN_COOLDOWN_MS = 4000;
const STEP_UP_COOLDOWN_MS = 8000;

let gpuTierCap: QualityTier | null = null;
let gpuLabel = "GPU?";
const INITIAL_QUALITY: MotionQuality = { moving: false, penalty: 0, settledPenalty: 0 };
let motionQuality = INITIAL_QUALITY;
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

export function useRenderProfile(preference: QualityPreference = "auto") {
  const detected = useSyncExternalStore(subscribe, detectTier, () => "medium" as QualityTier);
  const reducedMotion = useSyncExternalStore(
    subscribeMotion,
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false,
  );
  const gpuCap = useSyncExternalStore(subscribeProfileState, () => gpuTierCap, () => null);
  const penalty = useSyncExternalStore(subscribeProfileState, () => motionQuality.settledPenalty, () => 0);
  const autoTier = resolveAutoTier(detected, gpuCap, penalty);
  const tier = preference === "auto" ? autoTier : preference;
  const base = PROFILES[tier];
  const ceiling = preference === "auto" ? resolveAutoTier(detected, gpuCap, 0) : preference;
  return {
    profile: reducedMotion ? { ...base, ambientMotion: false } : base,
    autoTier,
    ceiling,
    reducedMotion,
  };
}

function onMotionChange(moving: boolean) {
  const next = setMotion(motionQuality, moving);
  if (next === motionQuality) return;
  motionQuality = next;
  notifyProfileListeners();
}

function adjust(direction: -1 | 1) {
  const now = performance.now();
  const cooldown = direction < 0 ? STEP_DOWN_COOLDOWN_MS : STEP_UP_COOLDOWN_MS;
  if (now - lastAutoAdjustMs < cooldown) return;
  const next = adjustMotion(motionQuality, direction, MAX_AUTO_PENALTY);
  if (next === motionQuality) return;
  motionQuality = next;
  lastAutoAdjustMs = now;
  notifyProfileListeners();
}

// Only the canvas needs to subscribe to movement. Settings and the developer
// badge read the settled tier, so a drag doesn't rerender the map shell.
export function useCameraProfile(preference: QualityPreference) {
  const { profile, ceiling, reducedMotion } = useRenderProfile(preference);
  const { moving } = useSyncExternalStore(subscribeProfileState, () => motionQuality, () => INITIAL_QUALITY);
  const highEnd = ceiling === "high";
  const adaptive = preference === "auto" && highEnd;
  // Keep DPR stable during camera motion so WebGL never clears/resizes the canvas mid-drag
  // or after the 200ms settle timeout under frameloop="demand" (prevents full-map blank flashes).
  const dpr = profile.dpr;
  return { profile, reducedMotion, highEnd, adaptive, moving, dpr, onMotionChange, adjust };
}
