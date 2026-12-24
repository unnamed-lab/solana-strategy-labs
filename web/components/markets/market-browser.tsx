"use client";

import { InformationCircleIcon, Search01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { BrandMark } from "@/components/shell/brand-mark";
import { SimulationBadge } from "@/components/shell/simulation-badge";
import { TokenIcon } from "@/components/ui/token-icon";
import { UniverseScreen } from "@/components/universe/universe-screen";
import { MarketAssetsSchema, preferredBitcoin, type MarketAsset, type MarketKind } from "@/lib/markets/contracts";

import { InstrumentChart } from "./market-history";

type MarketView = MarketKind | "pools";

const VIEWS: { value: MarketView; label: string; mobile: string }[] = [
  { value: "crypto", label: "Top 100 crypto", mobile: "Crypto" },
  { value: "pools", label: "Solana pools", mobile: "Pools" },
  { value: "stock", label: "Global stocks", mobile: "Stocks" },
  { value: "forex", label: "Forex pairs", mobile: "Forex" },
];

function initialView(param: string | null): MarketView {
  return param === "pools" || param === "stock" || param === "forex" ? param : "crypto";
}

export function MarketBrowser(): React.JSX.Element {
  const params = useSearchParams();
  const [view, setView] = useState<MarketView>(() => initialView(params.get("view")));
  const [openedAt] = useState(() => Math.floor(Date.now() / 1000));
  return (
    <section aria-labelledby="market-browser-title" className="markets-browser min-w-0" data-testid="market-browser">
      <div className="mb-4 flex min-h-11 items-center justify-between gap-2 border-b border-line pb-3 sm:hidden">
        <div className="flex min-w-0 items-center gap-2"><BrandMark className="h-6 w-6 shrink-0" /><span className="text-xs font-semibold text-ink">Strategy Lab</span></div>
        <SimulationBadge />
      </div>
      <header className="mb-4 flex items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-3"><h1 id="market-browser-title" className="text-2xl font-semibold leading-tight text-ink">Markets</h1><span className="hidden sm:inline-flex"><SimulationBadge /></span></div>
          <p className="mt-1 text-xs leading-5 text-muted sm:text-sm">Discover assets and pools. Charts are for inspection; backtests run in the Lab on validated datasets.</p>
        </div>
        <span className="hidden min-h-11 items-center gap-2 text-xs text-muted md:inline-flex"><HugeiconsIcon icon={InformationCircleIcon} size={16} aria-hidden />Cache-only market data</span>
      </header>
      <fieldset className="mb-3 flex min-w-0 rounded-input border border-line-strong bg-surface p-1">
        <legend className="sr-only">Market category</legend>
        {VIEWS.map((option) => <label key={option.value} className="relative flex min-h-11 flex-1 cursor-pointer items-center justify-center whitespace-nowrap rounded-md px-3 text-xs font-medium has-[:checked]:bg-accent has-[:checked]:text-accent-ink has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent md:flex-none md:px-5">
          <input type="radio" name="market-category" value={option.value} checked={view === option.value} onChange={() => setView(option.value)} className="sr-only" />
          <span className="sm:hidden">{option.mobile}</span><span className="hidden sm:inline">{option.label}</span>
        </label>)}
      </fieldset>
      {view === "pools" ? <UniverseScreen openedAt={openedAt} embedded /> : <MarketSelection key={view} kind={view} />}
    </section>
  );
}

function MarketSelection({ kind }: { kind: MarketKind }): React.JSX.Element {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [retry, setRetry] = useState(0);
  const [assets, setAssets] = useState<MarketAsset[]>([]);
  const [selected, setSelected] = useState<MarketAsset | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [notice, setNotice] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const selection = useRef<MarketAsset | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    const timer = setTimeout(() => {
      const params = new URLSearchParams({ kind, q: query, limit: "100", offset: String(page * 100) });
      void fetch(`/api/markets/assets?${params}`, { signal: AbortSignal.any([abort.signal, AbortSignal.timeout(15_000)]), cache: "no-store" })
        .then(async (response) => {
          if (!response.ok) throw new Error("Catalogue unavailable");
          return MarketAssetsSchema.parse(await response.json());
        })
        .then((data) => {
          if (abort.signal.aborted) return;
          setAssets(data.assets); setNotice(data.notice); setHasMore(data.has_more); setStatus("ready");
          if (selection.current === null && query === "" && page === 0) {
            const initial = kind === "crypto" ? preferredBitcoin(data.assets) : data.assets[0] ?? null;
            selection.current = initial; setSelected(initial);
          }
        })
        .catch(() => {
          if (abort.signal.aborted) return;
          setStatus("error"); setNotice("The market catalogue could not be read. Check the data service and retry.");
        });
    }, 250);
    return () => { clearTimeout(timer); abort.abort(); };
  }, [kind, query, page, retry]);

  function select(asset: MarketAsset): void { selection.current = asset; setSelected(asset); }
  function search(value: string): void { setQuery(value); setPage(0); setStatus("loading"); }
  function reload(): void { setStatus("loading"); setRetry((value) => value + 1); }
  const catalogueHelp = kind === "crypto" ? "Ranked by market cap · CoinGecko" : kind === "stock" ? "Exchange coverage depends on provider plan" : "Currency pairs · Twelve Data";
  const pickerAssets = selected !== null && !assets.some((asset) => asset.id === selected.id) ? [selected, ...assets] : assets;

  return <>
    <div className="mb-3 flex justify-end">
      <label className="flex min-h-11 w-full items-center gap-2 rounded-input border border-line-strong bg-surface px-3 focus-within:outline-2 focus-within:outline-accent md:w-80">
        <HugeiconsIcon icon={Search01Icon} size={17} className="shrink-0 text-muted" aria-hidden />
        <span className="sr-only">Search symbol or pair</span>
        <input type="search" name="market-search" autoComplete="off" spellCheck={false} maxLength={100} value={query} onChange={(event) => search(event.target.value)} placeholder="Search symbol or pair…" className="market-search min-h-11 w-full min-w-0 bg-transparent text-sm text-ink placeholder:text-muted" />
      </label>
    </div>
    <div className="overflow-hidden rounded-card border border-line bg-surface">
      <div className="grid min-w-0 lg:grid-cols-[minmax(220px,28%)_minmax(0,1fr)]">
        <aside aria-label="Market instruments" className="min-w-0 border-b border-line lg:border-b-0 lg:border-r">
          <div className="hidden items-center justify-between border-b border-line px-4 py-3 text-xs text-muted lg:flex"><span>{kind === "crypto" ? "Rank / asset" : "Instrument"}</span><span>{kind === "crypto" ? "USD charts" : "Chart only"}</span></div>
          <div className="p-3 lg:hidden">
            <label htmlFor="market-instrument" className="mb-1 block text-xs text-muted">{status === "loading" ? "Loading instruments…" : query ? "Matching instruments" : "Selected instrument"}</label>
            <select id="market-instrument" className="market-control w-full" value={selected?.id ?? ""} onChange={(event) => { const asset = pickerAssets.find((item) => item.id === event.target.value); if (asset) select(asset); }} disabled={status !== "ready" || pickerAssets.length === 0}>
              <option value="" disabled>Select an instrument</option>
              {pickerAssets.map((asset) => <option key={asset.id} value={asset.id}>{asset.symbol.toUpperCase()} · {asset.name}{asset.exchange ? ` · ${asset.exchange}` : ""}</option>)}
            </select>
          </div>
          <div aria-busy={status === "loading"}>
            {status === "loading" ? <div role="status" className="hidden space-y-4 p-4 lg:block"><span className="sr-only">Loading catalogue</span>{[0, 1, 2, 3, 4].map((index) => <div key={index} className="flex items-center gap-3" aria-hidden><div className="h-8 w-8 rounded-full bg-surface-3" /><div className="flex-1 space-y-2"><div className="h-3 w-1/3 rounded bg-surface-3" /><div className="h-2 w-2/3 rounded bg-surface-2" /></div></div>)}</div> : null}
            {status === "error" ? <div className="space-y-3 p-4" role="alert"><h2 className="text-sm font-medium text-ink">Catalogue unavailable</h2><p className="text-xs leading-5 text-muted">{notice}</p><button type="button" className="market-control" onClick={reload}>Retry catalogue</button></div> : null}
            {status === "ready" && assets.length === 0 ? <div role="status" className="space-y-3 p-4"><p className="text-sm font-medium text-ink">{query ? "No matching instruments" : "No cached catalogue"}</p><p className="text-xs leading-5 text-muted">{query ? "Try a different symbol or company name." : "An operator must import the catalogue. Retrying only reads the cache."}</p><button type="button" className="market-control" onClick={query ? () => search("") : reload}>{query ? "Clear search" : "Retry catalogue"}</button></div> : null}
            {status === "ready" && assets.length > 0 ? <div className="scroll-slim hidden max-h-[440px] overflow-y-auto p-2 lg:block">
              {assets.map((asset) => <button type="button" key={asset.id} aria-pressed={selected?.id === asset.id} onClick={() => select(asset)} className={`mb-1 flex min-h-16 w-full items-center gap-3 rounded-input border px-3 py-2 text-left ${selected?.id === asset.id ? "border-accent-line bg-accent-soft" : "border-transparent hover:bg-surface-2"}`}>
                {asset.rank !== null ? <span className="w-5 shrink-0 text-right text-xs tabular-nums text-muted">{asset.rank}</span> : null}
                <MarketSymbol asset={asset} />
                <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold text-ink">{asset.symbol.toUpperCase()}</span><span className="block truncate text-xs text-muted" title={asset.name}>{asset.name}</span>{asset.exchange ? <span className="block truncate text-xs text-muted">{asset.exchange}{asset.country ? ` · ${asset.country}` : ""}</span> : null}{asset.capabilities ? <span className="mt-1 flex flex-wrap gap-1">
                  {asset.kind === "crypto" ? <>
                    <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[11px] text-muted">{asset.capabilities.candlestick_intervals.length ? `Candles stored: ${asset.capabilities.candlestick_intervals.join(", ")}` : "No stored candles"}</span>
                    <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[11px] text-muted">{asset.capabilities.volume_available ? "Volume available" : "No candle volume"}</span>
                  </> : <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[11px] text-muted">Chart only</span>}
                </span> : null}</span>
                {selected?.id === asset.id ? <span className="sr-only">Selected</span> : null}
              </button>)}
            </div> : null}
          </div>
          {page > 0 || hasMore ? <div className="flex flex-wrap gap-2 border-t border-line p-3"><button type="button" disabled={page === 0 || status === "loading"} className="market-control" onClick={() => { setPage((value) => value - 1); setStatus("loading"); }}>Previous</button><button type="button" disabled={!hasMore || status === "loading"} className="market-control" onClick={() => { setPage((value) => value + 1); setStatus("loading"); }}>Next</button></div> : null}
          <p className="border-t border-line px-4 py-3 text-xs leading-5 text-muted">{catalogueHelp}</p>
        </aside>
        {selected !== null ? <InstrumentChart key={selected.id} asset={selected} /> : <div className="flex min-h-[360px] min-w-0 flex-col items-center justify-center gap-3 px-6 text-center sm:min-h-[480px]" role="status">
          <HugeiconsIcon icon={InformationCircleIcon} size={28} className="text-accent" aria-hidden />
          <h2 className="text-base font-semibold text-ink">{status === "loading" ? "Loading markets" : kind === "crypto" ? "Bitcoin data unavailable" : "Select an instrument"}</h2>
          <p className="max-w-sm text-sm leading-6 text-muted">{status === "loading" ? "Reading the local market catalogue." : status === "error" ? "The data service could not be reached. Retry the catalogue to restore market selection." : kind === "crypto" ? "BTC/USD is the default chart. Import the Bitcoin catalogue and history to display it. No generated prices are substituted." : "Choose a cached instrument to inspect its historical candles."}</p>
        </div>}
      </div>
    </div>
    <p className="mt-3 text-xs leading-5 text-muted">Charts are for inspection. Backtests run in the Lab on stored, validated datasets. Data by <a href={kind === "crypto" ? "https://www.coingecko.com" : "https://twelvedata.com"} className="underline underline-offset-4">{kind === "crypto" ? "CoinGecko" : "Twelve Data"}</a>. Historical prices are not executable quotes.</p>
  </>;
}

export function MarketSymbol({ asset }: { asset: MarketAsset }): React.JSX.Element {
  return asset.kind === "crypto" ? <TokenIcon symbol={asset.symbol} size={26} /> : <span aria-hidden className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-surface-3 text-xs font-semibold text-muted">{asset.symbol.slice(0, 2).toUpperCase()}</span>;
}
