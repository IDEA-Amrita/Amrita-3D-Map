"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { useDetectedGpuLabel, useRenderProfile, type QualityPreference } from "@/lib/deviceProfile";

export interface DevPerfStats {
  fps: number;
  triangles: number;
  calls: number;
  geometries: number;
}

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
  const durationRef = useRef(0);
  const get = useThree((state) => state.get);

  // Count the entire previous frame, including all post-processing draws.
  useEffect(() => {
    const { info } = get().gl;
    const autoReset = info.autoReset;
    info.autoReset = false;
    return () => { info.autoReset = autoReset; };
  }, [get]);

  useFrame(({ gl }, delta) => {
    const { info } = gl;
    if (delta > 0.2) {
      framesRef.current = 0;
      durationRef.current = 0;
    } else {
      framesRef.current++;
      durationRef.current += delta;
      if (durationRef.current >= 0.5) {
        const fps = Math.round(framesRef.current / durationRef.current);
        const { triangles, calls } = info.render;
        publishDevStats({ fps, triangles, calls, geometries: info.memory.geometries });
        framesRef.current = 0;
        durationRef.current = 0;
      }
    }
    info.reset();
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
      <span className="tabular-nums">{stats.triangles.toLocaleString()} tris/frame</span>
      <span className="opacity-40">|</span>
      <span className="tabular-nums">{stats.calls} draws</span>
      <span className="opacity-40">|</span>
      <span className="uppercase">{profile.tier}</span>
      <span className="opacity-40">|</span>
      <span>{gpuLabel}</span>
    </div>
  );
}
