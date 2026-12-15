"use client";

import { ChartCandlestickIcon, InformationCircleIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { TokenIcon } from "@/components/ui/token-icon";
import { MarketCandlesSchema, mergeMarketCandles, type MarketAsset, type MarketCandles, type MarketTimeframe } from "@/lib/markets/contracts";
import { formatMarketPrice, formatMarketTime } from "@/lib/markets/presentation";

const MarketChart = dynamic(() => import("./market-chart").then((module) => module.MarketChart), { ssr: false, loading: () => <ChartSkeleton /> });

export function InstrumentChart({ asset }: { asset: MarketAsset }): React.JSX.Element {
  const [timeframe, setTimeframe] = useState<MarketTimeframe>(asset.kind === "crypto" ? "1d" : "1h");
  return <section aria-label={`${asset.name} historical chart`} className="min-w-0">
    <div className="flex flex-wrap items-center justify-between gap-3 px-3 pt-4 sm:px-4">
      <div className="flex min-w-0 flex-1 items-center gap-2">
        {asset.kind === "crypto" ? <TokenIcon symbol={asset.symbol} size={26} /> : null}
        <div className="min-w-0"><h2 className="truncate text-base font-semibold text-ink" title={asset.name}>{asset.symbol.toUpperCase()}{asset.kind === "crypto" ? "/USD" : ""}</h2><p className="truncate text-xs text-muted" title={asset.name}>{asset.name}{asset.exchange ? ` · ${asset.exchange}` : ""}</p></div>
      </div>
      {asset.kind === "crypto" ? <fieldset className="flex gap-1 rounded-input border border-line-strong p-1"><legend className="sr-only">Chart interval</legend>{(["1h", "1d"] as const).map((value) => <label key={value} className="relative flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-md px-2 text-xs font-medium has-[:checked]:bg-accent has-[:checked]:text-accent-ink has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent"><input type="radio" name="market-interval" value={value} checked={timeframe === value} onChange={() => setTimeframe(value)} className="sr-only" />{value === "1d" ? "D" : value}</label>)}</fieldset> : <label className="flex items-center gap-2 text-xs text-muted">Interval<select className="market-control" value={timeframe} onChange={(event) => setTimeframe(event.target.value as MarketTimeframe)}>{["1m", "5m", "15m", "30m", "1h", "4h"].map((value) => <option key={value} value={value}>{value}</option>)}</select></label>}
    </div>
    {asset.kind === "crypto" ? <p className="px-3 pt-2 text-sm sm:px-4">
      <Link className="inline-flex min-h-11 items-center text-accent underline underline-offset-4" href={`/lab?pool=${encodeURIComponent(`coin:${asset.provider_asset_id}`)}&timeframe=${timeframe}`}>
        Test {asset.symbol.toUpperCase()} in Strategy Lab
      </Link>
    </p> : null}
    <CandleWindow key={`${asset.id}:${timeframe}`} asset={asset} timeframe={timeframe} />
  </section>;
}

function CandleWindow({ asset, timeframe }: { asset: MarketAsset; timeframe: MarketTimeframe }): React.JSX.Element {
  const [data, setData] = useState<MarketCandles | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [older, setOlder] = useState(false);
  const busy = useRef(false);
  const lifetime = useRef<AbortController | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    lifetime.current = abort;
    const params = new URLSearchParams({ asset_id: asset.id, timeframe, limit: "400" });
    void fetch(`/api/markets/candles?${params}`, { signal: AbortSignal.any([abort.signal, AbortSignal.timeout(15_000)]), cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("History unavailable");
        const result = MarketCandlesSchema.parse(await response.json());
        if (result.asset_id !== asset.id || result.timeframe !== timeframe) throw new Error("History identity mismatch");
        return result;
      })
      .then((result) => { if (!abort.signal.aborted) { setData(result); setError(null); } })
      .catch(() => { if (!abort.signal.aborted) setError("Candle history could not be read. Check the data service and retry."); });
    return () => abort.abort();
  }, [asset.id, timeframe, attempt]);

  async function loadOlder(): Promise<void> {
    const first = data?.candles[0];
    const signal = lifetime.current?.signal;
    if (busy.current || first === undefined || data === null || !signal || signal.aborted) return;
    busy.current = true; setOlder(true);
    try {
      const params = new URLSearchParams({ asset_id: asset.id, timeframe, before: String(first.ts), limit: "400" });
      const response = await fetch(`/api/markets/candles?${params}`, { signal: AbortSignal.any([signal, AbortSignal.timeout(15_000)]), cache: "no-store" });
      if (!response.ok) throw new Error("History unavailable");
      const result = MarketCandlesSchema.parse(await response.json());
      if (result.asset_id !== asset.id || result.timeframe !== timeframe || result.provider !== data.provider || result.candles.some((bar) => bar.ts >= first.ts)) throw new Error("History provenance mismatch");
      if (!signal.aborted) { setData({ ...data, has_more: result.has_more && result.candles.length > 0, candles: mergeMarketCandles(result.candles, data.candles) }); setError(null); }
    } catch {
      if (!signal.aborted) setError("Older history could not be read. Your current chart is preserved.");
    } finally {
      busy.current = false;
      if (!signal.aborted) setOlder(false);
    }
  }

  function retry(): void { setError(null); setAttempt((value) => value + 1); }
  const latest = data?.candles.at(-1);
  const provider = data?.provider === "coingecko" ? "CoinGecko" : data?.provider === "twelvedata" ? "Twelve Data" : "Unknown";
  return <div className="min-w-0" aria-busy={data === null && error === null}>
    {latest ? <div className="px-3 pb-2 pt-3 sm:px-4"><p className="text-2xl font-semibold tabular-nums text-ink" data-testid="market-close">{formatMarketPrice(latest.c, data?.currency ?? asset.currency)}</p><p className="mt-1 text-xs leading-5 text-muted">Cached close · {formatMarketTime(latest.ts + (timeframe === "1d" ? 86400 : { "1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400 }[timeframe]))} · Source: {provider}</p></div> : null}
    {error ? <div role="alert" className="m-3 flex flex-wrap items-center gap-3 rounded-input border border-line-strong bg-surface-2 p-3 sm:m-4"><HugeiconsIcon icon={InformationCircleIcon} size={20} className="text-warn" aria-hidden /><p className="min-w-0 flex-1 text-sm text-muted">{error}</p><button type="button" className="market-control" onClick={data !== null && data.candles.length > 0 ? () => { void loadOlder(); } : retry}>Retry history</button></div> : null}
    {data === null && error === null ? <ChartSkeleton /> : null}
    {data === null && error !== null ? <div className="market-chart-space flex flex-col items-center justify-center gap-3 px-5 text-center"><h3 className="font-semibold text-ink">History unavailable</h3><p className="max-w-sm text-sm leading-6 text-muted">No prices have been substituted. Restore the data service, then retry.</p></div> : null}
    {data !== null && data.candles.length === 0 ? <div role="status" className="market-chart-space flex flex-col items-center justify-center gap-3 px-5 text-center"><HugeiconsIcon icon={ChartCandlestickIcon} size={30} className="text-accent" aria-hidden /><h3 className="text-base font-semibold text-ink">{asset.provider_asset_id === "bitcoin" ? "No cached Bitcoin data" : "No cached history"}</h3><p className="max-w-sm text-sm leading-6 text-muted">No {timeframe} candles are stored for this instrument. Try another interval or ask the operator to import history.</p><button type="button" className="market-control" onClick={retry}>Retry cache</button></div> : null}
    {data !== null && latest ? <>
      <MarketChart candles={data.candles} identity={`${asset.id}:${timeframe}`} label={asset.symbol.toUpperCase()} timeframe={timeframe} />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-3 py-2 sm:px-4"><button type="button" className="market-control" disabled={older || !data.has_more} onClick={() => { void loadOlder(); }}>{older ? "Loading history…" : "Load older candles"}</button><p className="text-xs text-muted">{data.has_more ? "Pan or zoom to inspect" : "Beginning of cached history"}</p></div>
      <p className="px-3 py-2 text-xs leading-5 text-muted sm:px-4">{data.candles.length} stored candles · UTC · {data.delay === "unknown" ? "Live delay: unknown" : `Provider delay: ${data.delay.replace("_", " ")}`}{data.retrieved_at !== null ? ` · Retrieved ${formatMarketTime(data.retrieved_at)}` : ""}{data.volume_unit === "unavailable" ? " · Volume unavailable" : ` · Volume unit: ${data.volume_unit}`}</p>
      <details className="border-t border-line px-3 sm:px-4"><summary className="flex min-h-11 cursor-pointer items-center text-xs text-muted">Candle data table</summary><div className="scroll-slim max-h-64 overflow-auto pb-3"><table className="w-full text-left text-xs tabular-nums"><caption className="sr-only">Historical candles in UTC. Missing volume is unavailable.</caption><thead><tr>{["Open time UTC", "Open", "High", "Low", "Close", "Volume"].map((text) => <th className="px-2 py-2" key={text} scope="col">{text}</th>)}</tr></thead><tbody>{data.candles.map((bar) => <tr key={bar.ts}>{[formatMarketTime(bar.ts), bar.o, bar.h, bar.l, bar.c, bar.v ?? "Unavailable"].map((value, index) => <td className="whitespace-nowrap px-2 py-2 text-muted" key={index}>{value}</td>)}</tr>)}</tbody></table></div></details>
    </> : null}
  </div>;
}

function ChartSkeleton(): React.JSX.Element {
  return <div className="market-chart-space m-3 space-y-6 rounded-input bg-surface-2 p-5 sm:m-4" role="status"><span className="sr-only">Loading historical candles</span><div className="h-5 w-1/3 rounded bg-surface-3" aria-hidden /><div className="h-3 w-2/3 rounded bg-surface-3" aria-hidden /><div className="h-3 w-1/2 rounded bg-surface-3" aria-hidden /><p className="text-xs text-muted">Reading cached candle history…</p></div>;
}
