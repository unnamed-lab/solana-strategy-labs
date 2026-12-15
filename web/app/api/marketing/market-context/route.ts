import { NextResponse } from "next/server";

import { ApiClientError, getCandles, getResearchPools } from "@/lib/api/client";
import { MarketingMarketContextSchema } from "@/lib/contract/marketing-market";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(): Promise<NextResponse> {
  try {
    // These application reads are backed only by an operator-populated local
    // cache. They never fall back to a CoinGecko network request.
    const query = new URLSearchParams({ q: "SOL/USDC", timeframe: "1h", verified_only: "true", limit: "50", offset: "0" });
    const result = await getResearchPools(query);
    const pool = result.pools.find((candidate) => candidate.base_symbol === "SOL" &&
      candidate.quote_symbol === "USDC" && candidate.research.provider === "coingecko" &&
      candidate.research.available_timeframes.some((item) => item.timeframe === "1h" && item.candle_count >= 2));
    if (pool === undefined) {
      return NextResponse.json(MarketingMarketContextSchema.parse({ status: "unavailable", reason: "not_cached" }), {
        headers: { "cache-control": "no-store" },
      });
    }

    const series = await getCandles(pool.pool_id, { timeframe: "1h", limit: 96 });
    if (series.provider !== "coingecko" || series.currency !== "usd" || series.candles.length < 2) {
      return NextResponse.json(MarketingMarketContextSchema.parse({ status: "unavailable", reason: "not_cached" }), {
        headers: { "cache-control": "no-store" },
      });
    }
    const candles = series.candles.slice(-96).map((candle) => ({ ...candle, v: candle.v ?? null }));
    const response = MarketingMarketContextSchema.parse({
      status: "ready", pair: "SOL/USDC", dex: pool.dex, pool_id: pool.pool_id,
      timeframe: "1h", provider: "coingecko", currency: "usd",
      provenance: series.provenance ?? "CoinGecko cached Solana pool OHLCV; closed hourly candles.",
      retrieved_at: pool.research.retrieved_at, candles,
    });
    return NextResponse.json(response, { headers: { "cache-control": "no-store" } });
  } catch (error) {
    const status = error instanceof ApiClientError && error.code === "fixture_unavailable"
      ? "fixture_mode"
      : error instanceof ApiClientError && error.status === 0
        ? "service_unavailable"
        : "not_cached";
    return NextResponse.json(MarketingMarketContextSchema.parse({ status: "unavailable", reason: status }), {
      headers: { "cache-control": "no-store" },
    });
  }
}
