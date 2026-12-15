import type { IChartApi } from "lightweight-charts";

const FALLBACK_FAMILY = "Arial, sans-serif";

export function bindChartTypography(chart: Pick<IChartApi, "applyOptions">, host: HTMLElement): () => void {
  const family = getComputedStyle(host).getPropertyValue("--font-data").trim() || FALLBACK_FAMILY;
  const [primary, ...fallbacks] = family.split(",");
  const font = `500 12px ${primary}`;
  let active = true;

  if (document.fonts.check(font)) {
    chart.applyOptions({ layout: { fontFamily: family } });
  } else {
    // A new family invalidates the canvas text-width cache after a cold load.
    const fallback = fallbacks.join(",").trim() || FALLBACK_FAMILY;
    chart.applyOptions({ layout: { fontFamily: fallback } });
    void document.fonts.load(font, "0123456789 $£€−%↑↓").then(
      () => { if (active) chart.applyOptions({ layout: { fontFamily: family } }); },
      // Failed delivery leaves the adjusted fallback in place. Do not catch
      // chart rendering errors as if they were font delivery failures.
      () => undefined,
    );
  }

  return () => { active = false; };
}
