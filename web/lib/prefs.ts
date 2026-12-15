"use client";

import { useCallback, useSyncExternalStore } from "react";

/*
 * Browser preferences. Everything here is a real setting: each key is read back
 * by the screen that owns the behaviour, so the Settings page never offers a
 * control that changes nothing.
 *
 * State lives in localStorage, so the store is read through
 * `useSyncExternalStore` rather than copied into React state inside an effect.
 * That keeps the server render on the fallback, hydrates without a mismatch and
 * lets a write in one component update every reader.
 */

export const PAGE_SIZE_KEY = "sl:page-size";
export const REDUCE_MOTION_KEY = "sl:reduce-motion";
export const WORKSPACE_NAME_KEY = "sl:workspace-name";
export const PINNED_POOLS_KEY = "sl:pinned-pools";
export const ARCHIVED_STRATEGIES_KEY = "sl:archived-strategies";
export const WATCHLIST_KEY = "sl:watchlist";
export const CHART_STUDIES_KEY = "sl:chart-studies";
export const OHLCV_DENSITY_KEY = "sl:ohlcv-density";
export const SIDEBAR_COLLAPSED_KEY = "sl:sidebar-collapsed";
export const GUIDE_KEY = "sl:quick-guide-v1";

export const PREFERENCE_KEYS = [
  PAGE_SIZE_KEY,
  REDUCE_MOTION_KEY,
  WORKSPACE_NAME_KEY,
  PINNED_POOLS_KEY,
  ARCHIVED_STRATEGIES_KEY,
  WATCHLIST_KEY,
  CHART_STUDIES_KEY,
  OHLCV_DENSITY_KEY,
  SIDEBAR_COLLAPSED_KEY,
  GUIDE_KEY,
] as const;

const listeners = new Set<() => void>();
let revision = 0;

function emit(): void {
  revision += 1;
  for (const listener of listeners) listener();
}

function subscribeStorage(onChange: () => void): () => void {
  const relay = () => {
    revision += 1;
    onChange();
  };
  listeners.add(onChange);
  window.addEventListener("storage", relay);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", relay);
  };
}

function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function readPreference(key: string, fallback: string): string {
  const store = storage();
  if (store === null) return fallback;
  try {
    return store.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

/** A stored JSON string list, with a malformed value treated as empty. */
export function parseStringList(raw: string): string[] {
  if (raw === "") return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

export function writePreference(key: string, value: string): void {
  const store = storage();
  if (store === null) return;
  try {
    store.setItem(key, value);
    emit();
  } catch {
    /* Storage can be full or blocked. The screen keeps working with the value it holds. */
  }
}

/** All `sl:` keys, for the export and import actions on the Settings screen. */
export function exportPreferences(): Record<string, string> {
  const store = storage();
  if (store === null) return {};
  const out: Record<string, string> = {};
  for (let index = 0; index < store.length; index += 1) {
    const key = store.key(index);
    if (key === null || !key.startsWith("sl:")) continue;
    const value = store.getItem(key);
    if (value !== null) out[key] = value;
  }
  return out;
}

export function clearPreferences(): number {
  const store = storage();
  if (store === null) return 0;
  const keys: string[] = [];
  for (let index = 0; index < store.length; index += 1) {
    const key = store.key(index);
    if (key !== null && key.startsWith("sl:")) keys.push(key);
  }
  for (const key of keys) store.removeItem(key);
  if (keys.length > 0) emit();
  return keys.length;
}

/** Applies the stored motion preference to the document root. */
export function applyMotionPreference(reduced: boolean): void {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("reduce-motion", reduced);
}

export function usePreference(
  key: string,
  fallback: string,
): readonly [string, (next: string) => void] {
  const value = useSyncExternalStore(
    subscribeStorage,
    () => readPreference(key, fallback),
    () => fallback,
  );

  const set = useCallback(
    (next: string) => {
      writePreference(key, next);
    },
    [key],
  );

  return [value, set] as const;
}

/**
 * A counter that changes whenever any preference is written, imported or
 * cleared. Screens that read several keys at once use it to recompute a derived
 * snapshot in render rather than mirroring storage into state.
 */
export function usePreferenceRevision(): number {
  return useSyncExternalStore(
    subscribeStorage,
    () => revision,
    () => 0,
  );
}
