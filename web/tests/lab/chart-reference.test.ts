import { describe, expect, it } from "vitest";

import { oscillatorGuides, tooltipPosition } from "@/lib/charts/presentation";
import { buildIndicatorGroups, studyRequest } from "@/lib/indicators/build";
import { readCandle } from "@/lib/lab/ohlcv";

describe("shared chart presentation", () => {
  it("retains missing volume rather than turning it into trading activity", () => {
    // #given a price-only provider candle
    const candle = { ts: 1800000000, o: 10, h: 12, l: 9, c: 11, v: null };
    // #when the shared OHLCV header and tooltip read it
    const readout = readCandle(candle);
    // #then its missing volume remains unavailable
    expect(readout?.volume).toBeNull();
  });

  it("keeps an inspection tooltip inside a narrow chart", () => {
    // #given a pointer at the far right and bottom of a phone chart
    const bounds = { width: 280, height: 480 };
    // #when the 220 by 320 tooltip is positioned
    const position = tooltipPosition({ x: 279, y: 479 }, bounds, 320);
    // #then both edges stay within the chart with an eight-pixel inset
    expect(position).toEqual({ left: 52, top: 152 });
  });

  it("provides RSI thresholds without imposing them on an unbounded indicator", () => {
    // #given indicators with different units
    // #when guide lines are chosen
    // #then only defined presentation thresholds are returned
    expect({ rsi: oscillatorGuides("rsi"), atr: oscillatorGuides("atr"), macd: oscillatorGuides("macd") })
      .toEqual({ rsi: [30, 70], atr: [], macd: [0] });
  });

  it("gives the MACD line and signal different legend and series colours", () => {
    // #given enough synthetic stored bars for a visual MACD study
    const base = Array.from({ length: 80 }, (_, index) => ({ ts: 1800000000 + index * 900,
      o: 10 + index / 10, h: 12 + index / 10, l: 9 + index / 10, c: 11 + index / 10, v: 1000 }));
    // #when the shared indicator builder creates its drawable outputs
    const groups = buildIndicatorGroups({ base, display: base, baseSeconds: 900, displaySeconds: 900,
      requests: [], studies: [studyRequest("macd", {}, "15m")] });
    // #then each output is distinguishable without changing its values
    expect(new Set(groups[0]?.lines.map((line) => line.color)).size).toBe(3);
  });
});
