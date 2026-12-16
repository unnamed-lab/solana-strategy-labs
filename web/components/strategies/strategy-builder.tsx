"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { cloneElement, useEffect, useId, useReducer, useRef, useState, type ReactElement, type ReactNode } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { BuilderSectionNav, EDITOR_STEPS } from "@/components/strategies/builder-section-nav";
import { Dialog } from "@/components/ui/overlay";
import { RuleReview } from "@/components/lab/rule-review";
import { DraftReview } from "@/components/strategies/draft-review";
import { Copilot } from "@/components/strategies/copilot";
import { StrategyImport } from "@/components/strategies/strategy-import";
import { AvailableHistory } from "@/components/strategies/available-history";
import { AssetHistoryForm } from "@/components/lab/asset-history-form";
import { AssetMarketSelector, type AssetTimeframe } from "@/components/lab/asset-market-selector";
import {
  assetCandidateFromCatalogue, coinIdOfInstrument, isAssetInstrument, loadAssetHistory,
  searchCachedAssets, type AssetCandidate, type AssetHistoryChoice,
} from "@/lib/lab/asset";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import { postRun, type LabRunResponse } from "@/lib/api/browser";
import { createSavedStrategy, getSavedStrategy, updateSavedStrategy } from "@/lib/api/strategies";
import { PoolsDocumentSchema, type IndicatorSpec, type PoolRow, type RiskPreset, type SavedStrategy } from "@/lib/contract";
import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { BuilderSchema, DEFAULT_BUILDER, OPERATOR_LABELS, BUILDER_OPERATORS,
  explainRules, indicatorQuery, initialIndicatorParams, minimumBuilderBars, operandLabel, strategyFromBuilder,
  type BuilderConfig, type BuilderRule } from "@/lib/strategy-builder";
import { researchRequest, starterConfig } from "@/lib/lab/setup";
import { executionIntervals, historyBlocker, isResearchTimeframe, RESEARCH_TIMEFRAMES } from "@/lib/lab/readiness";
import { formatPrice } from "@/lib/format";
import { INDICATOR_META, type IndicatorMeta } from "@/lib/indicators/catalogue";
import type { IndicatorGroup } from "@/lib/indicators/build";
import { sameStrategyMeaning, validateStrategy } from "@/lib/ai/strategy";
import { projectStrategy, SavedEditorMetadataSchema } from "@/lib/strategy-projection";
import { createStrategyEditor, strategyEditorReducer, type BuilderPatch } from "@/lib/strategy-editor";
import type { Condition, Strategy } from "@/lib/contract/strategy";

const CONTROL = "workflow-field";
const noop = (): void => {};
function inputDate(ts: number): string { return new Date(ts * 1000).toISOString().slice(0, 16); }
function timestamp(value: string): number { return Date.parse(`${value}:00Z`) / 1000; }
const SECONDS = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "1d": 86400 } as const;

interface Props {
  pools: PoolRow[]; presets: RiskPreset[]; catalogue: IndicatorSpec[];
  mode: "live" | "fixtures"; savedId: string | null; initialPool: string;
  initialSection?: string; initialInterval?: string; starter?: string;
  initialWindow?: { start: number; end: number };
  initialCapital?: number;
}

