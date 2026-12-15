import {
  apiMode,
  getCandles,
  getPools,
  getRun,
  getRunRiskEvents,
  getUniverse,
  listRuns,
} from "@/lib/api/client";
import type { PoolRow, RunSummary, UniverseDocument } from "@/lib/contract";

import { buildRunView, type RunView } from "./runs";

/*
 * Server-side loaders. Pages call these once, then hand plain objects to a
 * client component. Keeping the fold here means the browser never re-fetches a
 * run envelope, and the payload stays small enough to paint immediately.
 */

export interface RunsBundle {
  runs: RunView[];
  mode: "fixtures" | "live";
  pools: PoolRow[];
  /**
   * True when the backend holds more runs than this bundle carries. The screen
   * says so rather than presenting a truncated history as the whole history.
   */
  truncated: boolean;
}

/** The largest page `GET /api/runs` accepts. */
const RUN_PAGE_MAX = 200;
// Keep the original 50-row evidence window. Fetching 200 pairs of evidence
// documents would exhaust the read budget in a single report or settings view.
const EVIDENCE_WINDOW = 50;

/** How many run envelopes are in flight at once, so one page cannot saturate the backend. */
const ENVELOPE_CONCURRENCY = 3;

async function mapLimit<T, R>(
  items: readonly T[],
  limit: number,
  run: (item: T, index: number) => Promise<R>,
): Promise<R[]> {
  const results = new Array<R>(items.length);
  let cursor = 0;
  let failed = false;
  const workers = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (!failed) {
      const index = cursor;
      cursor += 1;
      const item = items[index];
      if (item === undefined) return;
      try {
        results[index] = await run(item, index);
      } catch (error) {
        // Promise.all rejects immediately, but siblings must stop draining the queue too.
        failed = true;
        throw error;
      }
    }
  });
  await Promise.all(workers);
  return results;
}

/**
 * The newest window of run summaries the caller may see.
 *
 * `GET /api/runs` caps a page at 200 and returns no total, so the only honest
 * way to know whether more exist is to ask for one row past the page.
 */
async function loadSummaries(): Promise<{ summaries: RunSummary[]; truncated: boolean }> {
  const first = await listRuns({ limit: RUN_PAGE_MAX, offset: 0 });
  if (first.length < RUN_PAGE_MAX) return { summaries: first, truncated: false };
  const beyond = await listRuns({ limit: 1, offset: RUN_PAGE_MAX });
  return { summaries: first, truncated: beyond.length > 0 };
}

async function loadPools(): Promise<{ pools: PoolRow[]; byId: Map<string, PoolRow> }> {
  try {
    // Decorative labels only: never let the full pools scan (which can outrun
    // the hosted pool budget) stall a list page for two timeout rounds.
    const document = await getPools(undefined, AbortSignal.timeout(8_000));
    const pools = document.pools;
    return { pools, byId: new Map(pools.map((pool) => [pool.pool_id, pool])) };
  } catch {
    // Pool labels only decorate run rows (the fallback is a truncated pool
    // id). The hosted pools scan can time out under pool pressure; that must
    // not take down Runs, Strategies and Reports with it.
    return { pools: [], byId: new Map() };
  }
}

export async function loadRuns({ riskEvents = true, selectedId }: {
  riskEvents?: boolean;
  selectedId?: string;
} = {}): Promise<RunsBundle> {
  const [{ byId, pools }, { summaries, truncated }] = await Promise.all([
    loadPools(),
    loadSummaries(),
  ]);
  const ordered = [...summaries].sort((a, b) => b.created_at - a.created_at);

  const window = ordered.slice(0, riskEvents ? EVIDENCE_WINDOW : 100);
  const selected = selectedId && ordered.find(summary => summary.id === selectedId);
  if (selected && !window.includes(selected)) window.push(selected);

  const runs = await mapLimit(window, ENVELOPE_CONCURRENCY, async (summary) => {
    // Reports and Settings need the evidence log. List views only use the envelope.
    const [run, risk] = await Promise.all([
      getRun(summary.id),
      riskEvents ? getRunRiskEvents(summary.id) : undefined,
    ]);
    return buildRunView({
      run,
      summary,
      pools: byId,
      code: summary.id,
      riskEvents: risk?.events.map((event) => ({
        ts: event.ts,
        rule: event.rule,
        severity: event.severity,
        observed: event.observed,
        limit: event.limit,
        action: event.action,
        detail: event.detail,
        stateAfter: event.state_after,
      })),
    });
  });

  return { runs, mode: apiMode(), pools, truncated: truncated || runs.length < ordered.length };
}

export async function loadRun(runId: string): Promise<RunView | null> {
  const { byId } = await loadPools();
  const { summaries } = await loadSummaries();
  const ordered = [...summaries].sort((a, b) => b.created_at - a.created_at);
  const index = ordered.findIndex((summary) => summary.id === runId);
  if (index === -1) return null;

  const summary = ordered[index];
  if (summary === undefined) return null;

  const [run, risk] = await Promise.all([getRun(runId), getRunRiskEvents(runId)]);
  return buildRunView({
    run,
    summary,
    pools: byId,
    code: summary.id,
    riskEvents: risk.events.map((event) => ({
      ts: event.ts,
      rule: event.rule,
      severity: event.severity,
      observed: event.observed,
      limit: event.limit,
      action: event.action,
      detail: event.detail,
      stateAfter: event.state_after,
    })),
  });
}

/*
 * Grouping is pure, so it lives in `runs.ts` next to the view model. A client
 * component can import it there without pulling the server-only API client
 * into the browser bundle.
 */
export { groupStrategies } from "./runs";
export type { StrategyGroup } from "./runs";

/* ---------------------------------------------------------------- universe */

export interface PoolSeriesView {
  poolId: string;
  timeframe: string;
  candles: { ts: number; o: number; h: number; l: number; c: number; v: number }[];
  lastClose: number;
  /** Change against the close 24 hours before the last bar, or null. */
  change24h: number | null;
  lastTs: number;
}

export interface UniverseBundle {
  universe: UniverseDocument;
  mode: "fixtures" | "live";
  series: Record<string, PoolSeriesView>;
}

/**
 * A pool only gets a price and a chart when a stored candle series exists for
 * it. Everything else stays absent rather than being inferred from a volume
 * figure, because a made-up price is worse than a visible gap.
 */
export async function loadUniverse(): Promise<UniverseBundle> {
  const universe = await getUniverse();

  const entries = await Promise.all(
    universe.pools.map(async (pool) => {
      try {
        const series = await getCandles(pool.pool_id);
        const candles = series.candles;
        const last = candles[candles.length - 1];
        if (last === undefined) return [pool.pool_id, null] as const;

        const dayAgo = last.ts - 86_400;
        const reference = [...candles].reverse().find((candle) => candle.ts <= dayAgo);

        return [
          pool.pool_id,
          {
            poolId: pool.pool_id,
            timeframe: series.timeframe,
            candles: candles.map((candle) => ({
              ts: candle.ts,
              o: candle.o,
              h: candle.h,
              l: candle.l,
              c: candle.c,
              v: candle.v,
            })),
            lastClose: last.c,
            change24h: reference === undefined ? null : last.c / reference.c - 1,
            lastTs: last.ts,
          } satisfies PoolSeriesView,
        ] as const;
      } catch {
        return [pool.pool_id, null] as const;
      }
    }),
  );

  const series: Record<string, PoolSeriesView> = {};
  for (const [poolId, view] of entries) {
    if (view !== null) series[poolId] = view;
  }

  return { universe, mode: apiMode(), series };
}
