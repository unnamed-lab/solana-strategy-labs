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

export function Assumptions({ data, universe }: { data: LabRunResponse; universe: UniverseDocument }) {
  const { manifest, result } = data.run;
  const risk = manifest.risk_config;
  const costs = manifest.cost_model;
  const metrics = result.metrics;
  const activity = universe.activity;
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
        <DataRow label="Borrow" value={`${formatNumber(risk.borrow_rate_bps_per_day, 1)} bps per day`} />
        <DataRow
          label="Maintenance"
          value={`${formatPercentPoints(risk.maintenance_margin_pct, 1)} of gross`}
        />
        <DataRow label="Liquidation fee" value={`${formatNumber(risk.liquidation_fee_bps, 0)} bps`} />
        <DataRow
          label="Dead-pool haircut"
          value={`${formatPercentPoints(costs.dead_pool_haircut * 100, 0)}`}
        />
        <DataRow
          label="Funding, modelled"
          value={
            fundingRate === null
              ? "no accrual in this run"
              : `${formatRate(fundingRate)} per ${formatNumber(fundingInterval ?? 8, 0)}h`
          }
        />
      </dl>

      <dl className="border-t border-line pt-2 sm:border-0 sm:pt-0">
        <p className="pb-1 text-[10px] font-medium uppercase tracking-[0.08em] text-faint">
          Provenance
        </p>
        <DataRow label="Pools in this run" value={`${poolCount} of ${universe.pools.length} seeded`} />
        <DataRow
          label="Universe"
          value={
            activity === undefined
              ? `${universe.pools.length} pools`
              : `${activity.alive} alive, ${activity.dead} dead`
          }
        />
        <DataRow
          label="Dead while open"
          value={activity === undefined ? "not reported" : String(activity.dead_while_open)}
          tone={activity !== undefined && activity.dead_while_open > 0 ? "warn" : undefined}
        />
        <DataRow label="Engine version" value={result.engine_version} />
        <DataRow label="Base timeframe" value={result.base_timeframe} />
        <DataRow label="Result hash" value={shortHash(result.result_hash)} />
        <DataRow label="Manifest hash" value={shortHash(manifest.strategy_hash)} />
      </dl>

      <p className="col-span-full border-t border-line pt-2 text-[10px] leading-4 text-faint">
        Every field here is hashed into the run manifest, so a re-run cannot silently change the
        account or cost model. The seeded universe holds {universe.pools.length} pools and keeps the
        dead ones in on purpose. This stored run executed on{" "}
        {poolCount === 1 ? "one pool" : `${poolCount} pools`}; a portfolio run over the whole universe
        is listed in <span className="font-mono">BACKEND-REQUESTS.md</span>.
      </p>
    </div>
  );
}
