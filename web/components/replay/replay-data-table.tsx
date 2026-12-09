"use client";

import { useMemo, useState } from "react";

import type { ReplayFrame } from "@/lib/contract/replay";
import { formatPrice, formatTimestamp, formatUsd } from "@/lib/format";

export function ReplayDataTable({ frames, cursor, poolId }: { frames: readonly ReplayFrame[]; cursor: number; poolId: string }): React.JSX.Element {
  const [page, setPage] = useState(0);
  const allRows = useMemo(() => {
    const rows: { frame: ReplayFrame; candle: ReplayFrame["active_candles"][number]["candle"] }[] = [];
    for (let index = 0; index < frames.length; index += 1) {
      const frame = frames[index];
      const active = frame?.active_candles.find((item) => item.pool_id === poolId);
      if (frame !== undefined && active !== undefined) rows.push({ frame, candle: active.candle });
    }
    return rows;
  }, [frames, poolId]);
  let low = 0;
  let high = allRows.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if ((allRows[middle]?.frame.frame_index ?? Infinity) <= cursor) low = middle + 1;
    else high = middle;
  }
  const reachedCount = low;
  const lastPage = Math.max(0, Math.ceil(reachedCount / 20) - 1);
  const selectedPage = Math.min(page, lastPage);
  const rows = allRows.slice(selectedPage * 20, Math.min(reachedCount, selectedPage * 20 + 20));

  return (
    <details className="rounded-card border border-line bg-surface p-4">
      <summary className="min-h-11 cursor-pointer text-sm font-medium text-ink">Chart data and account history</summary>
      <p className="mb-3 text-xs leading-5 text-muted">A text alternative to the charts. Only completed candles reached by the replay cursor are included. Account equity is shared across all run pools.</p>
      <div role="region" aria-label="Reached candle and equity data" tabIndex={0} className="overflow-x-auto rounded-panel border border-line focus-visible:outline-2 focus-visible:outline-accent">
        <table className="w-full min-w-[680px] text-left text-xs">
          <caption className="sr-only">Reached OHLCV candles for {poolId}, prices and volume in USD, with account equity at each close</caption>
          <thead className="bg-surface-2 text-muted"><tr>{["Candle open (UTC)", "Open", "High", "Low", "Close", "Volume (USD)", "Account equity (USD)"].map((label) => <th key={label} scope="col" className="px-3 py-3 font-medium">{label}</th>)}</tr></thead>
          <tbody className="divide-y divide-line text-ink">{rows.map(({ frame, candle }) => <tr key={frame.frame_index}><th scope="row" className="tnum whitespace-nowrap px-3 py-3 font-normal">{formatTimestamp(candle.ts)}</th>{[candle.o, candle.h, candle.l, candle.c].map((value, index) => <td key={index} className="tnum px-3 py-3">{formatPrice(value)}</td>)}<td className="tnum px-3 py-3">{formatUsd(candle.v)}</td><td className="tnum px-3 py-3">{formatUsd(frame.account.equity_usd)}</td></tr>)}</tbody>
        </table>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted"><span>Page {selectedPage + 1} of {lastPage + 1} · {reachedCount} reached candles</span><div className="flex gap-2"><button type="button" disabled={selectedPage === 0} onClick={() => setPage(selectedPage - 1)} className="min-h-11 rounded-input px-3 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-40">Previous data page</button><button type="button" disabled={selectedPage === lastPage} onClick={() => setPage(selectedPage + 1)} className="min-h-11 rounded-input px-3 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-40">Next data page</button></div></div>
    </details>
  );
}
