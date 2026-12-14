"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactElement } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowRight01Icon, ChartLineIcon, FunctionIcon } from "@hugeicons/core-free-icons";

import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import { WorkflowSteps } from "@/components/ui/workflow-steps";
import { ENGINE_CATALOGUE } from "@/lib/ai/strategy";
import { postRun, type LabRunResponse } from "@/lib/api/browser";
import { listSavedStrategies } from "@/lib/api/strategies";
import type { RiskPreset, SavedStrategy } from "@/lib/contract";
import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { formatUsd } from "@/lib/format";
import { findExperiment } from "@/lib/lab/cached-experiment";
import type { MarketCandidate } from "@/lib/lab/discovery";
import { loadHistory } from "@/lib/lab/history";
import { datasetMatches, historyBlocker, mint, starterWindow, utc } from "@/lib/lab/readiness";
import { researchRequest, STARTERS, starterConfig, type Starter } from "@/lib/lab/setup";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { minimumBuilderBars, strategyFromBuilder } from "@/lib/strategy-builder";
import { savedResearchConfig } from "@/lib/strategy-projection";

import { CompletedRun } from "./completed-run";
import { PriceChart } from "./price-chart";
import { inspectableResearchCriteria, isResearchTimeframe, ResearchMarketSelector, researchPoolsUrl, type ResearchTimeframe } from "./research-market-selector";
import { RuleReview } from "./rule-review";
import { QuickGuide } from "./quick-guide";
import { PoolHistoryForm, type HistoryChoice } from "./pool-history-form";

const SECONDS = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "1d": 86400 } as const;
function inputDate(ts: number): string { return new Date(ts * 1000).toISOString().slice(0, 16); }
function timestamp(value: string): number { return Date.parse(`${value}Z`) / 1000; }
const linkStyle = "inline-flex min-h-11 items-center gap-2 text-sm font-medium text-accent hover:underline underline-offset-4";

