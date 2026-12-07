import { describe, expect, it } from "vitest";

import {
  aggregateCandles,
  canDeriveTimeframe,
  seriesStats,
  snapToBucket,
} from "@/lib/lab/candles";
import type { CandleRow } from "@/lib/contract";

const START = 1_788_220_800; // 2026-09-01T00:00:00Z, a 15m boundary.

function row(index: number, o: number, h: number, l: number, c: number, v = 10): CandleRow {
  return { ts: START + index * 900, o, h, l, c, v, flags: 0 };
}

describe("aggregateCandles", () => {
  it("folds four 15m bars into one 1h bar on the epoch boundary", () => {
    // #given
    const rows = [row(0, 1, 2, 0.5, 1.5, 10), row(1, 1.5, 3, 1.4, 2, 20), row(2, 2, 2.5, 1.8, 2.1, 30), row(3, 2.1, 2.2, 1, 1.2, 40)];

    // #when
    const result = aggregateCandles(rows, 3_600);

    // #then
    expect(result).toHaveLength(1);
    expect(result[0]).toEqual({ ts: START, o: 1, h: 3, l: 0.5, c: 1.2, v: 100 });
  });

  it("keeps two separate hours apart and sorts by time", () => {
    // #given
    const rows = [row(8, 2, 2, 2, 2), row(4, 1, 1, 1, 1)];

    // #when
    const result = aggregateCandles(rows, 3_600);

    // #then
    expect(result.map((candle) => candle.ts)).toEqual([START + 3_600, START + 7_200]);
  });

  it("returns nothing for an empty series", () => {
    expect(aggregateCandles([], 3_600)).toEqual([]);
  });
});

describe("snapToBucket", () => {
  it("maps a trade timestamp to the candle that contains it", () => {
    // #given
    const tradeTs = START + 30 * 900 + 120;

    // #when
    const snapped = snapToBucket(tradeTs, 3_600);

    // #then
    expect(snapped).toBe(START + 7 * 3_600);
  });
});

describe("seriesStats", () => {
  it("reports the last close, the 24h change and the 24h volume", () => {
    // #given: 97 bars of 15m, so the 24h window holds the last 96.
    const rows = Array.from({ length: 97 }, (_, index) => row(index, 1, 1, 1, index === 96 ? 2 : 1, 1));

    // #when
    const stats = seriesStats(rows);

    // #then
    expect(stats).not.toBeNull();
    expect(stats?.last).toBe(2);
    expect(stats?.lastTs).toBe(START + 96 * 900);
    expect(stats?.change24h).toBeCloseTo(1, 10);
    expect(stats?.volume24h).toBe(96);
    expect(stats?.bars).toBe(97);
  });

  it("says nothing about a 24h change when the series is shorter than a day", () => {
    // #given
    const rows = [row(0, 1, 1, 1, 1), row(1, 1, 1, 1, 1.1)];

    // #when
    const stats = seriesStats(rows);

    // #then
    expect(stats?.change24h).toBeNull();
    expect(stats?.volume24h).toBe(20);
  });

  it("returns null for an empty series rather than a zero price", () => {
    expect(seriesStats([])).toBeNull();
  });
});

describe("canDeriveTimeframe", () => {
  it("refuses a timeframe finer than the stored series", () => {
    expect(canDeriveTimeframe("15m", 900)).toBe(true);
    expect(canDeriveTimeframe("1h", 900)).toBe(true);
    expect(canDeriveTimeframe("15m", 3_600)).toBe(false);
  });
});
