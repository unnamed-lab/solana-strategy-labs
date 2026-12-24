import type { Metadata } from "next";
import Link from "next/link";
import type { ReactElement } from "react";

import { ResearchLab } from "@/components/lab/research-lab";
import { LabGate } from "@/components/shell/lab-gate";
import { CompletedRun } from "@/components/lab/completed-run";
import { ApiClientError, apiMode, getRiskPresets, getRun, getRunRiskEvents, getUniversePool } from "@/lib/api/client";
import { LabMarketPreview } from "@/components/universe/lab-market-preview";
import { validateLabHandoff, type LabPoolHints } from "@/lib/universe/handoff";

export const metadata: Metadata = { title: "Lab" };
export const dynamic = "force-dynamic";

export default async function LabPage({ searchParams }: {
  searchParams: Promise<LabPoolHints & { run?: string; strategy?: string }>;
}): Promise<ReactElement> {
  const params = await searchParams;
  let handoffBlocked = false;
  if (params.source && !params.run) {
    try {
      const detail = await getUniversePool(params.pool ?? "");
      validateLabHandoff(params, detail.pool);
    } catch {
      // Do not preselect the pool, but still render the Lab and preview. The
      // client preview retries the same lookup in the browser and explains a
      // mismatch; the Lab's own dataset validation remains the run gate.
      handoffBlocked = true;
    }
  }
  let content: Awaited<ReturnType<typeof loadLab>>;
  try {
    content = await loadLab(params.run);
  } catch (error) {
    if (!(error instanceof ApiClientError)) throw error;
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
    return <section className="space-y-4 rounded-card border border-line bg-surface p-6">
      <h1 className="text-2xl font-medium text-ink">{error.code === "backend_unreachable" ? "The data service is offline" : params.run ? "This run is unavailable" : "The Lab could not load stored data"}</h1>
      <p role="alert" className="max-w-prose text-sm leading-6 text-muted">No prices or results have been substituted. Check the data service and retry. Simulation only.</p>
      <Link className="inline-flex min-h-11 items-center text-accent underline" href={`/lab${query.size ? `?${query}` : ""}`}>Retry Lab</Link>
      <details><summary className="min-h-11 cursor-pointer text-sm text-ink">Local setup and recovery</summary><p className="text-sm text-muted">Start <code>pnpm api</code> alongside the web app. Check the server-only backend address. Retrying reads the local cache, not CoinGecko.</p></details>
    </section>;
  }
  return <LabGate>{content.kind === "run" ? <CompletedRun data={{ run: content.run, risk_events: content.risk.events, mode: apiMode(), notice: null }} />
    : <><ResearchLab key={`${params.strategy ?? ""}:${params.pool ?? ""}:${params.timeframe ?? ""}`} presets={content.presets.presets} mode={apiMode()} initialInterval={params.timeframe} initialStrategyId={params.strategy ?? ""} initialPoolId={handoffBlocked ? "" : params.pool ?? ""} openedAt={content.openedAt} />{params.source ? <LabMarketPreview key={`${params.pool}:${params.timeframe}`} hints={params} /> : null}</>}</LabGate>;
}

async function loadLab(runId?: string) {
  if (runId) {
    const [run, risk] = await Promise.all([getRun(runId), getRunRiskEvents(runId)]);
    return { kind: "run" as const, run, risk };
  }
  return { kind: "setup" as const, presets: await getRiskPresets(), openedAt: Date.now() / 1000 };
}
