import { describe, expect, it } from "vitest";
import type { DatasetPreview } from "@/lib/contract/dataset";
import { datasetMatches, executionIntervals, historyBlocker, starterWindow, tokenBinding, utc } from "@/lib/lab/readiness";

const selection = { poolId: "synthetic-pool-a", timeframe: "1h", start: 0, end: 360000 };
const preview: DatasetPreview = { dataset: {
  schema: "dataset/v1", provider: "coingecko", source_type: "pool_ohlcv", network: "solana",
  pool_id: selection.poolId, timeframe: "1h", currency: "usd", token_side: "base",
  requested_start: 0, requested_end: 360000, actual_start: 0, actual_end: 360000,
  candle_count: 100, missing_intervals: 0, flagged_candles: 0, retrieved_at: 400000,
  coverage_complete: true, unfetched_ranges: [], warnings: [], content_hash: "a".repeat(64),
  fingerprint: "b".repeat(64), endpoint: "synthetic-test-endpoint", pair: "Synthetic / USD", base_token: null, quote_token: null,
}, candles: Array.from({ length: 100 }, (_, i) => ({ ts: i * 3600, o: 1, h: 2, l: 1, c: 2, v: 10, flags: 0 })), indicators: [] };

describe("dataset-bound research readiness (synthetic contracts)", () => {
  const range = { timeframe: "1h", first_ts: 0, last_ts: 356400, candle_count: 100, source: "coingecko" as const };
  it("intersects public intervals with verified native history", () => {
    // #given chart-only, mixed and insufficient histories
    const available = [range, { ...range, timeframe: "1m" }, { ...range, timeframe: "4h", source: "unknown" as const }, { ...range, timeframe: "1d", candle_count: 59 }];
    // #when / #then
    expect(executionIntervals(available)).toEqual(["1h"]);
  });
  it("bounds an old cache by the last closed interval, never today", () => {
    // #given / #when / #then
    expect(starterWindow(range, 900000, 60)).toEqual({ start: 0, end: 360000 });
  });
  it.each([{ candle_count: 0 }, { first_ts: null }, { candle_count: 59 }, { timeframe: "5m" }, { source: "fixture" as const }])("refuses unsupported starter history %j", patch => {
    // #given / #when / #then
    expect(starterWindow({ ...range, ...patch }, 900000, 60)).toBeNull();
  });
  it("excludes forming candles and the settlement grace period", () => {
    // #given / #when / #then
    expect(starterWindow(range, 360014, 60)?.end).toBe(356400);
  });
  it("requires a selected pool", () => {
    // #given / #when / #then
    expect(historyBlocker(null, { ...selection, poolId: "" }, 60)).toContain("No market selected");
  });
  it("requires explicit validation", () => {
    // #given / #when / #then
    expect(historyBlocker(null, selection, 60)).toContain("Validate historical data");
  });
  it.each([{ poolId: "synthetic-pool-b" }, { timeframe: "15m" }, { start: 3600 }, { end: 720000 }])("invalidates previous data when selection changes %j", (patch) => {
    // #given / #when / #then
    expect(datasetMatches(preview, { ...selection, ...patch })).toBe(false);
  });
  it.each(["unknown", "fixture"] as const)("never presents %s origin as verified provider history", (provider) => {
    // #given
    const data = { ...preview, dataset: { ...preview.dataset, provider } };
    // #when / #then
    expect(historyBlocker(data, selection, 60)).toContain("unverified local cache");
  });
  it("blocks insufficient candles", () => {
    // #given / #when / #then
    expect(historyBlocker(preview, selection, 202)).toContain("Insufficient candles");
  });
  it.each([{ actual_start: 3600 }, { actual_end: 356400 }])("does not silently shorten requested history %j", (patch) => {
    // #given
    const data = { ...preview, dataset: { ...preview.dataset, ...patch } };
    // #when / #then
    expect(historyBlocker(data, selection, 60)).toContain("Dates have not been shortened");
  });
  it("labels an empty cache as unavailable rather than ready", () => {
    // #given / #when / #then
    expect(historyBlocker({ ...preview, dataset: { ...preview.dataset, candle_count: 0 } }, selection, 60)).toContain("Historical data unavailable");
  });
  it("keeps an unknown retrieval time unavailable", () => {
    // #given / #when / #then
    expect(utc(null)).toBe("Unavailable");
  });
  it("blocks unfetched history instead of calling it a no-swaps interval", () => {
    // #given
    const data = { ...preview, dataset: { ...preview.dataset, coverage_complete: false } };
    // #when / #then
    expect(historyBlocker(data, selection, 60)).toContain("not fully fetched");
  });
  it("blocks suspect candles", () => {
    // #given
    const data = { ...preview, dataset: { ...preview.dataset, flagged_candles: 1 } };
    // #when / #then
    expect(historyBlocker(data, selection, 60)).toContain("quality warnings");
  });
  it("accepts old immutable history without labelling it a stale live feed", () => {
    // #given / #when / #then
    expect(historyBlocker(preview, selection, 60)).toBeNull();
  });
  it("blocks missing middle intervals despite complete downloads and no flags", () => {
    // #given / #when / #then
    const data = { ...preview, dataset: { ...preview.dataset, missing_intervals: 1, candle_count: 99 } };
    expect(historyBlocker(data, selection, 60)).toMatch(/missing/i);
  });
  it("binds both mints only while the address still names the selected pool", () => {
    // #given
    const base = "B".repeat(44), quote = "C".repeat(44), pool = "A".repeat(44);
    // #when / #then
    expect(tokenBinding(pool, pool, base, quote)).toEqual({ baseMint: base, quoteMint: quote });
    expect(tokenBinding(pool, pool, `solana_${base}`, quote)).toEqual({ baseMint: base, quoteMint: quote });
    expect(tokenBinding("D".repeat(44), pool, base, quote)).toEqual({});
    expect(tokenBinding(pool, "", base, quote)).toEqual({});
    expect(tokenBinding(pool, pool, base, null)).toEqual({});
  });
  it.each([{ baseMint: "E".repeat(44) }, { quoteMint: "F".repeat(44) }])("invalidates identical data bound to a different mint %j", (patch) => {
    // #given
    const bound = { ...selection, baseMint: "B".repeat(44), quoteMint: "C".repeat(44) };
    const data = { dataset: { ...preview.dataset, base_token: `solana_${"B".repeat(44)}`, quote_token: "C".repeat(44) } };
    // #when / #then
    expect(datasetMatches(data, { ...bound, ...patch })).toBe(false);
    expect(datasetMatches(data, bound)).toBe(true);
  });
  it.each([{ ts: 0 }, { ts: 3700 }, { ts: 10800 }, { h: 1 }, { l: 2 }, { flags: 1 }])("checks the actual candles despite a clean summary %j", patch => {
    // #given / #when / #then
    const candles = preview.candles.map((bar, i) => i === 1 ? { ...bar, ...patch } : bar);
    expect(historyBlocker({ ...preview, candles }, selection, 60)).not.toBeNull();
  });
});
