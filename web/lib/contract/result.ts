import { z } from "zod";

import {
  EpochSecondsSchema,
  ExitReasonSchema,
  FractionNum,
  IntentKindSchema,
  IntentStageSchema,
  MarginModeSchema,
  NonNegativeNum,
  Num,
  PercentNum,
  PositiveNum,
  ProposedMarkerSchema,
  Sha256Schema,
  SideSchema,
  SizingRejectionSchema,
  TerminalReasonSchema,
  TimeframeSchema,
} from "./primitives";
import { RunManifestSchema } from "./manifest";

/**
 * A finished run, mirroring `engine/report.py`, `engine/metrics.py`,
 * `engine/types.py`, `engine/loop.py` and `engine/decisions.py`.
 *
 * Rows the engine returns today are required and typed exactly. The perp rows it
 * does not return yet are optional and listed in `web/BACKEND-REQUESTS.md`; when
 * the engine starts sending them, making them required is a one-line change and
 * a fixture that lacks them starts failing, which is the contract doing its job.
 */

export const MetricsSchema = z.strictObject({
  // Real: every field compute_metrics returns.
  total_return: Num,
  final_equity_usd: Num,
  max_drawdown_fraction: NonNegativeNum,
  max_drawdown_bars: z.number().int().nonnegative(),
  max_drawdown_usd: NonNegativeNum,
  profit_factor: NonNegativeNum.nullable(),
  profit_factor_note: z.string().nullable(),
  win_rate: FractionNum.nullable(),
  average_win_usd: Num.nullable(),
  average_loss_usd: Num.nullable(),
  largest_win_usd: Num.nullable(),
  largest_loss_usd: Num.nullable(),
  expected_payoff_usd: Num.nullable(),
  trade_count: z.number().int().nonnegative(),
  winning_trades: z.number().int().nonnegative(),
  losing_trades: z.number().int().nonnegative(),
  time_in_market: FractionNum,
  fees_usd: NonNegativeNum,
  slippage_usd: NonNegativeNum,
  low_confidence: z.boolean(),
  stop_slippage_bps_mean: Num.nullable(),
  stop_slippage_bps_worst: Num.nullable(),
  gap_loss_usd: NonNegativeNum,
  risk_budget_breach_rate: FractionNum.nullable(),
  worst_budget_excess_usd: NonNegativeNum.nullable(),
  turnover: NonNegativeNum,
  cost_contribution: Num.nullable(),
  /**
   * Filled notional over planned notional. A ratio rather than a probability:
   * fills are capped at the plan, but float division can land an ulp above 1.
   */
  plan_vs_fill_fraction: Num.min(0).max(1.000001).nullable(),
  expected_shortfall_usd: Num.nullable(),
  longest_losing_streak: z.number().int().nonnegative(),
  ambiguous_bars: z.number().int().nonnegative(),
  forced_exit_count: z.number().int().nonnegative(),
  /** Real: borrow interest paid on margin, kept apart from funding. */
  financing_usd: NonNegativeNum,

  // Proposed: engine/metrics.py work item 6. Absent until the perp engine lands.
  net_funding_usd: Num.nullish(),
  funding_cost_bps: Num.nullish(),
  liquidation_count: z.number().int().nonnegative().nullish(),
  min_margin_ratio: NonNegativeNum.nullish(),
  max_leverage_used: Num.nullish(),
  time_in_liquidation_risk: FractionNum.nullish(),
  short_attribution: z
    .strictObject({
      trade_count: z.number().int().nonnegative(),
      pnl_usd: Num,
      win_rate: FractionNum.nullable(),
      contribution_to_total_return: Num.nullable(),
    })
    .nullish(),
});
export type Metrics = z.infer<typeof MetricsSchema>;

