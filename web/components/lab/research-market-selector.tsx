"use client";

import { useEffect, useRef, useState, useSyncExternalStore, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { FilterIcon, Search01Icon } from "@hugeicons/core-free-icons";
import { Button } from "@/components/ui/primitives";
import { TokenPair } from "@/components/ui/token-icon";
import type { DiscoveryPool } from "@/lib/contract/discovery";
import { ResearchPoolsSchema, type DiscoveryResponse, type ResearchPool } from "@/lib/contract/research";
import { formatCompactUsd, formatDate, formatFixed, formatUsdWhole } from "@/lib/format";
import { discoverMarkets, discoveredMarket, type MarketCandidate } from "@/lib/lab/discovery";
import { isResearchTimeframe, RESEARCH_TIMEFRAMES, utc, type ResearchTimeframe } from "@/lib/lab/readiness";
import { useResearchResource } from "@/lib/lab/use-research-resource";

export const RESEARCH_CONTROL = "workflow-field";
const subscribeHydration = (): (() => void) => () => {};
const clientHydrated = (): boolean => true;
const serverHydrated = (): boolean => false;

export { isResearchTimeframe, RESEARCH_TIMEFRAMES, type ResearchTimeframe };

const THRESHOLDS: ReadonlyArray<{ key: "minLiquidityUsd" | "minVolumeUsd" | "minHistoryDays"; label: string; max: number }> = [
  { key: "minLiquidityUsd", label: "Minimum liquidity seen (USD)", max: 1_000_000_000_000 },
  { key: "minVolumeUsd", label: "Minimum 24h volume seen (USD)", max: 1_000_000_000_000 },
  { key: "minHistoryDays", label: "Minimum history span (days)", max: 3_650 },
];

export interface ResearchCriteria {
  q: string;
  minLiquidityUsd: string;
  minVolumeUsd: string;
  minCandles: string;
  minHistoryDays: string;
  age: "any" | "established" | "newer";
  verifiedOnly: boolean;
}

/** The criteria a first search applies, chosen to show only defensible history. */
export const DEFAULT_RESEARCH_CRITERIA: ResearchCriteria = {
  q: "",
  minLiquidityUsd: "10000",
  minVolumeUsd: "1000",
  minCandles: "60",
  minHistoryDays: "30",
  age: "any",
  verifiedOnly: true,
};

/** No minimum at all, so a researcher can inspect what the cache actually holds. */
export function inspectableResearchCriteria(): ResearchCriteria {
  return { q: "", minLiquidityUsd: "", minVolumeUsd: "", minCandles: "", minHistoryDays: "", age: "any", verifiedOnly: false };
}

/** Drops every threshold but keeps the typed search, so a query is not lost. */
export function relaxResearchCriteria(criteria: ResearchCriteria): ResearchCriteria {
  return { ...criteria, minLiquidityUsd: "", minVolumeUsd: "", minCandles: "", minHistoryDays: "", verifiedOnly: false };
}

function numericParam(raw: string, max: number): string | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const value = Number(trimmed);
  if (!Number.isFinite(value) || value < 0 || value > max) return null;
  return String(value);
}

function amountParam(raw: string, max: number): number | null {
  const param = numericParam(raw, max);
  return param === null ? null : Number(param);
}

/**
 * Builds the cache-only request. An empty field means no minimum, so it is
 * omitted: sending zero would exclude pools whose liquidity is unknown rather
 * than unfiltered, which is the opposite of what a blank field promises.
 */
