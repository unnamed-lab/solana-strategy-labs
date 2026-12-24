import { z } from "zod";
import { DatasetWindowSchema } from "./dataset";

import {
  DirectionSchema,
  EpochSecondsSchema,
  ExportFormatSchema,
  FieldErrorSchema,
  FractionNum,
  MarginModeSchema,
  Num,
  PaperStatusSchema,
  PositiveNum,
  RiskStateSchema,
  RunStatusSchema,
  Sha256Schema,
  SolanaClusterSchema,
  TimeframeSchema,
} from "./primitives";
import { StrategySchema } from "./strategy";
import { RunManifestSchema, RiskConfigDocumentSchema, CostModelDocumentSchema } from "./manifest";
import {
  EquityPointSchema,
  IntentRecordSchema,
  RunEnvelopeSchema,
  RunResultSchema,
  TradeSchema,
} from "./result";
import { RiskEventSchema } from "./risk";
import { RunSummarySchema } from "./runs";

/**
 * HTTP bodies. Every request is validated on the client before it is sent and
 * on the server before it is used; every response is validated on the client
 * before it reaches a component, so a backend field rename is a failing test
 * rather than `undefined` on screen.
 */

export const ApiErrorSchema = z.strictObject({
  error: z.strictObject({
    code: z.string().min(1),
    message: z.string().min(1),
    field_errors: z.array(FieldErrorSchema).optional(),
    request_id: z.string().min(1).optional(),
  }),
});
export type ApiError = z.infer<typeof ApiErrorSchema>;

export const SplitRequestSchema = z
  .strictObject({
    train: FractionNum,
    validation: FractionNum,
    out_of_sample: FractionNum,
  })
  .refine(
    (split) => Math.abs(split.train + split.validation + split.out_of_sample - 1) < 1e-9,
    "train, validation and out of sample must sum to 1",
  );
export type SplitRequest = z.infer<typeof SplitRequestSchema>;

// A compounded baseline can appear in stored evidence, never as a request override.
const CostInputSchema = CostModelDocumentSchema.omit({ cpmm_impact_multiplier: true });

export const CreateRunRequestSchema = z
  .strictObject({
    strategy: StrategySchema,
    /** Proposed: the spot engine is long only. `both` needs a `shortEntry` group. */
    direction: DirectionSchema.default("long"),
    leverage: Num.min(1).max(40).default(1),
    margin_mode: MarginModeSchema.default("cross"),
    universe_id: z.string().min(1).optional(),
    pool_ids: z.array(z.string().min(1)).min(1).optional(),
    initial_equity_usd: PositiveNum.default(10_000),
    risk: RiskConfigDocumentSchema.optional(),
    costs: CostInputSchema.optional(),
    split: SplitRequestSchema.optional(),
    label: z.string().max(120).optional(),
    dataset: DatasetWindowSchema.optional(),
  })
  .refine(
    (request) => (request.universe_id === undefined) !== (request.pool_ids === undefined),
    "choose a universe or an explicit pool list, not both",
  )
  .refine(
    (request) => request.direction !== "both" || request.strategy.shortEntry != null,
    "both directions need a short entry group",
  )
  .refine(
    (request) => request.direction !== "short" || request.strategy.shortEntry != null,
    "a short run needs a short entry group",
  );
export type CreateRunRequest = z.infer<typeof CreateRunRequestSchema>;

export const CreateRunResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  status: RunStatusSchema,
});
export type CreateRunResponse = z.infer<typeof CreateRunResponseSchema>;

export const RunStatusResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  status: RunStatusSchema,
  progress: FractionNum,
  message: z.string().nullable(),
  result_hash: Sha256Schema.nullable(),
  error: z.string().nullable(),
});
export type RunStatusResponse = z.infer<typeof RunStatusResponseSchema>;

export const RunDetailResponseSchema = RunEnvelopeSchema;
export type RunDetailResponse = z.infer<typeof RunDetailResponseSchema>;

