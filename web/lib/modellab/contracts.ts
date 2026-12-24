import { z } from "zod";

export const DatasetSummarySchema = z.object({
  schema: z.string().optional(),
  instrumentId: z.string(),
  kind: z.string(),
  provider: z.string(),
  timeframe: z.string(),
  windowStart: z.number(),
  windowEnd: z.number(),
  barCount: z.number(),
  expectedBars: z.number().optional(),
  gapCount: z.number(),
  flaggedBars: z.number().optional(),
  volumeUnit: z.string(),
  candleHash: z.string().optional(),
  datasetHash: z.string(),
});
export type DatasetSummary = z.infer<typeof DatasetSummarySchema>;

export const ModelSummarySchema = z.object({
  modelId: z.string(),
  owner: z.string().optional(),
  experimentId: z.string(),
  family: z.string(),
  artifactHash: z.string(),
  state: z.string(),
  evaluation: z.unknown(),
  createdAt: z.number(),
  updatedAt: z.number(),
});
export type ModelSummary = z.infer<typeof ModelSummarySchema>;

export const CountByStateSchema = z.object({
  count: z.number(),
  byState: z.record(z.string(), z.number()),
});

export const OverviewSchema = z.object({
  simulationOnly: z.literal(true),
  owner: z.string(),
  datasets: z.object({
    count: z.number(),
    latest: z.array(DatasetSummarySchema),
  }),
  experiments: CountByStateSchema,
  jobs: CountByStateSchema,
  families: z.array(z.string()),
  champions: z.array(ModelSummarySchema),
});
export type Overview = z.infer<typeof OverviewSchema>;

export const DatasetsSchema = z.object({ datasets: z.array(DatasetSummarySchema) });

export const ExperimentSummarySchema = z.object({
  experimentId: z.string(),
  owner: z.string(),
  datasetHash: z.string(),
  state: z.string(),
  document: z.unknown(),
  metrics: z.unknown().nullable(),
  failureReason: z.string().nullable(),
  createdAt: z.number(),
  updatedAt: z.number(),
});
export type ExperimentSummary = z.infer<typeof ExperimentSummarySchema>;

export const ExperimentsSchema = z.object({
  experiments: z.array(ExperimentSummarySchema),
});

export const JobSummarySchema = z.object({
  jobId: z.string(),
  experimentId: z.string(),
  state: z.string(),
  createdAt: z.number(),
  deadline: z.number(),
  failureReason: z.string().nullable(),
});
export type JobSummary = z.infer<typeof JobSummarySchema>;

export const JobsSchema = z.object({ jobs: z.array(JobSummarySchema) });

export const ModelsSchema = z.object({
  family: z.string(),
  models: z.array(ModelSummarySchema),
  champion: ModelSummarySchema.nullable(),
});
export type ModelsResponse = z.infer<typeof ModelsSchema>;

export const TransitionRequestSchema = z.strictObject({
  action: z.enum(["promote", "rollback", "reject", "archive", "deprecate"]),
  reason: z.string().trim().min(1).max(500),
});
export type TransitionRequest = z.infer<typeof TransitionRequestSchema>;
export type ModelAction = TransitionRequest["action"];

export const TransitionResponseSchema = z.object({
  modelId: z.string(),
  state: z.string(),
});

export const EnqueueRequestSchema = z.strictObject({
  work: z.record(z.string(), z.unknown()).default({}),
  deadline_seconds: z.number().int().min(60).max(86_400).default(3600),
  nonce: z.string().min(1).max(120),
});

export const EnqueueResponseSchema = z.object({
  jobId: z.string(),
  experimentId: z.string(),
  state: z.string(),
});
