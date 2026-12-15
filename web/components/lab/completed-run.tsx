"use client";

import Link from "next/link";
import { useState, type ReactElement } from "react";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import type { LabRunResponse } from "@/lib/api/browser";
import { StrategySchema } from "@/lib/contract";
import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { formatUsd } from "@/lib/format";
import { utc } from "@/lib/lab/readiness";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { PerformanceKpis } from "./performance-kpis";
import { PriceChart } from "./price-chart";
import { Results } from "./results";
import { QuickGuide } from "./quick-guide";

const SECONDS = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "1d": 86400 } as const;

const ENDINGS = {
  windowEnd: "Research window ended", coverageEnd: "Source coverage ended",
  confirmedTermination: "Confirmed pool termination", sourceFailure: "Data source interrupted",
};

export function CompletedRun({ data, onNew }: { data: LabRunResponse; onNew?: () => void }): ReactElement {
  const [inspect, setInspect] = useState(false);
  const run = data.run;
  const datasets = Object.values(run.manifest.validation.datasets ?? {});
  const dataset = datasets.length === 1 ? datasets[0] : undefined;
  const snapshot = useResearchResource(inspect ? `/api/runs/${encodeURIComponent(run.run_id)}/dataset` : null, DatasetPreviewSchema);
  const frozen = snapshot.resource.kind === "ready" ? snapshot.resource.data : null;
  const matches = !!dataset && !!frozen && frozen.dataset.fingerprint === dataset.fingerprint && frozen.dataset.content_hash === dataset.content_hash
    && frozen.dataset.pool_id === dataset.pool_id && frozen.dataset.timeframe === run.manifest.base_timeframe && frozen.dataset.provider === "coingecko";
  let title = "Stored strategy result";
  try { title = StrategySchema.parse(JSON.parse(run.manifest.strategy)).name; } catch { /* Legacy manifests keep their original document available below. */ }
  return <div className="min-w-0 space-y-5">
    <PageHeader title="Backtest results" subtitle={`${title} · ${data.mode === "fixtures" ? "Synthetic demonstration" : "completed run"} ${run.run_id}`} />
    {data.mode === "fixtures" ? <p role="status" className="text-warn">Synthetic demonstration. This example was generated from test candles. No market backtest was executed.</p> : <QuickGuide results />}
    <div className="flex flex-wrap items-center gap-4">{onNew ? <Button variant="secondary" onClick={onNew}>Return to research setup</Button> : <Link className="inline-flex min-h-11 items-center text-sm text-accent underline" href="/lab">New research setup</Link>}<Link className="inline-flex min-h-11 items-center text-sm text-accent underline" href={`/reports?run=${encodeURIComponent(run.run_id)}`}>Report for this run</Link><Link className="inline-flex min-h-11 items-center text-sm text-accent underline" href="/runs">Run history</Link></div>
    <section className="min-w-0 space-y-3 rounded-card border border-line bg-surface p-5"><h2 className="text-lg font-medium text-ink">{run.result.metrics.trade_count === 0 ? "Completed with zero trades" : "Completed backtest"}</h2><p className="max-w-prose text-sm leading-6 text-muted">{run.result.metrics.trade_count === 0 ? "The engine recorded no closed trades for these rules and candles. This is the actual result, not a missing ledger or a sample outcome. Review the rules, warm-up and risk log before another test." : "Every figure and trade below belongs to this persisted run. Research selections and later cache imports cannot change it."}</p>
      <p className="break-all text-sm text-ink">{dataset?.source_type === "coin_ohlcv" ? `${dataset.pair ?? run.result.pool_id} · CoinGecko asset reference price · USD · ${run.manifest.base_timeframe}` : <>{dataset?.pair ?? run.result.pool_id} · {dataset?.network ?? "Network not recorded"} · {dataset?.dex ?? "DEX not recorded in this legacy run"} · {run.manifest.base_timeframe}</>}</p>
      {dataset ? <><p className="text-sm leading-6 text-muted">Requested: {utc(dataset.requested_start)} to {utc(dataset.requested_end)} (exclusive). Actual: {utc(dataset.actual_start)} to {utc(dataset.actual_end)}. {dataset.candle_count} candles, {dataset.missing_intervals} omitted intervals. Source: {dataset.provider}.</p><p className="break-all font-mono text-xs text-muted">Dataset: {dataset.fingerprint}</p>{dataset.warnings.map((warning) => <p key={warning} className="text-sm text-warn">{warning}</p>)}</> : <p className="text-sm text-warn">This older or portfolio run has no single frozen dataset description. Its stored metrics remain available, but exact candle inspection is unavailable. No current cache chart is substituted.</p>}
    </section>
    <section aria-label="Execution and valuation" className="min-w-0 space-y-2 text-sm leading-6 text-muted">
      <h2 className="font-medium text-ink">Execution and valuation · Engine {run.manifest.engine_version}</h2>
      {run.manifest.validation.execution_model && run.result.terminal ? <>
        <p>Prior completed interval · {run.manifest.validation.execution_model}. Ending equity includes inventory at its last close. A mark does not guarantee a sale.</p>
        <p className="tnum">Cash: {formatUsd(run.result.equity.at(-1)?.cash_usd ?? run.result.initial_equity_usd)} · Realised PnL on closed trades: {run.result.realised_pnl_usd === undefined ? "Unavailable" : formatUsd(run.result.realised_pnl_usd)}</p>
        {run.result.terminal.map((end) => <p key={end.pool_id} className="break-words">{ENDINGS[end.reason]} · {end.pool_id} · {end.missing_intervals} missing intervals · {dataset?.source_type === "coin_ohlcv" ? `${end.zero_volume_bars} candles with volume unavailable` : `${end.zero_volume_bars} zero-volume candles`} · {end.unfilled_exits} unexecutable exits</p>)}
        {run.result.open_positions?.map((p) => <p key={p.pool_id} className="tnum break-words text-warn">Still open: {p.quantity} units {p.side} in {p.pool_id}. Mark ${p.mark_price} on the candle starting {utc(p.mark_ts)}. Unrealised PnL {formatUsd(p.unrealised_pnl_usd)} before {formatUsd(p.entry_fees_usd)} entry fees and {formatUsd(p.financing_usd)} carry.</p>)}
      </> : <p className="text-warn">Legacy methodology. Opening fills may use later volume and a pool-end sale may reflect the window boundary. Rerun the saved strategy to compare a new result.</p>}
    </section>
    <section aria-label="Completed-run overview" className="min-w-0"><PerformanceKpis run={data} /></section>
    <section className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5"><h2 className="text-lg font-medium text-ink">Inspect execution candles</h2><p className="max-w-prose text-sm leading-6 text-muted">Open the exact frozen OHLCV used by this engine run with its recorded entries and exits. Timeframe and instrument are fixed. Stops shown in the trade ledger are recorded initial levels, not an invented trailing path.</p><Button variant="secondary" disabled={!dataset} aria-expanded={inspect} onClick={() => setInspect((value) => !value)}>{inspect ? "Close execution chart" : "Open execution chart"}</Button>
      {inspect && snapshot.resource.kind === "loading" ? <div role="status" className="space-y-3"><p className="text-sm text-muted">Loading and verifying the frozen dataset…</p><div className="h-64 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /></div> : null}
      {inspect && snapshot.resource.kind === "error" ? <div role="alert" className="space-y-3"><p className="text-sm text-neg">{snapshot.resource.message}</p><Button variant="secondary" onClick={snapshot.retry}>Retry frozen chart</Button></div> : null}
      {inspect && frozen && !matches ? <p role="alert" className="text-sm text-neg">Frozen dataset does not match the run manifest or its verified provider. Chart withheld. Ask the operator to investigate.</p> : null}
      {inspect && frozen && matches ? <PriceChart candles={frozen.candles} bucketSeconds={SECONDS[run.manifest.base_timeframe]} frameKey={`${run.run_id}:${frozen.dataset.fingerprint}`} trades={run.result.trades} liquidations={run.manifest.risk_config.market_mode === "margin" ? run.result.liquidations ?? [] : []} showEvents precision={6} label={frozen.dataset.pair ?? frozen.dataset.pool_id} timeframeLabel={run.manifest.base_timeframe} groups={[]} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={() => {}} initialBars={150} /> : null}
    </section>
    <Results data={data} />
    <details className="min-w-0 rounded-card border border-line bg-surface p-5"><summary className="min-h-11 cursor-pointer text-sm text-ink">Exact saved strategy, risk, costs and provenance</summary><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs leading-6 text-muted">{JSON.stringify(run.manifest, null, 2)}</pre></details>
    <p className="text-xs text-muted">Data by <a className="inline-flex min-h-11 items-center text-accent underline" href="https://www.coingecko.com/">CoinGecko</a>. Stored results are simulations, not live orders or evidence of future returns.</p>
  </div>;
}
