"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactElement, type ReactNode } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { DraftReview } from "@/components/strategies/draft-review";
import { Copilot } from "@/components/strategies/copilot";
import { StrategyImport } from "@/components/strategies/strategy-import";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import { postRun, type LabRunResponse } from "@/lib/api/browser";
import { createSavedStrategy, getSavedStrategy, updateSavedStrategy } from "@/lib/api/strategies";
import { PoolsDocumentSchema, type IndicatorSpec, type PoolRow, type RiskPreset, type SavedStrategy } from "@/lib/contract";
import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { BuilderSchema, DEFAULT_BUILDER, OPERATOR_LABELS, BUILDER_OPERATORS, builderErrors,
  explainRules, indicatorQuery, initialIndicatorParams, minimumBuilderBars, operandLabel, strategyFromBuilder,
  type BuilderConfig, type BuilderRule } from "@/lib/strategy-builder";
import { DEFAULT_TICKET, buildRequest } from "@/lib/lab/ticket";
import { formatPrice } from "@/lib/format";
import { INDICATOR_META, type IndicatorMeta } from "@/lib/indicators/catalogue";
import type { IndicatorGroup } from "@/lib/indicators/build";
import { builderFromStrategy, validateStrategy } from "@/lib/ai/strategy";
import type { Strategy } from "@/lib/contract/strategy";

