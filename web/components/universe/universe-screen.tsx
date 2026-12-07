"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Activity01Icon,
  ArrowDownRight01Icon,
  ArrowUpRight01Icon,
  ChartCandlestickIcon,
  Coins01Icon,
  Copy01Icon,
  Database01Icon,
  FireIcon,
  InformationCircleIcon,
  Layers01Icon,
  Link01Icon,
  PlayIcon,
  Search01Icon,
  SparklesIcon,
  StarIcon,
  Target01Icon,
  TrendingUpIcon,
} from "@hugeicons/core-free-icons";

import { PriceChart } from "@/components/lab/price-chart";
import { PageHeader } from "@/components/shell/page-header";
import {
  Card,
  CardHeader,
  Dot,
  EmptyState,
  GhostButton,
  Pill,
  PrimaryButton,
  SearchField,
  Select,
  StatCard,
  Tabs,
  Toast,
} from "@/components/ui/kit";
import type { PoolRow, PoolStatus } from "@/lib/contract";
import { formatCompactUsd, formatDate, formatPercent, formatPrice, formatUsd } from "@/lib/format";
import type { PoolSeriesView, UniverseBundle } from "@/lib/view/load";
import { PAGE_SIZE_KEY, WATCHLIST_KEY, parseStringList, usePreference } from "@/lib/prefs";
import { TokenIcon, TokenPair } from "@/components/ui/token-icon";

type Tab = "pools" | "markets" | "watchlist" | "screeners";
type Sort = "all" | "liquidity" | "volume" | "newest" | "dead";
type RailTab = "overview" | "quality" | "info" | "activity";

const DEFAULT_PAGE_SIZE = 10;

function statusTone(status: PoolStatus | undefined): "pos" | "neg" | "warn" {
  if (status === "alive") return "pos";
  if (status === "dead") return "neg";
  return "warn";
}

function statusLabel(status: PoolStatus | undefined): string {
  if (status === "alive") return "Alive";
  if (status === "dead") return "Dead";
  return "Unknown";
}

function dexLabel(dex: string | null): string {
  if (dex === null) return "Unknown DEX";
  return dex.charAt(0).toUpperCase() + dex.slice(1);
}

function ageDays(from: number | null, reference: number): number | null {
  if (from === null) return null;
  return Math.max(0, Math.floor((reference - from) / 86_400));
}

function median(values: readonly number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const value = sorted[middle];
  if (value === undefined) return null;
  return sorted.length % 2 === 0 ? (value + (sorted[middle - 1] ?? value)) / 2 : value;
}

function precisionFor(price: number): number {
  if (price >= 100) return 2;
  if (price >= 1) return 3;
  if (price >= 0.01) return 5;
  return 8;
}

function bucketSecondsFor(timeframe: string): number {
  const match = /^(\d+)([mhd])$/.exec(timeframe);
  if (match === null) return 900;
  const amount = Number(match[1] ?? "15");
  const unit = match[2] ?? "m";
  if (unit === "h") return amount * 3600;
  if (unit === "d") return amount * 86_400;
  return amount * 60;
}

/* ------------------------------------------------------------------ the rail */

function RailMetric({ label, value, tone = "ink" }: { label: string; value: string; tone?: "ink" | "pos" | "neg" }) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-ink";
  return (
    <div className="rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
      <p className="truncate text-[10.5px] leading-4 text-faint">{label}</p>
      <p className={`tnum mt-0.5 truncate text-[15px] font-semibold leading-5 ${colour}`}>{value}</p>
    </div>
  );
}

