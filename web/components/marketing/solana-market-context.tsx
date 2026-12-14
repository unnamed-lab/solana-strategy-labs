"use client";

import { useCallback, useEffect, useState } from "react";

import { MarketChart } from "@/components/markets/market-chart";
import { formatPrice, formatTimestamp } from "@/lib/format";
import { MarketingMarketContextSchema, type MarketingMarketContext } from "@/lib/contract/marketing-market";
import { buildMarketRidgePath } from "@/lib/marketing/market-ridge";

type ContextState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "unavailable"; reason: "not_cached" | "service_unavailable" | "fixture_mode" }
  | { status: "ready"; context: Extract<MarketingMarketContext, { status: "ready" }> };

export function SolanaMarketContext(): React.JSX.Element {
  const [state, setState] = useState<ContextState>({ status: "loading" });
  const [revision, setRevision] = useState(0);
  const retry = useCallback((): void => {
    setState({ status: "loading" });
    setRevision((value) => value + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void fetch("/api/marketing/market-context", { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Market context unavailable");
        return MarketingMarketContextSchema.parse(await response.json());
      })
      .then((context) => {
        if (context.status === "ready") setState({ status: "ready", context });
        else setState(context);
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ status: "error" });
      });
    return () => controller.abort();
  }, [revision]);

  if (state.status === "loading") return <div className="m-market-state" role="status"><div className="m-market-skeleton"><span /><span /><span /></div><p>Checking verified cached SOL/USDC history…</p></div>;
  if (state.status === "error") return <div className="m-market-state" role="alert"><p>The cached market view could not be loaded. The synthetic replay remains available separately.</p><button type="button" className="m-button m-secondary" onClick={retry}>Retry market history</button></div>;
  if (state.status === "unavailable") return <div className="m-market-state"><p>{state.reason === "service_unavailable" ? "The local data service is not available. This market view never fetches new CoinGecko candles." : state.reason === "fixture_mode" ? "This preview is configured for static fixtures and does not read the real market cache. No provider request was made." : "This deployment has no verified cached SOL/USDC hourly candles. No data was invented or fetched."}</p><span className="m-small">The recorded replay below uses a separate, labelled synthetic fixture.</span></div>;

  const { context } = state;
  const first = context.candles[0];
  const last = context.candles.at(-1);
  if (first === undefined || last === undefined) return <div className="m-market-state"><p>No verified candles are available in this cached window.</p><button type="button" className="m-button m-secondary" onClick={retry}>Retry market history</button></div>;
  const ridge = buildMarketRidgePath(context.candles, 3_600);

  return <div className="m-product-frame m-real-market-context" data-testid="real-market-context">
    <div className="m-preview-top"><div className="m-preview-title">SOL/USDC <span>/ {context.dex ?? "Solana DEX"} · 1h</span></div><span className="m-market-live-label">CoinGecko cached history</span></div>
    <div className="m-market-stats"><div><span>First cached close</span><strong>{formatPrice(first.c)}</strong><small>{formatTimestamp(first.ts)} UTC</small></div><div><span>Last cached close</span><strong>{formatPrice(last.c)}</strong><small>{formatTimestamp(last.ts)} UTC</small></div><div><span>Sample</span><strong>{context.candles.length} bars</strong><small>USD-denominated · closed candles</small></div></div>
    {ridge ? <div className="m-market-ridge"><div><span>Close history</span><span>Shape only · no forecast</span></div><svg viewBox="0 0 1000 120" role="img" aria-label="SOL/USDC close-price shape, normalized from cached hourly closes; not a forecast" preserveAspectRatio="none"><path className="m-market-ridge-grid" d="M0 4H1000 M0 60H1000 M0 116H1000" /><path data-market-ridge-path d={ridge} pathLength="1" /></svg><p>The line follows verified cached closes. It does not project future prices.</p></div> : null}
    <div className="m-real-market-chart m-chart-shell" data-chart-reveal><MarketChart candles={context.candles} identity={`marketing-${context.pool_id}`} label="SOL/USDC pool" timeframe="1h" /></div>
    <p className="m-demo-note">Actual cached CoinGecko pool OHLCV, fetched {context.candles.length} bars from the existing read-only cache. {context.provenance} Context only: no simulated trades, strategy results or fills are derived from this chart.</p>
  </div>;
}
