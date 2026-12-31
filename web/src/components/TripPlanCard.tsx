"use client";

import { ArrowRight, Clock, Footprints, Pencil, Sparkles, TrendingUp } from "lucide-react";
import { formatMeters, formatWalkMinutes } from "@/lib/geo";
import { FOCUS_RING, PRIMARY_BTN, mutedText, outlineBtn, subtleBorder } from "@/lib/ui";
import type { MultiStopRouteResult, ResolvedTripPlan, ResolvedTripStop } from "@/types/aiTrip";

export interface TripPlanCardProps {
  resolved: ResolvedTripPlan;
  isNight: boolean;
  onStartRoute: (route: MultiStopRouteResult) => void;
  onEditStops?: (route: MultiStopRouteResult) => void;
  onSelectStop?: (stop: ResolvedTripStop) => void;
}

const SOURCE_LABELS: Record<ResolvedTripPlan["source"], string> = {
  "openrouter-free": "OpenRouter Free",
  "gemini-free": "Gemini Free",
  "groq-free": "Groq Free",
  "cerebras-free": "Cerebras Free",
  cache: "Cached",
  "local-parser": "Offline",
  guard: "Campus Guide",
};

const LEG_COLORS = ["#941342", "#0EA5E9", "#D97706", "#059669"];

export default function TripPlanCard({
  resolved,
  isNight,
  onStartRoute,
  onEditStops,
  onSelectStop,
}: TripPlanCardProps) {
  const route = resolved.route;
  if (!route) {
    return null;
  }

  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);
  const stopCount = Math.max(1, route.stops.length - 1);

  return (
    <div
      className={`rounded-2xl border p-3.5 ${
        isNight ? "border-brand-soft/35 bg-slate-900/75 text-slate-100" : "border-brand/25 bg-[#fcf4f7] text-slate-900"
      }`}
    >
      {/* Top Summary */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className={`text-[11px] font-bold uppercase tracking-wider ${isNight ? "text-brand-soft" : "text-brand"}`}>
            {stopCount}-stop trip
          </div>
          <div className={`mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-xs font-medium ${muted}`}>
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              {formatWalkMinutes(route.totalSeconds)}
            </span>
            <span>{formatMeters(route.totalDistanceM)}</span>
            {route.totalElevationGainM > 2 && (
              <span className="inline-flex items-center gap-1">
                <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
                +{route.totalElevationGainM} m
              </span>
            )}
          </div>
        </div>
        <span
          className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${border} ${
            isNight ? "bg-slate-800 text-slate-300" : "bg-white/90 text-slate-600"
          }`}
        >
          {SOURCE_LABELS[resolved.source]}
        </span>
      </div>

      {/* Vertical Timeline */}
      <ol className="mt-3 space-y-2">
        {route.stops.map((stop, idx) => {
          const isFirst = idx === 0;
          const isLast = idx === route.stops.length - 1;
          const nextLeg = route.legs[idx];
          const dotColor = isFirst
            ? "#059669"
            : isLast
              ? "#941342"
              : LEG_COLORS[(idx - 1) % LEG_COLORS.length];

          return (
            <li key={`${stop.id}-${idx}`} className="relative flex gap-2.5">
              <div className="flex flex-col items-center">
                <span
                  className="grid h-6 w-6 shrink-0 place-items-center rounded-full text-[11px] font-bold text-white"
                  style={{ backgroundColor: dotColor }}
                  aria-hidden="true"
                >
                  {isFirst ? "S" : stop.order - 1}
                </span>
                {!isLast && (
                  <span
                    className={`mt-1 w-0.5 flex-1 rounded-full ${isNight ? "bg-white/15" : "bg-slate-900/12"}`}
                    aria-hidden="true"
                  />
                )}
              </div>

              <div className={`min-w-0 flex-1 ${!isLast ? "pb-2" : ""}`}>
                <div className="flex flex-wrap items-center gap-1.5">
                  {onSelectStop ? (
                    <button
                      type="button"
                      onClick={() => onSelectStop(stop)}
                      className={`truncate text-left text-sm font-semibold underline-offset-2 hover:underline ${FOCUS_RING}`}
                    >
                      {stop.name}
                    </button>
                  ) : (
                    <span className="truncate text-sm font-semibold">{stop.name}</span>
                  )}
                  {stop.autoPicked && (
                    <span
                      className={`inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                        isNight ? "bg-brand-soft/20 text-brand-soft" : "bg-brand/10 text-brand"
                      }`}
                    >
                      <Sparkles className="h-2.5 w-2.5" aria-hidden="true" />
                      Auto-picked
                    </span>
                  )}
                </div>
                {(stop.subtitle || stop.reason) && (
                  <p className={`mt-0.5 text-xs leading-snug ${muted}`}>
                    {[stop.subtitle, stop.reason].filter(Boolean).join(" · ")}
                  </p>
                )}
                {nextLeg && (
                  <div className={`mt-1.5 inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${border} ${
                    isNight ? "bg-slate-800/70 text-slate-300" : "bg-white/80 text-slate-600"
                  }`}>
                    <Footprints className="h-3 w-3 text-brand" aria-hidden="true" />
                    {formatWalkMinutes(nextLeg.route.estimatedSeconds)} · {formatMeters(nextLeg.route.distanceM)}
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      {/* Actions */}
      <div className="mt-3.5 flex items-center gap-2">
        {onEditStops && (
          <button
            type="button"
            onClick={() => onEditStops(route)}
            className={`inline-flex h-10 items-center justify-center gap-1.5 rounded-xl border px-3 text-xs font-semibold ${outlineBtn(isNight)} ${FOCUS_RING}`}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit stops
          </button>
        )}
        <button
          type="button"
          onClick={() => onStartRoute(route)}
          className={`inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-xl px-4 text-xs font-semibold ${PRIMARY_BTN}`}
        >
          Start {stopCount}-stop route
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
