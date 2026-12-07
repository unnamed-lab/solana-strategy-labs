"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getCandleSeries } from "@/lib/api/browser";
import type { CandleSeries } from "@/lib/contract";

import { mergeCandleRows } from "./candles";
import {
  CHART_TIMEFRAME_SECONDS,
  DEFAULT_TIMEFRAME,
  desiredWindowBars,
  secondsOfTimeframeLabel,
  type ChartTimeframe,
} from "./timeframes";

/**
 * One pool's candle window, and the pages that extend it backwards.
 *
 * The window is real cache: every page is a read of stored bars with an
 * exclusive `before`, so paging can reveal history but can never invent it. A
 * request generation token means a slow answer for a pool the reader has
 * already left cannot overwrite the chart.
 */

export interface CandleWindowState {
  poolId: string;
  status: "loading" | "ready" | "missing" | "error";
  series: CandleSeries | null;
  notice: string | null;
  /** True when the last page was full: older bars may exist. */
  hasMore: boolean;
  loadingOlder: boolean;
  olderError: string | null;
  /** True once a page came back empty or useless: the start of stored history. */
  exhausted: boolean;
}

export interface InitialCandleWindow {
  poolId: string;
  series: CandleSeries | null;
  hasMore: boolean;
  notice?: string | null;
}

const FALLBACK_LIMIT = 400;

export function baseSecondsOfTimeframe(timeframe: string): number {
  // The cache may hold a base interval outside the display catalogue (`1m`,
  // `5m`). Parse it rather than guess, because a wrong base silently rescales
  // every aggregated candle.
  return secondsOfTimeframeLabel(timeframe) ?? CHART_TIMEFRAME_SECONDS[DEFAULT_TIMEFRAME];
}

export function useCandleWindow(args: {
  poolId: string;
  timeframe: ChartTimeframe;
  initial: InitialCandleWindow | null;
}): {
  window: CandleWindowState;
  baseSeconds: number;
  loadOlder: () => void;
  retryOlder: () => void;
} {
  const { poolId, timeframe, initial } = args;

  const [state, setState] = useState<CandleWindowState>(() => {
    if (initial !== null && initial.poolId === poolId) {
      return {
        poolId,
        status: initial.series === null ? "missing" : "ready",
        series: initial.series,
        notice: initial.notice ?? null,
        hasMore: initial.hasMore,
        loadingOlder: false,
        olderError: null,
        exhausted: initial.series !== null && !initial.hasMore,
      };
    }
    return {
      poolId,
      status: "loading",
      series: null,
      notice: null,
      hasMore: false,
      loadingOlder: false,
      olderError: null,
      exhausted: false,
    };
  });

  const generation = useRef(0);
  const inFlight = useRef(false);
  const stateRef = useRef(state);
  const timeframeRef = useRef(timeframe);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => {
    timeframeRef.current = timeframe;
  }, [timeframe]);

  const baseSeconds = state.series === null ? CHART_TIMEFRAME_SECONDS[DEFAULT_TIMEFRAME] : baseSecondsOfTimeframe(state.series.timeframe);

  const fetchPage = useCallback(
    async (targetPool: string, before: number | undefined, limit: number, mode: "initial" | "older") => {
      const token = generation.current;
      if (mode === "older") {
        setState((current) => ({ ...current, loadingOlder: true, olderError: null }));
      }

      try {
        const response = await getCandleSeries(targetPool, { before, limit });
        if (token !== generation.current) return;

        setState((current) => {
          if (current.poolId !== targetPool) return current;

          if (response.series === null) {
            return {
              ...current,
              status: "missing",
              series: null,
              notice: response.notice,
              hasMore: false,
              loadingOlder: false,
              exhausted: true,
            };
          }

          if (mode === "initial" || current.series === null) {
            return {
              ...current,
              status: "ready",
              series: response.series,
              notice: null,
              hasMore: response.has_more,
              loadingOlder: false,
              olderError: null,
              exhausted: response.series.candles.length === 0 ? true : !response.has_more,
            };
          }

          const merged = mergeCandleRows(current.series.candles, response.series.candles);
          const useful = merged.added > 0;
          return {
            ...current,
            status: "ready",
            series:
              useful
                ? {
                    ...current.series,
                    candles: merged.candles,
                  }
                : current.series,
            hasMore: useful ? response.has_more : false,
            loadingOlder: false,
            olderError: null,
            exhausted: !useful || !response.has_more,
          };
        });
      } catch {
        if (token !== generation.current) return;
        if (mode === "initial") {
          setState((current) =>
            current.poolId === targetPool
              ? {
                  ...current,
                  status: "error",
                  series: null,
                  notice: "The candle series could not be read. Nothing was changed.",
                  hasMore: false,
                  loadingOlder: false,
                }
              : current,
          );
        } else {
          setState((current) =>
            current.poolId === targetPool
              ? {
                  ...current,
                  loadingOlder: false,
                  olderError: "Older bars could not be read. The chart still holds what it had.",
                }
              : current,
          );
        }
      } finally {
        if (token === generation.current) inFlight.current = false;
      }
    },
    [],
  );

  // A pool switch starts a read. The mismatch between the requested pool and
  // the loaded one is the loading state, so no flag is set inside the effect.
  useEffect(() => {
    const loaded = stateRef.current;
    if (loaded.poolId === poolId && loaded.status !== "loading") return;

    generation.current += 1;
    inFlight.current = true;
    if (loaded.poolId !== poolId) {
      setState({
        poolId,
        status: "loading",
        series: null,
        notice: null,
        hasMore: false,
        loadingOlder: false,
        olderError: null,
        exhausted: false,
      });
    }
    void fetchPage(poolId, undefined, FALLBACK_LIMIT, "initial");
  }, [poolId, fetchPage]);

  const loadOlder = useCallback(() => {
    const current = stateRef.current;
    if (current.status !== "ready" || current.series === null) return;
    if (!current.hasMore || current.loadingOlder || inFlight.current) return;
    const oldest = current.series.candles[0]?.ts;
    if (oldest === undefined) return;

    const limit = desiredWindowBars(timeframeRef.current, baseSecondsOfTimeframe(current.series.timeframe));
    inFlight.current = true;
    void fetchPage(current.poolId, oldest, limit, "older");
  }, [fetchPage]);

  // A coarser timeframe needs more base bars behind the same number of candles.
  // Load until the window is big enough, once per settled page.
  useEffect(() => {
    const current = stateRef.current;
    if (current.status !== "ready" || current.series === null) return;
    if (!current.hasMore || current.loadingOlder) return;
    if (current.series.candles.length >= desiredWindowBars(timeframe, baseSeconds)) return;
    loadOlder();
  }, [timeframe, baseSeconds, state.series, state.hasMore, state.status, state.loadingOlder, loadOlder]);

  // A new pool or timeframe invalidates any in-flight older page.
  useEffect(() => {
    inFlight.current = false;
    return () => {
      inFlight.current = false;
    };
  }, [poolId, timeframe]);

  const retryOlder = useCallback(() => {
    setState((current) => ({ ...current, olderError: null, hasMore: true }));
    loadOlder();
  }, [loadOlder]);

  return { window: state, baseSeconds, loadOlder, retryOlder };
}
