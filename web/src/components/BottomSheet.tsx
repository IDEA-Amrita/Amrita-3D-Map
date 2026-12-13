"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { PANEL_CAP, PANEL_SHADOW, panelCls, useIsMobile } from "@/lib/ui";

export type SheetSnap = "peek" | "half" | "full";

interface BottomSheetProps {
  label: string;
  isNight: boolean;
  /** Classes for the floating card on tablet/desktop (position + width). */
  desktopClassName: string;
  initialSnap?: SheetSnap;
  /** Change this to re-open the sheet at `initialSnap` (e.g. a new building was selected). */
  resetKey?: string | number;
  /** True while the parent is playing the exit animation (see Presence). */
  leaving?: boolean;
  children: ReactNode;
}

const SNAP_ORDER: SheetSnap[] = ["peek", "half", "full"];

function snapHeight(snap: SheetSnap, vh: number): number {
  if (snap === "peek") {
    return Math.min(210, vh * 0.34);
  }
  if (snap === "half") {
    return vh * 0.52;
  }
  // Stop below the search bar, category chips and map toolbar (~11rem) so they stay usable.
  return Math.max(vh * 0.52, vh - 176);
}

/**
 * Mobile: a swipeable bottom sheet with peek / half / full snap points (drag the handle, or tap it to
 * cycle). Desktop: the same content in a floating card. The sheet never traps focus; the map stays usable.
 */
export default function BottomSheet({
  label,
  isNight,
  desktopClassName,
  initialSnap = "half",
  resetKey,
  leaving = false,
  children,
}: BottomSheetProps) {
  const isMobile = useIsMobile();
  const [snap, setSnap] = useState<SheetSnap>(initialSnap);
  const [dragDy, setDragDy] = useState<number | null>(null);
  const [lastKey, setLastKey] = useState(resetKey);
  const startY = useRef(0);
  const [vh, setVh] = useState(800);

  if (resetKey !== lastKey) {
    setLastKey(resetKey);
    setSnap(initialSnap);
  }

  useEffect(() => {
    const update = () => setVh(window.innerHeight);
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  const onPointerDown = useCallback((e: React.PointerEvent) => {
    startY.current = e.clientY;
    setDragDy(0);
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  }, []);

  const onPointerMove = useCallback(
    (e: React.PointerEvent) => {
      if (dragDy === null) {
        return;
      }
      setDragDy(e.clientY - startY.current);
    },
    [dragDy],
  );

  const onPointerUp = useCallback(() => {
    if (dragDy === null) {
      return;
    }
    const current = snapHeight(snap, vh) - dragDy;
    if (Math.abs(dragDy) < 6) {
      // Treat as a tap: cycle peek -> half -> full -> peek
      setSnap((s) => SNAP_ORDER[(SNAP_ORDER.indexOf(s) + 1) % SNAP_ORDER.length]);
    } else {
      let best: SheetSnap = snap;
      let bestD = Infinity;
      for (const s of SNAP_ORDER) {
        const d = Math.abs(snapHeight(s, vh) - current);
        if (d < bestD) {
          bestD = d;
          best = s;
        }
      }
      setSnap(best);
    }
    setDragDy(null);
  }, [dragDy, snap, vh]);

  if (!isMobile) {
    return (
      <aside
        aria-label={label}
        className={`${leaving ? "animate-panel-out" : "animate-panel-in"} fixed z-20 flex max-h-[calc(100dvh-7rem)] flex-col overflow-hidden rounded-2xl border ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP} ${desktopClassName}`}
      >
        <div className="overflow-y-auto overscroll-contain p-4">{children}</div>
      </aside>
    );
  }

  const height = Math.max(120, Math.min(vh * 0.92, snapHeight(snap, vh) - (dragDy ?? 0)));

  return (
    <aside
      aria-label={label}
      className={`${leaving ? "animate-sheet-down" : "animate-sheet-up"} fixed inset-x-0 bottom-0 z-20 flex flex-col rounded-t-[1.75rem] border-x pb-[env(safe-area-inset-bottom)] ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP} ${
        dragDy === null ? "transition-[height] duration-[520ms] ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none" : ""
      }`}
      style={{ height }}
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
            setSnap((s) => SNAP_ORDER[(SNAP_ORDER.indexOf(s) + 1) % SNAP_ORDER.length]);
          }
        }}
        className="group flex h-7 w-full shrink-0 touch-none cursor-grab items-center justify-center active:cursor-grabbing focus-visible:outline-2 focus-visible:outline-brand"
      >
        <span className={`h-1 w-10 rounded-full transition-all duration-200 group-hover:w-12 group-active:w-14 ${isNight ? "bg-white/30" : "bg-slate-900/20"}`} />
      </button>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-4">{children}</div>
    </aside>
  );
}
