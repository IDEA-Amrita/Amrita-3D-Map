"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, AudioLines, ChevronLeft, RotateCcw, Volume2, VolumeX } from "lucide-react";
import type { DirectionStep } from "@/lib/directions";
import type { RouteResult } from "@/types/campus";
import { playGuide, prefetchGuide } from "@/lib/guideSpeech";
import { liveCue } from "@/lib/voice";
import type { UserLocation3D } from "./UserLocationMarker";

function minDistanceToRouteXZ(loc: UserLocation3D, points: Array<[number, number, number]>): number {
  if (points.length === 0) return Infinity;
  if (points.length === 1) {
    return Math.hypot(loc.x - points[0][0], loc.z - points[0][2]);
  }
  let best = Infinity;
  for (let i = 0; i < points.length - 1; i++) {
    const [ax, , az] = points[i];
    const [bx, , bz] = points[i + 1];
    const abx = bx - ax;
    const abz = bz - az;
    const lenSq = abx * abx + abz * abz;
    const t = lenSq > 1e-6 ? Math.max(0, Math.min(1, ((loc.x - ax) * abx + (loc.z - az) * abz) / lenSq)) : 0;
    const d = Math.hypot(loc.x - (ax + t * abx), loc.z - (az + t * abz));
    if (d < best) best = d;
  }
  return best;
}

