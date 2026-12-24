"use client";

import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { StarIcon } from "@hugeicons/core-free-icons";

import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import { DiscoveryDocumentSchema, NativePoolIntervalSchema, type DiscoveryPool } from "@/lib/contract/discovery";
import { formatCompactUsd, formatPrice, formatShortTimestamp } from "@/lib/format";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { PAGE_SIZE_KEY, WATCHLIST_KEY, parseStringList, usePreference } from "@/lib/prefs";
import { favouritePool, filterPools, pagePools, summarisePools } from "@/lib/universe/model";

import { PoolDetail, PoolToken, poolLabel } from "./pool-detail";

const CONTROL = "workflow-field";
const FILTERS = [["all", "All pools"], ["trending", "Trending"], ["liquidity", "Most liquid"], ["volume", "Highest volume"], ["newest", "Newest"], ["inactive", "Inactive pools"]] as const;

export function UniverseScreen({ openedAt, embedded = false }: { openedAt: number; embedded?: boolean }): ReactElement {
  const params = useSearchParams();
  const [searchDraft, setSearchDraft] = useState(params.get("q") ?? "");
  const [watchlistRaw, setWatchlistRaw] = usePreference(WATCHLIST_KEY, "[]");
  const [size] = usePreference(PAGE_SIZE_KEY, "10");
  const watchlist = new Set(parseStringList(watchlistRaw));
  const tab = params.get("tab") ?? "pools";
  const quick = params.get("quick") ?? "all";
  const dataset = quick === "trending" ? "trending" : quick === "newest" ? "new" : "top";
  const timeframe = NativePoolIntervalSchema.safeParse(params.get("timeframe") ?? "15m").data;
  const discovery = useResearchResource(`/api/universe?dataset=${dataset}`, DiscoveryDocumentSchema);
  const document = discovery.resource.kind === "ready" ? discovery.resource.data : null;
  const allPools = document?.pools ?? [];
  const filtered = filterPools(allPools, { query: params.get("q") ?? "", dex: params.get("dex") ?? "all",
    status: quick === "inactive" ? "inactive" : params.get("status") ?? "all",
    minLiquidity: Number(params.get("liquidity") ?? 0), minVolume: Number(params.get("volume") ?? 0),
    sort: params.get("sort") ?? (quick === "liquidity" ? "liquidity" : quick === "volume" ? "volume" : quick === "newest" ? "newest" : "all"),
    direction: params.get("direction") === "asc" ? "asc" : "desc", favourites: tab === "watchlist" ? watchlist : undefined });
  const page = pagePools(filtered, Number(params.get("page") ?? 1), Number(size));
  const requestedId = params.get("pool");
  const selected = requestedId ? page.rows.find((pool) => pool.pool_id === requestedId) ?? null : page.rows[0] ?? null;
  const totals = summarisePools(filtered, openedAt);

  function update(values: Record<string, string | null>): void {
    const query = new URLSearchParams(params);
    // Paging or changing filters starts a new selection within the visible rows.
    if ("page" in values && !("pool" in values)) query.delete("pool");
    for (const [key, value] of Object.entries(values)) { if (value === null || value === "") query.delete(key); else query.set(key, value); }
    window.history.replaceState(null, "", `/universe${query.size ? `?${query}` : ""}`);
  }
  function toggle(pool: DiscoveryPool): void {
    const next = new Set(watchlist);
    if (favouritePool(pool, next)) { next.delete(pool.id); next.delete(pool.pool_id); next.delete(`solana_${pool.pool_id}`); }
    else next.add(pool.id);
    setWatchlistRaw(JSON.stringify([...next]));
  }
  function sort(field: string): void { update({ sort: field, direction: params.get("sort") === field && params.get("direction") !== "asc" ? "asc" : "desc", page: null }); }
  function reset(): void { setSearchDraft(""); update({ q: null, dex: null, status: null, liquidity: null, volume: null, quick: null, page: null, pool: null, sort: null }); }

  return <div className="universe-workspace min-w-0 space-y-4">
    {embedded ? <div className="pb-1">
      <h2 className="text-xl font-semibold text-ink">Solana pool universe</h2>
      <p className="mt-1 max-w-prose text-sm leading-5 text-muted">Compare cached Solana pool snapshots. Check historical candles separately before running. <Link className="inline-flex min-h-11 items-center text-accent hover:underline" href="/lab">Find pools with history</Link></p>
    </div> : <PageHeader title="Universe" subtitle="Compare cached Solana pool snapshots. Check historical candles separately before running." actions={<Link className="inline-flex min-h-11 items-center text-accent hover:underline" href="/lab">Find pools with history</Link>} />}
    <div className="flex flex-wrap gap-2" role="group" aria-label="Universe views">{[["pools", "DEX pools"], ["markets", "Markets"], ["watchlist", "Watchlist"], ["screeners", "Screeners"]].map(([id, label]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => update({ tab: id!, page: null })} className={`min-h-11 rounded-input border px-4 text-sm font-medium ${tab === id ? "border-accent-line bg-accent-soft text-accent" : "border-line bg-surface text-muted hover:bg-surface-2"}`}>{label}</button>)}</div>
    <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1fr)_348px]">
      <div className="min-w-0 space-y-4">
        {document?.available ? <div className="grid min-w-0 grid-cols-2 gap-2 lg:grid-cols-5" aria-label="Current result set summary">{[
          ["Pools in results", document?.available ? String(totals.count) : "Unavailable", "Imported subset"],
          ["Active at observation", document?.available ? String(totals.active) : "Unavailable", "Recent 24h trading"],
          ["Volume (24h)", totals.volume === null ? "Unavailable" : formatCompactUsd(totals.volume), `${totals.volumeCount}/${totals.count} observations`],
          ["Observed liquidity", totals.liquidity === null ? "Unavailable" : formatCompactUsd(totals.liquidity), `${totals.liquidityCount}/${totals.count} observations`],
          ["Median pool age", totals.medianAge === null ? "Unavailable" : `${Math.floor(totals.medianAge)} days`, "Known creation times"],
        ].map(([label, value, note]) => <div key={label} className="min-w-0 rounded-card border border-line bg-surface px-3 py-3"><p className="text-xs text-muted">{label}</p><p className="tnum mt-1 break-words text-lg font-semibold text-ink">{value}</p><p className="mt-1 text-xs leading-4 text-muted">{note}</p></div>)}</div> : null}
        <div className="min-w-0 rounded-card border border-line bg-surface">
          <div className="space-y-3 border-b border-line p-3">
            <div className="flex flex-wrap gap-2" role="group" aria-label="Quick pool filters">{FILTERS.map(([id, label]) => <button key={id} type="button" aria-pressed={quick === id} onClick={() => update({ quick: id, page: null, pool: null, sort: null, status: null })} className={`min-h-11 rounded-input px-3 text-xs font-medium ${quick === id ? "bg-accent text-accent-ink" : "border border-line text-muted hover:bg-surface-2"}`}>{label}</button>)}</div>
            {document?.available ? <form onSubmit={(event) => { event.preventDefault(); update({ q: searchDraft.trim(), page: null, pool: null }); }} className="flex flex-wrap items-end gap-2">
              <label className="min-w-0 flex-[2_1_220px] space-y-1 text-xs text-muted"><span>Search imported pools</span><input type="search" autoComplete="off" spellCheck={false} maxLength={100} value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} placeholder="Pair, DEX, token or pool address" className={`${CONTROL} w-full`} /></label>
              <Button type="submit" className="rounded-input px-3">Search</Button>
              <Filter label="DEX" value={params.get("dex") ?? "all"} onChange={(value) => update({ dex: value, page: null })} options={[["all", "All DEXs"], ...(document?.dexes ?? []).map((id) => [id, allPools.find((pool) => pool.dex_id === id)?.dex_name ?? id])]} />
              <details className="w-full"><summary className="text-sm text-muted">Advanced filters{["status", "volume", "liquidity"].some(key => params.has(key)) ? " · applied" : ""}</summary><div className="flex flex-wrap items-end gap-3">
              <Filter label="Status" value={params.get("status") ?? "all"} onChange={(value) => update({ status: value, quick: "all", page: null, pool: null })} options={[["all", "All statuses"], ["active", "Active"], ["inactive", "Inactive (24h)"], ["unknown", "Unknown"]]} />
              <Filter label="Liquidity" value={params.get("liquidity") ?? "0"} onChange={(value) => update({ liquidity: value, page: null })} options={[["0", "Any liquidity"], ["10000", "≥ $10K"], ["100000", "≥ $100K"], ["1000000", "≥ $1M"]]} />
              <Filter label="24h volume" value={params.get("volume") ?? "0"} onChange={(value) => update({ volume: value, page: null })} options={[["0", "Any volume"], ["1000", "≥ $1K"], ["100000", "≥ $100K"], ["1000000", "≥ $1M"]]} />
              <Button variant="quiet" onClick={reset}>Clear filters</Button></div></details>
            </form> : null}
          </div>
          {discovery.resource.kind === "loading" ? <div role="status" className="space-y-3 p-4"><p className="text-sm text-muted">Loading imported pool snapshots…</p>{Array.from({ length: 8 }, (_, i) => <div key={i} className="h-11 rounded-input bg-surface-2 animate-pulse motion-reduce:animate-none" />)}</div> : null}
          {discovery.resource.kind === "error" ? <div role="alert" className="space-y-3 p-6"><h2 className="text-lg font-medium">Pool data unavailable</h2><p className="text-sm text-muted">{discovery.resource.message}</p><Button onClick={discovery.retry}>Retry pool data</Button></div> : null}
          {document && !document.available ? <div role="status" className="space-y-3 p-6"><h2 className="text-lg font-medium">No imported {dataset === "new" ? "new-pool" : dataset} snapshot</h2><p className="max-w-prose text-sm leading-6 text-muted">No CoinGecko snapshot is available for this list. Try another list or search the Lab for pools with historical candles.</p><Button onClick={discovery.retry}>Check imported data</Button></div> : null}
          {document?.available ? <>
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs leading-5 text-muted"><p>{document.stale ? "Stale imported snapshot" : "Imported snapshot"}: {document.observed_at === null ? "Unavailable" : formatShortTimestamp(document.observed_at)} UTC</p><Button variant="quiet" className="px-2 text-xs" onClick={discovery.retry}>Recheck cache</Button></div>
            <p className="px-4 pb-3 text-xs leading-5 text-muted">{document.pages} imported page(s), {allPools.length} unique pools. Not all Solana pools. {document.skipped > 0 ? `${document.skipped} malformed row(s) omitted.` : ""} Filters and totals apply to these results only.</p>
            {tab === "markets" ? <DexOverview pools={filtered} /> : tab === "screeners" ? <div className="space-y-3 border-t border-line p-4"><h2 className="font-medium">Screen this imported dataset</h2><p className="text-sm leading-6 text-muted">The controls above combine DEX, observed activity, liquidity and volume. These are discovery filters, not token-safety scores or survivorship-complete research universes.</p><Button onClick={() => update({ liquidity: "100000", volume: "100000", tab: "pools", page: null })}>Show liquidity and volume ≥ $100K</Button></div> : page.rows.length === 0 ? <div role="status" className="space-y-3 border-t border-line p-6"><h2 className="font-medium">{tab === "watchlist" ? "No favourites in these results" : "No pools match these filters"}</h2><p className="text-sm text-muted">{tab === "watchlist" ? "Favourite a pool in DEX pools. Other discovery datasets may contain your saved pools." : "Try a broader search or remove a filter. A missing result is not evidence that a pool has died."}</p><Button onClick={reset}>Clear filters</Button></div> : <div className="relative min-w-0 max-w-full overflow-x-auto scroll-slim" tabIndex={0} aria-label="Scrollable Solana pool table"><table className="w-full min-w-[860px] border-collapse text-left text-xs"><caption className="px-4 pb-2 text-left text-xs leading-5 text-muted">{params.get("sort") || ["liquidity", "volume", "newest"].includes(quick) ? "Sorted within imported results" : dataset === "trending" ? "GeckoTerminal trending order" : dataset === "new" ? "Newest imported pools" : "Provider order: 24h transaction count"}. Select a pair to inspect its pool.</caption><thead className="border-y border-line text-muted"><tr><th scope="col" className="px-3 py-3 font-medium">#</th><th scope="col" className="px-2 font-medium">Pool / Market</th><th scope="col" className="px-2 font-medium">DEX</th>{[["price", "Price (USD)"], ["change", "24h change"], ["volume", "24h volume"], ["liquidity", "Liquidity"]].map(([id, text]) => <th scope="col" key={id} className="px-2 text-right font-medium" aria-sort={params.get("sort") === id ? params.get("direction") === "asc" ? "ascending" : "descending" : "none"}><button type="button" onClick={() => sort(id!)} className="min-h-11 whitespace-nowrap">{text} ↕</button></th>)}<th scope="col" className="px-2 font-medium">Status</th><th scope="col" className="px-2 text-right font-medium"><button type="button" onClick={() => sort("newest")} className="min-h-11">Age ↕</button></th><th scope="col" className="px-2 font-medium"><span className="sr-only">Favourite</span></th></tr></thead><tbody>{page.rows.map((pool, index) => <tr key={pool.id} className={`border-b border-line/70 ${pool.id === selected?.id ? "bg-accent-soft" : "hover:bg-surface-2"}`}><td className="tnum px-3 text-muted">{page.start + index}</td><th scope="row" className="max-w-48 px-2 font-normal"><button type="button" aria-pressed={pool.id === selected?.id} onClick={() => update({ pool: pool.pool_id })} className="flex min-h-11 w-full items-center gap-2 text-left text-ink"><PoolToken key={pool.base_token.address} token={pool.base_token} size={18} /><span className="truncate" title={`${poolLabel(pool)} · ${pool.address}`}>{poolLabel(pool)}</span></button></th><td className="max-w-32 truncate px-2 text-muted" title={pool.dex_name ?? pool.dex_id ?? "Unknown DEX"}>{pool.dex_name ?? pool.dex_id ?? "Unknown"}</td><td className="tnum whitespace-nowrap px-2 text-right">{pool.price_usd === null ? "Unavailable" : `$${formatPrice(pool.price_usd)}`}</td><td className={`tnum whitespace-nowrap px-2 text-right ${pool.change_h24_pct === null ? "text-muted" : pool.change_h24_pct < 0 ? "text-neg" : "text-pos"}`}>{pool.change_h24_pct === null ? "Unavailable" : `${pool.change_h24_pct > 0 ? "+" : ""}${pool.change_h24_pct.toFixed(2)}%`}</td><td className="tnum px-2 text-right">{pool.volume_h24_usd === null ? "Unavailable" : formatCompactUsd(pool.volume_h24_usd)}</td><td className="tnum px-2 text-right">{pool.liquidity_usd === null ? "Unavailable" : formatCompactUsd(pool.liquidity_usd)}</td><td className="px-2"><span className={pool.status === "active" ? "text-pos" : "text-muted"}>{pool.status === "active" ? "Active" : pool.status === "inactive" ? "Inactive" : "Unknown"}</span></td><td className="tnum px-2 text-right">{pool.created_at === null ? "Unknown" : `${Math.floor((openedAt - pool.created_at) / 86400)}d`}</td><td className="px-1"><button type="button" onClick={() => toggle(pool)} aria-label={`${favouritePool(pool, watchlist) ? "Unfavourite" : "Favourite"} ${poolLabel(pool)}`} aria-pressed={favouritePool(pool, watchlist)} className={`grid min-h-11 min-w-11 place-items-center rounded-input hover:bg-surface-2 ${favouritePool(pool, watchlist) ? "text-accent" : "text-muted"}`}><HugeiconsIcon icon={StarIcon} size={17} aria-hidden /></button></td></tr>)}</tbody></table></div>}
            <div className="flex flex-wrap items-center justify-between gap-3 p-3 text-xs text-muted"><p className="tnum" role="status">Showing {page.start}–{page.end} of {filtered.length} imported results</p><div className="flex items-center gap-2" aria-label="Pool pagination"><Button className="rounded-input px-3 text-xs" disabled={page.page <= 1} onClick={() => update({ page: String(page.page - 1) })}>Previous</Button><span className="tnum">{page.page} / {page.pages}</span><Button className="rounded-input px-3 text-xs" disabled={page.page >= page.pages} onClick={() => update({ page: String(page.page + 1) })}>Next</Button></div></div>
          </> : null}
        </div>
        <p className="text-xs leading-5 text-muted">Status describes the imported 24h observation, not permanent pool survival. Missing data stays unknown. Discovery lists are not frozen research universes.</p>
        <p className="text-xs leading-5 text-muted">Data provided by <a href="https://www.coingecko.com/en/api" className="inline-flex min-h-11 items-center text-accent underline">CoinGecko</a>, powered by GeckoTerminal. Simulation only. No live orders.</p>
      </div>
      {selected ? <PoolDetail key={selected.id} selected={selected} timeframe={timeframe} onTimeframe={(value) => update({ timeframe: value })} starred={favouritePool(selected, watchlist)} onStar={() => toggle(selected)} now={openedAt} /> : <aside className="min-w-0 rounded-card border border-line bg-surface p-5 2xl:self-start"><h2 className="font-medium">{requestedId ? "Selected pool unavailable" : "Select a pool"}</h2><p className="mt-2 text-sm leading-6 text-muted">{requestedId ? "This address is not on the current page. No replacement pool has been selected." : "Choose a pair from the table to inspect its exact pool, observed activity and historical candles."}</p>{requestedId ? <Button className="mt-3" onClick={() => update({ pool: null })}>Clear selection</Button> : null}</aside>}
    </div>
  </div>;
}

function Filter({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: (string | undefined)[][] }): ReactElement {
  return <label className="min-w-0 flex-1 basis-28 space-y-1 text-xs text-muted"><span>{label}</span><select className={`${CONTROL} w-full`} value={value} onChange={(event) => onChange(event.target.value)}>{options.map(([id, text]) => <option value={id} key={id}>{text}</option>)}</select></label>;
}

function DexOverview({ pools }: { pools: DiscoveryPool[] }): ReactElement {
  const dexes = [...new Set(pools.map((pool) => pool.dex_id))];
  return <div className="space-y-3 p-4"><h2 className="font-medium">DEXs in these results</h2>{dexes.map((id) => { const rows = pools.filter((pool) => pool.dex_id === id); return <div key={id ?? "unknown"} className="flex justify-between gap-4 border-b border-line py-3 text-sm"><span className="text-ink">{rows[0]?.dex_name ?? id ?? "Unknown DEX"}</span><span className="tnum text-muted">{rows.length} observed pools</span></div>; })}</div>;
}
