"use client";

import type { FundingAccrual } from "@/lib/contract";
import { formatNumber, formatRate, formatShortTimestamp, formatUsd } from "@/lib/format";

interface FundingTableProps {
  accruals: FundingAccrual[] | null | undefined;
  netFundingUsd: number | null | undefined;
  financingUsd: number;
}

function Summary({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <div className="rounded-panel border border-line bg-surface-2/50 px-3.5 py-2.5">
      <p className="text-[10px] leading-4 text-faint">{label}</p>
      <p className="tnum mt-0.5 text-[15px] font-medium leading-6 text-ink">{value}</p>
      <p className="text-[10px] leading-4 text-faint">{detail}</p>
    </div>
  );
}

export function FundingTable({ accruals, netFundingUsd, financingUsd }: FundingTableProps) {
  const summary = (
    <div className="grid gap-2 px-4 pt-3 sm:grid-cols-2">
      <Summary
        label="Funding, modelled"
        value={netFundingUsd == null ? "not reported" : formatUsd(netFundingUsd)}
        detail="Fixed rate per 8h. Shown apart from borrow."
      />
      <Summary
        label="Borrow interest, engine"
        value={formatUsd(financingUsd)}
        detail="Charged on the borrowed leg of a margin position."
      />
    </div>
  );

  if (accruals == null) {
    return (
      <div>
        {summary}
        <div className="px-4 py-6">
          <p className="text-[12px] font-medium text-ink">Funding rows are not in this payload</p>
          <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
            The total above is real. The engine does not return the individual accruals yet, so no
            per-bar rows are drawn.
          </p>
        </div>
      </div>
    );
  }

  if (accruals.length === 0) {
    return (
      <div>
        {summary}
        <div className="px-4 py-6">
          <p className="text-[12px] font-medium text-ink">No funding accrued in this run</p>
          <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
            No position was held across an accrual point, or the account was spot. Funding and borrow
            are modelled separately and never summed into one figure.
          </p>
        </div>
      </div>
    );
  }

  const paid = accruals.reduce((total, accrual) => total + accrual.payment_usd, 0);

  return (
    <div>
      {summary}
      <div className="mt-3 max-h-[380px] overflow-auto scroll-slim">
        <table className="w-full min-w-[560px] border-collapse text-left">
          <caption className="sr-only">
            Funding accruals, oldest first, at the modelled fixed rate.
          </caption>
          <thead className="sticky top-0 z-10 bg-surface">
            <tr className="border-b border-line text-[10px] text-faint">
              <th scope="col" className="px-3 py-2 font-medium">
                Time
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Rate per 8h
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Interval
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Payment
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Cumulative
              </th>
            </tr>
          </thead>
          <tbody>
            {accruals.map((accrual) => (
              <tr key={accrual.ts} className="border-b border-line/50 last:border-0">
                <td className="tnum px-3 py-2 text-[11px] text-muted">
                  {formatShortTimestamp(accrual.ts)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-ink">
                  {formatRate(accrual.rate)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-muted">
                  {formatNumber(accrual.interval_hours, 0)}h
                </td>
                <td
                  className={[
                    "tnum px-3 py-2 text-right text-[11px]",
                    accrual.payment_usd > 0 ? "text-warn" : accrual.payment_usd < 0 ? "text-pos" : "text-muted",
                  ].join(" ")}
                >
                  {formatUsd(accrual.payment_usd)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-muted">
                  {formatUsd(accrual.cumulative_usd)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line px-3 py-2 text-[10px] leading-4 text-faint">
        {formatUsd(paid)} accrued over {accruals.length} intervals at a fixed rate. This is a model,
        not an observed venue rate: the engine has no perp funding curve. Funding and borrow interest
        stay separate lines on this screen and are never added together.
      </p>
    </div>
  );
}
