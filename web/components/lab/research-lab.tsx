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
import { fetchAccess } from "@/lib/auth/wallet";
import type { Access } from "@/lib/contract/api";
import { SignInPanel } from "@/components/shell/sign-in-panel";
import { findExperiment } from "@/lib/lab/cached-experiment";
import type { MarketCandidate } from "@/lib/lab/discovery";
import { loadHistory } from "@/lib/lab/history";
import { datasetMatches, historyBlocker, mint, runBlockers, starterWindow, strategyStatusLabel, utc, type StrategyLifecycleState } from "@/lib/lab/readiness";
import { researchRequest, STARTERS, starterConfig, type Starter } from "@/lib/lab/setup";
import {
  assetCandidateFromCatalogue, assetCoverage, coinIdOfInstrument, isAssetInstrument,
  loadAssetHistory, type AssetCandidate, type AssetHistoryChoice,
} from "@/lib/lab/asset";
import { MarketAssetsSchema } from "@/lib/markets/contracts";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { minimumBuilderBars, strategyFromBuilder } from "@/lib/strategy-builder";
import { savedResearchConfig } from "@/lib/strategy-projection";

import { CompletedRun } from "./completed-run";
import { PriceChart } from "./price-chart";
import { inspectableResearchCriteria, isResearchTimeframe, ResearchMarketSelector, researchPoolsUrl, type ResearchTimeframe } from "./research-market-selector";
import { AssetHistoryForm } from "./asset-history-form";
import { AssetMarketSelector, type AssetTimeframe } from "./asset-market-selector";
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
  const [instrumentKind, setInstrumentKind] = useState<"pool" | "asset">(isAssetInstrument(initialPoolId) ? "asset" : "pool");
  const [assetCandidate, setAssetCandidate] = useState<AssetCandidate | null>(null);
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
  const [access, setAccess] = useState<Access | null>(null);
  const [accessError, setAccessError] = useState("");
  const [accessChecking, setAccessChecking] = useState(mode === "live");
  const loadAccess = (): void => {
    if (mode !== "live") { setAccessChecking(false); return; }
    setAccessChecking(true);
    void fetchAccess()
      .then(value => { setAccess(value); setAccessError(""); })
      .catch(() => setAccessError("Account service unavailable. Sign-in is checked again when you run or save."))
      .finally(() => setAccessChecking(false));
  };
  useEffect(() => {
    if (mode !== "live") return;
    let active = true;
    void fetchAccess()
      .then(value => { if (active) { setAccess(value); setAccessError(""); } })
      .catch(() => { if (active) setAccessError("Account service unavailable. Sign-in is checked again when you run or save."); })
      .finally(() => { if (active) setAccessChecking(false); });
    return () => { active = false; };
  }, [mode]);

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
  const isAsset = isAssetInstrument(poolId);
  const assetCoinId = coinIdOfInstrument(poolId);
  const assetLookup = useResearchResource(isAsset && !assetCandidate && assetCoinId !== null
    ? `/api/markets/assets?${new URLSearchParams({ kind: "crypto", q: assetCoinId, limit: "100", offset: "0" })}` : null, MarketAssetsSchema);
  const lookedUpAsset = assetLookup.resource.kind === "ready"
    ? assetLookup.resource.data.assets.find(asset => asset.provider_asset_id === assetCoinId) : undefined;
  const selectedAsset: AssetCandidate | null = assetCandidate?.instrumentId === poolId
    ? assetCandidate : lookedUpAsset ? assetCandidateFromCatalogue(lookedUpAsset) : null;
  const assetTimeframeOk = !isAsset || timeframe === "1h" || timeframe === "1d";
  const lookup = useResearchResource(!selected && poolId && supported && !isAsset ? researchPoolsUrl({ ...inspectableResearchCriteria(), q: poolId }, timeframe) : null, ResearchPoolsSchema);
  const cachedRow = lookup.resource.kind === "ready" ? lookup.resource.data.pools.find(row => row.pool_id === poolId) ?? null : null;
  const pool: MarketCandidate | null = chosenLive ?? cachedRow;
  const coverage = chosenCoverage ?? (cachedRow?.research.timeframe === timeframe ? cachedRow.research : undefined)
    ?? (selectedAsset ? assetCoverage(selectedAsset, timeframe) : undefined);
  const hasInstrument = pool !== null || selectedAsset !== null;
  const instrumentName = pool?.name ?? selectedAsset?.name ?? null;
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
    : !assetTimeframeOk ? "Asset reference data is native 1h or 1d. Choose a strategy using 1h or 1d."
    : !hasInstrument ? "Select a specific market to begin." : !strategy ? "Choose saved rules or a starter strategy."
    : !config ? "The saved assumptions could not be read. Review the strategy in the builder."
    : !presets.length ? "Risk settings unavailable. Reload the workspace."
    : (starter ? null : strategyError) ?? blocker;
  const request = !issue && preview && config && strategy ? researchRequest(config, strategy, presets, selection, preview) : null;
  const signInRequired = mode === "live" && access?.sign_in_required === true;
  const canRun = !!request && !running && stage === 3 && !signInRequired;
  const strategyState: StrategyLifecycleState = saved ? "saved"
    : starter ? "starter-unsaved"
    : strategyId && strategies && !saved ? "invalid" : "none";
  const readinessBlockers = runBlockers({
    signInRequired,
    hasInstrument,
    strategyState,
    historyState: preview && !blocker ? "validated" : preview ? "invalid" : "not-validated",
    historyProblem: blocker,
    stage,
  });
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
    setInstrumentKind("pool"); setAssetCandidate(null);
    setChosen(row); setPoolId(next);
  }
  function changeAsset(candidate: AssetCandidate): void {
    if (candidate.instrumentId !== poolId) {
      invalidate();
      const row = assetCoverage(candidate, timeframe);
      const observed = row ? starterWindow(
        { timeframe: row.timeframe, source: row.provider, candle_count: row.candle_count, first_ts: row.first_ts, last_ts: row.last_ts },
        openedAt, minimum) : null;
      if (observed) { setStart(inputDate(observed.start)); setEnd(inputDate(observed.end)); }
    }
    setInstrumentKind("asset"); setChosen(null);
    setAssetCandidate(candidate); setPoolId(candidate.instrumentId);
  }
  function changeKind(kind: "pool" | "asset"): void {
    if (kind === instrumentKind) return;
    invalidate();
    setInstrumentKind(kind); setChosen(null); setAssetCandidate(null); setPoolId("");
    if (kind === "asset" && interval !== "1h" && interval !== "1d") setInterval("1h");
  }
  async function openAssetExperiment(choice: AssetHistoryChoice): Promise<void> {
    if (checking) return;
    invalidate();
    const controller = new AbortController();
    check.current = controller;
    setChecking(true);
    try {
      const preview = await loadAssetHistory(choice, controller.signal);
      if (controller.signal.aborted) return;
      if (!saved) {
        setStrategyId(""); setStarter(starter ?? "ema");
        setCapital(choice.capital);
      }
      setInterval(choice.timeframe);
      setInstrumentKind("asset");
      setPoolId(`coin:${choice.coinId}`);
      setAssetCandidate(current => ({
        assetId: `coingecko:crypto:${choice.coinId}`, coinId: choice.coinId,
        instrumentId: `coin:${choice.coinId}`, symbol: choice.symbol, name: choice.name,
        rank: current?.coinId === choice.coinId ? current.rank : null,
        history: {
          ...(current?.coinId === choice.coinId ? current.history : {}),
          [choice.timeframe]: {
            candles: preview.dataset.candle_count,
            first_ts: preview.dataset.actual_start,
            last_ts: preview.dataset.actual_end === null ? null : preview.dataset.actual_end - (choice.timeframe === "1d" ? 86_400 : 3_600),
            retrieved_at: preview.dataset.retrieved_at,
          },
        },
      }));
      setExperiment(preview);
      setStart(inputDate(preview.dataset.requested_start)); setEnd(inputDate(preview.dataset.requested_end));
      const checked = { poolId: `coin:${choice.coinId}`, timeframe: choice.timeframe, start: preview.dataset.requested_start, end: preview.dataset.requested_end };
      const required = saved ? minimum : minimumBuilderBars(starterConfig(starter ?? "ema", `coin:${choice.coinId}`, choice.timeframe));
      move(historyBlocker(preview, checked, required) ? 2 : 3);
    } catch (error) {
      if (!controller.signal.aborted) setLoadError(error instanceof Error && error.name === "Error"
        ? error.message : "Could not verify the asset history. Retry or select an asset below.");
    } finally {
      if (!controller.signal.aborted) setChecking(false);
    }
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
    <PageHeader title="Strategy Lab" subtitle="Test a strategy on historical Solana pool or asset reference prices before risking capital."
      actions={<Link className={linkStyle} href={builderUrl}><HugeiconsIcon icon={FunctionIcon} size={17} aria-hidden />Create strategy</Link>} />
    <QuickGuide onStage={move} />
    <WorkflowSteps label="Research stages" current={stage} disabled={running} onChange={move} steps={[
      { label: "Choose market", short: "Market", complete: hasInstrument },
      { label: "Configure strategy", short: "Strategy", complete: !!config },
      { label: "Validate history", short: "History", complete: !!preview && !blocker },
      { label: "Review & run", short: "Review" },
    ]} />
    <div className="workflow-layout">
      <div ref={workspace} className="min-w-0 space-y-4">
        <div data-stage hidden={stage !== 0} className="space-y-4">
          {mode === "live" ? <fieldset className="flex gap-1 rounded-input border border-line-strong p-1" aria-label="Research market type">
            <legend className="sr-only">Research market type</legend>
            {(["pool", "asset"] as const).map(kind => (
              <button key={kind} type="button" aria-pressed={instrumentKind === kind} disabled={running}
                className={`min-h-11 flex-1 rounded-md px-4 text-sm font-medium ${instrumentKind === kind ? "bg-accent text-accent-ink" : "text-muted hover:text-ink"}`}
                onClick={() => changeKind(kind)}>
                {kind === "pool" ? "Solana pools" : "Asset reference prices"}
              </button>
            ))}
          </fieldset> : null}
          {mode === "live" && supported && assetTimeframeOk && (!strategyId || saved) ? (isAsset && selectedAsset ? <>
            <AssetHistoryForm key={`${poolId}:${timeframe}:${strategyId}`} candidate={selectedAsset}
              interval={timeframe === "1d" ? "1d" : "1h"}
              capital={config?.initial_capital ?? capital ?? 1000} openedAt={openedAt} loading={checking}
              locked={!!saved} onEdit={invalidate} onLoad={choice => void openAssetExperiment(choice)} />
            {loadError ? <p role="alert" className="text-sm text-warn">{loadError}</p> : null}
          </> : instrumentKind === "pool" && !isAsset ? <>
            <PoolHistoryForm key={`${poolId}:${timeframe}:${strategyId}`} poolId={poolId} interval={timeframe}
              capital={config?.initial_capital ?? capital ?? 1000} openedAt={openedAt} loading={checking}
              baseMint={mint(pool?.base_token)} quoteMint={mint(pool?.quote_token)}
              locked={!!saved} onEdit={invalidate} onLoad={choice => void openExperiment(choice)} />
            {loadError ? <p role="alert" className="text-sm text-warn">{loadError}</p> : null}
          </> : null) : null}
          {mode === "fixtures" ? <section className="workflow-panel"><h2 className="text-xl font-medium">Example workspace</h2><p className="mt-2 text-muted">{issue}</p></section> :
            instrumentKind === "asset" ? <AssetMarketSelector timeframe={timeframe === "1d" ? "1d" : "1h"} selectedInstrumentId={poolId} disabled={running || checking}
              timeframeLocked={!!strategy}
              onTimeframe={(next: AssetTimeframe) => { if (interval !== next) { setInterval(next); invalidate(); } }}
              onSelect={changeAsset} /> :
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
            <Link href={`${editUrl}&section=advanced`} className={linkStyle}>Import strategy JSON or open advanced configuration</Link></div>
          {starter && !saved ? <p className="max-w-prose text-sm leading-6 text-muted">This starter is <span className="text-ink">not saved</span>. You can run it as-is from here, or customise and save it in the builder to keep this exact configuration. JSON import lives in the builder: apply the document there, then save it.</p> : null}
          {strategy ? <><h3 className="font-medium">{strategy.name} · {timeframe}</h3><RuleReview strategy={strategy} />
            {config ? <p className="text-sm text-muted">Risk limit per trade: {config.risk_pct}%</p> : null}
            <Link href={editUrl} className={linkStyle}>{saved ? "Edit in strategy builder" : "Customise and save starter"}</Link>
            {config?.pool_id && config.pool_id !== poolId && !isAssetInstrument(config.pool_id) ? <Button onClick={() => changePool(config.pool_id!, null)}>Use strategy’s saved pool</Button> : null}
            {config?.pool_id && config.pool_id !== poolId && isAssetInstrument(config.pool_id) ? <Button onClick={() => { invalidate(); setInstrumentKind("asset"); setChosen(null); setAssetCandidate(null); setPoolId(config.pool_id!); }}>Use strategy’s saved asset</Button> : null}
            <details><summary>Complete saved rules</summary><pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs text-muted" tabIndex={0} aria-label="Complete saved strategy document">{JSON.stringify(strategy, null, 2)}</pre></details></> : null}
        </section> : null}
        {stage === 2 ? <section data-stage className="workflow-panel space-y-4" aria-labelledby="history-heading">
          <h2 id="history-heading" className="text-xl font-semibold">Historical data readiness</h2>
          {hasInstrument && coverage ? <>
            {isAsset && selectedAsset ? <AssetIdentity candidate={selectedAsset} /> : pool ? <PoolIdentity pool={pool} poolId={poolId} /> : null}
            <p className="text-sm leading-6 text-muted">{coverage.candle_count.toLocaleString("en-GB")} cached {timeframe} candles with {coverage.gaps ?? 0} missing intervals and {coverage.flagged_candles} flagged. This setup needs at least {minimum} candles to initialise its indicators and test signals.</p>
            {rangeFirst !== null && rangeEnd !== null ? <div className="space-y-2">
              <p className="tnum text-sm">{utc(rangeFirst)} to {utc(rangeEnd)} (exclusive)</p>
              {available ? <Button onClick={() => chooseRange(available.start, available.end)}>{isAsset ? "Use this asset’s verified range" : "Use this pool’s verified range"}</Button>
                : <p className="max-w-prose text-xs leading-5 text-warn">Not offered as a shortcut: {rangeProblem}. Validate the exact dates below instead.</p>}
            </div> : <p className="text-warn">No candles at this interval. Choose another {isAsset ? "asset" : "pool"} or a shorter period.</p>}
            {blocker ? <Button onClick={() => move(0)}>{isAsset ? "Load another period or asset" : "Load another period or pool"}</Button> : null}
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
            {preview && !blocker && chartOpen ? <PriceChart candles={preview.candles} bucketSeconds={SECONDS[timeframe]} frameKey={preview.dataset.fingerprint} trades={[]} liquidations={[]} showEvents={false} precision={6} label={instrumentName ?? poolId} timeframeLabel={timeframe} groups={[]} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={() => {}} initialBars={150} /> : null}
          </> : hasInstrument ? <div className="space-y-3">
            {isAsset && selectedAsset ? <AssetIdentity candidate={selectedAsset} /> : pool ? <PoolIdentity pool={pool} poolId={poolId} /> : null}
            {isAsset ? <>
              <p className="max-w-prose text-sm leading-6 text-warn">No {timeframe} candles are cached for this asset yet. Load its history at the market step, then validate the dates. Dates are never shortened automatically.</p>
              <Button onClick={() => move(0)}>Load this asset’s history</Button>
            </> : <>
              <p className="max-w-prose text-sm leading-6 text-warn">No {timeframe} candles are cached for this exact pool yet. Load its history at the market step, then validate the dates. Dates are never shortened automatically.</p>
              <Button onClick={() => move(0)}>Load this pool’s history</Button>
            </>}
          </div> : <p className="text-muted">{issue}</p>}
        </section> : null}
        {stage === 3 ? <section data-stage className="workflow-panel space-y-4">
          <h2 className="text-xl font-semibold">Review your backtest</h2>
          {request && preview && strategy && config ? <>
            <h3 className="font-medium">{strategy.name} · {instrumentName ?? poolId} · {timeframe}</h3>
            {isAsset && selectedAsset ? <>
              <p className="break-all text-sm text-muted">CoinGecko · Asset reference price · {selectedAsset.name} ({selectedAsset.symbol.toUpperCase()})</p>
              <p className="break-all text-xs text-muted">Coin id {selectedAsset.coinId} · USD · {timeframe} OHLC · Volume unavailable · Aggregated reference series, not a venue quote</p>
            </> : <>
              <p className="break-all text-sm text-muted">CoinGecko · {pool?.dex ?? "DEX unavailable"} · Pool {pool?.address ?? poolId}</p>
              <p className="break-all text-xs text-muted">Base token {pool?.base_token ?? "unavailable"} · quote token {pool?.quote_token ?? "unavailable"}</p>
            </>}
            <p className="tnum text-sm text-muted">{utc(selection.start)} to {utc(selection.end)} (exclusive) · {preview.dataset.candle_count} verified candles · {preview.dataset.missing_intervals} missing intervals · {preview.dataset.flagged_candles} flagged</p>
            <p className="text-sm text-muted">Retrieved {utc(preview.dataset.retrieved_at)}.{isAsset ? " Coverage follows the stated provider range and interval limits." : " Indexed coverage may omit delisted pools."}</p>
            {isAsset && config.direction !== "long" ? <p role="alert" className="text-sm text-warn">This saved setup trades shorts. Asset reference runs cannot short an aggregated reference series, so the run will be refused until a long-only strategy is chosen. Long margin on a reference series is synthetic modelled borrowing on reference closes, not a venue margin account.</p> : null}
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
            {isAsset ? <p className="text-sm leading-6 text-muted">100 basis points (bps) = 1%. Asset reference fills use the configured fee plus fixed base slippage per side, with no network fee, no participation cap and no liquidity impact, because coin OHLC reports no volume or pool depth. Fills happen at the next open. Unsupported full exits retain inventory marked at the last close.</p>
              : <p className="text-sm leading-6 text-muted">100 basis points (bps) = 1%. Each fill adds $0.02 and impact of 100 bps × notional / prior candle volume. Next-open orders share a 5% participation limit per pool. Entries may shrink. Exits may fail and leave inventory marked at the last close.</p>}
            <Warnings preview={preview} />
            {!running ? <Link href={`${editUrl}&section=risk`} className={linkStyle}>Edit risk and costs in builder</Link> : null}
          </> : <p className="text-muted">{issue}</p>}
        </section> : null}
        <div className="flex flex-wrap items-center justify-between gap-2">
          {stage > 0 ? <Button disabled={running} variant="quiet" onClick={() => move(stage - 1)}>Back</Button> : null}
          {stage < 3 && (stage === 0 ? hasInstrument : stage === 1 ? config && hasInstrument : request) ? <Button className="ml-auto max-sm:w-full" variant="primary" onClick={() => move(stage + 1)}>
            {["Continue to strategy", "Continue to history", "Review backtest"][stage]}<HugeiconsIcon icon={ArrowRight01Icon} size={17} aria-hidden />
          </Button> : null}
        </div>
      </div>
      <aside className="min-w-0 space-y-4 lg:sticky lg:top-5">
        <section id="run-readiness" aria-busy={running} className="workflow-panel space-y-4">
          <h2 className="text-lg font-semibold">{running ? "Backtest running" : canRun ? "Backtest ready" : "Backtest setup"}</h2>
          <dl className="workflow-facts">
            <div><dt>Market</dt><dd>{instrumentName ?? (poolId ? "Checking identity" : "Not selected")}</dd></div>
            <div><dt>Interval</dt><dd>{hasInstrument || strategy ? `${timeframe}${supported ? "" : " · unsupported here"}` : "Not validated"}</dd></div>
            <div><dt>Strategy</dt><dd>{strategy ? `${strategy.name} · ${strategyStatusLabel(strategyState).toLowerCase()}` : "Not selected"}</dd></div>
            <div><dt>History</dt><dd className={preview && !blocker ? "text-pos" : "text-muted"}>{preview && !blocker ? `${preview.dataset.candle_count} verified candles` : "Not validated"}</dd></div>
          </dl>
          {signInRequired ? <div className="border-t border-line pt-4" id="lab-sign-in">
            <h3 className="mb-3 text-sm font-semibold">Sign in required</h3>
            <SignInPanel access={access} checking={accessChecking} serviceError={accessError} onRetryAccess={loadAccess} />
          </div> : null}
          {strategyError ? <div role="alert" className="space-y-2 text-sm"><p className="text-warn">{strategyError}</p><Button disabled={running} onClick={() => { setStrategyError(null); setStrategyAttempt(value => value + 1); }}>Retry strategies</Button></div>
            : strategies === null ? <p role="status" className="text-sm text-muted">Loading saved strategies…</p>
            : stage < 2 && strategies.length ? <label className="block space-y-2 text-sm text-muted"><span>Saved strategy</span><select className="workflow-field" value={strategyId} onChange={event => chooseSaved(event.target.value)}>
              <option value="">Choose a strategy</option>{strategies.map(record => <option key={record.id} value={record.id}>{record.document.name} · {record.document.baseTimeframe}</option>)}
            </select></label> : null}
          {strategyId && strategies && !saved ? <p role="alert" className="text-warn">This strategy is archived or unavailable here. Choose another strategy.</p> : null}
          {poolId && supported && !isAsset && !pool && lookup.resource.kind !== "loading" ? <div role="alert"><p className="text-warn">Pool identity unavailable. Search again or retry this address.</p><Button onClick={lookup.retry}>Retry pool identity</Button></div> : null}
          {isAsset && !selectedAsset && assetLookup.resource.kind !== "loading" ? <div role="alert"><p className="text-warn">Asset identity unavailable. Search the catalogue again or select the asset at the market step.</p><Button onClick={assetLookup.retry}>Retry asset identity</Button></div> : null}
          {running ? <p role="status" className="text-sm leading-6 text-muted">Simulating closed candles. Keep this page open until the result is stored.</p>
            : readinessBlockers.length ? <div className="space-y-2">
              <p className="text-sm font-medium text-ink">{stage === 3 ? "Not ready to run yet:" : "Still to do before you can run:"}</p>
              <ul id="run-blockers" className="space-y-2">
                {readinessBlockers.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 text-sm leading-6 text-muted">
                  <span className="min-w-0 flex-[1_1_12rem]">{item.message}</span>
                  {item.stage === null ? <Button variant="quiet" className="shrink-0 px-2 text-accent" onClick={() => document.getElementById("lab-sign-in")?.scrollIntoView({ block: "center" })}>Sign in</Button>
                    : item.stage !== stage ? <Button variant="quiet" className="shrink-0 px-2 text-accent" onClick={() => move(item.stage!)}>Go there</Button> : null}
                </li>)}
              </ul>
            </div>
            : <p role="status" className="text-sm leading-6 text-pos">{request && stage === 3 ? "Ready. Review the rules and costs, then run the simulation." : "History validated. Continue to review the assumptions."}</p>}
          <Button className="w-full" variant="primary" disabled={!canRun} aria-describedby={readinessBlockers.length ? "run-blockers" : undefined} onClick={() => void run()}>{running ? "Running backtest…" : "Run backtest"}</Button>
          {!canRun && !running && readinessBlockers.length === 0 && stage !== 3 ? <p className="text-xs leading-5 text-muted">Move to Review &amp; run when the summary above is complete.</p> : null}
          {!strategy && !running ? <p className="text-xs leading-5 text-muted">Performance figures are not shown for an unexecuted setup.</p> : null}
          {runError ? <p role="alert" className="text-sm leading-6 text-warn">Backtest failed: {runError} <Link className={linkStyle} href="/runs">Check run history</Link></p> : null}
        </section>
        {stage === 0 && mode === "live" && instrumentKind === "pool" && !poolId && !strategyId && !starter ? <section aria-label="Historical starter" className="space-y-2 px-1 pt-2">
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

function AssetIdentity({ candidate }: { candidate: AssetCandidate }): ReactElement {
  return <>
    <p>{candidate.name} ({candidate.symbol.toUpperCase()}) · CoinGecko asset reference price · USD</p>
    <details className="text-sm text-muted"><summary>Asset identity</summary><dl className="workflow-facts break-all">
      <div><dt>CoinGecko id</dt><dd>{candidate.coinId}</dd></div>
      <div><dt>Instrument</dt><dd>{candidate.instrumentId}</dd></div>
      <div><dt>Market-cap rank</dt><dd>{candidate.rank !== null ? candidate.rank : "Unavailable"}</dd></div>
      <div><dt>Series</dt><dd>Aggregated reference OHLC. Volume unavailable, not a venue quote.</dd></div>
    </dl></details>
  </>;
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