export function ResearchLab({ presets, mode, initialStrategyId, initialPoolId, openedAt, initialInterval }: {
  presets: RiskPreset[]; mode: "live" | "fixtures"; initialStrategyId: string; initialPoolId: string; openedAt: number; initialInterval?: string;
}): ReactElement {
  const [stage, setStage] = useState(initialStrategyId ? 1 : 0);
  const [interval, setInterval] = useState<ResearchTimeframe>(initialInterval && isResearchTimeframe(initialInterval) ? initialInterval : "1h");
  const [starter, setStarter] = useState<Starter | null>(null);
  const [strategyId, setStrategyId] = useState(initialStrategyId);
  const [strategies, setStrategies] = useState<SavedStrategy[] | null>(null);
  const [strategyError, setStrategyError] = useState<string | null>(null);
  const [strategyAttempt, setStrategyAttempt] = useState(0);
  const [poolId, setPoolId] = useState(initialPoolId);
  const [chosen, setChosen] = useState<MarketCandidate | null>(null);
  const [start, setStart] = useState(() => inputDate(Math.floor(openedAt / 86400) * 86400 - 60 * 86400));
  const [end, setEnd] = useState(() => inputDate(Math.floor(openedAt / 86400) * 86400));
  const [validationUrl, setValidationUrl] = useState<string | null>(null);
  const [experiment, setExperiment] = useState<DatasetPreview | null>(null);
  const [capital, setCapital] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [starterError, setStarterError] = useState<string | null>(null);
  const check = useRef<AbortController | null>(null);
  useEffect(() => () => check.current?.abort(), []);
  const [chartOpen, setChartOpen] = useState(false);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [result, setResult] = useState<LabRunResponse | null>(null);
  const submitting = useRef(false);
  const workspace = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    void listSavedStrategies().then(records => {
      if (active) setStrategies(records.filter(record => record.archived_at === null));
    }).catch((error: unknown) => {
      if (active) setStrategyError(error instanceof Error ? error.message : "Unable to load saved strategies. Retry the connection.");
    });
    return () => { active = false; };
  }, [strategyAttempt]);

  const saved = strategies?.find(record => record.id === strategyId);
  const starterSetup = starter ? { ...starterConfig(starter, poolId, interval),
    ...(capital === null ? {} : { initial_capital: capital }) } : null;
  const strategy = saved?.document ?? (starterSetup ? strategyFromBuilder(starterSetup) : null);
  const config = saved ? savedResearchConfig(saved.builder, saved.document, ENGINE_CATALOGUE) : starterSetup;
  const timeframe = strategy?.baseTimeframe ?? interval;
  const minimum = config ? minimumBuilderBars(config, strategy) : 60;
  const supported = isResearchTimeframe(timeframe);
  const chosenLive = chosen?.pool_id === poolId ? chosen : null;
  const chosenCoverage = chosenLive?.research?.timeframe === timeframe ? chosenLive.research : undefined;
  const selected = chosenCoverage ? chosenLive : null;
  const lookup = useResearchResource(!selected && poolId && supported ? researchPoolsUrl({ ...inspectableResearchCriteria(), q: poolId }, timeframe) : null, ResearchPoolsSchema);
  const cachedRow = lookup.resource.kind === "ready" ? lookup.resource.data.pools.find(row => row.pool_id === poolId) ?? null : null;
  const pool: MarketCandidate | null = chosenLive ?? cachedRow;
  const coverage = chosenCoverage ?? (cachedRow?.research.timeframe === timeframe ? cachedRow.research : undefined);
  const selection = { poolId, timeframe, start: timestamp(start), end: timestamp(end),
    baseMint: mint(pool?.base_token), quoteMint: mint(pool?.quote_token) };
  const rangeFirst = coverage?.first_ts ?? null;
  const rangeEnd = coverage?.last_ts != null ? coverage.last_ts + SECONDS[timeframe] : null;
  const rangeProblem = coverage === undefined ? null
    : coverage.provider !== "coingecko" ? "the candles are not verified CoinGecko history"
    : coverage.candle_count < minimum ? `it holds ${coverage.candle_count} candles, fewer than the ${minimum} this setup needs`
    : (coverage.gaps ?? 0) > 0 ? `${coverage.gaps} intervals have no candles`
    : coverage.flagged_candles > 0 ? `${coverage.flagged_candles} candles carry quality flags` : null;
  const available = rangeFirst !== null && rangeEnd !== null && rangeProblem === null ? { start: rangeFirst, end: rangeEnd } : null;
  const datesValid = Number.isFinite(selection.start) && Number.isFinite(selection.end) && selection.start >= 0 && selection.start < selection.end
    && selection.end - selection.start <= 366 * 86400 && selection.end + 15 <= openedAt
    && selection.start % SECONDS[timeframe] === 0 && selection.end % SECONDS[timeframe] === 0
    && (selection.end - selection.start) / SECONDS[timeframe] <= 40_000;
  const params = new URLSearchParams({ pool: poolId, timeframe, start: String(selection.start), end: String(selection.end) });
  const currentUrl = `/api/dataset?${params}`;
  const validated = validationUrl === currentUrl;
  const history = useResearchResource(validated ? validationUrl : null, DatasetPreviewSchema);
  const preview = experiment && datasetMatches(experiment, selection) ? experiment
    : validated && history.resource.kind === "ready" ? history.resource.data : null;
  const blocker = !datesValid ? `Choose dates aligned to ${timeframe} candles, up to 366 days apart. End before the last closed candle.` : historyBlocker(preview, selection, minimum);
  const issue = mode !== "live" ? "Example mode cannot validate real history. Open the cache-backed workspace to run a test."
    : !supported ? `History checks do not support ${timeframe}. Choose a strategy using 15m, 1h, 4h or 1d.`
    : !pool ? "Select a specific market to begin." : !strategy ? "Choose saved rules or a starter strategy."
    : !config ? "The saved assumptions could not be read. Review the strategy in the builder."
    : !presets.length ? "Risk settings unavailable. Reload the workspace."
    : (starter ? null : strategyError) ?? blocker;
  const request = !issue && preview && config && strategy ? researchRequest(config, strategy, presets, selection, preview) : null;
  const canRun = !!request && !running && stage === 3;
  const builderParams = new URLSearchParams({ interval: timeframe });
  if (poolId) builderParams.set("pool", poolId);
  if (starter) builderParams.set("starter", starter);
  if (capital !== null && starter) builderParams.set("capital", String(capital));
  if (preview && !blocker) {
    builderParams.set("start", String(selection.start));
    builderParams.set("end", String(selection.end));
  }
  const builderUrl = `/strategies/new?${builderParams}`;
  const editUrl = saved ? `${builderUrl}&edit=${encodeURIComponent(saved.id)}` : builderUrl;

  function move(next: number): void {
    if (submitting.current) return;
    check.current?.abort(); setChecking(false);
    setStage(next);
    requestAnimationFrame(() => {
      const heading = workspace.current?.querySelector<HTMLElement>("[data-stage]:not([hidden]) h2");
      if (heading) { heading.tabIndex = -1; heading.focus({ preventScroll: true }); }
      window.scrollTo({ top: 0, behavior: "instant" });
    });
  }
  function invalidate(): void {
    check.current?.abort(); setChecking(false); setStarterError(null); setExperiment(null); setLoadError(null);
    setValidationUrl(null); setRunError(null); setChartOpen(false);
  }
  async function openExperiment(choice?: HistoryChoice): Promise<void> {
    if (checking) return;
    invalidate();
    const controller = new AbortController();
    check.current = controller;
    setChecking(true);
    try {
      const candidate = choice ? await loadHistory(choice, controller.signal) : await findExperiment(openedAt, controller.signal);
      if (controller.signal.aborted) return;
      const { pool, interval, preview } = candidate;
      if (!saved) {
        setStrategyId(""); setStarter(choice && starter ? starter : "ema");
        setCapital(choice?.capital ?? null);
      }
      setInterval(interval);
      setPoolId(pool.pool_id); setChosen(pool); setExperiment(preview);
      setStart(inputDate(preview.dataset.requested_start)); setEnd(inputDate(preview.dataset.requested_end));
      const checked = { poolId: pool.pool_id, timeframe: interval, start: preview.dataset.requested_start,
        end: preview.dataset.requested_end, baseMint: mint(pool.base_token), quoteMint: mint(pool.quote_token) };
      const required = saved ? minimum : minimumBuilderBars(starterConfig(starter ?? "ema", pool.pool_id, interval));
      move(historyBlocker(preview, checked, required) ? 2 : 3);
    } catch (error) {
      if (!controller.signal.aborted) (choice ? setLoadError : setStarterError)(error instanceof Error && error.name === "Error"
        ? error.message : "Could not verify the cached experiment. Retry or select a market below.");
    } finally {
      if (!controller.signal.aborted) setChecking(false);
    }
  }
  function changePool(next: string, row: MarketCandidate | null): void {
    if (next !== poolId) {
      invalidate();
      const dates = config?.pool_id === next ? config.history_window : null;
      const observed = row?.research ? starterWindow({ ...row.research, source: row.research.provider }, openedAt, minimum) : null;
      const window = dates ?? observed;
      if (window) { setStart(inputDate(window.start)); setEnd(inputDate(window.end)); }
    }
    setChosen(row); setPoolId(next);
  }
  function chooseRange(first: number, last: number): void {
    setStart(inputDate(first)); setEnd(inputDate(last)); invalidate();
  }
  function chooseSaved(id: string): void {
    setStrategyId(id); setStarter(null); invalidate();
  }
  async function run(): Promise<void> {
    if (submitting.current || !canRun || !request) return;
    submitting.current = true; setRunning(true); setRunError(null);
    try {
      const completed = await postRun(request, mode);
      if (completed.mode !== "live" || completed.run.manifest.validation.datasets?.[poolId]?.fingerprint !== request.dataset?.fingerprint) {
        throw new Error("The result does not match the reviewed data. Check Runs before trying again.");
      }
      setResult(completed);
      window.history.replaceState(null, "", `/lab?run=${encodeURIComponent(completed.run.run_id)}`);
      window.scrollTo(0, 0);
    } catch (error) {
      setRunError(error instanceof Error && !(error instanceof TypeError) ? error.message : "The connection was interrupted. Check Runs before retrying.");
    } finally { submitting.current = false; setRunning(false); }
  }

  if (result) return <CompletedRun data={result} onNew={() => { setResult(null); window.history.replaceState(null, "", "/lab"); }} />;

  return <div className="min-w-0 space-y-5">
    <PageHeader title="Strategy Lab" subtitle="Test a strategy on historical Solana DEX prices before risking capital."
      actions={<Link className={linkStyle} href={builderUrl}><HugeiconsIcon icon={FunctionIcon} size={17} aria-hidden />Create strategy</Link>} />
    <QuickGuide onStage={move} />
    <WorkflowSteps label="Research stages" current={stage} disabled={running} onChange={move} steps={[
      { label: "Choose market", short: "Market", complete: !!pool },
      { label: "Configure strategy", short: "Strategy", complete: !!config },
      { label: "Validate history", short: "History", complete: !!preview && !blocker },
      { label: "Review & run", short: "Review" },
    ]} />
    <div className="workflow-layout">
      <div ref={workspace} className="min-w-0 space-y-4">
        <div data-stage hidden={stage !== 0} className="space-y-4">
          {mode === "live" && supported && (!strategyId || saved) ? <>
            <PoolHistoryForm key={`${poolId}:${timeframe}:${strategyId}`} poolId={poolId} interval={timeframe}
              capital={config?.initial_capital ?? capital ?? 1000} openedAt={openedAt} loading={checking}
              baseMint={mint(pool?.base_token)} quoteMint={mint(pool?.quote_token)}
              locked={!!saved} onEdit={invalidate} onLoad={choice => void openExperiment(choice)} />
            {loadError ? <p role="alert" className="text-sm text-warn">{loadError}</p> : null}
          </> : null}
          {mode === "fixtures" ? <section className="workflow-panel"><h2 className="text-xl font-medium">Example workspace</h2><p className="mt-2 text-muted">{issue}</p></section> :
            <ResearchMarketSelector timeframe={timeframe} selectedId={poolId} minimum={minimum} disabled={running || checking}
              onInterval={strategy ? undefined : next => { if (interval !== next) { setInterval(next); setPoolId(""); setChosen(null); invalidate(); } }} onSelect={row => changePool(row.pool_id, row)} />}
        </div>
        {stage === 1 ? <section data-stage id="strategy-selection" className="workflow-panel space-y-4">
          <h2 className="text-xl font-semibold">Configure a strategy</h2>
          <p className="text-sm leading-6 text-muted">Use a starter on {interval} candles or open the builder to edit rules and costs. Starters use the standard spot account.</p>
          <ul className="divide-y divide-line border-y border-line">{STARTERS.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div className="min-w-0 flex-[1_1_18rem]"><h3 className="font-semibold">{item.name}</h3><p className="mt-1 text-sm leading-5 text-muted">{item.description}</p></div>
            <Button aria-pressed={starter === item.id} variant={starter === item.id ? "primary" : "secondary"} onClick={() => {
              if (starter !== item.id) { setStrategyId(""); setStarter(item.id); invalidate(); }
            }}>{starter === item.id ? "Selected" : `Use ${item.name}`}</Button>
          </li>)}</ul>
          <div className="flex flex-wrap gap-x-5"><Link href={`${builderUrl}&section=entry`} className={linkStyle}>Build with visual rules</Link>
            <Link href={`${editUrl}&section=advanced`} className={linkStyle}>Open advanced configuration</Link></div>
          {strategy ? <><h3 className="font-medium">{strategy.name} · {timeframe}</h3><RuleReview strategy={strategy} />
            {config ? <p className="text-sm text-muted">Risk limit per trade: {config.risk_pct}%</p> : null}
            <Link href={editUrl} className={linkStyle}>{saved ? "Edit in strategy builder" : "Customise and save starter"}</Link>
            {config?.pool_id && config.pool_id !== poolId ? <Button onClick={() => changePool(config.pool_id, null)}>Use strategy’s saved pool</Button> : null}
            <details><summary>Complete saved rules</summary><pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs text-muted" tabIndex={0} aria-label="Complete saved strategy document">{JSON.stringify(strategy, null, 2)}</pre></details></> : null}
        </section> : null}
        {stage === 2 ? <section data-stage className="workflow-panel space-y-4" aria-labelledby="history-heading">
          <h2 id="history-heading" className="text-xl font-semibold">Historical data readiness</h2>
          {pool && coverage ? <>
            <PoolIdentity pool={pool} poolId={poolId} />
            <p className="text-sm leading-6 text-muted">{coverage.candle_count.toLocaleString("en-GB")} cached {timeframe} candles with {coverage.gaps ?? 0} missing intervals and {coverage.flagged_candles} flagged. This setup needs at least {minimum} candles to initialise its indicators and test signals.</p>
            {rangeFirst !== null && rangeEnd !== null ? <div className="space-y-2">
              <p className="tnum text-sm">{utc(rangeFirst)} to {utc(rangeEnd)} (exclusive)</p>
              {available ? <Button onClick={() => chooseRange(available.start, available.end)}>Use this pool’s verified range</Button>
                : <p className="max-w-prose text-xs leading-5 text-warn">Not offered as a shortcut: {rangeProblem}. Validate the exact dates below instead.</p>}
            </div> : <p className="text-warn">No candles at this interval. Choose another pool or a shorter period.</p>}
            {blocker ? <Button onClick={() => move(0)}>Load another period or pool</Button> : null}
            {config?.history_window && poolId === config.pool_id ? <Button onClick={() => chooseRange(config.history_window!.start, config.history_window!.end)}>Use strategy’s saved dates</Button> : null}
            <fieldset className="grid min-w-0 gap-4 sm:grid-cols-2"><legend className="sr-only">Exact historical range</legend>
              <label className="min-w-0 space-y-2 text-sm text-muted"><span>Start (UTC, inclusive)</span><input type="datetime-local" autoComplete="off" className="workflow-field" value={start} onChange={event => { setStart(event.target.value); invalidate(); }} /></label>
              <label className="min-w-0 space-y-2 text-sm text-muted"><span>End (UTC, exclusive)</span><input type="datetime-local" autoComplete="off" className="workflow-field" value={end} onChange={event => { setEnd(event.target.value); invalidate(); }} /></label>
            </fieldset>
            <Button variant={preview ? "secondary" : "primary"} disabled={!datesValid || !supported || !config || (validated && history.resource.kind === "loading")} onClick={() => { setExperiment(null); setValidationUrl(currentUrl); history.retry(); setChartOpen(false); setRunError(null); }}>Validate historical data</Button>
            {validated && history.resource.kind === "loading" ? <div role="status" className="space-y-2"><p>Checking source and candle coverage…</p><div className="h-20 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /></div> : null}
            {validated && history.resource.kind === "error" ? <div role="alert"><p className="text-warn">{history.resource.message}</p><Button onClick={history.retry}>Retry history</Button></div> : null}
            {preview ? <DatasetDetails preview={preview} /> : null}
            {(!datesValid || preview) && blocker ? <p role="status" className="text-warn">{blocker}</p> : null}
            {preview && !blocker ? <Button onClick={() => setChartOpen(!chartOpen)} aria-expanded={chartOpen}>{chartOpen ? "Close market chart" : "Inspect validated market chart"}</Button> : null}
            {preview && !blocker && chartOpen ? <PriceChart candles={preview.candles} bucketSeconds={SECONDS[timeframe]} frameKey={preview.dataset.fingerprint} trades={[]} liquidations={[]} showEvents={false} precision={6} label={pool.name ?? poolId} timeframeLabel={timeframe} groups={[]} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={() => {}} initialBars={150} /> : null}
          </> : pool ? <div className="space-y-3">
            <PoolIdentity pool={pool} poolId={poolId} />
            <p className="max-w-prose text-sm leading-6 text-warn">No {timeframe} candles are cached for this exact pool yet. Load its history at the market step, then validate the dates. Dates are never shortened automatically.</p>
            <Button onClick={() => move(0)}>Load this pool’s history</Button>
          </div> : <p className="text-muted">{issue}</p>}
        </section> : null}
        {stage === 3 ? <section data-stage className="workflow-panel space-y-4">
          <h2 className="text-xl font-semibold">Review your backtest</h2>
          {request && preview && strategy && config ? <>
            <h3 className="font-medium">{strategy.name} · {pool?.name ?? poolId} · {timeframe}</h3>
            <p className="break-all text-sm text-muted">CoinGecko · {pool?.dex ?? "DEX unavailable"} · Pool {pool?.address ?? poolId}</p>
            <p className="break-all text-xs text-muted">Base token {pool?.base_token ?? "unavailable"} · quote token {pool?.quote_token ?? "unavailable"}</p>
            <p className="tnum text-sm text-muted">{utc(selection.start)} to {utc(selection.end)} (exclusive) · {preview.dataset.candle_count} verified candles · {preview.dataset.missing_intervals} missing intervals · {preview.dataset.flagged_candles} flagged</p>
            <p className="text-sm text-muted">Retrieved {utc(preview.dataset.retrieved_at)}. Indexed coverage may omit delisted pools.</p>
            <RuleReview strategy={strategy} />
            <h3 className="border-t border-line pt-4 font-semibold">Risk and execution costs</h3>
            <dl className="workflow-facts">
              <div><dt>Account</dt><dd>{config.direction === "long" ? "Spot · long only" : "Synthetic cross-margin · 1×"}</dd></div>
              <div><dt>Starting capital</dt><dd>{formatUsd(config.initial_capital)}</dd></div>
              <div><dt>Maximum positions</dt><dd>{config.max_positions}</dd></div>
              <div><dt>Daily loss / drawdown limits</dt><dd>{request.risk?.daily_loss_limit_pct}% / {request.risk?.max_drawdown_pct}%</dd></div>
              <div><dt>Fee / base slippage per side</dt><dd>{config.fee_bps} / {config.slippage_bps} bps</dd></div>
              {config.direction === "both" ? <div><dt>Daily borrow / maintenance / liquidation</dt><dd>{request.risk?.borrow_rate_bps_per_day} bps / {request.risk?.maintenance_margin_pct}% / {request.risk?.liquidation_fee_bps} bps</dd></div> : null}
            </dl>
            <p className="text-sm leading-6 text-muted">100 basis points (bps) = 1%. Each fill adds $0.02 and impact of 100 bps × notional / prior candle volume. Next-open orders share a 5% participation limit per pool. Entries may shrink. Exits may fail and leave inventory marked at the last close.</p>
            <Warnings preview={preview} />
            {!running ? <Link href={`${editUrl}&section=risk`} className={linkStyle}>Edit risk and costs in builder</Link> : null}
          </> : <p className="text-muted">{issue}</p>}
        </section> : null}
        <div className="flex flex-wrap items-center justify-between gap-2">
          {stage > 0 ? <Button disabled={running} variant="quiet" onClick={() => move(stage - 1)}>Back</Button> : null}
          {stage < 3 && (stage === 0 ? pool : stage === 1 ? config && pool : request) ? <Button className="ml-auto max-sm:w-full" variant="primary" onClick={() => move(stage + 1)}>
            {["Continue to strategy", "Continue to history", "Review backtest"][stage]}<HugeiconsIcon icon={ArrowRight01Icon} size={17} aria-hidden />
          </Button> : null}
        </div>
      </div>
      <aside className="min-w-0 space-y-4 lg:sticky lg:top-5">
        <section id="run-readiness" aria-busy={running} className="workflow-panel space-y-4">
          <h2 className="text-lg font-semibold">{running ? "Backtest running" : canRun ? "Backtest ready" : "Backtest setup"}</h2>
          <dl className="workflow-facts">
            <div><dt>Market</dt><dd>{pool?.name ?? (poolId ? "Checking identity" : "Not selected")}</dd></div>
            <div><dt>Interval</dt><dd>{pool || strategy ? timeframe : "Not validated"}</dd></div>
            <div><dt>Strategy</dt><dd>{strategy?.name ?? "Not selected"}</dd></div>
            <div><dt>History</dt><dd className={preview && !blocker ? "text-pos" : "text-muted"}>{preview && !blocker ? `${preview.dataset.candle_count} verified candles` : "Not validated"}</dd></div>
          </dl>
          {strategyError ? <div role="alert" className="space-y-2 text-sm"><p className="text-warn">{strategyError}</p><Button disabled={running} onClick={() => { setStrategyError(null); setStrategyAttempt(value => value + 1); }}>Retry strategies</Button></div>
            : strategies === null ? <p role="status" className="text-sm text-muted">Loading saved strategies…</p>
            : stage < 2 && strategies.length ? <label className="block space-y-2 text-sm text-muted"><span>Saved strategy</span><select className="workflow-field" value={strategyId} onChange={event => chooseSaved(event.target.value)}>
              <option value="">Choose a strategy</option>{strategies.map(record => <option key={record.id} value={record.id}>{record.document.name} · {record.document.baseTimeframe}</option>)}
            </select></label> : null}
          {strategyId && strategies && !saved ? <p role="alert" className="text-warn">This strategy is archived or unavailable here. Choose another strategy.</p> : null}
          {poolId && supported && !pool && lookup.resource.kind !== "loading" ? <div role="alert"><p className="text-warn">Pool identity unavailable. Search again or retry this address.</p><Button onClick={lookup.retry}>Retry pool identity</Button></div> : null}
          <p role="status" className="text-sm leading-6 text-muted">{running ? "Simulating closed candles. Keep this page open until the result is stored." : request ? stage === 3 ? "History validated. Review the rules and costs before starting the simulation." : "History validated. Continue to review the assumptions." : issue}</p>
          {stage !== 0 && !pool && supported ? <Button onClick={() => move(0)}>Choose market</Button> : stage !== 1 && (!supported || (stage > 1 && !config)) ? <Button onClick={() => move(1)}>Choose strategy</Button> : stage === 3 && blocker ? <Button onClick={() => move(2)}>Check history</Button> : null}
          <Button className="w-full" variant="primary" disabled={!canRun} onClick={() => void run()}>{running ? "Running backtest…" : "Run backtest"}</Button>
          {!strategy && !running ? <p className="text-xs leading-5 text-muted">Performance figures are not shown for an unexecuted setup.</p> : null}
          {runError ? <p role="alert" className="text-sm leading-6 text-warn">Backtest failed: {runError} <Link className={linkStyle} href="/runs">Check run history</Link></p> : null}
        </section>
        {stage === 0 && mode === "live" && !poolId && !strategyId && !starter ? <section aria-label="Historical starter" className="space-y-2 px-1 pt-2">
          <h2 className="text-base font-semibold">Try an EMA crossover on cached history</h2>
          <p className="text-sm leading-5 text-muted">Find a verified period and review the pool and 20/50 crossover rules before running.</p>
          <Button disabled={checking || !presets.length} onClick={() => void openExperiment()}>{checking ? "Checking history…" : "Open cached experiment"}</Button>
          {checking ? <p role="status" className="text-sm text-muted">Validating closed candles, source and coverage…</p> : null}
          {starterError ? <p role="alert" className="text-sm text-warn">{starterError}</p> : null}
        </section> : null}
      </aside>
    </div>
    <footer className="flex flex-wrap items-center justify-between gap-x-4 border-t border-line text-xs text-muted">
      <p>Cached market data by <a className={linkStyle} href="https://www.coingecko.com/">CoinGecko</a></p>
      <Link className={linkStyle} href="/synthetic"><HugeiconsIcon icon={ChartLineIcon} size={17} aria-hidden />Synthetic Market Lab</Link>
    </footer>
  </div>;
}

