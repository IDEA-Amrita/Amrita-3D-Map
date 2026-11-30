"use client";

import { useEffect, useRef, type ReactNode } from "react";
import {
  Compass,
  List,
  Loader2,
  LocateFixed,
  LocateOff,
  Settings,
  Trophy,
  Users,
  UtensilsCrossed,
  X,
} from "lucide-react";
import type { Tour, TourIcon } from "@/data/tourStops";
import { FOCUS_RING, PANEL_SHADOW, ghostBtn, mutedText, panelCls, subtleBorder } from "@/lib/ui";

export type LocateStatus = "idle" | "locating" | "active" | "outside" | "denied" | "unavailable";
export type HudMenu = "tours" | "settings" | null;

const TOUR_ICONS: Record<TourIcon, typeof Compass> = {
  compass: Compass,
  users: Users,
  trophy: Trophy,
  utensils: UtensilsCrossed,
};

interface HudBarProps {
  isNight: boolean;
  listOpen: boolean;
  tourActive: boolean;
  openMenu: HudMenu;
  locateStatus: LocateStatus;
  tours: Tour[];
  settingsContent: ReactNode;
  onToggleList: () => void;
  onLocate: () => void;
  onSetMenu: (menu: HudMenu) => void;
  onStartTour: (tourId: string) => void;
  onExitTour: () => void;
}

export default function HudBar({
  isNight,
  listOpen,
  tourActive,
  openMenu,
  locateStatus,
  tours,
  settingsContent,
  onToggleList,
  onLocate,
  onSetMenu,
  onStartTour,
  onExitTour,
}: HudBarProps) {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const muted = mutedText(isNight);

  useEffect(() => {
    if (!openMenu) {
      return;
    }
    const onPointerDown = (e: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        onSetMenu(null);
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [openMenu, onSetMenu]);

  const btn = `inline-flex h-11 min-w-11 items-center justify-center gap-1.5 rounded-xl px-2.5 text-[0.8125rem] font-medium transition-all duration-150 active:scale-[0.97] sm:h-10 ${FOCUS_RING}`;
  const active = "bg-[#1D5C63] text-white shadow-sm";

  const locateLabel: Record<LocateStatus, string> = {
    idle: "Show my location",
    locating: "Finding your location",
    active: "Centre on my location",
    outside: "You appear to be off campus",
    denied: "Location permission denied",
    unavailable: "Location unavailable",
  };
  const LocateIcon = locateStatus === "locating" ? Loader2 : locateStatus === "denied" || locateStatus === "unavailable" ? LocateOff : LocateFixed;

  return (
    // On phones the bar sits under the search field; during a tour (no search field) it moves to the top.
    <div ref={rootRef} className={`fixed top-3 right-3 z-30 flex flex-col items-end gap-2 ${tourActive ? "" : "max-md:top-[7.25rem]"}`}>
      <nav
        aria-label="Map tools"
        className={`flex items-center gap-1 rounded-2xl border p-1 backdrop-blur-md ${PANEL_SHADOW} ${panelCls(isNight)}`}
      >
        <button
          type="button"
          onClick={onLocate}
          aria-label={locateLabel[locateStatus]}
          title={locateLabel[locateStatus]}
          className={`${btn} ${locateStatus === "active" ? (isNight ? "text-sky-300" : "text-sky-700") : ""} ${ghostBtn(isNight)}`}
        >
          <LocateIcon className={`h-4 w-4 ${locateStatus === "locating" ? "animate-spin motion-reduce:animate-none" : ""}`} />
          <span className="hidden lg:inline">Locate</span>
        </button>
        <button
          type="button"
          onClick={onToggleList}
          aria-pressed={listOpen}
          aria-label="All places"
          className={`${btn} ${listOpen ? active : ghostBtn(isNight)}`}
        >
          <List className="h-4 w-4" />
          <span className="hidden sm:inline">Places</span>
        </button>
        <button
          type="button"
          onClick={() => (tourActive ? onExitTour() : onSetMenu(openMenu === "tours" ? null : "tours"))}
          aria-haspopup="menu"
          aria-expanded={openMenu === "tours"}
          aria-label={tourActive ? "Exit tour" : "Guided tours"}
          className={`${btn} ${tourActive || openMenu === "tours" ? active : ghostBtn(isNight)}`}
        >
          {tourActive ? <X className="h-4 w-4" /> : <Compass className="h-4 w-4" />}
          <span className="hidden sm:inline">{tourActive ? "Exit tour" : "Tours"}</span>
        </button>
        <button
          type="button"
          onClick={() => onSetMenu(openMenu === "settings" ? null : "settings")}
          aria-haspopup="dialog"
          aria-expanded={openMenu === "settings"}
          aria-label="Settings"
          className={`${btn} ${openMenu === "settings" ? active : ghostBtn(isNight)}`}
        >
          <Settings className="h-4 w-4" />
          <span className="hidden lg:inline">Settings</span>
        </button>
      </nav>

      {openMenu === "tours" && (
        <div
          role="menu"
          aria-label="Choose a guided tour"
          className={`animate-panel-in w-[min(340px,calc(100vw-1.5rem))] rounded-2xl border p-2 backdrop-blur-md ${PANEL_SHADOW} ${panelCls(isNight)}`}
        >
          <p className={`px-2 pt-1 pb-2 text-xs font-semibold uppercase tracking-wide ${muted}`}>Guided tours</p>
          {tours.map((t) => {
            const Icon = TOUR_ICONS[t.icon];
            return (
              <button
                key={t.id}
                type="button"
                role="menuitem"
                onClick={() => onStartTour(t.id)}
                className={`flex w-full items-start gap-3 rounded-xl px-2.5 py-2.5 text-left ${FOCUS_RING} ${
                  isNight ? "hover:bg-slate-800" : "hover:bg-slate-900/5"
                }`}
              >
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#1D5C63]/12 text-[#1D5C63]">
                  <Icon className={`h-4 w-4 ${isNight ? "text-teal-300" : ""}`} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="flex items-center gap-2 text-sm font-semibold">
                    {t.title}
                    <span className={`rounded-md border px-1.5 text-xs font-normal ${subtleBorder(isNight)} ${muted}`}>
                      {t.stops.length} stops
                    </span>
                  </span>
                  <span className={`mt-0.5 block text-[0.8125rem] leading-snug ${muted}`}>{t.description}</span>
                </span>
              </button>
            );
          })}
        </div>
      )}

      {openMenu === "settings" && (
        <div
          role="dialog"
          aria-label="Map settings"
          className={`animate-panel-in max-h-[calc(100dvh-9rem)] w-[min(340px,calc(100vw-1.5rem))] overflow-y-auto rounded-2xl border p-3 backdrop-blur-md ${PANEL_SHADOW} ${panelCls(isNight)}`}
        >
          {settingsContent}
        </div>
      )}
    </div>
  );
}
