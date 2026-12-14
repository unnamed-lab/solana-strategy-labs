"use client";

import dynamic from "next/dynamic";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  ChartCandlestickIcon,
  ChartLineIcon,
  ChevronDownIcon,
  InformationCircleIcon,
  Maximize01Icon,
  PlusSignIcon,
} from "@hugeicons/core-free-icons";

import type { LabRunResponse } from "@/lib/api/browser";
import type { CandleSeries, PoolRow, Strategy } from "@/lib/contract";
import {
  aggregateChartCandles,
  normaliseCandles,
  type ChartCandle,
  type ChartTimeframe,
} from "@/lib/lab/candles";
import {
  CHART_TIMEFRAME_LABEL,
  CHART_TIMEFRAME_SECONDS,
  TIMEFRAME_GROUPS,
  targetVisibleBars,
} from "@/lib/lab/timeframes";
import {
  STUDY_INDICATORS,
  INDICATOR_META,
  type IndicatorName,
} from "@/lib/indicators/catalogue";
import {
  buildIndicatorGroups,
  extractStrategyIndicators,
  studyRequest,
  type IndicatorGroup,
} from "@/lib/indicators/build";
import { createStudy, describeStudy, MAX_STUDIES, type Study } from "@/lib/lab/studies";
import { latestTrade, tradeLevels, type TradeLevel } from "@/lib/lab/annotations";
import { formatShortTimestamp, formatSignedUsd } from "@/lib/format";
import type { OhlcvDensity } from "@/lib/lab/ohlcv";
import { equityRanges } from "@/lib/lab/equity";
import { OHLCV_DENSITY_KEY, usePreference } from "@/lib/prefs";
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

const QUICK_TIMEFRAMES: readonly ChartTimeframe[] = ["15m", "1h", "4h", "1d"];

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
  strategy: Strategy;
  studies: readonly Study[];
  onStudiesChange: (studies: Study[]) => void;
  hasMore: boolean;
  loadingOlder: boolean;
  olderError: string | null;
  onLoadOlder: () => void;
  onRetryCandles: () => void;
}