export default function VoiceGuide({
  enabled,
  toggle,
  steps,
  route,
  location,
  compact = false,
}: {
  enabled: boolean;
  toggle: () => void;
  steps: DirectionStep[];
  route: RouteResult;
  location: UserLocation3D | null;
  compact?: boolean;
}) {
  const routeKey = `${route.fromId}->${route.toId}`;
  const [stepState, setStepState] = useState({ routeKey, index: 0 });
  const index = stepState.routeKey === routeKey ? stepState.index : 0;
  const setIndex = (next: number) => setStepState({ routeKey, index: next });
  const previous = useRef("");
  const stopPlayback = useRef<(() => void) | null>(null);
  const [unavailableCue, setUnavailableCue] = useState<string | null>(null);

  useEffect(() => {
    previous.current = "";
  }, [routeKey]);

  const safeIndex = Math.min(index, Math.max(0, steps.length - 1));
  const weak =
    location &&
    (location.accuracyM > 25 ||
      route.points.length === 0 ||
      minDistanceToRouteXZ(location, route.points) > 40);
  const cue = weak
    ? "Waiting for a better GPS fix. Check the map."
    : location
      ? liveCue(steps, route.distanceM)
      : (steps[safeIndex]?.text ?? "");

  // The route is rebuilt on every fix. Announce turns once, ignoring small distance changes.
  const key = location ? cue.replace(/[0-9.]+\s*(?:kilo)?meters?\b/g, "#") : String(safeIndex);
  const nextCue = !location ? (steps[safeIndex + 1]?.text ?? "") : "";
  const voiceUnavailable = enabled && unavailableCue === cue;

  useEffect(() => {
    if (!enabled) return;
    return () => {
      previous.current = "";
      stopPlayback.current?.();
    };
  }, [enabled]);

  useEffect(() => {
    if (!enabled || previous.current === key) return;
    previous.current = key;
    stopPlayback.current?.();
    stopPlayback.current = playGuide(cue, {
      onUnavailable: () => setUnavailableCue(cue),
    });
  }, [enabled, cue, key]);

  useEffect(() => {
    if (!enabled || !nextCue) return;
    prefetchGuide(nextCue);
  }, [enabled, nextCue]);

  function replay() {
    setUnavailableCue(null);
    stopPlayback.current?.();
    stopPlayback.current = playGuide(cue, {
      onUnavailable: () => setUnavailableCue(cue),
    });
  }

  const mode = location ? "guide" : "preview";
  const last = safeIndex >= steps.length - 1;

  if (!enabled) {
    if (compact) {
      return (
        <button
          type="button"
          onClick={toggle}
          className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl bg-brand px-3 text-xs font-semibold text-white active:scale-[0.97]"
        >
          <Volume2 size={15} /> Voice
        </button>
      );
    }
    return (
      <button
        type="button"
        onClick={toggle}
        className="mt-3 flex min-h-11 items-center justify-center gap-2 rounded-xl bg-brand text-sm font-semibold text-white transition-transform active:scale-[0.98]"
      >
        <Volume2 size={17} /> Start voice {mode}
      </button>
    );
  }

  if (compact) {
    return (
      <section
        aria-label="Spoken directions"
        className="mt-2.5 flex items-center gap-2 rounded-2xl bg-linear-to-br from-[#971b47] to-[#5d102e] px-3 py-2 text-white"
      >
        <AudioLines className="shrink-0 text-rose-200" size={16} aria-hidden="true" />
        <p className="min-w-0 flex-1 line-clamp-2 text-[0.8125rem] leading-tight font-medium">
          {cue}
        </p>
        {!location && (
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              disabled={safeIndex === 0}
              aria-label="Previous step"
              onClick={() => setIndex(safeIndex - 1)}
              className="grid size-8 place-items-center rounded-lg bg-white/12 disabled:opacity-35"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              onClick={() => (last ? toggle() : setIndex(safeIndex + 1))}
              className="flex h-8 items-center gap-1 rounded-lg bg-white px-2.5 text-xs font-semibold text-brand"
            >
              {last ? "Done" : <>Next <ArrowRight size={13} /></>}
            </button>
          </div>
        )}
        <button
          type="button"
          aria-label={`Mute voice ${mode}`}
          title="Mute voice"
          onClick={toggle}
          className="grid size-8 shrink-0 place-items-center rounded-lg hover:bg-white/15"
        >
          <VolumeX size={16} />
        </button>
      </section>
    );
  }

  return (
    <section
      aria-label="Spoken directions"
      className="mt-3 shrink-0 rounded-2xl bg-linear-to-br from-[#971b47] to-[#5d102e] px-3 pb-2.5 pt-1 text-white"
    >
      <div className="flex items-center gap-2">
        <AudioLines className="text-rose-200" size={17} aria-hidden="true" />
        <span className="text-sm font-semibold">
          {location ? "Live guidance" : "Voice preview"}
        </span>
        {!location && (
          <span className="text-xs tabular-nums text-rose-100">
            Step {safeIndex + 1} of {steps.length}
          </span>
        )}
        <button
          type="button"
          aria-label={`Mute voice ${mode}`}
          title="Mute voice"
          onClick={toggle}
          className="ml-auto grid size-10 place-items-center rounded-xl hover:bg-white/15"
        >
          <VolumeX size={17} />
        </button>
      </div>
      {!location && (
        <div className="mb-2 flex gap-1" aria-hidden="true">
          {steps.map((_, i) => (
            <span
              key={i}
              className={`h-0.5 flex-1 rounded-full ${i <= safeIndex ? "bg-rose-100" : "bg-white/25"}`}
            />
          ))}
        </div>
      )}
      <p className="text-[0.97rem] leading-snug font-medium">{cue}</p>
      {voiceUnavailable && (
        <p className="mt-1 text-xs text-rose-100/85" role="status">
          Cloud voice temporarily unavailable
        </p>
      )}
      <div className="mt-2.5 flex items-center gap-1.5 text-sm font-semibold">
        <button
          type="button"
          onClick={replay}
          className="flex min-h-10 items-center gap-1.5 rounded-xl bg-white/12 px-3 hover:bg-white/20"
        >
          <RotateCcw size={15} /> Repeat
        </button>
        {!location && (
          <div className="ml-auto flex items-center gap-1.5">
            <button
              type="button"
              disabled={safeIndex === 0}
              aria-label="Previous step"
              onClick={() => setIndex(safeIndex - 1)}
              className="grid size-10 place-items-center rounded-xl bg-white/12 hover:bg-white/20 disabled:opacity-40"
            >
              <ChevronLeft size={19} />
            </button>
            <button
              type="button"
              onClick={() => (last ? toggle() : setIndex(safeIndex + 1))}
              className="flex min-h-10 items-center gap-1 rounded-xl bg-white px-3.5 text-brand transition-transform active:scale-[0.97]"
            >
              {last ? "Done" : <>Next <ArrowRight size={15} /></>}
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
