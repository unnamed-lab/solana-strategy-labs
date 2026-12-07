import type { Metadata } from "next";

import { LabScreen } from "@/components/lab/lab-screen";
import type { LabRunResponse } from "@/lib/api/browser";
import {
  FixtureUnavailableError,
  apiMode,
  getCandles,
  getRiskPresets,
  getRun,
  getRunRiskEvents,
  getUniverse,
  listRuns,
} from "@/lib/api/client";
import type { CandleSeries, RunEnvelope, RunSummary } from "@/lib/contract";
import type { InitialCandleWindow } from "@/lib/lab/use-candles";

export const metadata: Metadata = {
  title: "Lab",
};

export const dynamic = "force-dynamic";

/** How many stored runs are inspected for a first paint before falling back. */
const INITIAL_RUN_LOOKUP_LIMIT = 6;
/** The first window is the same size the chart pages in, so paging is continuous. */
const INITIAL_CANDLE_LIMIT = 400;

/**
 * The price chart is the page, so the first candle window is read on the
 * server. Pools with no stored series are a normal answer: the chart says so
 * rather than drawing an empty axis.
 */
async function firstStoredWindow(
  poolIds: string[],
): Promise<InitialCandleWindow> {
  for (const poolId of poolIds) {
    try {
      const series = await getCandles(poolId, { limit: INITIAL_CANDLE_LIMIT });
      if (series.candles.length > 0) {
        return {
          poolId,
          series,
          hasMore: series.candles.length >= INITIAL_CANDLE_LIMIT,
          notice: null,
        };
      }
    } catch (error) {
      if (!(error instanceof FixtureUnavailableError)) throw error;
    }
  }
  return { poolId: poolIds[0] ?? "", series: null, hasMore: false, notice: null };
}

/**
 * A stored run is opened on first paint so the screen is not empty on arrival.
 * It is labelled as a stored run, not as an execution: the ticket is untouched
 * until the reader submits it. Runs that trade the charted pool are preferred,
 * because a trade marker on the chart has to belong to the run below it.
 */
async function initialRunFor(
  runs: readonly RunSummary[],
  poolId: string,
): Promise<{ envelope: RunEnvelope; riskEvents: LabRunResponse["risk_events"]; summary: RunSummary } | null> {
  const candidates = runs.filter((run) => run.status === "succeeded").slice(0, INITIAL_RUN_LOOKUP_LIMIT);
  let fallback: { envelope: RunEnvelope; riskEvents: LabRunResponse["risk_events"]; summary: RunSummary } | null =
    null;

  for (const summary of candidates) {
    const [envelope, risk] = await Promise.all([getRun(summary.id), getRunRiskEvents(summary.id)]);
    const candidate = { envelope, riskEvents: risk.events, summary };
    if (fallback === null) fallback = candidate;
    if (envelope.result.pool_id === poolId) return candidate;
  }

  return fallback;
}

export default async function LabPage({
  searchParams,
}: {
  searchParams: Promise<{ run?: string }>;
}) {
  const params = await searchParams;
  const [universe, presetsDocument, runs] = await Promise.all([
    getUniverse(),
    getRiskPresets(),
    listRuns(),
  ]);
  const initial = await firstStoredWindow(universe.pools.map((pool) => pool.pool_id));

  const requested = params.run === undefined ? null : runs.find((run) => run.id === params.run) ?? null;
  const picked =
    requested === null
      ? await initialRunFor(runs, initial.poolId)
      : {
          summary: requested,
          envelope: await getRun(requested.id),
          riskEvents: (await getRunRiskEvents(requested.id)).events,
        };

  const initialRun: LabRunResponse | null =
    picked === null
      ? null
      : {
          mode: apiMode(),
          run: picked.envelope,
          risk_events: picked.riskEvents,
          notice: `Stored run "${picked.summary.strategy_name}", opened on arrival rather than executed. Every number below came from the engine when the run was made.`,
        };

  return (
    <LabScreen
      universe={universe}
      presets={presetsDocument.presets}
      mode={apiMode()}
      initialPoolId={initial.poolId}
      initialWindow={initial}
      initialRun={initialRun}
    />
  );
}
