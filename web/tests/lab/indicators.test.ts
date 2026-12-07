import { describe, expect, it } from "vitest";

import type { ChartCandle } from "@/lib/lab/candles";
import { aggregateChartCandles } from "@/lib/lab/candles";
import { DEFAULT_TICKET, buildStrategy } from "@/lib/lab/ticket";
import {
  buildIndicatorGroups,
  extractStrategyIndicators,
  valueAt,
  type IndicatorRequest,
} from "@/lib/indicators/build";
import { adx, atr, bollinger, ema, rsi, sma, stochastic } from "@/lib/indicators/series";

const START = 1_788_220_800;

function bar(index: number, close: number, open = close): ChartCandle {
  return {
    ts: START + index * 900,
    o: open,
    h: Math.max(open, close) * 1.001,
    l: Math.min(open, close) * 0.999,
    c: close,
    v: 100,
  };
}

describe("indicator maths", () => {
  it("seeds EMA with the simple average and then applies 2/(n+1)", () => {
    // #given a linear series
    // #when a three period EMA is computed
    const values = ema([1, 2, 3, 4, 5], 3);

    // #then the seed is the mean of the first three and a line adds one per bar
    expect(values).toEqual([null, null, 2, 3, 4]);
  });

  it("returns a full length series of nulls when there is not enough history", () => {
    // #given two bars for a three period average
    // #when the average is computed
    const values = sma([1, 2], 3);

    // #then warm-up is reported as unknown, never as zero
    expect(values).toEqual([null, null]);
  });

  it("reports RSI 100 when every change is a gain and 50 when the series is flat", () => {
    // #given a rising series and a flat one
    const rising = Array.from({ length: 20 }, (_, index) => index + 1);
    const flat = new Array<number>(20).fill(5);

    // #when RSI is computed at 14
    const up = rsi(rising, 14);
    const still = rsi(flat, 14);

    // #then a one way move is fully overbought and a flat series is neutral
    expect(up[14]).toBe(100);
    expect(still[14]).toBe(50);
  });

  it("keeps ATR constant when every bar has the same range", () => {
    // #given bars whose true range is always 2
    const highs = new Array<number>(20).fill(11);
    const lows = new Array<number>(20).fill(9);
    const closes = new Array<number>(20).fill(10);

    // #when ATR is computed at 5
    const values = atr(highs, lows, closes, 5);

    // #then every defined value is the same range
    expect(values[4]).toBeCloseTo(2, 12);
    expect(values[19]).toBeCloseTo(2, 12);
  });

  it("uses the population standard deviation for Bollinger bands", () => {
    // #given three bars closing 1, 2, 3
    // #when bands are computed at period 3, two deviations
    const bands = bollinger([1, 2, 3], 3, 2);

    // #then the middle is 2 and the half width is 2 * population sigma
    const sigma = Math.sqrt(2 / 3);
    expect(bands.middle[2]).toBeCloseTo(2, 12);
    expect(bands.upper[2]).toBeCloseTo(2 + 2 * sigma, 12);
    expect(bands.lower[2]).toBeCloseTo(2 - 2 * sigma, 12);
  });

  it("reports a neutral stochastic when the window has no range", () => {
    // #given a flat window
    const highs = new Array<number>(20).fill(1);
    const lows = new Array<number>(20).fill(1);
    const closes = new Array<number>(20).fill(1);

    // #when the oscillator is computed
    const value = stochastic(highs, lows, closes, 14, 3);

    // #then a zero range is 50, not a division by zero
    expect(value.k[13]).toBe(50);
  });

  it("produces ADX at twice the period minus one", () => {
    // #given a trending series long enough for the double smoothing
    const highs = Array.from({ length: 60 }, (_, index) => 10 + index * 0.5);
    const lows = Array.from({ length: 60 }, (_, index) => 9.5 + index * 0.5);
    const closes = Array.from({ length: 60 }, (_, index) => 9.8 + index * 0.5);

    // #when ADX is computed at 14
    const values = adx(highs, lows, closes, 14);

    // #then DI starts at 14 and ADX at 27
    expect(values.plusDi[13]).toBeNull();
    expect(values.plusDi[14]).not.toBeNull();
    expect(values.adx[26]).toBeNull();
    expect(values.adx[27]).not.toBeNull();
  });
});

