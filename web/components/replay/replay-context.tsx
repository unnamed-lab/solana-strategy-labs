"use client";

import { HugeiconsIcon } from "@hugeicons/react";
import { ChevronDownIcon, FileTextIcon, InboxIcon, ShieldCheckIcon } from "@hugeicons/core-free-icons";

import type { ReplayData, ReplayEvent, ReplayFrame, ReplayIndicatorValue } from "@/lib/contract/replay";
import { formatDuration, formatNumber, formatPrice, formatSignedUsd, formatTimestamp, formatUsd, humanise } from "@/lib/format";
import { replayIndicatorLabel, type ReachedTradeLifecycle } from "@/lib/replay/evidence";
import { PositionPanel } from "./position-panel";
import { DecisionPanel } from "./decision-panel";
import { TradeLifecycle } from "./trade-lifecycle";

const PANEL = "min-w-0 overflow-hidden rounded-panel border border-line bg-surface";
const SUMMARY = "flex min-h-10 cursor-pointer list-none items-center justify-between gap-2 border-b border-line px-3 py-2 text-[13px] font-semibold text-ink focus-visible:ring-2 focus-visible:ring-accent";

function record(value: unknown): Readonly<Record<string, unknown>> {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value as Readonly<Record<string, unknown>> : {};
}
function number(value: unknown): number | null { return typeof value === "number" && Number.isFinite(value) ? value : null; }