export function researchPoolsUrl(criteria: ResearchCriteria, timeframe: string): string {
  const params = new URLSearchParams();
  const search = criteria.q.trim();
  if (search) params.set("q", search);
  const liquidity = numericParam(criteria.minLiquidityUsd, 1_000_000_000_000);
  if (liquidity !== null) params.set("min_liquidity_usd_seen", liquidity);
  const volume = numericParam(criteria.minVolumeUsd, 1_000_000_000_000);
  if (volume !== null) params.set("min_volume_h24_usd_seen", volume);
  const candles = numericParam(criteria.minCandles, 1_000_000);
  if (candles !== null) params.set("min_candles", candles);
  const history = numericParam(criteria.minHistoryDays, 3_650);
  if (history !== null) params.set("min_history_days", history);
  params.set("pool_age", criteria.age);
  params.set("verified_only", String(criteria.verifiedOnly));
  params.set("timeframe", timeframe);
  params.set("limit", "50");
  return `/api/research/pools?${params.toString()}`;
}

/** Names every applied value, including the defaults, so nothing is hidden silently. */
export function describeResearchCriteria(criteria: ResearchCriteria, timeframe: string): string {
  const search = criteria.q.trim();
  const parts: string[] = [search ? `search "${search}"` : "no search text"];
  const liquidity = amountParam(criteria.minLiquidityUsd, 1_000_000_000_000);
  parts.push(liquidity === null ? "no liquidity minimum" : `liquidity seen at least ${formatUsdWhole(liquidity)}`);
  const volume = amountParam(criteria.minVolumeUsd, 1_000_000_000_000);
  parts.push(volume === null ? "no 24h volume minimum" : `24h volume seen at least ${formatUsdWhole(volume)}`);
  const candles = amountParam(criteria.minCandles, 1_000_000);
  parts.push(candles === null ? "no cached candle minimum" : `at least ${formatFixed(candles, 0)} cached candles`);
  const history = amountParam(criteria.minHistoryDays, 3_650);
  parts.push(history === null ? "no history minimum" : `at least ${formatFixed(history, 0)} days of history`);
  parts.push(criteria.age === "any" ? "any pool age" : criteria.age === "established" ? "pools at least 90 days old" : "pools under 90 days old");
  parts.push(criteria.verifiedOnly ? "verified CoinGecko candles only" : "verified and unverified cache entries");
  return `On ${timeframe} candles: ${parts.join("; ")}.`;
}

const EXCLUSION_LABELS: Readonly<Record<string, string>> = {
  liquidity: "liquidity seen",
  volume: "24h volume seen",
  age: "pool age",
  candles: "cached candles",
  span: "history span",
  verification: "CoinGecko verification",
};
const EXCLUSION_ORDER = ["liquidity", "volume", "age", "candles", "span", "verification"] as const;

/** Names each exclusion rule once, in a stable order, and omits rules nothing hit. */
export function describeExclusions(excluded: Readonly<Record<string, number>>): string {
  const known: readonly string[] = EXCLUSION_ORDER;
  const keys = [...known.filter(key => (excluded[key] ?? 0) > 0),
    ...Object.keys(excluded).filter(key => !known.includes(key) && (excluded[key] ?? 0) > 0).sort()];
  return keys.map(key => `${EXCLUSION_LABELS[key] ?? key.replace(/_/g, " ")} (${excluded[key]})`).join(", ");
}

type DiscoveryState =
  | { kind: "idle" }
  | { kind: "loading"; q: string; page: number }
  | { kind: "ready"; q: string; page: number; response: DiscoveryResponse }
  | { kind: "error"; q: string; page: number; message: string };

