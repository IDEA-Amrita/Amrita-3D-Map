"use client";

import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ArrowUpLeft,
  ArrowUpRight,
  ChevronDown,
  ChevronUp,
  CircleDot,
  Clock,
  CornerUpLeft,
  CornerUpRight,
  Flag,
  Maximize2,
  Plus,
  Route,
  Share2,
  Sparkles,
  Trash2,
  TrendingUp,
  X,
} from "lucide-react";
import type { StepKind } from "@/lib/directions";
import { formatMeters, formatWalkMinutes } from "@/lib/geo";
import { playGuide } from "@/lib/guideSpeech";
import { buildLegTransitionCue } from "@/lib/multiStopUrlState";
import { searchBuildings } from "@/lib/search";
import {
  FOCUS_RING,
  PANEL_CAP,
  PANEL_SHADOW,
  PRIMARY_BTN,
  mutedText,
  outlineBtn,
  panelCls,
  subtleBorder,
  useIsMobile,
} from "@/lib/ui";
import type { MultiStopRouteResult } from "@/types/aiTrip";
import { CATEGORY_META, type BuildingMeta } from "@/types/campus";
import type { SheetSnap } from "./BottomSheet";
import type { UserLocation3D } from "./UserLocationMarker";
import VoiceGuide from "./VoiceGuide";

const MAX_STOPS = 5;

export interface MultiStopDirectionsCardProps {
  route: MultiStopRouteResult;
  buildings: BuildingMeta[];
  activeLegIndex?: number;
  isNight: boolean;
  /** True when rendered inside BottomSheet (drops outer card border/shadow). */
  embedded?: boolean;
  sheetSnap?: SheetSnap;
  voiceEnabled?: boolean;
  location?: UserLocation3D | null;
  onToggleVoice?: () => void;
  onRequestExpand?: (snap?: SheetSnap) => void;
  onSelectLeg?: (legIndex: number) => void;
  onUpdateStops: (nextStopIds: string[]) => void;
  onFrameRoute: () => void;
  onShareRoute: () => void;
  onClearRoute: () => void;
  onClose?: () => void;
}

const LEG_COLORS = ["#941342", "#0EA5E9", "#D97706", "#059669"];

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

