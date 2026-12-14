"use client";

import Link from "next/link";
import type { ReactElement } from "react";
import { PriceChart } from "@/components/lab/price-chart";
import type { DatasetPreview } from "@/lib/contract/dataset";
import type { RunEnvelope } from "@/lib/contract";
import { formatPercent, formatUsd } from "@/lib/format";

export function FrozenRun({ run, snapshot }: { run: RunEnvelope; snapshot: DatasetPreview }): ReactElement {
  const dataset = snapshot.dataset;
  const step = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "1d": 86400 }[run.manifest.base_timeframe];
  return <div className="min-w-0 space-y-5"><header><h1 className="text-2xl font-medium text-ink">{dataset.pair ?? "Pool research result"}</h1><p className="mt-2 text-sm text-muted">{run.run_id} · {run.manifest.base_timeframe} · Simulation only</p></header>
    <section className="space-y-3 rounded-card border border-line bg-surface p-4"><h2 className="text-base text-ink">Frozen execution dataset</h2><p className="break-all text-sm text-muted">Solana pool: {dataset.pool_id}</p><p className="text-sm text-muted"><span className="tnum">{new Date(dataset.requested_start * 1000).toISOString()} to {new Date(dataset.requested_end * 1000).toISOString()}</span> (exclusive). {dataset.candle_count} validated candles · {dataset.provider} · {dataset.missing_intervals} missing intervals.</p><p className="break-all font-mono text-xs text-muted">Dataset fingerprint: {dataset.fingerprint}</p><p className="text-sm text-muted">This chart reads the run snapshot, not the current cache. Later imports and strategy edits cannot change it.</p>
      <PriceChart candles={snapshot.candles} bucketSeconds={step} frameKey={dataset.fingerprint} trades={run.result.trades} liquidations={[]} showEvents precision={6} label={dataset.pair ?? dataset.pool_id} timeframeLabel={dataset.timeframe} groups={[]} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={() => {}} initialBars={150} />
    </section>
    <section className="space-y-3 rounded-card border border-line bg-surface p-4">
      <h2 className="text-base text-ink">Performance and simulated trades</h2>
      <p className="text-sm text-ink">Net return <span className="tnum">{formatPercent(run.result.metrics.total_return)}</span> · Maximum drawdown <span className="tnum">{formatPercent(run.result.metrics.max_drawdown_fraction)}</span> · <span className="tnum">{run.result.trades.length}</span> trades</p>
      <div className="overflow-x-auto" role="region" aria-label="Simulated trades" tabIndex={0}>
        <table className="w-full text-right text-sm">
          <caption className="sr-only">Immutable simulated trade ledger</caption>
          <thead><tr>{["Direction", "Entry UTC", "Exit UTC", "Entry price", "Exit price", "PnL", "Fees", "Slippage", "Exit reason"].map((label) => <th key={label} scope="col" className="whitespace-nowrap p-3 font-medium text-muted first:text-left last:text-left">{label}</th>)}</tr></thead>
          <tbody>{run.result.trades.map((trade, index) => <tr key={index} className="border-t border-line text-ink">
            <td className="p-3 text-left">{trade.side}</td>
            <td className="tnum whitespace-nowrap p-3">{new Date(trade.entry_ts * 1000).toISOString()}</td>
            <td className="tnum whitespace-nowrap p-3">{new Date(trade.exit_ts * 1000).toISOString()}</td>
            <td className="tnum p-3">{trade.entry_price}</td><td className="tnum p-3">{trade.exit_price}</td>
            <td className="tnum p-3">{formatUsd(trade.pnl_usd)}</td><td className="tnum p-3">{formatUsd(trade.fees_usd)}</td>
            <td className="tnum p-3">{formatUsd(trade.slippage_usd)}</td><td className="p-3 text-left">{trade.exit_reason}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </section>
    <nav className="flex flex-wrap gap-4"><Link className="inline-flex min-h-11 items-center text-accent" href={`/reports?run=${run.run_id}`}>Full report and equity curve</Link><Link className="inline-flex min-h-11 items-center text-accent" href={`/runs/${run.run_id}/replay`}>Recorded replay (when available)</Link></nav>
    <p className="text-sm text-muted">Data by <a className="inline-flex min-h-11 items-center text-accent underline" href="https://www.coingecko.com/">CoinGecko</a>. Pool OHLCV in USD, not a native exchange pair.</p>
    <details className="rounded-card border border-line bg-surface p-4"><summary className="min-h-11 cursor-pointer text-sm text-ink">Exact saved strategy and modelled costs</summary><pre className="overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{run.manifest.strategy}{"\n"}{JSON.stringify(run.manifest.cost_model, null, 2)}</pre></details>
  </div>;
}
