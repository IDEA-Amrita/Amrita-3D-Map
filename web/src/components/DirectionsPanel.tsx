"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpDown,
  ArrowUpLeft,
  ArrowUpRight,
  CircleDot,
  Clock,
  CornerUpLeft,
  CornerUpRight,
  Flag,
  LocateFixed,
  Maximize2,
  Route,
  Share2,
  TrendingUp,
  X,
} from "lucide-react";
import type { DirectionStep, StepKind } from "@/lib/directions";
import { formatMeters, formatWalkMinutes } from "@/lib/geo";
import { searchBuildings } from "@/lib/search";
import { FOCUS_RING, PANEL_CAP, PANEL_SHADOW, PRIMARY_BTN, mutedText, outlineBtn, panelCls, subtleBorder } from "@/lib/ui";
import { MY_LOCATION_TOKEN } from "@/lib/urlState";
import { CATEGORY_META, type BuildingMeta, type RouteResult } from "@/types/campus";

import VoiceGuide from "./VoiceGuide";
import type { UserLocation3D } from "./UserLocationMarker";

interface DirectionsPanelProps {
  voiceEnabled: boolean;
  toggleVoice: () => void;
  location: UserLocation3D | null;
  locating: boolean;
  buildings: BuildingMeta[];
  fromBuilding: BuildingMeta | null;
  toBuilding: BuildingMeta | null;
  route: RouteResult | null;
  steps: DirectionStep[];
  isNight: boolean;
  leaving?: boolean;
  geolocationSupported: boolean;
  onSelectFrom: (building: BuildingMeta | null) => void;
  onSelectTo: (building: BuildingMeta | null) => void;
  onUseMyLocation: () => void;
  onSwap: () => void;
  onFrameRoute: () => void;
  onShareRoute: () => void;
  onClearRoute: () => void;
  onClose: () => void;
}

type ActiveField = "from" | "to" | null;

const STEP_ICONS: Record<StepKind, typeof ArrowUp> = {
  start: CircleDot,
  straight: ArrowUp,
  "slight-left": ArrowUpLeft,
  "slight-right": ArrowUpRight,
  left: CornerUpLeft,
  right: CornerUpRight,
  "sharp-left": CornerUpLeft,
  "sharp-right": CornerUpRight,
  arrive: Flag,
};

