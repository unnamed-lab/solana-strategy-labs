import { describe, expect, it } from "vitest";

import type { CandleRow, EquityPoint } from "@/lib/contract";
import {
  aggregateCandles,
  mergeCandleRows,
  normaliseCandles,
} from "@/lib/lab/candles";
import {
  canDeriveTimeframe,
  deriveTimeframes,
  desiredWindowBars,
  initialTimeframe,
  secondsOfTimeframeLabel,
  targetVisibleBars,
} from "@/lib/lab/timeframes";
import { equityRanges } from "@/lib/lab/equity";

const START = 1_788_220_800;

function row(index: number, close = 1, overrides: Partial<CandleRow> = {}): CandleRow {
  return {
    ts: START + index * 900,
    o: close,
    h: close,
    l: close,
    c: close,
    v: 10,
    flags: 0,
    ...overrides,
  };
}

describe("normaliseCandles", () => {
  it("drops a bar whose own fields cannot describe a candle", () => {
    // #given one consistent bar and one whose high is below its open
    const rows = [row(0, 1), row(1, 1, { o: 2, h: 1, l: 0.5, c: 2 })];

    // #when the series is normalised
    const result = normaliseCandles(rows);

    // #then the impossible bar is counted and excluded, never repaired
    expect(result.candles).toHaveLength(1);
    expect(result.dropped).toBe(1);
  });

  it("keeps the last statement about a duplicated timestamp and sorts", () => {
    // #given two bars at the same time, written out of order
    const rows = [row(2, 3), row(0, 1), row(2, 4)];

    // #when the series is normalised
    const result = normaliseCandles(rows);

    // #then the newer row wins and the series ascends
    expect(result.duplicates).toBe(1);
    expect(result.candles.map((candle) => candle.ts)).toEqual([START, START + 1_800]);
    expect(result.candles[1]?.c).toBe(4);
  });

  it("drops non-finite prices and negative volume", () => {
    // #given a bar with an infinite high and one with negative volume
    const rows = [
      row(0, 1, { h: Number.POSITIVE_INFINITY }),
      row(1, 1, { v: -1 }),
      row(2, 1),
    ];

    // #when normalised
    const result = normaliseCandles(rows);

    // #then only the honest bar survives
    expect(result.candles).toHaveLength(1);
    expect(result.dropped).toBe(2);
  });
});

describe("aggregateCandles", () => {
  it("folds on epoch boundaries and keeps the volume total", () => {
    // #given four 15m bars inside one hour
    const rows = [
      row(0, 1, { h: 2, l: 0.5, v: 10 }),
      row(1, 2, { h: 3, l: 1, v: 20 }),
      row(2, 3, { h: 4, l: 2, v: 30 }),
      row(3, 4, { h: 5, l: 3, v: 40 }),
    ];

    // #when folded to an hour
    const [candle] = aggregateCandles(rows, 3_600);

    // #then open is first, close is last, high and low are extremes, volume sums
    expect(candle).toEqual({ ts: START, o: 1, h: 5, l: 0.5, c: 4, v: 100 });
  });
});

describe("mergeCandleRows", () => {
  it("prepends older bars without duplicating the overlap", () => {
    // #given a held window and an older page that shares one bar
    const held = [row(2, 3), row(3, 4)];
    const older = [row(0, 1), row(1, 2), row(2, 99)];

    // #when merged
    const result = mergeCandleRows(held, older);

    // #then the union is sorted, the duplicate is counted as known and the newer row wins
    expect(result.candles).toHaveLength(4);
    expect(result.added).toBe(2);
    expect(result.candles.map((candle) => candle.ts)).toEqual([
      START,
      START + 900,
      START + 1_800,
      START + 2_700,
    ]);
    expect(result.candles[2]?.c).toBe(99);
  });
});

describe("timeframes", () => {
  it("parses the labels the cache and the DSL use", () => {
    expect(secondsOfTimeframeLabel("15m")).toBe(900);
    expect(secondsOfTimeframeLabel("2h")).toBe(7_200);
    expect(secondsOfTimeframeLabel("1d")).toBe(86_400);
    expect(secondsOfTimeframeLabel("1w")).toBeNull();
  });

  it("offers only intervals the stored series can derive", () => {
    // #given a 15m base series
    const derived = deriveTimeframes(900);

    // #then minutes below 15 are absent and hours are present
    expect(derived).not.toContain("5m");
    expect(derived).toContain("15m");
    expect(derived).toContain("1h");
    expect(derived).toContain("1d");
    expect(canDeriveTimeframe("5m", 900)).toBe(false);
    expect(canDeriveTimeframe("1h", 900)).toBe(true);
  });

  it("caps legacy finer-source windows while selected daily reads stay bounded", () => {
    // #given a 15m base series
    // #when a daily window is planned
    const daily = desiredWindowBars("1d", 900);
    const intraday = desiredWindowBars("15m", 900);

    // #then the legacy plan is capped; selected-interval requests need no 96x expansion
    expect(daily).toBe(Math.min(20_000, Math.ceil(targetVisibleBars("1d") * 96 * 1.3)));
    expect(daily).toBeLessThanOrEqual(20_000);
    expect(intraday).toBeGreaterThanOrEqual(240);
    expect(desiredWindowBars("1d", 86_400)).toBe(intraday);
  });

  it("opens on the default interval when the base series supports it", () => {
    // #given a 15m and a 5m base series
    // #then both open on 15m, which each can derive
    expect(initialTimeframe(900)).toBe("15m");
    expect(initialTimeframe(300)).toBe("15m");
    // #and a base coarser than 15m falls back to the smallest interval it has
    expect(initialTimeframe(3_600)).toBe("1h");
  });
});

function point(ts: number, equity = 10_000): EquityPoint {
  return { ts, cash_usd: equity, position_usd: 0, equity_usd: equity };
}

describe("equityRanges", () => {
  it("offers only windows the run is longer than", () => {
    // #given a five day run
    const equity = [point(START), point(START + 5 * 86_400)];

    // #when ranges are built
    const ranges = equityRanges({ equity, startTs: START, endTs: START + 5 * 86_400 });

    // #then All and 1D are offered, and 1W and 1M are not
    expect(ranges.map((range) => range.id)).toEqual(["all", "1d"]);
    expect(ranges[1]?.from).toBe(START + 4 * 86_400);
  });

  it("adds the split segments after the windows", () => {
    // #given a forty day run with three segments
    const end = START + 40 * 86_400;
    const equity = [point(START), point(end)];

    // #when ranges are built
    const ranges = equityRanges({
      equity,
      startTs: START,
      endTs: end,
      segments: [
        { name: "train", start_ts: START, end_ts: START + 100 },
        { name: "validation", start_ts: START + 100, end_ts: START + 200 },
        { name: "outOfSample", start_ts: START + 200, end_ts: end },
      ],
    });

    // #then every window and every segment is selectable
    expect(ranges.map((range) => range.id)).toEqual(["all", "1d", "1w", "1m", "train", "validation", "outOfSample"]);
  });

  it("falls back to the run window when there are no equity points", () => {
    // #given a run with no marked points
    // #when ranges are built
    const ranges = equityRanges({ equity: [], startTs: START, endTs: START + 3_600 });

    // #then All still describes the run's own window
    expect(ranges).toEqual([{ id: "all", label: "All", from: START, to: START + 3_600 }]);
  });
});
