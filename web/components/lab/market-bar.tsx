"use client";

import { useMemo } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ChevronDownIcon, StarIcon } from "@hugeicons/core-free-icons";

import type { CandleSeries, PoolRow } from "@/lib/contract";
import {
  CHART_TIMEFRAMES,
  CHART_TIMEFRAME_LABEL,
  CHART_TIMEFRAME_SECONDS,
  canDeriveTimeframe,
  seriesStats,
  type ChartTimeframe,
} from "@/lib/lab/candles";
import {
  formatCompact,
  formatPercent,
  formatPrice,
  formatRate,
  formatShortTimestamp,
} from "@/lib/format";
import { PINNED_POOLS_KEY, parseStringList, usePreference } from "@/lib/prefs";

import { Chip } from "@/components/ui/primitives";
import { TokenPair } from "@/components/ui/token-icon";

interface MarketBarProps {
  pools: readonly PoolRow[];
  poolId: string;
  onPoolChange: (poolId: string) => void;
  timeframe: ChartTimeframe;
  onTimeframeChange: (timeframe: ChartTimeframe) => void;
  candles: CandleSeries | null;
  baseSeconds: number;
  funding: { rate: number; intervalHours: number } | null;
  hasRun: boolean;
}

function poolLabel(pool: PoolRow): string {
  const base = pool.base_symbol ?? "unknown";
  const quote = pool.quote_symbol ?? "unknown";
  return `${base}/${quote}`;
}

function Cell({
  label,
  children,
  className,
}: {
  label: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={["min-w-0 bg-surface px-3.5 py-2.5", className ?? ""].join(" ")}>
      <p className="truncate text-[10.5px] leading-4 text-faint">{label}</p>
      {children}
    </div>
  );
}

function SelectCell({
  label,
  value,
  onChange,
  options,
  ariaLabel,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: Array<{ value: string; label: string; disabled?: boolean }>;
  ariaLabel: string;
}) {
  return (
    <Cell label={label}>
      <div className="relative mt-0.5">
        <select
          aria-label={ariaLabel}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-full cursor-pointer truncate bg-transparent pr-5 text-[13px] font-medium leading-5 text-ink"
        >
          {options.map((option) => (
            <option
              key={option.value}
              value={option.value}
              disabled={option.disabled}
              className="bg-surface-2 text-ink"
            >
              {option.label}
            </option>
          ))}
        </select>
        <HugeiconsIcon
          icon={ChevronDownIcon}
          size={14}
          strokeWidth={2}
          aria-hidden
          className="pointer-events-none absolute right-0 top-1 text-faint"
        />
      </div>
    </Cell>
  );
}

/**
 * One panel, six cells and a pin, divided by hairlines rather than by gaps,
 * matching the market strip in the reference. Every value is read from the
 * stored series or the selected run; nothing here is estimated.
 */
