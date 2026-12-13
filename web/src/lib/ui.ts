"use client";

import { useSyncExternalStore } from "react";

/** Shared day/night surface styles so every panel reads the same (and passes contrast on the glass). */
export function panelCls(isNight: boolean): string {
  return isNight
    ? "border-slate-300/15 bg-slate-900 text-slate-100"
    : "border-slate-900/10 bg-white text-slate-900";
}

export function mutedText(isNight: boolean): string {
  return isNight ? "text-slate-300" : "text-slate-600";
}

export function subtleBorder(isNight: boolean): string {
  return isNight ? "border-slate-300/12" : "border-slate-900/10";
}

export function ghostBtn(isNight: boolean): string {
  return isNight
    ? "text-slate-100 hover:bg-slate-800 hover:text-white"
    : "text-slate-800 hover:bg-slate-900/6 hover:text-slate-950";
}

export function outlineBtn(isNight: boolean): string {
  return isNight
    ? "border-slate-300/20 bg-slate-800/60 text-slate-100 hover:bg-slate-800"
    : "border-slate-900/12 bg-white/70 text-slate-800 hover:bg-white";
}

export const PRIMARY_BTN =
  "bg-brand text-white hover:bg-brand-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";
export const FOCUS_RING = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";
export const PANEL_SHADOW = "shadow-[0_5px_16px_-3px_rgba(30,0,10,0.45)]";
/** Maroon stripe across the top of the panels that open over the map. */
export const PANEL_CAP = "border-t-4 border-t-brand";
/** Solid maroon surface for the toolbar and the Directions button (same by day and night). */
export const BRAND_BAR = "border-brand bg-brand text-white";
export const BRAND_BAR_BTN = "text-white hover:bg-white/15 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-white";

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