export const TradeSchema = z.strictObject({
  // Real: every field engine.types.Trade carries, including the margin-era
  // `side` and `financing_usd`.
  pool_id: z.string().min(1),
  entry_ts: EpochSecondsSchema,
  exit_ts: EpochSecondsSchema,
  entry_price: Num.gt(0),
  exit_price: Num.gt(0),
  quantity: Num.gt(0),
  entry_notional_usd: Num.gt(0),
  exit_notional_usd: Num.gt(0),
  fees_usd: NonNegativeNum,
  slippage_usd: NonNegativeNum,
  pnl_usd: Num,
  exit_reason: ExitReasonSchema,
  bars_held: z.number().int().nonnegative(),
  entry_index: z.number().int().nonnegative(),
  exit_index: z.number().int().nonnegative(),
  stop_price: Num.gt(0).nullable(),
  planned_risk_usd: NonNegativeNum.nullable(),
  planned_notional_usd: NonNegativeNum.nullable(),
  filled_fraction: Num.min(0).max(1.000001),
  participation_exceeded_usd: NonNegativeNum,
  gap_loss_usd: NonNegativeNum,
  side: SideSchema,
  financing_usd: Num,

  // Proposed: the position table needs these per row. `financing_usd` above is
  // real and already carries funding plus borrow once the engine accrues it.
  leverage: Num.gt(0).nullish(),
  margin_usd: NonNegativeNum.nullish(),
  liquidation_price: Num.gt(0).nullish(),
  distance_to_liquidation: FractionNum.nullish(),
});
export type Trade = z.infer<typeof TradeSchema>;

export const MarginStateSchema = z.strictObject({
  equity_usd: Num,
  margin_used_usd: NonNegativeNum,
  free_margin_usd: Num,
  margin_ratio: NonNegativeNum,
  unrealised_pnl_usd: Num,
});
export type MarginState = z.infer<typeof MarginStateSchema>;

export const EquityPointSchema = z.strictObject({
  ts: EpochSecondsSchema,
  cash_usd: Num,
  position_usd: Num,
  equity_usd: Num,
  /** Proposed: per-bar margin state for cross-margin runs. */
  margin: MarginStateSchema.nullish(),
});
export type EquityPoint = z.infer<typeof EquityPointSchema>;

export const PositionSchema = z.strictObject({
  pool_id: z.string().min(1),
  entry_ts: EpochSecondsSchema,
  exit_ts: EpochSecondsSchema.nullable(),
  side: SideSchema,
  quantity: Num.gt(0),
  entry_price: Num.gt(0),
  exit_price: Num.gt(0).nullable(),
  notional_usd: Num.gt(0),
  margin_usd: NonNegativeNum,
  leverage: Num.gt(0),
  margin_mode: MarginModeSchema,
  maintenance_margin_rate: FractionNum,
  liquidation_price: Num.gt(0).nullable(),
  funding_accrued_usd: Num,
  distance_to_liquidation: FractionNum.nullable(),
  pnl_usd: Num.nullable(),
});
export type Position = z.infer<typeof PositionSchema>;

export const FundingAccrualSchema = z.strictObject({
  ts: EpochSecondsSchema,
  rate: Num,
  interval_hours: Num.gt(0),
  payment_usd: Num,
  cumulative_usd: Num,
  source: z.literal("modelled"),
});
export type FundingAccrual = z.infer<typeof FundingAccrualSchema>;

export const LiquidationReasonSchema = z.enum(["maintenanceMargin", "gapThroughMaintenance"]);
export type LiquidationReason = z.infer<typeof LiquidationReasonSchema>;

export const LiquidationEventSchema = z.strictObject({
  ts: EpochSecondsSchema,
  price: Num.gt(0),
  reason: LiquidationReasonSchema,
  loss_usd: NonNegativeNum,
  equity_after_usd: Num,
  maintenance_margin_usd: NonNegativeNum,
});
export type LiquidationEvent = z.infer<typeof LiquidationEventSchema>;

export const SizingDecisionSchema = z.strictObject({
  approved: z.boolean(),
  quantity: NonNegativeNum,
  notional_usd: NonNegativeNum,
  entry_fill: NonNegativeNum,
  stop_price: Num.gt(0).nullable(),
  unit_risk_usd: NonNegativeNum.nullable(),
  planned_risk_usd: NonNegativeNum.nullable(),
  passes: z.number().int().nonnegative(),
  symbol_capped: z.boolean(),
  cash_capped: z.boolean(),
  leverage_capped: z.boolean(),
  reason: SizingRejectionSchema.nullable(),
  detail: z.string(),
});
export type SizingDecision = z.infer<typeof SizingDecisionSchema>;

