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
      >
        {value}
      </p>
      <p className="mt-0.5 truncate text-[10px] leading-4 text-faint" title={detail}>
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
  const liquidations = metrics.liquidation_count ?? null;
  const funding = metrics.net_funding_usd ?? null;
  const start = run.run.result.initial_equity_usd;

  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line bg-line sm:grid-cols-3 2xl:grid-cols-7">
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
        label="Liquidations"
        value={liquidations === null ? "n/a" : String(liquidations)}
        detail={
          liquidations === null
            ? "not in this payload"
            : liquidations === 0
              ? "none in this run"
              : "maintenance breached"
        }
        tone={liquidations === null ? "warn" : liquidations > 0 ? "liq" : "ink"}
      />
      <Tile
        label="Net funding"
        value={funding === null ? "n/a" : formatUsd(funding)}
        detail={
          funding === null
            ? "not in this payload"
            : funding > 0
              ? "modelled borrow cost"
              : funding < 0
                ? "modelled borrow credit"
                : "no accrual in this run"
        }
        tone={funding === null ? "warn" : funding > 0 ? "warn" : funding < 0 ? "pos" : "ink"}
      />
    </div>
  );
}
