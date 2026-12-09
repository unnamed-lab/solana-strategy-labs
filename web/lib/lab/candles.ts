import type { CandleRow } from "@/lib/contract";

/**
 * Chart presentation only. Nothing here decides a fill, a fee or an indicator
 * value; the engine owns those. Coarser candles are folded from the stored base
 * series on epoch-aligned boundaries, which is the same rule the engine uses,
 * so a 1h candle on screen is the 1h candle the data describes and never a
 * smoothed sketch of it.
 *
 * Rows are validated before they are drawn. A malformed bar is dropped and
 * counted, never repaired into a price the market did not print.
 */

export {
  CHART_TIMEFRAMES,
  CHART_TIMEFRAME_LABEL,
  CHART_TIMEFRAME_SECONDS,
  DEFAULT_TIMEFRAME,
  MAX_WINDOW_BARS,
  TIMEFRAME_GROUPS,
  canDeriveTimeframe,
  deriveTimeframes,
  desiredWindowBars,
  initialTimeframe,
  isChartTimeframe,
  targetVisibleBars,
} from "./timeframes";
export type { ChartTimeframe, TimeframeGroup } from "./timeframes";

export interface ChartCandle {
  ts: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export interface NormalisedCandles {
  candles: ChartCandle[];
  /** Rows whose own fields could not describe a candle. */
  dropped: number;
  /** Rows replaced by a later row with the same timestamp. */
  duplicates: number;
}

const DAY_SECONDS = 86_400;

/** Fixture presentation only: incomplete/gapped buckets never become full bars. */
export function completeCandleRows(rows: readonly CandleRow[], targetSeconds: number, baseSeconds: number): CandleRow[] {
  if (baseSeconds <= 0 || targetSeconds < baseSeconds || targetSeconds % baseSeconds !== 0) return [];
  const count = targetSeconds / baseSeconds;
  const buckets = new Map<number, CandleRow[]>();
  const sorted = mergeCandleRows([], rows).candles;
  for (const row of sorted) {
    const bucket = Math.floor(row.ts / targetSeconds) * targetSeconds;
    const group = buckets.get(bucket) ?? [];
    group.push(row);
    buckets.set(bucket, group);
  }
  const result: CandleRow[] = [];
  for (const [ts, group] of buckets) {
    if (group.length !== count || group.some((row, index) => row.ts !== ts + index * baseSeconds || !isConsistentCandle(row))) continue;
    const first = group[0];
    const last = group.at(-1);
    if (first === undefined || last === undefined) continue;
    result.push({
      ts, o: first.o, h: Math.max(...group.map((row) => row.h)),
      l: Math.min(...group.map((row) => row.l)), c: last.c,
      v: group.reduce((sum, row) => sum + row.v, 0), flags: group.reduce((flags, row) => flags | row.flags, 0),
    });
  }
  return result;
}

function finitePositive(value: number): boolean {
  return Number.isFinite(value) && value > 0;
}

/** A bar is drawable when its own numbers are finite and internally consistent. */
export function isConsistentCandle(value: {
  ts: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}): boolean {
  return (
    Number.isFinite(value.ts) &&
    finitePositive(value.o) &&
    finitePositive(value.h) &&
    finitePositive(value.l) &&
    finitePositive(value.c) &&
    Number.isFinite(value.v) &&
    value.v >= 0 &&
    value.h >= value.l &&
    value.h >= Math.max(value.o, value.c) &&
    value.l <= Math.min(value.o, value.c)
  );
}

/**
 * Sort, dedupe and validate. The last row wins a duplicate timestamp, because a
 * refetched bar is the newer statement about that interval.
 */
export function normaliseCandles(rows: readonly CandleRow[]): NormalisedCandles {
  const byTime = new Map<number, CandleRow>();
  let dropped = 0;
  let duplicates = 0;

  for (const row of rows) {
    const candidate = { ts: row.ts, o: row.o, h: row.h, l: row.l, c: row.c, v: row.v };
    if (!isConsistentCandle(candidate)) {
      dropped += 1;
      continue;
    }
    if (byTime.has(row.ts)) duplicates += 1;
    byTime.set(row.ts, row);
  }

  const candles = [...byTime.values()]
    .sort((a, b) => a.ts - b.ts)
    .map((row) => ({ ts: row.ts, o: row.o, h: row.h, l: row.l, c: row.c, v: row.v }));

  return { candles, dropped, duplicates };
}

/** Fold a base series into `bucketSeconds` candles on epoch-aligned buckets. */
export function aggregateCandles(
  rows: readonly CandleRow[],
  bucketSeconds: number,
): ChartCandle[] {
  if (rows.length === 0 || bucketSeconds <= 0) return [];

  const { candles } = normaliseCandles(rows);
  const buckets = new Map<number, ChartCandle>();
  for (const row of candles) {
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

/** Fold an already-normalised chart series. */
export function aggregateChartCandles(
  candles: readonly ChartCandle[],
  bucketSeconds: number,
): ChartCandle[] {
  if (candles.length === 0 || bucketSeconds <= 0) return [];
  const buckets = new Map<number, ChartCandle>();
  for (const row of candles) {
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

/**
 * Merge a page of older candles into a series: dedupe by timestamp, keep the
 * newest statement about a bar, sort ascending. The window the reader is
 * looking at is restored by the chart, not by this function.
 */
export function mergeCandleRows(
  existing: readonly CandleRow[],
  incoming: readonly CandleRow[],
): { candles: CandleRow[]; added: number } {
  const byTime = new Map<number, CandleRow>();
  for (const row of existing) byTime.set(row.ts, row);
  let added = 0;
  for (const row of incoming) {
    if (!byTime.has(row.ts)) added += 1;
    byTime.set(row.ts, row);
  }
  return { candles: [...byTime.values()].sort((a, b) => a.ts - b.ts), added };
}

/** Keep the same bars and fractional zoom after candles are prepended. */
export function historyLogicalRange(
  previous: readonly Pick<ChartCandle, "ts">[],
  next: readonly Pick<ChartCandle, "ts">[],
  range: { from: number; to: number },
): { from: number; to: number } | null {
  const anchor = previous[0];
  if (anchor === undefined) return null;
  const offset = next.findIndex((row) => row.ts === anchor.ts);
  return offset < 0 ? null : { from: range.from + offset, to: range.to + offset };
}
