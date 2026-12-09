"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import {
  Alert02Icon,
  ArrowDownRight01Icon,
  ArrowUpRight01Icon,
  Calendar03Icon,
  ChartLineIcon,
  Coins01Icon,
  Copy01Icon,
  Download01Icon,
  FileChartLineIcon,
  InformationCircleIcon,
  Layers01Icon,
  Link01Icon,
  Note01Icon,
  Shield01Icon,
  Target01Icon,
  TrendingUpIcon,
  ZapIcon,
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
  Select,
  StatCard,
  Tabs,
  Toast,
} from "@/components/ui/kit";
import { Dialog } from "@/components/ui/overlay";
import { ReplayLink } from "@/components/replay/replay-link";
import { TokenPair } from "@/components/ui/token-icon";
import {
  formatDate,
  formatPercent,
  formatRatio,
  formatShortTimestamp,
  formatUsd,
  humanise,
  shortHash,
  titleCase,
} from "@/lib/format";
import { groupStrategies } from "@/lib/view/runs";
import {
  aggregate,
  equitySeriesFor,
  flatSeries,
  tradeReturnBuckets,
  type RunView,
} from "@/lib/view/runs";

type Tab = "performance" | "comparison" | "runs" | "risk" | "exports";
type Range = "all" | "30" | "7";

function shortDay(seconds: number): string {
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(
    new Date(seconds * 1000),
  );
}

function returnClass(value: number): string {
  if (value > 0) return "text-pos";
  if (value < 0) return "text-neg";
  return "text-muted";
}

function bandsFor(run: RunView): { start: number; end: number; label: string }[] {
  return run.splits
    .filter((split) => split.startTs > 0 && split.endTs > split.startTs)
    .map((split) => ({ start: split.startTs, end: split.endTs, label: titleCase(humanise(split.name)) }));
}

function csvFor(runs: readonly RunView[]): string {
  const header = [
    "run_id",
    "code",
    "strategy",
    "version",
    "pool",
    "timeframe",
    "direction",
    "leverage",
    "total_return",
    "max_drawdown",
    "trades",
    "win_rate",
    "profit_factor",
    "ending_equity",
    "out_of_sample_return",
    "liquidations",
    "net_funding_usd",
    "status",
    "created_at",
    "result_hash",
  ].join(",");

  const rows = runs.map((run) =>
    [
      run.id,
      run.code,
      `"${run.strategyName.replace(/"/g, '""')}"`,
      run.strategyVersion,
      `"${run.poolLabel}"`,
      run.timeframe,
      run.direction,
      String(run.leverage),
      run.totalReturn.toFixed(6),
      run.maxDrawdown.toFixed(6),
      String(run.trades),
      run.winRate === null ? "" : run.winRate.toFixed(6),
      run.profitFactor === null ? "" : run.profitFactor.toFixed(6),
      run.endingEquity.toFixed(2),
      run.outOfSampleReturn === null ? "" : run.outOfSampleReturn.toFixed(6),
      String(run.liquidations),
      run.netFunding.toFixed(2),
      run.status,
      String(run.createdAt),
      run.resultHash,
    ].join(","),
  );

  return [header, ...rows].join("\n");
}

