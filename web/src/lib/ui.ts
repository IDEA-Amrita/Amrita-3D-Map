"use client";

import { useSyncExternalStore } from "react";

/** Shared day/night glass surfaces so every panel reads the same (see .glass-day / .glass-night in globals.css). */
export function panelCls(isNight: boolean): string {
  return isNight ? "glass-night text-slate-100" : "glass-day text-slate-900";
}

export function mutedText(isNight: boolean): string {
  return isNight ? "text-slate-300" : "text-slate-600";
}

export function subtleBorder(isNight: boolean): string {
  return isNight ? "border-white/10" : "border-slate-900/8";
}

export function ghostBtn(isNight: boolean): string {
  return isNight
    ? "hover-red-soft text-slate-100"
    : "hover-red-soft text-slate-800";
}

export function outlineBtn(isNight: boolean): string {
  return isNight
    ? "lift hover-red border-white/15 bg-white/6 text-slate-100"
    : "lift hover-red border-slate-900/10 bg-white/60 text-slate-800 shadow-[0_1px_2px_rgba(30,0,10,0.06)]";
}

export const PRIMARY_BTN =
  "lift brand-fill text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";
export const FOCUS_RING = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";
/** Layered depth: lit top edge, a tight contact shadow and a wide soft one. */
export const PANEL_SHADOW =
  "shadow-[inset_0_1px_0_0_rgba(255,255,255,0.6),inset_0_-1px_0_0_rgba(30,0,10,0.06),0_1px_2px_0_rgba(30,0,10,0.18),0_16px_36px_-10px_rgba(30,0,10,0.46),0_6px_28px_-8px_rgba(142,18,56,0.2)]";
/** Maroon stripe across the top of the panels that open over the map. */
export const PANEL_CAP = "border-t-[3px] border-t-brand";
/** Maroon glass for the toolbar and the Directions button (same by day and night). */
export const BRAND_BAR = "brand-glass border text-white";
export const BRAND_BAR_BTN =
  "lift hover-red text-white focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-white";

function subscribeMedia(query: string) {
  return (cb: () => void) => {
    if (typeof window === "undefined") {
      return () => undefined;
    }
    const mql = window.matchMedia(query);
    mql.addEventListener("change", cb);
    return () => mql.removeEventListener("change", cb);
  };
}

const subscribers = new Map<string, (cb: () => void) => () => void>();

export function useMediaQuery(query: string, serverValue = false): boolean {
  let subscribe = subscribers.get(query);
  if (!subscribe) {
    subscribe = subscribeMedia(query);
    subscribers.set(query, subscribe);
  }
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(query).matches,
    () => serverValue,
  );
}

/** Phones and small tablets in portrait: bottom sheets instead of floating cards. */
export function useIsMobile(): boolean {
  return useMediaQuery("(max-width: 767px)");
}

export function useReducedMotion(): boolean {
  return useMediaQuery("(prefers-reduced-motion: reduce)");
}

export function useCoarsePointer(): boolean {
  return useMediaQuery("(pointer: coarse)");
}
