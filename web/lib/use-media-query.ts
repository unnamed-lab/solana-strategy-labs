"use client";

import { useEffect, useState } from "react";

/**
 * A viewport test that starts false on the server and settles on the client.
 *
 * It is used for behaviour, never for layout: the markup stays the same at every
 * width, so there is no hydration mismatch to fix.
 */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(false);

  useEffect(() => {
    const list = window.matchMedia(query);
    setMatches(list.matches);
    function onChange(event: MediaQueryListEvent) {
      setMatches(event.matches);
    }
    list.addEventListener("change", onChange);
    return () => list.removeEventListener("change", onChange);
  }, [query]);

  return matches;
}
