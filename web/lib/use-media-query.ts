"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * A viewport test that starts false on the server and settles on the client.
 *
 * It is used for behaviour, never for layout: the markup stays the same at every
 * width, so there is no hydration mismatch to fix.
 */
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback((notify: () => void) => {
    const list = window.matchMedia(query);
    list.addEventListener("change", notify);
    return () => list.removeEventListener("change", notify);
  }, [query]);
  const getSnapshot = useCallback(() => window.matchMedia(query).matches, [query]);

  return useSyncExternalStore(subscribe, getSnapshot, () => false);
}
