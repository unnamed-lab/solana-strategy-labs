import { z } from "zod";

export const DatasetWindowSchema = z.strictObject({
  start: z.number().int().nonnegative(),
  end: z.number().int().positive(),
  allow_partial: z.boolean().default(false),
  fingerprint: z.string().regex(/^[a-f0-9]{64}$/).optional(),
}).refine((value) => value.end > value.start && value.end - value.start <= 366 * 86400, "Choose a non-empty range of at most one year");

export const DatasetDescriptionSchema = z.strictObject({
  schema: z.literal("dataset/v1"), provider: z.enum(["coingecko", "fixture", "unknown"]),
  source_type: z.enum(["pool_ohlcv", "coin_ohlcv"]), network: z.enum(["solana"]).nullable(),
  pool_id: z.string(), timeframe: z.string(), currency: z.literal("usd"), token_side: z.enum(["base", "reference"]),
  asset_id: z.string().nullable().optional(), coin_id: z.string().nullable().optional(),
  symbol: z.string().nullable().optional(), name: z.string().nullable().optional(),
  volume_unit: z.enum(["shares", "base", "unknown", "unavailable"]).optional(),
  execution_model: z.enum(["referencePrice"]).optional(),
  requested_start: z.number().int(), requested_end: z.number().int(),
  content_hash: z.string().regex(/^[a-f0-9]{64}$/), fingerprint: z.string().regex(/^[a-f0-9]{64}$/),
  endpoint: z.string(), pair: z.string().nullable(), dex: z.string().nullable().optional(), base_token: z.string().nullable(), quote_token: z.string().nullable(),
  actual_start: z.number().int().nullable(), actual_end: z.number().int().nullable(),
  first_verified_ts: z.int().nonnegative().nullable().optional(), last_verified_ts: z.int().nonnegative().nullable().optional(),
  candle_count: z.number().int().nonnegative(), missing_intervals: z.number().int().nonnegative(),
  flagged_candles: z.number().int().nonnegative(), retrieved_at: z.number().int().nullable(),
  coverage_complete: z.boolean(),
  dataset_schema: z.literal("dataset/v2").optional(), instrument_id: z.string().optional(),
  revision_horizon_seconds: z.number().int().nonnegative().optional(),
  capabilities: z.object({
    discoverable: z.boolean(), reference_chartable: z.boolean(),
    candlestick_intervals: z.array(z.string()), backtestable_intervals: z.array(z.string()),
    volume_available: z.boolean(), short_model: z.string(), short_executable: z.boolean(),
    paper_capable: z.boolean(), live_eligible: z.boolean(),
  }).optional(),
  unfetched_ranges: z.array(z.strictObject({ start: z.number().int(), end: z.number().int() })),
  warnings: z.array(z.string()),
}).superRefine((data, ctx) => {
  if (data.source_type === "coin_ohlcv") {
    if (data.network !== null) ctx.addIssue({ code: "custom", message: "Coin reference datasets have no network", path: ["network"] });
    if (data.token_side !== "reference") ctx.addIssue({ code: "custom", message: "Coin reference datasets use the reference side", path: ["token_side"] });
    if (data.volume_unit !== "unavailable") ctx.addIssue({ code: "custom", message: "Coin OHLC volume is unavailable", path: ["volume_unit"] });
    if (data.execution_model !== "referencePrice") ctx.addIssue({ code: "custom", message: "Coin datasets use referencePrice execution", path: ["execution_model"] });
  } else if (data.network !== "solana" || data.token_side !== "base") {
    ctx.addIssue({ code: "custom", message: "Pool datasets are Solana base-side OHLCV", path: ["source_type"] });
  }
});
export const DatasetPreviewSchema = z.strictObject({ dataset: DatasetDescriptionSchema,
indicators: z.array(z.strictObject({ id: z.string(), name: z.string(), component: z.string(), period: z.number().int(), values: z.array(z.number().finite().nullable()) })).default([]),
candles: z.array(z.strictObject({
  ts: z.number().int().nonnegative(), o: z.number().finite().positive(), h: z.number().finite().positive(),
  l: z.number().finite().positive(), c: z.number().finite().positive(), v: z.number().finite().nonnegative(),
  flags: z.number().int().nonnegative(),
})) });
export type DatasetPreview = z.infer<typeof DatasetPreviewSchema>;
