import { z } from "zod";

import {
  EpochSecondsSchema,
  FixtureProvenanceSchema,
  Num,
  ProposedMarkerSchema,
  RiskSeveritySchema,
  RiskStateSchema,
} from "./primitives";
import { RiskConfigDocumentSchema } from "./manifest";

/**
 * The risk event log and the named presets.
 *
 * Live runs carry their final halt state. Older fixtures may omit it, but every
 * event still names the rule, observed value, limit and action.
 */

export const RiskEventValueSchema = z.union([Num, z.string().min(1)]).nullable();
export type RiskEventValue = z.infer<typeof RiskEventValueSchema>;

export const RiskEventSchema = z.strictObject({
  seq: z.number().int().nonnegative(),
  ts: EpochSecondsSchema,
  run_id: z.string().min(1).nullable(),
  session_id: z.string().min(1).nullable(),
  pool_id: z.string().min(1).nullable(),
  rule: z.string().min(1),
  severity: RiskSeveritySchema,
  observed: RiskEventValueSchema,
  limit: RiskEventValueSchema,
  action: z.string().min(1),
  detail: z.string(),
  state_after: RiskStateSchema.nullable(),
});
export type RiskEvent = z.infer<typeof RiskEventSchema>;

export const RiskEventsDocumentSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  _proposed: ProposedMarkerSchema.optional(),
  run_id: z.string().min(1).nullable(),
  /** Legacy fixtures include this; live run documents omit it. */
  session_id: z.string().min(1).nullable().optional(),
  /** The state the run ended in. Null when the run predates the halt engine. */
  state: RiskStateSchema.nullable().optional(),
  events: z.array(RiskEventSchema),
});
export type RiskEventsDocument = z.infer<typeof RiskEventsDocumentSchema>;

export const RiskPresetSchema = z.strictObject({
  id: z.string().min(1),
  name: z.string().min(1),
  description: z.string().min(1),
  config: RiskConfigDocumentSchema,
});
export type RiskPreset = z.infer<typeof RiskPresetSchema>;

export const RiskPresetsDocumentSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  _proposed: ProposedMarkerSchema.optional(),
  presets: z.array(RiskPresetSchema),
});
export type RiskPresetsDocument = z.infer<typeof RiskPresetsDocumentSchema>;