export function StrategyBuilder({ pools, presets, catalogue, mode, savedId, initialPool, initialSection, starter, initialInterval, initialWindow, initialCapital }: Props): ReactElement {
  const router = useRouter();
  const [editor, dispatch] = useReducer(strategyEditorReducer, initialPool, pool => {
    const interval = initialInterval && isResearchTimeframe(initialInterval) ? initialInterval : DEFAULT_BUILDER.timeframe;
    const base = starter === "ema" || starter === "rsi" ? starterConfig(starter, pool, interval) : { ...DEFAULT_BUILDER, pool_id: pool, timeframe: interval };
    return createStrategyEditor({ ...base, initial_capital: initialCapital ?? base.initial_capital, history_window: initialWindow ?? base.history_window });
  });
  const [stage, setStage] = useState(initialSection === "entry" ? 2 : initialSection === "risk" ? 4 : 0);
  const [expanded, setExpanded] = useState(false);
  const [destination, setDestination] = useState<string | null>(null);
  const [activeStudy, setActiveStudy] = useState<string | null>(null);
  const [libraryOpen, setLibraryOpen] = useState(false);
  const allowLeave = useRef(false);
  const state = editor.config;
  const pendingJSON = editor.jsonDraft !== null;
  const [proposal, setProposal] = useState<Strategy | null>(null);
  const [saved, setSaved] = useState<SavedStrategy | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(savedId !== null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [poolMatches, setPoolMatches] = useState(pools);
  const [searchStatus, setSearchStatus] = useState<"ready" | "loading" | "error">(pools.length > 0 ? "ready" : "loading");
  const [marketKind, setMarketKind] = useState<"pool" | "asset">(isAssetInstrument(state.pool_id) ? "asset" : "pool");
  const [assetCandidate, setAssetCandidate] = useState<AssetCandidate | null>(null);
  const [assetLoading, setAssetLoading] = useState(false);
  const [assetError, setAssetError] = useState<string | null>(null);
  const [openedAt] = useState(() => Math.floor(Date.now() / 1000));
  const [previousPoolId, setPreviousPoolId] = useState(state.pool_id);
  if (state.pool_id !== previousPoolId) {
    setPreviousPoolId(state.pool_id);
    if (isAssetInstrument(state.pool_id)) setMarketKind("asset");
  }
  const [poolIdentities, setPoolIdentities] = useState(pools);
  const [studySearch, setStudySearch] = useState("");
  const [category, setCategory] = useState("all");
  const [preview, setPreview] = useState<DatasetPreview | null>(null);
  const [previewKey, setPreviewKey] = useState<string | null>(null);
  const [dataLoading, setDataLoading] = useState(false);
  const [dataError, setDataError] = useState<string | null>(null);
  const [result, setResult] = useState<LabRunResponse | null>(null);
  const generation = useRef(0);
  const mutation = useRef(false);
  const loadedSavedId = useRef<string | null>(null);
  const selectionKey = `${state.pool_id}:${state.timeframe}:${state.months}:${JSON.stringify(state.history_window)}:${state.indicators.map((study) => `${study.tf ?? state.timeframe}:${indicatorQuery(study)}`).join(",")}`;
  // A validation belongs to a continuous selection, even when undo returns to the same dates.
  const [selectionVersion, setSelectionVersion] = useState({ key: selectionKey, revision: 0 });
  if (selectionVersion.key !== selectionKey) {
    setSelectionVersion({ key: selectionKey, revision: selectionVersion.revision + 1 });
    setPreview(null); setPreviewKey(null); setDataLoading(false); setDataError(null);
  }
  const evidenceKey = `${selectionVersion.revision}:${selectionKey}`;
  const currentPreview = previewKey === evidenceKey ? preview : null;
  useEffect(() => () => { generation.current += 1; }, [evidenceKey]);
  const issues = editor.visualError ? [editor.visualError] : [];
  let canonical: Strategy | null = editor.document;
  try { if (canonical) validateStrategy(canonical, catalogue); }
  catch (failure) { canonical = null; issues.push(failure instanceof Error ? failure.message : "Check the indicator configuration."); }
  let proposalError: string | null = null;
  if (proposal) {
    try { projectStrategy(proposal, state, catalogue); }
    catch (failure) { proposalError = failure instanceof Error ? failure.message : "This draft cannot be applied."; }
  }
  const selected = poolIdentities.find((pool) => pool.pool_id === state.pool_id);
  const isAsset = isAssetInstrument(state.pool_id);
  const assetTimeframe: AssetTimeframe = state.timeframe === "1d" ? "1d" : "1h";
  const identity = state.pool_id.replace(/^solana_/, "");
  const capabilities = useResearchResource(identity && mode === "live" && !isAsset
    ? `/api/research/pools?${new URLSearchParams({ q: `solana_${identity}`, timeframe: "1h", verified_only: "false" })}`
    : null, ResearchPoolsSchema);
  const native = capabilities.resource.kind === "ready"
    ? capabilities.resource.data.pools.find(row => row.pool_id === identity)?.research.available_timeframes : undefined;
  const intervals: readonly string[] = isAsset ? ["1h", "1d"] : identity && mode === "live" ? executionIntervals(native ?? []) : RESEARCH_TIMEFRAMES;
  const offered = isResearchTimeframe(state.timeframe) && intervals.includes(state.timeframe);
  const matchingIndicators = catalogue.filter((spec) => (category === "all" || spec.category === category) && `${spec.name} ${spec.display_name}`.toLowerCase().includes(studySearch.toLowerCase()));
  const data = currentPreview?.dataset;
  const minimum = minimumBuilderBars(state, canonical);
  const selection = data ? { poolId: state.pool_id, timeframe: state.timeframe,
    start: state.history_window?.start ?? data.requested_start, end: state.history_window?.end ?? data.requested_end } : null;
  const unchanged = savedKey === JSON.stringify([state, canonical]);
  const dirty = pendingJSON || (saved ? !unchanged : editor.history.length > 0);
  const dataReason = mode === "fixtures" ? "Example mode cannot validate historical market data. Open the cache-backed workspace to run a test."
    : !isResearchTimeframe(state.timeframe) ? "History validation supports 15m, 1h, 4h and 1d. Choose a supported execution interval explicitly."
    : !state.pool_id ? "Select a specific pool."
    : !(selected || assetCandidate) ? (isAsset ? "Select an asset reference market." : "Resolve the pool address before running.")
    : !offered ? "Choose a pool and interval with at least 60 verified CoinGecko candles."
    : dataLoading ? "Checking the selected period…"
    : !selection || dataError ? "Validate the selected historical period."
    : historyBlocker(currentPreview, selection, minimum);
  const eligible = !dataReason && !!presets.length;

  useEffect(() => {
    if (!dirty && !busy) return;
    function warn(event: BeforeUnloadEvent): void {
      if (!allowLeave.current) event.preventDefault();
    }
    function checkLink(event: MouseEvent): void {
      const link = event.target instanceof Element ? event.target.closest("a") : null;
      if (!link || link.target === "_blank" || link.hasAttribute("download") || event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
      if (link.origin !== window.location.origin || link.getAttribute("href")?.startsWith("#")) return;
      event.preventDefault(); event.stopPropagation();
      if (!busy) setDestination(`${link.pathname}${link.search}${link.hash}`);
    }
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", checkLink, true);
    return () => { window.removeEventListener("beforeunload", warn); document.removeEventListener("click", checkLink, true); };
  }, [busy, dirty]);

  function move(next: number): void {
    setStage(next); setExpanded(false);
    requestAnimationFrame(() => {
      const id = ["details", "market", "conditions", "conditions", "risk", "summary"][next];
      document.getElementById(`builder-${id}`)?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    });
  }

  useEffect(() => {
    if (savedId === null || loadedSavedId.current === savedId) return;
    let active = true;
    void getSavedStrategy(savedId).then((record) => {
      if (!active) return;
      const { preserves_document, ...raw } = record.builder ?? {};
      const parsed = BuilderSchema.safeParse(raw);
      const metadata = SavedEditorMetadataSchema.safeParse(record.builder);
      if (!parsed.success && !metadata.success) throw new Error("This legacy strategy has no visual builder settings. Its original rules remain unchanged in the Lab.");
      const config = parsed.success ? parsed.data : { ...DEFAULT_BUILDER, ...metadata.data! };
      if (preserves_document !== true && !sameStrategyMeaning(record.document, strategyFromBuilder(config), catalogue)) throw new Error("Saved visual settings disagree with the strategy document. Editing is blocked to protect its original rules. Open the original strategy in Lab.");
      loadedSavedId.current = savedId;
      const restored = strategyEditorReducer(createStrategyEditor(DEFAULT_BUILDER), { type: "load", config, document: record.document, catalogue });
      dispatch({ type: "load", config, document: record.document, catalogue }); setSaved(record); setSavedKey(JSON.stringify([restored.config, restored.document])); setLoading(false);
      if (initialPool && (initialPool !== restored.config.pool_id || (initialWindow && (initialWindow.start !== restored.config.history_window?.start || initialWindow.end !== restored.config.history_window?.end)))) {
        dispatch({ type: "edit", patch: { pool_id: initialPool, history_window: initialWindow ?? null }, catalogue });
        setNotice("Lab selection loaded as an unsaved change. Check the dates and validate history before running.");
      }
    }).catch((failure: unknown) => {
      if (active) { setError(failure instanceof Error ? failure.message : "Strategy could not be reopened."); setLoading(false); }
    });
    return () => { active = false; };
  }, [savedId, catalogue, initialPool, initialWindow]);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => {
      setSearchStatus("loading");
      // Same capped research endpoint the Lab uses. The old /api/pools search
      // returned up to 500 rows at the 15m default with a per-row lookup each,
      // which timed out on the hosted pool; previous matches stay visible
      // while this loads instead of blanking the picker.
      const params = new URLSearchParams({
        timeframe: isResearchTimeframe(state.timeframe) ? state.timeframe : "1h",
        verified_only: "false", limit: "50",
      });
      const query = search.trim();
      if (query) params.set("q", query);
      void fetch(`/api/research/pools?${params.toString()}`, {
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]), cache: "no-store",
      })
        .then(async (response) => { if (!response.ok) throw new Error("Search unavailable"); return ResearchPoolsSchema.parse(await response.json()); })
        .then((body) => {
          if (controller.signal.aborted) return;
          setPoolMatches(body.pools); setSearchStatus("ready");
          setPoolIdentities((current) => [...new Map([...current, ...body.pools].map((pool) => [pool.pool_id, pool])).values()]);
        }).catch(() => { if (!controller.signal.aborted) setSearchStatus("error"); });
    }, 300);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [search, state.timeframe]);

  useEffect(() => {
    if (!state.pool_id || selected || isAsset) return;
    const controller = new AbortController();
    void fetch(`/api/pools?q=${encodeURIComponent(`solana_${state.pool_id.replace(/^solana_/, "")}`)}`, {
      signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]), cache: "no-store",
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Pool identity unavailable");
        return PoolsDocumentSchema.parse(await response.json());
      })
      .then((body) => {
        if (controller.signal.aborted) return;
        setPoolIdentities((current) => [...new Map([...current, ...body.pools].map((pool) => [pool.pool_id, pool])).values()]);
      })
      .catch(() => { if (!controller.signal.aborted) setError("The selected pool identity could not be loaded. Search for its address or reload before running."); });
    return () => controller.abort();
  }, [state.pool_id, selected, isAsset]);

  useEffect(() => {
    if (!isAsset || assetCandidate) return;
    const coinId = coinIdOfInstrument(state.pool_id);
    if (!coinId) return;
    const controller = new AbortController();
    void searchCachedAssets(coinId, controller.signal)
      .then((rows) => {
        const found = rows.find((row) => row.provider_asset_id === coinId);
        if (found && !controller.signal.aborted) setAssetCandidate(assetCandidateFromCatalogue(found));
      })
      .catch(() => { /* Unresolved until the user searches or loads history. */ });
    return () => controller.abort();
  }, [state.pool_id, isAsset, assetCandidate]);

  function retimeIndicators(timeframe: AssetTimeframe): BuilderConfig["indicators"] {
    // Studies without an explicit timeframe already follow the execution
    // interval; only explicit differing ones are rewritten, and rewriting
    // every study trips the editor's preserved-expression guard.
    return state.indicators.map((study) => study.tf && study.tf !== timeframe ? { ...study, tf: timeframe } : study);
  }

  function selectAsset(candidate: AssetCandidate): void {
    setAssetCandidate(candidate);
    setAssetError(null);
    update({
      pool_id: candidate.instrumentId, timeframe: assetTimeframe, history_window: null,
      indicators: retimeIndicators(assetTimeframe),
    });
  }

  async function loadAsset(choice: AssetHistoryChoice): Promise<void> {
    setAssetLoading(true); setAssetError(null);
    try {
      await loadAssetHistory(choice, new AbortController().signal);
      setAssetCandidate((current) => ({
        assetId: `coingecko:crypto:${choice.coinId}`, coinId: choice.coinId,
        instrumentId: `coin:${choice.coinId}`, symbol: choice.symbol, name: choice.name,
        rank: current?.coinId === choice.coinId ? current.rank : null,
        history: current?.coinId === choice.coinId ? current.history : {},
      }));
      update({
        pool_id: `coin:${choice.coinId}`, timeframe: choice.timeframe,
        initial_capital: choice.capital, history_window: { start: choice.start, end: choice.end },
        indicators: retimeIndicators(choice.timeframe),
      });
      setNotice("Asset history loaded. Validate historical data to confirm eligibility before saving as ready or running.");
    } catch (failure) {
      setAssetError(failure instanceof Error ? failure.message : "Could not verify the asset history. Retry or select another asset.");
    } finally { setAssetLoading(false); }
  }

  function update(patch: BuilderPatch): void {
    if (mutation.current) return;
    dispatch({ type: "edit", patch, catalogue }); setProposal(null); setNotice(null); setResult(null);
  }

  function applyProposal(): void {
    if (!proposal || mutation.current || pendingJSON) return;
    try {
      dispatch({ type: "apply-document", document: proposal, catalogue }); setProposal(null); setResult(null);
      setNotice("Proposal applied locally. Review the form, then explicitly save. No backtest was started.");
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Current strategy unchanged."); }
  }

  function restoreDraft(direction: "undo" | "redo"): void {
    if (mutation.current || pendingJSON) return;
    dispatch({ type: direction }); setProposal(null); setResult(null); setNotice("Restored editor snapshot locally. Historical runs are unchanged.");
  }

  async function validateData(): Promise<void> {
    const requestGeneration = ++generation.current;
    setDataLoading(true); setDataError(null); setPreview(null); setPreviewKey(null); setResult(null);
    try {
      const params = new URLSearchParams({ pool: state.pool_id, timeframe: state.timeframe, months: String(state.months) });
      if (state.history_window) {
        params.set("start", String(state.history_window.start));
        params.set("end", String(state.history_window.end));
      }
      for (const study of state.indicators.filter((item) => !item.tf || item.tf === state.timeframe)) params.append("studies", indicatorQuery(study));
      const response = await fetch(`/api/dataset?${params}`, { cache: "no-store" });
      const body: unknown = await response.json();
      if (!response.ok) {
        const message = typeof body === "object" && body !== null && "error" in body
          ? (body as { error?: { message?: string } }).error?.message : null;
        throw new Error(message ?? "History validation failed. Retry after checking the data service.");
      }
      const checked = DatasetPreviewSchema.safeParse(body);
      if (!checked.success) throw new Error("Historical data was incomplete. Check the selected dates and retry.");
      const parsed = checked.data;
      if (requestGeneration === generation.current) { setPreview(parsed); setPreviewKey(evidenceKey); }
    } catch (failure) {
      if (requestGeneration === generation.current) setDataError(failure instanceof Error ? failure.message : "History could not be validated.");
    } finally { if (requestGeneration === generation.current) setDataLoading(false); }
  }

  async function save(status: "draft" | "ready"): Promise<void> {
    if (mutation.current || pendingJSON || !canonical || issues.length || (status === "ready" && !eligible)) return;
    mutation.current = true; setBusy(true); setError(null); setNotice(null);
    try {
      const next = { ...state, status };
      const document = validateStrategy(canonical, catalogue);
      const builder = { ...next, preserves_document: true };
      const record = saved === null ? await createSavedStrategy(document, builder)
        : await updateSavedStrategy(saved.id, saved.revision, { document, builder });
      setSaved(record); dispatch({ type: "replace", config: next }); setSavedKey(JSON.stringify([next, document]));
      window.history.replaceState(null, "", `/strategies/new?edit=${encodeURIComponent(record.id)}`);
      setNotice(status === "draft" ? "Draft saved. Data validation is still required before a run." : "Strategy saved with its pool, rules and execution settings.");
    } catch (failure) {
      const status = (failure as { status?: unknown }).status;
      setError(status === 401
        ? "Sign in required to save on this deployment. Use Sign in in the sidebar (wallet, or judge code when enabled), then save again. Your configuration is unchanged."
        : failure instanceof Error ? failure.message : "Strategy could not be saved. Your settings are unchanged.");
    }
    finally { mutation.current = false; setBusy(false); }
  }

  async function run(): Promise<void> {
    if (mutation.current || pendingJSON || issues.length || !eligible || !unchanged || !saved || !currentPreview || !selection || (!expanded && stage !== 5)) return;
    mutation.current = true; setBusy(true); setError(null);
    try {
      const request = researchRequest(state, saved.document, presets, selection, currentPreview);
      const completed = await postRun(request, mode);
      if (completed.mode !== "live" || completed.run.manifest.validation.datasets?.[state.pool_id]?.fingerprint !== currentPreview.dataset.fingerprint) {
        throw new Error("The result does not match this setup. Check Runs before retrying.");
      }
      setResult(completed);
      router.push(`/runs/${encodeURIComponent(completed.run.run_id)}/research`);
      setNotice("Backtest stored. Results and reports use this exact strategy and dataset.");
    } catch (failure) { setError(failure instanceof Error ? failure.message : "The backtest could not complete."); }
    finally { mutation.current = false; setBusy(false); }
  }

  if (loading) return <section aria-label="Loading strategy" className="h-96 animate-pulse rounded-card bg-surface motion-reduce:animate-none" />;
  if (savedId !== null && saved === null) return <section className="space-y-4 p-4"><h1 className="text-xl text-ink">Strategy unavailable</h1><p role="alert" className="text-sm text-muted">{error}</p><Link className="inline-flex min-h-11 items-center text-accent" href={`/lab?strategy=${encodeURIComponent(savedId)}`}>Open original strategy in Lab</Link></section>;

  return <div className="min-w-0 space-y-4">
    <PageHeader title={saved ? "Edit strategy" : "New strategy"} subtitle="Define entry and exit signals, then review your simulation costs."
      actions={<Button disabled={busy} aria-pressed={expanded} onClick={() => setExpanded(!expanded)}>{expanded ? "Use guided editor" : "Show all settings"}</Button>} />
    <BuilderSectionNav stage={stage} disabled={busy} move={move} />
    <Dialog open={destination !== null} title="Discard unsaved changes?" description="Your last saved version and completed runs will stay available." onClose={() => setDestination(null)}>
      <div className="flex flex-wrap justify-end gap-2"><Button onClick={() => setDestination(null)}>Keep editing</Button>
        <Button className="text-neg" onClick={() => { if (destination) { allowLeave.current = true; router.push(destination); } }}>Discard changes</Button></div>
    </Dialog>
    <div className="workflow-layout">
      <div className="min-w-0 space-y-4">
      <form className="min-w-0" onSubmit={event => event.preventDefault()} aria-busy={busy}>
        <fieldset disabled={busy} className="min-w-0 space-y-4">
          <legend className="sr-only">Strategy configuration</legend>
        <Section id="builder-details" title="Strategy details" hidden={!expanded && stage !== 0}>
          <div className="grid gap-3 sm:grid-cols-2">
           <div className="min-w-0"><Field label="Strategy name (required)"><input className={CONTROL} required aria-invalid={!state.name.trim()} aria-describedby={!state.name.trim() ? "missing-name" : undefined} type="text" autoComplete="off" value={state.name} maxLength={120} onChange={(event) => update({ name: event.target.value })} /></Field>{!state.name.trim() ? <p id="missing-name" className="mt-2 text-sm text-neg">Give this strategy a name.</p> : null}</div>
          <Field label="Description (optional)"><textarea className={`${CONTROL} h-11 resize-y py-2`} rows={1} autoComplete="off" value={state.description} maxLength={2000} onChange={(event) => update({ description: event.target.value })} /></Field>
            <Field label="Direction"><select className={CONTROL} value={state.direction} onChange={(event) => update({ direction: event.target.value as BuilderConfig["direction"] })}><option value="long">Long only · spot</option><option value="both">Long and short · synthetic margin at 1×</option></select></Field>
             <Field label="Execution timeframe"><select disabled={editor.readOnlyFields.includes("timeframe")} className={CONTROL} value={state.timeframe} onChange={(event) => update({ timeframe: event.target.value as BuilderConfig["timeframe"], history_window: null })}>
               {!offered ? <option disabled value={state.timeframe}>{state.timeframe} · unavailable</option> : null}
               {intervals.map(tf => <option key={tf} value={tf}>{tf}</option>)}
             </select></Field>
             {identity && mode === "live" && !offered ? <div role="status" className="text-sm text-muted">
               {capabilities.resource.kind === "loading" ? "Checking execution intervals…" : capabilities.resource.kind === "error"
                 ? <Button onClick={capabilities.retry}>Retry interval check</Button> : "Choose a verified interval above or another pool in Market."}
             </div> : null}
          </div>
          <div className="space-y-2 border-t border-line pt-3 text-sm leading-5 text-muted">
            <p className="max-w-prose">Rules use completed candles. Next-open attempts depend on prior volume. Execution intervals require verified pool history. Chart intervals are separate.</p>
            <p className="max-w-prose">{saved ? "Editing this strategy will not change previous runs." : "Start with these editable rules or choose another starter from Strategies."}</p>
          </div>
        </Section>
        <Section id="builder-market" title="Market and historical period" hidden={!expanded && stage !== 1}>
          {mode === "live" ? <fieldset className="flex gap-1 rounded-input border border-line-strong p-1" aria-label="Strategy market type">
            <legend className="sr-only">Strategy market type</legend>
            {(["pool", "asset"] as const).map(kind => (
              <button key={kind} type="button" aria-pressed={marketKind === kind} disabled={busy}
                className={`min-h-11 flex-1 rounded-md px-4 text-sm font-medium ${marketKind === kind ? "bg-accent text-accent-ink" : "text-muted hover:text-ink"}`}
                onClick={() => setMarketKind(kind)}>
                {kind === "pool" ? "Solana pools" : "Asset reference prices"}
              </button>
            ))}
          </fieldset> : null}
          {marketKind === "asset" && mode === "live" ? <>
            <AssetMarketSelector timeframe={assetTimeframe} selectedInstrumentId={state.pool_id} disabled={busy || assetLoading} nestedInForm
              onSelect={selectAsset}
              onTimeframe={(next) => update({ timeframe: next, history_window: null, indicators: retimeIndicators(next) })} />
            {isAsset && assetCandidate ? <AssetHistoryForm key={`${state.pool_id}:${assetTimeframe}`} candidate={assetCandidate}
              interval={assetTimeframe} capital={state.initial_capital} openedAt={openedAt} loading={assetLoading} locked={false} nestedInForm
              onEdit={() => setAssetError(null)} onLoad={(choice) => void loadAsset(choice)} /> : null}
            {assetError ? <p role="alert" className="text-sm text-warn">{assetError}</p> : null}
            {state.direction === "both" ? <p role="alert" className="text-sm text-warn">This setup trades shorts. Asset reference runs cannot short an aggregated reference series, so the run will be refused until a long-only strategy is chosen. Long margin on a reference series is synthetic modelled borrowing on reference closes, not a venue margin account.</p> : null}
            <p className="text-sm text-muted">Coin OHLC has no candle volume: volume-reading indicators are refused for asset runs, and fills are priced with fixed reference-price slippage plus the configured fee.</p>
          </> : <>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Search cached Solana pairs, addresses or DEXes"><input className={CONTROL} type="search" autoComplete="off" maxLength={200} value={search} onChange={(event) => setSearch(event.target.value)} /></Field>
            <Field label="Specific Solana pool (required)"><select className={CONTROL} value={state.pool_id} onChange={(event) => update({ pool_id: event.target.value })}><option value="">Choose a pool, not just a token</option>{state.pool_id && !poolMatches.some((pool) => pool.pool_id === state.pool_id) ? <option value={state.pool_id}>{selected?.name ?? state.pool_id} · selected pool</option> : null}{poolMatches.map((pool) => <option key={pool.pool_id} value={pool.pool_id}>{pool.name ?? `${pool.base_symbol ?? "?"}/${pool.quote_symbol ?? "?"}`} · {pool.dex ?? "DEX unknown"} · {pool.address.slice(0, 8)}…{pool.address.slice(-4)}</option>)}</select></Field>
          </div>
          <p role="status" className="max-w-prose text-sm leading-5 text-muted">{searchStatus === "loading" ? "Searching the cached catalogue…" : searchStatus === "error" ? "Pool search failed. Change the search or reload to retry." : `${poolMatches.length} matching cached pools. A match does not guarantee historical coverage.`}</p>
          {searchStatus === "ready" && poolMatches.length === 0 ? <p className="text-sm text-muted">No cached pools match this search. Clear it or try a token symbol, full pool address or DEX name.</p> : null}
          {selected ? <div className="space-y-2 text-sm text-muted"><p>Network: Solana · DEX: {selected.dex ?? "Unknown"}. Cached catalogue, not live search.</p><details><summary className="min-h-11 cursor-pointer content-center text-ink">Inspect full pool identity</summary><div className="space-y-2 pb-2"><p className="break-all">Pool: {selected.address}</p><p className="break-all">Base: {selected.base_token ?? "Unknown"}</p><p className="break-all">Quote: {selected.quote_token ?? "Unknown"}</p></div></details></div> : null}
          {initialPool ? <Button type="button" variant="quiet" onClick={() => update({ pool_id: initialPool })}>Return to pool selected in Lab</Button> : null}
          </>}
          <div className="grid items-end gap-3 border-t border-line pt-4 sm:grid-cols-2">
            <Field label="Historical period"><select className={CONTROL} value={state.history_window ? "custom" : state.months} onChange={(event) => {
              if (event.target.value !== "custom") { update({ months: Number(event.target.value) as BuilderConfig["months"], history_window: null }); return; }
              const end = data?.requested_end ?? Math.floor((Date.now() / 1000 - 15) / SECONDS[state.timeframe]) * SECONDS[state.timeframe];
              update({ history_window: state.history_window ?? { start: data?.requested_start ?? end - 60 * 86400, end } });
            }}>{[2, 3, 4, 6, 12].map((months) => <option key={months} value={months}>{months} calendar months</option>)}<option value="custom">Exact UTC range</option></select></Field>
              <Button type="button" variant="secondary" disabled={mode !== "live" || !(selected || assetCandidate) || !offered || dataLoading || busy || issues.length > 0 || pendingJSON} onClick={() => void validateData()}>{dataLoading ? "Validating history…" : "Validate historical data"}</Button>
          </div>
          <p className="max-w-prose text-sm leading-5 text-muted">This checks native {state.timeframe} candles cached by the service. No provider quota is spent. Availability depends on the market and interval; no period or pool is silently substituted.</p>
          {!isAsset ? <AvailableHistory key={`${state.pool_id}:${state.timeframe}`} poolId={state.pool_id} timeframe={state.timeframe} seconds={SECONDS[state.timeframe]} disabled={busy || dataLoading} onChoose={(window) => { update({ history_window: window }); setNotice("Available range selected explicitly. Validate historical data before saving as ready or running."); }} /> : null}
          {state.history_window ? <div className="grid min-w-0 gap-3 sm:grid-cols-2">
            <Field label="History start (UTC, inclusive)"><input className={CONTROL} type="datetime-local" autoComplete="off" value={Number.isFinite(state.history_window.start) ? inputDate(state.history_window.start) : ""} onChange={(event) => update({ history_window: { ...state.history_window!, start: timestamp(event.target.value) } })} /></Field>
            <Field label="History end (UTC, exclusive)"><input className={CONTROL} type="datetime-local" autoComplete="off" value={Number.isFinite(state.history_window.end) ? inputDate(state.history_window.end) : ""} onChange={(event) => update({ history_window: { ...state.history_window!, end: timestamp(event.target.value) } })} /></Field>
          </div> : null}
          {dataLoading ? <div aria-label="Validating history" className="h-28 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /> : null}
          {dataError ? <p role="alert" className="break-words text-sm text-neg">{dataError}</p> : null}
          {data ? <div className="space-y-3 border-t border-line pt-4" role="status"><h3 className="text-sm font-medium text-ink">{eligible ? "History eligible for backtesting" : "History is not eligible"}</h3>
            <dl className="tnum grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_minmax(0,1fr)]"><dt className="text-muted">Source</dt><dd>{data.provider === "coingecko" ? (isAsset ? "CoinGecko asset reference OHLC" : "Verified CoinGecko pool OHLCV") : "Unverified local cache"}</dd><dt className="text-muted">Requested UTC</dt><dd>{utc(data.requested_start)} to {utc(data.requested_end)} (exclusive)</dd><dt className="text-muted">Actual UTC</dt><dd>{utc(data.actual_start)} to {utc(data.actual_end)}</dd><dt className="text-muted">Candles / gaps</dt><dd>{data.candle_count} / {data.missing_intervals} omitted intervals</dd><dt className="text-muted">Retrieved UTC</dt><dd>{utc(data.retrieved_at)}</dd><dt className="text-muted">Fingerprint</dt><dd className="break-all font-mono text-xs">{data.fingerprint}</dd></dl>
            {data.warnings.map((warning) => <p key={warning} className="text-sm text-warn">{warning}</p>)}
            {!data.coverage_complete ? <p className="text-sm text-muted">This range is not fully available on the service. Use “View available history” to choose cached dates, or browse another market. Your original selection stays unchanged until you choose.</p> : null}
          </div> : null}
          {currentPreview && currentPreview.candles.length > 0 ? <div className="min-w-0 space-y-3 border-t border-line pt-4"><h3 className="text-sm font-medium text-ink">Historical chart inspection</h3><PriceChart candles={currentPreview.candles} bucketSeconds={SECONDS[state.timeframe]} frameKey={`${selectionKey}:${data?.fingerprint}`} trades={result?.run.result.trades ?? []} liquidations={[]} showEvents={result !== null} precision={6} label={selected?.name ?? assetCandidate?.name ?? state.pool_id} timeframeLabel={state.timeframe} groups={previewGroups(currentPreview, state)} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={noop} initialBars={150} /></div> : null}
        </Section>
        <Section id="builder-indicators" title="Indicators" hidden={!expanded && stage !== 2 && stage !== 3}>
          <div className="flex flex-wrap gap-2">
            {state.indicators.map(study => <Button key={study.id} aria-pressed={activeStudy === study.id} className={activeStudy === study.id ? "border-accent-line text-accent" : ""} onClick={() => setActiveStudy(activeStudy === study.id ? null : study.id)}>{operandLabel(study.id, state)} · {study.tf ?? state.timeframe}</Button>)}
            {!expanded ? <Button variant="quiet" aria-expanded={libraryOpen} onClick={() => setLibraryOpen(!libraryOpen)}>{libraryOpen ? "Close library" : "Add indicator"}</Button> : null}
          </div>
          <div hidden={!expanded && !libraryOpen} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2"><Field label="Search indicators"><input className={CONTROL} type="search" autoComplete="off" value={studySearch} onChange={(event) => setStudySearch(event.target.value)} /></Field><Field label="Category"><select className={CONTROL} value={category} onChange={(event) => setCategory(event.target.value)}><option value="all">All categories</option><option value="trend">Trend</option><option value="oscillator">Momentum</option><option value="volatility">Volatility</option><option value="volume">Volume and money flow</option><option value="context">Returns and statistics</option></select></Field></div>
          <p className="text-sm text-muted">{catalogue.length} tested backend indicators. Parameters and outputs come from the engine registry.</p>
          <p className="text-sm text-muted">Indicator settings are shared by matching references throughout the applied rules, including preserved expressions. Unreferenced studies are chart-only settings, not additional trading conditions.</p>
          <div className="flex flex-wrap gap-2">{matchingIndicators.map((spec) => <Button key={spec.name} type="button" variant="secondary" className="px-3" disabled={state.indicators.length >= 12} onClick={() => {
            const id = crypto.randomUUID(); const params = initialIndicatorParams(spec);
            update(current => ({ indicators: [...current.indicators, { id, ind: spec.name, period: params.period ?? 14, params, component: spec.component_outputs[0], visible: true, oversold: 30, overbought: 70 }] }));
            setActiveStudy(id); setLibraryOpen(false);
          }}>Add {spec.name.toUpperCase()}</Button>)}</div>
          {state.indicators.length >= 12 ? <p className="text-warn">The chart holds 12 studies. Remove an unused one before adding another.</p> : null}
          {matchingIndicators.length === 0 ? <p className="text-sm text-muted">No indicators match. Clear the search or choose another category.</p> : null}
          <p className="text-sm text-muted">EMA and RSI use candle close. ATR uses high, low and previous close. Source-price selection is not supported.</p>
          </div>
          {state.indicators.map((study) => <fieldset hidden={!expanded && activeStudy !== study.id} key={study.id} className="min-w-0 space-y-3 border-t border-line pt-4"><legend className="pr-3 text-sm font-medium text-ink">{operandLabel(study.id, state)} · {study.tf ?? state.timeframe}</legend>
            <p className="text-sm text-muted">Changes apply to every rule referencing this indicator. Add it to a condition to use it as a signal.</p>
            <div className="flex flex-wrap items-end gap-3">{catalogue.find((spec) => spec.name === study.ind)?.params.map((param) => <NumberField key={param.name} label={`${study.ind.toUpperCase()} ${param.name}`} value={study.params?.[param.name] ?? (param.name === "period" ? study.period : Number(param.default))} min={param.minimum ?? 1} max={param.maximum ?? 1000} step={param.step ?? 1} onChange={(value) => update((current) => ({ indicators: current.indicators.map((item) => item.id === study.id ? { ...item, ...(param.name === "period" ? { period: value } : {}), params: { ...(item.params ?? { period: item.period }), [param.name]: value } } : item) }))} />)}
              {(catalogue.find((spec) => spec.name === study.ind)?.component_outputs.length ?? 0) > 0 ? <Field label={`${study.ind.toUpperCase()} output`}><select className={CONTROL} value={study.component ?? ""} onChange={(event) => { const component = event.target.value; update((current) => ({ indicators: current.indicators.map((item) => item.id === study.id ? { ...item, component } : item) })); }}>{catalogue.find((spec) => spec.name === study.ind)?.component_outputs.map((output) => <option key={output}>{output}</option>)}</select></Field> : null}
              <label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" disabled={!!study.tf && study.tf !== state.timeframe} checked={study.visible && (!study.tf || study.tf === state.timeframe)} onChange={(event) => { const visible = event.target.checked; update((current) => ({ indicators: current.indicators.map((item) => item.id === study.id ? { ...item, visible } : item) })); }} />{study.tf && study.tf !== state.timeframe ? "Coarser study preserved, native chart preview unavailable" : `Display ${study.ind === "ema" ? "overlay" : "panel"}`}</label>
              <Button type="button" variant="quiet" onClick={() => update((current) => ({ indicators: current.indicators.filter((item) => item.id !== study.id) }))}>Remove {study.ind.toUpperCase()}</Button></div>
            {study.ind === "rsi" ? <p className="text-sm text-muted">RSI ranges from 0 to 100. Set oversold or overbought numeric thresholds directly in the entry and exit conditions below.</p> : null}
          </fieldset>)}
        </Section>
        <Section id="builder-conditions" title={expanded ? "Rule conditions" : stage === 2 ? "Entry rules" : "Exit rules"} hidden={!expanded && stage !== 2 && stage !== 3}>
          {expanded || stage === 2 ? <>
          <Rules title="Entry conditions" preserved={editor.readOnlyRules.entry ? canonical?.entry : undefined} warnings={editor.readOnlyRules.entry} rules={state.entry} logic={state.entry_logic} onLogic={(entry_logic) => update({ entry_logic })} state={state} onChange={(edit) => update((current) => ({ entry: edit(current.entry) }))} />
          {state.direction === "both" ? <Rules title="Short entry conditions" preserved={editor.readOnlyRules.short_entry ? canonical?.shortEntry : undefined} warnings={editor.readOnlyRules.short_entry} rules={state.short_entry} logic={state.short_logic} onLogic={(short_logic) => update({ short_logic })} state={state} onChange={(edit) => update((current) => ({ short_entry: edit(current.short_entry) }))} /> : null}
          </> : null}
          {expanded || stage === 3 ? <Rules title="Exit conditions" preserved={editor.readOnlyRules.exit ? canonical?.exit : undefined} warnings={editor.readOnlyRules.exit} rules={state.exit} logic={state.exit_logic} onLogic={(exit_logic) => update({ exit_logic })} state={state} onChange={(edit) => update((current) => ({ exit: edit(current.exit) }))} /> : null}
        </Section>
        <Section id="builder-risk" title="Risk and execution assumptions" hidden={!expanded && stage !== 4}>
          <div className="grid gap-4 sm:grid-cols-2">
            <NumberField label="Initial capital (USD)" value={state.initial_capital} min={1} max={10000000} onChange={(initial_capital) => update({ initial_capital })} />
            {editor.readOnlyFields.includes("risk_pct") ? <div className="space-y-1 text-sm"><p className="text-muted">Position sizing (preserved)</p><pre className="whitespace-pre-wrap break-all text-ink">{JSON.stringify(canonical?.sizing)}</pre></div> : <NumberField label="Risk per trade (%)" value={state.risk_pct} min={0.01} max={2} step={0.01} onChange={(risk_pct) => update({ risk_pct })} />}
          </div>
          <p className="text-sm text-muted">Risk per trade sets the planned loss at the stop. A price gap can cause a larger loss.</p>
          <details open={expanded || undefined}><summary className="text-sm font-medium">Stops, targets and holding limits</summary>
          <div className="grid gap-4 py-3 sm:grid-cols-2">
            <NumberField label="Maximum open positions" value={state.max_positions} min={1} max={10} onChange={(max_positions) => update({ max_positions })} />
            {editor.readOnlyFields.includes("stop_type") ? <div className="space-y-1 text-sm"><p className="text-muted">Stop loss (preserved)</p><pre className="whitespace-pre-wrap break-all text-ink">{JSON.stringify(canonical?.stops.stopLoss ?? null)}</pre></div> : <>
            <Field label="Stop-loss type"><select className={CONTROL} value={state.stop_type} onChange={(event) => update({ stop_type: event.target.value as "atr" | "percent" })}><option value="atr">ATR distance</option><option value="percent">Percentage distance</option></select></Field>
            {state.stop_type === "atr" ? <><Field label="ATR for stop"><select className={CONTROL} value={state.atr_id} onChange={(event) => update({ atr_id: event.target.value })}><option value="">Select ATR</option>{state.indicators.filter((item) => item.ind === "atr").map((item) => <option key={item.id} value={item.id}>ATR {item.period} · {item.tf ?? state.timeframe}</option>)}</select></Field><NumberField label="ATR multiplier" value={state.atr_multiple} min={0.1} max={50} step={0.1} onChange={(atr_multiple) => update({ atr_multiple })} /></> : <NumberField label="Stop distance (%)" value={state.stop_percent} min={0.1} max={100} step={0.1} onChange={(stop_percent) => update({ stop_percent })} />}</>}
            {editor.readOnlyFields.includes("target_r") ? <p className="break-all text-sm text-muted">Take profit (preserved): {JSON.stringify(canonical?.stops.takeProfit ?? null)}</p> : <NumberField label="Take profit (R multiple)" value={state.target_r} min={0.1} max={50} step={0.1} onChange={(target_r) => update({ target_r })} />}
            {editor.readOnlyFields.includes("max_hold") ? <p className="text-sm text-muted">No maximum holding limit configured. Add one in JSON.</p> : <NumberField label="Maximum holding candles" value={state.max_hold} min={1} max={100000} onChange={(max_hold) => update({ max_hold })} />}
          </div>
          <p className="text-sm text-muted">ATR measures typical price movement. R is the initial risk between entry and stop.</p>
          </details>
          <details open={expanded || undefined}><summary className="text-sm font-medium">Fees, slippage and trailing stop</summary>
          <div className="grid gap-4 py-3 sm:grid-cols-2">
            <NumberField label="Trading fee per side (bps)" value={state.fee_bps} min={0} max={1000} step={0.1} onChange={(fee_bps) => update({ fee_bps })} />
            <NumberField label="Base slippage per side (bps)" value={state.slippage_bps} min={0} max={1000} step={0.1} onChange={(slippage_bps) => update({ slippage_bps })} />
          </div>
          {editor.readOnlyFields.includes("trailing") ? <p className="break-all text-sm text-muted">{canonical?.stops.trailing ? `Trailing stop (independent distance preserved): ${JSON.stringify(canonical.stops.trailing)}` : "Shared-distance trailing stop unavailable. Configure a stop distance in JSON first."}</p> : <label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" checked={state.trailing} onChange={(event) => update({ trailing: event.target.checked })} />Enable trailing stop using the selected stop distance</label>}
          <p className="text-sm leading-6 text-muted">100 basis points (bps) = 1%. Fees are modelled. Stops take priority if the same candle reaches the target.</p>
          </details>
        </Section>
        <Section id="builder-summary" title="Review assumptions" hidden={!expanded && stage !== 5}>
          {canonical && !issues.length ? <RuleReview strategy={canonical} /> : <p className="text-warn">Fix the invalid settings before reviewing the rules.</p>}
          <p className="text-sm leading-6 text-muted">{state.direction === "long" ? "Spot · long only" : "Synthetic cross-margin · 1×"} · Up to {state.max_positions} open positions. Network fee: $0.02 per fill. Impact: 100 bps × order notional / candle volume. Entry participation cap: 5%.</p>
          {state.direction === "both" && presets.length && canonical && selection && currentPreview && eligible && !issues.length ? <p className="text-sm text-muted">Borrow rate: {researchRequest(state, canonical, presets, selection, currentPreview).risk?.borrow_rate_bps_per_day} bps per day. No venue funding.</p> : null}
          {data ? <p className="text-sm text-muted">{utc(data.requested_start)} to {utc(data.requested_end)} (exclusive) · {data.candle_count} candles · {data.missing_intervals} missing intervals.</p> : null}
          {data?.warnings.map(warning => <p className="text-sm text-warn" key={warning}>{warning}</p>)}
        </Section>
        </fieldset>
      </form>
      {!expanded ? <div className="flex flex-wrap justify-between gap-2">
        <Button variant="quiet" disabled={busy} onClick={() => dirty ? setDestination("/strategies") : router.push("/strategies")}>Cancel editing</Button>
        <div className="flex flex-wrap gap-2">
          {stage > 0 ? <Button disabled={busy} onClick={() => move(stage - 1)}>Back</Button> : null}
          {stage < 5 ? <Button disabled={busy} variant="primary" onClick={() => move(stage + 1)}>Next: {EDITOR_STEPS[stage + 1]?.label}</Button> : null}
        </div>
      </div> : null}
      <section id="builder-tools" tabIndex={-1} className="min-w-0 space-y-3 border-t border-line pt-3" aria-label="Strategy creation methods">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h2 className="content-center text-base font-medium text-ink">Strategy workspace</h2>
          <div className="flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={busy || pendingJSON || editor.history.length === 0} onClick={() => restoreDraft("undo")}>Undo edit</Button><Button type="button" variant="secondary" disabled={busy || pendingJSON || editor.future.length === 0} onClick={() => restoreDraft("redo")}>Redo edit</Button><Button type="button" disabled={busy || pendingJSON || issues.length > 0 || !state.name.trim()} onClick={() => void save("draft")}>{busy ? "Saving…" : pendingJSON ? "Apply JSON before saving" : !state.name.trim() ? "Name required to save" : "Save applied strategy"}</Button></div>
        </div>
        {editor.warnings.length ? <div className="space-y-2 text-sm text-warn" role="status"><p>Valid strategy, partially editable. The complete engine document is preserved. Indicator parameter edits also update references inside preserved expressions. Read-only structures can be edited in JSON.</p><ul className="list-inside list-disc space-y-1">{editor.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></div> : null}
        {editor.visualError ? <p className="text-sm text-neg">The JSON below still contains the last valid applied document, not invalid visual edits. Correct the field or undo the edit before saving.</p> : null}
        <fieldset disabled={busy} className="min-w-0 divide-y divide-line border-t border-line"><legend className="sr-only">Import and AI proposals</legend>
          <details open={initialSection === "advanced" || undefined} className="py-1"><summary className="min-h-11 cursor-pointer content-center text-sm text-ink">Import, export or edit JSON</summary><div className="pb-3 pt-2"><StrategyImport current={canonical} visualError={editor.visualError} catalogue={catalogue} draft={editor.jsonDraft} error={editor.importError} notice={editor.importNotice} onDraft={(text) => { dispatch({ type: "json-draft", text }); setProposal(null); setNotice(null); }} onApply={(text) => { if (!mutation.current) { dispatch({ type: "apply-json", text, catalogue }); setProposal(null); setNotice(null); setError(null); setResult(null); } }} onDiscard={() => dispatch({ type: "discard-json" })} /></div></details>
          <details className="py-1"><summary className="min-h-11 cursor-pointer content-center text-sm text-ink">AI Strategy Copilot</summary><div className="pb-3 pt-2"><Copilot strategy={canonical} catalogue={catalogue} disabled={busy} onPropose={setProposal} /></div></details>
          {proposal && canonical ? <DraftReview current={canonical} catalogue={catalogue} proposed={proposal} error={pendingJSON ? "Apply or discard the JSON draft before applying an AI proposal." : proposalError} onAccept={applyProposal} onReject={() => { setProposal(null); setNotice("Proposal rejected. Editor unchanged."); }} /> : null}
        </fieldset>
      </section>
      </div>
      <aside className="scroll-slim min-w-0 xl:sticky xl:top-24 xl:max-h-[calc(100dvh-7rem)] xl:self-start xl:overflow-y-auto" aria-label="Strategy review">
        <Section id="builder-review" title={stage === 5 || expanded ? "Review and save" : "Strategy summary"}>
          <div className="space-y-1">
            <p className="break-words text-base font-medium text-ink">{state.name || "Name required"}</p>
            <p className="tnum text-xs text-muted">v{state.version} · {unchanged ? `Saved revision ${saved?.revision ?? ""}` : "Unsaved editor changes"}</p>
          </div>
          <p className="break-words text-sm text-ink">{isAsset ? `${assetCandidate?.name ?? state.pool_id} · asset reference price` : `${selected?.name ?? "No pool selected"} · ${selected?.dex ?? "No DEX"} · Solana`}</p>
          <dl className="tnum space-y-2 border-y border-line py-3 text-sm">
            <div className="flex flex-wrap justify-between gap-x-3 gap-y-1"><dt className="text-muted">Execution</dt><dd className="text-ink">{state.timeframe} · {state.history_window ? "Exact UTC range" : `${state.months} months`}</dd></div>
            {state.history_window && Number.isFinite(state.history_window.start) && Number.isFinite(state.history_window.end) ? <div className="space-y-1"><dt className="text-muted">Historical dates</dt><dd className="tnum break-words text-sm text-ink">{utc(state.history_window.start)} to {utc(state.history_window.end)} (exclusive)</dd></div> : null}
            <div className="flex flex-wrap justify-between gap-x-3 gap-y-1"><dt className="text-muted">Initial capital</dt><dd className="text-ink">${state.initial_capital.toLocaleString()}</dd></div>
            <div className="flex flex-wrap justify-between gap-x-3 gap-y-1"><dt className="text-muted">Position sizing</dt><dd className="text-ink">{canonical?.sizing.type === "fixedUsd" ? `$${canonical.sizing.usd} fixed` : `${canonical?.sizing.pct ?? state.risk_pct}% ${canonical?.sizing.type === "pctEquity" ? "equity" : "risk"}`}</dd></div>
          </dl>
          <p className="tnum text-sm leading-5 text-muted">{state.fee_bps} bps fees + {state.slippage_bps} bps base slippage per side, plus modelled impact and network fees.</p>
          {issues.length ? <ul role="alert" className="space-y-2 text-sm text-neg">{issues.map((issue) => <li key={issue}>{issue}</li>)}</ul> : <p className="text-sm text-pos">{editor.warnings.length ? "Rule configuration is valid, partially editable. Unsupported visual structures are preserved." : "Rule configuration is valid."}</p>}
          {dataReason ? <div className="space-y-1"><p className="text-sm text-muted">{dataReason}</p>{stage !== 1 ? <Button variant="quiet" disabled={busy} className="px-0 text-accent" onClick={() => move(1)}>Go to market and history</Button> : null}</div> : <p role="status" className="text-sm text-pos">{presets.length ? "Historical data validated" : "Risk settings unavailable. Reload before running."}</p>}
          {notice ? <p role="status" className="break-words text-sm text-pos">{notice}</p> : null}
          {pendingJSON ? <p role="status" className="text-sm text-warn">Unapplied JSON draft. <a className="underline underline-offset-4" href="#builder-tools">Apply or discard the JSON draft</a> before saving or running. The visual strategy has not changed to match that text.</p> : null}
          {error ? <p role="alert" className="break-words text-sm text-neg">{error}</p> : null}
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2"><Button className="grow px-3" disabled={busy || pendingJSON || issues.length > 0 || !state.name.trim()} onClick={() => void save("draft")}>Save draft</Button>
              {expanded || stage === 5 ? <Button variant={unchanged ? "secondary" : "primary"} className="grow px-3" disabled={busy || pendingJSON || issues.length > 0 || !eligible || !state.name.trim()} onClick={() => void save("ready")}>Save strategy</Button> : null}</div>
            {expanded || stage === 5 ? <Button variant="primary" className="w-full" disabled={busy || pendingJSON || !eligible || !unchanged || !saved || issues.length > 0} onClick={() => void run()}>{busy ? "Working…" : "Run backtest"}</Button> : null}
          </div>
          {!unchanged ? <p className="text-xs leading-5 text-muted">{canonical && !issues.length && !pendingJSON ? "Valid but unsaved. Save draft to persist this exact configuration; running uses the saved version, so save first after editing or importing JSON." : "Save a draft with valid rules at any time. A backtest also requires validated data and saved settings."}</p> : null}
          {saved ? <div className="flex flex-wrap gap-x-4"><Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/lab?strategy=${encodeURIComponent(saved.id)}&pool=${encodeURIComponent(saved.builder?.pool_id as string ?? "")}`}>Open in Lab</Link><Link className="inline-flex min-h-11 items-center text-sm text-muted" href={`/strategies/new?edit=${encodeURIComponent(saved.id)}`}>Reopen saved configuration</Link></div> : null}
          {result ? <div className="space-y-2 border-t border-line pt-3"><h3 className="text-sm font-medium text-ink">Backtest complete · {result.run.result.trades.length} simulated trades</h3><p className="text-sm text-ink">Final equity: {formatPrice(result.run.result.equity.at(-1)?.equity_usd ?? state.initial_capital)}</p><Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/runs/${encodeURIComponent(result.run.run_id)}/research`}>Inspect frozen candles and trades</Link><Link className="inline-flex min-h-11 items-center text-sm text-accent" href="/runs">Open Runs</Link><Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/reports?run=${encodeURIComponent(result.run.run_id)}`}>View report</Link></div> : null}
          <div className="divide-y divide-line border-t border-line">
            <details><summary className="min-h-11 cursor-pointer content-center text-sm text-muted">Review rule summary</summary><div className="space-y-2 pb-3 text-sm leading-5 text-muted"><p>Long entry: {editor.readOnlyRules.entry ? "preserved rule tree, inspect complete JSON" : explainRules(state.entry, state, state.entry_logic)}. Exit: {editor.readOnlyRules.exit ? "preserved rule tree, inspect complete JSON" : explainRules(state.exit, state, state.exit_logic)}. Configured stops, targets and holding limits also apply.</p>{state.direction === "both" ? <p>Short entry: {editor.readOnlyRules.short_entry ? "preserved rule tree, inspect complete JSON" : explainRules(state.short_entry, state, state.short_logic)}.</p> : null}</div></details>
            <details><summary className="min-h-11 cursor-pointer content-center text-sm text-muted">Advanced: generated rule JSON (read only)</summary><pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all pb-3 text-xs text-muted">{JSON.stringify(canonical, null, 2)}</pre></details>
          </div>
        </Section>
      </aside>
    </div>
    <p className="text-sm text-muted">Data by <a className="inline-flex min-h-11 items-center text-accent underline" href="https://www.coingecko.com/">CoinGecko</a>. Cached Solana pool OHLCV, simulation only.</p>
  </div>;
}

function utc(ts: number | null): string { return ts === null ? "Unavailable" : new Date(ts * 1000).toISOString().replace("T", " ").slice(0, 16); }
function previewGroups(preview: DatasetPreview, state: BuilderConfig): IndicatorGroup[] {
  return state.indicators.filter((study) => study.visible && (!study.tf || study.tf === state.timeframe)).flatMap((study) => {
    const output = preview.indicators.find((item) => item.id === indicatorQuery(study));
    if (!output) return [];
    const points = output.values.flatMap((value, index) => {
      const candle = preview.candles[index];
      return value === null || !candle ? [] : [{ time: candle.ts, value }];
    });
    const known = Object.values(INDICATOR_META).find((item) => item.name === study.ind);
    const meta: IndicatorMeta = known ?? { name: "rsi", displayName: study.ind, pane: "oscillator", outputs: [], params: [], format: "plain", drawable: true };
    return [{ id: study.id, label: `${study.ind.toUpperCase()} ${study.period}`, pane: meta.pane,
      format: meta.format, scale: meta.scale, source: "strategy" as const, meta, unavailable: null,
      lines: [{ id: study.id, label: `${study.ind.toUpperCase()} ${study.period}`, color: "#b8f34b",
        style: "line" as const, dashed: false, width: 2 as const, points,
        history: points.map((point) => ({ ts: point.time, endTs: point.time + SECONDS[state.timeframe], value: point.value })),
        last: points.at(-1)?.value ?? null }] }];
  });
}
function Section({ id, title, children, hidden }: { id: string; title: string; children: ReactNode; hidden?: boolean }): ReactElement {
  return <section id={id} hidden={hidden} tabIndex={-1} aria-labelledby={`${id}-title`} className="workflow-panel space-y-4"><h2 id={`${id}-title`} className="text-lg font-semibold text-ink">{title}</h2>{children}</section>;
}
function Field({ label, children }: { label: string; children: ReactElement<{ id?: string }> }): ReactElement {
  const id = useId();
  return <div className="block min-w-0 space-y-1 text-sm text-muted"><label className="block" htmlFor={id}>{label}</label>{cloneElement(children, { id })}</div>;
}
function NumberField({ label, value, onChange, min, max, step = 1 }: { label: string; value: number; onChange: (value: number) => void; min: number; max: number; step?: number }): ReactElement {
  const invalid = !Number.isFinite(value) || value < min || value > max;
  const errorId = useId();
  return <div className="min-w-0"><Field label={label}><input className={CONTROL} type="number" autoComplete="off" aria-invalid={invalid} aria-describedby={invalid ? errorId : undefined} value={Number.isNaN(value) ? "" : value} min={min} max={max} step={step} onChange={(event) => onChange(event.target.value === "" ? NaN : Number(event.target.value))} /></Field>{invalid ? <p id={errorId} className="mt-2 text-sm text-neg">Enter a value from {min} to {max}.</p> : null}</div>;
}
function Rules({ title, rules, state, onChange, logic = "all", onLogic, preserved, warnings }: { title: string; rules: BuilderRule[]; state: BuilderConfig; onChange: (edit: (rules: BuilderRule[]) => BuilderRule[]) => void; logic?: "all" | "any"; onLogic: (value: "all" | "any") => void; preserved?: Condition | null; warnings?: string[] }): ReactElement {
  if (warnings?.length) return <section aria-label={title} className="min-w-0 space-y-3 border-t border-line pt-4"><h3 className="text-sm font-medium text-ink">{title}</h3><p className="text-sm text-warn">Preserved engine-valid expression. Structure editing is available in JSON; indicator parameters remain editable in the library.</p><pre aria-label={`${title} preserved JSON`} className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{JSON.stringify(preserved ?? null, null, 2)}</pre></section>;
  const operands = ["price:open", "price:high", "price:low", "price:close", "price:volume", ...state.indicators.map((item) => item.id)];
  function patch(id: string, value: Partial<BuilderRule>): void { onChange((current) => current.map((rule) => rule.id === id ? { ...rule, ...value } : rule)); }
  return <section aria-label={title} className="min-w-0 space-y-3 border-t border-line pt-4"><h3 className="text-sm font-medium text-ink">{title}</h3><Field label={`${title} logic`}><select className={CONTROL} value={logic} onChange={(event) => onLogic(event.target.value as "all" | "any")}><option value="all">ALL / AND: every enabled condition</option><option value="any">ANY / OR: at least one enabled condition</option></select></Field><p className="text-sm text-muted">Values are unavailable during indicator warm-up.</p>
    {rules.map((rule, index) => <fieldset key={rule.id} className="space-y-3 border-t border-line pt-3"><legend className="pr-2 text-sm text-ink">Condition {index + 1}</legend><div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-4"><Field label="Left operand"><select className={CONTROL} value={rule.left} onChange={(event) => patch(rule.id, { left: event.target.value })}>{operands.map((id) => <option key={id} value={id}>{operandLabel(id, state)}</option>)}</select></Field><Field label="Comparison"><select className={CONTROL} value={rule.op} onChange={(event) => patch(rule.id, { op: event.target.value as BuilderRule["op"] })}>{BUILDER_OPERATORS.map((op) => <option key={op} value={op}>{OPERATOR_LABELS[op]}</option>)}</select></Field><Field label="Right operand"><select className={CONTROL} value={rule.right} onChange={(event) => patch(rule.id, { right: event.target.value })}><option value="number">Numeric threshold</option>{operands.map((id) => <option key={id} value={id}>{operandLabel(id, state)}</option>)}</select></Field>{rule.right === "number" ? <NumberField label="Threshold value" value={rule.value} min={-1000000000} max={1000000000} step={0.01} onChange={(value) => patch(rule.id, { value })} /> : null}</div>
      <div className="flex flex-wrap items-center gap-2"><label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" checked={rule.enabled} onChange={(event) => patch(rule.id, { enabled: event.target.checked })} />Enabled</label><Button type="button" variant="quiet" disabled={index === 0} onClick={() => onChange((current) => { const position = current.findIndex((item) => item.id === rule.id); if (position <= 0) return current; const next = [...current]; [next[position - 1], next[position]] = [next[position]!, next[position - 1]!]; return next; })}>Move up</Button><Button type="button" variant="quiet" onClick={() => onChange((current) => current.filter((item) => item.id !== rule.id))}>Remove condition</Button></div>
    </fieldset>)}
    <Button type="button" variant="secondary" disabled={rules.length >= 16} onClick={() => { const id = crypto.randomUUID(); onChange((current) => [...current, { id, left: "price:close", op: ">", right: "number", value: 0, enabled: true }]); }}>Add condition</Button>
    <p className="text-sm leading-6 text-muted">{explainRules(rules, state, logic)}</p>
  </section>;
}
