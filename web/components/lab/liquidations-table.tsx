"use client";

import type { LiquidationEvent } from "@/lib/contract";
import { formatPrice, formatShortTimestamp, formatUsd, humanise } from "@/lib/format";

interface LiquidationsTableProps {
  liquidations: LiquidationEvent[] | null | undefined;
  liquidationCount: number | null | undefined;
}

export function LiquidationsTable({ liquidations, liquidationCount }: LiquidationsTableProps) {
  if (liquidations == null) {
    return (
      <div className="px-4 py-8">
        <p className="text-[12px] font-medium text-ink">Liquidation rows are not in this payload</p>
        <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
          The engine reports{" "}
          <span className="text-ink">
            {liquidationCount == null ? "no count" : `${liquidationCount} liquidations`}
          </span>{" "}
          in this run, but does not return the individual events yet. The count is real; the rows
          would be invented, so they are not drawn.
        </p>
      </div>
    );
  }

  if (liquidations.length === 0) {
    return (
      <div className="px-4 py-8">
        <p className="text-[12px] font-medium text-ink">No liquidations in this run</p>
        <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
          No position reached the maintenance threshold on its worst bar. That is a result of this
          run, not a claim that the setup cannot be liquidated.
        </p>
      </div>
    );
  }

  return (
    <div className="max-h-[440px] overflow-auto scroll-slim">
      <table className="w-full min-w-[640px] border-collapse text-left">
        <caption className="sr-only">
          Liquidation events, oldest first. Loss is realised at the adverse extreme of the bar.
        </caption>
        <thead className="sticky top-0 z-10 bg-surface">
          <tr className="border-b border-line text-[10px] text-faint">
            <th scope="col" className="px-3 py-2 font-medium">
              Time
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              Reason
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Price
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Loss
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Equity after
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Maintenance
            </th>
          </tr>
        </thead>
        <tbody>
          {liquidations.map((event) => (
            <tr key={`${event.ts}-${event.reason}`} className="border-b border-line/50 last:border-0">
              <td className="tnum px-3 py-2 text-[11px] text-muted">
                {formatShortTimestamp(event.ts)}
              </td>
              <td className="px-3 py-2">
                <span className="inline-flex rounded-full bg-liq-soft px-1.5 py-0.5 text-[10px] font-medium text-liq">
                  {humanise(event.reason)}
                </span>
              </td>
              <td className="tnum px-3 py-2 text-right text-[11px] text-ink">
                {formatPrice(event.price)}
              </td>
              <td className="tnum px-3 py-2 text-right text-[11px] text-neg">
                {formatUsd(event.loss_usd)}
              </td>
              <td className="tnum px-3 py-2 text-right text-[11px] text-ink">
                {formatUsd(event.equity_after_usd)}
              </td>
              <td className="tnum px-3 py-2 text-right text-[11px] text-muted">
                {formatUsd(event.maintenance_margin_usd)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-line px-3 py-2 text-[10px] leading-4 text-faint">
        A breach closes every open position at the adverse extreme of its bar, before any stop is
        considered. The maintenance test is cross-margin: one pool&apos;s gain offsets another&apos;s
        loss. The maintenance threshold is listed in the assumptions tab.
      </p>
    </div>
  );
}
