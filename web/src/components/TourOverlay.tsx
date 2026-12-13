"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Compass, Pause, Play, Trophy, Users, UtensilsCrossed, X } from "lucide-react";
import type { Tour, TourIcon } from "@/data/tourStops";
import { FOCUS_RING, PANEL_CAP, PANEL_SHADOW, PRIMARY_BTN, mutedText, outlineBtn, panelCls, subtleBorder } from "@/lib/ui";

interface TourOverlayProps {
  tour: Tour;
  currentIndex: number;
  isNight: boolean;
  reducedMotion: boolean;
  leaving?: boolean;
  onSelectIndex: (index: number) => void;
  onExit: () => void;
}

const TOUR_ICONS: Record<TourIcon, typeof Compass> = {
  compass: Compass,
  users: Users,
  trophy: Trophy,
  utensils: UtensilsCrossed,
};

/** Seconds per stop while autoplaying: long enough to read the caption (~200 wpm) after the camera settles. */
function dwellSeconds(text: string): number {
  const words = text.trim().split(/\s+/).length;
  return Math.min(22, Math.max(9, 3 + words / 3.3));
}

export default function TourOverlay({
  tour,
  currentIndex,
  isNight,
  reducedMotion,
  leaving,
  onSelectIndex,
  onExit,
}: TourOverlayProps) {
  const stops = tour.stops;
  const stop = stops[currentIndex];
  const isFirst = currentIndex === 0;
  const isLast = currentIndex === stops.length - 1;
  const [autoplay, setAutoplay] = useState(false);
  const [progress, setProgress] = useState(0);
  const muted = mutedText(isNight);
  const startRef = useRef(0);
  const TourIconCmp = TOUR_ICONS[tour.icon] ?? Compass;

  // Autoplay: advance after the dwell time; stop at the end of the tour.
  useEffect(() => {
    if (!autoplay || !stop) {
      return;
    }
    const total = dwellSeconds(stop.narration) * 1000;
    startRef.current = performance.now();
    let raf = 0;
    const tick = () => {
      const t = Math.min(1, (performance.now() - startRef.current) / total);
      setProgress(t);
      if (t >= 1) {
        if (isLast) {
          setAutoplay(false);
        } else {
          onSelectIndex(currentIndex + 1);
        }
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [autoplay, stop, currentIndex, isLast, onSelectIndex]);

  // Any manual canvas interaction pauses autoplay so the user can look around.
  useEffect(() => {
    if (!autoplay) {
      return;
    }
    const pause = (e: Event) => {
      if (e.target instanceof HTMLCanvasElement) {
        setAutoplay(false);
      }
    };
    window.addEventListener("pointerdown", pause);
    window.addEventListener("wheel", pause, { passive: true });
    return () => {
      window.removeEventListener("pointerdown", pause);
      window.removeEventListener("wheel", pause);
    };
  }, [autoplay]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target?.isContentEditable) {
        return;
      }
      if (e.key === "ArrowRight" && !isLast) {
        e.preventDefault();
        onSelectIndex(currentIndex + 1);
      } else if (e.key === "ArrowLeft" && !isFirst) {
        e.preventDefault();
        onSelectIndex(currentIndex - 1);
      } else if (e.key === " " && !(target instanceof HTMLButtonElement)) {
        e.preventDefault();
        setAutoplay((v) => !v);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [currentIndex, isFirst, isLast, onSelectIndex]);

  if (!stop) {
    return null;
  }

  const go = (idx: number) => {
    setProgress(0);
    onSelectIndex(idx);
  };

  return (
    <aside
      aria-label={tour.title}
      aria-roledescription="guided tour"
      className={`${leaving ? "animate-panel-out" : "animate-panel-in"} fixed bottom-3 left-3 right-3 z-30 rounded-2xl border p-4 pb-[max(1rem,env(safe-area-inset-bottom))] md:bottom-4 md:left-1/2 md:right-auto md:w-[480px] md:-translate-x-1/2 ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className={`flex items-center gap-1.5 text-sm font-semibold ${isNight ? "text-brand-soft" : "text-brand"}`}>
            <TourIconCmp className="h-3.5 w-3.5" aria-hidden="true" />
            <span className="truncate">{tour.title}</span>
          </p>
          <p className={`mt-0.5 text-xs ${muted}`} aria-live="polite">
            Stop {currentIndex + 1} of {stops.length}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            aria-pressed={autoplay}
            aria-label={autoplay ? "Pause autoplay" : "Autoplay tour"}
            onClick={() => {
              setProgress(0);
              setAutoplay((v) => !v);
            }}
            className={`inline-flex h-11 items-center gap-1.5 rounded-xl border px-3 text-[0.8125rem] font-medium sm:h-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
          >
            {autoplay ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            <span className="hidden sm:inline">{autoplay ? "Pause" : "Autoplay"}</span>
          </button>
          <button
            type="button"
            aria-label="Exit tour"
            onClick={onExit}
            className={`flex h-11 w-11 items-center justify-center rounded-xl border sm:h-10 sm:w-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Progress dots */}
      <div className="mt-3 flex items-center gap-1" role="tablist" aria-label="Tour stops">
        {stops.map((s, idx) => {
          const active = idx === currentIndex;
          const done = idx < currentIndex;
          return (
            <button
              key={s.id}
              type="button"
              role="tab"
              aria-selected={active}
              aria-label={`Stop ${idx + 1}: ${s.title}`}
              onClick={() => go(idx)}
              className={`group flex h-6 flex-1 items-center ${FOCUS_RING} rounded-full`}
            >
              <span
                className={`relative block h-1.5 w-full overflow-hidden rounded-full ${
                  done ? (isNight ? "bg-brand-soft/80" : "bg-brand/80") : isNight ? "bg-slate-700" : "bg-slate-900/12"
                }`}
              >
                {active && (
                  <span
                    className={`absolute inset-y-0 left-0 rounded-full ${isNight ? "bg-brand-soft" : "bg-brand"}`}
                    style={{ width: autoplay && !reducedMotion ? `${Math.max(8, progress * 100)}%` : "100%" }}
                  />
                )}
              </span>
            </button>
          );
        })}
      </div>

      <h2 className="mt-2.5 text-lg font-semibold leading-snug">{stop.title}</h2>
      <p className={`text-sm font-medium ${isNight ? "text-brand-soft/90" : "text-brand"}`}>{stop.subtitle}</p>
      <p className={`mt-2 text-sm leading-relaxed ${isNight ? "text-slate-200" : "text-slate-700"}`}>{stop.narration}</p>

      <div className={`mt-3.5 flex items-center justify-between gap-2 border-t pt-3 ${subtleBorder(isNight)}`}>
        <button
          type="button"
          disabled={isFirst}
          onClick={() => go(currentIndex - 1)}
          className={`inline-flex h-11 items-center gap-1 rounded-xl border px-3 text-[0.8125rem] font-medium transition-all duration-150 active:scale-[0.97] disabled:pointer-events-none disabled:opacity-40 sm:h-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
        >
          <ChevronLeft className="h-4 w-4" />
          Previous
        </button>
        <button
          type="button"
          onClick={() => (isLast ? onExit() : go(currentIndex + 1))}
          className={`inline-flex h-11 items-center gap-1 rounded-xl px-4 text-[0.8125rem] font-semibold transition-all duration-150 active:scale-[0.97] sm:h-10 ${PRIMARY_BTN}`}
        >
          {isLast ? "Finish tour" : "Next stop"}
          {!isLast && <ChevronRight className="h-4 w-4" />}
        </button>
      </div>
    </aside>
  );
}
