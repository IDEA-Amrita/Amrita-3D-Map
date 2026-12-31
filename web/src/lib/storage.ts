/**
 * Small, failure-tolerant wrappers around localStorage.
 *
 * Browser storage belongs to one viewer in one browser, can be empty, and throws in some contexts
 * (private mode, sandboxed iframes, quota). Every read/write is guarded so the map never breaks.
 */

import { useCallback, useSyncExternalStore } from "react";

const PREFIX = "amrita3d.";
const listeners = new Set<() => void>();
const cache = new Map<string, unknown>();

function notify() {
  listeners.forEach((l) => l());
}

export function isBoolean(value: unknown): value is boolean {
  return typeof value === "boolean";
}

export function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

export function isOneOf<const T extends readonly string[]>(allowed: T): (value: unknown) => value is T[number] {
  return (value: unknown): value is T[number] =>
    typeof value === "string" && (allowed as readonly string[]).includes(value);
}

export function readStored<T>(
  key: string,
  fallback: T,
  validate?: (value: unknown) => value is T,
): T {
  if (typeof window === "undefined") {
    return fallback;
  }
  if (cache.has(key)) {
    const cached = cache.get(key);
    return !validate || validate(cached) ? (cached as T) : fallback;
  }
  let value = fallback;
  try {
    const raw = window.localStorage.getItem(PREFIX + key);
    if (raw !== null) {
      const parsed: unknown = JSON.parse(raw);
      value = !validate || validate(parsed) ? (parsed as T) : fallback;
    }
  } catch {
    value = fallback;
  }
  cache.set(key, value);
  return value;
}

export function writeStored<T>(key: string, value: T): void {
  cache.set(key, value);
  try {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(PREFIX + key, JSON.stringify(value));
    }
  } catch {
    // Storage unavailable: keep the in-memory value for this session only.
  }
  notify();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (typeof window === "undefined") {
    return () => listeners.delete(listener);
  }
  const onStorage = (e: StorageEvent) => {
    if (e.key === null || e.key.startsWith(PREFIX)) {
      cache.clear();
      listener();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** React hook: a persisted value with a setter; SSR-safe (server snapshot = fallback). */
export function useStoredValue<T>(
  key: string,
  fallback: T,
  validate?: (value: unknown) => value is T,
): [T, (next: T) => void] {
  const value = useSyncExternalStore(
    subscribe,
    () => readStored<T>(key, fallback, validate),
    () => fallback,
  );
  const set = useCallback((next: T) => writeStored(key, next), [key]);
  return [value, set];
}

export const RECENT_KEY = "recentPlaces";
export const SAVED_KEY = "savedPlaces";
export const ONBOARDING_KEY = "onboardingSeen.v1";
export const TEXT_SCALE_KEY = "textScale";
export const GRAPHICS_QUALITY_KEY = "graphicsQuality";
export const TIME_PRESET_KEY = "timePreset";
export const IST_MINUTES_KEY = "istMinutes";
export const FOG_ENABLED_KEY = "fogEnabled";
export const SHADOWS_ENABLED_KEY = "shadowsEnabled";
export const PERFORMANCE_MODE_KEY = "performanceMode";

export const MAX_RECENT = 6;

export function pushRecent(list: string[], id: string): string[] {
  return [id, ...list.filter((x) => x !== id)].slice(0, MAX_RECENT);
}

export function toggleSaved(list: string[], id: string): string[] {
  return list.includes(id) ? list.filter((x) => x !== id) : [id, ...list].slice(0, 24);
}
