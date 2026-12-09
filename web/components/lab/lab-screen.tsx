"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { SlidersHorizontalIcon } from "@hugeicons/core-free-icons";

import { BrowserApiError, postRun, type LabRunResponse } from "@/lib/api/browser";
import type { FieldError, PoolRow, RiskPreset, UniverseDocument } from "@/lib/contract";
import { DEFAULT_TICKET, buildRequest, buildStrategy, type TicketState } from "@/lib/lab/ticket";
import { EMPTY_SAVED_STRATEGY, parseStrategyDocument, savedStrategyAccountState } from "@/lib/lab/saved-strategy";
import { LAB_TICKET_KEY, readTicketDraft } from "@/lib/lab/ticket-draft";
import { DEFAULT_TIMEFRAME, type ChartTimeframe } from "@/lib/lab/timeframes";
import { useCandleWindow, type InitialCandleWindow } from "@/lib/lab/use-candles";
import { parseStudies, serialiseStudies, type Study } from "@/lib/lab/studies";
import { CHART_STUDIES_KEY, usePreference } from "@/lib/prefs";

import { ChartWorkspace, type ChartView } from "./chart-workspace";
import { MarketBar } from "./market-bar";
import { PerformanceKpis } from "./performance-kpis";
import { Results } from "./results";
import { Ticket } from "./ticket";
import { TicketSheet } from "./ticket-sheet";
import { Button } from "@/components/ui/primitives";
import { PageHeader } from "@/components/shell/page-header";
import { getSavedStrategy, SavedStrategyApiError, updateSavedStrategy } from "@/lib/api/strategies";
import type { SavedStrategy, Strategy } from "@/lib/contract";

interface LabScreenProps {
  universe: UniverseDocument;
  availablePools: readonly PoolRow[];
  presets: RiskPreset[];
  mode: "fixtures" | "live";
  initialPoolId: string;
  initialWindow: InitialCandleWindow | null;
  initialRun: LabRunResponse | null;
  savedStrategyId: string | null;
}

type Status =
  | { kind: "idle" }
  | { kind: "running" }
  | { kind: "ready"; data: LabRunResponse }
  | { kind: "error"; message: string; fields: FieldError[] };

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function runPoolOf(data: LabRunResponse): string | null {
  const trade = data.run.result.trades[0];
  if (trade !== undefined) return trade.pool_id;
  const key = Object.keys(data.run.manifest.candle_hashes)[0];
  if (key === undefined) return null;
  return key.split(":")[0] ?? null;
}

