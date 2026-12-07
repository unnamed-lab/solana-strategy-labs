import {
  apiMode,
  getCandles,
  getPools,
  getRun,
  getRunRiskEvents,
  getUniverse,
  listRuns,
} from "@/lib/api/client";
import type { PoolRow, UniverseDocument } from "@/lib/contract";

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
}

async function loadPools(): Promise<{ pools: PoolRow[]; byId: Map<string, PoolRow> }> {
  const document = await getPools();
  const pools = document.pools;
  return { pools, byId: new Map(pools.map((pool) => [pool.pool_id, pool])) };
}

export async function loadRuns(): Promise<RunsBundle> {
  const [{ byId, pools }, summaries] = await Promise.all([loadPools(), listRuns()]);
  const ordered = [...summaries].sort((a, b) => b.created_at - a.created_at);

  const runs = await Promise.all(
    ordered.map(async (summary, index) => {
      const [run, risk] = await Promise.all([getRun(summary.id), getRunRiskEvents(summary.id)]);
      return buildRunView({
        run,
        summary,
        pools: byId,
        code: `R-${String(ordered.length - index).padStart(4, "0")}`,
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
    }),
  );

  return { runs, mode: apiMode(), pools };
}

export async function loadRun(runId: string): Promise<RunView | null> {
  const { byId, pools } = await loadPools();
  const summaries = await listRuns();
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
    code: `R-${String(ordered.length - index).padStart(4, "0")}`,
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
