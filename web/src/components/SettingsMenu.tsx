"use client";

import { HelpCircle, Info, Moon, Sun, Sunrise, Sunset, Type } from "lucide-react";
import { TIME_PRESETS, formatIstMinutes, type SolarLightingState, type TimePreset } from "@/lib/solar";
import { FOCUS_RING, mutedText, subtleBorder } from "@/lib/ui";

export type TextScale = "normal" | "large";

interface SettingsMenuProps {
  isNight: boolean;
  preset: TimePreset;
  minutesIst: number;
  lighting: SolarLightingState;
  fogEnabled: boolean;
  shadowsEnabled: boolean;
  textScale: TextScale;
  onSelectPreset: (preset: Exclude<TimePreset, "custom">) => void;
  onChangeMinutes: (minutes: number) => void;
  onToggleFog: (enabled: boolean) => void;
  onToggleShadows: (enabled: boolean) => void;
  onTextScale: (scale: TextScale) => void;
  onShowHelp: () => void;
  onShowAbout: () => void;
}

function Switch({
  label,
  checked,
  isNight,
  onChange,
}: {
  label: string;
  checked: boolean;
  isNight: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`flex min-h-11 w-full items-center justify-between rounded-xl px-2 text-sm font-medium ${FOCUS_RING} ${
        isNight ? "hover:bg-slate-800" : "hover:bg-slate-900/5"
      }`}
    >
      <span>{label}</span>
      <span
        className={`relative inline-flex h-6 w-10 shrink-0 items-center rounded-full transition-colors ${
          checked ? "bg-[#1D5C63]" : isNight ? "bg-slate-600" : "bg-slate-300"
        }`}
        aria-hidden="true"
      >
        <span
          className={`absolute h-5 w-5 rounded-full bg-white shadow transition-transform motion-reduce:transition-none ${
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
  textScale,
  onSelectPreset,
  onChangeMinutes,
  onToggleFog,
  onToggleShadows,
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
  const heading = `mb-1.5 text-xs font-semibold uppercase tracking-wide ${muted}`;

  return (
    <div className="space-y-4">
      <section aria-label="Time of day">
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
                className={`min-h-10 rounded-xl border px-3 text-[0.8125rem] font-medium transition-all duration-150 active:scale-[0.97] ${FOCUS_RING} ${
                  active
                    ? "border-[#1D5C63] bg-[#1D5C63] text-white"
                    : `${border} ${isNight ? "hover:bg-slate-800" : "hover:bg-white"}`
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
        <label className="mt-2.5 flex items-center gap-3 text-sm">
          <span className="flex w-20 shrink-0 items-center gap-1.5 font-mono tabular-nums">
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
            className="h-2 w-full cursor-pointer accent-[#1D5C63]"
          />
        </label>
      </section>

      <section aria-label="Atmosphere" className={`border-t pt-3 ${border}`}>
        <h3 className={heading}>Atmosphere</h3>
        <Switch label="Fog" checked={fogEnabled} isNight={isNight} onChange={onToggleFog} />
        <Switch label="Shadows" checked={shadowsEnabled} isNight={isNight} onChange={onToggleShadows} />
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
                textScale === s ? "bg-[#1D5C63] text-white" : isNight ? "hover:bg-slate-800" : "hover:bg-slate-900/5"
              }`}
            >
              {s === "normal" ? "Normal" : "Large"}
            </button>
          ))}
        </div>
      </section>

      <section aria-label="Help" className={`flex gap-1.5 border-t pt-3 ${border}`}>
        <button
          type="button"
          onClick={onShowHelp}
          className={`flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium ${border} ${FOCUS_RING} ${
            isNight ? "hover:bg-slate-800" : "hover:bg-white"
          }`}
        >
          <HelpCircle className="h-4 w-4" aria-hidden="true" />
          How to move
        </button>
        <button
          type="button"
          onClick={onShowAbout}
          className={`flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border text-[0.8125rem] font-medium ${border} ${FOCUS_RING} ${
            isNight ? "hover:bg-slate-800" : "hover:bg-white"
          }`}
        >
          <Info className="h-4 w-4" aria-hidden="true" />
          About
        </button>
      </section>
    </div>
  );
}
