import { z } from "zod";

import {
  DirectionSchema,
  EpochSecondsSchema,
  FixtureProvenanceSchema,
  FractionNum,
  NonNegativeNum,
  Num,
  RunStatusSchema,
  Sha256Schema,
} from "./primitives";

/**
 * The run history. One row per stored run, enough to choose one without loading
 * every trade, with the out-of-sample number beside the headline number.
 *
 * `direction` and `leverage` are read from the manifest (the strategy document
 * and the risk config), not invented. `out_of_sample_return` stays null until
 * the split engine lands, which is why it is nullable rather than zero.
 */

export const RunSummarySchema = z.strictObject({
  id: z.string().min(1),
  label: z.string().min(1).nullable().optional(),
  created_at: EpochSecondsSchema,
  strategy_name: z.string().min(1),
  strategy_version: z.string().min(1),
  direction: DirectionSchema,
  /** Effective leverage at entry. Below 1 on a thin pool, so it is not floored. */
  leverage: NonNegativeNum,
  universe_id: z.string().min(1).nullable(),
  universe_hash: Sha256Schema,
  result_hash: Sha256Schema,
  total_return: Num,
  max_drawdown_fraction: FractionNum,
  out_of_sample_return: Num.nullable(),
  liquidation_count: z.number().int().nonnegative().nullable(),
  anchored: z.boolean(),
  anchor_signature: z.string().min(1).nullable(),
  status: RunStatusSchema,
});
export type RunSummary = z.infer<typeof RunSummarySchema>;

export const RunsListSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  runs: z.array(RunSummarySchema),
});
export type RunsList = z.infer<typeof RunsListSchema>;

/** The "alive versus dead" line every result carries, so it cannot be missed. */
export const PoolCoverageSchema = z.strictObject({
  pools: z.number().int().nonnegative(),
  alive: z.number().int().nonnegative(),
  dead: z.number().int().nonnegative(),
  dead_while_open: z.number().int().nonnegative(),
  forced_exits: z.number().int().nonnegative(),
});
export type PoolCoverage = z.infer<typeof PoolCoverageSchema>;