export function ReplayContext({ data, frame, indicators, event, ruleEvent, trade, selectedId, selectedPositionId, onSelect, onPosition }: {
  data: ReplayData; frame: ReplayFrame | null; indicators: readonly ReplayIndicatorValue[];
  event: ReplayEvent | null; ruleEvent: ReplayEvent | null; trade?: ReachedTradeLifecycle;
  selectedId: string | null; selectedPositionId: string | null; onSelect: (id: string) => void; onPosition: (id: string) => void;
}): React.JSX.Element {
  const positions = frame?.positions ?? [];
  const position = positions.find(item => item.position_id === selectedPositionId);
  const active = position ?? positions[0];
  const entry = trade?.entryEvent;
  const exit = trade?.exitEvent;
  const closed = record(exit?.evidence.trade);
  const quantity = position?.quantity ?? number(closed.quantity) ?? number(entry?.evidence.quantity);
  const pnl = exit?.pnl_usd ?? position?.unrealised_pnl_usd;
  const entryTs = position?.entry_ts ?? entry?.ts;
  const duration = entryTs === undefined || frame === null ? null : Math.max(0, (exit?.ts ?? frame.close_ts) - entryTs);
  const descriptor = data.descriptor;
  const risk = number(closed.planned_risk_usd);
  const fees = number(closed.fees_usd) ?? number(entry?.evidence.fees_usd);
  const slippage = number(closed.slippage_usd) ?? number(entry?.evidence.slippage_usd);
  const protection = trade?.events.find(item => item.kind === "stopUpdated" && item.evidence.source === "initial");

  return <>
    <details open className={PANEL}>
      <summary className={SUMMARY}><span className="flex items-center gap-2"><HugeiconsIcon icon={InboxIcon} size={16} className="text-accent" aria-hidden />Open positions <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs text-accent">{positions.length}</span></span><HugeiconsIcon icon={ChevronDownIcon} size={13} aria-hidden /></summary>
      {!active ? <div className="flex min-h-[84px] flex-col items-center justify-center gap-1 px-3 py-3 text-center"><HugeiconsIcon icon={InboxIcon} size={23} className="text-muted" aria-hidden /><p className="text-xs font-medium text-ink">No open position</p><p className="text-xs text-muted">The strategy is currently flat.</p></div> : <div className="px-3 py-2"><dl className="divide-y divide-line text-xs"><Value label="Side" value={humanise(active.side)} /><Value label="Entry price" value={`$${formatPrice(active.entry_price)}`} /><Value label="Current mark" value={`$${formatPrice(active.mark_price)}`} /><Value label="Unrealised PnL" value={formatSignedUsd(active.unrealised_pnl_usd)} tone={active.unrealised_pnl_usd} /></dl><details><summary className="flex min-h-11 cursor-pointer items-center text-xs text-muted">All positions and protection levels</summary><PositionPanel positions={positions} leverage={descriptor.risk_config.max_leverage} timestamp={frame?.close_ts} selectedPositionId={selectedPositionId} onSelectPosition={onPosition} /></details></div>}
    </details>
    <DecisionPanel event={event} ruleEvent={ruleEvent} indicators={[]} showIndicators={false} />
    <details open className={PANEL}>
      <summary className={SUMMARY}><span className="flex items-center gap-2"><HugeiconsIcon icon={ShieldCheckIcon} size={16} className="text-accent" aria-hidden />Current trade details</span><span className="rounded-full bg-accent-soft px-2 py-0.5 text-[10px] text-accent">{exit === undefined ? position === undefined ? "No trade" : "Open" : "Last trade"}</span></summary>
      <div className="px-3 py-2">{entry === undefined && position === undefined ? <p className="py-3 text-xs leading-5 text-muted">No trade has filled by this candle. Use Next trade to inspect a recorded entry.</p> : <dl className="divide-y divide-line text-xs"><Value label="Side" value={humanise(position?.side ?? entry?.side ?? "unavailable")} /><Value label="Entry price" value={position?.entry_price === undefined && entry?.price == null ? "Unavailable" : `$${formatPrice(position?.entry_price ?? entry?.price ?? 0)}`} /><Value label={exit === undefined ? "Current mark" : "Exit price"} value={exit?.price == null ? position === undefined ? "Not recorded" : `$${formatPrice(position.mark_price)}` : `$${formatPrice(exit.price)}`} /><Value label="Size (base units)" value={quantity === null ? "Not recorded" : formatNumber(quantity, 4)} /><Value label={exit === undefined ? "Unrealised PnL" : "Net PnL"} value={pnl == null ? "Not recorded" : formatSignedUsd(pnl)} tone={pnl ?? undefined} /><Value label="Duration" value={duration === null ? "Not recorded" : formatDuration(duration)} /><Value label="Account leverage limit" value={`${descriptor.risk_config.max_leverage}×`} /><Value label="Margin model" value={descriptor.risk_config.market_mode === "spot" ? "Spot, fully funded" : "Synthetic cross-margin"} />{exit === undefined ? null : <Value label="Exit reason" value={humanise(exit.detail)} />}</dl>}
        {trade && entry && <><dl className="tnum divide-y divide-line text-xs">
          <Value label="Entry candle" value={formatTimestamp(entry.ts)} />
          {exit && <Value label="Exit candle" value={formatTimestamp(exit.ts)} />}
          {typeof protection?.evidence.stop_loss_price === "number" && <Value label="Initial stop" value={`$${formatPrice(protection.evidence.stop_loss_price)}`} />}
          {typeof protection?.evidence.target_price === "number" && <Value label="Initial target" value={`$${formatPrice(protection.evidence.target_price)}`} />}
          {fees !== null && <Value label="Fees" value={formatUsd(fees)} />}
          {slippage !== null && <Value label="Slippage" value={formatUsd(slippage)} />}
          {exit && <Value label="Net PnL / planned risk" value={risk && risk > 0 && exit.pnl_usd !== null ? `${formatNumber(exit.pnl_usd / risk, 2)}R` : "Unavailable"} />}
        </dl><details className="mt-1"><summary className="flex min-h-11 cursor-pointer items-center text-xs text-muted">Trade lifecycle and execution evidence</summary>
          <p className="break-all text-xs text-muted">{descriptor.run_id} · {entry.pool_id} · {descriptor.base_timeframe} · {trade.positionId}</p>
          <TradeLifecycle events={trade.events} selectedId={selectedId} onSelect={onSelect} /></details></>}
      </div>
    </details>
    <details className={PANEL}><summary className={`${SUMMARY} border-b-0`}><span className="flex items-center gap-2"><HugeiconsIcon icon={ShieldCheckIcon} size={16} className="text-accent" aria-hidden />Strategy indicator values <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs text-accent">{indicators.length}</span></span><HugeiconsIcon icon={ChevronDownIcon} size={13} aria-hidden /></summary><div className="border-t border-line px-3 py-2"><p className="mb-2 text-xs leading-5 text-muted">Recorded inputs at this historical close. Visual-only overlays are not strategy evidence.</p><dl className="space-y-2">{indicators.length === 0 ? <p className="text-xs text-muted">No samples recorded at this close.</p> : indicators.map((indicator) => <div key={`${indicator.pool_id}:${indicator.key}`} className="text-xs"><dt className="break-words text-muted">{replayIndicatorLabel(indicator)}</dt><dd className="tnum mt-0.5 text-ink">{indicator.value === null ? "Undefined / warm-up" : formatPrice(indicator.value)}</dd></div>)}</dl></div></details>
    <details className={PANEL}><summary className={`${SUMMARY} border-b-0`}><span className="flex items-center gap-2"><HugeiconsIcon icon={FileTextIcon} size={16} className="text-accent" aria-hidden />Stored strategy &amp; assumptions</span><HugeiconsIcon icon={ChevronDownIcon} size={13} aria-hidden /></summary><div className="border-t border-line px-3 py-2"><dl className="divide-y divide-line text-xs"><Value label="Fee per side" value={`${descriptor.cost_model.fee_bps} bps`} /><Value label="Slippage model" value={humanise(descriptor.cost_model.slippage_model)} /><Value label="Borrow per day" value={`${descriptor.risk_config.borrow_rate_bps_per_day} bps`} /><Value label="Fees paid so far" value={frame === null ? "Unavailable" : formatUsd(frame.account.fees_usd)} /><Value label="Slippage paid so far" value={frame === null ? "Unavailable" : formatUsd(frame.account.slippage_usd)} /><Value label="Borrow interest paid" value={frame === null ? "Unavailable" : formatUsd(frame.account.financing_usd)} /><Value label="Venue funding" value="Not applicable" /><Value label="Risk state" value={humanise(frame?.account.risk_state ?? "unavailable")} /></dl><details><summary className="flex min-h-11 cursor-pointer items-center text-xs text-muted">Full stored configuration</summary><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs leading-5">{JSON.stringify({ strategy: descriptor.strategy, risk: descriptor.risk_config, costs: descriptor.cost_model }, null, 2)}</pre></details></div></details>
  </>;
}

function Value({ label, value, tone }: { label: string; value: string; tone?: number }): React.JSX.Element {
  return <div className="flex min-w-0 items-baseline justify-between gap-3 py-1"><dt className="text-muted">{label}</dt><dd className={`tnum min-w-0 break-words text-right ${tone === undefined || tone === 0 ? "text-ink" : tone > 0 ? "text-pos" : "text-neg"}`}>{value}</dd></div>;
}
