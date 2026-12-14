"use client";

import type { LabRunResponse } from "@/lib/api/browser";
import {
  formatNumber,
  formatPercent,
  formatRatio,
  formatSignedUsd,
  formatUsd,
} from "@/lib/format";

interface PerformanceKpisProps {
  run: LabRunResponse;
}

type Tone = "ink" | "pos" | "neg" | "liq" | "warn";

const TONE_CLASS: Record<Tone, string> = {
  ink: "text-ink",
  pos: "text-pos",
  neg: "text-neg",
  liq: "text-liq",
  warn: "text-warn",
};

function Tile({
  label,
  value,
  detail,
  tone = "ink",
}: {
  label: string;
  value: string;
  detail: string;
  tone?: Tone;
}) {
  return (
    <div className="min-w-0 bg-surface px-3 py-2.5">
      <p className="truncate text-[10.5px] leading-4 text-faint">{label}</p>
      <p
        className={`tnum mt-0.5 truncate text-[17px] font-medium leading-6 tracking-[-0.01em] ${TONE_CLASS[tone]}`}
        title={value}
        aria-label={value}
      >
        {value}
      </p>
      <p className="mt-0.5 break-words text-[10px] leading-4 text-faint" title={detail}>
        {detail}
      </p>
    </div>
  );
}

/**
 * Seven figures, each one a number the engine returned. Nothing here is
 * derived by the screen except the sign colour and the leverage label.
 */
export function PerformanceKpis({ run }: PerformanceKpisProps) {
  const metrics = run.run.result.metrics;
  const start = run.run.result.initial_equity_usd;

  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line bg-line sm:grid-cols-3 2xl:grid-cols-4">
      <Tile label="Net PnL" value={run.run.result.net_pnl_usd === undefined ? "not recorded" : formatSignedUsd(run.run.result.net_pnl_usd)} detail={run.run.result.net_pnl_usd === undefined ? "legacy result; see trade PnL" : "persisted, after costs"} />
      <Tile
        label="Total return"
        value={formatPercent(metrics.total_return)}
        detail="after every cost"
        tone={metrics.total_return > 0 ? "pos" : metrics.total_return < 0 ? "neg" : "ink"}
      />
      <Tile
        label="Ending equity"
        value={formatUsd(metrics.final_equity_usd)}
        detail={`from ${formatUsd(start)}`}
      />
      <Tile
        label="Max drawdown"
        value={formatPercent(-metrics.max_drawdown_fraction)}
        detail={`${formatNumber(metrics.max_drawdown_bars, 0)} bars, ${formatUsd(metrics.max_drawdown_usd)}`}
        tone="neg"
      />
      <Tile
        label="Profit factor"
        value={formatRatio(metrics.profit_factor)}
        detail={metrics.profit_factor_note ?? "wins over losses"}
        tone={metrics.profit_factor === null ? "warn" : "ink"}
      />
      <Tile
        label="Expected payoff"
        value={
          metrics.expected_payoff_usd === null
            ? "n/a"
            : formatSignedUsd(metrics.expected_payoff_usd)
        }
        detail="per closed trade"
        tone={
          metrics.expected_payoff_usd === null
            ? "warn"
            : metrics.expected_payoff_usd >= 0
              ? "pos"
              : "neg"
        }
      />
      <Tile
        label="Closed trades"
        value={String(metrics.trade_count)}
        detail="recorded by the engine"
      />
      <Tile
        label="Win rate"
        value={metrics.win_rate === null ? "n/a" : formatPercent(metrics.win_rate)}
        detail={metrics.trade_count === 0 ? "no closed trades" : "of closed trades"}
      />
    </div>
  );
}