export function ResearchMarketSelector({ timeframe, selectedId, onSelect, disabled, onInterval, minimum = 60 }: {
  timeframe: string; selectedId: string; onSelect: (pool: MarketCandidate) => void; disabled: boolean;
  onInterval?: (value: ResearchTimeframe) => void; minimum?: number;
}): ReactElement {
  const [draft, setDraft] = useState<ResearchCriteria>(DEFAULT_RESEARCH_CRITERIA);
  const [applied, setApplied] = useState<ResearchCriteria>(DEFAULT_RESEARCH_CRITERIA);
  const [expanded, setExpanded] = useState(false);
  const [discovery, setDiscovery] = useState<DiscoveryState>({ kind: "idle" });
  const finder = useRef<AbortController | null>(null);
  const interactive = useSyncExternalStore(subscribeHydration, clientHydrated, serverHydrated);
  const supported = isResearchTimeframe(timeframe);
  const { resource, retry } = useResearchResource(supported ? researchPoolsUrl(applied, timeframe) : null, ResearchPoolsSchema);
  const locked = disabled || !interactive;

  useEffect(() => () => finder.current?.abort(), []);

  function apply(next: ResearchCriteria): void {
    setDraft(next);
    setApplied(next);
    retry();
  }

  async function discover(page: number): Promise<void> {
    const q = draft.q.trim();
    if (!q) {
      setDiscovery({ kind: "error", q, page, message: "Enter a token name, symbol or Solana address first. CoinGecko needs a query, so no call was made." });
      return;
    }
    finder.current?.abort();
    const controller = new AbortController();
    finder.current = controller;
    setDiscovery({ kind: "loading", q, page });
    try {
      const response = await discoverMarkets(q, page, controller.signal);
      if (controller.signal.aborted) return;
      setDiscovery({ kind: "ready", q, page, response });
    } catch (error) {
      if (controller.signal.aborted) return;
      setDiscovery({ kind: "error", q, page, message: error instanceof Error && !(error instanceof TypeError)
        ? error.message : "Discovery is offline or unreachable. The cached market list still works." });
    }
  }

  if (!supported) {
    return <section id="market-selection" className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5">
      <h2 className="text-lg font-medium text-ink">Select a market</h2>
      <div role="alert" className="max-w-prose space-y-2 text-sm leading-6 text-warn"><p>Market search covers {RESEARCH_TIMEFRAMES.join(", ")} candles. This strategy executes on {timeframe}, so the cached market list cannot be filtered for it and no market request was made.</p><p className="text-muted">Change the execution interval in the strategy builder, or choose a saved strategy with one of the supported intervals.</p></div>
    </section>;
  }

  return <section id="market-selection" className="workflow-panel space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-xl font-semibold tracking-tight text-ink">Select a market</h2>
      {onInterval ? <div className="flex items-center gap-2 text-xs text-muted">
        <span>Interval</span><div role="group" aria-label="Candle interval" className="flex gap-1">
          {RESEARCH_TIMEFRAMES.map(tf => <button type="button" key={tf} aria-pressed={timeframe === tf} disabled={locked}
            className={`tnum min-h-11 min-w-11 rounded-input px-2 text-sm ${timeframe === tf ? "bg-accent-soft font-medium text-accent" : "hover:bg-surface-2 hover:text-ink"}`}
            onClick={() => onInterval(tf)}>{tf}</button>)}
        </div>
      </div> : <p className="text-sm text-muted">Strategy interval · {timeframe}</p>}
    </div>
    <p className="text-sm leading-5 text-muted">Choose a Solana pool. Each pool has its own price history, even for the same pair.</p>
    <form className="space-y-4" aria-busy={!interactive} onSubmit={(event) => { event.preventDefault(); apply({ ...draft, q: draft.q.trim() }); }}>
      <fieldset disabled={locked} className="min-w-0 space-y-4">
        <legend className="sr-only">Research eligibility criteria</legend>
        <div className="flex min-w-0 flex-wrap items-end gap-2">
          <label className="min-w-0 flex-[1_1_14rem] text-sm text-muted">
            <span className="mb-2 block">Search pair, token address, pool address or DEX</span>
            <span className="relative block"><HugeiconsIcon icon={Search01Icon} size={18} className="pointer-events-none absolute top-3 left-3" aria-hidden />
              <input className="workflow-field !pl-10" type="search" autoComplete="off" placeholder="SOL / USDC or Raydium" spellCheck={false} maxLength={200} value={draft.q} onChange={(event) => setDraft((current) => ({ ...current, q: event.target.value }))} />
            </span>
          </label>
          <Button type="submit" variant="secondary" disabled={locked} className="max-sm:grow">Search markets</Button>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-x-2">
          <label className="flex min-h-11 items-center gap-2 text-sm text-muted"><input type="checkbox" className="size-4" checked={draft.verifiedOnly} onChange={(event) => apply({ ...draft, verifiedOnly: event.target.checked })} />Verified CoinGecko candles only</label>
          <Button variant="quiet" className="px-1 text-sm" aria-expanded={expanded} aria-controls="research-filters" onClick={() => setExpanded(!expanded)}><HugeiconsIcon icon={FilterIcon} size={17} aria-hidden />Advanced filters</Button>
        </div>
        <div id="research-filters" hidden={!expanded} className="space-y-3 border-y border-line py-3">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {THRESHOLDS.map((field) => <label key={field.key} className="block space-y-2 text-sm text-muted"><span>{field.label}</span><input className={RESEARCH_CONTROL} type="number" autoComplete="off" min={0} max={field.max} value={draft[field.key]} onChange={(event) => setDraft((current) => ({ ...current, [field.key]: event.target.value }))} /></label>)}
          <label className="block space-y-2 text-sm text-muted"><span>Minimum cached candles</span><input className={RESEARCH_CONTROL} type="number" autoComplete="off" min={0} max={1000000} value={draft.minCandles} onChange={(event) => setDraft((current) => ({ ...current, minCandles: event.target.value }))} /></label>
          <label className="block space-y-2 text-sm text-muted"><span>Pool age</span><select className={RESEARCH_CONTROL} value={draft.age} onChange={(event) => setDraft((current) => ({ ...current, age: event.target.value as ResearchCriteria["age"] }))}><option value="any">Any known or unknown age</option><option value="established">Established pool (at least 90 days)</option><option value="newer">Newer pool (under 90 days)</option></select></label>
        </div>
        <div className="flex flex-wrap gap-2"><Button type="submit">Apply filters</Button><Button variant="quiet" onClick={() => apply(DEFAULT_RESEARCH_CRITERIA)}>Restore defaults</Button></div>
        <p className="text-sm leading-5 text-muted">Applied. {describeResearchCriteria(applied, timeframe)}</p>
        <p className="text-xs leading-5 text-muted">Defaults require verified CoinGecko candles, 60 or more bars over at least 30 days, $10,000 liquidity and $1,000 in 24h volume seen at least once. Inactive pools can appear. Candle verification does not verify token identity.</p>
        </div>
      </fieldset>
    </form>
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
      <p className="max-w-prose text-xs leading-5 text-muted">Cache search reads only history already loaded on this machine. CoinGecko discovery searches the provider for any Solana pool, including one this cache has never seen, and uses one API call.</p>
      <Button type="button" variant="secondary" disabled={locked || discovery.kind === "loading"} onClick={() => void discover(1)}>
        {discovery.kind === "loading" ? "Searching CoinGecko…" : "Discover on CoinGecko"}
      </Button>
    </div>
    {discovery.kind === "loading" ? <div role="status" className="space-y-3">
      <p className="text-sm text-muted">Searching CoinGecko for “{discovery.q}”…</p>
      <div className="h-24 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" />
    </div> : null}
    {discovery.kind === "error" ? <div role="alert" className="space-y-2 border-t border-line pt-4">
      <h3 className="text-base text-ink">CoinGecko discovery did not answer</h3>
      <p className="max-w-prose text-sm leading-6 text-neg">{discovery.message}</p>
      <p className="max-w-prose text-xs leading-5 text-muted">The cached list is unchanged and nothing was substituted. {discovery.q ? `The query was “${discovery.q}”.` : "Type a query to search the provider."}</p>
      <div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={locked} onClick={() => void discover(discovery.page)}>Retry discovery</Button></div>
    </div> : null}
    {discovery.kind === "ready" ? <DiscoveryResults q={discovery.q} page={discovery.page} response={discovery.response}
      selectedId={selectedId} locked={locked} onSelect={onSelect} onPage={next => void discover(next)} /> : null}
    {resource.kind === "loading" ? <div role="status" className="space-y-3"><p className="text-sm text-muted">Loading market coverage…</p><div className="h-28 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /></div> : null}
    {resource.kind === "error" ? <div role="alert" className="space-y-2"><p className="text-sm text-neg">{resource.message}</p><div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={locked} onClick={retry}>Retry markets</Button><Button variant="quiet" disabled={locked} onClick={() => apply(inspectableResearchCriteria())}>Reset search and filters</Button></div></div> : null}
    {resource.kind === "ready" && resource.data.pools.length === 0 ? <div role="status" className="space-y-3 border-t border-line pt-4"><h3 className="text-base text-ink">No eligible markets found</h3><p className="max-w-prose text-sm leading-6 text-muted">No cached pool meets the applied criteria on {timeframe}. {cacheExclusionNote(resource.data)}Nothing has been substituted. Relax the thresholds to keep your search, or clear everything to inspect the cache.</p><div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={locked} onClick={() => apply(relaxResearchCriteria(applied))}>Relax thresholds{applied.q.trim() ? ", keep search" : ""}</Button><Button variant="quiet" disabled={locked} onClick={() => apply(inspectableResearchCriteria())}>Clear search and filters</Button></div></div> : null}
    {resource.kind === "ready" && resource.data.pools.length > 0 ? <div>
      <div className="flex flex-wrap items-center justify-between gap-x-2 border-b border-line">
        <p role="status" className="text-sm font-medium">{resource.data.total} matching pools on {timeframe}{resource.data.has_more ? ", first 50 shown" : ""}</p>
        <Button variant="quiet" className="px-1 text-xs text-accent" disabled={locked} onClick={() => apply(inspectableResearchCriteria())}>Reset search and filters</Button>
      </div>
      {cacheExclusionNote(resource.data) ? <p className="border-b border-line py-2 text-xs leading-5 text-muted">{cacheExclusionNote(resource.data)}</p> : null}
      <ul className="scroll-slim max-h-[30rem] divide-y divide-line overflow-auto">{resource.data.pools.map(pool => <MarketRow key={pool.pool_id} pool={pool} minimum={minimum} selected={selectedId === pool.pool_id} locked={locked} onSelect={onSelect} />)}</ul>
      <p className="border-t border-line pt-4 text-xs leading-5 text-muted">Volume and liquidity are historical peaks. Cached activity does not establish current tradability. Check the exact dates before running.</p>
    </div> : null}
  </section>;
}

/** Distinguishes a filtered-out cache hit from a market the cache has never seen. */
function cacheExclusionNote(data: { hidden?: number; excluded?: Record<string, number> }): string {
  const summary = describeExclusions(data.excluded ?? {});
  const hidden = (data.hidden ?? 0) > 0 ? `${data.hidden} cached ${data.hidden === 1 ? "pool" : "pools"} matched the text but ${data.hidden === 1 ? "was" : "were"} hidden by the applied filters.` : "";
  const excluded = summary ? `Excluded by: ${summary}.` : "";
  return [hidden, excluded].filter(Boolean).join(" ");
}

function DiscoveryResults({ q, page, response, selectedId, locked, onSelect, onPage }: {
  q: string; page: number; response: DiscoveryResponse; selectedId: string; locked: boolean;
  onSelect: (pool: MarketCandidate) => void; onPage: (page: number) => void;
}): ReactElement {
  const skipped = response.skipped > 0 ? `${response.skipped} provider ${response.skipped === 1 ? "result was" : "results were"} skipped because it was not a Solana pool with both token mints.` : "";
  const total = response.pools.length;
  return <div className="space-y-3 border-t border-line pt-4">
    <div className="flex flex-wrap items-center justify-between gap-x-2">
      <h3 className="text-base text-ink">CoinGecko discovery · “{response.q}”</h3>
      <p className="text-xs text-muted">Page {page} · observed {utc(response.observed_at)}{response.cache_hit ? " · served from the discovery cache" : ""}</p>
    </div>
    {total === 0 ? <div role="status" className="space-y-2">
      <p className="max-w-prose text-sm leading-6 text-ink">CoinGecko returned no matching Solana pools for “{response.q}”.</p>
      <p className="max-w-prose text-xs leading-5 text-muted">This is a provider answer, not a cache miss. {skipped} Check the spelling or paste the exact pool or token address.</p>
      {response.has_more ? <Button variant="secondary" disabled={locked} onClick={() => onPage(page + 1)}>Next page</Button> : null}
    </div> : <div className="space-y-2">
      <p role="status" className="text-sm font-medium">{total} {total === 1 ? "pool" : "pools"} on CoinGecko{response.has_more ? ", more available" : ""}</p>
      {skipped ? <p className="max-w-prose text-xs leading-5 text-muted">{skipped}</p> : null}
      <ul className="scroll-slim max-h-[26rem] divide-y divide-line overflow-auto">{response.pools.map(pool => <DiscoveryRow key={pool.address} pool={pool} selected={selectedId === pool.address} locked={locked} onSelect={onSelect} />)}</ul>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="max-w-prose text-xs leading-5 text-muted">Live metadata, not history. Selecting a pool loads its own candles separately; no candle count, peak or verification is claimed here.</p>
        {response.has_more ? <Button variant="secondary" disabled={locked} onClick={() => onPage(page + 1)}>Next page</Button> : null}
      </div>
    </div>}
  </div>;
}

function DiscoveryRow({ pool, selected, locked, onSelect }: {
  pool: DiscoveryPool; selected: boolean; locked: boolean; onSelect: (pool: MarketCandidate) => void;
}): ReactElement {
  const base = pool.base_token.address;
  const quote = pool.quote_token.address;
  const identityKnown = base !== null && quote !== null;
  const name = pool.name ?? `${pool.base_token.symbol ?? "Unknown"} / ${pool.quote_token.symbol ?? "Unknown"}`;
  return <li className={`min-w-0 space-y-4 px-1 py-5 ${selected ? "bg-accent-soft" : ""}`}>
    <div className="flex flex-wrap items-center gap-3">
      <TokenPair base={pool.base_token.symbol} quote={pool.quote_token.symbol} baseMint={base} quoteMint={quote} size={25} />
      <div className="min-w-0 flex-1 basis-32">
        <h4 className="text-base font-semibold">{name}</h4>
        <p className="mt-1 text-xs text-muted"><span className="capitalize">{pool.dex_name ?? pool.dex_id ?? "Unknown DEX"}</span> · {pool.created_at === null ? "Creation time unknown" : `Created ${formatDate(pool.created_at)}`} · {pool.status === "active" ? "Active now" : pool.status === "inactive" ? "Inactive now" : "Activity unknown"}</p>
      </div>
      <span className={`text-xs font-medium ${identityKnown ? "text-warn" : "text-neg"}`}>{identityKnown ? "History not loaded" : "Token identity incomplete"}</span>
      <Button variant={selected ? "secondary" : "primary"} disabled={locked || !identityKnown} aria-pressed={selected}
        onClick={() => onSelect(discoveredMarket(pool))}>{selected ? "Selected" : "Select pool"}</Button>
    </div>
    <dl className="grid grid-cols-2 gap-3 text-xs text-muted sm:grid-cols-[1fr_1fr_1fr]">
      <div><dt>24h volume now</dt><dd className="tnum mt-1 text-sm text-ink">{pool.volume_h24_usd === null ? "Unavailable" : formatCompactUsd(pool.volume_h24_usd)}</dd></div>
      <div><dt>Liquidity now</dt><dd className="tnum mt-1 text-sm text-ink">{pool.liquidity_usd === null ? "Unavailable" : formatCompactUsd(pool.liquidity_usd)}</dd></div>
      <div><dt>Price (USD)</dt><dd className="tnum mt-1 text-sm text-ink">{pool.price_usd === null ? "Unavailable" : formatFixed(pool.price_usd, 6)}</dd></div>
    </dl>
    {pool.issues.length > 0 ? <p className="text-xs leading-5 text-warn">Provider notes: {pool.issues.join("; ")}</p> : null}
    <details className="text-xs text-muted"><summary>Pool {pool.address.slice(0, 6)}…{pool.address.slice(-4)} · base and quote mints</summary>
      <p className="mt-2 break-all font-mono">pool {pool.address}</p>
      <p className="break-all font-mono">base {base ?? "unavailable"}</p>
      <p className="break-all font-mono">quote {quote ?? "unavailable"}</p>
    </details>
  </li>;
}

function MarketRow({ pool, selected, locked, onSelect, minimum }: {
  pool: ResearchPool; selected: boolean; locked: boolean; onSelect: (pool: ResearchPool) => void; minimum: number;
}): ReactElement {
  const history = pool.research;
  const reason = history.candle_count === 0 ? "No historical candles" : history.provider === "fixture" ? "Synthetic sample" : history.provider !== "coingecko" ? "Unverified history" : history.candle_count < minimum ? `Needs ${minimum} candles` : history.flagged_candles ? "Quality warnings" : null;
  const activity = pool.status === "alive" ? "Active in cache" : pool.status === "dead" ? "Inactive in cache" : "Activity unknown";
  return <li className={`min-w-0 space-y-4 px-1 py-5 ${selected ? "bg-accent-soft" : ""}`}>
    <div className="flex flex-wrap items-center gap-3">
      <TokenPair base={pool.base_symbol} quote={pool.quote_symbol} baseMint={pool.base_token?.replace(/^solana_/, "")} quoteMint={pool.quote_token?.replace(/^solana_/, "")} size={25} />
      <div className="min-w-0 flex-1 basis-32">
        <h3 className="text-base font-semibold">{pool.name ?? `${pool.base_symbol ?? "Unknown"} / ${pool.quote_symbol ?? "Unknown"}`}</h3>
        <p className="mt-1 text-xs text-muted"><span className="capitalize">{pool.dex ?? "Unknown DEX"}</span> · {activity}</p>
      </div>
      <span className={`text-xs font-medium ${reason ? "text-warn" : "text-pos"}`}>{reason ?? "Verified history"}</span>
      <Button variant={selected || reason ? "secondary" : "primary"} disabled={locked} aria-pressed={selected} onClick={() => onSelect(pool)}>{selected ? "Selected" : "Select pool"}</Button>
    </div>
    <dl className="grid grid-cols-2 gap-3 text-xs text-muted sm:grid-cols-[1fr_1fr_1fr_1.6fr]">
      <div><dt>Peak 24h volume</dt><dd className="tnum mt-1 text-sm text-ink">{pool.volume_h24_usd_seen === null ? "Unavailable" : formatCompactUsd(pool.volume_h24_usd_seen)}</dd></div>
      <div><dt>Peak liquidity</dt><dd className="tnum mt-1 text-sm text-ink">{pool.reserve_usd_seen === null ? "Unavailable" : formatCompactUsd(pool.reserve_usd_seen)}</dd></div>
      <div><dt>{history.timeframe} candles</dt><dd className="tnum mt-1 text-sm text-ink">{formatFixed(history.candle_count, 0)}</dd></div>
      <div><dt>Coverage (UTC)</dt><dd className="tnum mt-1 text-sm text-ink">{history.first_ts != null && history.last_ts != null ? `${formatDate(history.first_ts)} – ${formatDate(history.last_ts)}` : "Unavailable"}</dd></div>
    </dl>
    <details className="text-xs text-muted"><summary>Pool {pool.address.slice(0, 6)}…{pool.address.slice(-4)} · {history.available_timeframes.map(item => item.timeframe).join(", ") || "No intervals"}</summary>
      <p className="break-all font-mono">{pool.address}</p>
      {history.available_timeframes.map(item => <p className="mt-2" key={item.timeframe}>{item.timeframe} · {item.candle_count} candles · {utc(item.first_ts)} to {utc(item.last_ts)}</p>)}
    </details>
  </li>;
}
