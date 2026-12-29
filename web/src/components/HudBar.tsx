"use client";

import { useEffect, useRef, type ReactNode } from "react";
import {
  Compass,
  List,
  Loader2,
  LocateFixed,
  LocateOff,
  MessageSquarePlus,
  Settings,
  X,
} from "lucide-react";
import type { Tour } from "@/data/tourStops";
import FeedbackLink from "./FeedbackLink";
import Presence from "./Presence";
import {
  BRAND_BAR,
  BRAND_BAR_BTN,
  FOCUS_RING,
  PANEL_CAP,
  PANEL_SHADOW,
  mutedText,
  panelCls,
  subtleBorder,
} from "@/lib/ui";

export type LocateStatus = "idle" | "locating" | "active" | "outside" | "denied" | "unavailable";
export type HudMenu = "tours" | "settings" | null;

interface HudBarProps {
  isNight: boolean;
  listOpen: boolean;
  tourActive: boolean;
  hideOnMobile: boolean;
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
  hideOnMobile,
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

  const btn = `inline-flex h-11 min-w-11 items-center justify-center gap-1.5 rounded-xl px-2.5 text-[0.9375rem] font-semibold md:h-10 xl:px-3 ${BRAND_BAR_BTN}`;
  const active = "bg-white/20";

  const locateLabel: Record<LocateStatus, string> = {
    idle: "Show my location",
    locating: "Finding your location",
    active: "Centre on my location",
    outside: "You appear to be off campus",
    denied: "Location permission denied",
    unavailable: "Location unavailable",
  };
  const LocateIcon = locateStatus === "locating" ? Loader2 : locateStatus === "denied" || locateStatus === "unavailable" ? LocateOff : LocateFixed;

  // Tours use the bottom of the screen for the stop card, so keep tools up top.
  const dock = tourActive
    ? ""
    : "max-md:top-auto max-md:right-1/2 max-md:bottom-[calc(env(safe-area-inset-bottom)+1rem)] max-md:translate-x-1/2";
  const menuPosition = tourActive
    ? "top-full right-0 mt-2"
    : "max-md:bottom-full max-md:right-1/2 max-md:mb-2 max-md:translate-x-1/2 max-md:max-h-(--map-panel-space) md:top-full md:right-0 md:mt-2";
  const menuPanel = `glass-tilt absolute w-[min(340px,calc(100vw-1.5rem))] max-h-[calc(100dvh-9rem)] overflow-y-auto rounded-2xl border ${menuPosition} ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`;

  return (
    <div ref={rootRef} className={`fixed top-[calc(env(safe-area-inset-top)+0.75rem)] right-3 z-30 ${dock} ${hideOnMobile ? "max-md:hidden" : ""}`}>
      <nav
        aria-label="Map tools"
        className={`flex items-center gap-1 rounded-2xl border p-1 ${PANEL_SHADOW} ${BRAND_BAR}`}
      >
        <button
          type="button"
          onClick={onLocate}
          aria-label={locateLabel[locateStatus]}
          title={locateLabel[locateStatus]}
          className={`${btn} ${locateStatus === "active" ? active : ""}`}
        >
          <LocateIcon className={`h-4 w-4 ${locateStatus === "locating" ? "animate-spin motion-reduce:animate-none" : ""} ${locateStatus === "idle" ? "lg:hidden" : ""}`} />
          <span className="hidden lg:inline">Locate</span>
        </button>
        <button
          type="button"
          onClick={onToggleList}
          aria-pressed={listOpen}
          aria-label="All places"
          className={`${btn} ${listOpen ? active : ""}`}
        >
          <List className="h-4 w-4 lg:hidden" />
          <span className="hidden min-[900px]:inline">Places</span>
        </button>
        <button
          type="button"
          onClick={() => (tourActive ? onExitTour() : onSetMenu(openMenu === "tours" ? null : "tours"))}
          aria-haspopup="menu"
          aria-expanded={openMenu === "tours"}
          aria-label={tourActive ? "Exit tour" : "Guided tours"}
          className={`${btn} ${tourActive || openMenu === "tours" ? active : ""}`}
        >
          {tourActive ? <X className="h-4 w-4 lg:hidden" /> : <Compass className="h-4 w-4 lg:hidden" />}
          <span className="hidden min-[900px]:inline">{tourActive ? "Exit tour" : "Tours"}</span>
        </button>
        <button
          type="button"
          onClick={() => onSetMenu(openMenu === "settings" ? null : "settings")}
          aria-haspopup="dialog"
          aria-expanded={openMenu === "settings"}
          aria-label="Settings"
          className={`${btn} ${openMenu === "settings" ? active : ""}`}
        >
          <Settings className="h-4 w-4 lg:hidden" />
          <span className="hidden lg:inline">Settings</span>
        </button>
        <FeedbackLink className={btn}>
          <MessageSquarePlus className="h-4 w-4 lg:hidden" aria-hidden="true" />
          <span className="sr-only lg:not-sr-only">Feedback</span>
        </FeedbackLink>
      </nav>

      <Presence show={openMenu === "tours"}>
        {(leaving) => (
        <div
          role="menu"
          aria-label="Choose a guided tour"
          className={`${leaving ? "animate-panel-out" : "animate-panel-in"} ${menuPanel} p-2`}
        >
          <p className={`px-2 pt-1 pb-2 text-sm font-semibold ${muted}`}>Guided tours</p>
          {tours.map((t) => (
              <button
                key={t.id}
                type="button"
                role="menuitem"
                onClick={() => onStartTour(t.id)}
                className={`hover-glow-soft flex w-full items-start gap-3 rounded-xl px-2.5 py-2.5 text-left ${FOCUS_RING}`}
              >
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
          ))}
        </div>
        )}
      </Presence>

      <Presence show={openMenu === "settings"}>
        {(leaving) => (
        <div
          role="dialog"
          aria-label="Map settings"
          className={`${leaving ? "animate-panel-out" : "animate-panel-in"} ${menuPanel} p-3`}
        >
          {settingsContent}
        </div>
        )}
      </Presence>
    </div>
  );
}
