import { describe, expect, it } from "vitest";

import { DiscoveryPoolSchema } from "@/lib/contract/discovery";
import { discoveredMarket } from "@/lib/lab/discovery";

const address = "A".repeat(44);
const base = "B".repeat(44);
const quote = "C".repeat(44);
const created = 1_792_300_000;

const snapshot = DiscoveryPoolSchema.parse({
  id: `solana:${address}`, pool_id: address, network: "solana", address,
  name: "TSLA / SOL", dex_id: "raydium", dex_name: "Raydium",
  base_token: { address: base, symbol: "TSLA", name: "Tesla", image_url: null },
  quote_token: { address: quote, symbol: "SOL", name: "Wrapped SOL", image_url: null },
  created_at: created, price_usd: 1.5, change_h24_pct: null, volume_h24_usd: 120_000,
  liquidity_usd: 90_000, buys_h24: 10, sells_h24: 8, observed_at: 1_797_000_000,
  issues: [], status: "active", stale: false,
});

describe("discovery snapshot to a selectable market", () => {
  it("carries the exact pool and both mints for the history request", () => {
    // #given / #when
    const market = discoveredMarket(snapshot);
    // #then
    expect(market).toMatchObject({
      pool_id: address, address, name: "TSLA / SOL", dex: "raydium",
      base_token: base, base_symbol: "TSLA", quote_token: quote, quote_symbol: "SOL",
      created_at: snapshot.created_at, discovered_at: snapshot.observed_at,
      pool_age_days: Math.floor((1_797_000_000 - created) / 86_400),
    });
    expect(market.snapshot).toBe(snapshot);
  });
  it("leaves history, peaks and verification unknown instead of guessing", () => {
    // #given / #when
    const market = discoveredMarket(snapshot);
    // #then
    expect(market.research).toBeUndefined();
    expect(market.reserve_usd_seen).toBeNull();
    expect(market.volume_h24_usd_seen).toBeNull();
  });
  it("keeps an unknown creation time unknown", () => {
    // #given / #when
    const market = discoveredMarket({ ...snapshot, created_at: null });
    // #then
    expect(market.created_at).toBeNull();
    expect(market.pool_age_days).toBeNull();
  });
});
