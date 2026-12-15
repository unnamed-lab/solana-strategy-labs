import { getStrategySession } from "@/lib/api/strategies";
import { ApiErrorSchema } from "@/lib/contract";
import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { HistoryResponseSchema, type ResearchPool } from "@/lib/contract/research";
import {
  AssetSearchResponseSchema,
  MarketAssetsSchema,
  type AssetHistoryEntry,
  type AssetSearchResponse,
  type MarketAsset,
} from "@/lib/markets/contracts";

import { datasetMatches, type DatasetSelection } from "./readiness";

export interface AssetCandidate {
  assetId: string;
  coinId: string;
  instrumentId: string;
  symbol: string;
  name: string;
  rank: number | null;
  history: Readonly<Record<string, AssetHistoryEntry>>;
}

export function isAssetInstrument(value: string): boolean {
  return value.startsWith("coin:");
}

export function coinIdOfInstrument(value: string): string | null {
  return isAssetInstrument(value) ? value.slice("coin:".length) : null;
}

export function assetCandidateFromCatalogue(asset: MarketAsset): AssetCandidate {
  return {
    assetId: asset.id,
    coinId: asset.provider_asset_id,
    instrumentId: `coin:${asset.provider_asset_id}`,
    symbol: asset.symbol,
    name: asset.name,
    rank: asset.rank,
    history: asset.history ?? {},
  };
}

type Coverage = ResearchPool["research"];

/** Stored-history coverage at one interval, in the shape the Lab already reads. */
export function assetCoverage(candidate: AssetCandidate, timeframe: string): Coverage | undefined {
  const entry = candidate.history[timeframe];
  if (!entry || entry.candles === 0 || entry.first_ts === null || entry.last_ts === null) return undefined;
  const step = timeframe === "1d" ? 86_400 : 3_600;
  const expected = Math.floor((entry.last_ts - entry.first_ts) / step) + 1;
  const gaps = Math.max(0, expected - entry.candles);
  const available = Object.entries(candidate.history)
    .filter(([, row]) => row.candles > 0 && row.first_ts !== null && row.last_ts !== null)
    .map(([tf, row]) => {
      const rowStep = tf === "1d" ? 86_400 : 3_600;
      return {
        source: "coingecko" as const,
        timeframe: tf,
        first_ts: row.first_ts,
        last_ts: row.last_ts,
        candle_count: row.candles,
        flagged_candles: 0,
        gaps: Math.max(0, Math.floor(((row.last_ts ?? 0) - (row.first_ts ?? 0)) / rowStep) + 1 - row.candles),
      };
    });
  return {
    provider: "coingecko",
    timeframe,
    first_ts: entry.first_ts,
    last_ts: entry.last_ts,
    candle_count: entry.candles,
    history_days: (entry.last_ts - entry.first_ts) / 86_400,
    retrieved_at: entry.retrieved_at,
    flagged_candles: 0,
    gaps,
    warnings: [
      "CoinGecko coin OHLC reports no candle volume. Volume is unavailable, not zero.",
    ],
    available_timeframes: available,
  };
}

async function checked(response: Response, fallback: string): Promise<unknown> {
  const body: unknown = await response.json();
  if (response.ok) return body;
  const failure = ApiErrorSchema.safeParse(body);
  throw new Error(failure.success ? failure.data.error.message : fallback);
}

export async function searchLiveAssets(q: string, signal: AbortSignal): Promise<AssetSearchResponse> {
  const session = await getStrategySession();
  const response = await fetch("/api/markets/search", {
    method: "POST", cache: "no-store", signal,
    headers: { "content-type": "application/json", "x-strategy-csrf": session.csrf_token },
    body: JSON.stringify({ q }),
  });
  const result = AssetSearchResponseSchema.safeParse(
    await checked(response, "Live asset search failed. Retry the search."),
  );
  if (!result.success || result.data.q !== q) {
    throw new Error("CoinGecko results did not match this search. Retry the search.");
  }
  return result.data;
}

export async function searchCachedAssets(q: string, signal: AbortSignal): Promise<MarketAsset[]> {
  const params = new URLSearchParams({ kind: "crypto", q, limit: "50", offset: "0" });
  const response = await fetch(`/api/markets/assets?${params}`, { cache: "no-store", signal });
  const result = MarketAssetsSchema.safeParse(
    await checked(response, "The cached asset catalogue could not be read. Retry the search."),
  );
  if (!result.success) throw new Error("The cached asset catalogue response was not usable.");
  return result.data.assets.filter((asset) => asset.kind === "crypto");
}

export interface AssetHistoryChoice {
  coinId: string;
  symbol: string;
  name: string;
  timeframe: "1h" | "1d";
  start: number;
  end: number;
  capital: number;
}

/** Load missing native chunks, then read the validated preview back from cache. */
export async function loadAssetHistory(
  choice: AssetHistoryChoice,
  signal: AbortSignal,
): Promise<DatasetPreview> {
  const session = await getStrategySession();
  const loaded = HistoryResponseSchema.parse(await checked(await fetch("/api/research/asset-history", {
    method: "POST", signal, cache: "no-store",
    headers: { "content-type": "application/json", "x-strategy-csrf": session.csrf_token },
    body: JSON.stringify({
      coin_id: choice.coinId, symbol: choice.symbol, name: choice.name,
      timeframe: choice.timeframe, start: choice.start, end: choice.end,
    }),
  }), "Could not load asset history. Retry later."));
  const selection: DatasetSelection = {
    poolId: `coin:${choice.coinId}`, timeframe: choice.timeframe,
    start: choice.start, end: choice.end,
  };
  const range = new URLSearchParams({
    pool: selection.poolId, timeframe: choice.timeframe,
    start: String(choice.start), end: String(choice.end),
  });
  const preview = DatasetPreviewSchema.parse(
    await checked(await fetch(`/api/dataset?${range}`, { signal, cache: "no-store" }), "Could not read the loaded history. Retry."),
  );
  const step = choice.timeframe === "1d" ? 86_400 : 3_600;
  if (!datasetMatches(preview, selection) || !datasetMatches(loaded, selection)
    || loaded.dataset.fingerprint !== preview.dataset.fingerprint
    || preview.candles.length !== preview.dataset.candle_count
    || preview.candles.some((bar, index, bars) =>
      bar.ts < choice.start || bar.ts >= choice.end || bar.ts % step !== 0
      || (index > 0 && bar.ts <= bars[index - 1]!.ts))) {
    throw new Error("The asset history changed while loading. Retry loading it.");
  }
  return preview;
}
