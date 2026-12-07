import type { CandleRow } from "@/lib/contract";

/**
 * Chart presentation only. Nothing here decides a fill, a fee or an indicator
 * value; the engine owns those. Coarser candles are folded from the stored base
 * series on epoch-aligned boundaries, which is the same rule the engine uses,
 * so a 1h candle on screen is the 1h candle the data describes and never a
 * smoothed sketch of it.
 */

export const CHART_TIMEFRAMES = ["15m", "1h", "4h", "1d"] as const;
export type ChartTimeframe = (typeof CHART_TIMEFRAMES)[number];

export const CHART_TIMEFRAME_SECONDS: Readonly<Record<ChartTimeframe, number>> = {
  "15m": 900,
  "1h": 3_600,
  "4h": 14_400,
  "1d": 86_400,
};

export const CHART_TIMEFRAME_LABEL: Readonly<Record<ChartTimeframe, string>> = {
  "15m": "15m",
  "1h": "1h",
  "4h": "4h",
  "1d": "1D",
};

export interface ChartCandle {
  ts: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

const DAY_SECONDS = 86_400;

export function aggregateCandles(
  rows: readonly CandleRow[],
  bucketSeconds: number,
): ChartCandle[] {
  if (rows.length === 0 || bucketSeconds <= 0) return [];

  const buckets = new Map<number, ChartCandle>();
  for (const row of [...rows].sort((a, b) => a.ts - b.ts)) {
    const key = Math.floor(row.ts / bucketSeconds) * bucketSeconds;
    const current = buckets.get(key);
    if (current === undefined) {
      buckets.set(key, { ts: key, o: row.o, h: row.h, l: row.l, c: row.c, v: row.v });
      continue;
    }
    current.h = Math.max(current.h, row.h);
    current.l = Math.min(current.l, row.l);
    current.c = row.c;
    current.v += row.v;
  }

  return [...buckets.values()].sort((a, b) => a.ts - b.ts);
}

export function snapToBucket(ts: number, bucketSeconds: number): number {
  return Math.floor(ts / bucketSeconds) * bucketSeconds;
}

export interface SeriesStats {
  /** Last close in the stored series, and the bar it closed on. */
  last: number;
  lastTs: number;
  /** Change against the last close at or before `lastTs - 24h`. */
  change24h: number | null;
  /** Base-token volume summed over the same 24h window. */
  volume24h: number;
  high24h: number | null;
  low24h: number | null;
  bars24h: number;
  firstTs: number;
  bars: number;
}

/**
 * Market context for the strip above the chart. Every figure is folded from
 * the stored bars and says so; none of it is a claim about live prices.
 */
export function seriesStats(rows: readonly CandleRow[]): SeriesStats | null {
  if (rows.length === 0) return null;

  const sorted = [...rows].sort((a, b) => a.ts - b.ts);
  const lastRow = sorted[sorted.length - 1];
  if (lastRow === undefined) return null;

  const cutoff = lastRow.ts - DAY_SECONDS;
  let reference: CandleRow | null = null;
  let volume = 0;
  let high: number | null = null;
  let low: number | null = null;
  let bars = 0;

  for (const row of sorted) {
    if (row.ts <= cutoff) {
      reference = row;
      continue;
    }
    volume += row.v;
    high = high === null ? row.h : Math.max(high, row.h);
    low = low === null ? row.l : Math.min(low, row.l);
    bars += 1;
  }

  const firstRow = sorted[0];
  if (firstRow === undefined) return null;

  return {
    last: lastRow.c,
    lastTs: lastRow.ts,
    change24h: reference === null ? null : lastRow.c / reference.c - 1,
    volume24h: volume,
    high24h: high,
    low24h: low,
    bars24h: bars,
    firstTs: firstRow.ts,
    bars: sorted.length,
  };
}

/** The stored series is 15m; anything finer cannot be honestly derived. */
export function canDeriveTimeframe(timeframe: ChartTimeframe, baseSeconds: number): boolean {
  const seconds = CHART_TIMEFRAME_SECONDS[timeframe];
  return seconds >= baseSeconds && seconds % baseSeconds === 0;
}
