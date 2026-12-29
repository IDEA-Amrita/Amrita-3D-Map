"use client";

import { useCallback, useSyncExternalStore } from "react";
import type { StudentProfile } from "@/types/aiTrip";

export const STUDENT_PROFILE_KEY = "campusStudentProfile.v1";

export const DEFAULT_STUDENT_PROFILE: StudentProfile = {
  myHostelId: null,
  myBlockId: null,
  favoriteCanteenId: null,
};

const PROFILE_EVENT = "campus-student-profile-change";

let cachedRaw: string | null | undefined;
let cachedSnapshot: StudentProfile = DEFAULT_STUDENT_PROFILE;

function normalizeNullableString(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0 ? value.trim() : null;
}

function parseProfile(raw: string | null): StudentProfile {
  if (!raw) {
    return DEFAULT_STUDENT_PROFILE;
  }
  try {
    const parsed = JSON.parse(raw) as Record<string, unknown>;
    return {
      myHostelId: normalizeNullableString(parsed.myHostelId),
      myBlockId: normalizeNullableString(parsed.myBlockId),
      favoriteCanteenId: normalizeNullableString(parsed.favoriteCanteenId),
    };
  } catch {
    return DEFAULT_STUDENT_PROFILE;
  }
}

function getRawStorage(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.localStorage.getItem(STUDENT_PROFILE_KEY);
  } catch {
    return null;
  }
}

/**
 * Safely read the viewer's on-device student profile (`localStorage`).
 * Never throws in SSR, tests, or private browsing.
 */
export function readStudentProfile(): StudentProfile {
  const raw = getRawStorage();
  if (raw === cachedRaw) {
    return cachedSnapshot;
  }
  cachedRaw = raw;
  cachedSnapshot = parseProfile(raw);
  return cachedSnapshot;
}

function notifyProfileChange() {
  if (typeof window === "undefined") {
    return;
  }
  window.dispatchEvent(new CustomEvent(PROFILE_EVENT));
}

export function saveStudentProfile(patch: Partial<StudentProfile>): StudentProfile {
  const current = readStudentProfile();
  const next: StudentProfile = {
    myHostelId: patch.myHostelId !== undefined ? normalizeNullableString(patch.myHostelId) : current.myHostelId,
    myBlockId: patch.myBlockId !== undefined ? normalizeNullableString(patch.myBlockId) : current.myBlockId,
    favoriteCanteenId:
      patch.favoriteCanteenId !== undefined
        ? normalizeNullableString(patch.favoriteCanteenId)
        : current.favoriteCanteenId,
  };
  const serialized = JSON.stringify(next);
  cachedRaw = serialized;
  cachedSnapshot = next;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(STUDENT_PROFILE_KEY, serialized);
    } catch {
      // Ignore quota / privacy errors; in-memory snapshot stays updated for this session.
    }
    notifyProfileChange();
  }
  return next;
}

export function clearStudentProfile(): StudentProfile {
  cachedRaw = null;
  cachedSnapshot = DEFAULT_STUDENT_PROFILE;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(STUDENT_PROFILE_KEY);
    } catch {
      // Ignore storage errors.
    }
    notifyProfileChange();
  }
  return DEFAULT_STUDENT_PROFILE;
}

function subscribeProfile(callback: () => void): () => void {
  if (typeof window === "undefined") {
    return () => undefined;
  }
  const onStorage = (e: StorageEvent) => {
    if (e.key === null || e.key === STUDENT_PROFILE_KEY) {
      cachedRaw = undefined;
      callback();
    }
  };
  const onCustom = () => callback();
  window.addEventListener("storage", onStorage);
  window.addEventListener(PROFILE_EVENT, onCustom);
  return () => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(PROFILE_EVENT, onCustom);
  };
}

function getServerSnapshot(): StudentProfile {
  return DEFAULT_STUDENT_PROFILE;
}

/**
 * React 19 hook for reactive, SSR-safe access to the student's on-device profile.
 */
export function useStudentProfile(): {
  profile: StudentProfile;
  updateProfile: (patch: Partial<StudentProfile>) => StudentProfile;
  clearProfile: () => StudentProfile;
} {
  const profile = useSyncExternalStore(subscribeProfile, readStudentProfile, getServerSnapshot);
  const updateProfile = useCallback((patch: Partial<StudentProfile>) => saveStudentProfile(patch), []);
  const clearProfile = useCallback(() => clearStudentProfile(), []);
  return { profile, updateProfile, clearProfile };
}