const CONTROL = "min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50";
const noop = (): void => {};
const SECONDS = { "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400 } as const;

interface Props {
  pools: PoolRow[]; presets: RiskPreset[]; catalogue: IndicatorSpec[];
  mode: "live" | "fixtures"; savedId: string | null; initialPool: string;
}

export function StrategyBuilder({ pools, presets, catalogue, mode, savedId, initialPool }: Props): ReactElement {
  const [state, setState] = useState<BuilderConfig>({ ...DEFAULT_BUILDER, pool_id: initialPool });
  const [proposal, setProposal] = useState<Strategy | null>(null);
  const [history, setHistory] = useState<BuilderConfig[]>([]);
  const [future, setFuture] = useState<BuilderConfig[]>([]);
  const [saved, setSaved] = useState<SavedStrategy | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(savedId !== null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [poolMatches, setPoolMatches] = useState(pools);
  const [searchStatus, setSearchStatus] = useState<"ready" | "loading" | "error">("ready");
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
  const selectionKey = `${state.pool_id}:${state.timeframe}:${state.months}:${state.indicators.map(indicatorQuery).join(",")}`;
  const currentPreview = previewKey === selectionKey ? preview : null;
  const issues = builderErrors(state);
  let canonical: Strategy | null = null;
  try { canonical = validateStrategy(strategyFromBuilder(state), catalogue); }
  catch (failure) { if (issues.length === 0) issues.push(failure instanceof Error ? failure.message : "Check the indicator configuration."); }
  let proposalError: string | null = null;
  if (proposal) {
    try { builderFromStrategy(proposal, state, catalogue); }
    catch (failure) { proposalError = failure instanceof Error ? failure.message : "This draft cannot be applied."; }
  }
  const selected = poolIdentities.find((pool) => pool.pool_id === state.pool_id);
  const data = currentPreview?.dataset;
  const minimum = minimumBuilderBars(state);
  const rangeSpanned = data?.actual_start === data?.requested_start && data?.actual_end === data?.requested_end;
  const eligible = data?.provider === "coingecko" && data.coverage_complete && rangeSpanned && data.candle_count >= minimum;
  const unchanged = savedKey === JSON.stringify(state);
  const dataReason = !state.pool_id ? "Select a specific pool."
    : !data ? "Validate the selected historical period."
    : data.provider !== "coingecko" ? "History has unverified origin. The operator must load verified CoinGecko candles."
    : !data.coverage_complete ? "The requested period has unfetched history. Load it before running."
    : !rangeSpanned ? "The available candles do not span this entire period. Choose a shorter period or another pool."
    : data.candle_count < minimum ? `Only ${data.candle_count} candles are available; at least ${minimum} are required for warm-up and testing.` : null;

  useEffect(() => {
    if (savedId === null) return;
    let active = true;
    void getSavedStrategy(savedId).then((record) => {
      if (!active) return;
      const parsed = BuilderSchema.safeParse(record.builder);
      if (!parsed.success) throw new Error("This legacy strategy has no visual builder settings. Its original rules remain unchanged in the Lab.");
      setState(parsed.data); setSaved(record); setSavedKey(JSON.stringify(parsed.data)); setLoading(false);
    }).catch((failure: unknown) => {
      if (active) { setError(failure instanceof Error ? failure.message : "Strategy could not be reopened."); setLoading(false); }
    });
    return () => { active = false; };
  }, [savedId]);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => {
      setSearchStatus("loading");
      void fetch(`/api/pools?q=${encodeURIComponent(search)}`, { signal: controller.signal, cache: "no-store" })
        .then(async (response) => { if (!response.ok) throw new Error("Search unavailable"); return PoolsDocumentSchema.parse(await response.json()); })
        .then((body) => {
          if (controller.signal.aborted) return;
          setPoolMatches(body.pools); setSearchStatus("ready");
          setPoolIdentities((current) => [...new Map([...current, ...body.pools].map((pool) => [pool.pool_id, pool])).values()]);
        }).catch(() => { if (!controller.signal.aborted) setSearchStatus("error"); });
    }, 300);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [search]);

  useEffect(() => {
    if (!state.pool_id || selected) return;
    const controller = new AbortController();
    void fetch(`/api/pools?q=${encodeURIComponent(`solana_${state.pool_id.replace(/^solana_/, "")}`)}`, { signal: controller.signal, cache: "no-store" })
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
  }, [state.pool_id, selected]);

  function update(patch: Partial<BuilderConfig>): void {
    if (mutation.current) return;
    setState((current) => ({ ...current, ...patch })); setNotice(null); setResult(null);
  }

  function applyProposal(): void {
    if (!proposal || mutation.current) return;
    try {
      const next = builderFromStrategy(proposal, state, catalogue);
      setHistory((items) => [...items.slice(-19), state]); setFuture([]);
      setState(next); setProposal(null); setResult(null);
      setNotice("Proposal applied locally. Review the form, then explicitly save. No backtest was started.");
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Current strategy unchanged."); }
  }

  function restoreDraft(direction: "undo" | "redo"): void {
    if (mutation.current) return;
    const source = direction === "undo" ? history : future;
    const previous = source.at(-1);
    if (!previous) return;
    if (direction === "undo") { setHistory(source.slice(0, -1)); setFuture((items) => [...items, state]); }
    else { setFuture(source.slice(0, -1)); setHistory((items) => [...items, state]); }
    setState(previous); setProposal(null); setResult(null); setNotice("Restored editor snapshot locally. Historical runs are unchanged.");
  }

  async function validateData(): Promise<void> {
    const requestGeneration = ++generation.current;
    setDataLoading(true); setDataError(null);
    try {
      const params = new URLSearchParams({ pool: state.pool_id, timeframe: state.timeframe, months: String(state.months) });
      for (const study of state.indicators) params.append("studies", indicatorQuery(study));
      const response = await fetch(`/api/dataset?${params}`, { cache: "no-store" });
      const body: unknown = await response.json();
      if (!response.ok) {
        const message = typeof body === "object" && body !== null && "error" in body
          ? (body as { error?: { message?: string } }).error?.message : null;
        throw new Error(message ?? "History validation failed. Retry after checking the data service.");
      }
      const parsed = DatasetPreviewSchema.parse(body);
      if (requestGeneration === generation.current) { setPreview(parsed); setPreviewKey(selectionKey); }
    } catch (failure) {
      if (requestGeneration === generation.current) setDataError(failure instanceof Error ? failure.message : "History could not be validated.");
    } finally { if (requestGeneration === generation.current) setDataLoading(false); }
  }

  async function save(status: "draft" | "ready"): Promise<void> {
    if (mutation.current || issues.length || (status === "ready" && !eligible)) return;
    mutation.current = true; setBusy(true); setError(null); setNotice(null);
    try {
      const next = { ...state, status };
      const document = validateStrategy(strategyFromBuilder(next), catalogue);
      const record = saved === null ? await createSavedStrategy(document, next)
        : await updateSavedStrategy(saved.id, saved.revision, { document, builder: next });
      setSaved(record); setState(next); setSavedKey(JSON.stringify(next));
      window.history.replaceState(null, "", `/strategies/new?edit=${encodeURIComponent(record.id)}`);
      setNotice(status === "draft" ? "Draft saved. Data validation is still required before a run." : "Strategy saved with its pool, rules and execution settings.");
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Strategy could not be saved. Your settings are unchanged."); }
    finally { mutation.current = false; setBusy(false); }
  }

  async function run(): Promise<void> {
    if (mutation.current || !eligible || !unchanged || !saved || !currentPreview) return;
    mutation.current = true; setBusy(true); setError(null);
    try {
      const ticket = { ...DEFAULT_TICKET, market: state.direction === "long" ? "spot" as const : "margin" as const,
        direction: state.direction, leverage: 1, riskPct: state.risk_pct, maxPositions: state.max_positions,
        dailyLossPct: presets[0]!.config.daily_loss_limit_pct, maxDrawdownPct: presets[0]!.config.max_drawdown_pct };
      const request = buildRequest(ticket, presets, state.pool_id, undefined, saved.document);
      request.initial_equity_usd = state.initial_capital;
      request.costs = { ...request.costs!, fee_bps: state.fee_bps, base_slippage_bps: state.slippage_bps };
      request.dataset = { start: currentPreview.dataset.requested_start, end: currentPreview.dataset.requested_end,
        fingerprint: currentPreview.dataset.fingerprint, allow_partial: false };
      setResult(await postRun(request, mode));
      setNotice("Backtest stored. Results and reports use this exact strategy and dataset.");
    } catch (failure) { setError(failure instanceof Error ? failure.message : "The backtest could not complete."); }
    finally { mutation.current = false; setBusy(false); }
  }

  if (loading) return <section aria-label="Loading strategy" className="h-96 animate-pulse rounded-card bg-surface motion-reduce:animate-none" />;
  if (savedId !== null && saved === null) return <section className="space-y-4 p-4"><h1 className="text-xl text-ink">Strategy unavailable</h1><p role="alert" className="text-sm text-muted">{error}</p><Link className="inline-flex min-h-11 items-center text-accent" href={`/lab?strategy=${encodeURIComponent(savedId)}`}>Open original strategy in Lab</Link></section>;

  return <div className="min-w-0 space-y-5">
    <PageHeader title={saved ? "Edit strategy" : "New strategy"} subtitle="Configure rules, choose a Solana pool and validate its history. Simulation only." />
    <section className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5" aria-label="Strategy creation methods">
      <h2 className="text-base font-medium text-ink">Strategy workspace</h2>
      <p role="status" className="text-sm text-muted">{unchanged ? `Saved revision ${saved?.revision ?? ""}` : "Unsaved editor changes"} · {canonical ? "Schema-checked rules" : "Rules need attention"} · v{state.version}. Not backtested until a run completes.</p>
      <div className="flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={busy || history.length === 0} onClick={() => restoreDraft("undo")}>Undo applied proposal</Button><Button type="button" variant="secondary" disabled={busy || future.length === 0} onClick={() => restoreDraft("redo")}>Redo proposal</Button></div>
      <fieldset disabled={busy} className="min-w-0 space-y-4"><legend className="sr-only">Import and AI proposals</legend>
        <details><summary className="min-h-11 cursor-pointer text-sm text-ink">Import, export or edit JSON</summary><StrategyImport current={canonical} onPropose={setProposal} /></details>
        <details><summary className="min-h-11 cursor-pointer text-sm text-ink">AI Strategy Copilot</summary><Copilot strategy={canonical} disabled={busy} onPropose={setProposal} /></details>
        {proposal && canonical ? <DraftReview current={canonical} proposed={proposal} error={proposalError} onAccept={applyProposal} onReject={() => { setProposal(null); setNotice("Proposal rejected. Editor unchanged."); }} /> : null}
      </fieldset>
    </section>
    <div className="grid min-w-0 gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
      <form className="min-w-0 space-y-6" onSubmit={(event) => { event.preventDefault(); void save("ready"); }} aria-busy={busy}>
        <fieldset disabled={busy} className="min-w-0 space-y-6">
          <legend className="sr-only">Strategy configuration</legend>
        <Section title="Strategy details">
          <Field label="Strategy name (required)"><input className={CONTROL} type="text" autoComplete="off" value={state.name} maxLength={120} onChange={(event) => update({ name: event.target.value })} /></Field>
          <Field label="Description (optional)"><textarea className={`${CONTROL} py-2`} autoComplete="off" value={state.description} maxLength={2000} onChange={(event) => update({ description: event.target.value })} /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Direction"><select className={CONTROL} value={state.direction} onChange={(event) => update({ direction: event.target.value as BuilderConfig["direction"] })}><option value="long">Long only · spot</option><option value="both">Long and short · synthetic margin at 1×</option></select></Field>
            <Field label="Execution timeframe"><select className={CONTROL} value={state.timeframe} onChange={(event) => update({ timeframe: event.target.value as BuilderConfig["timeframe"] })}>{Object.keys(SECONDS).map((tf) => <option key={tf}>{tf}</option>)}</select></Field>
          </div>
          <p className="text-sm leading-6 text-muted">Rules use completed execution candles. Signals fill at the next available candle open. All indicators below use the same interval. Chart inspection never changes a completed run.</p>
          <p className="text-sm text-muted">Template: EMA price crossover with RSI exit and ATR stop. Change any condition below. Short-only is not supported by this engine.</p>
        </Section>
        <Section title="Indicator library">
          <div className="grid gap-3 sm:grid-cols-2"><Field label="Search indicators"><input className={CONTROL} type="search" autoComplete="off" value={studySearch} onChange={(event) => setStudySearch(event.target.value)} /></Field><Field label="Category"><select className={CONTROL} value={category} onChange={(event) => setCategory(event.target.value)}><option value="all">All categories</option><option value="trend">Trend</option><option value="oscillator">Momentum</option><option value="volatility">Volatility</option><option value="volume">Volume and money flow</option><option value="context">Returns and statistics</option></select></Field></div>
          <p className="text-sm text-muted">{catalogue.length} tested backend indicators. Parameters and outputs come from the engine registry.</p>
          <div className="flex flex-wrap gap-2">{catalogue.filter((spec) => (category === "all" || spec.category === category) && `${spec.name} ${spec.display_name}`.toLowerCase().includes(studySearch.toLowerCase())).map((spec) => <Button key={spec.name} type="button" variant="secondary" disabled={state.indicators.length >= 12} onClick={() => update({ indicators: [...state.indicators, { id: crypto.randomUUID(), ind: spec.name, period: initialIndicatorParams(spec).period ?? 14, params: initialIndicatorParams(spec), component: spec.component_outputs[0], visible: true, oversold: 30, overbought: 70 }] })}>Add {spec.name.toUpperCase()}</Button>)}</div>
          <p className="text-sm text-muted">EMA and RSI use candle close. ATR uses high, low and previous close. Source-price selection is not supported.</p>
          {state.indicators.map((study) => <fieldset key={study.id} className="space-y-3 border-t border-line pt-4"><legend className="pr-3 text-sm font-medium text-ink">{study.ind.toUpperCase()} · {study.period} · {state.timeframe}</legend>
            <div className="flex flex-wrap items-end gap-3">{catalogue.find((spec) => spec.name === study.ind)?.params.map((param) => <NumberField key={param.name} label={`${study.ind.toUpperCase()} ${param.name}`} value={study.params?.[param.name] ?? (param.name === "period" ? study.period : Number(param.default))} min={param.minimum ?? 1} max={param.maximum ?? 1000} step={param.step ?? 1} onChange={(value) => update({ indicators: state.indicators.map((item) => item.id === study.id ? { ...item, ...(param.name === "period" ? { period: value } : {}), params: { ...(item.params ?? { period: item.period }), [param.name]: value } } : item) })} />)}
              {(catalogue.find((spec) => spec.name === study.ind)?.component_outputs.length ?? 0) > 0 ? <Field label={`${study.ind.toUpperCase()} output`}><select className={CONTROL} value={study.component ?? ""} onChange={(event) => update({ indicators: state.indicators.map((item) => item.id === study.id ? { ...item, component: event.target.value } : item) })}>{catalogue.find((spec) => spec.name === study.ind)?.component_outputs.map((output) => <option key={output}>{output}</option>)}</select></Field> : null}
              <label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" checked={study.visible} onChange={(event) => update({ indicators: state.indicators.map((item) => item.id === study.id ? { ...item, visible: event.target.checked } : item) })} />Display {study.ind === "ema" ? "overlay" : "panel"}</label>
              <Button type="button" variant="quiet" onClick={() => update({ indicators: state.indicators.filter((item) => item.id !== study.id) })}>Remove {study.ind.toUpperCase()}</Button></div>
            {study.ind === "rsi" ? <p className="text-sm text-muted">RSI ranges from 0 to 100. Set oversold or overbought numeric thresholds directly in the entry and exit conditions below.</p> : null}
          </fieldset>)}
        </Section>
        <Rules title="Entry conditions" rules={state.entry} logic={state.entry_logic} onLogic={(entry_logic) => update({ entry_logic })} state={state} onChange={(entry) => update({ entry })} />
        {state.direction === "both" ? <Rules title="Short entry conditions" rules={state.short_entry} logic={state.short_logic} onLogic={(short_logic) => update({ short_logic })} state={state} onChange={(short_entry) => update({ short_entry })} /> : null}
        <Rules title="Exit conditions" rules={state.exit} logic={state.exit_logic} onLogic={(exit_logic) => update({ exit_logic })} state={state} onChange={(exit) => update({ exit })} />
        <Section title="Risk and execution assumptions">
          <div className="grid gap-4 sm:grid-cols-2">
            <NumberField label="Initial capital (USD)" value={state.initial_capital} min={1} max={10000000} onChange={(initial_capital) => update({ initial_capital })} />
            <NumberField label="Risk per trade (%)" value={state.risk_pct} min={0.01} max={2} step={0.01} onChange={(risk_pct) => update({ risk_pct })} />
            <NumberField label="Maximum open positions" value={state.max_positions} min={1} max={10} onChange={(max_positions) => update({ max_positions })} />
            <Field label="Stop-loss type"><select className={CONTROL} value={state.stop_type} onChange={(event) => update({ stop_type: event.target.value as "atr" | "percent" })}><option value="atr">ATR distance</option><option value="percent">Percentage distance</option></select></Field>
            {state.stop_type === "atr" ? <><Field label="ATR for stop"><select className={CONTROL} value={state.atr_id} onChange={(event) => update({ atr_id: event.target.value })}><option value="">Select ATR</option>{state.indicators.filter((item) => item.ind === "atr").map((item) => <option key={item.id} value={item.id}>ATR {item.period} · {state.timeframe}</option>)}</select></Field><NumberField label="ATR multiplier" value={state.atr_multiple} min={0.1} max={50} step={0.1} onChange={(atr_multiple) => update({ atr_multiple })} /></> : <NumberField label="Stop distance (%)" value={state.stop_percent} min={0.1} max={100} step={0.1} onChange={(stop_percent) => update({ stop_percent })} />}
            <NumberField label="Take profit (R multiple)" value={state.target_r} min={0.1} max={50} step={0.1} onChange={(target_r) => update({ target_r })} />
            <NumberField label="Maximum holding candles" value={state.max_hold} min={1} max={100000} onChange={(max_hold) => update({ max_hold })} />
            <NumberField label="Trading fee per side (bps)" value={state.fee_bps} min={0} max={1000} step={0.1} onChange={(fee_bps) => update({ fee_bps })} />
            <NumberField label="Base slippage per side (bps)" value={state.slippage_bps} min={0} max={1000} step={0.1} onChange={(slippage_bps) => update({ slippage_bps })} />
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" checked={state.trailing} onChange={(event) => update({ trailing: event.target.checked })} />Enable trailing stop using the selected stop distance</label>
          <p className="text-sm leading-6 text-muted">All costs are modelled, not sourced venue fees. Network fee: $0.02 per fill. Impact: 100 bps × order notional / candle volume. Entry participation cap: 5%. Stops win if stop and target touch in one candle. Margin borrow: {presets[0]?.config.borrow_rate_bps_per_day ?? "unavailable"} bps/day; no venue funding is modelled.</p>
        </Section>
        <Section title="Market and historical period">
          <Field label="Search cached Solana pairs, addresses or DEXes"><input className={CONTROL} type="search" autoComplete="off" maxLength={200} value={search} onChange={(event) => setSearch(event.target.value)} /></Field>
          <p role="status" className="text-sm text-muted">{searchStatus === "loading" ? "Searching the cached catalogue…" : searchStatus === "error" ? "Pool search failed. Change the search or reload to retry." : `${poolMatches.length} matching cached pools. Non-stablecoin base symbols first, then highest observed 24h volume and liquidity. Stablecoin classification uses symbols, not a verified peg. These are historical maxima, not live prices or investment recommendations.`}</p>
          <Field label="Specific Solana pool (required)"><select className={CONTROL} value={state.pool_id} onChange={(event) => update({ pool_id: event.target.value })}><option value="">Choose a pool, not just a token</option>{state.pool_id && !poolMatches.some((pool) => pool.pool_id === state.pool_id) ? <option value={state.pool_id}>{selected?.name ?? state.pool_id} · selected pool</option> : null}{poolMatches.map((pool) => <option key={pool.pool_id} value={pool.pool_id}>{pool.name ?? `${pool.base_symbol ?? "?"}/${pool.quote_symbol ?? "?"}`} · {pool.dex ?? "DEX unknown"} · {pool.address.slice(0, 8)}…{pool.address.slice(-4)}</option>)}</select></Field>
          {searchStatus === "ready" && poolMatches.length === 0 ? <p className="text-sm text-muted">No cached pools match this search. Clear it or try a token symbol, full pool address or DEX name.</p> : null}
          {pools.length === 0 ? <p className="text-sm text-warn">No cached pools. Ask the operator to discover and seed pool history, then reload this page.</p> : null}
          {selected ? <div className="space-y-2 text-sm text-muted"><p>Network: Solana · DEX: {selected.dex ?? "Unknown"}. Cached catalogue, not live search.</p><details><summary className="min-h-11 cursor-pointer text-ink">Inspect full pool identity</summary><p className="break-all">Pool: {selected.address}</p><p className="break-all">Base: {selected.base_token ?? "Unknown"}</p><p className="break-all">Quote: {selected.quote_token ?? "Unknown"}</p></details></div> : null}
          {initialPool ? <Button type="button" variant="quiet" onClick={() => update({ pool_id: initialPool })}>Return to pool selected in Lab</Button> : null}
          <Field label="Historical period"><select className={CONTROL} value={state.months} onChange={(event) => update({ months: Number(event.target.value) as BuilderConfig["months"] })}>{[2, 3, 4, 6, 12].map((months) => <option key={months} value={months}>{months} calendar months</option>)}</select></Field>
          <Button type="button" variant="secondary" disabled={!state.pool_id || dataLoading || busy} onClick={() => void validateData()}>{dataLoading ? "Validating history…" : "Validate historical data"}</Button>
          <p className="text-sm leading-6 text-muted">This checks native {state.timeframe} candles in the local cache. It does not spend provider quota. Missing history requires an operator import; 12 months requires Analyst history access. No period or pool is silently substituted.</p>
          {dataLoading ? <div aria-label="Validating history" className="h-28 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /> : null}
          {dataError ? <p role="alert" className="text-sm text-neg">{dataError}</p> : null}
          {data ? <div className="space-y-3" role="status"><h3 className="text-sm font-medium text-ink">{eligible ? "History eligible for backtesting" : "History is not eligible"}</h3>
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm"><dt>Source</dt><dd>{data.provider === "coingecko" ? "Verified CoinGecko pool OHLCV" : "Unverified local cache"}</dd><dt>Requested UTC</dt><dd>{utc(data.requested_start)} to {utc(data.requested_end)} (exclusive)</dd><dt>Actual UTC</dt><dd>{utc(data.actual_start)} to {utc(data.actual_end)}</dd><dt>Candles / gaps</dt><dd>{data.candle_count} / {data.missing_intervals} omitted intervals</dd><dt>Retrieved UTC</dt><dd>{utc(data.retrieved_at)}</dd><dt>Fingerprint</dt><dd className="break-all font-mono text-xs">{data.fingerprint}</dd></dl>
            {data.warnings.map((warning) => <p key={warning} className="text-sm text-warn">{warning}</p>)}
            {!data.coverage_complete ? <p className="break-all text-sm text-muted">Operator: <code>python -m strategy_lab.ingest.history_cli --pool {state.pool_id} --tf {state.timeframe} --months {state.months}</code>. Review the dry-run budget before adding --yes.</p> : null}
          </div> : null}
          {currentPreview && currentPreview.candles.length > 0 ? <PriceChart candles={currentPreview.candles} bucketSeconds={SECONDS[state.timeframe]} frameKey={`${selectionKey}:${data?.fingerprint}`} trades={result?.run.result.trades ?? []} liquidations={[]} showEvents={result !== null} precision={6} label={selected?.name ?? state.pool_id} timeframeLabel={state.timeframe} groups={previewGroups(currentPreview, state)} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={noop} initialBars={150} /> : null}
        </Section>
        </fieldset>
      </form>
      <aside className="min-w-0 xl:sticky xl:top-4 xl:self-start">
        <Section title="Review and save">
          <p className="text-sm font-medium text-ink">{state.name || "Name required"} · v{state.version}</p>
           <p className="text-sm leading-6 text-muted">Enter long when {explainRules(state.entry, state, state.entry_logic)}. Exit when {explainRules(state.exit, state, state.exit_logic)}, or when the stop, target or holding limit fires.</p>
           {state.direction === "both" ? <p className="text-sm text-muted">Short when {explainRules(state.short_entry, state, state.short_logic)}.</p> : null}
          <p className="break-words text-sm text-ink">{selected?.name ?? "No pool selected"} · {selected?.dex ?? "No DEX"} · Solana</p>
          <p className="text-sm text-muted">{state.timeframe} execution · {state.months} months · ${state.initial_capital.toLocaleString()} capital · {state.risk_pct}% risk per trade</p>
          <p className="text-sm text-muted">{state.fee_bps} bps fees + {state.slippage_bps} bps base slippage per side, plus modelled impact and network fees.</p>
          {issues.length ? <ul role="alert" className="space-y-2 text-sm text-neg">{issues.map((issue) => <li key={issue}>{issue}</li>)}</ul> : <p className="text-sm text-pos">Rule configuration is valid.</p>}
          <p className="text-sm text-muted">Drafts can be saved before data validation. The existing persistence model requires valid rule groups; incomplete rules cannot be saved yet.</p>
          {dataReason ? <p className="text-sm text-warn">{dataReason}</p> : null}
          <div className="flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={busy || issues.length > 0} onClick={() => void save("draft")}>Save draft</Button><Button type="button" variant="secondary" disabled={busy || issues.length > 0 || !eligible} onClick={() => void save("ready")}>Save strategy</Button></div>
          <Button type="button" className="w-full" disabled={busy || !eligible || !unchanged || !saved || issues.length > 0} onClick={() => void run()}>{busy ? "Working…" : "Run backtest"}</Button>
          {!unchanged ? <p className="text-sm text-muted">Save the current settings before running.</p> : null}
          {notice ? <p role="status" className="text-sm text-pos">{notice}</p> : null}
          {error ? <p role="alert" className="text-sm text-neg">{error}</p> : null}
          {saved ? <Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/strategies/new?edit=${encodeURIComponent(saved.id)}`}>Reopen saved configuration</Link> : null}
          {result ? <div className="space-y-2 border-t border-line pt-3"><h3 className="text-sm font-medium text-ink">Backtest complete · {result.run.result.trades.length} simulated trades</h3><p className="text-sm text-ink">Final equity: {formatPrice(result.run.result.equity.at(-1)?.equity_usd ?? state.initial_capital)}</p><Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/runs/${encodeURIComponent(result.run.run_id)}/research`}>Inspect frozen candles and trades</Link><Link className="inline-flex min-h-11 items-center text-sm text-accent" href="/runs">Open Runs</Link><Link className="inline-flex min-h-11 items-center text-sm text-accent" href={`/reports?run=${encodeURIComponent(result.run.run_id)}`}>View report</Link></div> : null}
          <details><summary className="min-h-11 cursor-pointer text-sm text-muted">Advanced: generated rule JSON (read only)</summary><pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{issues.length ? "Fix the form to generate a valid strategy." : JSON.stringify(strategyFromBuilder(state), null, 2)}</pre></details>
        </Section>
      </aside>
    </div>
    <p className="text-sm text-muted">Data by <a className="inline-flex min-h-11 items-center text-accent underline" href="https://www.coingecko.com/">CoinGecko</a>. Cached Solana pool OHLCV, simulation only.</p>
  </div>;
}

function utc(ts: number | null): string { return ts === null ? "Unavailable" : new Date(ts * 1000).toISOString().replace("T", " ").slice(0, 16); }
function previewGroups(preview: DatasetPreview, state: BuilderConfig): IndicatorGroup[] {
  return state.indicators.filter((study) => study.visible).flatMap((study) => {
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
function Section({ title, children }: { title: string; children: ReactNode }): ReactElement {
  return <section className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5"><h2 className="text-base font-medium text-ink">{title}</h2>{children}</section>;
}
function Field({ label, children }: { label: string; children: ReactNode }): ReactElement {
  return <label className="block min-w-0 space-y-2 text-sm text-muted"><span>{label}</span>{children}</label>;
}
function NumberField({ label, value, onChange, min, max, step = 1 }: { label: string; value: number; onChange: (value: number) => void; min: number; max: number; step?: number }): ReactElement {
  return <Field label={label}><input className={CONTROL} type="number" autoComplete="off" value={Number.isNaN(value) ? "" : value} min={min} max={max} step={step} onChange={(event) => onChange(event.target.value === "" ? NaN : Number(event.target.value))} /></Field>;
}
function Rules({ title, rules, state, onChange, logic = "all", onLogic }: { title: string; rules: BuilderRule[]; state: BuilderConfig; onChange: (rules: BuilderRule[]) => void; logic?: "all" | "any"; onLogic: (value: "all" | "any") => void }): ReactElement {
  const operands = ["price:open", "price:high", "price:low", "price:close", "price:volume", ...state.indicators.map((item) => item.id)];
  function patch(index: number, value: Partial<BuilderRule>): void { onChange(rules.map((rule, i) => i === index ? { ...rule, ...value } : rule)); }
  return <Section title={title}><Field label={`${title} logic`}><select className={CONTROL} value={logic} onChange={(event) => onLogic(event.target.value as "all" | "any")}><option value="all">ALL / AND: every enabled condition</option><option value="any">ANY / OR: at least one enabled condition</option></select></Field><p className="text-sm text-muted">Values are unavailable during indicator warm-up.</p>
    {rules.map((rule, index) => <fieldset key={rule.id} className="space-y-3 border-t border-line pt-3"><legend className="pr-2 text-sm text-ink">Condition {index + 1}</legend><div className="grid gap-3 sm:grid-cols-2"><Field label="Left operand"><select className={CONTROL} value={rule.left} onChange={(event) => patch(index, { left: event.target.value })}>{operands.map((id) => <option key={id} value={id}>{operandLabel(id, state)}</option>)}</select></Field><Field label="Comparison"><select className={CONTROL} value={rule.op} onChange={(event) => patch(index, { op: event.target.value as BuilderRule["op"] })}>{BUILDER_OPERATORS.map((op) => <option key={op} value={op}>{OPERATOR_LABELS[op]}</option>)}</select></Field><Field label="Right operand"><select className={CONTROL} value={rule.right} onChange={(event) => patch(index, { right: event.target.value })}><option value="number">Numeric threshold</option>{operands.map((id) => <option key={id} value={id}>{operandLabel(id, state)}</option>)}</select></Field>{rule.right === "number" ? <NumberField label="Threshold value" value={rule.value} min={-1000000000} max={1000000000} step={0.01} onChange={(value) => patch(index, { value })} /> : null}</div>
      <div className="flex flex-wrap items-center gap-2"><label className="flex min-h-11 items-center gap-2 text-sm text-ink"><input type="checkbox" checked={rule.enabled} onChange={(event) => patch(index, { enabled: event.target.checked })} />Enabled</label><Button type="button" variant="quiet" disabled={index === 0} onClick={() => { const next = [...rules]; [next[index - 1], next[index]] = [next[index]!, next[index - 1]!]; onChange(next); }}>Move up</Button><Button type="button" variant="quiet" onClick={() => onChange(rules.filter((_, i) => i !== index))}>Remove condition</Button></div>
    </fieldset>)}
    <Button type="button" variant="secondary" disabled={rules.length >= 16} onClick={() => onChange([...rules, { id: crypto.randomUUID(), left: "price:close", op: ">", right: "number", value: 0, enabled: true }])}>Add condition</Button>
    <p className="text-sm leading-6 text-muted">{explainRules(rules, state, logic)}</p>
  </Section>;
}