describe("indicator placement", () => {
  const base: ChartCandle[] = [
    bar(0, 1),
    bar(1, 2),
    bar(2, 3),
    bar(3, 4),
    bar(4, 10),
    bar(5, 10),
    bar(6, 10),
    bar(7, 10),
  ];

  const emaRequest: IndicatorRequest = {
    id: "ema|1h|period=1",
    name: "ema",
    timeframe: "1h",
    params: { period: 1 },
    source: "strategy",
    role: "entry",
    label: "EMA 1",
  };

  it("reads a coarser operand only after its bucket has closed", () => {
    // #given 15m bars folded into two hourly buckets
    const display = aggregateChartCandles(base, 3_600);

    // #when an hourly EMA is mapped onto the hourly display candles
    const [group] = buildIndicatorGroups({
      base,
      display,
      displaySeconds: 3_600,
      baseSeconds: 900,
      requests: [emaRequest],
      studies: [],
    });
    const line = group?.lines[0];

    // #then the first candle holds the first bucket's close, not the second's
    expect(display).toHaveLength(2);
    expect(line?.points.map((point) => point.value)).toEqual([4, 10]);
    expect(line?.history.map((point) => point.endTs)).toEqual([START + 3_600, START + 7_200]);
    expect(line === undefined || display[0] === undefined ? null : valueAt(line, display[0].ts, 3_600)).toBe(4);
  });

  it("does not change a candle's value when later bars are appended", () => {
    // #given the first display candle on its own
    const display = aggregateChartCandles(base, 3_600);
    const firstOnly = display.slice(0, 1);

    // #when the same request is built against only the bars up to that candle
    const [full] = buildIndicatorGroups({
      base,
      display,
      displaySeconds: 3_600,
      baseSeconds: 900,
      requests: [emaRequest],
      studies: [],
    });
    const [partial] = buildIndicatorGroups({
      base: base.slice(0, 4),
      display: firstOnly,
      displaySeconds: 3_600,
      baseSeconds: 900,
      requests: [emaRequest],
      studies: [],
    });

    // #then the overlapping point is identical
    expect(full?.lines[0]?.points[0]?.value).toBe(partial?.lines[0]?.points[0]?.value);
  });

  it("refuses a timeframe finer than the stored base series", () => {
    // #given a request for 5m data over 15m bars
    const request: IndicatorRequest = { ...emaRequest, timeframe: "5m" };

    // #when the groups are built
    const [group] = buildIndicatorGroups({
      base,
      display: aggregateChartCandles(base, 900),
      displaySeconds: 900,
      baseSeconds: 900,
      requests: [request],
      studies: [],
    });

    // #then it is reported as not drawable rather than fabricated
    expect(group?.unavailable).toContain("No 5m bars");
    expect(group?.lines).toHaveLength(0);
  });
});

describe("strategy extraction", () => {
  it("reads the ticket's two EMAs, its RSI exit and its ATR stop", () => {
    // #given the default ticket
    const strategy = buildStrategy(DEFAULT_TICKET);

    // #when indicators are extracted from the strategy document
    const requests = extractStrategyIndicators(strategy);
    const labels = requests.map((request) => `${request.label}@${request.timeframe}:${request.role}`);

    // #then every rule the ticket describes is present, once
    expect(labels).toContain("EMA 20@1h:entry");
    expect(labels).toContain("EMA 50@1h:entry");
    expect(labels).toContain("RSI 14@15m:exit");
    expect(labels).toContain("ATR 14@15m:stop");
    expect(new Set(labels).size).toBe(labels.length);
  });
});