export function LabScreen({
  universe,
  availablePools,
  presets,
  mode,
  initialPoolId,
  initialWindow,
  initialRun,
  savedStrategyId,
}: LabScreenProps) {
  const [ticketRaw, setTicketRaw] = usePreference(LAB_TICKET_KEY, JSON.stringify(DEFAULT_TICKET));
  const ticket = useMemo(() => readTicketDraft(ticketRaw), [ticketRaw]);
  const [status, setStatus] = useState<Status>(
    savedStrategyId !== null || initialRun === null ? { kind: "idle" } : { kind: "ready", data: initialRun },
  );
  const [runStrategyId, setRunStrategyId] = useState<string | null>(null);
  const [poolId, setPoolId] = useState(initialPoolId);
  const [view, setView] = useState<ChartView>("price");
  const [timeframe, setTimeframe] = useState<ChartTimeframe>(DEFAULT_TIMEFRAME);
  const [showEvents, setShowEvents] = useState(true);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [savedStrategy, setSavedStrategy] = useState<SavedStrategy | null>(null);
  const [strategyText, setStrategyText] = useState("");
  const [strategyError, setStrategyError] = useState<string | null>(null);
  const [strategyErrorId, setStrategyErrorId] = useState<string | null>(null);
  const [strategyFields, setStrategyFields] = useState<FieldError[]>([]);
  const [strategyConflict, setStrategyConflict] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [loadedStrategyId, setLoadedStrategyId] = useState<string | null>(null);
  const currentStrategyError = strategyErrorId === savedStrategyId ? strategyError : null;
  const strategyLoading = savedStrategyId !== null && loadedStrategyId !== savedStrategyId && currentStrategyError === null;
  const [strategySaving, setStrategySaving] = useState(false);
  const [strategyReloading, setStrategyReloading] = useState(false);
  const [strategyNotice, setStrategyNotice] = useState<string | null>(null);

  useEffect(() => {
    if (savedStrategyId === null) return;
    let active = true;
    void getSavedStrategy(savedStrategyId).then((record) => {
      if (!active) return;
      setSavedStrategy(record);
      setStrategyText(JSON.stringify(record.document, null, 2));
      setLoadedStrategyId(savedStrategyId);
      setStrategyErrorId(null);
      setStrategyError(null);
    }).catch((error: unknown) => {
      if (!active) return;
      setStrategyErrorId(savedStrategyId);
      setStrategyError(error instanceof SavedStrategyApiError ? error.message : "Saved strategy could not be loaded.");
      setStrategyFields([]);
    });
    return () => { active = false; };
  }, [savedStrategyId, loadAttempt]);

  const [studiesRaw, setStudiesRaw] = usePreference(CHART_STUDIES_KEY, "");
  const studies = useMemo<Study[]>(() => parseStudies(studiesRaw), [studiesRaw]);
  const activeSavedStrategy = savedStrategy?.id === savedStrategyId ? savedStrategy : null;
  const chartStrategy = useMemo(() => {
    if (savedStrategyId !== null && activeSavedStrategy === null) return EMPTY_SAVED_STRATEGY;
    if (activeSavedStrategy === null) return buildStrategy(ticket);
    const parsed = parseStrategyDocument(strategyText);
    return parsed.success ? parsed.data : activeSavedStrategy.document;
  }, [activeSavedStrategy, savedStrategyId, strategyText, ticket]);

  const { window: candleWindow, baseSeconds, loadOlder, retry } = useCandleWindow({
    poolId,
    timeframe,
    initial: initialWindow,
  });

  const resultsRef = useRef<HTMLDivElement | null>(null);

  const counts = {
    pools: universe.pools.length,
    alive: universe.activity?.alive ?? 0,
    dead: universe.activity?.dead ?? 0,
    unknown: universe.activity?.unknown ?? 0,
  };

  function update(patch: Partial<TicketState>) {
      const next = { ...ticket, ...patch };
      if (patch.market === "spot") {
        next.direction = "long";
        next.leverage = 1;
      }
      if (patch.market === "margin" && next.leverage < 2) {
        next.leverage = DEFAULT_TICKET.leverage;
      }
      setTicketRaw(JSON.stringify(next));
  }

  async function submit() {
    if (status.kind === "running") return;
    if (savedStrategyId !== null && (strategyLoading || loadedStrategyId !== savedStrategyId || activeSavedStrategy === null)) {
      setStrategyErrorId(savedStrategyId);
      setStrategyError("Load the saved strategy before running it.");
      return;
    }
    setRunStrategyId(savedStrategyId);
    try {
      let strategyOverride: Strategy | undefined;
      let requestTicket = ticket;
      if (activeSavedStrategy !== null) {
        const parsed = parseStrategyDocument(strategyText);
        if (!parsed.success) {
          setStrategyErrorId(savedStrategyId);
          setStrategyError(parsed.message);
          setStrategyFields(parsed.fields);
          setStatus({ kind: "idle" });
          return;
        }
        strategyOverride = parsed.data;
        requestTicket = savedStrategyAccountState(parsed.data);
        setStrategyError(null);
        setStrategyErrorId(null);
        setStrategyFields([]);
        setStrategyConflict(false);
      }

      setStatus({ kind: "running" });
      setSheetOpen(false);
      const data = await postRun(buildRequest(requestTicket, presets, poolId, undefined, strategyOverride), mode);
      setStatus({ kind: "ready", data });
      setRunStrategyId(savedStrategyId);
      setView("equity");

      const runPool = runPoolOf(data);
      if (runPool !== null && availablePools.some((pool) => pool.pool_id === runPool)) {
        setPoolId(runPool);
      }

      requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({
          behavior: prefersReducedMotion() ? "auto" : "smooth",
          block: "start",
        });
      });
    } catch (error) {
      if (error instanceof BrowserApiError) {
        setStatus({ kind: "error", message: error.message, fields: error.fieldErrors });
      } else {
        setStatus({
          kind: "error",
          message:
            "The lab could not read the answer. Nothing was stored. Try again, and check the console if it repeats.",
          fields: [],
        });
      }
    }
  }

  const running = status.kind === "running";
  const visibleStatus: Status =
    savedStrategyId !== null && status.kind !== "idle" && runStrategyId !== savedStrategyId
      ? { kind: "idle" }
      : status;
  const ready = visibleStatus.kind === "ready" ? visibleStatus.data : null;
  const selectedPool = availablePools.find((pool) => pool.pool_id === poolId) ?? null;
  const accrual = ready?.run.result.funding_accruals?.[0] ?? null;
  const funding =
    accrual === null || accrual === undefined
      ? null
      : { rate: accrual.rate, intervalHours: accrual.interval_hours };

  const ticketPanel = (
    <Ticket
      state={ticket}
      onChange={update}
      onSubmit={submit}
      running={running}
      universeLabel="Frozen research universe"
      universeCounts={counts}
      pool={
        selectedPool === null
          ? null
          : {
              id: selectedPool.pool_id,
              label: selectedPool.name ?? selectedPool.address.slice(0, 10),
              dex: selectedPool.dex,
            }
      }
      presets={presets}
      mode={mode}
      funding={funding}
    />
  );

  async function reloadSavedStrategy() {
    if (savedStrategyId === null || strategySaving || strategyReloading) return;
    setStrategyError(null);
    setStrategyErrorId(null);
    setStrategyFields([]);
    setStrategyConflict(false);
    setStrategyReloading(true);
    try {
      const record = await getSavedStrategy(savedStrategyId);
      setSavedStrategy(record);
      setStrategyText(JSON.stringify(record.document, null, 2));
      setLoadedStrategyId(savedStrategyId);
      setStrategyConflict(false);
      setStrategyNotice("Loaded the latest saved revision. Unsaved edits were replaced.");
    } catch (error) {
      setStrategyErrorId(savedStrategyId);
      setStrategyError(error instanceof SavedStrategyApiError ? error.message : "Saved strategy could not be loaded.");
    } finally {
      setStrategyReloading(false);
    }
  }

  async function saveStrategy() {
    if (activeSavedStrategy === null || strategySaving || strategyLoading || loadedStrategyId !== savedStrategyId) return;
    const parsed = parseStrategyDocument(strategyText);
    if (!parsed.success) {
      setStrategyErrorId(savedStrategyId);
      setStrategyError(parsed.message);
      setStrategyFields(parsed.fields);
      return;
    }
    setStrategySaving(true);
    setStrategyError(null);
    setStrategyErrorId(null);
    setStrategyFields([]);
    setStrategyConflict(false);
    try {
      const updated = await updateSavedStrategy(activeSavedStrategy.id, activeSavedStrategy.revision, { document: parsed.data });
      setSavedStrategy(updated);
      setStrategyText(JSON.stringify(updated.document, null, 2));
      setStrategyNotice("Draft saved");
    } catch (error) {
      setStrategyErrorId(savedStrategyId);
      setStrategyError(error instanceof Error ? error.message : "The draft could not be saved.");
      setStrategyFields([]);
      setStrategyConflict(error instanceof SavedStrategyApiError && error.status === 409);
    } finally {
      setStrategySaving(false);
    }
  }

  const editorDocument = activeSavedStrategy === null ? null : parseStrategyDocument(strategyText);
  const requestAssumptions = editorDocument?.success
    ? buildRequest(savedStrategyAccountState(editorDocument.data), presets, poolId, undefined, editorDocument.data)
    : null;
  const hasRevisionConflict = strategyConflict && currentStrategyError !== null;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Strategy Lab"
        subtitle="Simulate leveraged trading strategies on Solana DEX pools"
        actions={
          <button
            type="button"
            onClick={() => setSheetOpen(true)}
            hidden={savedStrategyId !== null}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-line-strong bg-surface-2 px-3 text-[11.5px] font-medium text-ink transition-colors hover:bg-surface-3 min-[720px]:px-3.5 min-[720px]:text-[12px] min-[1360px]:hidden"
          >
            <HugeiconsIcon icon={SlidersHorizontalIcon} size={15} strokeWidth={1.8} aria-hidden />
            Ticket
          </button>
        }
      />

      <div className="grid gap-4 min-[1360px]:grid-cols-[minmax(0,1fr)_clamp(350px,27%,390px)] min-[1360px]:items-start">
        <div className="order-2 min-w-0 space-y-3 min-[1360px]:order-1">
          <MarketBar
            pools={availablePools}
            poolId={poolId}
            onPoolChange={setPoolId}
            timeframe={timeframe}
            candles={candleWindow.series}
            funding={funding}
            hasRun={ready !== null}
          />
          <p className="px-1 text-[11px] leading-4 text-muted">
            Chart selector: {availablePools.length} cached pools. A run uses the selected pool only.
            {universe.pools.some((pool) => pool.pool_id === poolId) ? null : " This pool is outside the latest frozen research universe."}
          </p>

          <ChartWorkspace
            run={ready}
            view={view}
            onViewChange={setView}
            candles={candleWindow.series}
            candleStatus={candleWindow.status}
            candleNotice={candleWindow.notice}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            baseSeconds={baseSeconds}
            pool={selectedPool}
            showEvents={showEvents}
            onShowEventsChange={setShowEvents}
            strategy={chartStrategy}
            studies={studies}
            onStudiesChange={(next) => setStudiesRaw(serialiseStudies(next))}
            hasMore={candleWindow.hasMore}
            loadingOlder={candleWindow.loadingOlder}
            olderError={candleWindow.olderError}
            onLoadOlder={loadOlder}
            onRetryCandles={retry}
          />

          {ready === null ? <IdleFigures /> : <PerformanceKpis run={ready} />}

          <div ref={resultsRef} className="scroll-mt-4" aria-busy={running} aria-live="polite">
            {visibleStatus.kind === "idle" ? <IdleResults onOpenTicket={savedStrategyId === null ? () => setSheetOpen(true) : undefined} /> : null}
            {visibleStatus.kind === "running" ? <ResultsSkeleton /> : null}
            {visibleStatus.kind === "error" ? (
              <ErrorResults message={visibleStatus.message} fields={visibleStatus.fields} onRetry={submit} />
            ) : null}
            {ready === null ? null : <Results data={ready} universe={universe} />}
          </div>
        </div>

        <aside className={savedStrategyId === null
          ? "order-1 sticky top-3 hidden max-h-[calc(100vh-1.5rem)] min-h-0 flex-col pr-0.5 min-[1360px]:order-2 min-[1360px]:flex"
          : "order-1 flex min-h-0 flex-col pr-0.5 min-[1360px]:order-2 min-[1360px]:sticky min-[1360px]:top-3 min-[1360px]:max-h-[calc(100vh-1.5rem)]"}>
          {savedStrategyId === null ? ticketPanel : (
            <section className="flex min-h-0 flex-col overflow-hidden rounded-card border border-line bg-surface" aria-busy={strategyLoading || strategySaving || strategyReloading}>
              <div className="border-b border-line px-4 py-3">
                <h2 className="text-[13px] font-medium text-ink">{activeSavedStrategy?.document.name ?? "Saved strategy"}</h2>
                <p className="mt-1 text-[11px] text-muted">Edit the validated strategy/v1 rule document. This is a simulation only.</p>
              </div>
              {strategyLoading ? <div className="m-4 h-56 animate-pulse rounded-[10px] bg-surface-2" aria-label="Loading saved strategy" /> : activeSavedStrategy === null ? (
                <div className="space-y-3 p-4">
                  {currentStrategyError ? <p role="alert" className="text-[11px] text-neg">{currentStrategyError}</p> : null}
                  <Button variant="secondary" onClick={() => setLoadAttempt((attempt) => attempt + 1)}>Retry load</Button>
                </div>
              ) : (
                <div className="min-h-0 space-y-3 overflow-y-auto p-4">
                  {currentStrategyError ? (
                    <div className="space-y-2" role="alert">
                      <p className="text-[11px] text-neg">{currentStrategyError}</p>
                      {hasRevisionConflict || loadedStrategyId === savedStrategyId ? (
                        <div className="flex flex-wrap gap-2">
                          <Button variant="secondary" onClick={() => void reloadSavedStrategy()} disabled={strategySaving || strategyReloading}>{strategyReloading ? "Reloading…" : "Reload saved revision"}</Button>
                          {hasRevisionConflict ? <Button variant="quiet" onClick={() => { setStrategyError(null); setStrategyErrorId(null); setStrategyFields([]); setStrategyConflict(false); }}>Keep editing</Button> : null}
                        </div>
                      ) : loadedStrategyId !== savedStrategyId ? (
                        <Button variant="secondary" onClick={() => setLoadAttempt((attempt) => attempt + 1)}>Retry load</Button>
                      ) : null}
                    </div>
                  ) : null}
                  <label htmlFor="saved-strategy-document" className="text-[11px] text-faint">Strategy JSON</label>
                  <textarea
                    id="saved-strategy-document"
                    value={strategyText}
                    onChange={(event) => {
                      setStrategyText(event.target.value);
                      setStrategyError(null);
                      setStrategyErrorId(null);
                      setStrategyFields([]);
                      setStrategyConflict(false);
                      setStrategyNotice(null);
                    }}
                    spellCheck={false}
                    autoComplete="off"
                    readOnly={strategySaving || strategyReloading || strategyLoading || activeSavedStrategy === null}
                    aria-invalid={strategyFields.length > 0 ? true : undefined}
                    aria-describedby={strategyFields.length > 0 ? "saved-strategy-errors" : "saved-strategy-help"}
                    className="min-h-64 w-full resize-y rounded-[10px] border border-line bg-surface-2 p-3 font-mono text-[11px] leading-5 text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/70 read-only:opacity-70"
                  />
                  <p id="saved-strategy-help" className="text-[10px] leading-4 text-faint">Account assumptions are separate from the saved rule document. Editing this JSON never changes them.</p>
                  {strategyFields.length > 0 ? (
                    <ul id="saved-strategy-errors" className="space-y-1" aria-label="Strategy document errors">
                      {strategyFields.map((field) => (
                        <li key={`${field.path}-${field.message}`} className="text-[11px] leading-4 text-neg">
                          {field.path ? <span className="font-mono">{field.path}: </span> : null}{field.message}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  {requestAssumptions === null ? (
                    <p className="text-[11px] text-muted">Fix the rule document to preview the assumptions used for its run.</p>
                  ) : (
                    <div className="space-y-2 border-t border-line pt-3" aria-label="Run assumptions">
                      <h3 className="text-[12px] font-medium text-ink">Run assumptions</h3>
                      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-[10.5px]">
                        <dt className="text-muted">Account</dt><dd className="tnum text-right text-ink">{requestAssumptions.direction === "long" ? "Spot · long only · 1×" : `Synthetic cross-margin · long and short · ${requestAssumptions.leverage}×`}</dd>
                        <dt className="text-muted">Risk per trade</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.risk_per_trade_pct}%</dd>
                        <dt className="text-muted">Open positions</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.max_positions}</dd>
                        <dt className="text-muted">Portfolio stop risk cap</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.max_open_stop_risk_pct}%</dd>
                        <dt className="text-muted">Daily loss halt</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.daily_loss_limit_pct}%</dd>
                        <dt className="text-muted">Weekly loss halt</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.weekly_loss_limit_pct}%</dd>
                        <dt className="text-muted">Drawdown halt</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.max_drawdown_pct}%</dd>
                        <dt className="text-muted">Gross exposure cap</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.max_gross_exposure_pct}%</dd>
                        {requestAssumptions.direction === "long" ? null : <>
                          <dt className="text-muted">Maximum leverage</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.max_leverage}× (ceiling {requestAssumptions.risk?.leverage_ceiling}×)</dd>
                          <dt className="text-muted">Borrow</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.borrow_rate_bps_per_day} bps/day</dd>
                          <dt className="text-muted">Maintenance</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.maintenance_margin_pct}%</dd>
                          <dt className="text-muted">Liquidation fee</dt><dd className="tnum text-right text-ink">{requestAssumptions.risk?.liquidation_fee_bps} bps</dd>
                        </>}
                        <dt className="text-muted">Fee each side</dt><dd className="tnum text-right text-ink">{requestAssumptions.costs?.fee_bps} bps</dd>
                        <dt className="text-muted">Network fee</dt><dd className="tnum text-right text-ink">${requestAssumptions.costs?.network_fee_usd} per transaction</dd>
                        <dt className="text-muted">Slippage</dt><dd className="tnum text-right text-ink">{requestAssumptions.costs?.base_slippage_bps} bps + {requestAssumptions.costs?.impact_bps} bps impact</dd>
                        <dt className="text-muted">Bar participation cap</dt><dd className="tnum text-right text-ink">{(requestAssumptions.costs?.max_participation ?? 0) * 100}%</dd>
                        <dt className="text-muted">Dead-pool haircut</dt><dd className="tnum text-right text-ink">{requestAssumptions.costs?.dead_pool_haircut}%</dd>
                      </dl>
                      <p className="text-[10px] leading-4 text-faint">These values are built into the run request. Margin is a model marked to pool closes, not venue data.</p>
                    </div>
                  )}
                  {strategyNotice ? <p role="status" className="text-[11px] text-pos">{strategyNotice}</p> : null}
                  <div className="flex flex-wrap gap-2 border-t border-line pt-3">
                    <Button variant="secondary" onClick={() => void saveStrategy()} disabled={strategySaving || strategyReloading || strategyLoading || activeSavedStrategy === null || loadedStrategyId !== savedStrategyId}>{strategySaving ? "Saving…" : "Save draft"}</Button>
                    <Button onClick={() => void submit()} disabled={running || strategySaving || strategyReloading || strategyLoading || activeSavedStrategy === null}>{running ? "Running…" : "Run strategy"}</Button>
                  </div>
                </div>
              )}
            </section>
          )}
        </aside>
      </div>

      {savedStrategyId === null ? <TicketSheet open={sheetOpen} onClose={() => setSheetOpen(false)}>{ticketPanel}</TicketSheet> : null}
    </div>
  );
}

