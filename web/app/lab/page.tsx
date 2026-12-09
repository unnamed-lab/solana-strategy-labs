import type { Metadata } from "next";
import type { ReactElement } from "react";

import { LabScreen } from "@/components/lab/lab-screen";
import { MarketBrowser } from "@/components/markets/market-browser";
import { StrategyDisclosure } from "@/components/markets/strategy-disclosure";
import { Panel } from "@/components/ui/primitives";
import type { LabRunResponse } from "@/lib/api/browser";
import {
  ApiClientError,
  FixtureUnavailableError,
  apiMode,
  getCandles,
  getPools,
  getRiskPresets,
  getRun,
  getRunRiskEvents,
  getUniverse,
  listRuns,
} from "@/lib/api/client";
import type { PoolRow, RunEnvelope } from "@/lib/contract";
import type { InitialCandleWindow } from "@/lib/lab/use-candles";

export const metadata: Metadata = {
  title: "Lab",
};

export const dynamic = "force-dynamic";

/** How many stored runs are inspected for a first paint before falling back. */
const INITIAL_RUN_LOOKUP_LIMIT = 6;
const INITIAL_CANDLE_LOOKUP_LIMIT = 6;
/** The first window is the same size the chart pages in, so paging is continuous. */
const INITIAL_CANDLE_LIMIT = 400;
const MIN_INITIAL_CANDLES = 150;

/**
 * The price chart is the page, so the first candle window is read on the
 * server. Pools with no stored series are a normal answer: the chart says so
 * rather than drawing an empty axis.
 *
 * Discovery does not imply candle coverage. Skip known-empty pools and bound
 * probing of legacy coverage, so one page cannot exhaust the candle rate limit.
 */
async function firstStoredWindow(
  pools: readonly PoolRow[],
  storedRuns: readonly { envelope: RunEnvelope }[],
): Promise<InitialCandleWindow> {
  const reportedRows = new Map<string, number>();
  for (const { envelope } of storedRuns) {
    for (const [key, quality] of Object.entries(envelope.manifest.validation.candles)) {
      if (!key.endsWith(":15m")) continue;
      const id = key.slice(0, -4);
      reportedRows.set(id, Math.max(reportedRows.get(id) ?? 0, quality.rows));
    }
  }
  const seeded = pools.filter((pool) => pool.last_bar_ts != null);
  const legacy = pools.filter((pool) => pool.last_bar_ts === undefined);
  const rank = (pool: PoolRow): number => pool.quality?.rows ?? reportedRows.get(pool.pool_id) ?? 0;
  const ordered = [...seeded, ...legacy].sort((a, b) => rank(b) - rank(a)).slice(0, INITIAL_CANDLE_LOOKUP_LIMIT);
  let best: InitialCandleWindow | null = null;

  for (const pool of ordered) {
    try {
      const series = await getCandles(pool.pool_id, { limit: INITIAL_CANDLE_LIMIT });
      if (series.candles.length > 0) {
        const candidate = {
          poolId: pool.pool_id,
          series,
          hasMore: series.has_more ?? series.candles.length >= INITIAL_CANDLE_LIMIT,
          notice: series.candles.length < MIN_INITIAL_CANDLES
            ? `Only ${series.candles.length} stored 15m ${series.candles.length === 1 ? "candle is" : "candles are"} available. This is limited history, not a chart failure. Choose another cached pool for more price action.`
            : null,
        };
        if (series.candles.length >= MIN_INITIAL_CANDLES) return candidate;
        if ((best?.series?.candles.length ?? 0) < series.candles.length) best = candidate;
      }
    } catch (error) {
      if (
        !(error instanceof FixtureUnavailableError) &&
        !(error instanceof ApiClientError && error.status === 404 && error.code === "no_data")
      ) {
        throw error;
      }
    }
  }
  if (best !== null) return best;
  return {
    poolId: ordered[0]?.pool_id ?? pools[0]?.pool_id ?? "",
    series: null,
    hasMore: false,
    notice: null,
  };
}

/**
 * A stored run is opened on first paint so the screen is not empty on arrival.
 * It is labelled as a stored run, not as an execution: the ticket is untouched
 * until the reader submits it. Runs that trade the charted pool are preferred,
 * because a trade marker on the chart has to belong to the run below it.
 */
export default async function LabPage({
  searchParams,
}: {
  searchParams: Promise<{ run?: string; strategy?: string }>;
}): Promise<ReactElement> {
  const params = await searchParams;
  return (
    <div className="space-y-4">
      <MarketBrowser />
      <StrategyDisclosure open={params.run !== undefined || params.strategy !== undefined}>
        {await loadSolanaLab(params)}
      </StrategyDisclosure>
    </div>
  );
}

