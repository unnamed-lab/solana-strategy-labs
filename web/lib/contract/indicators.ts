import { z } from "zod";

import { FixtureProvenanceSchema } from "./primitives";

/**
 * The indicator registry, dumped from
 * `backend/src/strategy_lab/strategy/registry/`.
 *
 * The rule builder must never hardcode a second list: parameter bounds, enum
 * options and component outputs come from here, which is the same metadata the
 * DSL validator and the compiler read.
 */

export const ParamTypeSchema = z.enum(["int", "float", "bool", "enum"]);
export type ParamType = z.infer<typeof ParamTypeSchema>;

export const CategorySchema = z.enum([
  "trend",
  "oscillator",
  "volatility",
  "volume",
  "context",
]);
export type Category = z.infer<typeof CategorySchema>;

export const InputFieldSchema = z.enum(["open", "high", "low", "close", "volume", "none"]);
export type InputField = z.infer<typeof InputFieldSchema>;

export const StreamingModeSchema = z.enum(["incremental", "window", "batch_only"]);
export type StreamingMode = z.infer<typeof StreamingModeSchema>;

export const ParamValueSchema = z.union([z.number().finite(), z.boolean(), z.string()]);
export type ParamValue = z.infer<typeof ParamValueSchema>;

export const ParamSpecSchema = z.strictObject({
  name: z.string().min(1),
  type: ParamTypeSchema,
  default: ParamValueSchema.nullable(),
  minimum: z.number().finite().nullable(),
  maximum: z.number().finite().nullable(),
  step: z.number().finite().nullable(),
  options: z.array(z.string()).nullable(),
  doc: z.string(),
});
export type ParamSpec = z.infer<typeof ParamSpecSchema>;

export const IndicatorSpecSchema = z.strictObject({
  name: z.string().min(1),
  display_name: z.string().min(1),
  category: CategorySchema,
  version: z.string().min(1),
  inputs: z.array(InputFieldSchema),
  params: z.array(ParamSpecSchema),
  outputs: z.array(z.string().min(1)).min(1),
  streaming: StreamingModeSchema,
  window_bars: z.number().int().positive().nullable(),
  origin: z.enum(["core", "talib_bridge", "custom"]),
  talib_name: z.string().nullable(),
  audit: z.record(z.string(), z.unknown()),
  /** Derived from `outputs`; the API includes it so the builder need not infer. */
  component_outputs: z.array(z.string()),
});
export type IndicatorSpec = z.infer<typeof IndicatorSpecSchema>;

export const IndicatorCatalogueSchema = z.strictObject({
  fixture: FixtureProvenanceSchema.optional(),
  provenance: z.string().min(1).optional(),
  indicators: z.array(IndicatorSpecSchema),
});
export type IndicatorCatalogue = z.infer<typeof IndicatorCatalogueSchema>;
