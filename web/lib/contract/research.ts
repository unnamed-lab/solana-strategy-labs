import { z } from "zod";
import { DatasetDescriptionSchema } from "./dataset";
import { DiscoveryPoolSchema } from "./discovery";
import { PoolRowSchema } from "./universe";

const address = z.string().regex(/^[1-9A-HJ-NP-Za-km-z]{32,44}$/);
export const DiscoveryRequestSchema = z.strictObject({
  q: z.string().trim().min(1).max(100), page: z.int().min(1).max(10).default(1),
});
export const DiscoveryResponseSchema = DiscoveryRequestSchema.extend({
  source: z.literal("coingecko"), network: z.literal("solana"), observed_at: z.int().nonnegative(),
  pools: z.array(DiscoveryPoolSchema).max(20), skipped: z.int().nonnegative(),
  has_more: z.boolean(), cache_hit: z.boolean(),
}).refine(({ q, pools }) => {
  const query = q.replace(/^solana[_:]/, "");
  return !address.safeParse(query).success || pools.every(pool =>
    [pool.address, pool.base_token.address, pool.quote_token.address].includes(query));
}, "Provider returned an unrelated address");
export type DiscoveryResponse = z.infer<typeof DiscoveryResponseSchema>;

export const HistoryRequestSchema = z.strictObject({
  pool_id: address, base_mint: address.optional(), quote_mint: address.optional(),
  timeframe: z.enum(["15m", "1h", "4h", "1d"]),
  start: z.int().nonnegative(), end: z.int().positive(),
}).refine(({ start, end, base_mint, quote_mint }) => end > start && end - start <= 366 * 86400 && !!base_mint === !!quote_mint);
export const HistoryResponseSchema = z.strictObject({ dataset: DatasetDescriptionSchema, cache_hit: z.boolean() });
export const AssetHistoryRequestSchema = z.strictObject({
  coin_id: z.string().regex(/^[a-z0-9][a-z0-9-]{0,127}$/),
  symbol: z.string().trim().min(1).max(100).optional(), name: z.string().trim().min(1).max(300).optional(),
  timeframe: z.enum(["1h", "1d"]),
  start: z.int().nonnegative(), end: z.int().positive(),
}).refine(({ start, end }) => end > start && end - start <= 366 * 86400);

const CoverageSchema = z.object({
  source: z.enum(["coingecko", "fixture", "unknown"]).optional(),
  timeframe: z.string(), first_ts: z.number().int().nullable(), last_ts: z.number().int().nullable(),
  candle_count: z.number().int().nonnegative(),
  flagged_candles: z.int().nonnegative().optional(), gaps: z.int().nonnegative().optional(),
});
export const ResearchPoolSchema = PoolRowSchema.extend({
  base_name: z.string().nullish(), quote_name: z.string().nullish(),
  metadata_cached_at: z.int().nullish(), discovered_at: z.int().nullish(), pool_age_days: z.int().nonnegative().nullish(),
  liquidity_observed_at: z.int().nullish(), volume_observed_at: z.int().nullish(),
  research: CoverageSchema.extend({
    provider: z.enum(["coingecko", "fixture", "unknown"]), history_days: z.number().nonnegative(),
    retrieved_at: z.number().int().nullable(), flagged_candles: z.number().int().nonnegative(),
    warnings: z.array(z.string()), available_timeframes: z.array(CoverageSchema),
  }),
}).refine(row => row.address === row.pool_id, "Pool address mismatch");
export const ResearchPoolsSchema = z.object({
  pools: z.array(ResearchPoolSchema), total: z.number().int().nonnegative(), has_more: z.boolean(),
  hidden: z.int().nonnegative().optional(), excluded: z.record(z.string(), z.int().nonnegative()).optional(),
});
export type ResearchPool = z.infer<typeof ResearchPoolSchema>;
