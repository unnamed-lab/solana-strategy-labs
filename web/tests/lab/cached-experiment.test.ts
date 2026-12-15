import { afterEach, describe, expect, it, vi } from "vitest";
import { findExperiment } from "@/lib/lab/cached-experiment";

const count = 150;
const candles = Array.from({ length: count }, (_, i) => ({ ts: i * 3600, o: 10, h: 11, l: 9, c: 10, v: 1000, flags: 0 }));
const pool = {
  pool_id: "test", address: "test", name: "Synthetic", dex: null, base_token: null, quote_token: null,
  base_symbol: null, quote_symbol: null, created_at: null, reserve_usd_seen: null, volume_h24_usd_seen: null,
  research: { provider: "coingecko", timeframe: "1h", first_ts: 0, last_ts: (count - 1) * 3600,
    candle_count: count, history_days: 6, retrieved_at: 560000, flagged_candles: 0, warnings: [], available_timeframes: [] },
};
const dataset = {
  schema: "dataset/v1", source_type: "pool_ohlcv", provider: "coingecko", network: "solana", currency: "usd", token_side: "base",
  pool_id: "test", timeframe: "1h", actual_start: 0, requested_start: 0, actual_end: count * 3600, requested_end: count * 3600,
  candle_count: count, missing_intervals: 0, flagged_candles: 0, retrieved_at: 560000, warnings: [], coverage_complete: true,
  unfetched_ranges: [], fingerprint: "a".repeat(64), content_hash: "b".repeat(64), endpoint: "test", pair: null, base_token: null, quote_token: null,
};

function serve(rows: typeof candles): void {
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.startsWith("/api/dataset?")) return Response.json({ dataset, candles: rows });
    const pools = url.includes("timeframe=1h") ? [pool] : [];
    return Response.json({ pools, total: pools.length, has_more: false });
  });
}

describe("cached experiment (synthetic responses)", () => {
  afterEach(() => { vi.unstubAllGlobals(); });
  it("binds the validated, gap-free hourly window to an explicit pool", async () => {
    // #given
    serve(candles);
    // #when / #then
    await expect(findExperiment(800000, new AbortController().signal)).resolves.toMatchObject({
      pool: { pool_id: "test" }, interval: "1h", preview: { dataset },
    });
  });
  it.each([0, 800, 540000])("rejects duplicate, off-grid or exclusive-end timestamps (%i)", async ts => {
    // #given a matching count but corrupted sequence
    serve(candles.map((row, index) => index === 1 ? { ...row, ts } : row));
    // #when / #then
    await expect(findExperiment(800000, new AbortController().signal)).rejects.toThrow(/candles/);
  });
});
