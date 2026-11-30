"use client";

import { useSyncExternalStore } from "react";

/** Shared day/night surface styles so every panel reads the same (and passes contrast on the glass). */
export function panelCls(isNight: boolean): string {
  return isNight
    ? "border-slate-300/15 bg-slate-900/92 text-slate-100"
    : "border-slate-900/12 bg-[#FAFBF9]/95 text-slate-900";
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

export const ACCENT = "#1D5C63";
export const PRIMARY_BTN =
  "bg-[#1D5C63] text-white hover:bg-[#174B51] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D5C63]";
export const FOCUS_RING = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D5C63]";
export const PANEL_SHADOW = "shadow-[0_14px_38px_-10px_rgba(15,23,42,0.28)]";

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
