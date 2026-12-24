"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactElement } from "react";

import { getStrategySession } from "@/lib/api/strategies";
import { ApiErrorSchema } from "@/lib/contract";
import {
  DatasetsSchema,
  EnqueueResponseSchema,
  ExperimentsSchema,
  JobsSchema,
  ModelsSchema,
  OverviewSchema,
  TransitionResponseSchema,
  type DatasetSummary,
  type ExperimentSummary,
  type JobSummary,
  type ModelAction,
  type ModelSummary,
  type ModelsResponse,
  type Overview,
} from "@/lib/modellab/contracts";
import { Card, CardHeader, EmptyState, GhostButton, Pill, PrimaryButton, Toast } from "@/components/ui/kit";
import { PageHeader } from "@/components/shell/page-header";

type Status = "loading" | "ready" | "error";

interface PendingAction {
  modelId: string;
  action: ModelAction;
}

const ACTION_LABELS: Record<ModelAction, string> = {
  promote: "Promote",
  rollback: "Roll back",
  reject: "Reject",
  archive: "Archive",
  deprecate: "Deprecate",
};

function shortId(value: string): string {
  return value.length > 14 ? value.slice(0, 14) : value;
}

function formatTime(epochSeconds: number): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  }).format(new Date(epochSeconds * 1000));
}

function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function stateTone(state: string): "pos" | "neg" | "accent" | "warn" | "neutral" {
  if (state === "champion" || state === "completed") return "pos";
  if (state === "failed" || state === "rejected") return "neg";
  if (state === "candidate" || state === "running") return "accent";
  if (state === "cancelled") return "warn";
  return "neutral";
}

function holdoutReturn(evaluation: unknown): number | null {
  if (typeof evaluation !== "object" || evaluation === null) return null;
  const segments = (evaluation as { segments?: unknown }).segments;
  if (!Array.isArray(segments)) return null;
  for (const segment of segments) {
    if (typeof segment !== "object" || segment === null) continue;
    const record = segment as { name?: unknown; totalReturn?: unknown };
    if ((record.name === "outOfSample" || record.name === "test") && typeof record.totalReturn === "number") {
      return record.totalReturn;
    }
  }
  return null;
}

function experimentFamily(document: unknown): string {
  if (typeof document === "object" && document !== null) {
    const family = (document as { family?: unknown }).family;
    if (typeof family === "string" && family) return family;
  }
  return "signal-quality";
}

function availableActions(model: ModelSummary, championId: string | null): ModelAction[] {
  switch (model.state) {
    case "candidate":
      return ["promote", "reject"];
    case "champion":
      return ["archive", "deprecate"];
    case "archived":
    case "deprecated":
      return championId && championId !== model.modelId ? ["rollback", "promote"] : ["promote"];
    default:
      return [];
  }
}

async function readJson(response: Response): Promise<unknown> {
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const failure = ApiErrorSchema.safeParse(payload);
    if (failure.success) throw new Error(failure.data.error.message);
    throw new Error("Model Lab could not complete that request. Retry in a moment.");
  }
  return payload;
}

async function fetchJson(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(path, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(20_000)]),
    cache: "no-store",
  });
  return readJson(response);
}