export default function MultiStopDirectionsCard({
  route,
  buildings,
  activeLegIndex = 0,
  isNight,
  embedded = false,
  sheetSnap,
  voiceEnabled = false,
  location = null,
  onToggleVoice,
  onRequestExpand,
  onSelectLeg,
  onUpdateStops,
  onFrameRoute,
  onShareRoute,
  onClearRoute,
  onClose,
}: MultiStopDirectionsCardProps) {
  const isMobile = useIsMobile();
  const [expandedLeg, setExpandedLeg] = useState<number | null>(activeLegIndex);
  const [addingStop, setAddingStop] = useState(false);
  const [stopQuery, setStopQuery] = useState("");
  const [highlightedIdx, setHighlightedIdx] = useState(0);

  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);
  const stopIds = route.stops.map((s) => s.id);
  const canModifyStops = route.stops.length > 2;
  const canAddStop = route.stops.length < MAX_STOPS;
  const mobilePeek = isMobile && embedded && sheetSnap === "peek";
  const safeLegIndex = Math.max(0, Math.min(activeLegIndex, route.legs.length - 1));
  const activeLeg = route.legs[safeLegIndex] ?? null;

  function switchLeg(nextIdx: number) {
    if (nextIdx < 0 || nextIdx >= route.legs.length) return;
    if (voiceEnabled && activeLeg && nextIdx === safeLegIndex + 1) {
      const nextLeg = route.legs[nextIdx] ?? null;
      playGuide(buildLegTransitionCue(activeLeg, nextLeg));
    }
    onSelectLeg?.(nextIdx);
    setExpandedLeg(nextIdx);
  }

  const pickerResults = useMemo(() => {
    if (!addingStop) {
      return [];
    }
    return searchBuildings(buildings, stopQuery, "all", 8);
  }, [addingStop, buildings, stopQuery]);

  const activeIdx = pickerResults.length === 0 ? -1 : Math.min(highlightedIdx, pickerResults.length - 1);

  function moveStop(index: number, delta: -1 | 1) {
    const target = index + delta;
    if (target < 0 || target >= stopIds.length) {
      return;
    }
    const next = [...stopIds];
    const [moved] = next.splice(index, 1);
    next.splice(target, 0, moved);
    onUpdateStops(next);
  }

  function removeStop(index: number) {
    if (!canModifyStops) {
      return;
    }
    const next = stopIds.filter((_, i) => i !== index);
    onUpdateStops(next);
  }

  function insertStop(building: BuildingMeta) {
    if (!canAddStop) {
      return;
    }
    // Insert new stop right before the final destination so the trip stays intuitive.
    const insertAt = Math.max(1, stopIds.length - 1);
    const next = [...stopIds];
    next.splice(insertAt, 0, building.id);
    onUpdateStops(next);
    setAddingStop(false);
    setStopQuery("");
    setHighlightedIdx(0);
  }

  function handlePickerKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown" && pickerResults.length > 0) {
      e.preventDefault();
      setHighlightedIdx((prev) => (prev + 1) % pickerResults.length);
    } else if (e.key === "ArrowUp" && pickerResults.length > 0) {
      e.preventDefault();
      setHighlightedIdx((prev) => (prev <= 0 ? pickerResults.length - 1 : prev - 1));
    } else if (e.key === "Enter" && activeIdx >= 0) {
      e.preventDefault();
      insertStop(pickerResults[activeIdx]);
    } else if (e.key === "Escape") {
      setAddingStop(false);
      setStopQuery("");
    }
  }

  const iconBtn = `inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border ${outlineBtn(isNight)} ${FOCUS_RING}`;
  const miniCtrl = `inline-flex h-7 w-7 items-center justify-center rounded-lg border disabled:opacity-35 ${outlineBtn(isNight)} ${FOCUS_RING}`;

  if (mobilePeek) {
    const startName = route.stops[0]?.name ?? "Start";
    const endName = route.stops[route.stops.length - 1]?.name ?? "Destination";
    return (
      <section aria-label="Multi-stop walking directions" className="flex flex-col">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 text-sm font-semibold">
              <Route className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
              <span className="truncate">
                {route.stops.length}-stop trip: {startName} → {endName}
              </span>
            </div>
            <div className={`mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-sm font-semibold tabular-nums`}>
              <span className="text-[#0f9f8f]">{formatWalkMinutes(route.totalSeconds)}</span>
              <span className={muted}>{formatMeters(route.totalDistanceM)}</span>
              {route.totalElevationGainM > 2 && (
                <span className="text-xs font-medium text-[#D97706]">+{route.totalElevationGainM} m</span>
              )}
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {onToggleVoice && activeLeg && activeLeg.steps.length > 0 && !voiceEnabled && (
              <VoiceGuide
                key={`ms-peek-btn-${activeLeg.index}`}
                compact
                enabled={false}
                toggle={onToggleVoice}
                steps={activeLeg.steps}
                route={activeLeg.route}
                location={location}
              />
            )}
            <button
              type="button"
              aria-label="Frame whole trip"
              onClick={onFrameRoute}
              className={iconBtn}
            >
              <Maximize2 className="h-4 w-4" />
            </button>
            {onClose && (
              <button
                type="button"
                aria-label="Close directions"
                onClick={onClose}
                className={iconBtn}
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
        {onToggleVoice && activeLeg && activeLeg.steps.length > 0 && voiceEnabled && (
          <VoiceGuide
            key={`ms-peek-${activeLeg.index}`}
            compact
            enabled={voiceEnabled}
            toggle={onToggleVoice}
            steps={activeLeg.steps}
            route={activeLeg.route}
            location={location}
          />
        )}
        <div className="mt-3 flex items-center gap-2">
          {canAddStop && (
            <button
              type="button"
              onClick={() => {
                setAddingStop(true);
                setStopQuery("");
                setHighlightedIdx(0);
                onRequestExpand?.("full");
              }}
              className={`inline-flex min-h-9 shrink-0 items-center justify-center gap-1 rounded-xl border border-dashed px-3 text-xs font-semibold ${border} ${FOCUS_RING} ${
                isNight ? "text-slate-100 hover:bg-white/5" : "text-slate-800 hover:bg-slate-900/5"
              }`}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add stop
            </button>
          )}
          <button
            type="button"
            onClick={() => onRequestExpand?.("half")}
            className={`flex min-h-9 flex-1 items-center justify-center rounded-xl border text-xs font-medium ${border} ${muted} ${FOCUS_RING}`}
          >
            Swipe up to edit stops &amp; steps
          </button>
        </div>
      </section>
    );
  }

  return (
    <section
      aria-label="Multi-stop walking directions"
      className={embedded ? "" : `rounded-2xl border p-3.5 ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`}
    >
      {/* Header & Totals */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-sm font-semibold">
            <Route className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
            <span>{route.stops.length}-stop trip</span>
          </div>
          <div className={`mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs font-medium ${muted}`}>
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
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            aria-label="Reverse trip order"
            title="Reverse trip order"
            onClick={() => onUpdateStops([...stopIds].reverse())}
            className={iconBtn}
          >
            <ArrowUpDown className="h-4 w-4" />
          </button>
          <button
            type="button"
            aria-label="Share trip link"
            title="Share trip link"
            onClick={onShareRoute}
            className={iconBtn}
          >
            <Share2 className="h-4 w-4" />
          </button>
          {onClose && (
            <button
              type="button"
              aria-label="Close directions"
              title="Close directions"
              onClick={onClose}
              className={iconBtn}
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {onToggleVoice && activeLeg && activeLeg.steps.length > 0 && (
        <div className="mt-2">
          <VoiceGuide
            key={`ms-leg-${activeLeg.index}`}
            enabled={voiceEnabled}
            toggle={onToggleVoice}
            steps={activeLeg.steps}
            route={activeLeg.route}
            location={location}
          />
          {route.legs.length > 1 && safeLegIndex < route.legs.length - 1 && (
            <button
              type="button"
              onClick={() => switchLeg(safeLegIndex + 1)}
              className={`mt-2 flex min-h-9 w-full min-w-0 items-center justify-center rounded-xl border px-3 text-xs font-semibold ${outlineBtn(isNight)} ${FOCUS_RING}`}
            >
              <span className="truncate">
                Next leg: {route.legs[safeLegIndex + 1].from.name} → {route.legs[safeLegIndex + 1].to.name}
              </span>
            </button>
          )}
        </div>
      )}

      {/* Ordered Stop List */}
      <ol className={`mt-3 space-y-1.5 border-t pt-3 ${border}`}>
        {route.stops.map((stop, idx) => {
          const isFirst = idx === 0;
          const isLast = idx === route.stops.length - 1;
          const markerColor = isFirst
            ? "#059669"
            : isLast
              ? "#941342"
              : LEG_COLORS[(idx - 1) % LEG_COLORS.length];

          return (
            <li
              key={`${stop.id}-${idx}`}
              className={`flex items-start gap-2.5 rounded-xl border px-2.5 py-2 ${border} ${
                isNight ? "bg-slate-800/55" : "bg-white/75"
              }`}
            >
              <span
                className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full text-[11px] font-bold text-white"
                style={{ backgroundColor: markerColor }}
                aria-hidden="true"
              >
                {isFirst ? "S" : stop.order - 1}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="truncate text-sm font-semibold">{stop.name}</span>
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
                  <p className={`mt-0.5 truncate text-xs ${muted}`}>
                    {[stop.subtitle, stop.reason].filter(Boolean).join(" · ")}
                  </p>
                )}
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <button
                  type="button"
                  aria-label={`Move ${stop.name} up`}
                  disabled={isFirst}
                  onClick={() => moveStop(idx, -1)}
                  className={miniCtrl}
                >
                  <ArrowUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  aria-label={`Move ${stop.name} down`}
                  disabled={isLast}
                  onClick={() => moveStop(idx, 1)}
                  className={miniCtrl}
                >
                  <ArrowDown className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  aria-label={`Remove ${stop.name}`}
                  disabled={!canModifyStops}
                  onClick={() => removeStop(idx)}
                  className={miniCtrl}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </li>
          );
        })}
      </ol>

      {/* Add Stop Inline Picker */}
      <div className="mt-2.5">
        {!canAddStop ? (
          <p className={`rounded-xl border border-dashed px-3 py-2 text-center text-xs ${border} ${muted}`}>
            Up to {MAX_STOPS} stops. Remove a stop to add another.
          </p>
        ) : !addingStop ? (
          <>
            <button
              type="button"
              onClick={() => {
                setAddingStop(true);
                setStopQuery("");
                setHighlightedIdx(0);
              }}
              className={`inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-xl border border-dashed text-xs font-semibold ${FOCUS_RING} ${
                isNight
                  ? "border-white/20 text-slate-200 hover:bg-white/5"
                  : "border-slate-900/20 text-slate-700 hover:bg-slate-900/5"
              }`}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add stop
            </button>
            <p className={`mt-1.5 text-center text-[11px] ${muted}`}>
              Or tap a building on the 3D map to add a stop
            </p>
          </>
        ) : (
          <div className={`rounded-xl border p-2 ${border} ${isNight ? "bg-slate-900/70" : "bg-white/90"}`}>
            <div className="flex items-center gap-1.5">
              <input
                type="search"
                autoFocus
                aria-label="Search stop to add"
                placeholder="Add a stop (e.g. Anokha Hub, Samudra)…"
                value={stopQuery}
                onChange={(e) => {
                  setStopQuery(e.target.value);
                  setHighlightedIdx(0);
                }}
                onKeyDown={handlePickerKeyDown}
                className={`h-9 min-w-0 flex-1 rounded-lg border px-2.5 text-sm outline-none ${border} ${
                  isNight ? "bg-slate-800 text-white placeholder:text-slate-400" : "bg-white text-slate-900 placeholder:text-slate-500"
                }`}
              />
              <button
                type="button"
                aria-label="Cancel add stop"
                onClick={() => {
                  setAddingStop(false);
                  setStopQuery("");
                }}
                className={iconBtn}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <ul role="listbox" aria-label="Stop options" className="mt-1.5 max-h-44 overflow-y-auto">
              {pickerResults.length === 0 ? (
                <li className={`px-2 py-2.5 text-center text-xs ${muted}`}>No matching places.</li>
              ) : (
                pickerResults.map((b, i) => {
                  const cat = CATEGORY_META[b.category];
                  const isHi = i === activeIdx;
                  return (
                    <li key={b.id}>
                      <button
                        type="button"
                        role="option"
                        aria-selected={isHi}
                        onMouseEnter={() => setHighlightedIdx(i)}
                        onClick={() => insertStop(b)}
                        className={`flex min-h-9 w-full items-center gap-2 rounded-lg px-2 py-1 text-left text-xs font-medium ${
                          isHi ? (isNight ? "bg-brand-soft/18 text-white" : "bg-brand/10 text-slate-950") : ""
                        }`}
                      >
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: cat.highlightColor }}
                          aria-hidden="true"
                        />
                        <span className="truncate flex-1">{b.name}</span>
                        <span className={`shrink-0 ${muted}`}>{cat.label}</span>
                      </button>
                    </li>
                  );
                })
              )}
            </ul>
          </div>
        )}
      </div>

      {/* Collapsible Per-Leg Steps */}
      <div className={`mt-3 space-y-1.5 border-t pt-3 ${border}`}>
        {route.legs.map((leg) => {
          const legColor = LEG_COLORS[leg.index % LEG_COLORS.length];
          const isExpanded = expandedLeg === leg.index;
          const isActive = activeLegIndex === leg.index;

          return (
            <div
              key={leg.index}
              className={`overflow-hidden rounded-xl border ${
                isActive ? "border-brand/60" : border
              } ${isNight ? "bg-slate-800/45" : "bg-white/65"}`}
            >
              <button
                type="button"
                aria-expanded={isExpanded}
                onClick={() => {
                  onSelectLeg?.(leg.index);
                  setExpandedLeg(isExpanded ? null : leg.index);
                }}
                className={`flex w-full items-center justify-between gap-2 px-2.5 py-2 text-left text-xs font-semibold ${FOCUS_RING}`}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: legColor }}
                    aria-hidden="true"
                  />
                  <span className="truncate">
                    Leg {leg.index + 1}: {leg.from.name} → {leg.to.name}
                  </span>
                </span>
                <span className={`flex shrink-0 items-center gap-1.5 ${muted}`}>
                  <span>{formatWalkMinutes(leg.route.estimatedSeconds)}</span>
                  <span>·</span>
                  <span>{formatMeters(leg.route.distanceM)}</span>
                  {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                </span>
              </button>

              {isExpanded && (
                <ol className={`space-y-1.5 border-t px-2.5 py-2 text-xs ${border}`}>
                  {leg.steps.map((step, sIdx) => {
                    const StepIcon = STEP_ICONS[step.kind] ?? ArrowUp;
                    return (
                      <li key={sIdx} className="flex items-start gap-2">
                        <StepIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
                        <span className="leading-snug">{step.text}</span>
                      </li>
                    );
                  })}
                </ol>
              )}
            </div>
          );
        })}
      </div>

      {/* Footer Actions */}
      <div className="mt-3 flex items-center gap-2">
        <button
          type="button"
          onClick={onClearRoute}
          className={`inline-flex h-10 items-center justify-center rounded-xl border px-3 text-xs font-semibold ${outlineBtn(isNight)} ${FOCUS_RING}`}
        >
          Clear
        </button>
        <button
          type="button"
          onClick={onFrameRoute}
          className={`ml-auto inline-flex h-10 items-center justify-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold ${PRIMARY_BTN}`}
        >
          <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
          Frame whole trip
        </button>
      </div>
    </section>
  );
}