export const EntryDecisionSchema = z.strictObject({
  pool_id: z.string().min(1),
  ts: EpochSecondsSchema,
  index: z.number().int().nonnegative(),
  decision: SizingDecisionSchema,
});
export type EntryDecision = z.infer<typeof EntryDecisionSchema>;

export const IntentRecordSchema = z.strictObject({
  intent_id: z.string().min(1),
  stage: IntentStageSchema,
  kind: IntentKindSchema,
  pool_id: z.string().min(1),
  ts: EpochSecondsSchema,
  index: z.number().int().nonnegative(),
  desired_notional_usd: NonNegativeNum.nullable(),
  approved_notional_usd: NonNegativeNum.nullable(),
  fill_notional_usd: NonNegativeNum.nullable(),
  fill_price: Num.gt(0).nullable(),
  filled_fraction: Num.min(0).max(1.000001).nullable(),
  fees_usd: NonNegativeNum.nullable(),
  slippage_usd: NonNegativeNum.nullable(),
  reason: TerminalReasonSchema.nullable(),
  detail: z.string(),
});
export type IntentRecord = z.infer<typeof IntentRecordSchema>;

export const SegmentNameSchema = z.enum(["train", "validation", "outOfSample"]);
export type SegmentName = z.infer<typeof SegmentNameSchema>;

/**
 * Real: `engine/splits.py`. One run cut into three contiguous segments by bar
 * count, so a position opened in training is still open in validation and the
 * holdout is not flattered. `entry_signals` counts entries evaluated inside the
 * segment; the holdout count is the peek counter, not the run count.
 */
export const SplitsSchema = z.strictObject({
  config: z.strictObject({
    trainPct: PercentNum,
    validationPct: PercentNum,
    outOfSamplePct: PercentNum,
  }),  segments: z.array(
    z.strictObject({
      name: SegmentNameSchema,
      first_index: z.number().int().nonnegative(),
      last_index: z.number().int().nonnegative(),
      start_ts: EpochSecondsSchema,
      end_ts: EpochSecondsSchema,
      bars: z.number().int().nonnegative(),
      initial_equity_usd: Num,
      final_equity_usd: Num,
      total_return: Num,
      max_drawdown_fraction: NonNegativeNum,
      trade_count: z.number().int().nonnegative(),
      win_rate: FractionNum.nullable(),
      profit_factor: NonNegativeNum.nullable(),
      fees_usd: NonNegativeNum,
      slippage_usd: NonNegativeNum,
      financing_usd: NonNegativeNum,
      liquidation_count: z.number().int().nonnegative(),
      entry_signals: z.number().int().nonnegative(),
      low_confidence: z.boolean(),
    }),
  ),
  holdout_evaluations: z.number().int().nonnegative(),
});
export type Splits = z.infer<typeof SplitsSchema>;
export type SplitSegment = Splits["segments"][number];

/** Real: `engine/sensitivity.py`. The same run replayed at higher costs. */
export const CostSensitivityRowSchema = z.strictObject({
  multiplier: PositiveNum,
  total_return: Num,
  max_drawdown_fraction: NonNegativeNum,
  trade_count: z.number().int().nonnegative(),
  fees_usd: NonNegativeNum,
  slippage_usd: NonNegativeNum,
  financing_usd: NonNegativeNum,
  result_hash: Sha256Schema,
});
export type CostSensitivityRow = z.infer<typeof CostSensitivityRowSchema>;

export const CostSensitivitySchema = z.strictObject({
  multipliers: z.array(PositiveNum),
  runs: z.array(CostSensitivityRowSchema),
});
export type CostSensitivity = z.infer<typeof CostSensitivitySchema>;

