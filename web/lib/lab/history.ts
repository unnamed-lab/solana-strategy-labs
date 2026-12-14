import { getStrategySession } from "@/lib/api/strategies";
import { ApiErrorSchema } from "@/lib/contract";
import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { HistoryResponseSchema, ResearchPoolsSchema } from "@/lib/contract/research";
import type { CachedExperiment } from "./cached-experiment";
import { datasetMatches, mint, type DatasetSelection, type ResearchTimeframe } from "./readiness";

export const HISTORY_STEP = { "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 } as const;

export function historyWindow(timeframe: ResearchTimeframe, months: number, now: number): { start: number; end: number } {
  const step = HISTORY_STEP[timeframe];
  const end = Math.floor((now - 15) / step) * step;
  const start = new Date(end * 1000);
  const day = start.getUTCDate();
  start.setUTCMonth(start.getUTCMonth() - months, 1);
  const last = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0)).getUTCDate();
  start.setUTCDate(Math.min(day, last));
  return { start: start.getTime() / 1000, end };
}

async function checked(response: Response): Promise<unknown> {
  const body: unknown = await response.json();
  if (response.ok) return body;
  const failure = ApiErrorSchema.safeParse(body);
  throw new Error(failure.success ? failure.data.error.message : "Could not load history. Retry later.");
}

export async function loadHistory(selection: DatasetSelection & { timeframe: ResearchTimeframe }, signal: AbortSignal): Promise<CachedExperiment> {
  const { poolId, timeframe, start, end, baseMint, quoteMint } = selection;
  const session = await getStrategySession();
  const loaded = HistoryResponseSchema.parse(await checked(await fetch("/api/research/history", {
    method: "POST", signal, cache: "no-store",
    headers: { "content-type": "application/json", "x-strategy-csrf": session.csrf_token },
    body: JSON.stringify({ pool_id: poolId, timeframe, start, end, base_mint: baseMint, quote_mint: quoteMint }),
  })));
  const range = new URLSearchParams({ pool: poolId, timeframe, start: String(start), end: String(end) });
  const search = new URLSearchParams({ q: `solana_${poolId}`, timeframe, verified_only: "false" });
  const [history, markets] = await Promise.all([
    fetch(`/api/dataset?${range}`, { signal, cache: "no-store" }).then(checked),
    fetch(`/api/research/pools?${search}`, { signal, cache: "no-store" }).then(checked),
  ]);
  const preview = DatasetPreviewSchema.parse(history);
  const pool = ResearchPoolsSchema.parse(markets).pools.find(row => row.pool_id === poolId && row.research.timeframe === timeframe);
  if (!pool || !datasetMatches(preview, selection) || !datasetMatches(loaded, selection)
    || mint(pool.base_token) !== mint(preview.dataset.base_token) || mint(pool.quote_token) !== mint(preview.dataset.quote_token)
    || loaded.dataset.fingerprint !== preview.dataset.fingerprint
    || preview.candles.length !== preview.dataset.candle_count || preview.candles.some((bar, index, bars) =>
      bar.ts < start || bar.ts >= end || bar.ts % HISTORY_STEP[timeframe] !== 0 || (index > 0 && bar.ts <= bars[index - 1]!.ts))) {
    throw new Error("The pool or candles changed while loading. Check the address and retry.");
  }
  return { preview, pool, interval: timeframe, cacheHit: loaded.cache_hit };
}
