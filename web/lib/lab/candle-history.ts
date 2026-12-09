import { getCandleSeries, type CandleResponse } from "@/lib/api/browser";
import type { CandleSeries } from "@/lib/contract";

import { mergeCandleRows } from "./candles";
import { DEFAULT_TIMEFRAME, type ChartTimeframe } from "./timeframes";

export interface CandleWindowState {
  poolId: string;
  timeframe: ChartTimeframe;
  status: "loading" | "ready" | "missing" | "error";
  series: CandleSeries | null;
  notice: string | null;
  hasMore: boolean;
  loadingOlder: boolean;
  olderError: string | null;
  exhausted: boolean;
}

export interface InitialCandleWindow {
  poolId: string;
  series: CandleSeries | null;
  hasMore: boolean;
  notice?: string | null;
}

export const CANDLE_PAGE_LIMIT = 400;

export function emptyCandleWindow(poolId: string, timeframe: ChartTimeframe): CandleWindowState {
  return {
    poolId, timeframe, status: "loading", series: null, notice: null,
    hasMore: false, loadingOlder: false, olderError: null, exhausted: false,
  };
}

/** Selection-scoped history: old requests can finish, but cannot publish or unlock a new selection. */
export function createCandleHistory(
  poolId: string,
  timeframe: ChartTimeframe,
  initial: InitialCandleWindow | null,
  readPage: typeof getCandleSeries = getCandleSeries,
) {
  let state = emptyCandleWindow(poolId, timeframe);
  if (initial?.poolId === poolId && (initial.series?.timeframe ?? DEFAULT_TIMEFRAME) === timeframe) {
    state = {
      ...state, status: initial.series === null || initial.series.candles.length === 0 ? "missing" : "ready",
      series: initial.series, notice: initial.notice ?? null,
      hasMore: initial.hasMore, exhausted: !initial.hasMore,
    };
  }
  let generation = 0;
  let flight: object | null = null;
  const listeners = new Set<() => void>();

  function publish(next: CandleWindowState): void {
    state = next;
    for (const listener of listeners) listener();
  }

  async function fetchPage(before?: number): Promise<void> {
    if (flight !== null) return;
    const token = {};
    flight = token;
    const version = generation;
    const selection = state;
    const older = before !== undefined;
    if (older) publish({ ...state, loadingOlder: true, olderError: null });
    try {
      const response: CandleResponse = await readPage(selection.poolId, {
        timeframe: selection.timeframe, before, limit: CANDLE_PAGE_LIMIT,
      });
      if (version !== generation) return;
      const series = response.series;
      if (series !== null && (series.pool_id !== selection.poolId || series.timeframe !== selection.timeframe)) {
        throw new Error("Candle response belongs to another pool or interval");
      }
      if (before !== undefined && state.series !== null) {
        const incoming = (series?.candles ?? []).filter((row) => row.ts < before);
        const merged = mergeCandleRows(state.series.candles, incoming);
        const hasMore = merged.added > 0 && response.has_more;
        const verifiedOrigin = state.series.provider === "coingecko" && series?.provider === "coingecko";
        const mixedSource = merged.added > 0 && state.series.source_timeframe !== series?.source_timeframe;
        publish({
          ...state, series: {
            ...state.series, has_more: hasMore, candles: merged.candles,
            ...(merged.added > 0 ? {
              provider: verifiedOrigin ? "coingecko" : "unknown",
              ...(!verifiedOrigin ? { provenance: "Local cached history includes bars whose origin is unverified." } : {}),
              ...(mixedSource ? { source_timeframe: null, provenance: verifiedOrigin ? "Verified CoinGecko cache history, with different native or derived sources across pages." : "Local cache uses different page sources; origin unverified." } : {}),
            } : {}),
            oldest_ts: merged.candles[0]?.ts ?? null,
            next_end: hasMore ? merged.candles[0]?.ts ?? null : null,
          },
          hasMore, exhausted: !hasMore, loadingOlder: false, olderError: null,
        });
      } else {
        const merged = mergeCandleRows([], series?.candles ?? []);
        const missing = series === null || merged.candles.length === 0;
        publish({
          ...state, status: missing ? "missing" : "ready",
          series: series === null ? null : { ...series, candles: merged.candles },
          notice: response.notice, hasMore: !missing && response.has_more,
          exhausted: missing || !response.has_more,
        });
      }
    } catch {
      if (version !== generation) return;
      publish(older ? {
        ...state, loadingOlder: false,
        olderError: "Older bars could not be read. The chart still holds what it had.",
      } : {
        ...state, status: "error", series: null, hasMore: false,
        notice: "The candle series could not be read. Retry the stored history request.",
      });
    } finally {
      if (flight === token) flight = null;
    }
  }

  function loadOlder(): void {
    if (state.status !== "ready" || state.series === null || !state.hasMore || flight !== null) return;
    const oldest = state.series.candles[0]?.ts;
    if (oldest !== undefined) void fetchPage(oldest);
  }

  return {
    getSnapshot: (): CandleWindowState => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    select(nextPool: string, nextTimeframe: ChartTimeframe): void {
      if (state.poolId === nextPool && state.timeframe === nextTimeframe) {
        if (state.status === "loading" && nextPool !== "") void fetchPage();
        return;
      }
      generation += 1;
      flight = null;
      publish(emptyCandleWindow(nextPool, nextTimeframe));
      if (nextPool !== "") void fetchPage();
    },
    loadOlder,
    retry(): void {
      if (flight !== null) return;
      publish({ ...emptyCandleWindow(state.poolId, state.timeframe) });
      if (state.poolId !== "") void fetchPage();
    },
  };
}
