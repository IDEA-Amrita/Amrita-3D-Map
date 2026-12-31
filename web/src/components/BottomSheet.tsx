"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { PANEL_CAP, PANEL_SHADOW, panelCls, useIsMobile, useReducedMotion } from "@/lib/ui";
import { SPRINGS, VelocityTracker, animateSpring, projectMomentum, rubberband } from "@/lib/spring";

export type SheetSnap = "peek" | "half" | "full";

interface BottomSheetProps {
  label: string;
  isNight: boolean;
  /** Classes for the floating card on tablet/desktop (position + width). */
  desktopClassName: string;
  initialSnap?: SheetSnap;
  /** Change this to re-open the sheet at `initialSnap` (e.g. a new building was selected). */
  resetKey?: string | number;
  /** Programmatically move the sheet (e.g. expand to full when a search input gains focus). */
  snapRequest?: { snap: SheetSnap; nonce: number } | null;
  /** Notified whenever the sheet transitions to a new snap point. */
  onSnapChange?: (snap: SheetSnap) => void;
  /** Optional mobile peek height in px (clamped to <= 36% viewport height). */
  peekHeight?: number;
  /** Optional top clearance in px at full snap (defaults to 176). */
  topClearance?: number;
  /** Tailwind z-index class (defaults to "z-20"). */
  zIndexClass?: string;
  /** Inner padding class on desktop floating card (defaults to "p-4"). */
  desktopPaddingClass?: string;
  /** True while the parent is playing the exit animation (see Presence). */
  leaving?: boolean;
  children: ReactNode;
}

const SNAP_ORDER: SheetSnap[] = ["peek", "half", "full"];
/** Extra height kept below the screen while moving, so overshoot is pure translation (no relayout). */
const MOTION_SLACK = 140;

function snapHeight(
  snap: SheetSnap,
  vh: number,
  peekHeight?: number,
  topClearance?: number,
): number {
  if (snap === "peek") {
    return peekHeight ? Math.min(peekHeight, vh * 0.36) : Math.min(210, vh * 0.34);
  }
  if (snap === "half") {
    return vh * 0.54;
  }
  // Stop below top controls so the map & close actions stay reachable.
  return Math.max(vh * 0.54, vh - (topClearance ?? 176));
}

/** Fastest release speed we honour (px/s): roughly a hard thumb flick. Keeps synthetic/glitchy input sane. */
const MAX_FLICK = 2600;

/** 1:1 between peek and full; increasingly resisted past either end (drag and spring overshoot alike). */
function resist(value: number, vh: number, peekHeight?: number, topClearance?: number): number {
  const min = snapHeight("peek", vh, peekHeight, topClearance);
  const max = snapHeight("full", vh, peekHeight, topClearance);
  if (value > max) {
    return max + rubberband(value - max, vh * 0.18);
  }
  if (value < min) {
    return min - rubberband(min - value, min);
  }
  return value;
}

function nextSnap(s: SheetSnap): SheetSnap {
  return SNAP_ORDER[(SNAP_ORDER.indexOf(s) + 1) % SNAP_ORDER.length];
}

/**
 * Mobile: a swipeable bottom sheet with peek / half / full snap points (drag the handle, or tap it to cycle).
 * Motion is physical: the sheet follows the finger 1:1, rubber-bands past its limits, and on release projects
 * the flick's momentum to pick a snap, then springs there starting from the finger's velocity. While moving,
 * only `transform` changes (compositor-only); the real height is committed once the spring comes to rest.
 * Desktop: the same content in a floating card. The sheet never traps focus; the map stays usable.
 */
