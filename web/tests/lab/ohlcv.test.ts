import { describe, expect, it } from "vitest";

import type { ChartCandle } from "@/lib/lab/candles";
import { formatSignedChange, readCandle } from "@/lib/lab/ohlcv";

const candle: ChartCandle = { ts: 1_767_225_600, o: 1.3612, h: 1.3677, l: 1.3557, c: 1.3623, v: 143_000 };

describe("readCandle", () => {
  it("reads every field of the selected candle", () => {
    // #given a stored candle
    // #when it is read for display
    const readout = readCandle(candle);

    // #then the readout carries the same values
    expect(readout).toMatchObject({
      ts: candle.ts,
      open: 1.3612,
      high: 1.3677,
      low: 1.3557,
      close: 1.3623,
      volume: 143_000,
    });
  });

  it("treats a close above the open as up and reports the change", () => {
    // #given a candle that closed above its open
    // #when it is read
    const readout = readCandle(candle);

    // #then the change is positive and the direction is up
    expect(readout?.up).toBe(true);
    expect(readout?.change).toBeCloseTo(0.0011, 10);
    expect(readout?.changeFraction).toBeCloseTo(0.0011 / 1.3612, 10);
  });

  it("treats a close below the open as down", () => {
    // #given a candle that closed below its open
    const falling = { ...candle, c: 1.35 };

    // #when it is read
    const readout = readCandle(falling);

    // #then the direction is down and the change is negative
    expect(readout?.up).toBe(false);
    expect(readout?.change).toBeLessThan(0);
  });

  it("returns null for an absent candle", () => {
    // #given no candle
    // #when it is read
    // #then there is nothing to display
    expect(readCandle(null)).toBeNull();
  });

  it("reports no percentage when the open is zero", () => {
    // #given a bar with a zero open
    const zero = { ...candle, o: 0 };

    // #when it is read
    const readout = readCandle(zero);

    // #then the fraction is absent rather than infinite
    expect(readout?.changeFraction).toBeNull();
  });
});

describe("formatSignedChange", () => {
  it("keeps the sign on a rising change", () => {
    expect(formatSignedChange(0.0011, 1.3612)).toBe("+0.0011");
  });

  it("uses a true minus on a falling change", () => {
    expect(formatSignedChange(-0.5, 1.36)).toBe("\u22120.5000");
  });

  it("prints no sign for no change", () => {
    expect(formatSignedChange(0, 1)).toBe("0.0000");
  });

  it("uses the reference price for precision, not the change", () => {
    // #given a small change on a sub-dollar asset
    // #when it is formatted
    // #then six decimals are used even though the change is tiny
    expect(formatSignedChange(0.000011, 0.0012)).toBe("+0.000011");
  });
});
