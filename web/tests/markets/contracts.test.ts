import { describe, expect, it } from "vitest";

import { MarketCandleSchema, mergeMarketCandles, preferredBitcoin, type MarketAsset } from "@/lib/markets/contracts";

const asset = (id: string, rank: number): MarketAsset => ({ id: `coingecko:${id}`, provider_asset_id: id,
  name: id, symbol: id, kind: "crypto", exchange: null, mic_code: null, country: null,
  currency: "USD", rank, provider: "coingecko", updated_at: 1000, chart_only: true });
describe("global market browsing contracts", () => {
  it("selects Bitcoin by canonical identity rather than list order", () => {
    // #given
    const coins = [asset("ethereum", 2), asset("bitcoin", 1)];
    // #when / #then
    expect(preferredBitcoin(coins)?.provider_asset_id).toBe("bitcoin");
  });
  it("does not silently substitute another crypto when Bitcoin is unavailable", () => {
    // #given / #when / #then
    expect(preferredBitcoin([asset("ethereum", 2)])).toBeNull();
  });
  it("keeps unavailable forex volume distinct from zero", () => {
    // #given / #when
    const bar = MarketCandleSchema.parse({ ts: 900, o: 1, h: 2, l: 0.5, c: 1.2, v: null });
    // #then
    expect(bar.v).toBeNull();
  });
  it("rejects a price outside its high-low range", () => {
    // #given / #when / #then
    expect(MarketCandleSchema.safeParse({ ts: 900, o: 1, h: 0.9, l: 0.5, c: 1.2, v: null }).success).toBe(false);
  });
  it("merges older pages chronologically without overwriting current candle bytes", () => {
    // #given
    const row = (ts: number, c = 1) => ({ ts, o: 1, h: 2, l: 0.5, c, v: null });
    // #when
    const merged = mergeMarketCandles([row(900), row(1800, 1.1)], [row(1800, 1.2), row(3600)]);
    // #then
    expect(merged.map((bar) => [bar.ts, bar.c])).toEqual([[900, 1], [1800, 1.2], [3600, 1]]);
  });
});
