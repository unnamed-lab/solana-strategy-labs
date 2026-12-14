import { describe, expect, it } from "vitest";

import { validateLabHandoff } from "@/lib/universe/handoff";
import { DiscoveryPoolSchema } from "@/lib/contract/discovery";

const address = "So11111111111111111111111111111111111111112";
const pool = DiscoveryPoolSchema.parse({ id: `solana:${address}`, pool_id: address, address, network: "solana", name: "Synthetic / USD",
  dex_id: "orca", dex_name: "Orca", base_token: { address, symbol: "SYN", name: null, image_url: null }, quote_token: { address: null, symbol: "USD", name: null, image_url: null },
  created_at: null, price_usd: null, change_h24_pct: null, volume_h24_usd: null, liquidity_usd: null, buys_h24: null, sells_h24: null,
  observed_at: 1800000000, issues: [], status: "unknown", stale: true });

describe("Universe to Lab binding", () => {
  it("uses the requested native preview interval without changing saved strategy rules", () => {
    // #given / #when / #then
    expect(validateLabHandoff({ pool: address, network: "solana", source: "coingecko", timeframe: "15m", dex: "orca", base: address }, pool)).toEqual({ pool, timeframe: "15m" });
  });
  it.each([{ pool: "wrong" }, { network: "eth" }, { source: "unrelated" }, { timeframe: "30m" }, { dex: "different" }, { base: "different" }])("refuses contradictory or unsupported URL hint %j", (override) => {
    // #given / #when / #then
    expect(() => validateLabHandoff({ pool: address, network: "solana", source: "coingecko", timeframe: "15m", ...override }, pool)).toThrow();
  });
});
