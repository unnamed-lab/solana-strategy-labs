"use client";

import Image from "next/image";
import Link from "next/link";
import { useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { StarIcon } from "@hugeicons/core-free-icons";

import { TokenIcon } from "@/components/ui/token-icon";
import { Button } from "@/components/ui/primitives";
import { NATIVE_POOL_INTERVALS, PoolDetailSchema, type DiscoveryPool, type NativePoolInterval } from "@/lib/contract/discovery";
import { formatCompactUsd, formatDate, formatPrice, formatShortTimestamp } from "@/lib/format";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { labPoolHref } from "@/lib/universe/model";

import { PoolChart } from "./pool-chart";

export function PoolToken({ token, size = 20 }: { token: DiscoveryPool["base_token"]; size?: number }): ReactElement {
  const [failed, setFailed] = useState(false);
  return token.image_url && !failed ? <Image unoptimized src={token.image_url} width={size} height={size} alt="" referrerPolicy="no-referrer" className="shrink-0 rounded-full object-cover" onError={() => setFailed(true)} />
    : <TokenIcon symbol={token.symbol} mint={token.address} size={size} />;
}

export function poolLabel(pool: DiscoveryPool): string {
  return pool.name ?? `${pool.base_token.symbol ?? "Unknown"}/${pool.quote_token.symbol ?? "Unknown"}`;
}

export function PoolDetail({ selected, timeframe, onTimeframe, starred, onStar, now }: {
  selected: DiscoveryPool; timeframe: NativePoolInterval | undefined; onTimeframe: (value: NativePoolInterval) => void;
  starred: boolean; onStar: () => void; now: number;
}): ReactElement {
  const detail = useResearchResource(`/api/universe/pools/${encodeURIComponent(selected.pool_id)}`, PoolDetailSchema);
  const [tab, setTab] = useState("overview");
  const [copyStatus, setCopyStatus] = useState<string | null>(null);
  const received = detail.resource.kind === "ready" ? detail.resource.data : null;
  const mismatch = received !== null && received.pool.pool_id !== selected.pool_id;
  const pool = received && !mismatch ? received.pool : selected;
  const stale = now - pool.observed_at > 60;
  const age = pool.created_at === null ? null : Math.floor((now - pool.created_at) / 86400);
  const label = poolLabel(pool);

  async function copy(): Promise<void> {
    try { await navigator.clipboard.writeText(pool.address); setCopyStatus("Address copied"); }
    catch { setCopyStatus("Copy unavailable. Select the full address in Pool info."); }
  }

  return <aside aria-label="Selected pool details" className="min-w-0 space-y-4">
    <section className="min-w-0 rounded-card border border-line bg-surface p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3"><PoolToken key={pool.base_token.address} token={pool.base_token} size={32} /><div className="min-w-0"><h2 className="break-words text-lg font-semibold text-ink">{label}</h2><p className="text-xs leading-5 text-muted">{pool.dex_name ?? pool.dex_id ?? "DEX unavailable"} · Solana</p></div></div>
        <button type="button" aria-label={starred ? `Unfavourite ${label}` : `Favourite ${label}`} aria-pressed={starred} onClick={onStar} className={`grid min-h-11 min-w-11 place-items-center rounded-input hover:bg-surface-2 ${starred ? "text-accent" : "text-muted"}`}><HugeiconsIcon icon={StarIcon} size={20} aria-hidden /></button>
      </div>
      <div className="mt-4 flex flex-wrap items-baseline gap-3"><p className="tnum text-3xl font-semibold tracking-tight text-ink">{pool.price_usd === null ? "Unavailable" : `$${formatPrice(pool.price_usd)}`}</p>{pool.change_h24_pct !== null ? <span className={`tnum text-sm font-medium ${pool.change_h24_pct >= 0 ? "text-pos" : "text-neg"}`}>{pool.change_h24_pct > 0 ? "+" : ""}{pool.change_h24_pct.toFixed(2)}% (24h)</span> : null}</div>
      <p className="mt-2 text-xs leading-5 text-muted">{stale ? "Stale snapshot" : "Snapshot"} · {formatShortTimestamp(pool.observed_at)} UTC</p>
      {detail.resource.kind === "loading" ? <p role="status" className="mt-2 text-xs text-muted">Checking selected pool metadata…</p> : null}
      {detail.resource.kind === "error" || mismatch ? <div role="alert" className="mt-3 space-y-2"><p className="text-xs text-warn">{mismatch ? "The returned pool identity did not match. Chart and Lab navigation are blocked." : "Detail lookup failed. The displayed discovery snapshot is retained with its original timestamp."}</p><Button onClick={detail.retry}>Retry pool detail</Button></div> : null}
      <div className="my-3 flex flex-wrap gap-1" role="group" aria-label="Historical chart interval">{NATIVE_POOL_INTERVALS.map((interval) => <button key={interval} type="button" aria-pressed={timeframe === interval} onClick={() => onTimeframe(interval)} className={`min-h-11 min-w-10 rounded-input px-2 text-xs ${timeframe === interval ? "bg-accent text-accent-ink" : "text-muted hover:bg-surface-2"}`}>{interval === "1d" ? "1D" : interval}</button>)}</div>
      {!timeframe ? <p role="status" className="text-sm text-warn">Unsupported interval. Choose a listed interval to see the chart.</p>
        : !mismatch ? <PoolChart poolId={pool.pool_id} label={label} timeframe={timeframe} /> : null}
    </section>
    <section className="min-w-0 rounded-card border border-line bg-surface p-3">
      <div role="group" aria-label="Pool detail sections" className="grid grid-cols-4 gap-1 border-b border-line pb-2">{[["overview", "Overview"], ["quality", "Quality"], ["info", "Pool info"], ["activity", "Activity"]].map(([id, text]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id!)} className={`min-h-11 rounded-input px-1 text-xs ${tab === id ? "bg-accent-soft text-accent" : "text-muted hover:bg-surface-2"}`}>{text}</button>)}</div>
      <div className="p-1 pt-4 text-sm">
        {tab === "overview" ? <dl className="grid grid-cols-2 gap-x-4 gap-y-4">{[["24h volume", pool.volume_h24_usd === null ? "Unavailable" : formatCompactUsd(pool.volume_h24_usd)], ["Observed liquidity", pool.liquidity_usd === null ? "Unavailable" : formatCompactUsd(pool.liquidity_usd)], ["Pool age", age === null ? "Unknown" : `${age} days`], ["Status at observation", pool.status === "active" ? "Active" : pool.status === "inactive" ? "Inactive (24h)" : "Unknown"]].map(([term, value]) => <div key={term} className="min-w-0"><dt className="text-xs leading-5 text-muted">{term}</dt><dd className="tnum mt-1 break-words font-semibold text-ink">{value}</dd></div>)}</dl> : null}
        {tab === "quality" ? <div className="space-y-3 text-xs leading-5 text-muted"><p>Market metadata is not a token safety score. Missing values remain unavailable.</p>{pool.issues.length ? <ul className="list-inside list-disc">{pool.issues.map((issue) => <li key={issue}>{issue}</li>)}</ul> : <p>No missing price, volume or liquidity fields in this snapshot.</p>}<p>Imported native history: {received?.history.map((row) => `${row.tf}: ${row.n} candles`).join(" · ") || "Unavailable"}.</p><p>Chart gaps are not forward-filled. Exact history, provenance and warm-up are validated separately in Lab.</p></div> : null}
        {tab === "info" ? <dl className="space-y-3 break-all text-xs leading-5 text-muted"><div><dt>Pool address</dt><dd className="font-mono text-ink select-all">{pool.address}</dd></div><div><dt>Base token · {pool.base_token.symbol ?? "Unknown"}</dt><dd>{pool.base_token.address ?? "Unavailable"}</dd></div><div><dt>Quote token · {pool.quote_token.symbol ?? "Unknown"}</dt><dd>{pool.quote_token.address ?? "Unavailable"}</dd></div><div><dt>Created</dt><dd>{pool.created_at === null ? "Unknown" : formatDate(pool.created_at)}</dd></div><div><dt>Data source</dt><dd>CoinGecko onchain API, GeckoTerminal pool data</dd></div></dl> : null}
        {tab === "activity" ? <div className="space-y-3 text-xs leading-5 text-muted"><p>Active: positive observed 24h volume or swaps. Inactive: explicitly zero volume and buys/sells for a pool at least 24 hours old. Otherwise unknown.</p><p>Observed buys: {pool.buys_h24 ?? "Unavailable"} · sells: {pool.sells_h24 ?? "Unavailable"} (24h).</p><p>These are snapshot observations, not a live feed or proof that a pool has permanently died. Missing candles and failed requests do not determine status.</p></div> : null}
        <div className="mt-4 flex flex-wrap gap-2"><Button onClick={() => void copy()} className="rounded-input px-3 text-xs">Copy pool address</Button><a href={`https://www.geckoterminal.com/solana/pools/${pool.address}`} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center px-2 text-xs text-accent underline">GeckoTerminal ↗</a></div>
        {copyStatus ? <p role="status" className="mt-2 text-xs text-muted">{copyStatus}</p> : null}
        {received && !mismatch && timeframe ? <Link href={labPoolHref(pool, timeframe)} className="mt-4 flex min-h-11 items-center justify-center rounded-input bg-accent px-4 font-semibold text-accent-ink hover:brightness-110">Use in Lab</Link> : <p className="mt-4 text-xs leading-5 text-muted">{timeframe ? "Resolve pool identity above before using it in Lab." : "Choose an interval before opening the Lab."}</p>}
      </div>
    </section>
  </aside>;
}
