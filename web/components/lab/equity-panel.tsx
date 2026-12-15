"use client";

import dynamic from "next/dynamic";

import type { LabRunResponse } from "@/lib/api/browser";
import { formatPercent, formatUsd } from "@/lib/format";

const EquityChart = dynamic(() => import("./equity-chart").then((module) => module.EquityChart), {
  ssr: false,
  loading: () => <div className="h-[190px] w-full" aria-hidden />,
});

export function EquityPanel({ run }: { run: LabRunResponse }) {
  const metrics = run.run.result.metrics;
  const tone =
    metrics.total_return > 0 ? "text-pos" : metrics.total_return < 0 ? "text-neg" : "text-muted";

  return (
    <section aria-label="Equity curve" className="rounded-card border border-line bg-surface">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3.5">
        <div className="min-w-0">
          <h2 className="text-[13px] font-medium text-ink">Equity curve</h2>
          <p className="mt-0.5 text-[11px] leading-4 text-muted">
            Marked on every bar, not only at trade closes.
          </p>
        </div>
        <div className="text-right md:text-left">
          <p className="tnum text-[16px] font-medium leading-6 text-ink">
            {formatUsd(metrics.final_equity_usd)}
          </p>
          <p className={`tnum text-[11px] leading-4 ${tone}`}>
            {formatPercent(metrics.total_return)} from {formatUsd(run.run.result.initial_equity_usd)}
          </p>
        </div>
      </div>

      <div className="px-2 pb-2 pt-2">
        <EquityChart
          compact
          runId={run.run.run_id}
          equity={run.run.result.equity}
          trades={run.run.result.trades}
          initialEquity={run.run.result.initial_equity_usd}
          segments={run.run.result.splits?.segments}
        />
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 py-2 text-[10px] leading-4 text-faint">
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2 w-3 rounded-sm bg-pos/45" />
          Train
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2 w-3 rounded-sm bg-info/45" />
          Validation
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden className="h-2 w-3 rounded-sm bg-accent/70" />
          Out of sample
        </span>
        <span className="ml-auto">Dashed line: split boundary</span>
      </div>
    </section>
  );
}
