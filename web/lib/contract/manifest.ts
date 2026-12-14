import { z } from "zod";
import { DatasetDescriptionSchema } from "./dataset";

import {
  AllocationPolicySchema,
  AmbiguousBarPolicySchema,
  EpochSecondsSchema,
  FractionNum,
  FundingModelSchema,
  MarketModeSchema,
  NonNegativeNum,
  Num,
  PercentNum,
  PositiveNum,
  Sha256Schema,
  SlippageModelSchema,
  TimeframeSchema,
} from "./primitives";

/**
 * The run manifest, mirroring `engine/manifest.py`, `risk/config.py`,
 * `engine/costs.py`, `engine/allocate.py` and `engine/runner.py`.
 *
 * The manifest is what makes a result checkable: the strategy, the risk config,
 * the costs, the allocation policy, the exact candle hashes and the window. The
 * UI shows it verbatim in the assumptions panel and exports it with the run.
 */

export const DrawdownBandSchema = z.strictObject({
  min_pct: PercentNum,
  max_pct: PercentNum.nullable(),
  /** Zero is allowed: the deepest band can halt new entries outright. */
  multiplier: FractionNum,
});
export type DrawdownBand = z.infer<typeof DrawdownBandSchema>;

export const RiskConfigDocumentSchema = z.strictObject({
  profile: z.string().min(1),
  market_mode: MarketModeSchema,
  risk_per_trade_pct: PercentNum,
  max_open_stop_risk_pct: PercentNum,
  daily_loss_limit_pct: PercentNum,
  weekly_loss_limit_pct: PercentNum,
  max_drawdown_pct: PercentNum,
  max_gross_exposure_pct: PercentNum,
  max_symbol_notional_pct: PercentNum.nullable(),
  max_correlated_group_risk_pct: PercentNum.nullable(),
  max_positions: z.number().int().min(1).max(100),
  max_leverage: Num.min(1).max(40),
  leverage_ceiling: Num.min(1).max(40),
  allow_short: z.boolean(),
  maintenance_margin_pct: PercentNum,
  liquidation_fee_bps: NonNegativeNum.max(10_000),
  borrow_rate_bps_per_day: NonNegativeNum,
  liquidation_before_stop: z.boolean(),
  min_notional_usd: PositiveNum,
  quantity_increment: PositiveNum,
  drawdown_ladder: z.array(DrawdownBandSchema),
  require_defined_risk: z.boolean(),
  ambiguous_bar_policy: AmbiguousBarPolicySchema,
  flatten_on_halt: z.boolean(),
  require_explicit_rearm: z.boolean(),

  // Proposed: funding is modelled, so the model and its rate are inputs that
  // must be hashed with the run. Absent until the perp engine lands.
  funding_model: FundingModelSchema.optional(),
  funding_rate_per_8h: Num.optional(),
  borrow_apr: Num.optional(),
  liquidation_buffer: FractionNum.optional(),
});
export type RiskConfigDocument = z.infer<typeof RiskConfigDocumentSchema>;

export const CostModelDocumentSchema = z.strictObject({
  fee_bps: NonNegativeNum.max(10_000),
  network_fee_usd: NonNegativeNum,
  slippage_model: SlippageModelSchema,
  base_slippage_bps: NonNegativeNum.max(10_000),
  impact_bps: NonNegativeNum.max(100_000),
  cpmm_impact_multiplier: PositiveNum.optional(),
  max_participation: FractionNum,
  liquidity_usd: PositiveNum.nullable(),
  dead_pool_haircut: FractionNum,
});
export type CostModelDocument = z.infer<typeof CostModelDocumentSchema>;

export const AllocationDocumentSchema = z.strictObject({
  mode: z.enum(["single-pool", "portfolio"]),
  pool_ids: z.array(z.string().min(1)),
  policy: AllocationPolicySchema,
  liquidity_lookback_bars: z.number().int().min(1).max(100_000),
  declaration: z.array(z.string().min(1)).optional(),
  symbols: z.record(z.string(), z.string().nullable()).optional(),
});
export type AllocationDocument = z.infer<typeof AllocationDocumentSchema>;

export const CandleQualitySchema = z.strictObject({
  rows: z.number().int().nonnegative(),
  first_ts: EpochSecondsSchema.nullable(),
  last_ts: EpochSecondsSchema.nullable(),
  gaps: z.number().int().nonnegative(),
  missing_bars: z.number().int().nonnegative(),
  flagged_bars: z.number().int().nonnegative(),
  zero_volume_bars: z.number().int().nonnegative(),
});
export type CandleQuality = z.infer<typeof CandleQualitySchema>;

export const ValidationDocumentSchema = z.strictObject({
  execution_model: z.literal("prior-bar/v1").optional(),
  terminal_policy: z.literal("mark-last-close/v1").optional(),
  datasets: z.record(z.string(), DatasetDescriptionSchema).optional(),
  candles: z.record(z.string(), CandleQualitySchema),
  splits: z.strictObject({
    trainPct: PercentNum,
    validationPct: PercentNum,
    outOfSamplePct: PercentNum,
  }),
  split_report_version: z.union([z.literal(1), z.literal(2), z.literal(3)]).optional(),
  cost_sensitivity: z.strictObject({
    multipliers: z.array(PositiveNum),
    version: z.union([z.literal(1), z.literal(2)]).optional(),
  }),
});
export type ValidationDocument = z.infer<typeof ValidationDocumentSchema>;

export const RunManifestSchema = z.strictObject({
  engine_version: z.string().min(1),
  code_commit: z.string().min(1).nullable(),
  code_dirty: z.boolean(),
  strategy_hash: Sha256Schema,
  /** Canonical JSON string, exactly as run. Parse with StrategySchema to show it. */
  strategy: z.string().min(1),
  risk_hash: Sha256Schema,
  risk_config: RiskConfigDocumentSchema,
  allocation_hash: Sha256Schema,
  allocation: AllocationDocumentSchema,
  universe_hash: Sha256Schema,
  /** `pool_id:tf` to the sha256 of the bars used. */
  candle_hashes: z.record(z.string(), Sha256Schema),
  base_timeframe: TimeframeSchema,
  window_start: EpochSecondsSchema.nullable(),
  window_end: EpochSecondsSchema.nullable(),
  initial_equity_usd: PositiveNum,
  cost_model: CostModelDocumentSchema,
  validation: ValidationDocumentSchema,
  bootstrap_seed: z.number().int().nullable(),
  api_calls: z.number().int().nonnegative(),
  result_hash: Sha256Schema,
  started_at: EpochSecondsSchema,
  finished_at: EpochSecondsSchema,
});
export type RunManifest = z.infer<typeof RunManifestSchema>;

/** The manifest hash is not stored; it is the identity of the manifest. */
export const ManifestHashSchema = Sha256Schema;
