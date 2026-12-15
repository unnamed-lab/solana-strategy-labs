import { z } from "zod";

export const DatasetWindowSchema = z.strictObject({
  start: z.number().int().nonnegative(),
  end: z.number().int().positive(),
  allow_partial: z.boolean().default(false),
  fingerprint: z.string().regex(/^[a-f0-9]{64}$/).optional(),
}).refine((value) => value.end > value.start && value.end - value.start <= 366 * 86400, "Choose a non-empty range of at most one year");

export const DatasetDescriptionSchema = z.strictObject({
  schema: z.literal("dataset/v1"), provider: z.enum(["coingecko", "fixture", "unknown"]),
  source_type: z.literal("pool_ohlcv"), network: z.literal("solana"),
  pool_id: z.string(), timeframe: z.string(), currency: z.literal("usd"), token_side: z.literal("base"),
  requested_start: z.number().int(), requested_end: z.number().int(),
  content_hash: z.string().regex(/^[a-f0-9]{64}$/), fingerprint: z.string().regex(/^[a-f0-9]{64}$/),
  endpoint: z.string(), pair: z.string().nullable(), dex: z.string().nullable().optional(), base_token: z.string().nullable(), quote_token: z.string().nullable(),
  actual_start: z.number().int().nullable(), actual_end: z.number().int().nullable(),
  first_verified_ts: z.int().nonnegative().nullable().optional(), last_verified_ts: z.int().nonnegative().nullable().optional(),
  candle_count: z.number().int().nonnegative(), missing_intervals: z.number().int().nonnegative(),
  flagged_candles: z.number().int().nonnegative(), retrieved_at: z.number().int().nullable(),
  coverage_complete: z.boolean(),
  unfetched_ranges: z.array(z.strictObject({ start: z.number().int(), end: z.number().int() })),
  warnings: z.array(z.string()),
});
export const DatasetPreviewSchema = z.strictObject({ dataset: DatasetDescriptionSchema,
indicators: z.array(z.strictObject({ id: z.string(), name: z.string(), component: z.string(), period: z.number().int(), values: z.array(z.number().finite().nullable()) })).default([]),
candles: z.array(z.strictObject({
  ts: z.number().int().nonnegative(), o: z.number().finite().positive(), h: z.number().finite().positive(),
  l: z.number().finite().positive(), c: z.number().finite().positive(), v: z.number().finite().nonnegative(),
  flags: z.number().int().nonnegative(),
})) });
export type DatasetPreview = z.infer<typeof DatasetPreviewSchema>;