export default function DirectionsPanel({
  buildings,
  fromBuilding,
  toBuilding,
  route,
  steps,
  isNight,
  leaving,
  geolocationSupported,
  onSelectFrom,
  onSelectTo,
  onUseMyLocation,
  onSwap,
  onFrameRoute,
  onShareRoute,
  onClearRoute,
  voiceEnabled, toggleVoice, location, locating,
  onClose,
}: DirectionsPanelProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [activeField, setActiveField] = useState<ActiveField>(null);
  const [fieldQuery, setFieldQuery] = useState("");
  const [highlightedIdx, setHighlightedIdx] = useState(0);
  // Phones start with the step list folded so the route on the map stays visible.
  const [stepsOpen, setStepsOpen] = useState(
    () => typeof window === "undefined" || !window.matchMedia("(max-width: 767px)").matches,
  );
  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);

  const showMyLocation = activeField === "from" && geolocationSupported && !fieldQuery.trim();

  const results = useMemo(() => {
    if (!activeField) {
      return [];
    }
    return searchBuildings(buildings, fieldQuery, "all", 10);
  }, [buildings, activeField, fieldQuery]);

  const optionCount = results.length + (showMyLocation ? 1 : 0);

  useEffect(() => {
    const onPointerDown = (e: PointerEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setActiveField(null);
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, []);

  const activeIdx = optionCount === 0 ? -1 : Math.min(highlightedIdx, optionCount - 1);

  const commitPick = (building: BuildingMeta) => {
    if (activeField === "from") {
      onSelectFrom(building);
    } else if (activeField === "to") {
      onSelectTo(building);
    }
    setActiveField(null);
    setFieldQuery("");
  };

  const commitIndex = (idx: number) => {
    if (showMyLocation && idx === 0) {
      onUseMyLocation();
      setActiveField(null);
      setFieldQuery("");
      return;
    }
    const b = results[idx - (showMyLocation ? 1 : 0)];
    if (b) {
      commitPick(b);
    }
  };

  const handleFieldKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" && optionCount > 0) {
      e.preventDefault();
      setHighlightedIdx((prev) => (prev + 1) % optionCount);
    } else if (e.key === "ArrowUp" && optionCount > 0) {
      e.preventDefault();
      setHighlightedIdx((prev) => (prev <= 0 ? optionCount - 1 : prev - 1));
    } else if (e.key === "Enter" && activeIdx >= 0) {
      e.preventDefault();
      commitIndex(activeIdx);
    } else if (e.key === "Escape") {
      setActiveField(null);
      setFieldQuery("");
    }
  };

  const iconBtn = `flex h-11 w-11 items-center justify-center rounded-xl border sm:h-10 sm:w-10 ${outlineBtn(isNight)} ${FOCUS_RING}`;
  const fieldShell = `relative flex items-center rounded-xl border ${isNight ? "border-slate-300/15 bg-slate-800/75" : "border-slate-900/12 bg-white/85"}`;
  const inputCls = `h-12 w-full bg-transparent px-2.5 text-base focus:outline-none sm:h-11 sm:text-[0.9375rem] ${
    isNight ? "text-slate-100 placeholder:text-slate-400" : "text-slate-900 placeholder:text-slate-500"
  }`;

  const renderField = (field: "from" | "to") => {
    const building = field === "from" ? fromBuilding : toBuilding;
    const isMe = building?.id === MY_LOCATION_TOKEN;
    return (
      <div
        className={`${fieldShell} ${
          field === "from"
            ? "focus-within:border-[#A3133F]/60 focus-within:ring-2 focus-within:ring-[#A3133F]/20"
            : "focus-within:border-[#D97706]/60 focus-within:ring-2 focus-within:ring-[#D97706]/20"
        }`}
      >
        {isMe ? (
          <LocateFixed className="ml-3 h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
        ) : (
          <span className={`ml-3.5 h-3 w-3 shrink-0 rounded-full ${field === "from" ? "bg-[#A3133F]" : "bg-[#D97706]"}`} aria-hidden="true" />
        )}
        <input
          type="text"
          role="combobox"
          aria-expanded={activeField === field}
          aria-controls="directions-picker"
          aria-label={field === "from" ? "Starting point" : "Destination"}
          value={activeField === field ? fieldQuery : (building?.name ?? "")}
          placeholder={field === "from" ? "Choose a starting point…" : "Choose a destination…"}
          autoComplete="off"
          onFocus={() => {
            setActiveField(field);
            setFieldQuery("");
            setHighlightedIdx(0);
          }}
          onChange={(e) => {
            setFieldQuery(e.target.value);
            setHighlightedIdx(0);
          }}
          onKeyDown={handleFieldKeyDown}
          className={inputCls}
        />
        {building && (
          <button
            type="button"
            aria-label={field === "from" ? "Clear starting point" : "Clear destination"}
            onClick={() => {
              (field === "from" ? onSelectFrom : onSelectTo)(null);
              setFieldQuery("");
            }}
            className={`mr-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${FOCUS_RING} ${
              isNight ? "text-slate-300 hover:bg-slate-700" : "text-slate-600 hover:bg-slate-900/8"
            }`}
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
    );
  };

  return (
    <div
      ref={containerRef}
      className={`${leaving ? "animate-panel-out" : "animate-panel-in"} fixed top-[calc(env(safe-area-inset-top)+0.75rem)] left-3 right-3 z-30 flex flex-col gap-2 md:right-auto md:w-[400px]`}
    >
      <section
        aria-label="Walking directions"
        className={`flex max-h-[calc(100dvh-1.5rem-env(safe-area-inset-top))] flex-col overflow-y-auto overscroll-contain rounded-2xl border p-3.5 ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`}
      >
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold tracking-tight">Walking directions</h2>
          <div className="flex items-center gap-1.5">
            <button type="button" aria-label="Swap start and destination" onClick={onSwap} className={iconBtn}>
              <ArrowUpDown className="h-4 w-4" />
            </button>
            <button type="button" aria-label="Close directions" onClick={onClose} className={iconBtn}>
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="mt-2.5 flex flex-col gap-2">
          {renderField("from")}
          {renderField("to")}
        </div>

        {locating && <p role="status" className="mt-2 text-sm">Finding your campus location…</p>}
        {route && steps.length > 0 && !leaving && (
          <VoiceGuide key={JSON.stringify([route.fromId, route.toId])} enabled={voiceEnabled}
            toggle={toggleVoice} steps={steps} route={route} location={location} />
        )}
        {route ? (
          <div className={`mt-3 flex min-h-0 max-[690px]:shrink-0 flex-col border-t pt-3 ${border}`}>
            <div className="grid grid-cols-3 gap-2" aria-live="polite">
              {[
                { Icon: Clock, label: "Walk", value: formatWalkMinutes(route.estimatedSeconds), tint: "text-[#14B8A6]" },
                { Icon: Route, label: "Distance", value: formatMeters(route.distanceM), tint: "" },
                { Icon: TrendingUp, label: "Climb", value: `+${Math.round(route.elevationGainM)} m`, tint: "text-[#F59E0B]" },
              ].map(({ Icon, label, value, tint }) => (
                <div key={label} className={`rounded-xl border px-2.5 py-2 ${border} ${isNight ? "bg-slate-800/60" : "bg-white/70"}`}>
                  <div className={`flex items-center gap-1 text-xs font-medium ${muted}`}>
                    <Icon className={`h-3.5 w-3.5 ${tint}`} aria-hidden="true" />
                    {label}
                  </div>
                  <div className="mt-0.5 text-base font-semibold tabular-nums">{value}</div>
                </div>
              ))}
            </div>

            {steps.length > 0 && (
              <div className="mt-3 flex min-h-0 flex-col">
                <button
                  type="button"
                  aria-expanded={stepsOpen}
                  aria-controls="direction-steps"
                  onClick={() => setStepsOpen((v) => !v)}
                  className={`flex min-h-10 items-center justify-between rounded-lg px-1 text-sm font-semibold ${muted} ${FOCUS_RING}`}
                >
                  <span>Step by step ({steps.length})</span>
                  <span aria-hidden="true">{stepsOpen ? "Hide" : "Show"}</span>
                </button>
                {stepsOpen && (
                  <ol id="direction-steps" className="mt-1 max-h-[34dvh] space-y-0.5 overflow-y-auto overscroll-contain pr-1 sm:max-h-[40dvh]">
                    {steps.map((s, i) => {
                      const Icon = STEP_ICONS[s.kind];
                      return (
                        <li key={`${i}-${s.kind}`} className="flex items-start gap-2.5 rounded-lg px-1 py-1.5 text-sm leading-snug">
                          <span
                            className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                              s.kind === "arrive"
                                ? "bg-[#D97706] text-white"
                                : s.kind === "start"
                                  ? "bg-[#A3133F] text-white"
                                  : isNight
                                    ? "bg-slate-800 text-brand-soft"
                                    : "bg-brand/10 text-brand"
                            }`}
                            aria-hidden="true"
                          >
                            <Icon className="h-3.5 w-3.5" />
                          </span>
                          <span className="pt-1">{s.text}</span>
                        </li>
                      );
                    })}
                  </ol>
                )}
              </div>
            )}

            <div className="mt-3 flex items-center gap-1.5">
              <button
                type="button"
                onClick={onClearRoute}
                className={`h-11 rounded-xl border px-3 text-[0.8125rem] font-medium sm:h-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
              >
                Clear
              </button>
              <button
                type="button"
                onClick={onShareRoute}
                className={`inline-flex h-11 items-center gap-1.5 rounded-xl border px-3 text-[0.8125rem] font-medium sm:h-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
              >
                <Share2 className="h-4 w-4" />
                Share
              </button>
              <button
                type="button"
                onClick={onFrameRoute}
                className={`ml-auto inline-flex h-11 items-center gap-1.5 rounded-xl px-3.5 text-[0.8125rem] font-semibold sm:h-10 ${PRIMARY_BTN}`}
              >
                <Maximize2 className="h-4 w-4" />
                Show whole route
              </button>
            </div>
          </div>
        ) : (
          <p className={`mt-2.5 text-sm ${muted}`}>
            {fromBuilding && toBuilding && fromBuilding.id === toBuilding.id
              ? "Choose two different places to get a route."
              : "Pick a start and destination above, or tap buildings on the 3D map."}
          </p>
        )}
      </section>

      {activeField && (
        <div
          id="directions-picker"
          role="listbox"
          aria-label={activeField === "from" ? "Starting point options" : "Destination options"}
          className={`animate-panel-in max-h-[min(320px,46dvh)] overflow-y-auto overscroll-contain rounded-2xl border p-1.5 ${PANEL_SHADOW} ${panelCls(isNight)}`}
        >
          {showMyLocation && (
            <button
              type="button"
              role="option"
              aria-selected={activeIdx === 0}
              onMouseEnter={() => setHighlightedIdx(0)}
              onClick={() => commitIndex(0)}
              className={`flex min-h-12 w-full items-center gap-2.5 rounded-xl px-2.5 text-left sm:min-h-11 ${
                activeIdx === 0 ? (isNight ? "bg-brand-soft/15" : "bg-brand/10") : isNight ? "hover:bg-slate-800" : "hover:bg-slate-900/5"
              }`}
            >
              <LocateFixed className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
              <span className="text-[0.9375rem] font-medium">Your location</span>
            </button>
          )}
          {results.length === 0 && !showMyLocation ? (
            <div className={`px-3 py-4 text-center text-sm ${muted}`}>No matching places found.</div>
          ) : (
            results.map((b, i) => {
              const idx = i + (showMyLocation ? 1 : 0);
              const cat = CATEGORY_META[b.category];
              const isHighlighted = idx === activeIdx;
              return (
                <button
                  key={b.id}
                  type="button"
                  role="option"
                  aria-selected={isHighlighted}
                  onMouseEnter={() => setHighlightedIdx(idx)}
                  onClick={() => commitPick(b)}
                  className={`hover-glow-soft flex min-h-12 w-full items-center justify-between gap-2.5 rounded-xl px-2.5 py-2 text-left sm:min-h-11 ${
                    isHighlighted
                      ? isNight
                        ? "bg-brand-soft/15 text-white"
                        : "bg-brand/10 text-slate-950"
                      : isNight
                        ? "text-slate-100"
                        : "text-slate-900"
                  }`}
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <span className="h-3 w-3 shrink-0 rounded-full ring-1 ring-black/10" style={{ backgroundColor: cat.dotColor }} aria-hidden="true" />
                    <span className="truncate text-[0.9375rem] font-medium">{b.name}</span>
                  </span>
                  <span className={`shrink-0 text-xs ${muted}`}>{cat.label}</span>
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
