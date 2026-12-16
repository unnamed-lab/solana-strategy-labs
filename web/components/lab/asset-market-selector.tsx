"use client";

import Link from "next/link";
import { useEffect, useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { Search01Icon } from "@hugeicons/core-free-icons";

import { Button } from "@/components/ui/primitives";
import { TokenIcon } from "@/components/ui/token-icon";
import type { AssetSearchCoin, MarketAsset } from "@/lib/markets/contracts";
import {
  assetCandidateFromCatalogue,
  searchCachedAssets,
  searchLiveAssets,
  type AssetCandidate,
} from "@/lib/lab/asset";
import { utc } from "@/lib/lab/readiness";

export type AssetTimeframe = "1h" | "1d";

export function AssetMarketSelector({ timeframe, selectedInstrumentId, disabled, timeframeLocked = false, onSelect, onTimeframe, nestedInForm = false }: {
  timeframe: AssetTimeframe;
  selectedInstrumentId: string;
  disabled: boolean;
  timeframeLocked?: boolean;
  onSelect: (candidate: AssetCandidate) => void;
  onTimeframe: (timeframe: AssetTimeframe) => void;
  /** Inside another form (strategy builder) the catalogue search must be a
   * plain button click, not a submit targeting the outer form. */
  nestedInForm?: boolean;
}): ReactElement {
  const [query, setQuery] = useState("");
  const [catalogue, setCatalogue] = useState<MarketAsset[] | null>(null);
  const [live, setLive] = useState<AssetSearchCoin[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"catalogue" | "live" | null>("catalogue");

  useEffect(() => {
    const controller = new AbortController();
    void searchCachedAssets("", controller.signal)
      .then((rows) => { if (!controller.signal.aborted) { setCatalogue(rows); setError(null); } })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "The cached asset catalogue could not be read.");
        }
      })
      .finally(() => { if (!controller.signal.aborted) setBusy(null); });
    return () => controller.abort();
  }, []);

  async function runCatalogueSearch(next: string): Promise<void> {
    setBusy("catalogue"); setError(null); setLive(null);
    try {
      setCatalogue(await searchCachedAssets(next, new AbortController().signal));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The cached asset catalogue could not be read.");
    } finally {
      setBusy(null);
    }
  }

  async function runLiveSearch(): Promise<void> {
    const q = query.trim();
    if (!q) {
      setError("Type a name, symbol or CoinGecko id before searching CoinGecko live. No call was made.");
      return;
    }
    setBusy("live"); setError(null);
    try {
      const result = await searchLiveAssets(q, new AbortController().signal);
      setLive(result.coins);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Live asset search failed. Retry the search.");
    } finally {
      setBusy(null);
    }
  }

  return <section className="workflow-panel space-y-4" aria-label="Asset reference markets">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 className="text-xl font-medium">Asset reference prices</h2>
        <p className="mt-1 max-w-prose text-sm leading-6 text-muted">
          Aggregated CoinGecko USD prices for BTC, ETH and other catalogue assets. This is a
          reference series, not a venue quote: no volume, spread or order book is implied.
        </p>
      </div>
      <fieldset className="flex gap-1 rounded-input border border-line-strong p-1">
        <legend className="sr-only">Asset candle interval</legend>
        {(["1h", "1d"] as const).map((value) => (
          <button key={value} type="button" aria-pressed={timeframe === value} disabled={disabled || timeframeLocked}
            className={`min-h-11 rounded-md px-4 text-sm font-medium ${timeframe === value ? "bg-accent text-accent-ink" : "text-muted hover:text-ink"}`}
            onClick={() => onTimeframe(value)}>
            {value === "1h" ? "Hourly" : "Daily"}
          </button>
        ))}
      </fieldset>
      {timeframeLocked ? <p className="text-xs leading-5 text-muted">Interval follows the selected strategy.</p> : null}
    </div>
    <p className="text-xs leading-5 text-muted">
      Native CoinGecko coin OHLC runs hourly or daily only. The same range at a finer interval is
      never substituted. Hourly loads in chunks of at most 31 days, daily in chunks of at most 180 days.
    </p>
    <form className="flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); void runCatalogueSearch(query.trim()); }}>
      <label className="flex min-h-11 min-w-0 flex-1 items-center gap-2 rounded-input border border-line-strong bg-surface px-3 focus-within:outline-2 focus-within:outline-accent sm:max-w-md">
        <HugeiconsIcon icon={Search01Icon} size={17} className="shrink-0 text-muted" aria-hidden />
        <span className="sr-only">Search assets by name, symbol or CoinGecko id</span>
        <input type="search" autoComplete="off" spellCheck={false} maxLength={100} value={query}
          onChange={(event) => setQuery(event.target.value)} placeholder="Search Bitcoin, ETH, a symbol or coin id…"
          className="min-h-11 w-full min-w-0 bg-transparent text-sm text-ink placeholder:text-muted" />
      </label>
      <Button type={nestedInForm ? "button" : "submit"} disabled={disabled || busy !== null} onClick={nestedInForm ? () => void runCatalogueSearch(query.trim()) : undefined}>{busy === "catalogue" ? "Searching catalogue…" : "Search catalogue"}</Button>
      <Button type="button" variant="secondary" disabled={disabled || busy !== null} onClick={() => void runLiveSearch()}>
        {busy === "live" ? "Searching CoinGecko…" : "Search CoinGecko live"}
      </Button>
    </form>
    <p className="text-xs leading-5 text-muted">
      Catalogue search reads stored assets only. Live search uses one explicit CoinGecko call and
      proves identity, not that history exists. <Link className="text-accent underline underline-offset-4" href="/markets">Browse asset charts</Link>
    </p>
    {error ? <p role="alert" className="text-sm text-warn">{error}</p> : null}
    {catalogue === null && busy === "catalogue" ? <p role="status" className="text-sm text-muted">Reading the cached asset catalogue…</p> : null}
    {catalogue !== null && catalogue.length === 0 ? (
      <p role="status" className="text-sm text-muted">No cached assets match. Try a different search or CoinGecko live search.</p>
    ) : null}
    <ul className="divide-y divide-line border-y border-line">
      {(catalogue ?? []).map((asset) => {
        const entry = asset.history?.[timeframe];
        const selected = selectedInstrumentId === `coin:${asset.provider_asset_id}`;
        return <li key={asset.id}>
          <button type="button" disabled={disabled} aria-pressed={selected} onClick={() => onSelect(assetCandidateFromCatalogue(asset))}
            className={`flex min-h-16 w-full items-center gap-3 px-3 py-2 text-left ${selected ? "bg-accent-soft" : "hover:bg-surface-2"}`}>
            <TokenIcon symbol={asset.symbol} size={26} />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-ink">
                {asset.name} <span className="font-normal text-muted">({asset.symbol.toUpperCase()})</span>
              </span>
              <span className="block truncate text-xs text-muted">
                CoinGecko id {asset.provider_asset_id}
                {asset.rank !== null ? ` · Market-cap rank ${asset.rank}` : " · Rank unavailable"} · USD reference price
              </span>
              <span className="block text-xs text-muted">
                {entry && entry.candles > 0 && entry.first_ts !== null && entry.last_ts !== null
                  ? `${entry.candles.toLocaleString("en-GB")} cached ${timeframe} candles, ${utc(entry.first_ts)} to ${utc(entry.last_ts + (timeframe === "1d" ? 86_400 : 3_600))}`
                  : `No cached ${timeframe} candles yet. Loading history fetches only missing native chunks.`}
              </span>
            </span>
            <span className="shrink-0 text-xs text-muted">{selected ? "Selected" : "Select"}</span>
          </button>
        </li>;
      })}
    </ul>
    {live !== null ? (
      <div className="space-y-2">
        <h3 className="font-medium">CoinGecko live results</h3>
        {live.length === 0 ? <p role="status" className="text-sm text-muted">CoinGecko returned no matching assets.</p> : null}
        <ul className="divide-y divide-line border-y border-line">
          {live.map((coin) => (
            <li key={coin.id}>
              <button type="button" disabled={disabled} aria-pressed={selectedInstrumentId === coin.instrument_id} onClick={() => onSelect({
                assetId: coin.asset_id, coinId: coin.coin_id, instrumentId: coin.instrument_id,
                symbol: coin.symbol, name: coin.name, rank: coin.market_cap_rank, history: {},
              })} className="flex min-h-16 w-full items-center gap-3 px-3 py-2 text-left hover:bg-surface-2">
                <TokenIcon symbol={coin.symbol} size={26} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-ink">
                    {coin.name} <span className="font-normal text-muted">({coin.symbol.toUpperCase()})</span>
                  </span>
                  <span className="block truncate text-xs text-muted">
                    CoinGecko id {coin.coin_id}
                    {coin.market_cap_rank !== null ? ` · Market-cap rank ${coin.market_cap_rank}` : " · Rank unavailable"}
                  </span>
                  <span className="block text-xs text-muted">
                    {coin.in_catalogue ? "In the stored catalogue." : "Not in the stored catalogue yet. Selecting it stores this identity, then history can load."}
                  </span>
                </span>
                <span className="shrink-0 text-xs text-muted">Select</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    ) : null}
  </section>;
}
