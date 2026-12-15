import Link from "next/link";
import type { ReactElement } from "react";

import { CompletedRun } from "@/components/lab/completed-run";
import { PageHeader } from "@/components/shell/page-header";
import { ApiClientError, apiMode, getRun, getRunRiskEvents } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export default async function ResearchPage({ params }: { params: Promise<{ id: string }> }): Promise<ReactElement> {
  const { id } = await params;
  let loaded: Awaited<ReturnType<typeof loadRun>>;
  try {
    loaded = await loadRun(id);
  } catch (error) {
    if (!(error instanceof ApiClientError) || error.code === "contract_mismatch") throw error;
    const inaccessible = [401, 403, 404].includes(error.status);
    return <div className="space-y-4">
      <PageHeader title="Backtest results" subtitle="Simulation only" />
      <section className="space-y-3 rounded-card border border-line bg-surface p-6" aria-labelledby="run-unavailable">
        <h2 id="run-unavailable" className="text-lg font-medium text-ink">Run unavailable</h2>
        <p className="max-w-prose text-sm leading-6 text-muted">{inaccessible
          ? "This run is missing or not accessible in this session. Open run history in the browser session that created it, or sign in with its owning wallet."
          : "The stored result could not be read. Retry later or return to run history. No result has been changed."}</p>
        <Link href="/runs" className="inline-flex min-h-11 items-center text-sm text-accent underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">Open run history</Link>
      </section>
    </div>;
  }
  return <CompletedRun data={{ run: loaded.run, risk_events: loaded.risk.events, mode: apiMode(), notice: null }} />;
}

async function loadRun(id: string) {
  const [run, risk] = await Promise.all([getRun(id), getRunRiskEvents(id)]);
  return { run, risk };
}
