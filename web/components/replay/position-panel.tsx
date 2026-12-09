"use client";

import type { ReplayPosition } from "@/lib/contract/replay";
import { formatDuration, formatNumber, formatPrice, formatSignedUsd, formatUsd, formatTimestamp, humanise } from "@/lib/format";
import { replayText } from "@/lib/replay/text";

interface PositionPanelProps {
  positions: readonly ReplayPosition[];
  leverage: number;
  timestamp?: number;
  selectedPositionId?: string | null;
  onSelectPosition?: (id: string) => void;
}

export function PositionPanel({ positions, leverage, timestamp, selectedPositionId, onSelectPosition }: PositionPanelProps): React.JSX.Element {
  return (
    <section aria-labelledby="replay-positions-heading" className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="replay-positions-heading" className="text-sm font-medium text-ink">Open positions <span className="tnum text-muted">({positions.length})</span></h2>
        <span className="text-xs text-muted">Account limit {leverage}×</span>
      </div>
      {positions.length === 0 ? <p className="py-4 text-sm leading-6 text-muted">No position is open at this historical close. Step through a signal to inspect its recorded fill.</p> : (
        <div className="mt-3 divide-y divide-line">
          {positions.map((position) => {
            const selected = selectedPositionId === position.position_id;
            const stopDistance = position.stop_price === null ? null : Math.max(0,
              position.side === "long" ? position.mark_price - position.stop_price : position.stop_price - position.mark_price);
            const heading = <><span className={position.side === "long" ? "shrink-0 text-pos" : "shrink-0 text-neg"}>{position.side === "long" ? "Long" : "Short"}</span><span className="min-w-0 break-all">{replayText(position.pool_id)}</span></>;
            return (
              <article key={position.position_id} className="min-w-0 py-4 first:pt-0" data-selected={selected}>
                {onSelectPosition === undefined ? <h3 className="flex items-start gap-2 text-sm font-medium text-ink">{heading}</h3> : (
                  <h3><button type="button" onClick={() => onSelectPosition(position.position_id)} aria-pressed={selected} className={`flex min-h-11 w-full items-center gap-2 text-left text-sm font-medium hover:text-accent focus-visible:ring-2 focus-visible:ring-accent ${selected ? "text-accent" : "text-ink"}`}>{heading}<span className="sr-only">Inspect position</span></button></h3>
                )}
                <p className="mt-1 text-xs leading-5 text-muted">Entered {formatTimestamp(position.entry_ts)}</p>
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-xs">
                  <PositionValue label="Entry fill" value={formatPrice(position.entry_price)} />
                  <PositionValue label="Current mark" value={formatPrice(position.mark_price)} />
                  <PositionValue label="Size (base units)" value={formatNumber(position.quantity, 8)} />
                  <PositionValue label="Time held" value={formatDuration(Math.max(0, (timestamp ?? position.mark_ts) - position.entry_ts))} />
                  <PositionValue label="Entry notional" value={formatUsd(position.quantity * position.entry_price)} />
                  <PositionValue label="Marked notional" value={formatUsd(position.quantity * position.mark_price)} />
                  <PositionValue label="Initial stop loss" value={position.stop_loss_price === null ? "Not configured" : formatPrice(position.stop_loss_price)} />
                  <PositionValue label="Effective stop" value={position.stop_price === null ? "Not configured" : formatPrice(position.stop_price)} />
                  <PositionValue label="Trailing stop" value={position.trailing_stop === null ? "Not active" : formatPrice(position.trailing_stop)} />
                  <PositionValue label="Take profit" value={position.target_price === null ? "Not configured" : formatPrice(position.target_price)} />
                  <PositionValue label="Unrealised PnL" value={formatSignedUsd(position.unrealised_pnl_usd)} tone={position.unrealised_pnl_usd} />
                  <PositionValue label="Borrow paid" value={formatUsd(position.financing_usd)} />
                  <PositionValue label="Mark-to-stop exposure" value={stopDistance === null ? "Unavailable" : formatUsd(stopDistance * position.quantity)} />
                  <PositionValue label="Entry fees paid" value={formatUsd(position.entry_fees_usd)} />
                  <PositionValue label="Quote borrowed" value={formatUsd(position.borrowed_usd)} />
                  <PositionValue label="Base borrowed (units)" value={formatNumber(position.borrowed_quantity, 8)} />
                </dl>
                {position.pending_exit !== null && <p className="mt-3 text-xs leading-5 text-warn">Exit staged: {humanise(replayText(position.pending_exit))}. No fill is recorded yet.</p>}
                <p className="mt-3 text-xs leading-5 text-muted">Mark from {formatTimestamp(position.mark_ts)}. Unrealised PnL is before exit costs. Mark-to-stop exposure excludes gaps and fill costs.</p>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

function PositionValue({ label, value, tone }: { label: string; value: string; tone?: number }): React.JSX.Element {
  return <div className="min-w-0"><dt className="leading-5 text-muted">{label}</dt><dd className={`tnum mt-0.5 break-words ${tone === undefined || tone === 0 ? "text-ink" : tone > 0 ? "text-pos" : "text-neg"}`}>{value}</dd></div>;
}
