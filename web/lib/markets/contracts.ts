import { z } from "zod";

export const MarketKindSchema = z.enum(["crypto", "stock", "forex"]);
export const MarketTimeframeSchema = z.enum(["1m", "5m", "15m", "30m", "1h", "4h", "1d"]);
const provider = z.enum(["coingecko", "twelvedata"]);
export const AssetHistoryEntrySchema = z.object({
  candles: z.number().int().nonnegative(),
  first_ts: z.number().int().positive().nullable(), last_ts: z.number().int().positive().nullable(),
  retrieved_at: z.number().int().positive().nullable(),
});
export const MarketAssetSchema = z.object({
  id: z.string().min(1).max(256),
  provider_asset_id: z.string().min(1),
  symbol: z.string().min(1), name: z.string().min(1), kind: MarketKindSchema,
  exchange: z.string().nullable(), mic_code: z.string().nullable(),
  country: z.string().nullable(), currency: z.string().nullable(),
  rank: z.number().int().positive().nullable(), provider,
  updated_at: z.number().int().positive(), chart_only: z.literal(true),
  history: z.record(z.string(), AssetHistoryEntrySchema).optional(),
  capabilities: z.object({
    discoverable: z.boolean(), reference_chartable: z.boolean(),
    candlestick_intervals: z.array(z.string()), backtestable_intervals: z.array(z.string()),
    volume_available: z.boolean(), short_model: z.string(), short_executable: z.boolean(),
    paper_capable: z.boolean(), live_eligible: z.boolean(),
  }).optional(),
});
export const AssetSearchCoinSchema = z.object({
  id: z.string().min(1), coin_id: z.string().min(1), asset_id: z.string().min(1),
  instrument_id: z.string().min(1), symbol: z.string().min(1), name: z.string().min(1),
  market_cap_rank: z.number().int().positive().nullable(), in_catalogue: z.boolean(),
});
export const AssetSearchResponseSchema = z.object({
  q: z.string(), source: z.literal("coingecko"), cache_hit: z.boolean(),
  coins: z.array(AssetSearchCoinSchema).max(50),
});
export type AssetHistoryEntry = z.infer<typeof AssetHistoryEntrySchema>;
export type AssetSearchCoin = z.infer<typeof AssetSearchCoinSchema>;
export type AssetSearchResponse = z.infer<typeof AssetSearchResponseSchema>;
export const MarketAssetsSchema = z.object({
  assets: z.array(MarketAssetSchema), total: z.number().int().nonnegative(),
  has_more: z.boolean(), notice: z.string().nullable(),
});
export const MarketCandleSchema = z.object({
  ts: z.number().int().positive(), o: z.number().finite().positive(),
  h: z.number().finite().positive(), l: z.number().finite().positive(),
  c: z.number().finite().positive(), v: z.number().finite().nonnegative().nullable(),
}).refine((bar) => bar.h >= Math.max(bar.o, bar.c) && bar.l <= Math.min(bar.o, bar.c) && bar.h >= bar.l);
export const MarketCandlesSchema = z.object({
  asset_id: z.string().min(1), timeframe: MarketTimeframeSchema,
  provider: provider.nullable(), currency: z.string().nullable(),
  volume_unit: z.enum(["shares", "base", "unknown", "unavailable"]),
  retrieved_at: z.number().int().positive().nullable(),
  candles: z.array(MarketCandleSchema), has_more: z.boolean(),
  notice: z.string().nullable(), delay: z.enum(["unknown", "delayed", "real_time"]),
});
export type MarketAsset = z.infer<typeof MarketAssetSchema>;
export type MarketCandle = z.infer<typeof MarketCandleSchema>;
export type MarketCandles = z.infer<typeof MarketCandlesSchema>;
export type MarketKind = z.infer<typeof MarketKindSchema>;
export type MarketTimeframe = z.infer<typeof MarketTimeframeSchema>;

export function preferredBitcoin(assets: readonly MarketAsset[]): MarketAsset | null {
  return assets.find((asset) => asset.kind === "crypto" && asset.provider === "coingecko"
    && asset.provider_asset_id === "bitcoin") ?? null;
}

export function mergeMarketCandles(older: readonly MarketCandle[], current: readonly MarketCandle[]): MarketCandle[] {
  const byTime = new Map(older.map((bar) => [bar.ts, bar]));
  for (const bar of current) byTime.set(bar.ts, bar);
  return [...byTime.values()].sort((left, right) => left.ts - right.ts);
}
