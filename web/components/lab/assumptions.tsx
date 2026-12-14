"use client";

import type { LabRunResponse } from "@/lib/api/browser";
import type { UniverseDocument } from "@/lib/contract";
import {
  formatLeverage,
  formatNumber,
  formatPercentPoints,
  formatRate,
  shortHash,
  titleCase,
} from "@/lib/format";

import { DataRow } from "@/components/ui/primitives";

export function Assumptions({ data }: { data: LabRunResponse; universe?: UniverseDocument }) {
  const { manifest, result } = data.run;
  const risk = manifest.risk_config;
  const costs = manifest.cost_model;
  const metrics = result.metrics;
  const poolCount = Object.keys(manifest.candle_hashes).length;
  const effective = metrics.max_leverage_used ?? null;

  const fundingRate = result.funding_accruals?.[0]?.rate ?? null;
  const fundingInterval = result.funding_accruals?.[0]?.interval_hours ?? null;

  return (
    <div className="grid gap-x-6 gap-y-1 px-4 py-3 sm:grid-cols-2 xl:grid-cols-3">
      <dl>
        <p className="pb-1 text-[10px] font-medium uppercase tracking-[0.08em] text-faint">Account</p>
        <DataRow label="Market model" value={titleCase(risk.market_mode)} />
        <DataRow label="Leverage cap" value={formatLeverage(risk.max_leverage)} />
        <DataRow
          label="Effective leverage"
          value={effective === null ? "not reported" : formatLeverage(effective)}
        />
        <DataRow label="Shorts" value={risk.allow_short ? "Allowed" : "Not allowed"} />
        <DataRow label="Max positions" value={formatNumber(risk.max_positions, 0)} />
        <DataRow label="Risk per trade" value={formatPercentPoints(risk.risk_per_trade_pct, 1)} />
        <DataRow label="Starting equity" value={`$${formatNumber(result.initial_equity_usd, 0)}`} />
      </dl>

      <dl className="border-t border-line pt-2 sm:border-0 sm:pt-0">
        <p className="pb-1 text-[10px] font-medium uppercase tracking-[0.08em] text-faint">Costs</p>
        <DataRow label="Fee, each side" value={`${formatNumber(costs.fee_bps, 0)} bps`} />
        <DataRow
          label="Slippage"
          value={`${formatNumber(costs.base_slippage_bps, 0)} + ${formatNumber(costs.impact_bps, 0)} bps impact`}
        />
        <DataRow
          label="Order cap"
          value={`${formatPercentPoints(costs.max_participation * 100, 0)} of the bar`}
        />
        <DataRow label="Modelled borrow" value={risk.market_mode === "margin" ? `${formatNumber(risk.borrow_rate_bps_per_day, 1)} bps per day` : "Not applicable to spot"} />
        <DataRow label="Borrow paid" value={risk.market_mode === "margin" ? `$${formatNumber(metrics.financing_usd, 2)}` : "Not applicable to spot"} />
        <DataRow
          label="Maintenance"
          value={risk.market_mode === "margin" ? `${formatPercentPoints(risk.maintenance_margin_pct, 1)} of gross` : "Not applicable to spot"}
        />
        <DataRow label="Modelled liquidation fee" value={risk.market_mode === "margin" ? `${formatNumber(risk.liquidation_fee_bps, 0)} bps` : "Not applicable to spot"} />
        <DataRow
          label={manifest.validation.terminal_policy ? "Window-end policy" : "Legacy pool-end haircut"}
          value={manifest.validation.terminal_policy ? "Last close mark, no sale" : formatPercentPoints(costs.dead_pool_haircut * 100, 0)}
        />
        <DataRow
          label="Funding, modelled"
          value={
            fundingRate === null
              ? "Not modelled; pool OHLCV has no venue funding"
              : `${formatRate(fundingRate)} per ${formatNumber(fundingInterval ?? 8, 0)}h`
          }
        />
      </dl>

      <dl className="border-t border-line pt-2 sm:border-0 sm:pt-0">
        <p className="pb-1 text-[10px] font-medium uppercase tracking-[0.08em] text-faint">
          Provenance
        </p>
        <DataRow label="Pools in this run" value={String(poolCount)} />
        <DataRow label="Frozen universe hash" value={shortHash(manifest.universe_hash)} />
        <DataRow label="Pool-ended forced exits" value={String(metrics.forced_exit_count)} />
        <DataRow label="Engine version" value={result.engine_version} />
        <DataRow label="Base timeframe" value={result.base_timeframe} />
        <DataRow label="Result hash" value={shortHash(result.result_hash)} />
        <DataRow label="Strategy hash" value={shortHash(manifest.strategy_hash)} />
      </dl>

      <p className="col-span-full border-t border-line pt-2 text-[10px] leading-4 text-faint">
        Assumptions come from this run&apos;s stored manifest, not the current research selection.
        Margin borrow and liquidation are synthetic account assumptions, not venue events.
        No current universe activity is substituted for historical run evidence.
      </p>
    </div>
  );
}