async function loadSolanaLab(params: { run?: string; strategy?: string }): Promise<ReactElement> {
  try {
    return await loadLab(params);
  } catch (error) {
    if (!(error instanceof ApiClientError)) throw error;
    const retryParams = new URLSearchParams();
    if (params.run !== undefined) retryParams.set("run", params.run);
    if (params.strategy !== undefined) retryParams.set("strategy", params.strategy);
    const retryHref = retryParams.size ? `/lab?${retryParams.toString()}` : "/lab";
    return (
      <div className="space-y-4">
        <header>
          <h2 className="text-[20px] font-medium text-ink">Solana pool strategy lab</h2>
          <p className="mt-1 text-[13px] text-muted">Simulation only. Real stored pool history.</p>
        </header>
        <Panel className="space-y-4 px-5 py-6">
          <div role="status" className="space-y-2">
            <h2 className="text-[16px] font-medium text-ink">
              {error.code === "backend_unreachable" ? "The data service is offline" : "The Lab could not load stored data"}
            </h2>
            <p className="max-w-prose text-[13px] leading-6 text-muted">
              {error.code === "backend_unreachable"
                ? "The Lab could not reach its backend. No prices or results are shown until the real data service responds."
                : "The data service could not provide a valid Lab response. Nothing has been replaced with generated prices or results."}
            </p>
          </div>
          <a href={retryHref} className="inline-flex min-h-11 items-center rounded-full border border-line-strong bg-surface-2 px-5 text-[13px] font-medium text-ink transition-colors hover:bg-surface-3 focus-visible:outline-2 focus-visible:outline-accent">
            Retry Lab
          </a>
          <details className="max-w-prose border-t border-line pt-3 text-[12px] leading-6 text-muted">
            <summary className="min-h-11 cursor-pointer rounded-input text-ink focus-visible:outline-2 focus-visible:outline-accent">Local setup and recovery</summary>
            <ol className="list-decimal space-y-2 pl-5">
              <li>From the repository root, start the data service with <code className="text-ink">pnpm api</code> and keep it running alongside the web app.</li>
              <li>If the backend runs elsewhere, configure the server-only <code className="text-ink">API_BASE_URL</code> and restart the web app.</li>
              <li>Keep <code className="text-ink">API_MODE=live</code>. If the cache has no universe or candles, the operator must seed real history through the documented ingestion commands before retrying.</li>
            </ol>
            <p className="mt-2">Retrying reads the local cache. It does not call CoinGecko or generate a fallback dataset.</p>
          </details>
        </Panel>
      </div>
    );
  }
}

async function loadLab(params: { run?: string; strategy?: string }): Promise<ReactElement> {
  const [universe, catalogue, presetsDocument, runs] = await Promise.all([
    getUniverse(),
    getPools(),
    getRiskPresets(),
    listRuns(),
  ]);
  const requested = params.run === undefined ? null : runs.find((run) => run.id === params.run) ?? null;
  const summaries = runs.filter((run) => run.status === "succeeded").slice(0, INITIAL_RUN_LOOKUP_LIMIT);
  if (requested !== null && !summaries.some((run) => run.id === requested.id)) summaries.push(requested);
  const storedRuns = await Promise.all(summaries.map(async (summary) => ({ summary, envelope: await getRun(summary.id) })));
  const availablePools = [...new Map([...universe.pools, ...catalogue.pools].map((pool) => [pool.pool_id, pool])).values()];
  const initial = await firstStoredWindow(availablePools, storedRuns);
  const picked =
    requested === null
      ? storedRuns.find(({ envelope }) => Object.keys(envelope.manifest.candle_hashes).some((key) => key.startsWith(`${initial.poolId}:`))) ?? storedRuns[0] ?? null
      : storedRuns.find(({ summary }) => summary.id === requested.id) ?? null;
  const risk = picked === null ? null : await getRunRiskEvents(picked.summary.id);

  const initialRun: LabRunResponse | null =
    picked === null
      ? null
      : {
          mode: apiMode(),
          run: picked.envelope,
          risk_events: risk?.events ?? [],
          notice: `Stored run "${picked.summary.strategy_name}", opened on arrival rather than executed. Every number below came from the engine when the run was made.`,
        };

  return (
    <LabScreen
      universe={universe}
      availablePools={availablePools}
      presets={presetsDocument.presets}
      mode={apiMode()}
      initialPoolId={initial.poolId}
      initialWindow={initial}
      initialRun={initialRun}
      savedStrategyId={params.strategy ?? null}
    />
  );
}
