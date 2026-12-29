"use client";

import { useMemo } from "react";
import { Home, ShieldCheck } from "lucide-react";
import { FOCUS_RING, mutedText, outlineBtn, subtleBorder } from "@/lib/ui";
import type { BuildingMeta } from "@/types/campus";

export interface HostelPickerCardProps {
  buildings: BuildingMeta[];
  isNight: boolean;
  promptText?: string;
  onPick: (hostel: BuildingMeta) => void;
  onCancel?: () => void;
}

function canonicalHostelName(name: string): string {
  return name
    .toLowerCase()
    .replace(/\bannexe?\b/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

export default function HostelPickerCard({
  buildings,
  isNight,
  promptText = "Which hostel do you stay in? I’ll remember it on this device for next time.",
  onPick,
  onCancel,
}: HostelPickerCardProps) {
  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);

  const hostels = useMemo(() => {
    const byKey = new Map<string, BuildingMeta>();
    for (const b of buildings) {
      if (!b.isNamed || b.category !== "hostel") {
        continue;
      }
      if (/\b(?:staff quarters|guest house|new hostel)\b/i.test(b.name)) {
        continue;
      }
      const key = canonicalHostelName(b.name);
      const existing = byKey.get(key);
      if (!existing || b.boundingRadius > existing.boundingRadius) {
        byKey.set(key, b);
      }
    }
    return Array.from(byKey.values()).sort((a, b) => a.name.localeCompare(b.name));
  }, [buildings]);

  return (
    <div
      className={`rounded-2xl border p-3.5 ${
        isNight ? "border-brand-soft/35 bg-slate-900/75 text-slate-100" : "border-brand/25 bg-[#fcf4f7] text-slate-900"
      }`}
    >
      <div className="flex items-start gap-2.5">
        <span
          className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${
            isNight ? "bg-brand-soft/20 text-brand-soft" : "bg-brand/12 text-brand"
          }`}
          aria-hidden="true"
        >
          <Home className="h-4 w-4" />
        </span>
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">Pick your hostel</h3>
          <p className={`mt-0.5 text-xs leading-snug ${muted}`}>{promptText}</p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Campus hostels">
        {hostels.map((hostel) => {
          const short = hostel.name.replace(/\s+Bhavanam?$/i, "");
          return (
            <button
              key={hostel.id}
              type="button"
              onClick={() => onPick(hostel)}
              className={`inline-flex min-h-9 items-center rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${FOCUS_RING} ${
                isNight
                  ? "border-white/15 bg-slate-800/80 text-slate-100 hover:border-brand-soft hover:bg-brand-soft/20"
                  : "border-slate-900/12 bg-white text-slate-900 hover:border-brand hover:bg-brand/8 hover:text-brand"
              }`}
            >
              {short}
            </button>
          );
        })}
      </div>

      <div className={`mt-3 flex items-center justify-between gap-2 border-t pt-2.5 ${border}`}>
        <span className={`inline-flex items-center gap-1 text-[11px] ${muted}`}>
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          Saved only in this browser
        </span>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className={`inline-flex h-7 items-center rounded-lg border px-2.5 text-[11px] font-semibold ${outlineBtn(isNight)} ${FOCUS_RING}`}
          >
            Cancel
          </button>
        )}
      </div>
    </div>
  );
}
