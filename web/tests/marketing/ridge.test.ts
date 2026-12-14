import { describe, expect, it } from "vitest";

import { buildMarketRidgePath } from "@/lib/marketing/market-ridge";

describe("cached market close ridge", () => {
  it("normalises real closes to the available chart height", () => {
    // #given three verified hourly closes with equal time spacing
    const bars = [
      { ts: 3_600, c: 2 },
      { ts: 7_200, c: 3 },
      { ts: 10_800, c: 4 },
    ];

    // #when the market backdrop is composed
    const path = buildMarketRidgePath(bars, 3_600);

    // #then its endpoints preserve the actual ordering without adding prices
    expect(path).toBe("M0.00 116.00 L500.00 60.00 L1000.00 4.00");
  });

  it("starts a new path rather than drawing across a missing candle interval", () => {
    // #given a two-hour hole in a one-hour series
    const bars = [
      { ts: 0, c: 1 },
      { ts: 3_600, c: 2 },
      { ts: 10_800, c: 3 },
    ];

    // #when the curve is generated
    const path = buildMarketRidgePath(bars, 3_600);

    // #then the missing interval remains a visible break in the drawing
    expect(path).toBe("M0.00 116.00 L333.33 60.00 M1000.00 4.00");
  });

  it("has no drawable ridge before two closes exist", () => {
    // #given an empty or single-bar cache response
    // #when the decorative-but-data-derived curve is requested
    // #then no fabricated segment is returned
    expect(buildMarketRidgePath([], 3_600)).toBe("");
    expect(buildMarketRidgePath([{ ts: 3_600, c: 1 }], 3_600)).toBe("");
  });
});