function PoolRail({
  pool,
  series,
  reference,
  starred,
  onStar,
  onToast,
}: {
  pool: PoolRow | null;
  series: PoolSeriesView | null;
  reference: number;
  starred: boolean;
  onStar: () => void;
  onToast: (message: string) => void;
}) {
  const [tab, setTab] = useState<RailTab>("overview");

  if (pool === null) {
    return (
      <Card className="h-full">
        <CardHeader title="Pool detail" />
        <div className="mt-3">
          <EmptyState
            title="No pool selected"
            body="Pick a row in the table to read its liquidity, activity and stored candles here."
          />
        </div>
      </Card>
    );
  }

  const age = ageDays(pool.created_at, reference);
  const precision = series === null ? 2 : precisionFor(series.lastClose);
  const change = series?.change24h ?? null;

  return (
    <Card padded={false} className="overflow-hidden">
      <div className="px-4 pt-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2.5">
            <span
              aria-hidden
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-surface-3"
            >
              <TokenPair
                base={pool.base_symbol}
                quote={pool.quote_symbol}
                baseMint={pool.base_token}
                quoteMint={pool.quote_token}
                size={14}
              />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[16px] font-semibold leading-5 tracking-[-0.01em] text-ink">
                {pool.name ?? pool.address.slice(0, 8)}
              </p>
              <p className="truncate text-[11px] text-faint">
                {dexLabel(pool.dex)}
                {pool.quality === null || pool.quality === undefined ? "" : ` · ${pool.quality.rows} bars`}
                {age === null ? "" : ` · ${age} days old`}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onStar}
            aria-label={starred ? "Remove from watchlist" : "Add to watchlist"}
            aria-pressed={starred}
            className={`grid h-7 w-7 shrink-0 place-items-center rounded-md ${starred ? "text-accent" : "text-faint hover:text-ink"}`}
          >
            <HugeiconsIcon icon={StarIcon} size={15} />
          </button>
        </div>

        {series === null ? (
          <div className="mt-3 rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
            <p className="text-[11.5px] leading-5 text-muted">
              No stored candle series for this pool, so there is no price to show. Seed it from the CLI to
              get a chart here.
            </p>
          </div>
        ) : (
          <>
            <div className="mt-3 flex flex-wrap items-end gap-2">
              <p className="tnum text-[28px] font-semibold leading-8 tracking-[-0.02em] text-ink">
                {formatPrice(series.lastClose)}
              </p>
              {change === null ? null : (
                <Pill tone={change >= 0 ? "pos" : "neg"}>
                  <HugeiconsIcon icon={change >= 0 ? ArrowUpRight01Icon : ArrowDownRight01Icon} size={11} />
                  {formatPercent(change)} (24h)
                </Pill>
              )}
            </div>

            <div className="mt-3 flex items-center gap-1">
              <span className="rounded-full border border-accent-line bg-accent-soft px-2 py-0.5 text-[10.5px] font-medium text-accent">
                {series.timeframe}
              </span>
              {["1m", "5m", "1h", "4h", "1D"].map((timeframe) => (
                <span
                  key={timeframe}
                  title={`Only ${series.timeframe} candles are stored for this pool`}
                  className="rounded-full px-2 py-0.5 text-[10.5px] text-faint/60"
                >
                  {timeframe}
                </span>
              ))}
            </div>

            <div className="mt-2 -mx-1">
              <PriceChart
                candles={series.candles}
                bucketSeconds={bucketSecondsFor(series.timeframe)}
                frameKey={`${pool.pool_id}:${series.timeframe}`}
                trades={[]}
                liquidations={[]}
                showEvents={false}
                precision={precision}
                label={`${pool.base_symbol ?? "?"}/${pool.quote_symbol ?? "?"}`}
                timeframeLabel={series.timeframe}
                density="compact"
                groups={[]}
                loadingOlder={false}
                hasMore={false}
                olderError={null}
                onLoadOlder={() => {}}
                initialBars={80}
                compact
                heightClass="h-[180px]"
              />
            </div>
          </>
        )}
      </div>

      <div className="mt-2 px-3">
        <Tabs
          size="sm"
          nowrap
          items={[
            { id: "overview", label: "Overview" },
            { id: "quality", label: "Quality" },
            { id: "info", label: "Pool info" },
            { id: "activity", label: "Activity" },
          ]}
          value={tab}
          onChange={(value) => setTab(value as RailTab)}
        />
      </div>

      <div className="space-y-2 p-4 pt-3">
        {tab === "overview" ? (
          <>
            <div className="grid grid-cols-2 gap-2">
              <RailMetric label="24h volume" value={pool.volume_h24_usd_seen === null ? "n/a" : formatCompactUsd(pool.volume_h24_usd_seen)} />
              <RailMetric label="Liquidity" value={pool.reserve_usd_seen === null ? "n/a" : formatCompactUsd(pool.reserve_usd_seen)} />
              <RailMetric label="Pool age" value={age === null ? "unknown" : `${age} days`} />
              <RailMetric label="DEX" value={dexLabel(pool.dex)} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <RailMetric label="Status" value={statusLabel(pool.status)} tone={pool.status === "dead" ? "neg" : "ink"} />
              <RailMetric
                label="Last bar"
                value={pool.last_bar_ts === null || pool.last_bar_ts === undefined ? "none" : formatDate(pool.last_bar_ts)}
              />
            </div>
            <Link href="/lab" className="block pt-1">
              <PrimaryButton className="h-10 w-full">
                <HugeiconsIcon icon={PlayIcon} size={15} />
                Analyze in Lab
              </PrimaryButton>
            </Link>
          </>
        ) : null}

        {tab === "quality" ? (
          pool.quality === null || pool.quality === undefined ? (
            <EmptyState title="No quality record" body="This pool has no stored candle series, so there is nothing to validate." />
          ) : (
            <dl className="divide-y divide-line/70">
              {[
                { label: "Bars stored", value: String(pool.quality.rows) },
                { label: "First bar", value: pool.quality.first_ts === null ? "none" : formatDate(pool.quality.first_ts) },
                { label: "Last bar", value: pool.quality.last_ts === null ? "none" : formatDate(pool.quality.last_ts) },
                { label: "Gaps", value: String(pool.quality.gaps) },
                { label: "Missing bars", value: String(pool.quality.missing_bars) },
                { label: "Flagged bars", value: String(pool.quality.flagged_bars) },
                { label: "Zero volume bars", value: String(pool.quality.zero_volume_bars) },
              ].map((row) => (
                <div key={row.label} className="flex items-center justify-between gap-3 py-1.5">
                  <dt className="text-[11px] text-faint">{row.label}</dt>
                  <dd className="tnum text-[11px] text-ink">{row.value}</dd>
                </div>
              ))}
            </dl>
          )
        ) : null}

        {tab === "info" ? (
          <div className="space-y-2">
            <dl className="divide-y divide-line/70">
              <div className="flex items-start justify-between gap-3 py-1.5">
                <dt className="text-[11px] text-faint">Pool address</dt>
                <dd className="tnum max-w-[62%] break-all text-right text-[10.5px] text-ink">{pool.address}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-1.5">
                <dt className="text-[11px] text-faint">Base</dt>
                <dd className="flex items-center gap-1.5 text-[11px] text-ink">
                  <TokenIcon symbol={pool.base_symbol} mint={pool.base_token} size={13} />
                  {pool.base_symbol ?? "unknown"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-1.5">
                <dt className="text-[11px] text-faint">Quote</dt>
                <dd className="flex items-center gap-1.5 text-[11px] text-ink">
                  <TokenIcon symbol={pool.quote_symbol} mint={pool.quote_token} size={13} />
                  {pool.quote_symbol ?? "unknown"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-1.5">
                <dt className="text-[11px] text-faint">Created</dt>
                <dd className="tnum text-[11px] text-ink">
                  {pool.created_at === null ? "unknown" : formatDate(pool.created_at)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-1.5">
                <dt className="text-[11px] text-faint">Died</dt>
                <dd className="tnum text-[11px] text-ink">
                  {pool.died_at === null || pool.died_at === undefined ? "not recorded" : formatDate(pool.died_at)}
                </dd>
              </div>
            </dl>
            <GhostButton
              className="w-full"
              onClick={() => {
                void navigator.clipboard.writeText(pool.address);
                onToast("Pool address copied");
              }}
            >
              <HugeiconsIcon icon={Copy01Icon} size={13} />
              Copy address
            </GhostButton>
          </div>
        ) : null}

        {tab === "activity" ? (
          <div className="space-y-2 text-[11.5px] leading-5 text-muted">
            <p>
              Status is stored with the universe snapshot, not inferred from a price feed.{" "}
              {pool.status === "dead"
                ? "This pool stopped producing bars before the snapshot was frozen."
                : pool.status === "alive"
                  ? "This pool produced a bar inside the activity window when the snapshot was frozen."
                  : "No bar was stored for this pool, so its status cannot be stated."}
            </p>
            <p>
              Volume and liquidity are the highest values seen while the pool was tracked, which is why a dead
              pool can still show a figure.
            </p>
            <p className="flex items-center gap-1.5 text-faint">
              <HugeiconsIcon icon={InformationCircleIcon} size={12} />
              A gap in a series means no trades, never a carried-forward price.
            </p>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

/* ------------------------------------------------------------------- screen */

export function UniverseScreen({ universe, mode, series }: UniverseBundle) {
  const [tab, setTab] = useState<Tab>("pools");
  const [sort, setSort] = useState<Sort>("all");
  const [query, setQuery] = useState("");
  const [dex, setDex] = useState("all");
  const [status, setStatus] = useState("all");
  const [minLiquidity, setMinLiquidity] = useState("0");
  const [page, setPage] = useState(1);
  const [pageSizePref] = usePreference(PAGE_SIZE_KEY, String(DEFAULT_PAGE_SIZE));
  const pageSize = Math.max(4, Number(pageSizePref) || DEFAULT_PAGE_SIZE);
  const [selectedId, setSelectedId] = useState<string | null>(universe.pools[0]?.pool_id ?? null);
  const [watchlistRaw, setWatchlistRaw] = usePreference(WATCHLIST_KEY, "[]");
  const watchlist = useMemo(() => new Set(parseStringList(watchlistRaw)), [watchlistRaw]);
  const [toast, setToast] = useState<string | null>(null);

  function toggleStar(poolId: string) {
    const next = new Set(watchlist);
    if (next.has(poolId)) next.delete(poolId);
    else next.add(poolId);
    setWatchlistRaw(JSON.stringify([...next]));
  }

  const reference = universe.created_at;
  const pools = universe.pools;
  const dexes = useMemo(
    () => [...new Set(pools.map((pool) => pool.dex).filter((value): value is string => value !== null))].sort(),
    [pools],
  );

  const totals = useMemo(() => {
    const volume = pools.reduce((total, pool) => total + (pool.volume_h24_usd_seen ?? 0), 0);
    const liquidity = pools.reduce((total, pool) => total + (pool.reserve_usd_seen ?? 0), 0);
    const ages = pools
      .map((pool) => ageDays(pool.created_at, reference))
      .filter((value): value is number => value !== null);
    return {
      volume,
      liquidity,
      medianAge: median(ages),
      alive: pools.filter((pool) => pool.status === "alive").length,
      dead: pools.filter((pool) => pool.status === "dead").length,
      unknown: pools.filter((pool) => pool.status === "unknown" || pool.status === undefined).length,
      withSeries: pools.filter((pool) => series[pool.pool_id] !== undefined).length,
    };
  }, [pools, reference, series]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const floor = Number(minLiquidity);

    const rows = pools.filter((pool) => {
      if (tab === "watchlist" && !watchlist.has(pool.pool_id)) return false;
      if (dex !== "all" && pool.dex !== dex) return false;
      if (status !== "all" && (pool.status ?? "unknown") !== status) return false;
      if (floor > 0 && (pool.reserve_usd_seen ?? 0) < floor) return false;
      if (needle.length === 0) return true;
      return (
        (pool.name ?? "").toLowerCase().includes(needle) ||
        (pool.dex ?? "").toLowerCase().includes(needle) ||
        pool.address.toLowerCase().includes(needle)
      );
    });

    if (sort === "liquidity") return [...rows].sort((a, b) => (b.reserve_usd_seen ?? 0) - (a.reserve_usd_seen ?? 0));
    if (sort === "volume") return [...rows].sort((a, b) => (b.volume_h24_usd_seen ?? 0) - (a.volume_h24_usd_seen ?? 0));
    if (sort === "newest") return [...rows].sort((a, b) => (b.created_at ?? 0) - (a.created_at ?? 0));
    if (sort === "dead") return [...rows].sort((a, b) => Number(b.status === "dead") - Number(a.status === "dead"));
    return rows;
  }, [pools, tab, watchlist, dex, status, minLiquidity, query, sort]);

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, pages);
  const pageRows = filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  const selected = pools.find((pool) => pool.pool_id === selectedId) ?? null;

  const byDex = useMemo(() => {
    const map = new Map<string, { pools: number; alive: number; dead: number; volume: number; liquidity: number }>();
    for (const pool of pools) {
      const key = pool.dex ?? "unknown";
      const row = map.get(key) ?? { pools: 0, alive: 0, dead: 0, volume: 0, liquidity: 0 };
      row.pools += 1;
      if (pool.status === "alive") row.alive += 1;
      if (pool.status === "dead") row.dead += 1;
      row.volume += pool.volume_h24_usd_seen ?? 0;
      row.liquidity += pool.reserve_usd_seen ?? 0;
      map.set(key, row);
    }
    return [...map.entries()].sort((a, b) => b[1].pools - a[1].pools);
  }, [pools]);

  return (
    <div className="space-y-4">
      <PageHeader title="Universe" subtitle="Discover and analyze Solana DEX pools for trading strategies" />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Tabs
          items={[
            { id: "pools", label: "DEX pools", badge: pools.length },
            { id: "markets", label: "Markets" },
            { id: "watchlist", label: "Watchlist", badge: watchlist.size > 0 ? watchlist.size : undefined },
            { id: "screeners", label: "Screeners" },
          ]}
          value={tab}
          onChange={(value) => setTab(value as Tab)}
        />
        <div className="flex items-center gap-2">
          <Pill tone="neutral">24h window</Pill>
          <Pill tone="neutral">
            <HugeiconsIcon icon={Database01Icon} size={11} />
            {totals.withSeries} with candles
          </Pill>
        </div>
      </div>

      <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard icon={Coins01Icon} label="Total pools" value={String(pools.length)} />
        <StatCard icon={Activity01Icon} label="Alive" value={String(totals.alive)} tone="pos" />
        <StatCard
          icon={TrendingUpIcon}
          label="Volume (24h, seen)"
          value={formatCompactUsd(totals.volume)}
        />
        <StatCard icon={Layers01Icon} label="Liquidity (seen)" value={formatCompactUsd(totals.liquidity)} />
        <StatCard
          icon={Target01Icon}
          label="Median pool age"
          value={totals.medianAge === null ? "n/a" : `${Math.round(totals.medianAge)} days`}
        />
      </div>

      {tab === "screeners" ? (
        <Card>
          <EmptyState
            title="Screeners are not in this build"
            body="A screener needs a server-side query over every pool in the universe. This build ships one frozen universe, so the filters above are the whole query surface."
            action={
              <GhostButton
                onClick={() => {
                  setTab("pools");
                  setSort("volume");
                }}
              >
                Sort the pool list by volume
              </GhostButton>
            }
          />
        </Card>
      ) : null}

      {tab === "markets" ? (
        <Card padded={false}>
          <div className="border-b border-line px-4 py-3">
            <h2 className="text-[14px] font-medium text-ink">By venue</h2>
            <p className="mt-0.5 text-[11.5px] text-muted">
              Counts and sums over the frozen universe. A dead pool is counted, because excluding it would
              flatter the venue.
            </p>
          </div>
          <table className="w-full border-collapse text-[12px]">
            <thead>
              <tr className="border-b border-line text-left text-[11px] text-faint">
                <th className="px-4 py-2 font-medium">DEX</th>
                <th className="px-3 py-2 text-right font-medium">Pools</th>
                <th className="px-3 py-2 text-right font-medium">Alive</th>
                <th className="px-3 py-2 text-right font-medium">Dead</th>
                <th className="px-3 py-2 text-right font-medium">Volume (24h, seen)</th>
                <th className="px-4 py-2 text-right font-medium">Liquidity (seen)</th>
              </tr>
            </thead>
            <tbody>
              {byDex.map(([name, row]) => (
                <tr key={name} className="border-b border-line/60 last:border-0">
                  <td className="px-4 py-2.5 text-ink">{dexLabel(name)}</td>
                  <td className="tnum px-3 py-2.5 text-right text-muted">{row.pools}</td>
                  <td className="tnum px-3 py-2.5 text-right text-pos">{row.alive}</td>
                  <td className="tnum px-3 py-2.5 text-right text-neg">{row.dead}</td>
                  <td className="tnum px-3 py-2.5 text-right text-muted">{formatCompactUsd(row.volume)}</td>
                  <td className="tnum px-4 py-2.5 text-right text-muted">{formatCompactUsd(row.liquidity)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : null}

      {tab === "pools" || tab === "watchlist" ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                { id: "all", label: "All pools", icon: Coins01Icon },
                { id: "liquidity", label: "Most liquid", icon: Layers01Icon },
                { id: "volume", label: "Highest volume", icon: TrendingUpIcon },
                { id: "newest", label: "Newest", icon: SparklesIcon },
                { id: "dead", label: "Dead pools", icon: FireIcon },
              ] as const
            ).map((chip) => (
              <button
                key={chip.id}
                type="button"
                onClick={() => { setSort(chip.id); setPage(1); }}
                aria-pressed={sort === chip.id}
                className={[
                  "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11.5px] transition-colors",
                  sort === chip.id
                    ? "border-accent-line bg-accent-soft text-accent"
                    : "border-line bg-surface text-muted hover:border-line-strong hover:text-ink",
                ].join(" ")}
              >
                <HugeiconsIcon icon={chip.icon} size={12} />
                {chip.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <SearchField
              value={query}
              onChange={(value) => { setQuery(value); setPage(1); }}
              placeholder="Search by pool, DEX or address"
              label="Search pools"
              className="w-full sm:w-[300px]"
            />
            <Select
              label="DEX"
              value={dex}
              onChange={(value) => { setDex(value); setPage(1); }}
              options={[
                { value: "all", label: "DEX: All" },
                ...dexes.map((value) => ({ value, label: dexLabel(value) })),
              ]}
              className="w-[132px]"
            />
            <Select
              label="Status"
              value={status}
              onChange={(value) => { setStatus(value); setPage(1); }}
              options={[
                { value: "all", label: "Status: All" },
                { value: "alive", label: "Alive" },
                { value: "dead", label: "Dead" },
                { value: "unknown", label: "Unknown" },
              ]}
              className="w-[140px]"
            />
            <Select
              label="Liquidity"
              value={minLiquidity}
              onChange={(value) => { setMinLiquidity(value); setPage(1); }}
              options={[
                { value: "0", label: "Liquidity: All" },
                { value: "100000", label: "≥ $100K" },
                { value: "250000", label: "≥ $250K" },
                { value: "1000000", label: "≥ $1M" },
              ]}
              className="w-[148px]"
            />
            <span className="ml-auto text-[11px] text-faint">
              {filtered.length} of {pools.length} pools
            </span>
          </div>

          <div className="grid gap-4 2xl:grid-cols-[minmax(0,1fr)_348px]">
            <div className="min-w-0 space-y-3">
              <Card padded={false}>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[880px] border-collapse text-[12px]">
                    <thead>
                      <tr className="border-b border-line text-left text-[11px] text-faint">
                        <th className="w-8 px-3 py-2 font-medium">#</th>
                        <th className="px-2 py-2 font-medium">Pool / Market</th>
                        <th className="px-2 py-2 font-medium">DEX</th>
                        <th className="px-2 py-2 text-right font-medium">Price</th>
                        <th className="px-2 py-2 text-right font-medium">24h</th>
                        <th className="px-2 py-2 text-right font-medium">Volume (24h)</th>
                        <th className="px-2 py-2 text-right font-medium">Liquidity</th>
                        <th className="px-2 py-2 font-medium">Status</th>
                        <th className="px-2 py-2 text-right font-medium">Age</th>
                        <th className="sticky right-0 w-10 bg-inherit px-2 py-2 shadow-[inset_1px_0_0_var(--border)]" />
                      </tr>
                    </thead>
                    <tbody>
                      {pageRows.map((pool, index) => {
                        const poolSeries = series[pool.pool_id] ?? null;
                        const isSelected = pool.pool_id === selectedId;
                        const poolAge = ageDays(pool.created_at, reference);
                        const isStarred = watchlist.has(pool.pool_id);
                        return (
                          <tr
                            key={pool.pool_id}
                            onClick={() => setSelectedId(pool.pool_id)}
                            className={[
                              "cursor-pointer border-b border-line/60 transition-colors last:border-0",
                              isSelected ? "bg-accent-soft" : "hover:bg-surface-2",
                            ].join(" ")}
                          >
                            <td className="tnum px-3 py-2 text-faint">{(currentPage - 1) * pageSize + index + 1}</td>
                            <td className="px-2 py-2">
                              <span className="flex items-center gap-2">
                                <TokenPair
                                  base={pool.base_symbol}
                                  quote={pool.quote_symbol}
                                  baseMint={pool.base_token}
                                  quoteMint={pool.quote_token}
                                  size={13}
                                />
                                <span className="truncate text-ink">{pool.name ?? pool.address.slice(0, 10)}</span>
                              </span>
                            </td>
                            <td className="px-2 py-2 text-muted">{dexLabel(pool.dex)}</td>
                            <td className="tnum px-2 py-2 text-right text-ink">
                              {poolSeries === null ? (
                                <span className="text-[10.5px] text-faint">no series</span>
                              ) : (
                                formatPrice(poolSeries.lastClose)
                              )}
                            </td>
                            <td
                              className={`tnum px-2 py-2 text-right ${
                                poolSeries?.change24h === null || poolSeries === null
                                  ? "text-faint"
                                  : poolSeries.change24h >= 0
                                    ? "text-pos"
                                    : "text-neg"
                              }`}
                            >
                              {poolSeries?.change24h === null || poolSeries === null
                                ? "—"
                                : formatPercent(poolSeries.change24h)}
                            </td>
                            <td className="tnum px-2 py-2 text-right text-muted">
                              {pool.volume_h24_usd_seen === null ? "n/a" : formatCompactUsd(pool.volume_h24_usd_seen)}
                            </td>
                            <td className="tnum px-2 py-2 text-right text-muted">
                              {pool.reserve_usd_seen === null ? "n/a" : formatCompactUsd(pool.reserve_usd_seen)}
                            </td>
                            <td className="px-2 py-2">
                              <Pill tone={statusTone(pool.status)}>
                                <Dot tone={statusTone(pool.status)} />
                                {statusLabel(pool.status)}
                              </Pill>
                            </td>
                            <td className="tnum px-2 py-2 text-right text-faint">
                              {poolAge === null ? "—" : `${poolAge}d`}
                            </td>
                            <td
                              className="sticky right-0 bg-inherit px-2 py-2 shadow-[inset_1px_0_0_var(--border)]"
                              onClick={(event) => event.stopPropagation()}
                            >
                              <button
                                type="button"
                                onClick={() => toggleStar(pool.pool_id)}
                                aria-label={isStarred ? `Remove ${pool.name ?? "pool"} from watchlist` : `Add ${pool.name ?? "pool"} to watchlist`}
                                aria-pressed={isStarred}
                                className={`grid h-6 w-6 place-items-center rounded-md ${isStarred ? "text-accent" : "text-faint hover:text-ink"}`}
                              >
                                <HugeiconsIcon icon={StarIcon} size={13} />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {pageRows.length === 0 ? (
                  <div className="p-4">
                    <EmptyState
                      title={tab === "watchlist" ? "Your watchlist is empty" : "No pools match these filters"}
                      body={
                        tab === "watchlist"
                          ? "Star a pool in the table and it will appear here, stored in this browser."
                          : "Lower the liquidity floor or clear the DEX and status filters."
                      }
                      action={
                        tab === "watchlist" ? (
                          <GhostButton onClick={() => setTab("pools")}>Browse pools</GhostButton>
                        ) : (
                          <GhostButton
                            onClick={() => {
                              setDex("all");
                              setStatus("all");
                              setMinLiquidity("0");
                              setQuery("");
                              setPage(1);
                            }}
                          >
                            Clear filters
                          </GhostButton>
                        )
                      }
                    />
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-2.5">
                  <p className="text-[11px] text-faint">
                    Showing {filtered.length === 0 ? 0 : (currentPage - 1) * pageSize + 1}–
                    {Math.min(currentPage * pageSize, filtered.length)} of {filtered.length} pools
                  </p>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      aria-label="Previous page"
                      disabled={currentPage === 1}
                      onClick={() => setPage((value) => Math.max(1, value - 1))}
                      className="grid h-7 w-7 place-items-center rounded-md border border-line text-muted hover:border-line-strong hover:text-ink disabled:opacity-40"
                    >
                      ‹
                    </button>
                    {Array.from({ length: pages }, (_, index) => index + 1).map((number) => (
                      <button
                        key={number}
                        type="button"
                        onClick={() => setPage(number)}
                        aria-current={number === currentPage ? "page" : undefined}
                        className={[
                          "tnum grid h-7 w-7 place-items-center rounded-md text-[11.5px]",
                          number === currentPage
                            ? "bg-accent font-semibold text-accent-ink"
                            : "border border-line text-muted hover:border-line-strong hover:text-ink",
                        ].join(" ")}
                      >
                        {number}
                      </button>
                    ))}
                    <button
                      type="button"
                      aria-label="Next page"
                      disabled={currentPage === pages}
                      onClick={() => setPage((value) => Math.min(pages, value + 1))}
                      className="grid h-7 w-7 place-items-center rounded-md border border-line text-muted hover:border-line-strong hover:text-ink disabled:opacity-40"
                    >
                      ›
                    </button>
                  </div>
                </div>
              </Card>

              <p className="text-[10.5px] leading-4 text-faint">
                Universe {universe.id} · {pools.length} pools, {totals.dead} dead, {totals.unknown} unknown.{" "}
                {universe.activity?.dead_while_open ?? 0} pool(s) stopped producing bars while a position was
                open in a stored run.{" "}
                <Link href="/runs" className="inline-flex items-center gap-1 text-accent hover:underline">
                  See the runs
                  <HugeiconsIcon icon={Link01Icon} size={11} />
                </Link>
              </p>
            </div>

            <aside className="min-w-0 max-w-[560px]">
              <div className="sticky top-4">
                <PoolRail
                  pool={selected}
                  series={selected === null ? null : (series[selected.pool_id] ?? null)}
                  reference={reference}
                  starred={selected !== null && watchlist.has(selected.pool_id)}
                  onStar={() => {
                    if (selected !== null) toggleStar(selected.pool_id);
                  }}
                  onToast={setToast}
                />
              </div>
            </aside>
          </div>

          {mode === "fixtures" ? (
            <p className="text-[10.5px] leading-4 text-faint">
              Fixture mode: this universe is a frozen sample.{" "}
              {totals.withSeries === 1
                ? "Only one pool in it has a stored candle series, so only that pool shows a price and a chart."
                : `${totals.withSeries} pools have a stored candle series.`}
            </p>
          ) : null}
        </>
      ) : null}

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