function IdleFigures() {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-3">
      <p className="text-[10px] leading-4 text-faint">
        Seven figures land here after a run: total return, ending equity, max drawdown, profit
        factor, expected payoff, liquidations and net funding. Funding is modelled and stays its own
        line.
      </p>
    </section>
  );
}

function IdleResults({ onOpenTicket }: { onOpenTicket?: () => void }) {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-[13px] font-medium text-ink">No run yet</h2>
          <p className="mt-1 max-w-[76ch] text-[11px] leading-4 text-muted">
            The ticket describes one simulated account. Run it and the marked equity curve, the
            train, validation and out-of-sample split, and the cost, funding and risk detail land
            here. Until then this page shows the stored price action only.
          </p>
        </div>
        {onOpenTicket === undefined ? null : (
          <Button variant="secondary" className="min-[1360px]:hidden" onClick={onOpenTicket}>
            Open the ticket
          </Button>
        )}
      </div>
    </section>
  );
}

function ResultsSkeleton() {
  return (
    <section className="rounded-card border border-line bg-surface" aria-hidden>
      <div className="border-b border-line px-4 py-3">
        <div className="h-3 w-44 animate-pulse rounded-full bg-surface-3" />
      </div>
      <div className="grid gap-3 p-4 sm:grid-cols-3">
        {[0, 1, 2].map((index) => (
          <div key={index} className="h-[128px] animate-pulse rounded-panel bg-surface-2" />
        ))}
      </div>
      <div className="border-t border-line px-4 py-3">
        <div className="h-3 w-64 animate-pulse rounded-full bg-surface-2" />
      </div>
    </section>
  );
}

function ErrorResults({
  message,
  fields,
  onRetry,
}: {
  message: string;
  fields: FieldError[];
  onRetry: () => void;
}) {
  return (
    <section className="rounded-card border border-line bg-surface px-4 py-5">
      <p className="text-[10px] font-medium uppercase tracking-[0.08em] text-faint">Run not started</p>
      <h2 className="mt-1.5 text-[16px] font-medium leading-6 tracking-[-0.01em] text-ink">
        The engine refused this ticket
      </h2>
      <p className="mt-1.5 max-w-prose text-[12px] leading-5 text-muted">{message}</p>
      {fields.length > 0 ? (
        <ul className="mt-3 space-y-1.5">
          {fields.map((field) => (
            <li key={`${field.path}-${field.message}`} className="text-[12px] leading-5 text-muted">
              <span className="font-mono text-[11px] text-faint">{field.path || "ticket"}</span>
              {" \u00b7 "}
              <span className="text-ink">{field.message}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <Button variant="secondary" className="mt-4" onClick={onRetry}>
        Try again
      </Button>
    </section>
  );
}
