import { getStrategySession } from "@/lib/api/strategies";
import { ApiErrorSchema } from "@/lib/contract";
import type { DiscoveryPool } from "@/lib/contract/discovery";
import { DiscoveryResponseSchema, type DiscoveryResponse, type ResearchPool } from "@/lib/contract/research";

export type MarketCandidate = Omit<ResearchPool, "research"> & {
  research?: ResearchPool["research"];
  snapshot?: DiscoveryPool;
};

/** A discovery snapshot carries identity, never an invented candle count or historical peak. */
export function discoveredMarket(snapshot: DiscoveryPool): MarketCandidate {
  const { base_token: base, quote_token: quote, address, created_at, observed_at } = snapshot;
  return {
    pool_id: address, address, name: snapshot.name, dex: snapshot.dex_id ?? snapshot.dex_name,
    base_name: base.name, base_symbol: base.symbol, base_token: base.address,
    quote_name: quote.name, quote_symbol: quote.symbol, quote_token: quote.address,
    created_at, discovered_at: observed_at,
    pool_age_days: created_at === null ? null : Math.floor((observed_at - created_at) / 86400),
    reserve_usd_seen: null, volume_h24_usd_seen: null, snapshot,
  };
}

export async function discoverMarkets(q: string, page: number, signal: AbortSignal): Promise<DiscoveryResponse> {
  const session = await getStrategySession();
  const response = await fetch("/api/research/discovery", {
    method: "POST", cache: "no-store", signal,
    headers: { "content-type": "application/json", "x-strategy-csrf": session.csrf_token },
    body: JSON.stringify({ q, page }),
  });
  const payload: unknown = await response.json();
  if (!response.ok) {
    const error = ApiErrorSchema.safeParse(payload);
    throw new Error(error.success ? error.data.error.message : "Discovery failed. Retry the search.");
  }
  const result = DiscoveryResponseSchema.safeParse(payload);
  if (!result.success || result.data.q !== q || result.data.page !== page) {
    throw new Error("CoinGecko results did not match this search. Retry the search.");
  }
  return result.data;
}
