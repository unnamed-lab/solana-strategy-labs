import { z } from "zod";

import {
  EpochSecondsSchema,
  NonNegativeNum,
  Num,
  PaperStatusSchema,
  PositiveNum,
  RiskStateSchema,
  Sha256Schema,
} from "./primitives";
import { PaperOpenPositionSchema } from "./paper";
import { TradeSchema } from "./result";

/**
 * Private forward paper sessions (M4 API). Simulation only: every document
 * carries the account the engine folded, the recorded data condition and the
 * cursor, so the screen never presents a price or balance the store did not
 * already commit.
 */

export const ForwardAccountSchema = z.strictObject({
  cash_usd: NonNegativeNum,
  equity_usd: NonNegativeNum,
  peak_usd: PositiveNum,
  realised_usd: Num,
  fees_usd: NonNegativeNum,
  risk_state: RiskStateSchema,
  pending: z.enum(["entry", "exit"]).nullable(),
});
export type ForwardAccount = z.infer<typeof ForwardAccountSchema>;

export const ForwardMarketSchema = z.strictObject({
  pool_id: z.string().min(32).max(44),
  dex: z.string().min(1),
  base_mint: z.string().min(32).max(44),
  quote_mint: z.string().min(32).max(44),
  decimals: z.number().int().min(0).max(9),
  fee_bps: NonNegativeNum,
});
export type ForwardMarket = z.infer<typeof ForwardMarketSchema>;

export const ForwardDataStatusSchema = z.enum([
  "current",
  "delayed",
  "stale",
  "gap",
  "invalid",
  "rate_limited",
  "error",
]);

export const ForwardSessionDocumentSchema = z.strictObject({
  id: z.string().min(1),
  status: PaperStatusSchema,
  revision: z.number().int().positive(),
  started_at: EpochSecondsSchema,
  simulation_only: z.literal(true),
  strategy_name: z.string().min(1),
  strategy_version: z.string().min(1),
  saved_id: z.string().min(1),
  saved_revision: z.number().int().positive(),
  strategy_hash: Sha256Schema,
  first_open_ts: EpochSecondsSchema,
  last_processed_ts: EpochSecondsSchema.nullable(),
  last_data_at: EpochSecondsSchema,
  data_status: ForwardDataStatusSchema,
  next_bar_at: EpochSecondsSchema,
  account: ForwardAccountSchema,
  market: ForwardMarketSchema,
});
export type ForwardSessionDocument = z.infer<typeof ForwardSessionDocumentSchema>;

export const ForwardSessionsResponseSchema = z.strictObject({
  sessions: z.array(ForwardSessionDocumentSchema),
});
export type ForwardSessionsResponse = z.infer<typeof ForwardSessionsResponseSchema>;

export const ForwardReceiptSchema = z.strictObject({
  session_id: z.string().min(1),
  status: PaperStatusSchema,
  revision: z.number().int().positive(),
});
export type ForwardReceipt = z.infer<typeof ForwardReceiptSchema>;

export const ForwardStartRequestSchema = z.strictObject({
  saved_id: z.string().min(1).max(128),
  revision: z.number().int().positive(),
  pool_id: z.string().min(32).max(44),
  initial_equity_usd: PositiveNum.max(10_000_000),
});
export type ForwardStartRequest = z.infer<typeof ForwardStartRequestSchema>;

export const ForwardControlRequestSchema = z.strictObject({
  action: z.enum(["pause", "resume", "stop"]),
  revision: z.number().int().positive(),
});
export type ForwardControlRequest = z.infer<typeof ForwardControlRequestSchema>;

export const ForwardEventSchema = z.strictObject({
  session_id: z.string().min(1),
  seq: z.number().int().nonnegative(),
  event_id: z.string().min(1),
  request_key: z.string().min(1).nullable(),
  candle_ts: EpochSecondsSchema.nullable(),
  market_ts: EpochSecondsSchema.nullable(),
  phase: z.string().min(1),
  order_id: z.string().min(1).nullable(),
  fill_id: z.string().min(1).nullable(),
  position_id: z.string().min(1).nullable(),
  trade_id: z.string().min(1).nullable(),
  recorded_at: EpochSecondsSchema,
  kind: z.string().min(1),
  payload: z.record(z.string(), z.unknown()),
});
export type ForwardEvent = z.infer<typeof ForwardEventSchema>;

export const ForwardEventsResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  events: z.array(ForwardEventSchema),
});
export type ForwardEventsResponse = z.infer<typeof ForwardEventsResponseSchema>;

export const ForwardTradesResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  trades: z.array(TradeSchema),
});
export type ForwardTradesResponse = z.infer<typeof ForwardTradesResponseSchema>;

export const ForwardPositionsResponseSchema = z.strictObject({
  session_id: z.string().min(1),
  positions: z.array(PaperOpenPositionSchema),
});
export type ForwardPositionsResponse = z.infer<typeof ForwardPositionsResponseSchema>;
