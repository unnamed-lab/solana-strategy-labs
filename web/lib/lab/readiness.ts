import type { DatasetPreview } from "@/lib/contract/dataset";
import type { ResearchPool } from "@/lib/contract/research";

export const RESEARCH_TIMEFRAMES = ["15m", "1h", "4h", "1d"] as const;
export type ResearchTimeframe = (typeof RESEARCH_TIMEFRAMES)[number];
const STEP = { "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 } as const;
type Coverage = ResearchPool["research"]["available_timeframes"][number];

export function isResearchTimeframe(value: string): value is ResearchTimeframe {
  return (RESEARCH_TIMEFRAMES as readonly string[]).includes(value);
}

export function executionIntervals(ranges: Coverage[]): ResearchTimeframe[] {
  return RESEARCH_TIMEFRAMES.filter(tf => ranges.some(row => row.timeframe === tf
    && row.source === "coingecko" && row.candle_count >= 60 && row.first_ts !== null && row.last_ts !== null));
}

/** A bounded proposal only. The dataset endpoint must still validate this exact window. */
export function starterWindow(row: Coverage, now: number, minimum: number): { start: number; end: number } | null {
  if (!isResearchTimeframe(row.timeframe) || row.source !== "coingecko" || row.candle_count < minimum
    || row.first_ts === null || row.last_ts === null) return null;
  const step = STEP[row.timeframe];
  const end = Math.min(row.last_ts + step, Math.floor((now - 15) / step) * step);
  const start = Math.max(row.first_ts, end - Math.min(720 * step, 365 * 86400));
  return start % step === 0 && end % step === 0 && end - start >= minimum * step ? { start, end } : null;
}

export interface DatasetSelection {
  poolId: string; timeframe: string; start: number; end: number;
  baseMint?: string; quoteMint?: string;
}

export function mint(value?: string | null): string | undefined {
  return value?.replace(/^solana[_:]/, "") || undefined;
}

export interface TokenBinding {
  baseMint?: string;
  quoteMint?: string;
}

/**
 * The selected pool's mints stay bound only while the form still names that
 * pool. A pasted address has no known identity yet, so binding the old mints
 * would refuse the provider's correct answer for the wrong reason.
 */
export function tokenBinding(address: string, poolId: string, baseMint?: string | null, quoteMint?: string | null): TokenBinding {
  const bare = address.trim().replace(/^solana[_:]/, "");
  if (!poolId || bare !== poolId) return {};
  const base = mint(baseMint);
  const quote = mint(quoteMint);
  return base && quote ? { baseMint: base, quoteMint: quote } : {};
}

export function datasetMatches(preview: Pick<DatasetPreview, "dataset">, selection: DatasetSelection): boolean {
  const data = preview.dataset;
  return data.pool_id === selection.poolId && data.timeframe === selection.timeframe
    && (!selection.baseMint || mint(data.base_token) === selection.baseMint)
    && (!selection.quoteMint || mint(data.quote_token) === selection.quoteMint)
    && data.requested_start === selection.start && data.requested_end === selection.end;
}

export function candleDiagnostics({ candles }: DatasetPreview): { duplicates: number; reversed: number; inconsistent: number } {
  const seen = new Set<number>();
  let duplicates = 0, reversed = 0, inconsistent = 0;
  for (const [i, bar] of candles.entries()) {
    if (seen.has(bar.ts)) duplicates++;
    seen.add(bar.ts);
    if (i && bar.ts < candles[i - 1]!.ts) reversed++;
    if (bar.l > Math.min(bar.o, bar.c) || Math.max(bar.o, bar.c) > bar.h) inconsistent++;
  }
  return { duplicates, reversed, inconsistent };
}

export function historyBlocker(preview: DatasetPreview | null, selection: DatasetSelection, minimum: number): string | null {
  if (!selection.poolId) return "No market selected. Select a specific Solana pool.";
  if (!isResearchTimeframe(selection.timeframe)) return "Choose a supported execution interval: 15m, 1h, 4h or 1d.";
  if (!preview || !datasetMatches(preview, selection)) return "Validate historical data for the current pool, timeframe and dates.";
  const data = preview.dataset;
  if (data.candle_count === 0) return "Historical data unavailable. Choose dates with candles or try a different pool.";
  if (data.provider !== "coingecko") return "This unverified local cache cannot be used. Choose a pool with verified CoinGecko candles.";
  if (!data.coverage_complete || data.unfetched_ranges.length) return "History is not fully fetched. Use the available range or choose different dates.";
  if (data.actual_start !== data.requested_start || data.actual_end !== data.requested_end) return "Insufficient historical coverage. Available candles do not span the requested period. Dates have not been shortened.";
  const required = Math.max(60, minimum);
  if (data.candle_count < required) return `Insufficient candles: ${data.candle_count} available; at least ${required} required for warm-up and testing.`;
  if (data.flagged_candles > 0) return "Candle quality warnings prevent this run. Choose another period or pool.";
  const step = STEP[selection.timeframe];
  if (data.missing_intervals || data.candle_count * step !== selection.end - selection.start) return "Missing intervals prevent this run. Choose a continuous period.";
  if (preview.candles.length !== data.candle_count || selection.start % step || preview.candles.some((bar, i) =>
    bar.ts !== selection.start + i * step || bar.flags !== 0 || bar.l > Math.min(bar.o, bar.c) || Math.max(bar.o, bar.c) > bar.h)) {
    return "The returned candles fail ordering, interval or quality checks. Reload history.";
  }
  return null;
}

export function utc(ts: number | null): string {
  return ts === null ? "Unavailable" : new Date(ts * 1000).toISOString().replace("T", " ").slice(0, 16) + " UTC";
}