export default function BottomSheet({
  label,
  isNight,
  desktopClassName,
  initialSnap = "half",
  resetKey,
  snapRequest = null,
  onSnapChange,
  peekHeight,
  topClearance,
  zIndexClass = "z-20",
  desktopPaddingClass = "p-4",
  leaving = false,
  children,
}: BottomSheetProps) {
  const isMobile = useIsMobile();
  const reducedMotion = useReducedMotion();
  const [snap, setSnap] = useState<SheetSnap>(initialSnap);
  const sheetRef = useRef<HTMLElement | null>(null);
  const snapRef = useRef<SheetSnap>(initialSnap);
  /** Visible height while moving; null when resting at `snapRef`. */
  const visibleRef = useRef<number | null>(null);
  const stopSpringRef = useRef<(() => void) | null>(null);
  const dragRef = useRef<{ startY: number; startVisible: number; moved: boolean } | null>(null);
  const trackerRef = useRef(new VelocityTracker());
  const [lastKey, setLastKey] = useState(resetKey);
  const [lastReqNonce, setLastReqNonce] = useState<number | null>(snapRequest?.nonce ?? null);

  // A different item re-opens the sheet at its initial snap (derived during render, no effect needed).
  if (resetKey !== lastKey) {
    setLastKey(resetKey);
    setSnap(initialSnap);
  }
  // External snap requests (e.g. expanding when a search input is focused on mobile).
  if (snapRequest && snapRequest.nonce !== lastReqNonce) {
    setLastReqNonce(snapRequest.nonce);
    setSnap(snapRequest.snap);
  }

  /** Show `visible` px of sheet using translation only. */
  const paint = useCallback(
    (visible: number) => {
      const el = sheetRef.current;
      if (!el) {
        return;
      }
      const total = snapHeight("full", window.innerHeight, peekHeight, topClearance) + MOTION_SLACK;
      el.style.height = `${total}px`;
      el.style.transform = `translate3d(0, ${Math.max(0, total - Math.max(0, visible))}px, 0)`;
    },
    [peekHeight, topClearance],
  );

  /** Commit the resting height and drop the transform (one layout, after motion ends). */
  const settle = useCallback(
    (target: SheetSnap) => {
      visibleRef.current = null;
      const el = sheetRef.current;
      if (!el) {
        return;
      }
      el.style.height = `${snapHeight(target, window.innerHeight, peekHeight, topClearance)}px`;
      el.style.transform = "";
    },
    [peekHeight, topClearance],
  );

  /** Spring the sheet to `target` from where it is now (or `from`), carrying the gesture's velocity. */
  const springTo = useCallback(
    (target: SheetSnap, velocity = 0, from?: number) => {
      stopSpringRef.current?.();
      // Read the starting point *before* retargeting: at rest the sheet sits at the previous snap.
      const start =
        from ?? visibleRef.current ?? snapHeight(snapRef.current, window.innerHeight, peekHeight, topClearance);
      const to = snapHeight(target, window.innerHeight, peekHeight, topClearance);
      snapRef.current = target;
      if (reducedMotion) {
        settle(target);
        return;
      }
      visibleRef.current = start;
      paint(start);
      stopSpringRef.current = animateSpring({
        from: start,
        to,
        velocity,
        spring: Math.abs(velocity) > 200 ? SPRINGS.flick : SPRINGS.sheet,
        onUpdate: (v) => {
          // Overshoot past the first/last snap meets the same rubber-band as a drag would.
          const shown = resist(v, window.innerHeight, peekHeight, topClearance);
          visibleRef.current = shown;
          paint(shown);
        },
        onRest: () => {
          stopSpringRef.current = null;
          settle(target);
        },
      });
    },
    [paint, settle, reducedMotion, peekHeight, topClearance],
  );

  const animateTo = useCallback(
    (target: SheetSnap, velocity = 0) => {
      springTo(target, velocity);
      setSnap(target);
      onSnapChange?.(target);
    },
    [springTo, onSnapChange],
  );

  useEffect(() => {
    if (isMobile) {
      onSnapChange?.(snap);
    }
  }, [snap, isMobile, onSnapChange]);

  // Entrance: rise from the bottom edge on the sheet spring (mobile only).
  useLayoutEffect(() => {
    if (!isMobile) {
      return;
    }
    springTo(snapRef.current, 0, 0);
    return () => stopSpringRef.current?.();
    // Mount / switch-to-mobile only: later snap changes are started by the gesture handlers or the effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isMobile]);

  // Snap changed from outside a gesture (new building selected): spring there from the current position.
  useLayoutEffect(() => {
    if (isMobile && snap !== snapRef.current) {
      springTo(snap);
    }
  }, [snap, isMobile, springTo]);

  // Keep the resting height right when the viewport changes (rotation, browser chrome).
  useEffect(() => {
    if (!isMobile) {
      return;
    }
    const onResize = () => {
      if (visibleRef.current === null && !dragRef.current) {
        settle(snapRef.current);
      }
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [isMobile, settle]);

  // Hand over to the CSS exit animation.
  useEffect(() => {
    if (leaving) {
      stopSpringRef.current?.();
    }
  }, [leaving]);

  const onPointerDown = useCallback(
    (e: React.PointerEvent) => {
      stopSpringRef.current?.();
      stopSpringRef.current = null;
      const startVisible =
        visibleRef.current ?? snapHeight(snapRef.current, window.innerHeight, peekHeight, topClearance);
      dragRef.current = { startY: e.clientY, startVisible, moved: false };
      trackerRef.current.reset();
      trackerRef.current.add(startVisible);
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    },
    [peekHeight, topClearance],
  );

  const onPointerMove = useCallback(
    (e: React.PointerEvent) => {
      const drag = dragRef.current;
      if (!drag) {
        return;
      }
      const dy = e.clientY - drag.startY;
      if (Math.abs(dy) > 6) {
        drag.moved = true;
      }
      const raw = drag.startVisible - dy;
      const visible = resist(raw, window.innerHeight, peekHeight, topClearance);
      trackerRef.current.add(raw);
      visibleRef.current = visible;
      paint(visible);
    },
    [paint, peekHeight, topClearance],
  );

  const onPointerUp = useCallback(() => {
    const drag = dragRef.current;
    if (!drag) {
      return;
    }
    dragRef.current = null;
    if (!drag.moved) {
      // A tap cycles peek -> half -> full -> peek.
      animateTo(nextSnap(snapRef.current));
      return;
    }
    const vh = window.innerHeight;
    const velocity = Math.max(-MAX_FLICK, Math.min(MAX_FLICK, trackerRef.current.velocity()));
    const current = visibleRef.current ?? drag.startVisible;
    // Where the flick would naturally coast to; the nearest snap to *that* wins (iOS behaviour).
    const projected = current + projectMomentum(velocity, 0.99);
    let best: SheetSnap = snapRef.current;
    let bestD = Infinity;
    for (const s of SNAP_ORDER) {
      const d = Math.abs(snapHeight(s, vh, peekHeight, topClearance) - projected);
      if (d < bestD) {
        bestD = d;
        best = s;
      }
    }
    animateTo(best, velocity);
  }, [animateTo, peekHeight, topClearance]);

  if (!isMobile) {
    return (
      <aside
        aria-label={label}
        className={`${leaving ? "animate-panel-out" : "animate-panel-in"} glass-tilt fixed ${zIndexClass} flex max-h-[calc(100dvh-2.25rem-env(safe-area-inset-top))] flex-col overflow-hidden rounded-2xl border ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP} ${desktopClassName}`}
      >
        <div className={`overflow-y-auto overscroll-contain ${desktopPaddingClass}`}>{children}</div>
      </aside>
    );
  }

  return (
    <aside
      ref={sheetRef}
      aria-label={label}
      className={`${leaving ? "animate-sheet-down" : ""} fixed inset-x-0 bottom-0 ${zIndexClass} flex max-h-[calc(100dvh-env(safe-area-inset-top)-0.75rem)] flex-col rounded-t-[1.75rem] border-x border-t pb-[max(0.75rem,env(safe-area-inset-bottom))] will-change-transform ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`}
    >
      <button
        type="button"
        aria-label={`${label}: ${snap === "full" ? "collapse" : "expand"} panel`}
        aria-expanded={snap !== "peek"}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            animateTo(nextSnap(snapRef.current));
          }
        }}
        className="group flex h-8 w-full shrink-0 touch-none cursor-grab items-center justify-center active:cursor-grabbing focus-visible:outline-2 focus-visible:outline-brand"
      >
        <span className={`h-1.5 w-11 rounded-full transition-all duration-200 group-hover:w-14 group-active:w-16 ${isNight ? "bg-white/30" : "bg-slate-900/20"}`} />
      </button>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-4">{children}</div>
    </aside>
  );
}
