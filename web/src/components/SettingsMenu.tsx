"use client";

import { useId } from "react";
import { ArrowUpRight, HelpCircle, Info, MessageSquarePlus, Moon, Sun, Sunrise, Sunset, Type, Users } from "lucide-react";
import type { QualityPreference, QualityTier } from "@/lib/deviceProfile";
import { TIME_PRESETS, formatIstMinutes, type SolarLightingState, type TimePreset } from "@/lib/solar";
import { FOCUS_RING, mutedText, subtleBorder } from "@/lib/ui";
import FeedbackLink from "./FeedbackLink";

export type TextScale = "normal" | "large";

interface SettingsMenuProps {
  isNight: boolean;
  preset: TimePreset;
  minutesIst: number;
  lighting: SolarLightingState;
  fogEnabled: boolean;
  shadowsEnabled: boolean;
  qualityPreference: QualityPreference;
  activeQualityTier: QualityTier;
  performanceMode: boolean;
  onTogglePerformance: (enabled: boolean) => void;
  textScale: TextScale;
  onSelectPreset: (preset: Exclude<TimePreset, "custom">) => void;
  onChangeMinutes: (minutes: number) => void;
  onToggleFog: (enabled: boolean) => void;
  onToggleShadows: (enabled: boolean) => void;
  onQualityPreference: (pref: QualityPreference) => void;
  onTextScale: (scale: TextScale) => void;
  onShowHelp: () => void;
  onShowAbout: () => void;
}

const QUALITY_OPTIONS: Array<{ id: QualityPreference; label: string }> = [
  { id: "auto", label: "Auto" },
  { id: "low", label: "Low" },
  { id: "medium", label: "Med" },
  { id: "high", label: "High" },
];

const TIER_LABEL: Record<QualityTier, string> = {
  low: "Low",
  medium: "Balanced",
  high: "High",
};

function Switch({
  label,
  checked,
  disabled = false,
  description,
  isNight,
  onChange,
}: {
  label: string;
  checked: boolean;
  disabled?: boolean;
  description?: string;
  isNight: boolean;
  onChange: (v: boolean) => void;
}) {
  const noteId = useId();
  return (
    <button
      type="button"
      role="switch"
      aria-label={label}
      aria-checked={checked}
      aria-describedby={description ? noteId : undefined}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`hover-glow-soft flex min-h-11 w-full items-center justify-between gap-3 rounded-xl px-2 text-left text-sm font-medium disabled:opacity-50 ${FOCUS_RING}`}
    >
      <span>
        {label}
        {description && (
          <span id={noteId} className={`mt-0.5 block text-xs font-normal ${mutedText(isNight)}`}>
            {description}
          </span>
        )}
      </span>
      <span
        className={`relative inline-flex h-6 w-10 shrink-0 items-center rounded-full transition-colors duration-300 ${
          checked ? "bg-brand" : isNight ? "bg-slate-600" : "bg-slate-300"
        }`}
        aria-hidden="true"
      >
        <span
          className={`absolute h-5 w-5 rounded-full bg-white shadow-[0_2px_5px_rgba(30,0,10,0.35)] transition-transform duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] motion-reduce:transition-none ${
            checked ? "translate-x-[18px]" : "translate-x-0.5"
          }`}
        />
      </span>
    </button>
  );
}

