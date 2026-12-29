"use client";

import { useRef, useSyncExternalStore } from "react";
import { useFrame } from "@react-three/fiber";
import { useDetectedGpuLabel, useRenderProfile, type QualityPreference } from "@/lib/deviceProfile";

export interface DevPerfStats {
  fps: number;
  triangles: number;
  calls: number;
  geometries: number;
}

const TRIANGLE_BUDGET = 240_000;

let latestStats: DevPerfStats | null = null;
const listeners = new Set<() => void>();

function publishDevStats(stats: DevPerfStats): void {
  latestStats = stats;
  listeners.forEach((l) => l());
}

function subscribeDevStats(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function DevPerfProbe() {
  const framesRef = useRef(0);
  const lastSampleRef = useRef(0);

  useFrame((state) => {
    const now = performance.now();
    if (lastSampleRef.current === 0) {
      lastSampleRef.current = now;
      return;
    }

    framesRef.current += 1;
    const elapsed = now - lastSampleRef.current;
    if (elapsed >= 500) {
      const fps = Math.round((framesRef.current * 1000) / elapsed);
      const { triangles, calls } = state.gl.info.render;
      const { geometries } = state.gl.info.memory;
      publishDevStats({ fps, triangles, calls, geometries });
      framesRef.current = 0;
      lastSampleRef.current = now;
    }
  });

  return null;
}

export function DevPerfBadge({
  isNight,
  qualityPreference = "auto",
}: {
  isNight: boolean;
  qualityPreference?: QualityPreference;
}) {
  const stats = useSyncExternalStore(
    subscribeDevStats,
    () => latestStats,
    () => null,
  );
  const gpuLabel = useDetectedGpuLabel();
  const { profile } = useRenderProfile(qualityPreference);
  if (!stats) {
    return null;
  }
  const overBudget = stats.triangles > TRIANGLE_BUDGET;

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none fixed bottom-3 left-14 z-10 hidden items-center gap-2 rounded-lg border px-2.5 py-1 font-mono text-[11px] backdrop-blur-md sm:flex ${
        isNight
          ? "border-slate-400/20 bg-slate-900/80 text-slate-200"
          : "border-slate-900/12 bg-[#FAFBF9]/85 text-slate-700"
      }`}
    >
      <span className="font-semibold tabular-nums">{stats.fps} FPS</span>
      <span className="opacity-40">|</span>
      <span
        className={`tabular-nums ${
          overBudget
            ? "font-semibold text-red-500"
            : isNight
              ? "text-emerald-300"
              : "text-emerald-700"
        }`}
      >
        {stats.triangles.toLocaleString()} / 240k tris
      </span>
      <span className="opacity-40">|</span>
      <span className="tabular-nums">{stats.calls} draws</span>
      <span className="opacity-40">|</span>
      <span className="uppercase">{profile.tier}</span>
      <span className="opacity-40">|</span>
      <span>{gpuLabel}</span>
    </div>
  );
}
