"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  ChartCandlestickIcon,
  ChartLineIcon,
  ChevronDownIcon,
  InformationCircleIcon,
  Maximize01Icon,
} from "@hugeicons/core-free-icons";

import type { LabRunResponse } from "@/lib/api/browser";
import type { CandleSeries, PoolRow } from "@/lib/contract";
import {
  CHART_TIMEFRAMES,
  CHART_TIMEFRAME_LABEL,
  aggregateCandles,
  canDeriveTimeframe,
  type ChartTimeframe,
} from "@/lib/lab/candles";
import { Button } from "@/components/ui/primitives";

const PriceChart = dynamic(() => import("./price-chart").then((module) => module.PriceChart), {
  ssr: false,
  loading: () => <div className="h-[360px] w-full" aria-hidden />,
});

const EquityChart = dynamic(() => import("./equity-chart").then((module) => module.EquityChart), {
  ssr: false,
  loading: () => <div className="h-[340px] w-full" aria-hidden />,
});

export type ChartView = "price" | "equity";

interface ChartWorkspaceProps {
  run: LabRunResponse | null;
  view: ChartView;
  onViewChange: (view: ChartView) => void;
  candles: CandleSeries | null;
  candleStatus: "loading" | "ready" | "missing" | "error";
  candleNotice: string | null;
  timeframe: ChartTimeframe;
  onTimeframeChange: (timeframe: ChartTimeframe) => void;
  baseSeconds: number;
  pool: PoolRow | null;
  showEvents: boolean;
  onShowEventsChange: (value: boolean) => void;
  indicatorSummary: string;
}

