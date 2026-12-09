import { describe, expect, it } from "vitest";

import goldenRaw from "../fixtures/indicator-golden.json";
import { computeIndicator, isIndicatorName, type IndicatorName } from "@/lib/indicators/catalogue";
import type { ChartCandle } from "@/lib/lab/candles";

/**
 * The chart computes indicators in TypeScript; the engine computes them in
 * Python. This test is the contract between the two: every registered indicator
 * is compared, value by value, against output the real registry produced.
 */

interface GoldenCase {
  series: string;
  name: string;
  params: Record<string, number>;
  outputs: Record<string, Array<number | null>>;
}

const golden = goldenRaw as unknown as {
  series: Record<string, number[][]>;
  cases: GoldenCase[];
};

function barsFor(name: string): ChartCandle[] {
  const rows = golden.series[name];
  if (rows === undefined) throw new Error(`golden series ${name} is missing`);
  return rows.map((row) => {
    const [ts, o, h, l, c, v] = row as [number, number, number, number, number, number];
    return { ts, o, h, l, c, v };
  });
}

function closeEnough(actual: number, expected: number): boolean {
  const tolerance = Math.max(1e-9, Math.abs(expected) * 1e-9);
  return Math.abs(actual - expected) <= tolerance;
}

describe("indicator parity with the Python registry", () => {
  it("has a case for every registered design the chart draws", () => {
    // #given the golden file
    const names = new Set(golden.cases.map((item) => item.name));

    // #then every chart indicator is pinned by at least one case
    for (const name of [
      "sma",
      "ema",
      "rsi",
      "atr",
      "bbands",
      "donchian",
      "macd",
      "stoch",
      "adx",
      "volSma",
      "vwap",
      "returns",
      "bollinger_pos",
      "volume_spike",
      "ema_slope",
      "ema_cross",
    ]) {
      expect(names.has(name)).toBe(true);
    }
  });

  for (const item of golden.cases) {
    it(`matches ${item.name} on the ${item.series} series`, () => {
      // #given the same bars and parameters the engine used
      if (!isIndicatorName(item.name)) throw new Error(`unknown indicator ${item.name}`);
      const bars = barsFor(item.series);

      // #when the chart computes the same indicator
      const actual = computeIndicator(item.name as IndicatorName, bars, item.params);

      // #then every declared output matches, including its warm-up shape
      expect(Object.keys(actual).sort()).toEqual(Object.keys(item.outputs).sort());
      for (const [key, expected] of Object.entries(item.outputs)) {
        const got = actual[key];
        expect(got, `${item.name}.${key} is missing`).toBeDefined();
        expect(got?.length).toBe(expected.length);

        for (let index = 0; index < expected.length; index += 1) {
          const wanted = expected[index];
          const value = got?.[index];
          if (wanted === null || wanted === undefined) {
            expect(value, `${item.name}.${key}[${index}] should be warm-up`).toBeNull();
            continue;
          }
          expect(value, `${item.name}.${key}[${index}] should be defined`).not.toBeNull();
          if (value === null || value === undefined) continue;
          expect(
            closeEnough(value, wanted),
            `${item.name}.${key}[${index}]: ${value} against ${wanted}`,
          ).toBe(true);
        }
      }
    });
  }
});
