"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Alert02Icon,
  ArrowDataTransferHorizontalIcon,
  ArrowDownRight01Icon,
  Cancel01Icon,
  ChartLineIcon,
  CheckmarkCircle02Icon,
  Copy01Icon,
  Download01Icon,
  FileChartLineIcon,
  InformationCircleIcon,
  Layers01Icon,
  Loading03Icon,
  Note01Icon,
  PlusSignIcon,
  StarIcon,
  Target01Icon,
  TrendingUpIcon,
} from "@hugeicons/core-free-icons";

import { AreaChart } from "@/components/charts/area-chart";
import { Donut } from "@/components/charts/donut";
import { Histogram } from "@/components/charts/histogram";
import { PageHeader } from "@/components/shell/page-header";
import {
  Card,
  CardHeader,
  Dot,
  EmptyState,
  GhostButton,
  Menu,
  Pill,
  PrimaryButton,
  SearchField,
  Select,
  StatCard,
  Tabs,
  Toast,
} from "@/components/ui/kit";
import { Drawer } from "@/components/ui/overlay";
import { TokenPair } from "@/components/ui/token-icon";
import {
  formatPercent,
  formatRatio,
  formatShortTimestamp,
  formatTimestamp,
  formatUsd,
  humanise,
  shortHash,
  titleCase,
} from "@/lib/format";
import {
  aggregate,
  equitySeriesFor,
  tradeReturnBuckets,
  type RunView,
} from "@/lib/view/runs";
import { PAGE_SIZE_KEY, usePreference } from "@/lib/prefs";
import { useMediaQuery } from "@/lib/use-media-query";

type Tab = "all" | "completed" | "running" | "failed" | "comparison";
type RailTab = "overview" | "trades" | "config" | "notes";

const DEFAULT_PAGE_SIZE = 8;

const STATUS_TONE = {
  succeeded: "pos",
  failed: "neg",
  running: "info",
  queued: "warn",
} as const;

function statusLabel(status: RunView["status"]): string {
  if (status === "succeeded") return "Completed";
  if (status === "running") return "Running";
  if (status === "queued") return "Queued";
  return "Failed";
}

function returnClass(value: number): string {
  if (value > 0) return "text-pos";
  if (value < 0) return "text-neg";
  return "text-muted";
}

function shortDay(seconds: number): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(seconds * 1000));
}

function bandsFor(run: RunView): { start: number; end: number; label: string }[] {
  return run.splits
    .filter((split) => split.startTs > 0 && split.endTs > split.startTs)
    .map((split) => ({ start: split.startTs, end: split.endTs, label: titleCase(humanise(split.name)) }));
}

/* ------------------------------------------------------------------ the rail */

function MiniStat({ label, value, tone = "ink" }: { label: string; value: string; tone?: "ink" | "pos" | "neg" }) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-ink";
  return (
    <div className="rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
      <p className="truncate text-[10.5px] leading-4 text-faint">{label}</p>
      <p className={`tnum mt-0.5 truncate text-[17px] font-semibold leading-6 tracking-[-0.01em] ${colour}`} title={value}>
        {value}
      </p>
    </div>
  );
}

