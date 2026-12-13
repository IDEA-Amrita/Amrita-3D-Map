"use client";

import { useEffect, useRef } from "react";
import { Hand, Move3d, Rotate3d, Search, ZoomIn } from "lucide-react";
import { FOCUS_RING, PANEL_SHADOW, PRIMARY_BTN, mutedText, panelCls, useCoarsePointer } from "@/lib/ui";

interface OnboardingHintsProps {
  isNight: boolean;
  leaving?: boolean;
  onDismiss: () => void;
}

/** One-time gesture primer shown after the first load (re-openable from Settings > How to move). */
export default function OnboardingHints({ isNight, leaving, onDismiss }: OnboardingHintsProps) {
  const touch = useCoarsePointer();
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const muted = mutedText(isNight);

  useEffect(() => {
    buttonRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onDismiss();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onDismiss]);

  const items = touch
    ? [
        { Icon: Hand, title: "Drag with one finger", text: "to move around campus" },
        { Icon: ZoomIn, title: "Pinch", text: "to zoom in and out" },
        { Icon: Rotate3d, title: "Twist or drag with two fingers", text: "to rotate and tilt" },
        { Icon: Search, title: "Tap the search bar", text: "to find any building, canteen or hostel" },
      ]
    : [
        { Icon: Move3d, title: "Drag", text: "to move around campus (or use W A S D / arrow keys)" },
        { Icon: ZoomIn, title: "Scroll", text: "to zoom (or + and -)" },
        { Icon: Rotate3d, title: "Right-drag or Shift + drag", text: "to rotate and tilt (Q / E rotate)" },
        { Icon: Search, title: "Press / or Ctrl K", text: "to search buildings, canteens and hostels" },
      ];

  return (
    <div
      className={`${leaving ? "animate-fade-out" : "animate-fade-in"} fixed inset-0 z-40 flex items-end justify-center bg-slate-950/30 p-3 sm:items-center`}
      onPointerDown={(e) => {
        if (e.target === e.currentTarget) {
          onDismiss();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="onboarding-title"
        className={`${leaving ? "animate-panel-out" : "animate-panel-in"} glass-tilt w-full max-w-sm rounded-3xl border p-5 ${PANEL_SHADOW} ${panelCls(isNight)}`}
      >
        <h2 id="onboarding-title" className="text-lg font-semibold tracking-tight">
          Welcome to the 3D campus
        </h2>
        <p className={`mt-1 text-sm ${muted}`}>A few ways to get around:</p>
        <ul className="mt-4 space-y-3">
          {items.map(({ Icon, title, text }) => (
            <li key={title} className="flex items-start gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-brand/12">
                <Icon className={`h-5 w-5 ${isNight ? "text-brand-soft" : "text-brand"}`} aria-hidden="true" />
              </span>
              <span className="text-sm leading-snug">
                <strong className="font-semibold">{title}</strong> <span className={muted}>{text}</span>
              </span>
            </li>
          ))}
        </ul>
        <button
          ref={buttonRef}
          type="button"
          onClick={onDismiss}
          className={`mt-5 h-12 w-full rounded-2xl text-base font-semibold ${PRIMARY_BTN} ${FOCUS_RING}`}
        >
          Got it
        </button>
      </div>
    </div>
  );
}
