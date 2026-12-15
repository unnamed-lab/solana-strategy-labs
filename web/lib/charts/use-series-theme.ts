"use client";

import { useEffect, useState, type RefObject } from "react";

import { seriesThemeForSurface, type SeriesTheme } from "./series-style";

/** Scoped surfaces and root theme switches must update canvas and HTML together. */
export function useSeriesTheme(host: RefObject<HTMLElement | null>): SeriesTheme {
  const [theme, setTheme] = useState<SeriesTheme>("dark");
  useEffect(() => {
    const element = host.current;
    if (element === null) return;
    const read = () => {
      const style = getComputedStyle(element);
      setTheme(seriesThemeForSurface(style.getPropertyValue("--surface").trim() || style.backgroundColor));
    };
    read();
    const observer = new MutationObserver(read);
    for (let ancestor: HTMLElement | null = element; ancestor !== null; ancestor = ancestor.parentElement) {
      observer.observe(ancestor, { attributes: true, attributeFilter: ["class", "style", "data-theme"] });
    }
    const scheme = matchMedia("(prefers-color-scheme: light)");
    scheme.addEventListener("change", read);
    return () => { observer.disconnect(); scheme.removeEventListener("change", read); };
  }, [host]);
  return theme;
}
