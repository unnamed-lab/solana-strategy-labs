import { z } from "zod";

import { EpochSecondsSchema, FixtureProvenanceSchema, NonNegativeNum, PercentNum, PositiveNum } from "./primitives";
import { CandleQualitySchema } from "./manifest";

/**
 * A frozen pool list, mirroring `ingest/universes.py`.
 *
 * The point of the universe is that it includes pools that died. `status` and
 * `died_at` are proposed additions: today the API returns the criteria and the
 * rows, and the screen would otherwise have to infer death from a missing last
 * bar. The counts are shown as counts, never as a percentage of today's top
 * pools.
 */

export const UniverseCriteriaSchema = z.strictObject({
  network: z.literal("solana"),
  dexes: z.array(z.string().min(1)),
  created_after: EpochSecondsSchema.nullable(),
  created_before: EpochSecondsSchema.nullable(),
  min_liquidity_usd_seen: NonNegativeNum.nullable(),
  max_pools: z.number().int().min(1).max(1_000),
  include_dead_pools: z.boolean(),
});
export type UniverseCriteria = z.infer<typeof UniverseCriteriaSchema>;

export const PoolStatusSchema = z.enum(["alive", "dead", "unknown"]);
export type PoolStatus = z.infer<typeof PoolStatusSchema>;

export const PoolRowSchema = z.strictObject({
  // Real: universe_document().
  pool_id: z.string().min(1),
  address: z.string().min(1),
  name: z.string().nullable(),
  dex: z.string().nullable(),
  base_token: z.string().nullable(),
  quote_token: z.string().nullable(),
  base_symbol: z.string().nullable(),
  quote_symbol: z.string().nullable(),
  created_at: EpochSecondsSchema.nullable(),
  reserve_usd_seen: NonNegativeNum.nullable(),
  volume_h24_usd_seen: NonNegativeNum.nullable(),

  // Proposed: activity, so the screen states a fact instead of guessing.
  last_bar_ts: EpochSecondsSchema.nullable().optional(),
  status: PoolStatusSchema.optional(),
  died_at: EpochSecondsSchema.nullable().optional(),
  quality: CandleQualitySchema.nullable().optional(),
});
export type PoolRow = z.infer<typeof PoolRowSchema>;

/** Proposed: counts the Universe screen shows above the table. */
export const UniverseActivitySchema = z.strictObject({
  alive: z.number().int().nonnegative(),
  dead: z.number().int().nonnegative(),
  unknown: z.number().int().nonnegative(),
  dead_while_open: z.number().int().nonnegative(),
  active_within_days: z.number().int().positive(),
});
export type UniverseActivity = z.infer<typeof UniverseActivitySchema>;

export const UniverseDocumentSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  id: z.string().min(1),
  universe_hash: z.string().regex(/^[0-9a-f]{64}$/),
  created_at: EpochSecondsSchema,
  criteria: UniverseCriteriaSchema,
  pools: z.array(PoolRowSchema),
  activity: UniverseActivitySchema.optional(),
});
export type UniverseDocument = z.infer<typeof UniverseDocumentSchema>;

export const UniverseSummarySchema = z.strictObject({
  id: z.string().min(1),
  universe_hash: z.string().regex(/^[0-9a-f]{64}$/),
  created_at: EpochSecondsSchema,
  pool_count: z.number().int().nonnegative(),
  alive: z.number().int().nonnegative(),
  dead: z.number().int().nonnegative(),
  criteria: UniverseCriteriaSchema,
});
export type UniverseSummary = z.infer<typeof UniverseSummarySchema>;

export const UniversesListSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  universes: z.array(UniverseSummarySchema),
});
export type UniversesList = z.infer<typeof UniversesListSchema>;

export const PoolsDocumentSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  pools: z.array(PoolRowSchema),
});
export type PoolsDocument = z.infer<typeof PoolsDocumentSchema>;

export const CandleRowSchema = z.strictObject({
  ts: EpochSecondsSchema,
  o: PositiveNum,
  h: PositiveNum,
  l: PositiveNum,
  c: PositiveNum,
  v: NonNegativeNum,
  flags: z.number().int().nonnegative(),
});
export type CandleRow = z.infer<typeof CandleRowSchema>;

export const CandleSeriesSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  pool_id: z.string().min(1),
  timeframe: z.string().min(1),
  candles: z.array(CandleRowSchema),
  provider: z.enum(["coingecko", "unknown"]).optional(),
  currency: z.literal("usd").optional(),
  source_timeframe: z.string().min(1).nullable().optional(),
  derived: z.boolean().optional(),
  has_more: z.boolean().optional(),
  oldest_ts: EpochSecondsSchema.nullable().optional(),
  next_end: EpochSecondsSchema.nullable().optional(),
});
export type CandleSeries = z.infer<typeof CandleSeriesSchema>;

/** A quality summary is counts, never a score. */
export const QualitySummarySchema = z.strictObject({
  pools: z.number().int().nonnegative(),
  pools_with_gaps: z.number().int().nonnegative(),
  pools_with_flags: z.number().int().nonnegative(),
  pools_with_zero_volume: z.number().int().nonnegative(),
  gap_share: PercentNum.nullable(),
});
export type QualitySummary = z.infer<typeof QualitySummarySchema>;
