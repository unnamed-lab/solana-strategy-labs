import { z } from "zod";

/**
 * Wire primitives shared by every endpoint.
 *
 * Values mirror the Python enums exactly. Anything the engine does not return
 * yet is marked `proposed` in a comment and listed in `web/BACKEND-REQUESTS.md`.
 * Nothing here is computed in the browser.
 *
 * Naming: the strategy document is camelCase because the DSL is; every other
 * payload is snake_case because the engine dataclasses are. Do not mix the two.
 */

export const Num = z.number().finite();
export const NonNegativeNum = Num.min(0);
export const PositiveNum = Num.gt(0);
export const FractionNum = Num.min(0).max(1);
export const PercentNum = Num.min(0).max(100);

export const TimeframeSchema = z.enum(["1m", "5m", "15m", "1h", "4h", "12h", "1d"]);
export type Timeframe = z.infer<typeof TimeframeSchema>;

/** Which way a run is allowed to trade. `both` needs a `shortEntry` group. */
export const DirectionSchema = z.enum(["long", "short", "both"]);
export type Direction = z.infer<typeof DirectionSchema>;

/** Which way a position is exposed, not which order opened it. */
export const SideSchema = z.enum(["long", "short"]);
export type Side = z.infer<typeof SideSchema>;

export const MarginModeSchema = z.enum(["isolated", "cross"]);
export type MarginMode = z.infer<typeof MarginModeSchema>;

/** Real: `RiskConfig.market_mode`. Spot settles in full and cannot lever. */
export const MarketModeSchema = z.enum(["spot", "margin"]);
export type MarketMode = z.infer<typeof MarketModeSchema>;

/** Real: `engine.types.ExitReason`, including `liquidation`. */
export const ExitReasonSchema = z.enum([
  "stopLoss",
  "takeProfit",
  "trailingStop",
  "signal",
  "maxHold",
  "poolEnded",
  "riskHalt",
  "liquidation",
]);
export type ExitReason = z.infer<typeof ExitReasonSchema>;

/** Real: `risk.config.RiskState`. */
export const RiskStateSchema = z.enum([
  "ACTIVE",
  "DAY_HALTED",
  "WEEK_HALTED",
  "DRAWDOWN_HALTED",
  "STALE_FEED",
  "KILLED",
]);
export type RiskState = z.infer<typeof RiskStateSchema>;

export const AmbiguousBarPolicySchema = z.enum(["stopFirst", "targetFirst"]);
export type AmbiguousBarPolicy = z.infer<typeof AmbiguousBarPolicySchema>;

export const IntentKindSchema = z.enum(["entry", "exit"]);
export type IntentKind = z.infer<typeof IntentKindSchema>;

export const IntentStageSchema = z.enum(["proposed", "decided", "filled"]);
export type IntentStage = z.infer<typeof IntentStageSchema>;

export const TerminalReasonSchema = z.enum([
  "filled",
  "rejectedRisk",
  "rejectedCapital",
  "rejectedNotional",
  "rejectedNoVolume",
  "unfilledNoBar",
  "unfilledLiquidity",
  "skippedHalted",
]);
export type TerminalReason = z.infer<typeof TerminalReasonSchema>;

export const SizingRejectionSchema = z.enum([
  "undefinedRisk",
  "zeroStopDistance",
  "zeroRiskBudget",
  "noCash",
  "bankrupt",
  "noBarVolume",
  "belowMinNotional",
  "participationCap",
  "conflictingSignal",
]);
export type SizingRejection = z.infer<typeof SizingRejectionSchema>;

/** Proposed: `RiskConfig` carries no funding model today. */
export const FundingModelSchema = z.enum(["fixedRate", "none"]);
export type FundingModel = z.infer<typeof FundingModelSchema>;

/** Funding has no historical series on CoinGecko, so every accrual says so. */
export const FundingSourceSchema = z.literal("modelled");
export type FundingSource = z.infer<typeof FundingSourceSchema>;

export const AllocationPolicySchema = z.enum(["liquidityFirst", "equalWeight", "riskFirst"]);
export type AllocationPolicy = z.infer<typeof AllocationPolicySchema>;

export const SlippageModelSchema = z.enum(["volumeParticipation", "cpmmLiquidity", "referencePrice"]);
export type SlippageModel = z.infer<typeof SlippageModelSchema>;

export const Sha256Schema = z.string().regex(/^[0-9a-f]{64}$/, "expected a lowercase sha256");
export type Sha256 = z.infer<typeof Sha256Schema>;

export const EpochSecondsSchema = z.number().int().nonnegative();
export type EpochSeconds = z.infer<typeof EpochSecondsSchema>;

export const FixtureProvenanceSchema = z
  .string()
  .regex(
    /^synthetic, generated \d{4}-\d{2}-\d{2} by \S+$/,
    "a fixture must say it is synthetic, when it was generated and by which script",
  );
export type FixtureProvenance = z.infer<typeof FixtureProvenanceSchema>;

export const ProposedMarkerSchema = z.literal("placeholder, not engine output");
export type ProposedMarker = z.infer<typeof ProposedMarkerSchema>;

/** Proposed: the `risk_events` table exists but no writer ships it yet. */
export const RiskSeveritySchema = z.enum(["info", "warning", "halt", "liquidation"]);
export type RiskSeverity = z.infer<typeof RiskSeveritySchema>;

export const RunStatusSchema = z.enum(["queued", "running", "succeeded", "failed"]);
export type RunStatus = z.infer<typeof RunStatusSchema>;

export const PaperStatusSchema = z.enum([
  "starting",
  "running",
  "paused",
  "killed",
  "stopping",
  "stopped",
  "error",
]);
export type PaperStatus = z.infer<typeof PaperStatusSchema>;

export const FeedStatusSchema = z.enum(["fresh", "stale", "unknown"]);
export type FeedStatus = z.infer<typeof FeedStatusSchema>;

export const ExportFormatSchema = z.enum(["csv", "json"]);
export type ExportFormat = z.infer<typeof ExportFormatSchema>;

export const FieldErrorSchema = z.strictObject({
  path: z.string(),
  message: z.string(),
});
export type FieldError = z.infer<typeof FieldErrorSchema>;

export const SolanaClusterSchema = z.enum(["devnet", "mainnet-beta"]);
export type SolanaCluster = z.infer<typeof SolanaClusterSchema>;

export const TIMEFRAME_SECONDS: Readonly<Record<Timeframe, number>> = {
  "1m": 60,
  "5m": 300,
  "15m": 900,
  "1h": 3_600,
  "4h": 14_400,
  "12h": 43_200,
  "1d": 86_400,
};

/** Mirrors `Timeframe.resamples_from`: same or a whole multiple, evenly divisible. */
export function resamplesFrom(frame: Timeframe, base: Timeframe): boolean {
  const frameSeconds = TIMEFRAME_SECONDS[frame];
  const baseSeconds = TIMEFRAME_SECONDS[base];
  return frameSeconds >= baseSeconds && frameSeconds % baseSeconds === 0;
}
