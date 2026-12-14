import { ema, rsi, sma } from "@/lib/indicators/series";
import { stableSeriesHash } from "@/lib/charts/series-style";

import type { ReplayChartCandle, ReplayChartIndex, ReplayChartSeries } from "./chart-data";

export type ReplayChartMode = "candlestick" | "line" | "area";
export type ReplayChartWindow = "auto" | "30" | "60" | "120" | "240" | "all";
export type ReplayVisualIndicator = "ema" | "sma" | "rsi";

export interface ReplayVisualStudy {
  kind: ReplayVisualIndicator;
  period: number;
}

const TIMEFRAME_SECONDS: Readonly<Record<string, number>> = {
  "1m": 60, "5m": 300, "15m": 900, "1h": 3_600, "4h": 14_400, "12h": 43_200, "1d": 86_400,
};
const STUDY_NAMES = { ema: "Exponential moving average", sma: "Simple moving average", rsi: "Relative strength index" };

export function replayTimeframeSeconds(timeframe: string): number | undefined {
  return TIMEFRAME_SECONDS[timeframe];
}

/** Legacy palette callers also remain stable when the set itself changes. */
export function replayIndicatorPalette(ids: readonly string[]): ReadonlyMap<string, number> {
  return new Map([...new Set(ids)].sort().map((id) => [id, stableSeriesHash(id) % 6]));
}

export function replayIndicatorShortLabel(label: string): string {
  return label.replace("Exponential moving average", "EMA").replace("Simple moving average", "SMA")
    .replace("Relative strength index", "RSI").replace("Average true range", "ATR")
    .replace(/ \(period=(\d+)\)/, " $1").replace(/ · value$/, "");
}

/** Auto density uses the actual container, not the run length or future history. */
export function replayVisibleBars(width: number, window: ReplayChartWindow, reached: number, fallback = 60): number {
  if (window === "all") return Math.max(1, reached);
  if (window !== "auto") return Number(window);
  return Number.isFinite(width) && width > 0 ? Math.max(1, Math.floor(width / 9)) : Math.max(1, fallback);
}

type CandlePoint = { time: number; open: number; high: number; low: number; close: number };
type ClosePoint = { time: number; value: number };

export function replayPricePoint(bar: ReplayChartCandle, mode: "candlestick"): CandlePoint;
export function replayPricePoint(bar: ReplayChartCandle, mode: "line" | "area"): ClosePoint;
export function replayPricePoint(bar: ReplayChartCandle, mode: ReplayChartMode): CandlePoint | ClosePoint;
export function replayPricePoint(bar: ReplayChartCandle, mode: ReplayChartMode): CandlePoint | ClosePoint {
  const { ts, o, h, l, c } = bar.candle;
  return mode === "candlestick" ? { time: ts, open: o, high: h, low: l, close: c } : { time: ts, value: c };
}

/** Visual study only. The source timeframe is fixed; gaps restart warm-up, never fill candles. */
export function buildReplayVisualStudy(index: ReplayChartIndex, baseTimeframe: string, study: ReplayVisualStudy): ReplayChartSeries | null {
  const seconds = TIMEFRAME_SECONDS[baseTimeframe];
  if (seconds === undefined || !Number.isInteger(study.period) || study.period < 1 || study.period > 500) return null;
  const samples: ReplayChartSeries["samples"][number][] = [];
  const calculate = { ema, sma, rsi }[study.kind];
  let start = 0;
  while (start < index.candles.length) {
    let end = start + 1;
    while (end < index.candles.length) {
      const previous = index.candles[end - 1];
      const next = index.candles[end];
      if (previous === undefined || next === undefined || next.candle.ts - previous.candle.ts !== seconds) break;
      end += 1;
    }
    const segment = index.candles.slice(start, end);
    const values = calculate(segment.map((bar) => bar.candle.c), study.period);
    for (const [offset, bar] of segment.entries()) {
      samples.push({ frameIndex: bar.frameIndex, time: bar.candle.ts, value: values[offset] ?? null });
    }
    start = end;
  }
  return {
    id: `visual:${study.kind}:${study.period}`, kind: "indicator", level: null, positionId: null,
    indicator: { name: study.kind, parameters: { period: study.period }, component: "value" },
    label: `${STUDY_NAMES[study.kind]} (period=${study.period}) · ${baseTimeframe} · Visual only`,
    pane: study.kind === "rsi" ? "oscillator" : "price", paneKey: `visual:${study.kind}`,
    firstFrame: index.candles[0]?.frameIndex ?? 0, samples,
  };
}