function Segmented({
  value,
  onChange,
}: {
  value: ChartView;
  onChange: (value: ChartView) => void;
}) {
  const options: Array<{ value: ChartView; label: string; icon: typeof ChartLineIcon }> = [
    { value: "price", label: "Candlestick", icon: ChartCandlestickIcon },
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
              "inline-flex min-h-9 items-center gap-1.5 rounded-full px-3 text-[12px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-accent",
              active ? "bg-accent text-accent-ink" : "text-muted hover:bg-surface-3 hover:text-ink",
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
  strategy,
  studies,
  onStudiesChange,
  hasMore,
  loadingOlder,
  olderError,
  onLoadOlder,
  onRetryCandles,
}: ChartWorkspaceProps) {
  const [expanded, setExpanded] = useState(false);
  const [viewRevision, setViewRevision] = useState(0);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const [densityRaw, setDensityRaw] = usePreference(OHLCV_DENSITY_KEY, "compact");
  const density: OhlcvDensity = densityRaw === "expanded" ? "expanded" : "compact";
  const [menu, setMenu] = useState<"none" | "timeframe" | "indicators" | "levels">("none");
  const controlsRef = useRef<HTMLDivElement | null>(null);
  const studySelectId = useId();

  useEffect(() => {
    if (!expanded) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  // One menu at a time, and any click outside it closes it. Two open panels
  // overlapped each other and covered the chart.
  useEffect(() => {
    if (menu === "none") return;
    const onPointerDown = (event: PointerEvent) => {
      const element = controlsRef.current;
      if (element !== null && event.target instanceof Node && element.contains(event.target)) return;
      setMenu("none");
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenu("none");
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  const bucketSeconds = CHART_TIMEFRAME_SECONDS[timeframe];

  const baseCandles = useMemo<ChartCandle[]>(
    () => (candles === null ? [] : normaliseCandles(candles.candles).candles),
    [candles],
  );

  const series = useMemo(
    () => aggregateChartCandles(baseCandles, bucketSeconds),
    [baseCandles, bucketSeconds],
  );

  const strategyRequests = useMemo(() => extractStrategyIndicators(strategy), [strategy]);
  const studyRequests = useMemo(
    () => studies.map((study) => studyRequest(study.name, study.params, timeframe)),
    [studies, timeframe],
  );

  const allGroups = useMemo(
    () =>
      buildIndicatorGroups({
        base: baseCandles,
        display: series,
        displaySeconds: bucketSeconds,
        baseSeconds,
        requests: strategyRequests,
        studies: studyRequests,
      }),
    [baseCandles, series, bucketSeconds, baseSeconds, strategyRequests, studyRequests],
  );

  const visibleGroups = useMemo(
    () => allGroups.filter((group) => !hidden.has(group.id)),
    [allGroups, hidden],
  );

  const strategyGroups = useMemo(
    () => allGroups.filter((group) => group.source === "strategy"),
    [allGroups],
  );

  const poolTrades = useMemo(
    () =>
      run === null || pool === null
        ? []
        : run.run.result.trades.filter((trade) => trade.pool_id === pool.pool_id),
    [run, pool],
  );

  const orderedTrades = useMemo(
    () => [...poolTrades].sort((a, b) => a.exit_ts - b.exit_ts),
    [poolTrades],
  );

  const [showLevels, setShowLevels] = useState(true);
  const [levelExit, setLevelExit] = useState<number | null>(null);
  const levelName = useId();

  const levelTrade = useMemo(() => {
    if (orderedTrades.length === 0) return null;
    const fallback = latestTrade(orderedTrades);
    if (levelExit === null) return fallback;
    return orderedTrades.find((trade) => trade.exit_ts === levelExit) ?? fallback;
  }, [orderedTrades, levelExit]);

  const levelIndex =
    levelTrade === null ? 0 : orderedTrades.findIndex((trade) => trade === levelTrade) + 1;

  const levels = useMemo(
    () => (showLevels && levelTrade !== null ? tradeLevels(levelTrade) : []),
    [showLevels, levelTrade],
  );

  const poolLiquidations = useMemo(() => {
    if (run === null || pool === null) return [];
    const events = run.run.result.liquidations ?? [];
    if (events.length === 0) return [];
    // A liquidation event carries no pool id, so it can only be placed on a
    // single-pool chart without guessing which pool it belonged to.
    const pools = Object.keys(run.run.manifest.candle_hashes);
    return pools.length === 1 && pools[0]?.startsWith(pool.pool_id) ? events : [];
  }, [run, pool]);

  const precision = series.length === 0 ? 4 : precisionOf(series[series.length - 1]?.c ?? 1);
  const timeframeOptions = TIMEFRAME_GROUPS;

  function toggleGroup(id: string) {
    setHidden((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function addStudy(name: IndicatorName) {
    if (studies.length >= MAX_STUDIES) return;
    const study = createStudy(name);
    if (studies.some((existing) => existing.id === study.id)) return;
    onStudiesChange([...studies, study]);
  }

  function removeStudy(id: string) {
    onStudiesChange(studies.filter((study) => study.id !== id));
  }

  const body = (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-b border-line px-3 py-2 max-sm:[&_button]:min-h-11 max-sm:[&_button]:min-w-11 sm:px-4 sm:py-2.5">
        <Segmented value={view} onChange={onViewChange} />

        <div ref={controlsRef} className="flex min-w-0 flex-wrap items-center justify-end gap-1 sm:gap-1.5">
          {view === "price" ? (
            <>
              <button
                type="button"
                aria-pressed={showEvents}
                onClick={() => onShowEventsChange(!showEvents)}
                className={[
                  "inline-flex min-h-9 items-center gap-1.5 rounded-full border px-2.5 text-[11px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-accent",
                  showEvents
                    ? "border-line-strong bg-surface-3 text-ink"
                    : "border-line bg-surface-2 text-muted hover:text-ink",
                ].join(" ")}
              >
                <span aria-hidden className="size-1.5 rounded-full bg-accent" />
                Trades
              </button>

              <div className="relative hidden items-center gap-1 min-[720px]:flex" role="group" aria-label="Quick chart timeframe">
                {QUICK_TIMEFRAMES.map((item) => (
                  <button
                    key={item}
                    type="button"
                    aria-pressed={item === timeframe}
                    onClick={() => onTimeframeChange(item)}
                    className={[
                      "min-h-9 min-w-10 rounded-full px-2 text-[11px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-accent",
                      item === timeframe ? "bg-accent text-accent-ink" : "text-muted hover:bg-surface-3 hover:text-ink",
                    ].join(" ")}
                  >
                    {CHART_TIMEFRAME_LABEL[item]}
                  </button>
                ))}
              </div>

              <div className="relative">
                <button
                  type="button"
                  aria-label="More chart timeframes"
                  aria-expanded={menu === "timeframe"}
                  onClick={() => setMenu((current) => (current === "timeframe" ? "none" : "timeframe"))}
                  className="inline-flex min-h-9 items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2.5 text-[11px] font-medium text-ink transition-colors hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent"
                >
                  <span className="min-[720px]:hidden">{CHART_TIMEFRAME_LABEL[timeframe]}</span>
                  <span className="hidden min-[720px]:inline">More</span>
                  <HugeiconsIcon icon={ChevronDownIcon} size={12} strokeWidth={2} aria-hidden />
                </button>
                {menu === "timeframe" ? (
                  <div
                    role="group"
                    aria-label="Chart timeframe options"
                    className="absolute right-0 z-30 mt-2 w-[190px] rounded-panel border border-line-strong bg-surface-2 p-2 shadow-xl"
                  >
                    {timeframeOptions.map((group) => (
                      <div key={group.group} className="py-1">
                        <p className="px-1.5 pb-1 text-[9px] uppercase tracking-[0.08em] text-faint">
                          {group.group}
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {group.items.map((item) => (
                            <button
                              key={item}
                              type="button"
                              aria-pressed={item === timeframe}
                              onClick={() => {
                                onTimeframeChange(item);
                                setMenu("none");
                              }}
                              className={[
                                "min-h-11 min-w-11 rounded-full px-2 text-[11px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-accent",
                                item === timeframe
                                  ? "bg-surface-3 text-ink"
                                  : "text-muted hover:bg-surface hover:text-ink",
                              ].join(" ")}
                            >
                              {CHART_TIMEFRAME_LABEL[item]}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                    <p className="border-t border-line px-1.5 pt-2 text-[10px] leading-4 text-faint">
                      Reads stored history at the selected interval. Missing finer bars stay unavailable.
                      No provider calls or interpolated prices.
                    </p>
                  </div>
                ) : null}
              </div>

              {orderedTrades.length > 0 ? (
                <div className="relative">
                  <button
                    type="button"
                    aria-label="Trade levels"
                    aria-expanded={menu === "levels"}
                    onClick={() => setMenu((current) => (current === "levels" ? "none" : "levels"))}
                    className={[
                      "inline-flex min-h-8 items-center gap-1.5 rounded-full border px-2.5 text-[11px] font-medium transition-colors",
                      showLevels
                        ? "border-line-strong bg-surface-3 text-ink"
                        : "border-line bg-surface-2 text-muted hover:text-ink",
                    ].join(" ")}
                  >
                    Levels
                    <span className="text-faint">#{levelIndex}</span>
                    <HugeiconsIcon icon={ChevronDownIcon} size={12} strokeWidth={2} aria-hidden />
                  </button>
                  {menu === "levels" ? (
                    <div
                      role="group"
                      aria-label="Trade level options"
                      className="absolute right-0 z-30 mt-2 w-[300px] rounded-panel border border-line-strong bg-surface-2 p-3 text-[11px] leading-5 text-muted shadow-xl"
                    >
                      <label className="flex items-center gap-2 text-ink">
                        <input
                          type="checkbox"
                          checked={showLevels}
                          onChange={() => setShowLevels((current) => !current)}
                          className="accent-[var(--accent)]"
                        />
                        Show entry, stop and target
                      </label>
                      <p className="mt-1 text-[10px] leading-4 text-faint">
                        Drawn from one executed trade. A target appears only when the trade exited at its take
                        profit, and a liquidation at the price it filled. Nothing is projected.
                      </p>

                      <p className="mt-2 border-t border-line pt-2 text-[10px] uppercase tracking-[0.08em] text-faint">
                        Annotated trade
                      </p>
                      <div className="mt-1 max-h-[190px] space-y-0.5 overflow-y-auto pr-1">
                        {orderedTrades.map((trade, index) => (
                          <label
                            key={`${trade.entry_ts}:${trade.exit_ts}`}
                            className="flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 hover:bg-surface"
                          >
                            <input
                              type="radio"
                              name={levelName}
                              checked={trade === levelTrade}
                              onChange={() => setLevelExit(trade.exit_ts)}
                              className="accent-[var(--accent)]"
                            />
                            <span className="min-w-0 flex-1 text-ink">
                              #{index + 1} {trade.side === "long" ? "Long" : "Short"}
                            </span>
                            <span className="tnum text-[10px] text-faint">
                              {formatShortTimestamp(trade.exit_ts)}
                            </span>
                            <span
                              className={[
                                "w-[62px] text-right tabular-nums",
                                trade.pnl_usd >= 0 ? "text-pos" : "text-neg",
                              ].join(" ")}
                            >
                              {formatSignedUsd(trade.pnl_usd)}
                            </span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}

              <div className="relative">
                <button
                  type="button"
                  aria-expanded={menu === "indicators"}
                  onClick={() => setMenu((current) => (current === "indicators" ? "none" : "indicators"))}
                  className="inline-flex min-h-8 items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2.5 text-[11px] font-medium text-muted transition-colors hover:text-ink"
                >
                  <HugeiconsIcon icon={InformationCircleIcon} size={14} strokeWidth={1.8} aria-hidden />
                  Indicators
                  <HugeiconsIcon icon={ChevronDownIcon} size={12} strokeWidth={2} aria-hidden />
                </button>
                {menu === "indicators" ? (
                <div
                  role="group"
                  aria-label="Chart indicators"
                  className="absolute right-0 z-30 mt-2 w-[310px] rounded-panel border border-line-strong bg-surface-2 p-3 text-[11px] leading-5 text-muted shadow-xl"
                >
                  <p className="text-[10px] uppercase tracking-[0.08em] text-faint">This run</p>
                  {strategyGroups.length === 0 ? (
                    <p className="mt-1">This strategy evaluates no drawable indicator.</p>
                  ) : (
                    <ul className="mt-1 space-y-1">
                      {strategyGroups.map((group) => (
                        <li key={group.id} className="flex items-start gap-2">
                          <input
                            id={`indicator-${group.id}`}
                            type="checkbox"
                            checked={!hidden.has(group.id)}
                            onChange={() => toggleGroup(group.id)}
                            className="mt-1 accent-[var(--accent)]"
                          />
                          <label htmlFor={`indicator-${group.id}`} className="min-w-0 flex-1 cursor-pointer">
                            <span className="flex items-center gap-1.5 text-ink">
                              <span
                                aria-hidden
                                className="size-1.5 shrink-0 rounded-full"
                                style={{ background: group.lines[0]?.color ?? "rgba(255,255,255,0.3)" }}
                              />
                              {group.label}
                              <span className="text-[9px] text-faint">{paneLabel(group.meta.pane)}</span>
                            </span>
                            {group.unavailable === null ? null : (
                              <span className="block text-[10px] leading-4 text-faint">{group.unavailable}</span>
                            )}
                          </label>
                        </li>
                      ))}
                    </ul>
                  )}

                  <p className="mt-3 border-t border-line pt-2 text-[10px] uppercase tracking-[0.08em] text-faint">
                    Studies
                  </p>
                  {studies.length === 0 ? (
                    <p className="mt-1 text-[10px] leading-4">
                      Add an overlay or an oscillator to inspect the same bars.
                    </p>
                  ) : (
                    <ul className="mt-1 space-y-1">
                      {studies.map((study) => (
                        <li key={study.id} className="flex items-center justify-between gap-2">
                          <span className="truncate text-ink">{describeStudy(study)}</span>
                          <button
                            type="button"
                            onClick={() => removeStudy(study.id)}
                            className="min-h-6 rounded-full px-1.5 text-[10px] text-faint hover:text-neg"
                          >
                            Remove
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}

                  <div className="mt-2 flex items-center gap-1.5">
                    <label htmlFor={studySelectId} className="sr-only">
                      Add a study indicator
                    </label>
                    <select
                      id={studySelectId}
                      defaultValue=""
                      onChange={(event) => {
                        const value = event.target.value;
                        if (value !== "" && (STUDY_INDICATORS as readonly string[]).includes(value)) {
                          addStudy(value as IndicatorName);
                          event.target.value = "";
                        }
                      }}
                      disabled={studies.length >= MAX_STUDIES}
                      className="min-h-7 min-w-0 flex-1 rounded-full border border-line bg-surface px-2 text-[11px] text-ink disabled:opacity-50"
                    >
                      <option value="">Add a study…</option>
                      {STUDY_INDICATORS.map((name) => (
                        <option key={name} value={name}>
                          {INDICATOR_META[name].displayName}
                        </option>
                      ))}
                    </select>
                    <HugeiconsIcon icon={PlusSignIcon} size={13} strokeWidth={2} aria-hidden className="text-faint" />
                  </div>

                  <p className="mt-2 text-[10px] leading-4 text-faint">
                    A study is drawn from the same stored bars but this run did not evaluate it. It never changes
                    a trade, a fee or a figure below.
                  </p>
                </div>
                ) : null}
              </div>
            </>
          ) : null}

          <button type="button" onClick={() => setViewRevision((current) => current + 1)}
            className="min-h-11 rounded-input border border-line px-2.5 text-[11px] text-muted hover:text-ink focus-visible:ring-2 focus-visible:ring-accent">Reset view</button>
          <button
            type="button"
            onClick={() => setExpanded((current) => !current)}
            aria-pressed={expanded}
            aria-label={expanded ? "Collapse the chart" : "Expand the chart"}
            className="inline-flex size-8 items-center justify-center rounded-full border border-line bg-surface-2 text-muted transition-colors hover:text-ink"
          >
            <HugeiconsIcon icon={Maximize01Icon} size={14} strokeWidth={1.8} aria-hidden />
          </button>
        </div>
      </div>

      <div className="px-3 pb-2 pt-3">
        {view === "price" && candles !== null && candleStatus === "ready" ? (
          <div className="mb-2 space-y-1 px-1">
          <p className="break-words text-[11px] leading-4 text-muted" aria-label="Candle source">
            {candles.fixture !== undefined ? "Synthetic fixture" : candles.provider === "coingecko" ? "Stored CoinGecko history" : "Local cache, origin unverified"} · {candles.timeframe}
            {candles.source_timeframe == null ? null : candles.derived ? ` · derived from ${candles.source_timeframe}` : ` · native ${candles.source_timeframe}`}
            {candles.candles.at(-1) === undefined ? null : ` · latest close ${formatShortTimestamp((candles.candles.at(-1)?.ts ?? 0) + baseSeconds)} UTC`}
            {candles.provenance === undefined ? null : ` · ${candles.provenance}`}
          </p>
          {candles.candles.length < 150 ? (
            <p role="status" className="text-[11px] leading-5 text-warn">
              Only {candles.candles.length} stored {candles.timeframe} {candles.candles.length === 1 ? "candle is" : "candles are"} available. This is limited history, not a chart failure. Choose another cached pool or interval for more price action. Indicators stay unavailable until their warm-up is met.
            </p>
          ) : null}
          </div>
        ) : null}
        {view === "price" ? (
          <PriceBody
            candles={candles}
            candleStatus={candleStatus}
            candleNotice={candleNotice}
            pool={pool}
            series={series}
            groups={visibleGroups}
            poolTrades={poolTrades}
            poolLiquidations={poolLiquidations}
            levels={levels}
            run={run}
            showEvents={showEvents}
            precision={precision}
            frameKey={`${pool?.pool_id ?? "none"}:${timeframe}:${viewRevision}`}
            bucketSeconds={bucketSeconds}
            timeframeLabel={CHART_TIMEFRAME_LABEL[timeframe]}
            density={density}
            onDensityChange={(next) => setDensityRaw(next)}
            initialBars={targetVisibleBars(timeframe)}
            hasMore={hasMore}
            loadingOlder={loadingOlder}
            olderError={olderError}
            onLoadOlder={onLoadOlder}
            onRetryCandles={onRetryCandles}
            expanded={expanded}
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
            runId={run.run.run_id}
            equity={run.run.result.equity}
            trades={run.run.result.trades}
            initialEquity={run.run.result.initial_equity_usd}
            ranges={equityRanges({
              equity: run.run.result.equity,
              startTs: run.run.result.start_ts,
              endTs: run.run.result.end_ts,
              segments: run.run.result.splits?.segments,
            })}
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
  groups,
  poolTrades,
  poolLiquidations,
  levels,
  run,
  showEvents,
  precision,
  frameKey,
  bucketSeconds,
  timeframeLabel,
  density,
  onDensityChange,
  initialBars,
  hasMore,
  loadingOlder,
  olderError,
  onLoadOlder,
  onRetryCandles,
  expanded,
  onShowEquity,
}: {
  candles: CandleSeries | null;
  candleStatus: "loading" | "ready" | "missing" | "error";
  candleNotice: string | null;
  pool: PoolRow | null;
  series: ReturnType<typeof aggregateChartCandles>;
  groups: IndicatorGroup[];
  poolTrades: LabRunResponse["run"]["result"]["trades"];
  poolLiquidations: LabRunResponse["run"]["result"]["liquidations"];
  levels: readonly TradeLevel[];
  run: LabRunResponse | null;
  showEvents: boolean;
  precision: number;
  frameKey: string;
  bucketSeconds: number;
  timeframeLabel: string;
  density: OhlcvDensity;
  onDensityChange: (density: OhlcvDensity) => void;
  initialBars: number;
  hasMore: boolean;
  loadingOlder: boolean;
  olderError: string | null;
  onLoadOlder: () => void;
  onRetryCandles: () => void;
  expanded: boolean;
  onShowEquity: () => void;
}) {
  if (candleStatus === "loading") {
    return (
      <div
        className={
          expanded
             ? "h-[calc(100vh-260px)] w-full motion-safe:animate-pulse rounded-panel bg-surface-2"
             : "h-[340px] w-full motion-safe:animate-pulse rounded-panel bg-surface-2"
        }
        aria-busy="true"
      >
        <span className="sr-only">Loading the candle series</span>
      </div>
    );
  }

  if (candleStatus === "error") {
    return (
      <EmptyState title="Stored history could not be read"
        body={candleNotice ?? "The backend is unavailable. Retry to read stored history; no provider request is made."}
        action={<Button variant="secondary" onClick={onRetryCandles}>Retry history</Button>} />
    );
  }

  if (candles === null || series.length === 0) {
    const label = pool === null ? "this pool" : `${pool.base_symbol ?? "?"}/${pool.quote_symbol ?? "?"}`;
    return (
      <EmptyState
        title={`No ${timeframeLabel} candles stored for ${label}`}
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
      frameKey={frameKey}
      trades={poolTrades}
      liquidations={poolLiquidations ?? []}
      levels={levels}
      showEvents={showEvents}
      precision={precision}
      label={`${pool?.base_symbol ?? "?"}/${pool?.quote_symbol ?? "?"}`}
      timeframeLabel={timeframeLabel}
      density={density}
      onDensityChange={onDensityChange}
      groups={groups}
      loadingOlder={loadingOlder}
      hasMore={hasMore}
      olderError={olderError}
      onLoadOlder={onLoadOlder}
      initialBars={initialBars}
      heightClass={expanded ? "h-[calc(100vh-300px)] min-h-[340px]" : undefined}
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

function precisionOf(price: number): number {
  if (price >= 100) return 2;
  if (price >= 1) return 4;
  return 6;
}

function paneLabel(pane: "price" | "volume" | "oscillator" | "legend"): string {
  switch (pane) {
    case "price":
      return "overlay";
    case "volume":
      return "volume";
    case "oscillator":
      return "pane";
    case "legend":
      return "value";
  }
}