export function MarketBar({
  pools,
  poolId,
  onPoolChange,
  timeframe,
  onTimeframeChange,
  candles,
  baseSeconds,
  funding,
  hasRun,
}: MarketBarProps) {
  const stats = useMemo(() => (candles === null ? null : seriesStats(candles.candles)), [candles]);
  const selected = pools.find((pool) => pool.pool_id === poolId) ?? pools[0] ?? null;

  const [pinnedRaw, setPinnedRaw] = usePreference(PINNED_POOLS_KEY, "");
  const pinned = useMemo(() => parseStringList(pinnedRaw), [pinnedRaw]);

  const isPinned = pinned.includes(poolId);

  function togglePinned() {
    const next = isPinned ? pinned.filter((item) => item !== poolId) : [...pinned, poolId];
    setPinnedRaw(JSON.stringify(next));
  }

  const change = stats?.change24h ?? null;
  const changeTone = change === null ? "text-muted" : change < 0 ? "text-neg" : "text-pos";
  const baseSymbol = selected?.base_symbol ?? "";

  return (
    <section
      aria-label="Market context"
      className="grid overflow-hidden rounded-card border border-line bg-line gap-px sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)_104px_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_44px]"
    >
      <SelectCell
        label="Market"
        ariaLabel="Chart pool"
        value={poolId}
        onChange={onPoolChange}
        options={pools.map((pool) => ({
          value: pool.pool_id,
          label: `${pinned.includes(pool.pool_id) ? "\u2605 " : ""}${poolLabel(pool)}${
            pool.dex === null ? "" : ` \u00b7 ${pool.dex}`
          }`,
        }))}
      />

      <Cell label="Instrument">
        <p className="mt-0.5 flex items-center gap-1.5 text-[13px] font-medium leading-5 text-ink">
          <TokenPair base={selected?.base_symbol} quote={selected?.quote_symbol} size={13} />
          Perpetual
          <Chip tone="neutral" className="px-1.5 py-0 text-[10px]">
            modelled
          </Chip>
        </p>
      </Cell>

      <SelectCell
        label="Timeframe"
        ariaLabel="Chart timeframe"
        value={timeframe}
        onChange={(value) => onTimeframeChange(value as ChartTimeframe)}
        options={CHART_TIMEFRAMES.map((item) => ({
          value: item,
          label: CHART_TIMEFRAME_LABEL[item],
          disabled: !canDeriveTimeframe(item, baseSeconds),
        }))}
      />

      <Cell label="Price">
        <p className="tnum mt-0.5 truncate text-[13px] font-medium leading-5 text-ink">
          {stats === null ? "\u2014" : formatPrice(stats.last)}
          {change === null ? null : (
            <span className={`ml-1.5 text-[11px] font-normal ${changeTone}`}>
              {formatPercent(change)}
            </span>
          )}
        </p>
        <p className="truncate text-[10px] leading-4 text-faint">
          {stats === null
            ? "no stored series"
            : `${CHART_TIMEFRAME_LABEL[timeframe]} close \u00b7 ${formatShortTimestamp(stats.lastTs)}`}
        </p>
      </Cell>

      <Cell label="24h Vol">
        <p className="tnum mt-0.5 truncate text-[13px] font-medium leading-5 text-ink">
          {stats === null ? "\u2014" : `${formatCompact(stats.volume24h)} ${baseSymbol}`}
        </p>
        <p className="truncate text-[10px] leading-4 text-faint">
          {selected?.volume_h24_usd_seen == null
            ? "base units, stored bars"
            : `pool seen ${formatCompact(selected.volume_h24_usd_seen)} USD`}
        </p>
      </Cell>

      <Cell label="Funding (8h)">
        <p className="tnum mt-0.5 truncate text-[13px] font-medium leading-5 text-ink">
          {funding === null ? "Modelled" : formatRate(funding.rate)}
        </p>
        <p className="truncate text-[10px] leading-4 text-faint">
          {funding === null
            ? hasRun
              ? "no accrual in this run"
              : "rate returned with the run"
            : `accrued every ${funding.intervalHours}h \u00b7 modelled`}
        </p>
      </Cell>

      <div className="hidden items-center justify-center bg-surface xl:flex">
        <button
          type="button"
          onClick={togglePinned}
          aria-pressed={isPinned}
          aria-label={
            isPinned
              ? `Unpin ${selected === null ? "this pool" : poolLabel(selected)}`
              : `Pin ${selected === null ? "this pool" : poolLabel(selected)}`
          }
          title="Pinned pools are marked in the pool list"
          className={[
            "grid h-8 w-8 place-items-center rounded-full border transition-colors",
            isPinned
              ? "border-accent/40 bg-accent-soft text-accent"
              : "border-line bg-surface-2 text-faint hover:text-ink",
          ].join(" ")}
        >
          <HugeiconsIcon
            icon={StarIcon}
            size={15}
            strokeWidth={1.8}
            fill={isPinned ? "currentColor" : "none"}
            aria-hidden
          />
        </button>
      </div>
    </section>
  );
}

/** The stored series' own interval, in seconds, for aggregation and labels. */
export function baseSecondsOf(candles: CandleSeries | null): number {
  if (candles === null) return CHART_TIMEFRAME_SECONDS["15m"];
  const known = (Object.keys(CHART_TIMEFRAME_SECONDS) as ChartTimeframe[]).find(
    (key) => key === candles.timeframe,
  );
  return known === undefined ? CHART_TIMEFRAME_SECONDS["15m"] : CHART_TIMEFRAME_SECONDS[known];
}
