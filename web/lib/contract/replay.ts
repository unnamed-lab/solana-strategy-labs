import { z } from "zod";

import { CostModelDocumentSchema, RiskConfigDocumentSchema } from "./manifest";
import { EpochSecondsSchema, Num, RiskStateSchema, Sha256Schema, SideSchema, TimeframeSchema } from "./primitives";
import { StrategySchema } from "./strategy";

export const ReplayCandleSchema = z.strictObject({
  ts: EpochSecondsSchema,
  o: Num.positive(),
  h: Num.positive(),
  l: Num.positive(),
  c: Num.positive(),
  v: Num.nonnegative(),
  flags: z.number().int().nonnegative(),
});
export type ReplayCandle = z.infer<typeof ReplayCandleSchema>;

export const ReplayPositionSchema = z.strictObject({
  position_id: z.string().min(1),
  pool_id: z.string().min(1),
  side: SideSchema,
  quantity: Num.positive(),
  entry_ts: EpochSecondsSchema,
  entry_price: Num.positive(),
  mark_price: Num.positive(),
  mark_ts: EpochSecondsSchema,
  stop_price: Num.nullable(),
  target_price: Num.nullable(),
  trailing_stop: Num.nullable(),
  /** Entry costs are paid already, so a prefix total can include them honestly. */
  entry_fees_usd: Num.nonnegative(),
  entry_slippage_usd: Num.nonnegative(),
  financing_usd: Num,
  unrealised_pnl_usd: Num,
  borrowed_usd: Num.nonnegative(),
  borrowed_quantity: Num.nonnegative(),
  stop_loss_price: Num.nullable(),
  peak_high: Num,
  peak_low: Num,
  pending_exit: z.string().nullable(),
  pending_exit_intent: z.string().nullable(),
});
export type ReplayPosition = z.infer<typeof ReplayPositionSchema>;

export const ReplayAccountSchema = z.strictObject({
  cash_usd: Num,
  position_usd: Num,
  equity_usd: Num,
  realised_pnl_usd: Num,
  unrealised_pnl_usd: Num,
  return_fraction: Num,
  drawdown_fraction: Num,
  max_drawdown_fraction: Num,
  fees_usd: Num.nonnegative(),
  slippage_usd: Num.nonnegative(),
  financing_usd: Num,
  completed_trades: z.number().int().nonnegative(),
  wins: z.number().int().nonnegative(),
  losses: z.number().int().nonnegative(),
  liquidations: z.number().int().nonnegative(),
  risk_state: RiskStateSchema,
});
export type ReplayAccount = z.infer<typeof ReplayAccountSchema>;

export const ReplayIndicatorValueSchema = z.strictObject({
  pool_id: z.string().min(1),
  key: z.string().min(1),
  name: z.string().min(1),
  tf: z.string().min(1),
  parameters: z.record(z.string(), z.json()),
  component: z.string().nullable(),
  value: Num.nullable(),
  known_at_ts: EpochSecondsSchema,
});
export type ReplayIndicatorValue = z.infer<typeof ReplayIndicatorValueSchema>;

/**
 * A pending action recorded at its deciding close, not an inferred execution.
 * A holding-limit exit has an intent but no strategy signal by design.
 */
export const ReplayPendingSignalSchema = z.strictObject({
  pool_id: z.string().min(1),
  side: SideSchema,
  action: z.string().min(1),
  intent_id: z.string().nullable(),
  reason: z.string().optional(),
  signal: z.strictObject({
    seq: z.number().int().nonnegative(),
    candle_index: z.number().int().nonnegative(),
    ts: EpochSecondsSchema,
    known_at_ts: EpochSecondsSchema,
  }).nullable(),
}).superRefine((pending, context) => {
  if (pending.signal === null && !(pending.action === "exit" && pending.reason === "maxHold" && pending.intent_id !== null)) {
    context.addIssue({ code: "custom", path: ["signal"], message: "Only a recorded maximum-hold exit may omit a strategy signal." });
  }
});
export type ReplayPendingSignal = z.infer<typeof ReplayPendingSignalSchema>;

export const ReplayFrameSchema = z.strictObject({
  frame_index: z.number().int().nonnegative(),
  ts: EpochSecondsSchema,
  close_ts: EpochSecondsSchema,
  active_candles: z.array(z.strictObject({
    pool_id: z.string().min(1),
    index: z.number().int().nonnegative(),
    candle: ReplayCandleSchema,
  })).max(50),
  account: ReplayAccountSchema,
  positions: z.array(ReplayPositionSchema).max(100),
  pending_signals: z.array(ReplayPendingSignalSchema).max(50),
  event_start: z.number().int().nonnegative(),
  event_end: z.number().int().nonnegative(),
  indicator_values: z.array(ReplayIndicatorValueSchema),
});
export type ReplayFrame = z.infer<typeof ReplayFrameSchema>;

