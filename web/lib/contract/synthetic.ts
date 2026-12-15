import { z } from "zod";

export const SyntheticConfigSchema = z.object({
  name: z.string().min(1).max(80), seed: z.number().int().min(0).max(4294967295),
  start: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  timeframe: z.enum(["1m", "5m", "15m", "1h", "4h", "1d"]),
  mode: z.enum(["comprehensive", "focused"]),
  scenario: z.enum(["clean", "noisy", "unconfirmed", "failed", "near_miss", "ambiguous", "insufficient"]),
  starting_price: z.number().min(0.0001).max(1e6), noise: z.number().min(0).max(1), gaps: z.boolean(),
});
export type SyntheticConfig = z.infer<typeof SyntheticConfigSchema>;
const finite = z.number().finite();
export const SyntheticCandleSchema = z.object({ ts: z.number().int(), o: finite.positive(),
  h: finite.positive(), l: finite.positive(), c: finite.positive(), v: finite.nonnegative(), flags: z.number().int() });
const PivotSchema = z.object({ kind: z.enum(["high", "low"]), index: z.number().int(),
  timestamp: z.number().int(), price: finite, confirmed_index: z.number().int(), known_at_ts: z.number().int() });
const EventSchema = z.object({ id: z.string(), pattern_id: z.string(), candle_index: z.number().int(),
  candle_ts: z.number().int(), known_at_ts: z.number().int(),
  previous_state: z.enum(["confirmed", "breakout", "invalidated", "expired"]).nullable(),
  state: z.enum(["confirmed", "breakout", "invalidated", "expired"]), reason: z.string(),
  boundary: z.object({first: PivotSchema, second: PivotSchema}), boundary_price: finite,
  threshold_price: finite.nullable(), detected_at_ts: z.number().int(), confirmed_at_ts: z.number().int(),
  detector_version: z.string(), config_fingerprint: z.string(),
});
export const FormationEventSchema = z.object({
  id: z.string(), pattern_id: z.string(), kind: z.string(), family: z.string(),
  state: z.enum(["forming", "confirmed", "breakout", "retest", "invalidated", "expired"]),
  candle_index: z.number().int(), candle_ts: z.number().int(), known_at_ts: z.number().int(),
  confirmed_at_ts: z.number().int().nullable(), reason: z.string(),
  quality: z.enum(["low", "medium", "high"]), score: finite,
  evidence: z.record(z.string(), z.unknown()),
  boundaries: z.array(z.object({ role: z.enum(["support", "resistance", "neckline"]), first: PivotSchema, second: PivotSchema })),
});
export type FormationEvent = z.infer<typeof FormationEventSchema>;
export const DetectionSettingsSchema = z.strictObject({
  confirmation_touches: z.number().int().min(3).max(6),
  min_duration_bars: z.number().int().min(4).max(100),
  touch_tolerance_atr: z.number().min(0.01).max(0.25),
  pivot_span: z.number().int().min(1).max(4).default(2),
  min_reaction_atr: z.number().min(0.1).max(5).default(0.5),
});
export type DetectionSettings = z.infer<typeof DetectionSettingsSchema>;
export const FormationResultSchema = z.object({
  version: z.string(), config: z.record(z.string(),z.unknown()), events: z.array(FormationEventSchema),
  processed: z.number().int().nonnegative(), pivots: z.array(PivotSchema),
  rejections: z.array(z.tuple([z.number().int().nonnegative(), z.string(), z.number().int().positive()])),
});
export type FormationResult = z.infer<typeof FormationResultSchema>;
const TruthSchema = z.object({id: z.string(), pattern_id:z.string(), family:z.string(), scenario:z.string(),
  polarity:z.enum(["positive", "negative", "ambiguous"]), start_index:z.number().int(),end_index:z.number().int(),
  anchor_indices:z.array(z.number().int()),anchor_prices:z.array(finite),identifiable_index:z.number().int().nullable(),
  confirmation_index:z.number().int().nullable(),breakout_index:z.number().int().nullable(),
  invalidation_index:z.number().int().nullable(),expected_rejection:z.string().nullable()});
const CaseSchema = z.object({scenario_id:z.string(),scenario:z.string(),polarity:z.string(),verdict:z.string(),
  prediction_id:z.string().nullable(),expected_breakout_index:z.number().int().nullable(),actual_breakout_index:z.number().int().nullable(),
  timing_error_bars:finite.nullable(),geometry:z.object({relative_boundary_error:finite.nullable(),anchor_precision:finite.nullable(),
    anchor_recall:finite.nullable(),slope_correct:z.boolean().nullable()}).nullable(),rejection_requirement:z.string().nullable()});
const EvaluationSchema = z.object({ version:z.string(), target:z.string(),positive_cases:z.number().int(),negative_cases:z.number().int(),ambiguous_cases:z.number().int(),
  true_positive:z.number().int(),false_positive:z.number().int(),false_negative:z.number().int(),true_negative:z.number().int(),
  precision:finite.nullable(),recall:finite.nullable(),f1:finite.nullable(),false_positive_rate:finite.nullable(),miss_rate:finite.nullable(),
  unscored_predictions:z.number().int(),boundary_error_mean:finite.nullable(),geometry_samples:z.number().int(),
  timing_error_abs_mean_bars:finite.nullable(),timing_samples:z.number().int(),premature_detections:z.number().int(),
  confidence_note:z.string(),cases:z.array(CaseSchema),matching_policy:z.object({time_tolerance_bars:finite,relative_price_tolerance:finite,scope:z.string()})});
export const SyntheticCoverageSchema = z.object({version:z.string(),hash:z.string(),total:z.number().int(),fully_supported:z.number().int(),partial:z.number().int(),
  patterns:z.array(z.object({id:z.string(),name:z.string(),family:z.string(),specification_status:z.string(),runtime:z.enum(["partial","unsupported"]),reason:z.string()}))});
export const SyntheticExperimentSchema = z.object({schema:z.literal("synthetic-experiment/v1"),
  manifest:z.record(z.string(),z.unknown()),candles:z.array(SyntheticCandleSchema).max(40000),ground_truth:z.array(TruthSchema),
   predictions:z.object({detector_version:z.string(),config_fingerprint:z.string(),pivots:z.array(PivotSchema),events:z.array(EventSchema)}).nullable(),
   formations:FormationResultSchema.partial({ processed: true, pivots: true, rejections: true }).nullable().optional(),
  evaluation:EvaluationSchema.nullable(),audit:z.object({checked_prefixes:z.number().int(),violations:z.number().int(),exhaustive:z.boolean(),
    incremental_engine:z.boolean(),first_difference_index:z.number().int().nullable()}).nullable(),coverage:SyntheticCoverageSchema,limitations:z.array(z.string())});
export type SyntheticExperiment = z.infer<typeof SyntheticExperimentSchema>;
export type SyntheticEvent = z.infer<typeof EventSchema>;
