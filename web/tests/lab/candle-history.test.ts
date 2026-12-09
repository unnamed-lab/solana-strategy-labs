import { describe, expect, it, vi } from "vitest";

import { type CandleResponse, getCandleSeries } from "@/lib/api/browser";
import { CandleSeriesSchema, type CandleRow } from "@/lib/contract";
import { CANDLE_PAGE_LIMIT, createCandleHistory } from "@/lib/lab/candle-history";
import { completeCandleRows, historyLogicalRange, mergeCandleRows } from "@/lib/lab/candles";
import { CHART_TIMEFRAMES, targetVisibleBars } from "@/lib/lab/timeframes";

const START = 1_788_220_800;
const row = (index: number): CandleRow => ({ ts: START + index * 900, o: 1, h: 2, l: 0.5, c: 1.5, v: 10, flags: 0 });
function response(indices: number[], timeframe = "15m", poolId = "pool", more = false): CandleResponse {
  return {
    mode: "live", series: { pool_id: poolId, timeframe, provenance: "Synthetic test response, no network", candles: indices.map(row) },
    notice: null, has_more: more, oldest_ts: indices.length ? row(indices[0] ?? 0).ts : null, limit: CANDLE_PAGE_LIMIT,
  };
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

describe("selected-interval candle history", () => {
  it.each(CHART_TIMEFRAMES)("requests %s directly with a bounded page", async (timeframe) => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue(response([0], timeframe));
    const history = createCandleHistory("pool", timeframe, null, read);
    // #when
    history.select("pool", timeframe);
    await vi.waitFor(() => expect(history.getSnapshot().status).toBe("ready"));
    // #then
    expect(read.mock.calls).toEqual([["pool", { timeframe, before: undefined, limit: 400 }]]);
  });

  it("opens each interval with 150 to 300 actual bars when available", () => {
    // #given / #when / #then
    expect(CHART_TIMEFRAMES.every((timeframe) => targetVisibleBars(timeframe) >= 150 && targetVisibleBars(timeframe) <= 300)).toBe(true);
  });

  it("single-flights older reads using the exclusive earliest timestamp", async () => {
    // #given
    const older = deferred<CandleResponse>();
    const read = vi.fn<typeof getCandleSeries>().mockReturnValue(older.promise);
    const initial = response([2, 3], "15m", "pool", true);
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: initial.series, hasMore: true }, read);
    // #when
    history.loadOlder(); history.loadOlder(); history.loadOlder();
    // #then
    expect(read.mock.calls).toEqual([["pool", { timeframe: "15m", before: row(2).ts, limit: 400 }]]);
    older.resolve(response([0, 1]));
    await vi.waitFor(() => expect(history.getSnapshot().loadingOlder).toBe(false));
  });

  it("merges older pages chronologically without duplicate timestamps", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue(response([1, 0, 1]));
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: response([2, 3]).series, hasMore: true }, read);
    // #when
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().loadingOlder).toBe(false));
    // #then
    expect(history.getSnapshot().series?.candles.map((bar) => bar.ts)).toEqual([0, 1, 2, 3].map((index) => row(index).ts));
  });

  it("keeps loaded prices when history is exhausted", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue({ ...response([]), series: null });
    const initial = response([2, 3]).series;
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: initial, hasMore: true }, read);
    // #when
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().exhausted).toBe(true));
    // #then
    expect(history.getSnapshot().series?.candles).toEqual(initial?.candles);
  });

  it("stops paging when a response contains no earlier timestamp", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue(response([2, 3], "15m", "pool", true));
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: response([2, 3]).series, hasMore: true }, read);
    // #when
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().exhausted).toBe(true));
    history.loadOlder();
    // #then
    expect(read).toHaveBeenCalledTimes(1);
  });

  it("does not publish a slow old interval over a new selection", async () => {
    // #given
    const oldPage = deferred<CandleResponse>();
    const newPage = deferred<CandleResponse>();
    const read = vi.fn<typeof getCandleSeries>().mockReturnValueOnce(oldPage.promise).mockReturnValueOnce(newPage.promise);
    const history = createCandleHistory("pool", "15m", null, read);
    // #when
    history.select("pool", "15m"); history.select("pool", "1m");
    oldPage.resolve(response([0]));
    await Promise.resolve();
    history.select("pool", "1m");
    newPage.resolve(response([1], "1m"));
    await vi.waitFor(() => expect(history.getSnapshot().status).toBe("ready"));
    // #then
    expect({ calls: read.mock.calls.length, timeframe: history.getSnapshot().series?.timeframe }).toEqual({ calls: 2, timeframe: "1m" });
  });

  it("refuses a response at a different interval rather than relabelling prices", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue(response([0], "15m"));
    const history = createCandleHistory("pool", "1m", null, read);
    // #when
    history.select("pool", "1m");
    await vi.waitFor(() => expect(history.getSnapshot().status).toBe("error"));
    // #then
    expect(history.getSnapshot().series).toBeNull();
  });

  it("shows absent finer history without using the initial coarser series", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue({ ...response([]), series: null, notice: "Finer history is not stored" });
    const history = createCandleHistory("pool", "1m", { poolId: "pool", series: response([0]).series, hasMore: false }, read);
    // #when
    history.select("pool", "1m");
    await vi.waitFor(() => expect(history.getSnapshot().status).toBe("missing"));
    // #then
    expect(history.getSnapshot().notice).toBe("Finer history is not stored");
  });

  it("preserves history on a failed older request and permits explicit retry", async () => {
    // #given
    const read = vi.fn<typeof getCandleSeries>().mockRejectedValueOnce(new Error("Synthetic offline state")).mockResolvedValueOnce(response([0, 1]));
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: response([2, 3]).series, hasMore: true }, read);
    // #when
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().olderError).not.toBeNull());
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().series?.candles).toHaveLength(4));
    // #then
    expect(history.getSnapshot().olderError).toBeNull();
  });
});