export function ModelLabScreen(): ReactElement {
  const [status, setStatus] = useState<Status>("loading");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([]);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [modelsData, setModelsData] = useState<ModelsResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingAction | null>(null);
  const [reason, setReason] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);

  const load = useCallback(async (signal: AbortSignal) => {
    const [overviewRaw, datasetsRaw, experimentsRaw, jobsRaw, modelsRaw] = await Promise.all([
      fetchJson("/api/modellab/overview", signal),
      fetchJson("/api/modellab/datasets", signal),
      fetchJson("/api/modellab/experiments", signal),
      fetchJson("/api/modellab/jobs", signal),
      fetchJson("/api/modellab/models?family=signal-quality", signal),
    ]);
    setOverview(OverviewSchema.parse(overviewRaw));
    setDatasets(DatasetsSchema.parse(datasetsRaw).datasets);
    setExperiments(ExperimentsSchema.parse(experimentsRaw).experiments);
    setJobs(JobsSchema.parse(jobsRaw).jobs);
    setModelsData(ModelsSchema.parse(modelsRaw));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      load(controller.signal)
        .then(() => setStatus("ready"))
        .catch((error: unknown) => {
          if (controller.signal.aborted) return;
          setStatus("error");
          setErrorMessage(
            error instanceof Error ? error.message : "Model Lab could not be loaded. Retry in a moment.",
          );
        });
    }, 0);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [load, retry]);

  const reload = useCallback(() => {
    setStatus("loading");
    setRetry((value) => value + 1);
  }, []);

  async function csrfHeaders(): Promise<Record<string, string>> {
    const session = await getStrategySession();
    return { "content-type": "application/json", "x-strategy-csrf": session.csrf_token };
  }

  async function submitTransition(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!pending || !reason.trim()) return;
    setBusyKey(pending.modelId);
    setActionError(null);
    try {
      const headers = await csrfHeaders();
      const response = await fetch(
        `/api/modellab/models/${encodeURIComponent(pending.modelId)}/transition`,
        { method: "POST", headers, body: JSON.stringify({ action: pending.action, reason: reason.trim() }) },
      );
      const payload = await readJson(response);
      TransitionResponseSchema.parse(payload);
      setNotice(`${ACTION_LABELS[pending.action]} recorded for model ${shortId(pending.modelId)}.`);
      setPending(null);
      setReason("");
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "That transition could not be recorded. Retry.");
    } finally {
      setBusyKey(null);
    }
  }

  async function queueTraining(experimentId: string): Promise<void> {
    setBusyKey(experimentId);
    setActionError(null);
    try {
      const headers = await csrfHeaders();
      const response = await fetch(
        `/api/modellab/experiments/${encodeURIComponent(experimentId)}/jobs`,
        {
          method: "POST",
          headers,
          body: JSON.stringify({ work: {}, deadline_seconds: 3600, nonce: crypto.randomUUID() }),
        },
      );
      const payload = await readJson(response);
      EnqueueResponseSchema.parse(payload);
      setNotice("Training job queued. The worker picks it up on its next pass.");
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "That job could not be queued. Retry.");
    } finally {
      setBusyKey(null);
    }
  }

  const championId = modelsData?.champion?.modelId ?? null;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Model Lab"
        subtitle="Simulation only. Models earn promotion on held-out evidence, with a recorded reason. Nothing promotes itself."
      />
      <Toast message={notice} onClose={() => setNotice(null)} />

      {status === "loading" ? (
        <div role="status" aria-busy="true" className="space-y-4">
          <span className="sr-only">Loading Model Lab</span>
          <div aria-hidden="true" className="animate-pulse space-y-4 motion-reduce:animate-none">
            <div className="h-28 rounded-card border border-line bg-surface" />
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="h-40 rounded-card border border-line bg-surface" />
              <div className="h-40 rounded-card border border-line bg-surface" />
            </div>
            <div className="h-48 rounded-card border border-line bg-surface" />
          </div>
        </div>
      ) : null}

      {status === "error" ? (
        <div role="alert" className="rounded-card border border-neg/30 bg-neg/10 p-5">
          <p className="text-sm font-medium text-ink">Model Lab could not be loaded</p>
          <p className="mt-1 text-sm text-muted">{errorMessage}</p>
          <div className="mt-3">
            <PrimaryButton onClick={reload}>Retry</PrimaryButton>
          </div>
        </div>
      ) : null}

      {status === "ready" && overview ? (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Champions" hint="One champion per model family. Promotion is an explicit, recorded action." />
              <div className="mt-3 space-y-2">
                {overview.champions.length === 0 ? (
                  <EmptyState
                    title="No champion yet"
                    body="A model becomes champion only when someone promotes it after seeing held-out evidence."
                  />
                ) : (
                  overview.champions.map((champion) => {
                    const held = holdoutReturn(champion.evaluation);
                    return (
                      <div key={champion.modelId} className="flex flex-wrap items-center gap-2 text-sm">
                        <Pill tone="pos">champion</Pill>
                        <span className="font-medium text-ink">{champion.family}</span>
                        <span className="tnum text-muted">{shortId(champion.modelId)}</span>
                        {held !== null ? <span className="tnum text-muted">holdout {formatPercent(held)}</span> : null}
                      </div>
                    );
                  })
                )}
              </div>
            </Card>

            <Card>
              <CardHeader title="Datasets" hint="Exact cached bars bound by content hash. Gaps are counted, never filled." />
              <div className="mt-3 space-y-2">
                {datasets.length === 0 ? (
                  <EmptyState
                    title="No datasets yet"
                    body="Dataset snapshots appear here after a cache-first build from stored bars."
                  />
                ) : (
                  datasets.slice(0, 6).map((dataset) => (
                    <div key={dataset.datasetHash} className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="font-medium text-ink">{dataset.instrumentId}</span>
                      <Pill>{dataset.timeframe}</Pill>
                      <span className="tnum text-muted">
                        {dataset.barCount} bars
                        {dataset.gapCount > 0 ? `, ${dataset.gapCount} gaps` : ""}
                      </span>
                      <span className="tnum text-faint">
                        {formatTime(dataset.windowStart)} to {formatTime(dataset.windowEnd)} UTC
                      </span>
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>

          {actionError ? (
            <p role="alert" className="text-sm text-neg">{actionError}</p>
          ) : null}

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Experiments" hint="Training runs against stored snapshots. Failed jobs keep their reason." />
              <div className="mt-3 space-y-2">
                {experiments.length === 0 ? (
                  <EmptyState
                    title="No experiments yet"
                    body="Experiments appear here once training work is created against a dataset snapshot."
                  />
                ) : (
                  experiments.slice(0, 8).map((experiment) => (
                    <div key={experiment.experimentId} className="flex flex-wrap items-center gap-2 text-sm">
                      <Pill tone={stateTone(experiment.state)}>{experiment.state}</Pill>
                      <span className="tnum text-muted">{shortId(experiment.experimentId)}</span>
                      <span className="text-ink">{experimentFamily(experiment.document)}</span>
                      <span className="tnum text-faint">{formatTime(experiment.createdAt)}</span>
                      {experiment.state === "failed" && experiment.failureReason ? (
                        <span className="w-full text-xs text-neg">{experiment.failureReason}</span>
                      ) : null}
                      {experiment.state === "queued" || experiment.state === "failed" ? (
                        <span className="ml-auto">
                          <GhostButton
                            disabled={busyKey === experiment.experimentId}
                            onClick={() => void queueTraining(experiment.experimentId)}
                          >
                            Queue training
                          </GhostButton>
                        </span>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </Card>

            <Card>
              <CardHeader title="Jobs" hint="Bounded worker jobs. One runs at a time; deadlines fail stale work." />
              <div className="mt-3 space-y-2">
                {jobs.length === 0 ? (
                  <EmptyState
                    title="No jobs yet"
                    body="Queued training appears here with its state and any failure reason."
                  />
                ) : (
                  jobs.slice(0, 8).map((job) => (
                    <div key={job.jobId} className="flex flex-wrap items-center gap-2 text-sm">
                      <Pill tone={stateTone(job.state)}>{job.state}</Pill>
                      <span className="tnum text-muted">{shortId(job.jobId)}</span>
                      <span className="tnum text-faint">exp {shortId(job.experimentId)}</span>
                      {job.failureReason ? <span className="w-full text-xs text-neg">{job.failureReason}</span> : null}
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>

          <Card>
            <CardHeader
              title="Model registry"
              hint="Candidate, champion, rejected, archived or deprecated. Every transition needs a reason and is appended to history."
            />
            <div className="mt-3 space-y-3">
              {!modelsData || modelsData.models.length === 0 ? (
                <EmptyState
                  title="No models registered"
                  body="Trained artifacts appear here as candidates after a training job completes."
                />
              ) : (
                modelsData.models.map((model) => {
                  const held = holdoutReturn(model.evaluation);
                  const isPending = pending?.modelId === model.modelId;
                  return (
                    <div key={model.modelId} className="rounded-input border border-line bg-surface-2 p-3">
                      <div className="flex flex-wrap items-center gap-2 text-sm">
                        <Pill tone={stateTone(model.state)}>{model.state}</Pill>
                        <span className="tnum text-muted">{shortId(model.modelId)}</span>
                        <span className="tnum text-faint">artifact {shortId(model.artifactHash)}</span>
                        {held !== null ? (
                          <span className="tnum text-muted">holdout {formatPercent(held)}</span>
                        ) : null}
                        <span className="tnum text-faint">{formatTime(model.createdAt)}</span>
                        <span className="ml-auto flex flex-wrap gap-2">
                          {availableActions(model, championId).map((action) => (
                            <GhostButton
                              key={action}
                              disabled={busyKey === model.modelId}
                              onClick={() => { setPending({ modelId: model.modelId, action }); setReason(""); setActionError(null); }}
                            >
                              {ACTION_LABELS[action]}
                            </GhostButton>
                          ))}
                        </span>
                      </div>
                      {model.state === "rejected" ? (
                        <p className="mt-1 text-xs text-muted">Rejected models stay rejected. Train a new candidate instead.</p>
                      ) : null}
                      {isPending ? (
                        <form onSubmit={(event) => void submitTransition(event)} className="mt-3 space-y-2">
                          <label htmlFor={`reason-${model.modelId}`} className="block text-xs font-medium text-muted">
                            Reason for {ACTION_LABELS[pending.action].toLowerCase()} (required, recorded with the transition)
                          </label>
                          <input
                            id={`reason-${model.modelId}`}
                            type="text"
                            autoComplete="off"
                            required
                            maxLength={500}
                            value={reason}
                            onChange={(event) => setReason(event.target.value)}
                            placeholder="e.g. Holdout beats the champion on return and drawdown"
                            className="min-h-11 w-full rounded-input border border-line-strong bg-surface-2 px-3 text-sm text-ink placeholder:text-faint focus:border-accent-line"
                          />
                          <div className="flex flex-wrap gap-2">
                            <PrimaryButton type="submit" disabled={busyKey === model.modelId || !reason.trim()}>
                              {busyKey === model.modelId ? "Recording" : `${ACTION_LABELS[pending.action]} model`}
                            </PrimaryButton>
                            <GhostButton type="button" onClick={() => setPending(null)}>Cancel</GhostButton>
                          </div>
                        </form>
                      ) : null}
                    </div>
                  );
                })
              )}
            </div>
          </Card>
        </>
      ) : null}
    </div>
  );
}