export const TradesResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  total: z.number().int().nonnegative(),
  truncated: z.boolean(),
  trades: z.array(TradeSchema),
});
export type TradesResponse = z.infer<typeof TradesResponseSchema>;

export const EquityResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  downsampled: z.boolean(),
  points: z.array(EquityPointSchema),
});
export type EquityResponse = z.infer<typeof EquityResponseSchema>;

export const IntentsResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  intents: z.array(IntentRecordSchema),
});
export type IntentsResponse = z.infer<typeof IntentsResponseSchema>;

export const RiskEventsResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  state: RiskStateSchema.nullable(),
  events: z.array(RiskEventSchema),
});
export type RiskEventsResponse = z.infer<typeof RiskEventsResponseSchema>;

export const ReproduceResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  match: z.boolean(),
  stored_hash: Sha256Schema,
  replayed_hash: Sha256Schema.nullable(),
  first_difference: z.string().min(1).nullable(),
  message: z.string().min(1),
});
export type ReproduceResponse = z.infer<typeof ReproduceResponseSchema>;

export const ExportResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  format: ExportFormatSchema,
  filename: z.string().min(1),
  content_type: z.string().min(1),
  body: z.string(),
});
export type ExportResponse = z.infer<typeof ExportResponseSchema>;

export const PaperCreateRequestSchema = z.strictObject({
  strategy: StrategySchema,
  direction: DirectionSchema.default("long"),
  leverage: Num.min(1).max(40).default(1),
  margin_mode: MarginModeSchema.default("isolated"),
  universe_id: z.string().min(1),
  pool_ids: z.array(z.string().min(1)).min(1).max(10).optional(),
  initial_equity_usd: PositiveNum.default(10_000),
  risk: RiskConfigDocumentSchema.optional(),
  costs: CostInputSchema.optional(),
});
export type PaperCreateRequest = z.infer<typeof PaperCreateRequestSchema>;

export const PaperCreateResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  status: PaperStatusSchema,
});
export type PaperCreateResponse = z.infer<typeof PaperCreateResponseSchema>;

export const PaperActionRequestSchema = z.strictObject({
  reason: z.string().max(280).optional(),
});
export type PaperActionRequest = z.infer<typeof PaperActionRequestSchema>;

export const PaperActionResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  status: PaperStatusSchema,
});
export type PaperActionResponse = z.infer<typeof PaperActionResponseSchema>;

export const PaperVerifyResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  verified: z.boolean(),
  bars: z.number().int().nonnegative(),
  trades: z.number().int().nonnegative(),
  first_difference: z.string().min(1).nullable(),
});
export type PaperVerifyResponse = z.infer<typeof PaperVerifyResponseSchema>;

export const NonceRequestSchema = z.strictObject({
  address: z.string().min(32).max(44),
});
export type NonceRequest = z.infer<typeof NonceRequestSchema>;

export const NonceResponseSchema = z.strictObject({
  nonce: z.string().min(1),
  message: z.string().min(1),
  expires_at: EpochSecondsSchema,
});
export type NonceResponse = z.infer<typeof NonceResponseSchema>;

export const SignInVerifyRequestSchema = z.strictObject({
  address: z.string().min(32).max(44),
  signature: z.string().min(1),
  message: z.string().min(1),
});
export type SignInVerifyRequest = z.infer<typeof SignInVerifyRequestSchema>;

export const SignInVerifyResponseSchema = z.strictObject({
  address: z.string().min(32).max(44),
  expires_at: EpochSecondsSchema,
});
export type SignInVerifyResponse = z.infer<typeof SignInVerifyResponseSchema>;

export const SessionResponseSchema = z.strictObject({
  address: z.string().min(32).max(44).nullable(),
  expires_at: EpochSecondsSchema.nullable(),
});
export type SessionResponse = z.infer<typeof SessionResponseSchema>;

