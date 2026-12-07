"use client";

import { useEffect } from "react";

import { REDUCE_MOTION_KEY, applyMotionPreference, readPreference } from "@/lib/prefs";

/**
 * Applies stored preferences that belong to the document rather than to one
 * screen. Mounted once in the shell so a preference survives navigation.
 */
export function PreferencesBridge() {
  useEffect(() => {
    applyMotionPreference(readPreference(REDUCE_MOTION_KEY, "false") === "true");
  }, []);

  return null;
}
