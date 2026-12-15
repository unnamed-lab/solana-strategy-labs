"use client";

import type { ReactElement } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { Button } from "@/components/ui/primitives";
import type { NativePoolInterval } from "@/lib/contract/discovery";
import { formatShortTimestamp } from "@/lib/format";
import { useCandleWindow } from "@/lib/lab/use-candles";

export function PoolChart({ poolId, label, timeframe }: { poolId: string; label: string; timeframe: NativePoolInterval }): ReactElement {
  const history = useCandleWindow({ poolId, timeframe, initial: null });
  const state = history.window;
  const series = state.series;
  const latest = series?.candles.at(-1);
  const source = series?.provider === "coingecko" ? "CoinGecko" : "Unverified local source";
  return <section aria-label={`${label} ${timeframe} historical chart`} className="min-w-0 space-y-2" aria-busy={state.status === "loading"}>
    {state.status === "loading" ? <div role="status" className="space-y-2"><p className="text-xs text-muted">Loading {timeframe} history…</p><div className="h-64 rounded-panel bg-surface-2 animate-pulse motion-reduce:animate-none" /></div> : null}
    {state.status === "error" ? <div role="alert" className="space-y-3 py-5"><p className="text-sm text-warn">Historical data could not be read. No prices have been substituted.</p><Button onClick={history.retry}>Retry chart</Button></div> : null}
    {state.status === "missing" ? <div role="status" className="space-y-3 py-6"><h3 className="font-medium text-ink">No {timeframe} history available</h3><p className="text-xs leading-5 text-muted">This interval has not been imported, or the checked range contains no swaps. That does not establish pool inactivity. Choose another interval or retry after an operator import.</p><Button onClick={history.retry}>Check history again</Button></div> : null}
    {state.status === "ready" && series && series.candles.length > 0 ? <>
      <PriceChart key={`${poolId}:${timeframe}`} candles={series.candles} bucketSeconds={history.baseSeconds}
        frameKey={`${poolId}:${timeframe}`} trades={[]} liquidations={[]} showEvents={false}
        precision={latest && latest.c < 0.01 ? 10 : latest && latest.c < 1 ? 6 : 4}
        label={label} timeframeLabel={timeframe} density="compact" groups={[]} compact initialBars={80}
        loadingOlder={state.loadingOlder} hasMore={state.hasMore} olderError={state.olderError}
        onLoadOlder={history.loadOlder} heightClass="h-[260px]" />
      {series.candles.length < 2 ? <p className="text-xs text-warn">Only one candle is available. There is insufficient history to show a trend.</p> : null}
      <p className="text-xs leading-5 text-muted">{source} · USD price and volume · {series.derived ? `derived from ${series.source_timeframe ?? "mixed intervals"}` : "native closed candles"} · UTC</p>
      <p className="text-xs leading-5 text-muted">Latest candle: {latest ? formatShortTimestamp(latest.ts) : "Unavailable"}. Historical cache, not a live feed.</p>
      {state.hasMore || state.olderError ? <Button className="w-full" onClick={history.loadOlder} disabled={state.loadingOlder}>{state.loadingOlder ? "Loading older candles…" : state.olderError ? "Retry older history" : "Load older history"}</Button> : null}
      {state.olderError ? <p role="alert" className="text-xs text-warn">{state.olderError}</p> : null}
      <details><summary className="flex min-h-11 cursor-pointer items-center text-xs text-accent">Chart data table ({series.candles.length} candles)</summary><div className="max-h-64 overflow-auto" tabIndex={0} aria-label="Historical OHLCV data"><table className="w-full text-right text-xs tnum"><caption className="sr-only">Actual cached USD OHLCV for {label}, {timeframe}, UTC</caption><thead><tr>{["UTC", "Open", "High", "Low", "Close", "Volume"].map((text) => <th key={text} scope="col" className="p-2 font-medium text-muted">{text}</th>)}</tr></thead><tbody>{series.candles.map((bar) => <tr key={bar.ts} className="border-t border-line"><th scope="row" className="p-2 font-normal whitespace-nowrap">{formatShortTimestamp(bar.ts)}</th>{[bar.o, bar.h, bar.l, bar.c, bar.v].map((value, index) => <td key={index} className="p-2">{value.toLocaleString("en-GB", { maximumSignificantDigits: 8 })}</td>)}</tr>)}</tbody></table></div></details>
    </> : null}
  </section>;
}