export const RunResultSchema = z.strictObject({
  // Real: result_payload().
  pool_id: z.string().min(1),
  strategy_hash: Sha256Schema,
  risk_hash: Sha256Schema,
  engine_version: z.string().min(1),
  base_timeframe: TimeframeSchema,
  initial_equity_usd: Num.gt(0),
  net_pnl_usd: Num.optional(),
  realised_pnl_usd: Num.optional(),
  terminal: z.array(z.strictObject({
    pool_id: z.string().min(1),
    reason: z.enum(["windowEnd", "coverageEnd", "confirmedTermination", "sourceFailure"]),
    source: z.string().nullable(),
    missing_intervals: z.int().nonnegative(),
    zero_volume_bars: z.int().nonnegative(),
    unfilled_exits: z.int().nonnegative(),
  })).optional(),
  open_positions: z.array(z.strictObject({
    pool_id: z.string().min(1), side: SideSchema, quantity: PositiveNum,
    entry_ts: EpochSecondsSchema, entry_price: PositiveNum, mark_ts: EpochSecondsSchema,
    mark_price: PositiveNum, notional_usd: PositiveNum, unrealised_pnl_usd: Num,
    stop_price: Num.nullable(), target_price: Num.nullable(), borrowed_usd: NonNegativeNum,
    financing_usd: NonNegativeNum, entry_fees_usd: NonNegativeNum, entry_slippage_usd: NonNegativeNum,
    planned_notional_usd: PositiveNum.nullable(),
  })).optional(),
  result_hash: Sha256Schema,
  bars: z.number().int().nonnegative(),
  bars_in_market: z.number().int().nonnegative(),
  warmup_bars: z.number().int().nonnegative(),
  ambiguous_bars: z.number().int().nonnegative(),
  start_ts: EpochSecondsSchema.nullable(),
  end_ts: EpochSecondsSchema.nullable(),
  metrics: MetricsSchema,
  // Old records may contain the negative exit being investigated. Only admit
  // those values in known legacy result documents, never in a new fill.
  trades: z.array(TradeSchema.extend({ exit_price: Num, exit_notional_usd: Num })),
  equity: z.array(EquityPointSchema),
  decisions: z.array(EntryDecisionSchema),
  intents: z.array(IntentRecordSchema.extend({
    approved_notional_usd: Num.nullable(), fill_notional_usd: Num.nullable(), fill_price: Num.nullable(),
  })),

  // Proposed: new arrays, absent from result_payload() today.
  positions: z.array(PositionSchema).nullish(),
  funding_accruals: z.array(FundingAccrualSchema).nullish(),
  liquidations: z.array(LiquidationEventSchema).nullish(),
  /** Real, emitted by `_record()`: the split report and the cost table. */
  splits: SplitsSchema,
  cost_sensitivity: CostSensitivitySchema,
  _proposed: ProposedMarkerSchema.optional(),
}).superRefine((result, ctx) => {
  if (/^0\.(?:[0-7]\.\d+|8\.[01])$/.test(result.engine_version)) return;
  if (result.trades.some(t => t.exit_price <= 0 || t.exit_notional_usd <= 0)
    || result.intents.some(i => (i.fill_price ?? 1) <= 0 || (i.approved_notional_usd ?? 0) < 0 || (i.fill_notional_usd ?? 0) < 0)) {
    ctx.addIssue({ code: "custom", message: "Invalid execution price or notional" });
  }
  if (result.engine_version === "0.9.0" && (!result.terminal?.length || !result.open_positions || result.realised_pnl_usd === undefined)) {
    ctx.addIssue({ code: "custom", message: "Missing terminal accounting evidence" });
  }
});
export type RunResult = z.infer<typeof RunResultSchema>;

/** The CLI and the future API envelope: `{run_id, manifest, result}`. */
export const RunEnvelopeSchema = z.strictObject({
  run_id: z.string().min(1),
  manifest: RunManifestSchema,
  result: RunResultSchema,
  _proposed: ProposedMarkerSchema.optional(),
}).refine(({ result, manifest }) => result.engine_version === manifest.engine_version
  && (manifest.engine_version !== "0.9.0" || !!(manifest.validation.execution_model && manifest.validation.terminal_policy)),
"Inconsistent engine or missing execution assumptions");
export type RunEnvelope = z.infer<typeof RunEnvelopeSchema>;
