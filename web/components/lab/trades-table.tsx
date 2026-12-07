"use client";

import type { Trade } from "@/lib/contract";
import {
  formatDuration,
  formatLeverage,
  formatNumber,
  formatPercent,
  formatPrice,
  formatShortTimestamp,
  formatSignedUsd,
  humanise,
} from "@/lib/format";

interface TradesTableProps {
  trades: Trade[];
  pools: ReadonlyArray<{
    pool_id: string;
    base_symbol: string | null;
    quote_symbol: string | null;
  }>;
}

function nameOf(poolId: string, pools: TradesTableProps["pools"]): string {
  const pool = pools.find((candidate) => candidate.pool_id === poolId);
  if (pool === undefined || pool.base_symbol === null || pool.quote_symbol === null) {
    return `${poolId.slice(0, 8)}\u2026`;
  }
  return `${pool.base_symbol}/${pool.quote_symbol}`;
}

function returnFraction(trade: Trade): number | null {
  const base = trade.margin_usd ?? trade.entry_notional_usd;
  if (base <= 0) return null;
  return trade.pnl_usd / base;
}

export function TradesTable({ trades, pools }: TradesTableProps) {
  const ordered = trades.slice().sort((a, b) => b.exit_ts - a.exit_ts);

  if (ordered.length === 0) {
    return (
      <div className="px-4 py-10 text-center">
        <p className="text-[12px] font-medium text-ink">No closed trades in this run</p>
        <p className="mx-auto mt-1 max-w-[46ch] text-[11px] leading-4 text-muted">
          The rules never fired on these bars, or every entry was refused by a risk limit. The risk
          log tab says which.
        </p>
      </div>
    );
  }

  return (
    <div className="max-h-[440px] overflow-auto scroll-slim">
      <table className="w-full min-w-[840px] border-collapse text-left">
        <caption className="sr-only">
          Closed trades, most recent exit first. PnL is net of fees, slippage, borrow and funding.
        </caption>
        <thead className="sticky top-0 z-10 bg-surface">
          <tr className="border-b border-line text-[10px] text-faint">
            <th scope="col" className="px-3 py-2 font-medium">
              #
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              Side
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              Entry
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              Exit
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Notional
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Lev
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              PnL
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Return
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              Held
            </th>
          </tr>
        </thead>
        <tbody>
          {ordered.map((trade, position) => {
            const long = trade.side === "long";
            const liquidated = trade.exit_reason === "liquidation";
            const fraction = returnFraction(trade);
            const pool = nameOf(trade.pool_id, pools);

            return (
              <tr key={`${trade.pool_id}-${trade.entry_ts}-${trade.exit_ts}`} className="border-b border-line/50 last:border-0">
                <td className="tnum px-3 py-2 align-top text-[11px] text-faint">
                  {ordered.length - position}
                </td>
                <td className="px-3 py-2 align-top">
                  <span
                    className={[
                      "inline-flex rounded-full px-1.5 py-0.5 text-[10px] font-medium",
                      long ? "bg-pos/10 text-pos" : "bg-neg/10 text-neg",
                    ].join(" ")}
                  >
                    {long ? "Long" : "Short"}
                  </span>
                  <span className="mt-0.5 block truncate text-[10px] text-faint">{pool}</span>
                </td>
                <td className="px-3 py-2 align-top">
                  <span className="tnum block text-[11px] text-ink">{formatPrice(trade.entry_price)}</span>
                  <span className="tnum block text-[10px] text-faint">
                    {formatShortTimestamp(trade.entry_ts)}
                  </span>
                </td>
                <td className="px-3 py-2 align-top">
                  <span className="tnum block text-[11px] text-ink">{formatPrice(trade.exit_price)}</span>
                  <span className="tnum block text-[10px] text-faint">
                    {formatShortTimestamp(trade.exit_ts)}
                  </span>
                  <span
                    className={[
                      "mt-0.5 inline-flex rounded-full px-1.5 py-px text-[9px] font-medium",
                      liquidated
                        ? "bg-liq-soft text-liq"
                        : trade.pnl_usd >= 0
                          ? "bg-pos/10 text-pos"
                          : "bg-neg/10 text-neg",
                    ].join(" ")}
                  >
                    {humanise(trade.exit_reason)}
                  </span>
                </td>
                <td className="tnum px-3 py-2 text-right align-top text-[11px] text-muted">
                  {formatNumber(trade.entry_notional_usd, 0)}
                </td>
                <td className="tnum px-3 py-2 text-right align-top text-[11px] text-muted">
                  {trade.leverage == null ? "\u2014" : formatLeverage(trade.leverage)}
                </td>
                <td
                  className={[
                    "tnum px-3 py-2 text-right align-top text-[11px] font-medium",
                    trade.pnl_usd > 0 ? "text-pos" : trade.pnl_usd < 0 ? "text-neg" : "text-ink",
                  ].join(" ")}
                >
                  {formatSignedUsd(trade.pnl_usd)}
                </td>
                <td
                  className={[
                    "tnum px-3 py-2 text-right align-top text-[11px]",
                    fraction === null ? "text-faint" : fraction > 0 ? "text-pos" : fraction < 0 ? "text-neg" : "text-ink",
                  ].join(" ")}
                >
                  {fraction === null ? "n/a" : formatPercent(fraction)}
                </td>
                <td className="tnum px-3 py-2 text-right align-top text-[11px] text-muted">
                  {formatDuration(trade.exit_ts - trade.entry_ts)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-line px-3 py-2 text-[10px] leading-4 text-faint">
        Return is PnL over margin where the payload reports it, otherwise over entry notional. PnL is
        net of fees, slippage, borrow and funding.
      </p>
    </div>
  );
}
