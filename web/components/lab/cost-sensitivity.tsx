"use client";

import type { CostSensitivityRow } from "@/lib/contract";
import { formatPercent, formatUsd, shortHash } from "@/lib/format";

import { Chip } from "@/components/ui/primitives";

export function CostSensitivity({
  runs,
  multipliers,
}: {
  runs: CostSensitivityRow[];
  multipliers: number[];
}) {
  const base = runs.find((run) => run.multiplier === 1) ?? runs[0] ?? null;
  const stressed = runs.find((run) => run.multiplier > 1) ?? null;
  const flips =
    base !== null && stressed !== null && base.total_return > 0 && stressed.total_return <= 0;

  if (runs.length === 0) {
    return (
      <div className="px-4 py-8">
        <p className="text-[12px] font-medium text-ink">No cost replay in this payload</p>
        <p className="mt-1 max-w-[62ch] text-[11px] leading-4 text-muted">
          The engine did not replay this run at a higher cost multiple, so there is nothing to
          compare.
        </p>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 pt-3">
        <p className="max-w-[62ch] text-[11px] leading-4 text-muted">
          The same rules replayed at higher fees and slippage. A result that only works at the cheaper
          charge is a result about costs, not about the setup.
        </p>
        <Chip tone={flips ? "warn" : "neutral"}>
          {multipliers.map((value) => `${value}\u00d7`).join(" / ")}
        </Chip>
      </div>

      <div className="mt-2 overflow-auto scroll-slim">
        <table className="w-full min-w-[560px] border-collapse text-left">
          <caption className="sr-only">Return, drawdown and charges at each cost multiple.</caption>
          <thead>
            <tr className="border-b border-line text-[10px] text-faint">
              <th scope="col" className="px-3 py-2 font-medium">
                Costs
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Return
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Max DD
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Fees
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Slippage
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Hash
              </th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.multiplier} className="border-b border-line/50 last:border-0">
                <td className="px-3 py-2 text-[11px] text-muted">{run.multiplier}&times;</td>
                <td
                  className={[
                    "tnum px-3 py-2 text-right text-[11px] font-medium",
                    run.total_return > 0 ? "text-pos" : run.total_return < 0 ? "text-neg" : "text-ink",
                  ].join(" ")}
                >
                  {formatPercent(run.total_return)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-neg">
                  {formatPercent(-run.max_drawdown_fraction)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-muted">
                  {formatUsd(run.fees_usd)}
                </td>
                <td className="tnum px-3 py-2 text-right text-[11px] text-muted">
                  {formatUsd(run.slippage_usd)}
                </td>
                <td className="tnum px-3 py-2 text-right font-mono text-[10px] text-faint">
                  {shortHash(run.result_hash, 8)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="border-t border-line px-4 py-2.5 text-[11px] leading-4 text-muted">
        {flips
          ? "Higher costs turn the result negative. The edge was paying for itself only at the cheaper charge."
          : "The result survives the higher cost. That is not proof of an edge, only that the charges are not the whole story."}
      </p>
    </div>
  );
}