export const AccessSchema = z.strictObject({
  tier: z.enum(["guest", "free", "basic", "judge"]),
  address: z.string().min(32).max(44).nullable(),
  daily: z.number().int().nonnegative(),
  used: z.number().int().nonnegative(),
  max_candles: z.number().int().positive(),
  sample: z.string().regex(/^[A-Za-z0-9_-]{1,128}$/).nullable(),
  judge_gate: z.boolean().default(false),
  judge_active: z.boolean().default(false),
  basic_active: z.boolean().default(false),
  x_handle: z.string().default("unnamedcodes"),
  restricted: z.boolean().default(false),
  sign_in_required: z.boolean().default(false),
});
export type Access = z.infer<typeof AccessSchema>;

export const JudgeAccessRequestSchema = z.strictObject({
  code: z.string().trim().min(1).max(200),
});
export const JudgeAccessResponseSchema = z.strictObject({
  judge_active: z.literal(true),
  expires_at: EpochSecondsSchema,
});
export const BasicClaimCheckResponseSchema = z.strictObject({
  verified: z.literal(true),
  author: z.string().min(1),
});
export const BasicClaimResponseSchema = z.strictObject({
  tier: z.literal("basic"),
  daily: z.number().int().nonnegative(),
  expires_at: EpochSecondsSchema,
  x_handle: z.string().min(1),
});

export const AnchorPrepareRequestSchema = z.strictObject({
  run_id: z.string().min(1),
  cluster: SolanaClusterSchema.default("devnet"),
});
export type AnchorPrepareRequest = z.infer<typeof AnchorPrepareRequestSchema>;

export const AnchorPrepareResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  memo: z.string().min(1),
  memo_program_id: z.string().min(32).max(44),
  cluster: SolanaClusterSchema,
  result_hash: Sha256Schema,
});
export type AnchorPrepareResponse = z.infer<typeof AnchorPrepareResponseSchema>;

export const AnchorConfirmRequestSchema = z.strictObject({
  run_id: z.string().min(1),
  signature: z.string().min(1),
  cluster: SolanaClusterSchema,
});
export type AnchorConfirmRequest = z.infer<typeof AnchorConfirmRequestSchema>;

export const AnchorConfirmResponseSchema = z.strictObject({
  run_id: z.string().min(1),
  signature: z.string().min(1),
  cluster: SolanaClusterSchema,
  confirmed_at: EpochSecondsSchema,
});
export type AnchorConfirmResponse = z.infer<typeof AnchorConfirmResponseSchema>;

export const AnchorVerifyResponseSchema = z.strictObject({
  signature: z.string().min(1),
  cluster: SolanaClusterSchema,
  run_id: z.string().min(1).nullable(),
  memo: z.string().min(1).nullable(),
  stored_hash: Sha256Schema.nullable(),
  recomputed_hash: Sha256Schema.nullable(),
  match: z.boolean(),
  explorer_url: z.string().url(),
});
export type AnchorVerifyResponse = z.infer<typeof AnchorVerifyResponseSchema>;

export const HealthResponseSchema = z.strictObject({
  status: z.enum(["ok", "degraded"]),
  mode: z.enum(["fixtures", "live"]),
  engine_version: z.string().min(1),
  time: EpochSecondsSchema,
});
export type HealthResponse = z.infer<typeof HealthResponseSchema>;

export const RunsListResponseSchema = z.strictObject({
  runs: z.array(RunSummarySchema),
});
export type RunsListResponse = z.infer<typeof RunsListResponseSchema>;

export const RunResultSummarySchema = z.strictObject({
  run_id: z.string().min(1),
  manifest: RunManifestSchema,
  metrics: RunResultSchema.shape.metrics,
  bars: z.number().int().nonnegative(),
  trades: z.number().int().nonnegative(),
});
export type RunResultSummary = z.infer<typeof RunResultSummarySchema>;
