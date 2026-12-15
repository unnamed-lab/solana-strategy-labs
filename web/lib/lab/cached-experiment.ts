import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { ResearchPoolsSchema, type ResearchPool } from "@/lib/contract/research";
import { minimumBuilderBars, strategyFromBuilder } from "@/lib/strategy-builder";
import { historyBlocker, starterWindow, type ResearchTimeframe } from "./readiness";
import { starterConfig } from "./setup";

export interface CachedExperiment {
  pool: ResearchPool;
  interval: ResearchTimeframe;
  preview: DatasetPreview;
  cacheHit?: boolean;
}

/** Bounded cache reads, only on request. Never rank candidates by simulated returns. */
export async function findExperiment(now: number, signal: AbortSignal): Promise<CachedExperiment> {
  let reason = "No verified pool has enough cached candles for EMA 20/50.";
  for (const interval of ["1h", "15m", "4h", "1d"] as const) {
    const config = starterConfig("ema", "", interval);
    const minimum = minimumBuilderBars(config, strategyFromBuilder(config));
    const search = new URLSearchParams({ timeframe: interval, verified_only: "true", min_candles: String(minimum), limit: "3" });
    const response = await fetch(`/api/research/pools?${search}`, { signal, cache: "no-store" });
    if (!response.ok) throw new Error("The market catalogue is unavailable. Retry the check.");
    const { pools } = ResearchPoolsSchema.parse(await response.json());
    for (const pool of pools) {
      const history = pool.research;
      if (history.timeframe !== interval) continue;
      const window = starterWindow({ ...history, source: history.provider }, now, minimum);
      if (!window) continue;
      const selection = { poolId: pool.pool_id, timeframe: interval, ...window };
      const query = new URLSearchParams({ pool: pool.pool_id, timeframe: interval,
        start: String(window.start), end: String(window.end) });
      const validation = await fetch(`/api/dataset?${query}`, { signal, cache: "no-store" });
      if (!validation.ok) {
        reason = "The service could not validate the cached window.";
        continue;
      }
      const preview = DatasetPreviewSchema.parse(await validation.json());
      const blocker = historyBlocker(preview, selection, minimum);
      if (blocker) { reason = blocker; continue; }
      const step = { "1h": 3600, "15m": 900, "4h": 14400, "1d": 86400 }[interval];
      if (preview.dataset.missing_intervals || preview.candles.length !== preview.dataset.candle_count
        || preview.candles.length * step !== window.end - window.start
        || preview.candles.some((bar, i) => bar.ts !== window.start + i * step || bar.flags !== 0)) {
        reason = "The proposed history has missing or inconsistent candles.";
        continue;
      }
      return { pool, interval, preview };
    }
  }
  throw new Error(`${reason} Choose another market or exact period below, or ask the operator to prepare history.`);
}