export default function SettingsMenu({
  isNight,
  preset,
  minutesIst,
  lighting,
  fogEnabled,
  shadowsEnabled,
  qualityPreference,
  activeQualityTier,
  performanceMode,
  onTogglePerformance,
  textScale,
  onSelectPreset,
  onChangeMinutes,
  onToggleFog,
  onToggleShadows,
  onQualityPreference,
  onTextScale,
  onShowHelp,
  onShowAbout,
}: SettingsMenuProps) {
  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);
  const SolarIcon = lighting.isNight
    ? Moon
    : lighting.altitudeDeg < 15
      ? minutesIst < 720
        ? Sunrise
        : Sunset
      : Sun;
  const heading = `mb-1.5 text-sm font-semibold ${muted}`;

  return (
    <div className="space-y-4">
      <section aria-label="Graphics quality">
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <h3 className={`text-sm font-semibold ${muted}`}>Graphics</h3>
          {qualityPreference === "auto" && (
            <span className={`text-xs ${muted}`}>Auto: {TIER_LABEL[activeQualityTier]}</span>
          )}
        </div>
        <div className={`grid grid-cols-4 gap-1 rounded-xl border p-1 ${border}`} role="radiogroup" aria-label="Graphics quality">
          {QUALITY_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              role="radio"
              disabled={performanceMode}
              aria-checked={qualityPreference === opt.id}
              onClick={() => onQualityPreference(opt.id)}
              className={`min-h-10 rounded-lg text-[0.8125rem] font-medium disabled:opacity-60 ${FOCUS_RING} ${
                qualityPreference === opt.id ? "brand-fill text-white" : "hover-glow"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
        <Switch
          label="Performance mode"
          description="Use Low graphics and pause animations and shadows. Turn off to restore your settings."
          checked={performanceMode}
          isNight={isNight}
          onChange={onTogglePerformance}
        />
      </section>

      <section aria-label="Time of day" className={`border-t pt-3 ${border}`}>
        <h3 className={heading}>Time of day</h3>
        <div className="flex flex-wrap gap-1.5">
          {TIME_PRESETS.map((item) => {
            const active = preset === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => onSelectPreset(item.id)}
                className={`min-h-10 rounded-xl border px-3 text-[0.8125rem] font-medium ${FOCUS_RING} ${
                  active
                    ? "brand-fill border-transparent text-white"
                    : `hover-glow ${border}`
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
        <label className="mt-2.5 flex items-center gap-3 text-sm">
          <span className="flex w-20 shrink-0 items-center gap-1.5 tabular-nums tabular-nums">
            <SolarIcon className={`h-4 w-4 ${lighting.isNight ? "text-amber-300" : "text-amber-500"}`} aria-hidden="true" />
            {formatIstMinutes(minutesIst)}
          </span>
          <input
            type="range"
            min={0}
            max={1435}
            step={5}
            value={minutesIst}
            aria-label="Time of day (IST)"
            onChange={(e) => onChangeMinutes(Number(e.target.value))}
            className="h-2 w-full cursor-pointer accent-brand"
          />
        </label>
      </section>

      <section aria-label="Atmosphere" className={`border-t pt-3 ${border}`}>
        <h3 className={heading}>Atmosphere</h3>
        <Switch label="Fog" checked={fogEnabled} isNight={isNight} onChange={onToggleFog} />
        <Switch label="Shadows" disabled={performanceMode} checked={shadowsEnabled} isNight={isNight} onChange={onToggleShadows} />
      </section>

      <section aria-label="Text size" className={`border-t pt-3 ${border}`}>
        <h3 className={heading}>
          <Type className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden="true" />
          Text size
        </h3>
        <div className={`grid grid-cols-2 gap-1 rounded-xl border p-1 ${border}`} role="radiogroup" aria-label="Text size">
          {(["normal", "large"] as TextScale[]).map((s) => (
            <button
              key={s}
              type="button"
              role="radio"
              aria-checked={textScale === s}
              onClick={() => onTextScale(s)}
              className={`min-h-10 rounded-lg font-medium ${FOCUS_RING} ${s === "large" ? "text-base" : "text-sm"} ${
                textScale === s ? "brand-fill text-white" : "hover-glow"
              }`}
            >
              {s === "normal" ? "Normal" : "Large"}
            </button>
          ))}
        </div>
      </section>

      <section aria-label="Help" className={`space-y-1.5 border-t pt-3 ${border}`}>
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={onShowHelp}
            className={`flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium ${border} ${FOCUS_RING} hover-glow`}
          >
            <HelpCircle className="h-4 w-4" aria-hidden="true" />
            How to move
          </button>
          <button
            type="button"
            onClick={onShowAbout}
            className={`flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium ${border} ${FOCUS_RING} hover-glow`}
          >
            <Info className="h-4 w-4" aria-hidden="true" />
            About
          </button>
        </div>
        <a
          href="/makers"
          target="_blank"
          rel="noopener noreferrer"
          className={`flex min-h-11 w-full items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium ${border} ${FOCUS_RING} hover-glow`}
        >
          <Users className="h-4 w-4" aria-hidden="true" />
          Meet the Makers
          <ArrowUpRight className="h-3.5 w-3.5 opacity-70" aria-hidden="true" />
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
        <FeedbackLink
          className={`flex min-h-11 w-full items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium md:hidden ${border} ${FOCUS_RING} hover-glow`}
        >
          <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
          Send feedback
        </FeedbackLink>
      </section>
    </div>
  );
}