function Segmented({
  value,
  onChange,
}: {
  value: ChartView;
  onChange: (value: ChartView) => void;
}) {
  const options: Array<{ value: ChartView; label: string; icon: typeof ChartLineIcon }> = [
    { value: "price", label: "Price action", icon: ChartCandlestickIcon },
    { value: "equity", label: "Equity curve", icon: ChartLineIcon },
  ];

  return (
    <div
      role="group"
      aria-label="Chart"
      className="inline-flex rounded-full border border-line bg-surface-2 p-0.5"
    >
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={[
              "inline-flex min-h-8 items-center gap-1.5 rounded-full px-3 text-[12px] font-medium transition-colors",
              active ? "bg-surface-3 text-ink" : "text-muted hover:text-ink",
            ].join(" ")}
          >
            <HugeiconsIcon icon={option.icon} size={15} strokeWidth={1.8} aria-hidden />
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function ChartWorkspace({
  run,
  view,
  onViewChange,
  candles,
  candleStatus,
  candleNotice,
  timeframe,
  onTimeframeChange,
  baseSeconds,
  pool,
  showEvents,
  onShowEventsChange,
  indicatorSummary,
}: ChartWorkspaceProps) {
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (!expanded) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  const series = useMemo(() => {
    if (candles === null) return [];
    return aggregateCandles(candles.candles, bucketOf(timeframe, baseSeconds));
  }, [candles, timeframe, baseSeconds]);

  const poolTrades = useMemo(
    () =>
      run === null || pool === null
        ? []
        : run.run.result.trades.filter((trade) => trade.pool_id === pool.pool_id),
    [run, pool],
  );

  const precision = series.length === 0 ? 4 : precisionOf(series[series.length - 1]?.c ?? 1);
  const timeframeOptions = CHART_TIMEFRAMES.filter((item) => canDeriveTimeframe(item, baseSeconds));

  const body = (
    <>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
        <Segmented value={view} onChange={onViewChange} />

        <div className="flex flex-wrap items-center gap-1.5">
          {view === "price" ? (
            <>
              <div
                role="group"
                aria-label="Candle size"
                className="flex items-center gap-0.5 rounded-full border border-line bg-surface-2 p-0.5"
              >
                {timeframeOptions.map((item) => (
                  <button
                    key={item}
                    type="button"
                    aria-pressed={item === timeframe}
                    onClick={() => onTimeframeChange(item)}
                    className={[
                      "min-h-7 rounded-full px-2 text-[11px] font-medium transition-colors",
                      item === timeframe ? "bg-surface-3 text-ink" : "text-muted hover:text-ink",
                    ].join(" ")}
                  >
                    {CHART_TIMEFRAME_LABEL[item]}
                  </button>
                ))}
              </div>

              <button
                type="button"
                aria-pressed={showEvents}
                onClick={() => onShowEventsChange(!showEvents)}
                className={[
                  "inline-flex min-h-8 items-center gap-1.5 rounded-full border px-2.5 text-[11px] font-medium transition-colors",
                  showEvents
                    ? "border-line-strong bg-surface-3 text-ink"
                    : "border-line bg-surface-2 text-muted hover:text-ink",
                ].join(" ")}
              >
                <span aria-hidden className="size-1.5 rounded-full bg-accent" />
                Trades
              </button>

              <details className="relative">
                <summary className="inline-flex min-h-8 cursor-pointer list-none items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2.5 text-[11px] font-medium text-muted transition-colors hover:text-ink">
                  <HugeiconsIcon icon={InformationCircleIcon} size={14} strokeWidth={1.8} />
                  Indicators
                  <HugeiconsIcon icon={ChevronDownIcon} size={12} strokeWidth={2} />
                </summary>
                <div className="absolute right-0 z-30 mt-2 w-[280px] rounded-panel border border-line-strong bg-surface-2 p-3 text-[11px] leading-5 text-muted shadow-xl">
                  <p className="font-medium text-ink">Not drawn on the chart</p>
                  <p className="mt-1">
                    The run response carries trades, not indicator series, so no overlay is
                    fabricated. This ticket evaluates:
                  </p>
                  <p className="mt-1.5 text-ink">{indicatorSummary}</p>
                </div>
              </details>
            </>
          ) : null}

          <button
            type="button"
            onClick={() => setExpanded((current) => !current)}
            aria-pressed={expanded}
            aria-label={expanded ? "Collapse the chart" : "Expand the chart"}
            className="inline-flex size-8 items-center justify-center rounded-full border border-line bg-surface-2 text-muted transition-colors hover:text-ink"
          >
            <HugeiconsIcon icon={Maximize01Icon} size={14} strokeWidth={1.8} />
          </button>
        </div>
      </div>

      <div className="px-3 pb-2 pt-3">
        {view === "price" ? (
          <PriceBody
            candles={candles}
            candleStatus={candleStatus}
            candleNotice={candleNotice}
            pool={pool}
            series={series}
            poolTrades={poolTrades}
            run={run}
            showEvents={showEvents}
            precision={precision}
            bucketSeconds={bucketOf(timeframe, baseSeconds)}
            timeframeLabel={CHART_TIMEFRAME_LABEL[timeframe]}
            onShowEquity={() => onViewChange("equity")}
          />
        ) : run === null ? (
          <EmptyState
            title="No equity curve yet"
            body="Run the ticket and the marked equity curve lands here, with the train, validation and out-of-sample boundaries drawn on it."
            action={
              <Button variant="secondary" onClick={() => onViewChange("price")}>
                Back to price action
              </Button>
            }
          />
        ) : (
          <EquityChart
            equity={run.run.result.equity}
            trades={run.run.result.trades}
            initialEquity={run.run.result.initial_equity_usd}
            ranges={equityRanges(run)}
            segments={run.run.result.splits?.segments}
          />
        )}
      </div>
    </>
  );

  return (
    <section
      aria-label="Chart"
      className={[
        "rounded-card border border-line bg-surface",
        expanded ? "fixed inset-2 z-50 flex flex-col overflow-auto bg-surface shadow-2xl sm:inset-4" : "",
      ].join(" ")}
    >
      {body}
    </section>
  );
}

function PriceBody({
  candles,
  candleStatus,
  candleNotice,
  pool,
  series,
  poolTrades,
  run,
  showEvents,
  precision,
  bucketSeconds,
  timeframeLabel,
  onShowEquity,
}: {
  candles: CandleSeries | null;
  candleStatus: "loading" | "ready" | "missing" | "error";
  candleNotice: string | null;
  pool: PoolRow | null;
  series: ReturnType<typeof aggregateCandles>;
  poolTrades: LabRunResponse["run"]["result"]["trades"];
  run: LabRunResponse | null;
  showEvents: boolean;
  precision: number;
  bucketSeconds: number;
  timeframeLabel: string;
  onShowEquity: () => void;
}) {
  if (candleStatus === "loading") {
    return (
      <div className="h-[340px] w-full animate-pulse rounded-panel bg-surface-2" aria-busy="true">
        <span className="sr-only">Loading the candle series</span>
      </div>
    );
  }

  if (candles === null || series.length === 0) {
    const label = pool === null ? "this pool" : `${pool.base_symbol ?? "?"}/${pool.quote_symbol ?? "?"}`;
    return (
      <EmptyState
        title={`No candle series stored for ${label}`}
        body={
          candleNotice ??
          "The stored runs cover a different pool, and this screen will not draw prices it does not have."
        }
        action={
          run === null ? undefined : (
            <Button variant="secondary" onClick={onShowEquity}>
              Show the equity curve
            </Button>
          )
        }
      />
    );
  }

  return (
    <PriceChart
      candles={series}
      bucketSeconds={bucketSeconds}
      trades={poolTrades}
      liquidations={run?.run.result.liquidations ?? []}
      showEvents={showEvents}
      precision={precision}
      label={`${pool?.base_symbol ?? "?"}/${pool?.quote_symbol ?? "?"} \u00b7 ${timeframeLabel}`}
    />
  );
}

function EmptyState({
  title,
  body,
  action,
}: {
  title: string;
  body: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex min-h-[300px] flex-col items-center justify-center rounded-panel border border-dashed border-line px-6 py-10 text-center">
      <p className="text-[13px] font-medium text-ink">{title}</p>
      <p className="mt-1.5 max-w-[46ch] text-[12px] leading-5 text-muted">{body}</p>
      {action === undefined ? null : <div className="mt-4">{action}</div>}
    </div>
  );
}

function bucketOf(timeframe: ChartTimeframe, baseSeconds: number): number {
  const map: Record<ChartTimeframe, number> = {
    "15m": 900,
    "1h": 3_600,
    "4h": 14_400,
    "1d": 86_400,
  };
  return Math.max(map[timeframe], baseSeconds);
}

function precisionOf(price: number): number {
  if (price >= 100) return 2;
  if (price >= 1) return 4;
  return 6;
}

function equityRanges(run: LabRunResponse): Array<{ id: string; label: string; from: number; to: number }> {
  const ranges = [
    {
      id: "all",
      label: "Full run",
      from: run.run.result.start_ts ?? 0,
      to: run.run.result.end_ts ?? 0,
    },
  ];
  for (const segment of run.run.result.splits?.segments ?? []) {
    ranges.push({
      id: segment.name,
      label: segment.name === "outOfSample" ? "Out of sample" : segment.name === "train" ? "Train" : "Validation",
      from: segment.start_ts,
      to: segment.end_ts,
    });
  }
  return ranges;
}
