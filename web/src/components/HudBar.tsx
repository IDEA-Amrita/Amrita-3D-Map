"use client";

import { useEffect, useRef, type ReactNode } from "react";
import {
  AudioLines,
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
import BottomSheet from "./BottomSheet";
import FeedbackLink from "./FeedbackLink";
import Presence from "./Presence";
import {
  BRAND_BAR,
  BRAND_BAR_BTN,
  FOCUS_RING,
  PANEL_CAP,
  PANEL_SHADOW,
  mutedText,
  outlineBtn,
  panelCls,
  subtleBorder,
  useIsMobile,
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
  onOpenVoice: () => void;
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
  onOpenVoice,
  onSetMenu,
  onStartTour,
  onExitTour,
}: HudBarProps) {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const isMobile = useIsMobile();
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

  const btn = `inline-flex h-10 min-w-10 items-center justify-center gap-1.5 rounded-xl px-2.5 text-[0.9375rem] font-semibold xl:px-3 ${BRAND_BAR_BTN}`;
  const active = "bg-white/20";

  const locateLabel: Record<LocateStatus, string> = {
    idle: "Show my location",
    locating: "Finding your location",
    active: "Centre on my location",
    outside: "You appear to be off campus",
    denied: "Location permission denied",
    unavailable: "Location unavailable",
  };
  const LocateIcon =
    locateStatus === "locating"
      ? Loader2
      : locateStatus === "denied" || locateStatus === "unavailable"
        ? LocateOff
        : LocateFixed;

  const menuPanelDesktop = `glass-tilt absolute top-full right-0 mt-2 w-[min(340px,calc(100vw-1.5rem))] max-h-[calc(100dvh-9rem)] overflow-y-auto rounded-2xl border ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`;

  const renderToursList = () => (
    <>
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
    </>
  );

  const mobileTabCls = (isActive: boolean) =>
    `flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-xl px-1 transition-colors active:scale-95 ${FOCUS_RING} ${
      isActive
        ? isNight
          ? "text-brand-soft"
          : "text-brand"
        : isNight
          ? "text-slate-300 hover:text-white"
          : "text-slate-700 hover:text-slate-950"
    }`;

  return (
    <div ref={rootRef}>
      {/* Desktop top-right toolbar */}
      <div className="fixed top-[calc(env(safe-area-inset-top)+0.75rem)] right-3 z-30 hidden md:block">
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
            <LocateIcon
              className={`h-4 w-4 ${locateStatus === "locating" ? "animate-spin motion-reduce:animate-none" : ""} ${locateStatus === "idle" ? "lg:hidden" : ""}`}
            />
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
              className={`${leaving ? "animate-panel-out" : "animate-panel-in"} ${menuPanelDesktop} p-2`}
            >
              {renderToursList()}
            </div>
          )}
        </Presence>

        <Presence show={openMenu === "settings"}>
          {(leaving) => (
            <div
              role="dialog"
              aria-label="Map settings"
              className={`${leaving ? "animate-panel-out" : "animate-panel-in"} ${menuPanelDesktop} p-3`}
            >
              {settingsContent}
            </div>
          )}
        </Presence>
      </div>

      {/* Mobile HUD: compact top-right pill during tours, sleek bottom dock with centered AI hero otherwise */}
      {!hideOnMobile && (
        tourActive ? (
          <div className="fixed top-[calc(env(safe-area-inset-top)+0.75rem)] right-3 z-30 md:hidden">
            <nav
              aria-label="Tour controls"
              className={`flex items-center gap-1 rounded-2xl border p-1 ${PANEL_SHADOW} ${BRAND_BAR}`}
            >
              <button
                type="button"
                onClick={onExitTour}
                aria-label="Exit tour"
                className={`inline-flex h-10 items-center gap-1.5 rounded-xl px-3 text-sm font-semibold ${BRAND_BAR_BTN}`}
              >
                <X className="h-4 w-4" />
                Exit
              </button>
              <button
                type="button"
                onClick={() => onSetMenu(openMenu === "settings" ? null : "settings")}
                aria-haspopup="dialog"
                aria-expanded={openMenu === "settings"}
                aria-label="Settings"
                className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${BRAND_BAR_BTN} ${openMenu === "settings" ? active : ""}`}
              >
                <Settings className="h-4 w-4" />
              </button>
            </nav>
          </div>
        ) : (
          <div className="fixed inset-x-3 bottom-[calc(env(safe-area-inset-bottom)+0.75rem)] z-30 mx-auto max-w-[420px] md:hidden">
            <nav
              aria-label="Map navigation"
              className={`grid grid-cols-5 items-end rounded-[1.4rem] border px-1.5 pb-2 pt-1.5 ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP} ${
                isNight ? "border-white/15" : "border-brand/15"
              }`}
            >
              <button
                type="button"
                onClick={onLocate}
                aria-label={locateLabel[locateStatus]}
                className={mobileTabCls(locateStatus === "active")}
              >
                <LocateIcon
                  className={`h-5 w-5 ${locateStatus === "locating" ? "animate-spin motion-reduce:animate-none" : ""}`}
                />
                <span className="text-[10px] leading-none font-semibold">Locate</span>
              </button>

              <button
                type="button"
                onClick={onToggleList}
                aria-pressed={listOpen}
                aria-label="All places"
                className={mobileTabCls(listOpen)}
              >
                <List className="h-5 w-5" />
                <span className="text-[10px] leading-none font-semibold">Places</span>
              </button>

              <div className="flex flex-col items-center justify-end">
                <button
                  type="button"
                  onClick={onOpenVoice}
                  aria-label="Open AI campus guide"
                  aria-haspopup="dialog"
                  className={`-mt-6 flex h-14 w-14 items-center justify-center rounded-full brand-fill text-white shadow-[0_10px_24px_-6px_rgba(142,18,56,0.72)] ring-4 transition-transform active:scale-95 ${FOCUS_RING} ${
                    isNight ? "ring-slate-900/90" : "ring-white/95"
                  }`}
                >
                  <AudioLines className="h-6 w-6" strokeWidth={2.35} />
                </button>
                <span
                  className={`mt-1 text-[10px] leading-none font-bold ${
                    isNight ? "text-brand-soft" : "text-brand"
                  }`}
                >
                  AI Guide
                </span>
              </div>

              <button
                type="button"
                onClick={() => onSetMenu(openMenu === "tours" ? null : "tours")}
                aria-haspopup="menu"
                aria-expanded={openMenu === "tours"}
                aria-label="Guided tours"
                className={mobileTabCls(openMenu === "tours")}
              >
                <Compass className="h-5 w-5" />
                <span className="text-[10px] leading-none font-semibold">Tours</span>
              </button>

              <button
                type="button"
                onClick={() => onSetMenu(openMenu === "settings" ? null : "settings")}
                aria-haspopup="dialog"
                aria-expanded={openMenu === "settings"}
                aria-label="Settings"
                className={mobileTabCls(openMenu === "settings")}
              >
                <Settings className="h-5 w-5" />
                <span className="text-[10px] leading-none font-semibold">Settings</span>
              </button>
            </nav>
          </div>
        )
      )}

      {/* Mobile Settings & Tours BottomSheet (z-40/45 sits cleanly above SearchBar z-30) */}
      {isMobile && !hideOnMobile && (
        <>
          <Presence show={openMenu === "tours" || openMenu === "settings"} exitMs={220}>
            {(leaving) => (
              <div
                aria-hidden="true"
                onClick={() => onSetMenu(null)}
                className={`${leaving ? "animate-fade-out" : "animate-fade-in"} fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px] md:hidden`}
              />
            )}
          </Presence>

          <Presence show={openMenu === "tours"} exitMs={360}>
            {(leaving) => (
              <BottomSheet
                label="Choose a guided tour"
                isNight={isNight}
                desktopClassName=""
                initialSnap="half"
                resetKey="mobile-tours"
                topClearance={84}
                zIndexClass="z-[45]"
                leaving={leaving}
              >
                <div role="menu" aria-label="Choose a guided tour" className="pb-2">
                  <div className={`mb-2 flex items-center justify-between border-b pb-2 ${subtleBorder(isNight)}`}>
                    <h2 className="text-base font-semibold tracking-tight">Guided tours</h2>
                    <button
                      type="button"
                      aria-label="Close tours"
                      onClick={() => onSetMenu(null)}
                      className={`flex h-9 w-9 items-center justify-center rounded-xl border ${outlineBtn(isNight)} ${FOCUS_RING}`}
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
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
              </BottomSheet>
            )}
          </Presence>

          <Presence show={openMenu === "settings"} exitMs={360}>
            {(leaving) => (
              <BottomSheet
                label="Map settings"
                isNight={isNight}
                desktopClassName=""
                initialSnap="full"
                resetKey="mobile-settings"
                topClearance={84}
                zIndexClass="z-[45]"
                leaving={leaving}
              >
                <div role="dialog" aria-label="Map settings" className="pb-2">
                  <div className={`mb-3 flex items-center justify-between border-b pb-2 ${subtleBorder(isNight)}`}>
                    <h2 className="text-base font-semibold tracking-tight">Map settings</h2>
                    <button
                      type="button"
                      aria-label="Close settings"
                      onClick={() => onSetMenu(null)}
                      className={`flex h-9 w-9 items-center justify-center rounded-xl border ${outlineBtn(isNight)} ${FOCUS_RING}`}
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  {settingsContent}
                </div>
              </BottomSheet>
            )}
          </Presence>
        </>
      )}
    </div>
  );
}