function RunRail({
  run,
  onClose,
  onCompare,
  onToast,
  showClose = true,
}: {
  run: RunView | null;
  onClose: () => void;
  onCompare: () => void;
  onToast: (message: string) => void;
  /** The drawer already has a close control in its own header. */
  showClose?: boolean;
}) {
  const [tab, setTab] = useState<RailTab>("overview");
  const noteKey = run === null ? "sl:run-note:" : `sl:run-note:${run.id}`;
  const [note, setNote] = usePreference(noteKey, "");

  function saveNote(value: string) {
    setNote(value);
  }

  if (run === null) {
    return (
      <Card className="h-full">
        <CardHeader title="Run detail" />
        <div className="mt-3">
          <EmptyState
            title="No run selected"
            body="Pick a row in the table to read its metrics, equity curve and configuration here."
          />
        </div>
      </Card>
    );
  }

  const series = equitySeriesFor(run);
  const bands = bandsFor(run);

  return (
    <Card padded={false} className="overflow-hidden">
      <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
        <div className="flex min-w-0 items-center gap-2">
          <p className="tnum text-[12px] font-medium text-muted">Run #{run.code}</p>
          <Pill tone={STATUS_TONE[run.status]}>
            <Dot tone={run.status === "failed" ? "neg" : run.status === "succeeded" ? "pos" : "warn"} />
            {statusLabel(run.status)}
          </Pill>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close run detail"
          className={[
            "grid h-6 w-6 place-items-center rounded-md text-faint hover:bg-surface-3 hover:text-ink",
            showClose ? "" : "hidden",
          ].join(" ")}
        >
          <HugeiconsIcon icon={Cancel01Icon} size={13} />
        </button>
      </div>

      <div className="px-4 pt-3.5">
        <div className="flex items-start justify-between gap-2">
          <h2 className="min-w-0 text-[19px] font-semibold leading-6 tracking-[-0.015em] text-ink">
            {run.strategyName}
          </h2>
          <div className="flex shrink-0 items-center gap-1">
            <span className="text-faint" aria-hidden>
              <HugeiconsIcon icon={StarIcon} size={15} />
            </span>
          </div>
        </div>
        <p className="mt-1 flex items-center gap-1.5 truncate text-[11.5px] text-faint">
          <TokenPair base={run.baseSymbol} quote={run.quoteSymbol} size={12} />
          <span className="truncate">
            {run.poolLabel} · {run.timeframe} · {formatTimestamp(run.createdAt)}
          </span>
        </p>
      </div>

      <div className="mt-3 px-3">
        <Tabs
          size="sm"
          items={[
            { id: "overview", label: "Overview" },
            { id: "trades", label: "Trades" },
            { id: "config", label: "Config" },
            { id: "notes", label: "Notes" },
          ]}
          value={tab}
          onChange={(value) => setTab(value as RailTab)}
        />
      </div>

      <div className="mt-3 space-y-3 px-4 pb-4">
        {tab === "overview" ? (
          <>
            <div className="grid grid-cols-2 gap-2">
              <MiniStat
                label="Total return"
                value={formatPercent(run.totalReturn)}
                tone={run.totalReturn >= 0 ? "pos" : "neg"}
              />
              <MiniStat label="Ending equity" value={formatUsd(run.endingEquity)} />
              <MiniStat label="Max drawdown" value={formatPercent(run.maxDrawdown)} tone="neg" />
              <MiniStat label="Profit factor" value={formatRatio(run.profitFactor)} />
            </div>

            <div className="grid grid-cols-3 gap-2">
              <MiniStat label="Trades" value={String(run.trades)} />
              <MiniStat label="Win rate" value={run.winRate === null ? "n/a" : formatPercent(run.winRate, 1, false)} />
              <MiniStat
                label="Expect. payoff"
                value={run.expectedPayoff === null ? "n/a" : formatUsd(run.expectedPayoff)}
              />
            </div>

            <div className="rounded-[12px] border border-line bg-surface-2 p-3">
              <div className="flex items-center justify-between">
                <p className="text-[11.5px] font-medium text-muted">Equity curve</p>
                <span className="text-[10px] text-faint">start {formatUsd(run.initialEquity)}</span>
              </div>
              <div className="mt-2">
                <AreaChart
                  points={series}
                  height={132}
                  formatValue={formatUsd}
                  formatTick={(value) => `${(value / 1000).toFixed(1)}K`}
                  formatTime={shortDay}
                  bands={bands}
                  tickCount={3}
                />
              </div>
            </div>

            <div className="grid gap-2">
              <GhostButton onClick={onCompare} className="w-full">
                <HugeiconsIcon icon={ArrowDataTransferHorizontalIcon} size={15} />
                Compare run
              </GhostButton>
              <Link href={`/reports?run=${encodeURIComponent(run.id)}`} className="block">
                <PrimaryButton className="w-full">
                  <HugeiconsIcon icon={FileChartLineIcon} size={15} />
                  View full report
                </PrimaryButton>
              </Link>
            </div>
          </>
        ) : null}

        {tab === "trades" ? (
          <div>
            {run.tradesPreview.length === 0 ? (
              <EmptyState title="No trades in this run" body="The rules never opened a position over the stored window." />
            ) : (
              <ul className="divide-y divide-line/70">
                {run.tradesPreview.slice(0, 12).map((trade) => (
                  <li key={trade.index} className="flex items-center justify-between gap-2 py-2">
                    <div className="min-w-0">
                      <p className="flex items-center gap-1.5 text-[11.5px] text-ink">
                        <span className="tnum text-faint">#{trade.index}</span>
                        {humanise(trade.side)}
                        <span className="text-faint">·</span>
                        <span className="text-faint">{humanise(trade.exitReason)}</span>
                      </p>
                      <p className="tnum truncate text-[10.5px] text-faint">
                        {formatShortTimestamp(trade.entryTs)} → {formatShortTimestamp(trade.exitTs)}
                      </p>
                    </div>
                    <span
                      className={`tnum shrink-0 text-[12px] ${trade.pnl >= 0 ? "text-pos" : "text-neg"}`}
                    >
                      {formatPercent(trade.returnFraction)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-2 text-[10.5px] leading-4 text-faint">
              Showing the first {Math.min(12, run.tradesPreview.length)} of {run.trades} trades. The full
              table is in the report.
            </p>
          </div>
        ) : null}

        {tab === "config" ? (
          <div>
            <dl className="divide-y divide-line/70">
              {run.assumptions.map((item) => (
                <div key={item.label} className="flex items-start justify-between gap-3 py-1.5">
                  <dt className="text-[11px] text-faint">{item.label}</dt>
                  <dd className="tnum max-w-[58%] text-right text-[11px] text-ink">{item.value}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-3 space-y-1.5 rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
              <p className="text-[10.5px] text-faint">
                Result hash <span className="tnum text-muted">{shortHash(run.resultHash, 18)}</span>
              </p>
              <p className="text-[10.5px] text-faint">
                Strategy hash <span className="tnum text-muted">{shortHash(run.strategyHash, 18)}</span>
              </p>
              <p className="text-[10.5px] text-faint">
                Engine <span className="tnum text-muted">{run.engineVersion}</span>
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                void navigator.clipboard.writeText(run.resultHash);
                onToast("Result hash copied");
              }}
              className="mt-2 inline-flex items-center gap-1.5 text-[11px] text-accent hover:underline"
            >
              <HugeiconsIcon icon={Copy01Icon} size={12} />
              Copy full result hash
            </button>
          </div>
        ) : null}

        {tab === "notes" ? (
          <div>
            <label htmlFor={`note-${run.id}`} className="text-[11px] text-muted">
              Notes for this run
            </label>
            <textarea
              id={`note-${run.id}`}
              value={note}
              onChange={(event) => saveNote(event.target.value)}
              rows={7}
              placeholder="What did you change, and what did you learn?"
              className="mt-1.5 w-full resize-none rounded-[10px] border border-line bg-surface-2 px-3 py-2 text-[12px] leading-5 text-ink placeholder:text-faint focus:border-accent-line"
            />
            <p className="mt-1.5 flex items-center gap-1.5 text-[10.5px] leading-4 text-faint">
              <HugeiconsIcon icon={Note01Icon} size={12} />
              Saved in this browser only. Wallet-bound notes arrive with sign-in.
            </p>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

/* ------------------------------------------------------------------- screen */

export function RunsScreen({ runs, mode }: { runs: RunView[]; mode: "fixtures" | "live" }) {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("all");
  const [query, setQuery] = useState("");
  const [pool, setPool] = useState("all");
  const [strategy, setStrategy] = useState("all");
  const [status, setStatus] = useState("all");
  const [timeframe, setTimeframe] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSizePref] = usePreference(PAGE_SIZE_KEY, String(DEFAULT_PAGE_SIZE));
  const pageSize = Math.max(4, Number(pageSizePref) || DEFAULT_PAGE_SIZE);
  const [selectedId, setSelectedId] = useState<string | null>(runs[0]?.id ?? null);
  const [checked, setChecked] = useState<ReadonlySet<string>>(new Set());
  const [toast, setToast] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const wide = useMediaQuery("(min-width: 1280px)");

  function selectRun(runId: string) {
    setSelectedId(runId);
    if (!wide) setDrawerOpen(true);
  }

  function exportRunFile(runId: string, format: "json" | "csv") {
    const anchor = document.createElement("a");
    anchor.href = `/api/runs/${encodeURIComponent(runId)}/export?format=${format}`;
    anchor.download = "";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    setToast(format === "json" ? "Downloading run JSON" : "Downloading trades CSV");
  }

  const poolOptions = useMemo(
    () => [...new Set(runs.map((run) => run.poolLabel))].sort(),
    [runs],
  );
  const strategyOptions = useMemo(
    () => [...new Set(runs.map((run) => run.strategyName))].sort(),
    [runs],
  );
  const timeframeOptions = useMemo(
    () => [...new Set(runs.map((run) => run.timeframe))],
    [runs],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return runs.filter((run) => {
      if (tab === "completed" && run.status !== "succeeded") return false;
      if (tab === "running" && run.status !== "running" && run.status !== "queued") return false;
      if (tab === "failed" && run.status !== "failed") return false;
      if (pool !== "all" && run.poolLabel !== pool) return false;
      if (strategy !== "all" && run.strategyName !== strategy) return false;
      if (status !== "all" && run.status !== status) return false;
      if (timeframe !== "all" && run.timeframe !== timeframe) return false;
      if (needle.length === 0) return true;
      return (
        run.code.toLowerCase().includes(needle) ||
        run.strategyName.toLowerCase().includes(needle) ||
        run.poolLabel.toLowerCase().includes(needle)
      );
    });
  }, [runs, tab, pool, strategy, status, timeframe, query]);

  const stats = useMemo(() => aggregate(filtered), [filtered]);
  const buckets = useMemo(() => tradeReturnBuckets(filtered), [filtered]);
  const selected = runs.find((run) => run.id === selectedId) ?? null;

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, pages);
  const pageRows = filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  const activeFilters =
    (pool === "all" ? 0 : 1) +
    (strategy === "all" ? 0 : 1) +
    (status === "all" ? 0 : 1) +
    (timeframe === "all" ? 0 : 1);

  const curveRun = selected ?? filtered[0] ?? runs[0] ?? null;

  return (
    <div className="space-y-4">
      <PageHeader title="Runs" subtitle="All your backtest simulations, results and analysis" />

      <div className="grid gap-4 3xl:grid-cols-[minmax(0,1fr)_387px]">
        <div className="min-w-0 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Tabs
              items={[
                { id: "all", label: "All runs", badge: runs.length },
                { id: "completed", label: "Completed" },
                { id: "running", label: "Running" },
                { id: "failed", label: "Failed" },
                { id: "comparison", label: "Comparison" },
              ]}
              value={tab}
              onChange={(value) => { setTab(value as Tab); setPage(1); }}
            />
            <Link href="/lab">
              <PrimaryButton>
                <HugeiconsIcon icon={PlusSignIcon} size={15} strokeWidth={2} />
                New run
              </PrimaryButton>
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 3xl:grid-cols-8">
            <StatCard icon={Layers01Icon} label="Total runs" value={String(stats.total)} />
            <StatCard icon={CheckmarkCircle02Icon} label="Completed" value={String(stats.completed)} />
            <StatCard icon={Loading03Icon} label="Running" value={String(stats.running)} />
            <StatCard icon={Alert02Icon} label="Failed" value={String(stats.failed)} tone="neg" />
            <StatCard
              icon={TrendingUpIcon}
              label="Best return"
              value={stats.best === null ? "n/a" : formatPercent(stats.best)}
              tone="pos"
            />
            <StatCard
              icon={ArrowDownRight01Icon}
              label="Worst return"
              value={stats.worst === null ? "n/a" : formatPercent(stats.worst)}
              tone="neg"
            />
            <StatCard
              icon={ChartLineIcon}
              label="Avg. return"
              value={stats.average === null ? "n/a" : formatPercent(stats.average)}
              tone="pos"
            />
            <StatCard
              icon={Target01Icon}
              label="Win rate (avg)"
              value={stats.winRate === null ? "n/a" : formatPercent(stats.winRate, 1, false)}
            />
          </div>

          {tab === "comparison" ? (
            <Card padded={false}>
              <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
                <div>
                  <h2 className="text-[14px] font-medium text-ink">Side by side</h2>
                  <p className="mt-0.5 text-[11.5px] text-muted">
                    Every stored run on the same figures. Equity overlays need runs that share a universe,
                    so they are not drawn here.
                  </p>
                </div>
                <Pill tone="neutral">{filtered.length} runs</Pill>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px] border-collapse text-[12px]">
                  <thead>
                    <tr className="text-left text-[11px] text-faint">
                      <th className="px-4 py-2 font-medium">Run</th>
                      <th className="px-3 py-2 font-medium">Strategy</th>
                      <th className="px-3 py-2 font-medium">Pool</th>
                      <th className="px-3 py-2 text-right font-medium">Return</th>
                      <th className="px-3 py-2 text-right font-medium">Max DD</th>
                      <th className="px-3 py-2 text-right font-medium">Profit factor</th>
                      <th className="px-3 py-2 text-right font-medium">Trades</th>
                      <th className="px-3 py-2 text-right font-medium">Out of sample</th>
                      <th className="px-4 py-2 text-right font-medium">Anchored</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((run) => (
                      <tr
                        key={run.id}
                        className="border-t border-line/70 hover:bg-surface-2"
                      >
                        <td className="tnum px-4 py-2 text-muted">#{run.code}</td>
                        <td className="max-w-[190px] truncate px-3 py-2 text-ink">{run.strategyName}</td>
                        <td className="px-3 py-2 text-muted">{run.poolLabel}</td>
                        <td className={`tnum px-3 py-2 text-right ${returnClass(run.totalReturn)}`}>
                          {formatPercent(run.totalReturn)}
                        </td>
                        <td className="tnum px-3 py-2 text-right text-neg">{formatPercent(run.maxDrawdown)}</td>
                        <td className="tnum px-3 py-2 text-right text-muted">{formatRatio(run.profitFactor)}</td>
                        <td className="tnum px-3 py-2 text-right text-muted">{run.trades}</td>
                        <td
                          className={`tnum px-3 py-2 text-right ${
                            run.outOfSampleReturn === null
                              ? "text-faint"
                              : run.outOfSampleReturn >= 0
                                ? "text-pos"
                                : "text-neg"
                          }`}
                        >
                          {run.outOfSampleReturn === null ? "n/a" : formatPercent(run.outOfSampleReturn)}
                        </td>
                        <td className="px-4 py-2 text-right">
                          {run.anchored ? (
                            <Pill tone="accent">Anchored</Pill>
                          ) : (
                            <span className="text-[11px] text-faint">No</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ) : (
            <>
              <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_340px]">
                <Card>
                  <CardHeader
                    title={
                      <>
                        Performance overview
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                    hint={
                      curveRun === null
                        ? "No run to plot"
                        : `Equity of #${curveRun.code} · ${curveRun.strategyName}`
                    }
                    action={
                      <div className="flex items-center gap-2">
                        <Select
                          label="Run"
                          value={curveRun?.id ?? ""}
                          onChange={(value) => setSelectedId(value)}
                          options={runs.map((run) => ({ value: run.id, label: `#${run.code}` }))}
                          className="w-[104px]"
                        />
                        <Pill tone="neutral">All time</Pill>
                      </div>
                    }
                  />
                  <div className="mt-3">
                    {curveRun === null ? (
                      <EmptyState title="No runs yet" body="Run a backtest to see an equity curve here." />
                    ) : (
                      <AreaChart
                        points={equitySeriesFor(curveRun)}
                        height={196}
                        formatValue={formatUsd}
                        formatTick={(value) => `${(value / 1000).toFixed(1)}K`}
                        formatTime={shortDay}
                        bands={bandsFor(curveRun)}
                        tickCount={5}
                        className="chart-in"
                      />
                    )}
                  </div>
                </Card>

                <Card>
                  <CardHeader
                    title={
                      <>
                        Return distribution
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                    hint={`${stats.totalTrades} trades across ${filtered.length} runs`}
                  />
                  <div className="mt-3 flex items-center gap-3">
                    <div className="min-w-0 flex-1">
                      <Histogram buckets={buckets} height={128} formatCount={(value) => String(value)} />
                    </div>
                    <div className="shrink-0">
                      <Donut
                        segments={[
                          {
                            value: stats.winRate ?? 0,
                            colour: "#a9ef4a",
                            label: "Wins",
                          },
                          {
                            value: 1 - (stats.winRate ?? 0),
                            colour: "#16301f",
                            label: "Losses",
                          },
                        ]}
                        label={stats.winRate === null ? "n/a" : `${(stats.winRate * 100).toFixed(1)}%`}
                        caption="Win rate"
                        size={104}
                      />
                    </div>
                  </div>
                </Card>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <SearchField
                  value={query}
                  onChange={(value) => { setQuery(value); setPage(1); }}
                  placeholder="Search runs, strategies or pools"
                  label="Search runs"
                  className="w-full sm:w-[280px]"
                />
                <Select
                  label="Pool"
                  value={pool}
                  onChange={(value) => { setPool(value); setPage(1); }}
                  options={[{ value: "all", label: "Pool: All" }, ...poolOptions.map((value) => ({ value, label: value }))]}
                  className="w-[150px]"
                />
                <Select
                  label="Strategy"
                  value={strategy}
                  onChange={(value) => { setStrategy(value); setPage(1); }}
                  options={[
                    { value: "all", label: "Strategy: All" },
                    ...strategyOptions.map((value) => ({ value, label: value })),
                  ]}
                  className="w-[176px]"
                />
                <Select
                  label="Status"
                  value={status}
                  onChange={(value) => { setStatus(value); setPage(1); }}
                  options={[
                    { value: "all", label: "Status: All" },
                    { value: "succeeded", label: "Completed" },
                    { value: "running", label: "Running" },
                    { value: "queued", label: "Queued" },
                    { value: "failed", label: "Failed" },
                  ]}
                  className="w-[148px]"
                />
                <Select
                  label="Timeframe"
                  value={timeframe}
                  onChange={(value) => { setTimeframe(value); setPage(1); }}
                  options={[
                    { value: "all", label: "Timeframe: All" },
                    ...timeframeOptions.map((value) => ({ value, label: value })),
                  ]}
                  className="w-[160px]"
                />
                {activeFilters > 0 || query.length > 0 ? (
                  <button
                    type="button"
                    onClick={() => {
                      setPool("all");
                      setStrategy("all");
                      setStatus("all");
                      setTimeframe("all");
                      setQuery("");
                      setPage(1);
                    }}
                    className="text-[12px] text-muted hover:text-ink"
                  >
                    Clear
                  </button>
                ) : null}
                <span className="ml-auto text-[11px] text-faint">
                  {checked.size > 0 ? `${checked.size} selected` : `${filtered.length} of ${runs.length} runs`}
                </span>
              </div>

              <Card padded={false}>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[980px] border-collapse text-[12px]">
                    <thead>
                      <tr className="border-b border-line text-left text-[11px] text-faint">
                        <th className="w-9 px-3 py-2">
                          <input
                            type="checkbox"
                            aria-label="Select every run on this page"
                            checked={pageRows.length > 0 && pageRows.every((run) => checked.has(run.id))}
                            onChange={(event) => {
                              const next = new Set(checked);
                              for (const run of pageRows) {
                                if (event.target.checked) next.add(run.id);
                                else next.delete(run.id);
                              }
                              setChecked(next);
                            }}
                            className="h-3.5 w-3.5 accent-[#a9ef4a]"
                          />
                        </th>
                        <th className="px-2 py-2 font-medium">Run ID</th>
                        <th className="px-2 py-2 font-medium">Strategy</th>
                        <th className="px-2 py-2 font-medium">Pool / Market</th>
                        <th className="px-2 py-2 font-medium">Timeframe</th>
                        <th className="px-2 py-2 text-right font-medium">Return</th>
                        <th className="px-2 py-2 text-right font-medium">Max DD</th>
                        <th className="px-2 py-2 text-right font-medium">Trades</th>
                        <th className="px-2 py-2 text-right font-medium">Win rate</th>
                        <th className="px-2 py-2 font-medium">Status</th>
                        <th className="px-2 py-2 font-medium">Run at</th>
                        <th className="sticky right-0 w-9 bg-inherit px-2 py-2 shadow-[inset_1px_0_0_var(--border)]" />
                      </tr>
                    </thead>
                    <tbody>
                      {pageRows.map((run) => {
                        const isSelected = run.id === selectedId;
                        return (
                          <tr
                            key={run.id}
                            onClick={() => selectRun(run.id)}
                            className={[
                              "cursor-pointer border-b border-line/60 transition-colors last:border-0",
                              isSelected ? "bg-accent-soft" : "hover:bg-surface-2",
                            ].join(" ")}
                          >
                            <td className="px-3 py-2" onClick={(event) => event.stopPropagation()}>
                              <input
                                type="checkbox"
                                aria-label={`Select run ${run.code}`}
                                checked={checked.has(run.id)}
                                onChange={(event) => {
                                  const next = new Set(checked);
                                  if (event.target.checked) next.add(run.id);
                                  else next.delete(run.id);
                                  setChecked(next);
                                }}
                                className="h-3.5 w-3.5 accent-[#a9ef4a]"
                              />
                            </td>
                            <td className="tnum whitespace-nowrap px-2 py-2 text-muted">#{run.code}</td>
                            <td className="max-w-[210px] px-2 py-2">
                              <span className="flex items-center gap-1.5">
                                <span className="truncate text-ink" title={run.strategyName}>
                                  {run.strategyName}
                                </span>
                                <span className="shrink-0 text-[10px] text-faint">v{run.strategyVersion}</span>
                              </span>
                            </td>
                            <td className="whitespace-nowrap px-2 py-2">
                              <span className="flex items-center gap-1.5">
                                <TokenPair base={run.baseSymbol} quote={run.quoteSymbol} size={12} />
                                <span className="text-muted">{run.poolLabel}</span>
                              </span>
                            </td>
                            <td className="px-2 py-2 text-muted">{run.timeframe}</td>
                            <td className={`tnum px-2 py-2 text-right ${returnClass(run.totalReturn)}`}>
                              {formatPercent(run.totalReturn)}
                            </td>
                            <td className="tnum px-2 py-2 text-right text-neg">{formatPercent(run.maxDrawdown)}</td>
                            <td className="tnum px-2 py-2 text-right text-muted">{run.trades}</td>
                            <td className="tnum px-2 py-2 text-right text-muted">
                              {run.winRate === null ? "n/a" : formatPercent(run.winRate, 1, false)}
                            </td>
                            <td className="px-2 py-2">
                              <Pill tone={STATUS_TONE[run.status]}>
                                <Dot
                                  tone={
                                    run.status === "failed"
                                      ? "neg"
                                      : run.status === "succeeded"
                                        ? "pos"
                                        : run.status === "running"
                                          ? "accent"
                                          : "warn"
                                  }
                                />
                                {statusLabel(run.status)}
                              </Pill>
                            </td>
                            <td className="tnum whitespace-nowrap px-2 py-2 text-faint">
                              {formatShortTimestamp(run.createdAt)}
                            </td>
                            <td
                              className="sticky right-0 bg-inherit px-2 py-2 shadow-[inset_1px_0_0_var(--border)]"
                              onClick={(event) => event.stopPropagation()}
                            >
                              <Menu
                                label={`Actions for run ${run.code}`}
                                items={[
                                  {
                                    label: "View details",
                                    icon: FileChartLineIcon,
                                    onSelect: () => {
                                      selectRun(run.id);
                                      setDrawerOpen(true);
                                    },
                                  },
                                  {
                                    label: "Open report",
                                    onSelect: () => {
                                      router.push(`/reports?run=${encodeURIComponent(run.id)}`);
                                    },
                                  },
                                  {
                                    label: "Copy run ID",
                                    icon: Copy01Icon,
                                    onSelect: () => {
                                      void navigator.clipboard.writeText(run.id);
                                      setToast("Run ID copied");
                                    },
                                  },
                                  {
                                    label: "Copy result hash",
                                    icon: Copy01Icon,
                                    onSelect: () => {
                                      void navigator.clipboard.writeText(run.resultHash);
                                      setToast("Result hash copied");
                                    },
                                  },
                                  {
                                    label: "Export run JSON",
                                    icon: Download01Icon,
                                    onSelect: () => exportRunFile(run.id, "json"),
                                  },
                                  {
                                    label: "Export trades CSV",
                                    icon: Download01Icon,
                                    onSelect: () => exportRunFile(run.id, "csv"),
                                  },
                                  {
                                    label: "Anchor on Solana",
                                    icon: Download01Icon,
                                    disabled: true,
                                    hint: "Wallet sign-in is not wired in this build.",
                                    onSelect: () => undefined,
                                  },
                                ]}
                              />
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {pageRows.length === 0 ? (
                  <div className="px-4 py-6">
                    <EmptyState
                      title="No runs match these filters"
                      body="Widen the status, pool or timeframe filter, or clear the search."
                      action={
                        <GhostButton
                          onClick={() => {
                            setPool("all");
                            setStrategy("all");
                            setStatus("all");
                            setTimeframe("all");
                            setQuery("");
                            setPage(1);
                          }}
                        >
                          Clear filters
                        </GhostButton>
                      }
                    />
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-2.5">
                  <p className="text-[11px] text-faint">
                    Showing {(currentPage - 1) * pageSize + 1}–
                    {Math.min(currentPage * pageSize, filtered.length)} of {filtered.length} runs
                  </p>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      aria-label="Previous page"
                      disabled={currentPage === 1}
                      onClick={() => setPage((value) => Math.max(1, value - 1))}
                      className="grid h-7 w-7 place-items-center rounded-md border border-line text-muted disabled:opacity-40 hover:border-line-strong hover:text-ink"
                    >
                      ‹
                    </button>
                    {Array.from({ length: Math.min(5, pages) }, (_, index) => index + 1).map((number) => (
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
                    {pages > 5 ? <span className="px-1 text-[11px] text-faint">…</span> : null}
                    <button
                      type="button"
                      aria-label="Next page"
                      disabled={currentPage === pages}
                      onClick={() => setPage((value) => Math.min(pages, value + 1))}
                      className="grid h-7 w-7 place-items-center rounded-md border border-line text-muted disabled:opacity-40 hover:border-line-strong hover:text-ink"
                    >
                      ›
                    </button>
                  </div>
                </div>
              </Card>

              {mode === "fixtures" ? (
                <p className="text-[10.5px] leading-4 text-faint">
                  Fixture mode: these runs are stored sample results, replayed from the local fixture set.
                  Every figure is produced by the engine, none is entered by hand.
                </p>
              ) : null}
            </>
          )}
        </div>

        <aside className="hidden max-w-[520px] xl:block">
          <div className="sticky top-4">
            <RunRail
              run={selected}
              onClose={() => setSelectedId(null)}
              onCompare={() => setTab("comparison")}
              onToast={setToast}
            />
          </div>
        </aside>
      </div>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title="Run detail"
        description={
          selected === null ? undefined : `${selected.strategyName} · ${selected.poolLabel}`
        }
      >
        <RunRail
          run={selected}
          onClose={() => setDrawerOpen(false)}
          onCompare={() => {
            setTab("comparison");
            setDrawerOpen(false);
          }}
          onToast={setToast}
          showClose={false}
        />
      </Drawer>

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
