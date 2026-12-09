"use client";

import type { ReplayEvent } from "@/lib/contract/replay";
import { formatPrice, formatSignedUsd, formatTimestamp, humanise } from "@/lib/format";
import { replayText } from "@/lib/replay/text";
import { recordedEventTime } from "@/lib/replay/evidence";

interface TradeLifecycleProps {
  /** Already-reached events linked by position ID and recorded signal sequence. */
  events: readonly ReplayEvent[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

function stageLabel(event: ReplayEvent): string | null {
  if (event.kind === "signal") return event.evidence.status === "true" ? "Signal recorded" : null;
  if (event.kind === "pending") return "Proposal staged";
  if (event.kind === "entry") return "Entry filled";
  if (event.kind === "stopUpdated" && event.evidence.changed !== false) {
    return event.evidence.source === "initial" ? "Protection set" : "Protection changed";
  }
  if (event.kind === "exit") return "Exit filled";
  if (event.kind === "liquidation") return "Liquidation recorded";
  return null;
}

export function TradeLifecycle({ events, selectedId, onSelect }: TradeLifecycleProps): React.JSX.Element {
  const stages = events.flatMap((event) => {
    const label = stageLabel(event);
    return label === null ? [] : [{ event, label }];
  }).sort((left, right) => left.event.seq - right.event.seq);
  return (
    <section aria-labelledby="replay-lifecycle-heading" className="min-w-0">
      <h2 id="replay-lifecycle-heading" className="text-sm font-medium text-ink">Selected trade lifecycle</h2>
      <p className="mt-2 text-xs leading-5 text-muted">Recorded simulation steps reached so far. A staged proposal is not a venue acknowledgement.</p>
      {stages.length === 0 ? <p className="mt-3 text-sm leading-6 text-muted">Select an open position or a reached trade to inspect its recorded lifecycle.</p> : (
        <ol className="mt-3 max-h-96 divide-y divide-line overflow-auto" aria-label="Reached lifecycle events">
          {stages.map(({ event, label }) => (
            <li key={event.id}>
              <button type="button" onClick={() => onSelect(event.id)} aria-pressed={selectedId === event.id} className={`block min-h-11 w-full py-3 text-left hover:text-accent focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-inset ${selectedId === event.id ? "text-accent" : "text-ink"}`}>
                <span className="flex flex-wrap items-baseline justify-between gap-2 text-xs font-medium"><span>{label}</span><span className="tnum text-muted">Sequence {event.seq}</span></span>
                <span className="mt-1 block text-xs leading-5 text-muted">{recordedEventTime(event).label}: {formatTimestamp(recordedEventTime(event).timestamp)} UTC</span>
                {event.kind === "pending" && <span className="mt-1 block text-xs leading-5">Awaiting the next recorded execution opportunity.</span>}
                {event.price !== null && <span className="tnum mt-1 block text-xs">Recorded fill: {formatPrice(event.price)}</span>}
                {(event.kind === "exit" || event.kind === "liquidation") && <span className="mt-1 block break-words text-xs leading-5">{humanise(replayText(event.detail))}{event.pnl_usd === null ? "" : ` · Net PnL ${formatSignedUsd(event.pnl_usd)}`}</span>}
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