function PoolIdentity({ pool, poolId }: { pool: MarketCandidate; poolId: string }): ReactElement {
  return <>
    <p>{pool.name ?? poolId} · Solana · {pool.dex ?? "DEX unavailable"}</p>
    <details className="text-sm text-muted"><summary>Pool and token identity</summary><dl className="workflow-facts break-all">
      <div><dt>Pool address</dt><dd>{pool.address}</dd></div>
      <div><dt>Base token</dt><dd>{pool.base_token ?? "Unavailable"}</dd></div>
      <div><dt>Quote token</dt><dd>{pool.quote_token ?? "Unavailable"}</dd></div>
    </dl></details>
  </>;
}

function Warnings({ preview: { dataset } }: { preview: DatasetPreview }): ReactElement {
  return <div className="space-y-1 text-sm text-warn">
    {dataset.missing_intervals > 0 ? <p>{dataset.missing_intervals} intervals have no candles. Gaps are left empty.</p> : null}
    {dataset.warnings.map(warning => <p key={warning}>{warning}</p>)}
  </div>;
}

function DatasetDetails({ preview }: { preview: DatasetPreview }): ReactElement {
  const data = preview.dataset;
  return <div className="min-w-0 space-y-2 border-t border-line pt-4">
    <h3 className="font-medium">Dataset evidence</h3>
    <dl className="workflow-facts">
      <div><dt>Source</dt><dd>{data.provider === "coingecko" ? "Verified CoinGecko history" : data.provider === "fixture" ? "Synthetic sample" : "Unverified local cache"}</dd></div>
      <div><dt>Actual dates</dt><dd>{utc(data.actual_start)} to {utc(data.actual_end)}</dd></div>
      <div><dt>Candles / missing intervals</dt><dd>{data.candle_count} / {data.missing_intervals}</dd></div>
    </dl>
    <Warnings preview={preview} />
    <details className="text-sm leading-6 text-muted"><summary>Advanced diagnostics</summary>
      <p>Requested: {utc(data.requested_start)} to {utc(data.requested_end)}. Flagged candles: {data.flagged_candles}. Retrieved: {utc(data.retrieved_at)}.</p>
      <p className="break-all font-mono text-xs">Fingerprint: {data.fingerprint}</p>
    </details>
  </div>;
}
