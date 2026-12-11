import { z } from "zod";

import { StrategySchema } from "./strategy";

export const SavedStrategySchema = z.strictObject({
  id: z.string().min(1).max(64),
  document: StrategySchema,
  strategy_hash: z.string().regex(/^[a-f0-9]{64}$/),
  revision: z.number().int().positive(),
  created_at: z.number().int().nonnegative(),
  updated_at: z.number().int().nonnegative(),
  archived_at: z.number().int().nonnegative().nullable(),
  builder: z.record(z.string(), z.unknown()).nullable().optional(),
});

export const SavedStrategyEnvelopeSchema = z.strictObject({ strategy: SavedStrategySchema });
export const SavedStrategiesSchema = z.strictObject({ strategies: z.array(SavedStrategySchema) });
export const StrategySessionSchema = z.strictObject({ csrf_token: z.string().min(32).max(128) });
export const CreateSavedStrategySchema = z.strictObject({ document: StrategySchema, builder: z.record(z.string(), z.unknown()).nullable().optional() });
export const UpdateSavedStrategySchema = z.strictObject({
  document: StrategySchema.optional(),
  archived: z.boolean().optional(),
  builder: z.record(z.string(), z.unknown()).nullable().optional(),
  expected_revision: z.number().int().positive(),
}).refine((value) => value.document !== undefined || value.archived !== undefined || value.builder !== undefined, {
  message: "Provide a document or archive state.",
});

export type SavedStrategy = z.infer<typeof SavedStrategySchema>;
