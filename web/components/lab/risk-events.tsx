"use client";

import type { RiskEvent } from "@/lib/contract";
import { formatNumber, formatTimestamp, humanise } from "@/lib/format";

import { Chip } from "@/components/ui/primitives";

const SEVERITY_TONE = {
  info: "info",
  warning: "warn",
  halt: "warn",
  liquidation: "liq",
} as const;

function observed(value: RiskEvent["observed"]): string {
  if (value === null) return "not reported";
  if (typeof value === "string") return value;
  return formatNumber(value, Math.abs(value) < 10 ? 4 : 2);
}

export function RiskLog({ events }: { events: RiskEvent[] }) {
  if (events.length === 0) {
    return (
      <div className="px-4 py-8">
        <p className="text-[12px] font-medium text-ink">No risk limit was reached</p>
        <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
          A limit that fired would appear here with the value it saw, the limit it crossed and the
          account state afterwards. Nothing firing is a fact about this run, not a guarantee.
        </p>
      </div>
    );
  }

  return (
    <ul className="divide-y divide-line">
      {events.map((event) => {
        const liquidation = event.severity === "liquidation";
        return (
          <li
            key={`${event.seq}-${event.ts}`}
            className={
              liquidation
                ? "hatch-liq border-l-2 border-liq px-4 py-3.5"
                : "border-l-2 border-transparent px-4 py-3.5"
            }
          >
            <div className="flex flex-wrap items-center gap-2">
              <Chip tone={SEVERITY_TONE[event.severity]}>{humanise(event.severity)}</Chip>
              <span className="text-[12px] font-medium text-ink">{humanise(event.rule)}</span>
              <span className="tnum ml-auto text-[10px] text-faint">
                {formatTimestamp(event.ts)}
              </span>
            </div>
            <p className="mt-1.5 text-[11px] leading-4 text-muted">{event.detail}</p>
            <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[10px]">
              <div className="flex gap-1.5">
                <dt className="text-faint">Observed</dt>
                <dd className="tnum text-ink">{observed(event.observed)}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-faint">Limit</dt>
                <dd className="tnum text-ink">{observed(event.limit)}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-faint">Action</dt>
                <dd className="text-ink">{event.action}</dd>
              </div>
              {event.state_after === null ? null : (
                <div className="flex gap-1.5">
                  <dt className="text-faint">State</dt>
                  <dd className="font-mono leading-4 text-muted">{event.state_after}</dd>
                </div>
              )}
            </dl>
          </li>
        );
      })}
    </ul>
  );
}