describe("history presentation", () => {
  it("does not label merged unverified history as provider-verified", async () => {
    // #given
    const initial = response([2, 3]);
    const incoming = response([0, 1]);
    if (initial.series === null || incoming.series === null) throw new Error("Synthetic history page is missing");
    initial.series.provider = "coingecko";
    incoming.series.provider = "unknown";
    const read = vi.fn<typeof getCandleSeries>().mockResolvedValue(incoming);
    const history = createCandleHistory("pool", "15m", { poolId: "pool", series: initial.series, hasMore: true }, read);
    // #when
    history.loadOlder();
    await vi.waitFor(() => expect(history.getSnapshot().loadingOlder).toBe(false));
    // #then
    expect(history.getSnapshot().series?.provider).toBe("unknown");
  });

  it("preserves fractional zoom and the displayed candles after a prepend", () => {
    // #given
    const previous = [row(2), row(3)];
    const next = [row(0), row(1), ...previous];
    // #when / #then
    expect(historyLogicalRange(previous, next, { from: -0.25, to: 1.75 })).toEqual({ from: 1.75, to: 3.75 });
  });

  it("keeps gaps rather than inventing missing timestamps", () => {
    // #given / #when / #then
    expect(mergeCandleRows([row(3)], [row(0)]).candles.map((bar) => bar.ts)).toEqual([row(0).ts, row(3).ts]);
  });

  it("refuses a partial or gapped derived fixture candle", () => {
    // #given / #when / #then
    expect(completeCandleRows([row(0), row(1), row(4), row(6)], 1800, 900)).toEqual([{ ...row(0), v: 20 }]);
  });

  it("accepts explicit source metadata without accepting unrelated fields", () => {
    // #given
    const series = { ...response([0]).series, provider: "coingecko", currency: "usd", source_timeframe: "15m", derived: false, has_more: false, oldest_ts: START, next_end: null };
    // #when / #then
    expect([CandleSeriesSchema.safeParse(series).success, CandleSeriesSchema.safeParse({ ...series, unexpected: true }).success]).toEqual([true, false]);
  });

  it("accepts unknown cache origin without attributing it to a provider", () => {
    // #given
    const series = { ...response([0]).series, provider: "unknown", provenance: "Local cache origin unverified" };
    // #when / #then
    expect(CandleSeriesSchema.parse(series).provider).toBe("unknown");
  });
});
