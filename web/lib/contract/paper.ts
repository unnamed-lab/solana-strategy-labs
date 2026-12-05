import { z } from "zod";

import {
  DirectionSchema,
  EpochSecondsSchema,
  FeedStatusSchema,
  FixtureProvenanceSchema,
  FundingModelSchema,
  FundingSourceSchema,
  MarginModeSchema,
  NonNegativeNum,
  Num,
  PaperStatusSchema,
  PositiveNum,
  ProposedMarkerSchema,
  RiskSeveritySchema,
  RiskStateSchema,
} from "./primitives";
import { PositionSchema } from "./result";

/**
 * A paper session. There is no backend for this yet, so every field is proposed
 * and the fixture is labelled. The shape is fixed now because the Paper screen
 * and the worker's contract should not be written twice.
 *
 * Two facts the screen must never hide: the feed is closed bars only, and the
 * funding line is modelled, not observed.
 */

export const PaperFeedSchema = z.strictObject({
  status: FeedStatusSchema,
  last_bar_ts: EpochSecondsSchema.nullable(),
  age_seconds: NonNegativeNum.nullable(),
});
export type PaperFeed = z.infer<typeof PaperFeedSchema>;

export const PaperReplaySchema = z.strictObject({
  verified: z.boolean(),
  bars: z.number().int().nonnegative(),
  trades: z.number().int().nonnegative(),
  first_difference: z.string().min(1).nullable(),
});
export type PaperReplay = z.infer<typeof PaperReplaySchema>;

export const PaperFundingSchema = z.strictObject({
  model: FundingModelSchema,
  rate_per_8h: Num,
  interval_hours: PositiveNum,
  source: FundingSourceSchema,
});
export type PaperFunding = z.infer<typeof PaperFundingSchema>;

export const PaperSessionSchema = z.strictObject({
  fixture: FixtureProvenanceSchema,
  _proposed: ProposedMarkerSchema,
  id: z.string().min(1),
  status: PaperStatusSchema,
  started_at: EpochSecondsSchema,
  uptime_seconds: NonNegativeNum,
  last_tick_at: EpochSecondsSchema.nullable(),
  feed: PaperFeedSchema,
  next_bar_at: EpochSecondsSchema.nullable(),
  initial_equity_usd: PositiveNum,
  equity_usd: Num,
  positions: z.array(PositionSchema),
  funding_accrued_usd: Num,
  risk_state: RiskStateSchema,
  replay: PaperReplaySchema,
  strategy_name: z.string().min(1),
  strategy_version: z.string().min(1),
  direction: DirectionSchema,
  leverage: Num.min(1).max(40),
  margin_mode: MarginModeSchema,
  pools: z.array(z.string().min(1)).min(1),
  funding: PaperFundingSchema,
});
export type PaperSession = z.infer<typeof PaperSessionSchema>;

export const PaperEventKindSchema = z.enum([
  "tick",
  "entry",
  "exit",
  "funding",
  "liquidation",
  "risk",
  "feed",
  "system",
]);
export type PaperEventKind = z.infer<typeof PaperEventKindSchema>;

export const PaperEventSchema = z.strictObject({
  ts: EpochSecondsSchema,
  kind: PaperEventKindSchema,
  message: z.string().min(1),
  detail: z.string().nullable(),
  severity: RiskSeveritySchema,
});
export type PaperEvent = z.infer<typeof PaperEventSchema>;

export const PaperEventsDocumentSchema = z.strictObject({
  fixture: FixtureProvenanceSchema,
  _proposed: ProposedMarkerSchema,
  session_id: z.string().min(1),
  events: z.array(PaperEventSchema),
});
export type PaperEventsDocument = z.infer<typeof PaperEventsDocumentSchema>;