export const ReplayEventSchema = z.strictObject({
  id: z.string().min(1),
  seq: z.number().int().nonnegative(),
  frame_index: z.number().int().nonnegative(),
  ts: EpochSecondsSchema,
  pool_id: z.string().nullable(),
  candle_index: z.number().int().nonnegative().nullable(),
  phase: z.string().min(1),
  kind: z.string().min(1),
  side: SideSchema.nullable(),
  price: Num.nullable(),
  pnl_usd: Num.nullable(),
  intent_id: z.string().nullable(),
  position_id: z.string().nullable(),
  detail: z.string(),
  evidence: z.record(z.string(), z.json()),
});
export type ReplayEvent = z.infer<typeof ReplayEventSchema>;

const ReplayChunkIndexSchema = z.strictObject({
  index: z.number().int().nonnegative(),
  start_frame: z.number().int().nonnegative(),
  /** Exclusive upper bound, so `end_frame - start_frame` is the frame count. */
  end_frame: z.number().int().nonnegative(),
  start_seq: z.number().int().nonnegative(),
  end_seq: z.number().int().nonnegative(),
  hash: Sha256Schema,
  bytes: z.number().int().nonnegative(),
});

/** Digests of the exact source documents the sidecar was sealed against. */
const ReplaySourceBindingSchema = z.strictObject({
  manifest_document_hash: Sha256Schema,
  result_payload_hash: Sha256Schema,
  risk_log_hash: Sha256Schema,
});

/** An indicator the compiled strategy references, recorded at preparation. */
const ReplayIndicatorDefinitionSchema = z.strictObject({
  pool_id: z.string().min(1),
  key: z.string().min(1),
  name: z.string().min(1),
  tf: z.string().min(1),
  parameters: z.record(z.string(), z.json()),
  component: z.string().min(1).nullable(),
});

const ReplayEffectiveInputSchema = z.strictObject({
  window_start: EpochSecondsSchema.nullable(),
  window_end: EpochSecondsSchema.nullable(),
  /** Null when the run has no recorded artifact, so absence stays explicit. */
  candle_count: z.number().int().nonnegative().nullable(),
  pools: z.array(z.strictObject({
    pool_id: z.string().min(1),
    timeframe: TimeframeSchema,
    candle_count: z.number().int().nonnegative(),
    first_ts: EpochSecondsSchema.nullable(),
    last_ts: EpochSecondsSchema.nullable(),
    candle_hash: Sha256Schema,
  })).max(50),
});

export const ReplayDescriptorSchema = z.strictObject({
  schema: z.literal("replay/v1"),
  run_id: z.string().min(1),
  status: z.enum(["ready", "unavailable"]),
  reason: z.string().nullable(),
  artifact_hash: Sha256Schema.nullable(),
  manifest_hash: Sha256Schema.nullable(),
  result_hash: Sha256Schema,
  engine_version: z.string(),
  recorder_version: z.string().nullable(),
  trace_origin: z.enum(["recorded", "reconstructedVerified", "notRecorded"]).nullable(),
  data_origin: z.enum(["synthetic", "coingecko", "unknown"]),
  base_timeframe: TimeframeSchema,
  initial_equity_usd: Num.positive(),
  frame_count: z.number().int().nonnegative().max(100_000),
  event_count: z.number().int().nonnegative().max(2_000_000),
  pools: z.array(z.strictObject({ pool_id: z.string().min(1), label: z.string().optional() })).max(50),
  chunks: z.array(ReplayChunkIndexSchema),
  /** Build the trace came from. Null for a run with no recorded artifact. */
  code_commit: z.string().min(1).nullable(),
  code_dirty: z.boolean().nullable(),
  candle_hashes: z.record(z.string(), Sha256Schema),
  source_binding: ReplaySourceBindingSchema.nullable(),
  indicators: z.array(ReplayIndicatorDefinitionSchema),
  trace_metadata: z.record(z.string(), z.json()),
  strategy: StrategySchema,
  risk_config: RiskConfigDocumentSchema,
  cost_model: CostModelDocumentSchema,
  final_metrics: z.record(z.string(), z.json()).nullable(),
  effective_input: ReplayEffectiveInputSchema.nullable(),
}).superRefine((descriptor, context) => {
  if (descriptor.status !== "ready") return;
  for (const field of ["recorder_version", "trace_origin", "final_metrics", "effective_input"] as const) {
    if (descriptor[field] === null) context.addIssue({ code: "custom", path: [field], message: "A ready replay requires recorded evidence." });
  }
});
export type ReplayDescriptor = z.infer<typeof ReplayDescriptorSchema>;

export const ReplayFramesResponseSchema = z.strictObject({
  schema: z.literal("replay-frames/v1"),
  run_id: z.string().min(1),
  artifact_hash: Sha256Schema,
  /** Hash of the source run this chunk was recorded against. */
  source_hash: Sha256Schema,
  start: z.number().int().nonnegative(),
  next_start: z.number().int().nonnegative().nullable(),
  complete: z.boolean(),
  frames: z.array(ReplayFrameSchema),
  events: z.array(ReplayEventSchema),
  chunk_hash: Sha256Schema,
});
export type ReplayFramesResponse = z.infer<typeof ReplayFramesResponseSchema>;

export interface ReplayData {
  /** Only present while loading a verified prefix of a larger recording. */
  buffering?: boolean;
  descriptor: ReplayDescriptor;
  frames: readonly ReplayFrame[];
  events: readonly ReplayEvent[];
}
