"use client";

import { useEffect, useState } from "react";
import { useReducedMotion } from "@/lib/ui";

interface LoadingOverlayProps {
  progress: number;
  ready: boolean;
  isNight?: boolean;
}

const TIPS = [
  "Search understands nicknames like “AB-3”, “aero” or “canteen”.",
  "Tap Share on any building to send someone a direct link.",
  "Use Locate to see where you are when you're on campus.",
  "Try a guided tour: freshers, parents, sports or food.",
  "Star places you visit often to find them in one tap.",
];

function CampusMark({ isNight }: { isNight: boolean }) {
  return (
    <svg viewBox="0 0 48 48" className="h-12 w-12" aria-hidden="true">
      <rect x="1" y="1" width="46" height="46" rx="14" fill={isNight ? "#134E4A" : "#1D5C63"} />
      <path d="M6 33 L17 19 L24 27 L31 16 L42 33 Z" fill={isNight ? "#5EEAD4" : "#A7E3D9"} opacity="0.9" />
      <rect x="13" y="30" width="22" height="8" rx="1.5" fill="#FAFBF9" />
      <rect x="16" y="32.5" width="3" height="3" fill="#C27856" />
      <rect x="22.5" y="32.5" width="3" height="3" fill="#C27856" />
      <rect x="29" y="32.5" width="3" height="3" fill="#C27856" />
    </svg>
  );
}

export default function LoadingOverlay({ progress, ready, isNight = false }: LoadingOverlayProps) {
  const pct = Math.max(0, Math.min(100, Math.round(progress)));
  const reduced = useReducedMotion();
  const [tip, setTip] = useState(0);

  useEffect(() => {
    if (ready || reduced) {
      return;
    }
    const id = window.setInterval(() => setTip((t) => (t + 1) % TIPS.length), 3200);
    return () => window.clearInterval(id);
  }, [ready, reduced]);

  return (
    <div
      aria-hidden={ready}
      className={`fixed inset-0 z-50 flex items-center justify-center transition-opacity duration-500 motion-reduce:transition-none ${
        isNight ? "bg-gradient-to-b from-[#0D1B2A] to-[#13293D]" : "bg-gradient-to-b from-[#E4EEF4] to-[#CFE0EA]"
      } ${ready ? "pointer-events-none opacity-0" : "opacity-100"}`}
    >
      <div className={`flex w-[min(320px,calc(100vw-3rem))] flex-col items-center text-center ${isNight ? "text-slate-100" : "text-slate-900"}`}>
        <CampusMark isNight={isNight} />
        <p className="mt-4 text-xl font-semibold tracking-tight">Amrita Campus 3D</p>
        <p className={`mt-0.5 text-sm ${isNight ? "text-slate-300" : "text-slate-600"}`}>Ettimadai, Coimbatore</p>

        <div
          role="progressbar"
          aria-label="Loading the campus"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={pct}
          className={`mt-6 h-2 w-full overflow-hidden rounded-full ${isNight ? "bg-slate-700" : "bg-slate-900/10"}`}
        >
          <div
            className="h-full origin-left rounded-full bg-[#1D5C63] transition-transform duration-200 ease-out motion-reduce:transition-none"
            style={{ transform: `scaleX(${Math.max(0.05, pct / 100)})` }}
          />
        </div>
        <p className={`mt-2 text-xs font-medium tabular-nums ${isNight ? "text-teal-300" : "text-[#1D5C63]"}`}>
          {pct < 100 ? `Loading terrain and buildings… ${pct}%` : "Almost there…"}
        </p>
        <p className={`mt-6 min-h-[2.75rem] text-sm leading-snug ${isNight ? "text-slate-300" : "text-slate-600"}`} aria-live="off">
          {TIPS[tip]}
        </p>
      </div>
    </div>
  );
}
