"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useMemo, useState } from "react";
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
import { Drawer, Dialog } from "@/components/ui/overlay";
import { ReplayLink } from "@/components/replay/replay-link";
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
import { BrowserApiError, postRun } from "@/lib/api/browser";
import { copyWithFeedback } from "@/lib/clipboard";
import { PAGE_SIZE_KEY, usePreference } from "@/lib/prefs";
import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { historyBlocker, utc } from "@/lib/lab/readiness";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { RuleReview } from "@/components/lab/rule-review";
import { ForwardPaperPanel } from "@/components/runs/forward-paper";
import { isResearchTimeframe } from "@/components/lab/research-market-selector";
import { minimumBuilderBars, DEFAULT_BUILDER } from "@/lib/strategy-builder";
import { projectStrategy } from "@/lib/strategy-projection";
import { ENGINE_CATALOGUE } from "@/lib/ai/strategy";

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
            {run.poolLabel} · {run.timeframe} · <span className="tnum">{formatTimestamp(run.createdAt)}</span>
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
              {run.status === "succeeded" ? <ReplayLink runId={run.id} /> : null}
              <GhostButton onClick={onCompare} className="w-full">
                <HugeiconsIcon icon={ArrowDataTransferHorizontalIcon} size={15} />
                Compare run
              </GhostButton>
              <Link href={`/reports?run=${encodeURIComponent(run.id)}`} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-input bg-accent font-medium text-accent-ink hover:brightness-110">
                <HugeiconsIcon icon={FileChartLineIcon} size={15} aria-hidden />View full report
              </Link>
            </div>
          </>
        ) : null}

        {tab === "trades" ? (
          <div>
            {run.tradesPreview.length === 0 ? (
              <EmptyState title="No closed trades in this run" body="Check whether inventory is still open or orders were refused." />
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
              onClick={() => void copyWithFeedback(run.resultHash, "Result hash copied", onToast)}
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

/* --------------------------------------------------------------- new run */

const INPUT_CLASS =
  "h-9 w-full rounded-[9px] border border-line bg-surface-2 px-3 text-[12.5px] tabular-nums text-ink hover:border-line-strong focus:border-accent-line focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 disabled:cursor-not-allowed disabled:opacity-50";

/**
 * The run's own leverage can sit above the ceiling stored in its risk config
 * when the config was edited after the run. The form starts inside the ceiling
 * so the default always submits.
 */
function startingLeverage(run: RunView): string {
  if (run.riskConfig.market_mode === "spot") return "1";
  return String(Math.min(Math.max(run.leverage, 1), run.riskConfig.max_leverage));
}

function NewRunDialog({
  runs,
  mode,
  open,
  onClose,
  onCreated,
}: {
  runs: RunView[];
  mode: "fixtures" | "live";
  open: boolean;
  onClose: () => void;
  onCreated: (runId: string, notice: string | null) => void;
}) {
  const strategyId = useId();
  const poolFieldId = useId();
  const capitalId = useId();
  const leverageId = useId();

  /*
   * Only a stored strategy document can be re-run. A run whose document cannot
   * be parsed is left out rather than guessed at, and the dialog says why if
   * that leaves nothing to choose.
   */
  const sources = useMemo(() => {
    const byHash = new Map<string, RunView>();
    for (const run of runs) {
      if (run.strategyDocument !== null && !byHash.has(run.strategyHash)) {
        byHash.set(run.strategyHash, run);
      }
    }
    return [...byHash.values()];
  }, [runs]);

  const pools = useMemo(() => {
    const byId = new Map<string, { value: string; label: string }>();
    for (const run of runs) {
      for (const option of run.poolOptions) {
        if (!byId.has(option.value)) byId.set(option.value, option);
      }
    }
    return [...byId.values()];
  }, [runs]);

  const first = sources[0] ?? null;
  const [sourceHash, setSourceHash] = useState(first?.strategyHash ?? "");
  const [poolId, setPoolId] = useState(first?.poolOptions[0]?.value ?? "");
  const [capital, setCapital] = useState(String(first?.initialEquity ?? 10_000));
  const [leverage, setLeverage] = useState(first === null ? "1" : startingLeverage(first));
  const [validation, setValidation] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const source = sources.find((run) => run.strategyHash === sourceHash) ?? first;
  const spot = source?.riskConfig.market_mode === "spot";
  const maxLeverage = source?.riskConfig.max_leverage ?? 1;
  const interval = source?.strategyDocument?.baseTimeframe;
  const range = source?.historyWindow;
  const query = interval && isResearchTimeframe(interval) && poolId && range && mode === "live"
    ? `/api/dataset?${new URLSearchParams({ pool: poolId, timeframe: interval, start: String(range.start), end: String(range.end) })}` : null;
  const { resource, retry } = useResearchResource(open && query === validation ? query : null, DatasetPreviewSchema);
  const preview = query && query === validation && resource.kind === "ready" ? resource.data : null;
  const minimum = useMemo(() => {
    if (!source?.strategyDocument) return null;
    try { return minimumBuilderBars(projectStrategy(source.strategyDocument, DEFAULT_BUILDER, ENGINE_CATALOGUE).config, source.strategyDocument); }
    catch { return null; }
  }, [source]);
  const reason = !query || !interval || !range || !minimum ? "A supported interval and stored date range are required. Choose dates in Lab for a new setup."
    : historyBlocker(preview, { ...range, poolId, timeframe: interval }, minimum);

  function chooseSource(hash: string) {
    const next = sources.find((run) => run.strategyHash === hash);
    if (next === undefined) return;
    setSourceHash(hash);
    setValidation(null);
    setPoolId(next.poolOptions[0]?.value ?? "");
    setCapital(String(next.initialEquity));
    setLeverage(startingLeverage(next));
    setError(null);
  }

  async function submit() {
    if (busy || !range || reason || !preview || mode !== "live") return;
    if (source === null || source.strategyDocument === null) {
      setError("This run has no readable strategy document, so it cannot be re-run.");
      return;
    }
    if (!pools.some((option) => option.value === poolId)) {
      setError("Choose a pool from a stored run before creating a new run.");
      return;
    }

    const capitalValue = Number(capital);
    if (!Number.isFinite(capitalValue) || capitalValue <= 0) {
      setError("Starting capital must be a positive number.");
      return;
    }

    const leverageValue = spot ? 1 : Number(leverage);
    if (
      !Number.isInteger(leverageValue) ||
      leverageValue < 1 ||
      leverageValue > maxLeverage
    ) {
      setError(`Leverage must be a whole number from 1 to ${maxLeverage}, the stored ceiling.`);
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const created = await postRun({
        strategy: source.strategyDocument,
        direction:
          source.direction === "short" || source.direction === "both"
            ? source.direction
            : "long",
        leverage: leverageValue,
        margin_mode: "cross",
        pool_ids: [poolId],
        initial_equity_usd: capitalValue,
        risk: source.riskConfig,
        costs: source.costModel,
        dataset: { ...range, fingerprint: preview.dataset.fingerprint, allow_partial: false },
      }, mode);
      if (created.mode !== "live" || created.run.manifest.validation.datasets?.[poolId]?.fingerprint !== preview.dataset.fingerprint) {
        setError("Result could not be verified. Check Runs before trying again."); return;
      }
      onCreated(created.run.run_id, created.notice);
    } catch (caught) {
      setError(
        caught instanceof BrowserApiError
          ? caught.message
          : "The connection was interrupted. Check Runs before trying again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Repeat a simulation"
      description="Check the original dates against the selected pool’s current cache before running."
      footer={
        <div className="flex items-center justify-between gap-3">
          <p className="text-[10.5px] leading-4 text-faint">
            {mode === "fixtures" ? "Fixtures mode" : "Simulation only"}
          </p>
          <div className="flex items-center gap-2">
            <GhostButton onClick={onClose}>Cancel</GhostButton>
            <PrimaryButton
              onClick={() => void submit()}
              disabled={busy || !!reason || !preview}
            >
              {busy ? "Running…" : "Run backtest"}
            </PrimaryButton>
          </div>
        </div>
      }
    >
      {source === null ? (
        <div className="space-y-3">
          <p className="text-[12px] leading-5 text-muted">
            No stored run has a readable strategy document, so there is nothing to re-run.
            Build a setup in the Lab first.
          </p>
          <Link href="/lab" className="inline-flex">
            <PrimaryButton>Open the Lab</PrimaryButton>
          </Link>
        </div>
      ) : (
        <fieldset disabled={busy} className="min-w-0 space-y-3.5">
          <div>
            <label htmlFor={strategyId} className="text-[11px] font-medium text-muted">
              Strategy
            </label>
            <Select
              id={strategyId}
              value={sourceHash}
              onChange={chooseSource}
              className="mt-1"
              options={sources.map((run) => ({
                value: run.strategyHash,
                label: `${run.strategyName} v${run.strategyVersion} · ${shortHash(run.strategyHash)}`,
              }))}
            />
          </div>

          <div>
            <label htmlFor={poolFieldId} className="text-[11px] font-medium text-muted">
              Pool
            </label>
            <Select
              id={poolFieldId}
              value={poolId}
              onChange={value => { setPoolId(value); setValidation(null); }}
              className="mt-1"
              options={pools}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor={capitalId} className="text-[11px] font-medium text-muted">
                Starting capital (USD)
              </label>
              <input
                id={capitalId}
                type="number"
                inputMode="decimal"
                min={1}
                step={100}
                value={capital}
                onChange={(event) => setCapital(event.target.value)}
                className={`${INPUT_CLASS} mt-1`}
              />
            </div>
            <div>
              <label htmlFor={leverageId} className="text-[11px] font-medium text-muted">
                Leverage
              </label>
              <input
                id={leverageId}
                type="number"
                inputMode="numeric"
                min={1}
                max={maxLeverage}
                step={1}
                value={spot ? "1" : leverage}
                disabled={spot}
                onChange={(event) => setLeverage(event.target.value)}
                className={`${INPUT_CLASS} mt-1`}
              />
              <p className="mt-1 text-[10px] leading-4 text-faint">
                {spot
                  ? "Spot account, long only, 1×."
                  : `Capped at ${maxLeverage}× by the stored risk config.`}
              </p>
            </div>
          </div>

          {source.strategyDocument ? <RuleReview strategy={source.strategyDocument} /> : null}
          <p className="text-sm text-muted">{source.costModel.fee_bps} bps fees · {source.costModel.base_slippage_bps} bps base slippage · {formatUsd(source.costModel.network_fee_usd)} per fill.</p>
          {range ? <p className="text-sm">{utc(range.start)} to {utc(range.end)} · {interval}</p> : null}
          {query ? <GhostButton onClick={() => { setValidation(query); retry(); }}>Validate historical data</GhostButton> : null}
          <p role="status" className="text-sm text-muted">{validation && resource.kind === "loading" ? "Checking history…" : resource.kind === "error" ? resource.message : reason ?? `${preview?.dataset.candle_count} verified candles`}</p>
          {preview?.dataset.warnings.map(warning => <p key={warning} className="text-warn">{warning}</p>)}
          {reason ? <Link href="/lab" className="inline-flex min-h-11 items-center text-accent">Open Lab</Link> : null}

          {error === null ? null : (
            <p role="alert" className="rounded-[9px] border border-neg/30 bg-neg/5 px-3 py-2 text-[11px] leading-4 text-neg">
              {error}
            </p>
          )}
        </fieldset>
      )}
    </Dialog>
  );
}

/* ------------------------------------------------------------------- screen */

export function RunsScreen({
  runs,
  mode,
  truncated = false,
}: {
  runs: RunView[];
  mode: "fixtures" | "live";
  truncated?: boolean;
}) {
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
  const [newRunOpen, setNewRunOpen] = useState(false);

  function selectRun(runId: string) {
    setSelectedId(runId);
    setDrawerOpen(true);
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

  if (!runs.length) return <div className="space-y-5">
    <PageHeader title="Runs" subtitle="Open a completed backtest to inspect its trades and risk events." />
    <section className="workflow-panel space-y-3"><h2 className="text-xl font-semibold">No runs yet</h2><p className="text-sm text-muted">Your simulations will appear here after the engine stores a result.</p>
      <Link href="/lab" className="inline-flex min-h-11 items-center rounded-input bg-accent px-4 font-medium text-accent-ink hover:brightness-110">Set up a backtest</Link></section>
    <ForwardPaperPanel />
  </div>;
  return (
    <div className="space-y-4">
      <PageHeader title="Runs" subtitle={mode === "fixtures" ? "Synthetic examples only. These are not market results." : "Open a run to inspect its recorded trades and risk events."} actions={<Link href="/lab" className="inline-flex min-h-11 items-center rounded-input bg-accent px-4 font-medium text-accent-ink hover:brightness-110">New backtest</Link>} />
      <ForwardPaperPanel />

      {truncated ? (
        <p role="status" className="rounded-[10px] border border-line bg-surface px-4 py-3 text-[12px] leading-5 text-muted">
          Showing the {runs.length} most recent runs. Filters and totals cover this window only. Older runs still open by direct link.
        </p>
      ) : null}

      <div className="grid min-w-0 gap-4">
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
            {mode === "live" ? <GhostButton onClick={() => setNewRunOpen(true)}>
              <HugeiconsIcon icon={PlusSignIcon} size={15} strokeWidth={2} />
              Repeat simulation
            </GhostButton> : null}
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
                    hint={`${buckets.reduce((total, bucket) => total + bucket.value, 0)} of ${stats.totalTrades} trades across ${filtered.length} runs`}
                  />
                  <div className="mt-3 flex items-center gap-3">
                    <div className="min-w-0 flex-1">
                      <Histogram buckets={buckets} height={128} formatCount={(value) => String(value)} />
                    </div>
                    <div className="shrink-0">
                      {stats.winRate === null ? <span className="text-sm text-muted">Win rate n/a</span> : <Donut
                        segments={[
                          {
                            value: stats.winRate,
                            colour: "var(--accent)",
                            label: "Wins",
                          },
                          {
                            value: 1 - stats.winRate,
                            colour: "var(--surface-3)",
                            label: "Other trades",
                          },
                        ]}
                        label={`${(stats.winRate * 100).toFixed(1)}%`}
                        caption="Avg. win rate"
                        size={104}
                      />}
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
                            <td className="tnum whitespace-nowrap px-2 py-2 text-muted"><button className="min-h-11 text-accent hover:underline" aria-label={`Inspect run ${run.code}`} onClick={event => { event.stopPropagation(); selectRun(run.id); }}>#{run.code}</button></td>
                            <td className="max-w-[210px] px-2 py-2">
                              <span className="flex items-center gap-1.5">
                                {run.status === "succeeded" ? <Link href={`/runs/${encodeURIComponent(run.id)}/research`} onClick={event => event.stopPropagation()} className="min-w-0 truncate py-3 text-sm font-medium text-accent hover:underline" title={run.strategyName}>
                                  {run.strategyName}
                                </Link> : <span className="truncate text-ink">{run.strategyName}</span>}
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
                                    label: "Historical replay",
                                    disabled: run.status !== "succeeded",
                                    hint: "Requires a completed run with a recorded trace.",
                                    onSelect: () => router.push(`/runs/${encodeURIComponent(run.id)}/replay`),
                                  },
                                  {
                                    label: "Copy run ID",
                                    icon: Copy01Icon,
                                    onSelect: () => void copyWithFeedback(run.id, "Run ID copied", setToast),
                                  },
                                  {
                                    label: "Copy result hash",
                                    icon: Copy01Icon,
                                    onSelect: () => void copyWithFeedback(run.resultHash, "Result hash copied", setToast),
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
                                    onSelect: () => router.push("/reports"),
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

      {newRunOpen ? <NewRunDialog
        runs={runs}
        mode={mode}
        open={newRunOpen}
        onClose={() => setNewRunOpen(false)}
        onCreated={(runId, notice) => {
          setNewRunOpen(false);
          setDrawerOpen(false);
          setSelectedId(runId);
          setToast(notice ?? `Run ${runId} created`);
          router.push(`/runs/${encodeURIComponent(runId)}/research`);
        }}
      /> : null}

      <Toast message={toast} onClose={() => setToast(null)} />
    </div>
  );
}
