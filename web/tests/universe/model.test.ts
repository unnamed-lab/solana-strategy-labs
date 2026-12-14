import { describe, expect, it } from "vitest";

import { DiscoveryPoolSchema, type DiscoveryPool } from "@/lib/contract/discovery";
import { filterPools, labPoolHref, pagePools, summarisePools } from "@/lib/universe/model";

const ADDRESS = "So11111111111111111111111111111111111111112";
const OTHER = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";
const NOW = 1_800_000_000;
function pool(overrides: Partial<DiscoveryPool> = {}): DiscoveryPool {
  return DiscoveryPoolSchema.parse({ id: `solana:${ADDRESS}`, pool_id: ADDRESS, network: "solana", address: ADDRESS,
    name: "Synthetic / USD", dex_id: "orca", dex_name: "Orca", base_token: { address: ADDRESS, symbol: "SYN", name: null, image_url: null },
    quote_token: { address: OTHER, symbol: "USD", name: null, image_url: null }, created_at: NOW - 86400 * 10,
    price_usd: 2, change_h24_pct: -1, volume_h24_usd: 100, liquidity_usd: 500, buys_h24: 2, sells_h24: 1,
    observed_at: NOW, issues: [], status: "active", stale: false, ...overrides });
}

describe("Universe data semantics", () => {
  it("keeps unavailable totals distinct from measured zero", () => {
    // #given / #when
    const result = summarisePools([pool({ liquidity_usd: null, volume_h24_usd: 0 })], NOW);
    // #then
    expect([result.liquidity, result.volume, result.volumeCount, result.liquidityCount]).toEqual([null, 0, 1, 0]);
  });
  it("does not double count the same pool identity", () => {
    // #given / #when / #then
    expect(summarisePools([pool(), pool()], NOW).volume).toBe(100);
  });
  it.each(["orca", "SYN", "SYN/USD", "Synthetic / USD", `solana:${ADDRESS}`, ADDRESS, OTHER])("searches the imported catalogue by %s", (query) => {
    // #given / #when / #then
    expect(filterPools([pool()], { query }).length).toBe(1);
  });
  it("does not conflate case-sensitive mint addresses", () => {
    // #given / #when / #then
    expect(filterPools([pool()], { query: OTHER.toLowerCase() })).toEqual([]);
  });
  it("distinguishes unassessed activity from a known count of zero", () => {
    // #given / #when / #then
    expect(summarisePools([pool({status: "unknown"})], NOW).active).toBeNull();
  });
  it("rejects malformed timestamps instead of losing the whole render to a date exception", () => {
    // #given / #when / #then
    expect(DiscoveryPoolSchema.safeParse({ ...pool(), created_at: 999999999999999 }).success).toBe(false);
  });
  it("inactive quick filter excludes unknown pools rather than guessing", () => {
    // #given
    const rows = [pool(), pool({ id: `solana:${OTHER}`, pool_id: OTHER, address: OTHER, status: "unknown" })];
    // #when / #then
    expect(filterPools(rows, { status: "inactive" })).toEqual([]);
  });
  it("sorts null metrics last even in ascending order", () => {
    // #given
    const unavailable = pool({ id: `solana:${OTHER}`, pool_id: OTHER, address: OTHER, liquidity_usd: null });
    // #when / #then
    expect(filterPools([unavailable, pool()], { sort: "liquidity", direction: "asc" }).map((row) => row.pool_id)).toEqual([ADDRESS, OTHER]);
  });
  it("combines DEX, status, liquidity, volume and watchlist filters", () => {
    // #given / #when / #then
    expect(filterPools([pool()], { dex: "orca", status: "active", minLiquidity: 501, minVolume: 10, favourites: new Set([`solana:${ADDRESS}`]) })).toEqual([]);
  });
  it("clamps pagination after a filter shrinks the dataset", () => {
    // #given / #when / #then
    expect(pagePools([pool()], 20, 10)).toEqual({ rows: [pool()], page: 1, pages: 1, start: 1, end: 1 });
  });
  it("passes canonical pool identity and the requested interval to the existing Lab", () => {
    // #given / #when
    const url = new URL(labPoolHref(pool(), "15m"), "https://example.test");
    // #then
    expect(Object.fromEntries(url.searchParams)).toEqual({ pool: ADDRESS, network: "solana", dex: "orca", base: ADDRESS, quote: OTHER, timeframe: "15m", source: "coingecko" });
  });
  it("refuses to parse a detail whose network identity disagrees", () => {
    // #given / #when / #then
    expect(DiscoveryPoolSchema.safeParse({ ...pool(), id: `solana:${OTHER}` }).success).toBe(false);
  });
  it("never displays an untrusted non-HTTPS icon URL", () => {
    // #given / #when / #then
    expect(DiscoveryPoolSchema.safeParse({ ...pool(), base_token: { ...pool().base_token, image_url: "javascript:alert(1)" } }).success).toBe(false);
  });
});