function Insight({
  icon,
  tone,
  title,
  body,
}: {
  icon: React.ComponentProps<typeof HugeiconsIcon>["icon"];
  tone: "pos" | "neg" | "warn";
  title: string;
  body: string;
}) {
  const shell =
    tone === "pos" ? "bg-pos/12 text-pos" : tone === "neg" ? "bg-neg/12 text-neg" : "bg-warn/12 text-warn";
  return (
    <div className="flex gap-2.5">
      <span aria-hidden className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full ${shell}`}>
        <HugeiconsIcon icon={icon} size={14} />
      </span>
      <div className="min-w-0">
        <p className="text-[12px] font-medium text-ink">{title}</p>
        <p className="mt-0.5 text-[11px] leading-4 text-muted">{body}</p>
      </div>
    </div>
  );
}

function ExportOption({
  title,
  body,
  disabled = false,
  onSelect,
}: {
  title: string;
  body: string;
  disabled?: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onSelect}
      className={[
        "flex w-full items-center justify-between gap-3 rounded-panel border border-line bg-surface-2 px-3 py-2.5 text-left transition-colors",
        disabled ? "cursor-not-allowed opacity-45" : "hover:border-line-strong hover:bg-surface-3",
      ].join(" ")}
    >
      <span className="min-w-0">
        <span className="block text-[12.5px] font-medium text-ink">{title}</span>
        <span className="mt-0.5 block text-[11px] leading-4 text-faint">{body}</span>
      </span>
      <HugeiconsIcon
        icon={Download01Icon}
        size={15}
        className={disabled ? "shrink-0 text-faint" : "shrink-0 text-accent"}
      />
    </button>
  );
}

export function ReportsScreen({
  runs,
  mode,
  initialRunId,
}: {
  runs: RunView[];
  mode: "fixtures" | "live";
  initialRunId: string | null;
}) {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("performance");
  const [range, setRange] = useState<Range>("all");
  const [selectedId, setSelectedId] = useState<string | null>(
    initialRunId !== null && runs.some((run) => run.id === initialRunId)
      ? initialRunId
      : (runs[0]?.id ?? null),
  );
  const [toast, setToast] = useState<string | null>(null);
  const [exportOpen, setExportOpen] = useState(false);

  const filtered = useMemo(() => {
    if (range === "all") return runs;
    const newest = runs.reduce((latest, run) => Math.max(latest, run.createdAt), 0);
    const window = (range === "30" ? 30 : 7) * 86_400;
    return runs.filter((run) => newest - run.createdAt <= window);
  }, [runs, range]);

  const stats = useMemo(() => aggregate(filtered), [filtered]);
  const groups = useMemo(() => groupStrategies(filtered), [filtered]);
  const buckets = useMemo(() => tradeReturnBuckets(filtered), [filtered]);

  const selected = filtered.find((run) => run.id === selectedId) ?? filtered[0] ?? null;
  const curve = selected ?? null;

  const wins = stats.winRate === null ? null : Math.round(stats.totalTrades * stats.winRate);
  const losses = wins === null ? null : stats.totalTrades - wins;

  const worstDrawdown = filtered.reduce<RunView | null>(
    (worst, run) => (worst === null || run.maxDrawdown > worst.maxDrawdown ? run : worst),
    null,
  );

  const outOfSample = selected?.outOfSampleReturn ?? null;
  const trainReturn = selected?.splits.find((split) => split.name === "train")?.totalReturn ?? null;

  function download() {
    const csv = csvFor(filtered);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `strategy-lab-runs-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    setToast(`Exported ${filtered.length} runs as CSV`);
  }

  function exportStored(runId: string, format: "json" | "csv") {
    const anchor = document.createElement("a");
    anchor.href = `/api/runs/${encodeURIComponent(runId)}/export?format=${format}`;
    anchor.download = "";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    setToast(
      format === "json"
        ? "Downloading the stored run as JSON"
        : "Downloading the stored trades as CSV",
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Reports"
        subtitle="In-depth performance analysis, comparisons and research reports"
      />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_310px]">
        <div className="min-w-0 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Tabs
              items={[
                { id: "performance", label: "Performance" },
                { id: "comparison", label: "Strategy comparison" },
                { id: "runs", label: "Run analysis" },
                { id: "risk", label: "Risk & robustness" },
                { id: "exports", label: "Exported reports" },
              ]}
              value={tab}
              onChange={(value) => setTab(value as Tab)}
            />
            <div className="flex items-center gap-1.5 rounded-[9px] border border-line bg-surface pl-2.5">
              <span className="text-faint" aria-hidden>
                <HugeiconsIcon icon={Calendar03Icon} size={14} />
              </span>
              <Select
                label="Period"
                value={range}
                onChange={(value) => setRange(value as Range)}
                options={[
                  { value: "all", label: "All stored runs" },
                  { value: "30", label: "Last 30 days" },
                  { value: "7", label: "Last 7 days" },
                ]}
                className="w-[156px] border-0 bg-transparent"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 3xl:grid-cols-7">
            <StatCard
              icon={TrendingUpIcon}
              label="Total return (avg)"
              value={stats.average === null ? "n/a" : formatPercent(stats.average)}
              tone="pos"
            />
            <StatCard
              icon={Coins01Icon}
              label="Ending equity"
              value={selected === null ? "n/a" : formatUsd(selected.endingEquity)}
            />
            <StatCard
              icon={ArrowDownRight01Icon}
              label="Max drawdown"
              value={stats.worst === null ? "n/a" : formatPercent(-Math.abs(worstDrawdown?.maxDrawdown ?? 0))}
              tone="neg"
            />
            <StatCard
              icon={Shield01Icon}
              label="Profit factor (avg)"
              value={formatRatio(stats.profitFactor)}
            />
            <StatCard
              icon={Target01Icon}
              label="Win rate"
              value={stats.winRate === null ? "n/a" : formatPercent(stats.winRate, 1, false)}
            />
            <StatCard icon={Layers01Icon} label="Trades" value={String(stats.totalTrades)} />
            <StatCard
              icon={ZapIcon}
              label="Net funding"
              value={formatUsd(stats.netFunding)}
              tone={stats.netFunding < 0 ? "neg" : "pos"}
            />
          </div>

          {filtered.length === 0 ? (
            <Card>
              <EmptyState
                title="No runs in this period"
                body="Every stored run is older than the selected window. Switch the period to all stored runs."
                action={<GhostButton onClick={() => setRange("all")}>Show all runs</GhostButton>}
              />
            </Card>
          ) : null}

          {filtered.length > 0 && tab === "performance" ? (
            <>
              <div className="grid gap-3 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
                <Card>
                  <CardHeader
                    title={
                      <>
                        Equity curve
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                    hint={curve === null ? "No run" : `#${curve.code} · ${curve.strategyName}`}
                    action={
                      <Select
                        label="Run"
                        value={curve?.id ?? ""}
                        onChange={(value) => setSelectedId(value)}
                        options={filtered.map((run) => ({ value: run.id, label: `#${run.code}` }))}
                        className="w-[104px]"
                      />
                    }
                  />
                  <div className="mt-3">
                    {curve === null ? (
                      <EmptyState title="No run to plot" body="Run a backtest to see an equity curve." />
                    ) : (
                      <AreaChart
                        points={equitySeriesFor(curve)}
                        compare={flatSeries(equitySeriesFor(curve), curve.initialEquity)}
                        compareLabel="Starting equity"
                        seriesLabel="Equity"
                        height={214}
                        formatValue={formatUsd}
                        formatTick={(value) => `${(value / 1000).toFixed(1)}K`}
                        formatTime={shortDay}
                        bands={bandsFor(curve)}
                        tickCount={6}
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
                    hint={`${stats.totalTrades} trades`}
                  />
                  <div className="mt-4 flex items-center gap-3">
                    <div className="min-w-0 flex-1">
                      <Histogram buckets={buckets} height={168} formatCount={(value) => String(value)} />
                    </div>
                    <Donut
                      segments={[
                        { value: stats.winRate ?? 0, colour: "#a9ef4a", label: "Wins" },
                        { value: 1 - (stats.winRate ?? 0), colour: "#22452f", label: "Losses" },
                      ]}
                      label={stats.winRate === null ? "n/a" : `${(stats.winRate * 100).toFixed(1)}%`}
                      caption="Winning trades"
                      size={116}
                    />
                  </div>
                </Card>
              </div>

              <div className="grid gap-3 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)_minmax(0,1fr)]">
                <Card>
                  <CardHeader
                    title={
                      <>
                        Performance by strategy
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                  />
                  <ul className="mt-3 space-y-2.5">
                    {groups.map((group) => {
                      const scale =
                        Math.max(...groups.map((item) => Math.abs(item.bestReturn)), 0.0001) || 1;
                      const width = Math.max(4, Math.min(100, (Math.abs(group.bestReturn) / scale) * 100));
                      return (
                        <li key={group.hash} className="flex items-center gap-2">
                          <span className="w-[124px] shrink-0 truncate text-[11.5px] text-muted" title={group.name}>
                            {group.name}
                          </span>
                          <span className="relative h-2.5 min-w-0 flex-1 overflow-hidden rounded-full bg-surface-3">
                            <span
                              className={`absolute inset-y-0 left-0 rounded-full ${group.bestReturn >= 0 ? "bg-accent" : "bg-neg"}`}
                              style={{ width: `${width}%` }}
                            />
                          </span>
                          <span className={`tnum w-[62px] shrink-0 text-right text-[11.5px] ${returnClass(group.bestReturn)}`}>
                            {formatPercent(group.bestReturn)}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </Card>

                <Card>
                  <CardHeader
                    title={
                      <>
                        Risk metrics
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                  />
                  <dl className="mt-3 divide-y divide-line/70">
                    {[
                      { label: "Max drawdown", value: formatPercent(-Math.abs(worstDrawdown?.maxDrawdown ?? 0)), tone: "neg" },
                      {
                        label: "Avg. trade return",
                        value:
                          selected === null || selected.expectedPayoff === null || selected.initialEquity === 0
                            ? "n/a"
                            : formatPercent(selected.expectedPayoff / selected.initialEquity),
                        tone: "ink",
                      },
                      { label: "Liquidations", value: String(stats.liquidations), tone: stats.liquidations > 0 ? "neg" : "ink" },
                      { label: "Net funding", value: formatUsd(stats.netFunding), tone: stats.netFunding < 0 ? "neg" : "pos" },
                      {
                        label: "Time in market",
                        value:
                          selected === null || selected.bars === 0
                            ? "n/a"
                            : formatPercent(
                                selected.splits.reduce((total, split) => total + split.trades, 0) === 0
                                  ? 0
                                  : Math.min(1, (selected.trades * 12) / Math.max(1, selected.bars)),
                                1,
                                false,
                              ),
                        tone: "ink",
                      },
                      { label: "Anchored runs", value: `${stats.anchored} of ${stats.total}`, tone: "ink" },
                    ].map((row) => (
                      <div key={row.label} className="flex items-center justify-between gap-3 py-2">
                        <dt className="text-[11.5px] text-faint">{row.label}</dt>
                        <dd
                          className={`tnum text-[12px] ${
                            row.tone === "neg" ? "text-neg" : row.tone === "pos" ? "text-pos" : "text-ink"
                          }`}
                        >
                          {row.value}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="mt-2 text-[10px] leading-4 text-faint">
                    Sharpe, Sortino and Calmar are not stored by the engine, so they are not shown.
                  </p>
                </Card>

                <Card>
                  <CardHeader
                    title={
                      <>
                        Trade outcomes
                        <span className="text-faint" aria-hidden>
                          <HugeiconsIcon icon={InformationCircleIcon} size={13} />
                        </span>
                      </>
                    }
                  />
                  <div className="mt-3 flex items-center gap-4">
                    <Donut
                      segments={[
                        { value: wins ?? 0, colour: "#a9ef4a", label: "Wins" },
                        { value: losses ?? 0, colour: "#ff6172", label: "Losses" },
                      ]}
                      label={String(stats.totalTrades)}
                      caption="Trades"
                      size={124}
                    />
                    <ul className="min-w-0 flex-1 space-y-2">
                      <li className="flex items-center justify-between gap-2 text-[11.5px]">
                        <span className="flex items-center gap-1.5 text-muted">
                          <span aria-hidden className="h-2 w-2 rounded-sm bg-accent" />
                          Wins ({wins ?? 0})
                        </span>
                        <span className="tnum text-ink">
                          {wins === null ? "n/a" : formatPercent(wins / Math.max(1, stats.totalTrades), 1, false)}
                        </span>
                      </li>
                      <li className="flex items-center justify-between gap-2 text-[11.5px]">
                        <span className="flex items-center gap-1.5 text-muted">
                          <span aria-hidden className="h-2 w-2 rounded-sm bg-neg" />
                          Losses ({losses ?? 0})
                        </span>
                        <span className="tnum text-ink">
                          {losses === null ? "n/a" : formatPercent(losses / Math.max(1, stats.totalTrades), 1, false)}
                        </span>
                      </li>
                      <li className="flex items-center justify-between gap-2 border-t border-line/70 pt-2 text-[11.5px]">
                        <span className="text-muted">Profit factor</span>
                        <span className="tnum text-ink">{formatRatio(stats.profitFactor)}</span>
                      </li>
                      <li className="flex items-center justify-between gap-2 text-[11.5px]">
                        <span className="text-muted">Expect. payoff</span>
                        <span className="tnum text-ink">
                          {selected === null || selected.expectedPayoff === null
                            ? "n/a"
                            : formatUsd(selected.expectedPayoff)}
                        </span>
                      </li>
                    </ul>
                  </div>
                </Card>
              </div>

              <Card padded={false}>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5">
                  <Tabs
                    size="sm"
                    items={[
                      { id: "performance", label: "Runs", badge: filtered.length },
                      { id: "comparison", label: "Trade log" },
                      { id: "runs", label: "Drawdown periods" },
                      { id: "risk", label: "Cost breakdown" },
                    ]}
                    value="performance"
                    onChange={(value) => setTab(value as Tab)}
                  />
                  <button
                    type="button"
                    onClick={download}
                    className="inline-flex items-center gap-1.5 text-[11.5px] text-accent hover:underline"
                  >
                    <HugeiconsIcon icon={Download01Icon} size={13} />
                    Export CSV
                  </button>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[820px] border-collapse text-[12px]">
                    <thead>
                      <tr className="border-b border-line text-left text-[11px] text-faint">
                        <th className="w-8 px-3 py-2 font-medium">#</th>
                        <th className="px-2 py-2 font-medium">Run ID</th>
                        <th className="px-2 py-2 font-medium">Strategy</th>
                        <th className="px-2 py-2 font-medium">Market</th>
                        <th className="px-2 py-2 text-right font-medium">Return</th>
                        <th className="px-2 py-2 text-right font-medium">Max DD</th>
                        <th className="px-2 py-2 text-right font-medium">Trades</th>
                        <th className="px-2 py-2 text-right font-medium">Win rate</th>
                        <th className="px-2 py-2 font-medium">Created at</th>
                        <th className="w-8 px-2 py-2" />
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((run, index) => (
                        <tr
                          key={run.id}
                          onClick={() => setSelectedId(run.id)}
                          className={[
                            "cursor-pointer border-b border-line/60 transition-colors last:border-0",
                            run.id === selected?.id ? "bg-accent-soft" : "hover:bg-surface-2",
                          ].join(" ")}
                        >
                          <td className="tnum px-3 py-2 text-faint">{index + 1}</td>
                          <td className="tnum px-2 py-2 text-muted">#{run.code}</td>
                          <td className="max-w-[190px] truncate px-2 py-2 text-ink">{run.strategyName}</td>
                          <td className="px-2 py-2 text-muted">
                            <span className="flex items-center gap-1.5">
                              <TokenPair base={run.baseSymbol} quote={run.quoteSymbol} size={12} />
                              <span className="truncate">{run.poolLabel}</span>
                            </span>
                          </td>
                          <td className={`tnum px-2 py-2 text-right ${returnClass(run.totalReturn)}`}>
                            {formatPercent(run.totalReturn)}
                          </td>
                          <td className="tnum px-2 py-2 text-right text-neg">{formatPercent(-Math.abs(run.maxDrawdown))}</td>
                          <td className="tnum px-2 py-2 text-right text-muted">{run.trades}</td>
                          <td className="tnum px-2 py-2 text-right text-muted">
                            {run.winRate === null ? "n/a" : formatPercent(run.winRate, 1, false)}
                          </td>
                          <td className="tnum px-2 py-2 text-faint">{formatShortTimestamp(run.createdAt)}</td>
                          <td className="px-2 py-2" onClick={(event) => event.stopPropagation()}>
                            <Menu
                              label={`Actions for run ${run.code}`}
                              items={[
                                {
                                  label: "Copy result hash",
                                  icon: Copy01Icon,
                                  onSelect: () => {
                                    void navigator.clipboard.writeText(run.resultHash);
                                    setToast("Result hash copied");
                                  },
                                },
                                {
                                  label: "Open in Runs",
                                  icon: Link01Icon,
                                  onSelect: () => {
                                    router.push("/runs");
                                  },
                                },
                                {
                                  label: "Historical replay",
                                  disabled: run.status !== "succeeded",
                                  onSelect: () => router.push(`/runs/${encodeURIComponent(run.id)}/replay`),
                                },
                              ]}
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </>
          ) : null}

          {filtered.length > 0 && tab === "comparison" ? (
            <Card padded={false}>
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-[14px] font-medium text-ink">Strategy comparison</h2>
                <p className="mt-0.5 text-[11.5px] text-muted">
                  Every stored strategy, best run first. A strategy with one run has no spread to compare, so
                  the average equals its only result.
                </p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px] border-collapse text-[12px]">
                  <thead>
                    <tr className="border-b border-line text-left text-[11px] text-faint">
                      <th className="px-4 py-2 font-medium">Strategy</th>
                      <th className="px-3 py-2 text-right font-medium">Runs</th>
                      <th className="px-3 py-2 text-right font-medium">Best</th>
                      <th className="px-3 py-2 text-right font-medium">Average</th>
                      <th className="px-3 py-2 text-right font-medium">Worst</th>
                      <th className="px-3 py-2 text-right font-medium">Trades</th>
                      <th className="px-3 py-2 text-right font-medium">Win rate</th>
                      <th className="px-4 py-2 text-right font-medium">Anchored</th>
                    </tr>
                  </thead>
                  <tbody>
                    {groups.map((group) => (
                      <tr key={group.hash} className="border-b border-line/60 last:border-0">
                        <td className="px-4 py-2.5">
                          <p className="text-ink">{group.name}</p>
                          <p className="text-[10.5px] text-faint">
                            {group.timeframe} · v{group.version} · {shortHash(group.hash, 10)}
                          </p>
                        </td>
                        <td className="tnum px-3 py-2.5 text-right text-muted">{group.runs.length}</td>
                        <td className={`tnum px-3 py-2.5 text-right ${returnClass(group.bestReturn)}`}>
                          {formatPercent(group.bestReturn)}
                        </td>
                        <td className={`tnum px-3 py-2.5 text-right ${returnClass(group.averageReturn)}`}>
                          {formatPercent(group.averageReturn)}
                        </td>
                        <td className={`tnum px-3 py-2.5 text-right ${returnClass(group.worstReturn)}`}>
                          {formatPercent(group.worstReturn)}
                        </td>
                        <td className="tnum px-3 py-2.5 text-right text-muted">{group.totalTrades}</td>
                        <td className="tnum px-3 py-2.5 text-right text-muted">
                          {group.averageWinRate === null ? "n/a" : formatPercent(group.averageWinRate, 1, false)}
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          {group.anchors > 0 ? <Pill tone="accent">Anchored</Pill> : <span className="text-[11px] text-faint">No</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ) : null}

          {filtered.length > 0 && tab === "runs" ? (
            <Card padded={false}>
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-[14px] font-medium text-ink">Run analysis</h2>
                <p className="mt-0.5 text-[11.5px] text-muted">
                  Splits are the engine&rsquo;s own train, validation and out-of-sample segments, in bar order.
                </p>
              </div>
              <div className="divide-y divide-line/60">
                {filtered.map((run) => (
                  <div key={run.id} className="px-4 py-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-[12.5px] text-ink">
                          <span className="tnum text-faint">#{run.code}</span> {run.strategyName}
                        </p>
                        <p className="text-[10.5px] text-faint">
                          {run.poolLabel} · {run.timeframe} · {run.bars} bars · engine {run.engineVersion}
                        </p>
                      </div>
                      <div className="flex items-center gap-3 text-[11.5px]">
                        <span className={`tnum ${returnClass(run.totalReturn)}`}>{formatPercent(run.totalReturn)}</span>
                        <span className="tnum text-neg">{formatPercent(-Math.abs(run.maxDrawdown))}</span>
                        <span className="tnum text-muted">{run.trades} trades</span>
                      </div>
                    </div>
                    <div className="mt-2 grid gap-2 sm:grid-cols-3">
                      {run.splits.map((split) => (
                        <div key={split.name} className="rounded-[9px] border border-line bg-surface-2 px-2.5 py-2">
                          <p className="text-[10px] text-faint">{titleCase(humanise(split.name))}</p>
                          <p className={`tnum mt-0.5 text-[12.5px] ${returnClass(split.totalReturn)}`}>
                            {formatPercent(split.totalReturn)}
                          </p>
                          <p className="text-[10px] text-faint">
                            {split.trades} trades · DD {formatPercent(-Math.abs(split.maxDrawdown))}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          ) : null}

          {filtered.length > 0 && tab === "risk" ? (
            <div className="space-y-3">
              <Card padded={false}>
                <div className="border-b border-line px-4 py-3">
                  <h2 className="text-[14px] font-medium text-ink">Risk events</h2>
                  <p className="mt-0.5 text-[11.5px] text-muted">
                    Every decision that changed an outcome. A run with no events never reached a limit.
                  </p>
                </div>
                {filtered.every((run) => run.riskEvents.length === 0) ? (
                  <div className="p-4">
                    <EmptyState
                      title="No risk limits were hit"
                      body="No stored run in this period halted, flattened or refused an order. The limits still applied to every bar."
                    />
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[780px] border-collapse text-[12px]">
                      <thead>
                        <tr className="border-b border-line text-left text-[11px] text-faint">
                          <th className="px-4 py-2 font-medium">Run</th>
                          <th className="px-3 py-2 font-medium">Rule</th>
                          <th className="px-3 py-2 text-right font-medium">Observed</th>
                          <th className="px-3 py-2 text-right font-medium">Limit</th>
                          <th className="px-3 py-2 font-medium">Action</th>
                          <th className="px-4 py-2 font-medium">When</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filtered.flatMap((run) =>
                          run.riskEvents.map((event) => (
                            <tr key={`${run.id}-${event.ts}-${event.rule}`} className="border-b border-line/60 last:border-0">
                              <td className="tnum px-4 py-2 text-muted">#{run.code}</td>
                              <td className="px-3 py-2 text-ink">{humanise(event.rule)}</td>
                              <td className="tnum px-3 py-2 text-right text-warn">{String(event.observed ?? "n/a")}</td>
                              <td className="tnum px-3 py-2 text-right text-muted">{String(event.limit ?? "n/a")}</td>
                              <td className="px-3 py-2">
                                <Pill tone={event.action === "flatten" ? "neg" : "warn"}>{humanise(event.action)}</Pill>
                              </td>
                              <td className="tnum px-4 py-2 text-faint">{formatShortTimestamp(event.ts)}</td>
                            </tr>
                          )),
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>

              <div className="grid gap-3 md:grid-cols-2">
                <Card>
                  <CardHeader title="Cost breakdown" hint="Across every run in this period" />
                  <dl className="mt-3 divide-y divide-line/70">
                    {[
                      { label: "Fees paid", value: formatUsd(filtered.reduce((total, run) => total + run.fees, 0)) },
                      { label: "Slippage paid", value: formatUsd(filtered.reduce((total, run) => total + run.slippage, 0)) },
                      { label: "Net funding", value: formatUsd(stats.netFunding) },
                      { label: "Liquidations", value: String(stats.liquidations) },
                    ].map((row) => (
                      <div key={row.label} className="flex items-center justify-between gap-3 py-2">
                        <dt className="text-[11.5px] text-faint">{row.label}</dt>
                        <dd className="tnum text-[12px] text-ink">{row.value}</dd>
                      </div>
                    ))}
                  </dl>
                </Card>
                <Card>
                  <CardHeader title="Robustness" hint="Out of sample against training" />
                  <div className="mt-3 space-y-2">
                    {filtered.map((run) => (
                      <div key={run.id} className="flex items-center justify-between gap-3 text-[11.5px]">
                        <span className="min-w-0 truncate text-muted">
                          <span className="tnum text-faint">#{run.code}</span> {run.strategyName}
                        </span>
                        <span className="flex shrink-0 items-center gap-2">
                          <span className="tnum text-muted">
                            train {formatPercent(run.splits.find((split) => split.name === "train")?.totalReturn ?? 0)}
                          </span>
                          <span
                            className={`tnum ${
                              run.outOfSampleReturn === null ? "text-faint" : returnClass(run.outOfSampleReturn)
                            }`}
                          >
                            OOS {run.outOfSampleReturn === null ? "n/a" : formatPercent(run.outOfSampleReturn)}
                          </span>
                        </span>
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-[10px] leading-4 text-faint">
                    An out-of-sample result far below training means the edge did not survive the holdout.
                  </p>
                </Card>
              </div>
            </div>
          ) : null}

          {tab === "exports" ? (
            <Card>
              <CardHeader
                title="Exported reports"
                hint="CSV is generated in your browser from the stored run results"
              />
              <div className="mt-3 space-y-2">
                <button
                  type="button"
                  onClick={() => setExportOpen(true)}
                  disabled={selected === null}
                  className="flex w-full items-center justify-between gap-3 rounded-[10px] border border-line bg-surface-2 px-3 py-2.5 text-left hover:border-line-strong disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <span className="flex items-center gap-2 text-[12px] text-ink">
                    <HugeiconsIcon icon={FileChartLineIcon} size={15} className="text-accent" />
                    Selected run files
                  </span>
                  <HugeiconsIcon icon={Download01Icon} size={14} className="text-faint" />
                </button>
                <div className="rounded-[10px] border border-line bg-surface-2 px-3 py-2.5">
                  <p className="flex items-center gap-2 text-[12px] text-muted">
                    <HugeiconsIcon icon={Note01Icon} size={14} />
                    PDF report and scheduled delivery
                  </p>
                  <p className="mt-1 text-[10.5px] leading-4 text-faint">
                    Both need the worker and a mail service. This build ships the browser CSV, which contains
                    the same figures the screen shows.
                  </p>
                </div>
              </div>
            </Card>
          ) : null}

          {mode === "fixtures" ? (
            <p className="text-[10.5px] leading-4 text-faint">
              Fixture mode: {runs.length} stored sample runs. Every figure is computed from the stored engine
              result, and the CSV exports exactly those rows.
            </p>
          ) : null}
        </div>

        <aside className="min-w-0">
          <div className="sticky top-4 space-y-3">
            <Card>
              <div className="flex items-start gap-2">
                <span aria-hidden className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-accent-soft text-accent">
                  <HugeiconsIcon icon={FileChartLineIcon} size={16} />
                </span>
                <div className="min-w-0">
                  <h2 className="text-[13.5px] font-medium text-ink">Report: Performance overview</h2>
                  <p className="mt-1 text-[11px] leading-4 text-muted">
                    Performance summary for {filtered.length} run{filtered.length === 1 ? "" : "s"} in the
                    selected period, with costs and the holdout shown next to training.
                  </p>
                </div>
              </div>

              <PrimaryButton className="mt-3 h-10 w-full" onClick={() => setExportOpen(true)}>
                <HugeiconsIcon icon={Download01Icon} size={15} />
                Export report
              </PrimaryButton>
              <p className="mt-1.5 text-[10px] leading-4 text-faint">
                Runs summary, stored run JSON or trades CSV. No PDF in this build.
              </p>

              <div className="mt-2 divide-y divide-line/70">
                <button
                  type="button"
                  disabled
                  title="Scheduled delivery needs the worker and a mail service"
                  className="flex w-full items-center justify-between gap-2 py-2.5 text-left text-[11.5px] text-faint"
                >
                  <span className="flex items-center gap-2">
                    <HugeiconsIcon icon={Calendar03Icon} size={14} />
                    Schedule report
                  </span>
                  <span className="text-[10px]">Not in this build</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    void navigator.clipboard.writeText(window.location.href);
                    setToast("Report link copied");
                  }}
                  className="flex w-full items-center justify-between gap-2 py-2.5 text-left text-[11.5px] text-muted hover:text-ink"
                >
                  <span className="flex items-center gap-2">
                    <HugeiconsIcon icon={Link01Icon} size={14} />
                    Share report
                  </span>
                  <span aria-hidden>›</span>
                </button>
                <button
                  type="button"
                  onClick={() => setTab("exports")}
                  className="flex w-full items-center justify-between gap-2 py-2.5 text-left text-[11.5px] text-muted hover:text-ink"
                >
                  <span className="flex items-center gap-2">
                    <HugeiconsIcon icon={Layers01Icon} size={14} />
                    Report templates
                  </span>
                  <span aria-hidden>›</span>
                </button>
              </div>
            </Card>

            <Card>
              <div className="flex items-center gap-2">
                <span aria-hidden className="grid h-7 w-7 place-items-center rounded-full bg-accent-soft text-accent">
                  <HugeiconsIcon icon={ZapIcon} size={14} />
                </span>
                <h2 className="text-[13.5px] font-medium text-ink">Insights</h2>
              </div>
              <div className="mt-3 space-y-3">
                {stats.average === null ? (
                  <p className="text-[11px] text-faint">No runs in this period.</p>
                ) : (
                  <>
                    <Insight
                      icon={stats.average >= 0 ? ArrowUpRight01Icon : ArrowDownRight01Icon}
                      tone={stats.average >= 0 ? "pos" : "neg"}
                      title={stats.average >= 0 ? "Positive average" : "Negative average"}
                      body={`Average return is ${formatPercent(stats.average)} across ${stats.total} run${stats.total === 1 ? "" : "s"}, with a profit factor of ${formatRatio(stats.profitFactor)}.`}
                    />
                    <Insight
                      icon={Shield01Icon}
                      tone={(worstDrawdown?.maxDrawdown ?? 0) > 0.1 ? "neg" : "warn"}
                      title="Drawdown"
                      body={
                        worstDrawdown === null
                          ? "No drawdown recorded."
                          : `Worst run drew down ${formatPercent(-Math.abs(worstDrawdown.maxDrawdown))} (#${worstDrawdown.code}). Every equity point is marked to market, so this is not just closed-trade loss.`
                      }
                    />
                    <Insight
                      icon={ChartLineIcon}
                      tone={outOfSample === null || outOfSample >= 0 ? "pos" : "neg"}
                      title="Holdout"
                      body={
                        outOfSample === null
                          ? "No out-of-sample segment stored for the selected run."
                          : `Selected run: training ${trainReturn === null ? "n/a" : formatPercent(trainReturn)}, out of sample ${formatPercent(outOfSample)}. ${
                              outOfSample >= 0
                                ? "The edge held on unseen bars."
                                : "The edge did not hold on unseen bars."
                            }`
                      }
                    />
                    {selected !== null && (selected.universeCounts?.dead ?? 0) > 0 ? (
                      <Insight
                        icon={Alert02Icon}
                        tone="warn"
                        title="Dead pools in the universe"
                        body={`${selected.universeCounts?.dead ?? 0} of ${selected.universeCounts?.pools ?? 0} pools in this universe stopped trading. They stay in the test, because removing them would flatter the result.`}
                      />
                    ) : null}
                  </>
                )}
              </div>
            </Card>

            {selected !== null ? (
              <Card>
                <p className="text-[10.5px] text-faint">Selected run</p>
                <p className="tnum mt-0.5 text-[12px] text-ink">#{selected.code}</p>
                <p className="mt-1 break-all text-[10px] text-faint">
                  result {shortHash(selected.resultHash, 20)}
                </p>
                <p className="text-[10px] text-faint">created {formatDate(selected.createdAt)}</p>
                <div className="mt-3"><ReplayLink runId={selected.id} /></div>
                <div className="mt-2 flex items-center gap-2">
                  {selected.anchored ? (
                    <Pill tone="accent">
                      <Dot tone="accent" />
                      Anchored
                    </Pill>
                  ) : (
                    <Pill tone="neutral">Not anchored</Pill>
                  )}
                  <Link href="/runs" className="text-[11px] text-accent hover:underline">
                    Open in Runs
                  </Link>
                </div>
              </Card>
            ) : null}
          </div>
        </aside>
      </div>

      <Dialog
        open={exportOpen}
        onClose={() => setExportOpen(false)}
        title="Export report"
        description="Every file is built from the stored run result. The summary is generated in this browser; the run files come from the app's own export route."
        footer={
          <div className="flex justify-end">
            <GhostButton onClick={() => setExportOpen(false)}>Close</GhostButton>
          </div>
        }
      >
        <div className="space-y-2">
          <ExportOption
            title={`Runs summary CSV (${filtered.length} row${filtered.length === 1 ? "" : "s"})`}
            body="The runs in the current period, with return, drawdown, trades and costs."
            onSelect={() => {
              download();
              setExportOpen(false);
            }}
          />
          <ExportOption
            title="Selected run JSON"
            body={
              selected === null
                ? "No run selected"
                : `#${selected.code} · ${selected.strategyName} · ${selected.poolLabel}`
            }
            disabled={selected === null}
            onSelect={() => {
              if (selected === null) return;
              exportStored(selected.id, "json");
              setExportOpen(false);
            }}
          />
          <ExportOption
            title="Selected run trades CSV"
            body={
              selected === null
                ? "No run selected"
                : `${selected.trades} trade${selected.trades === 1 ? "" : "s"} with fills, fees and exit reasons`
            }
            disabled={selected === null}
            onSelect={() => {
              if (selected === null) return;
              exportStored(selected.id, "csv");
              setExportOpen(false);
            }}
          />
        </div>
        <p className="mt-3 text-[10.5px] leading-4 text-faint">
          No PDF in this build. A PDF needs a rendering service, so the dialog offers the three files the
          app can produce itself.
        </p>
      </Dialog>

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
