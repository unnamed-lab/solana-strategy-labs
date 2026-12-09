"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

import { createCandleHistory, emptyCandleWindow, type CandleWindowState, type InitialCandleWindow } from "./candle-history";
import { CHART_TIMEFRAME_SECONDS, DEFAULT_TIMEFRAME, secondsOfTimeframeLabel, type ChartTimeframe } from "./timeframes";

export type { CandleWindowState, InitialCandleWindow } from "./candle-history";

export function baseSecondsOfTimeframe(timeframe: string): number {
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
  retry: () => void;
} {
  const { poolId, timeframe, initial } = args;
  const [history] = useState(() => createCandleHistory(poolId, timeframe, initial));
  const state = useSyncExternalStore(history.subscribe, history.getSnapshot, history.getSnapshot);

  useEffect(() => {
    history.select(poolId, timeframe);
  }, [history, poolId, timeframe]);

  // A selection can render before the effect starts its read. Never label the
  // previous pool or interval's bars as the new selection during that render.
  const visible = state.poolId === poolId && state.timeframe === timeframe
    ? state : emptyCandleWindow(poolId, timeframe);

  return {
    window: visible,
    baseSeconds: CHART_TIMEFRAME_SECONDS[timeframe],
    loadOlder: history.loadOlder,
    retryOlder: history.loadOlder,
    retry: history.retry,
  };
}
