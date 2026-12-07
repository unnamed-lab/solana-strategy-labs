"use client";

import type { Trade } from "@/lib/contract";
import { formatSignedUsd, formatUsd } from "@/lib/format";

interface Bin {
  from: number;
  to: number;
  count: number;
  wins: number;
}

function buildBins(values: number[]): Bin[] {
  if (values.length === 0) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min;
  const count = 7;
  if (span === 0) {
    return [{ from: min, to: max, count: values.length, wins: values.filter((v) => v > 0).length }];
  }
  const width = span / count;
  const bins: Bin[] = Array.from({ length: count }, (_, index) => ({
    from: min + index * width,
    to: min + (index + 1) * width,
    count: 0,
    wins: 0,
  }));
  for (const value of values) {
    const index = Math.min(count - 1, Math.floor((value - min) / width));
    const bin = bins[index];
    if (bin === undefined) continue;
    bin.count += 1;
    if (value > 0) bin.wins += 1;
  }
  return bins;
}

export function OutcomesHistogram({ trades }: { trades: Trade[] }) {
  const values = trades.map((trade) => trade.pnl_usd);
  const bins = buildBins(values);
  const peak = Math.max(1, ...bins.map((bin) => bin.count));
  const wins = values.filter((value) => value > 0);
  const losses = values.filter((value) => value < 0);
  const largestWin = wins.length === 0 ? 0 : Math.max(...wins);
  const largestLoss = losses.length === 0 ? 0 : Math.min(...losses);

  if (trades.length === 0) return null;

  return (
    <div className="flex flex-col gap-4 border-b border-line px-4 py-3 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <div className="flex h-20 items-end gap-1.5" aria-hidden>
          {bins.map((bin, index) => {
            const height = Math.max(2, Math.round((bin.count / peak) * 100));
            const positive = bin.to > 0;
            return (
              <div key={index} className="flex h-full flex-1 flex-col justify-end">
                <div
                  className={
                    positive
                      ? "rounded-t-sm bg-pos/55"
                      : bin.from < 0
                        ? "rounded-t-sm bg-neg/50"
                        : "rounded-t-sm bg-faint/40"
                  }
                  style={{ height: `${height}%` }}
                  title={`${bin.count} trades`}
                />
              </div>
            );
          })}
        </div>
        <div className="tnum mt-1.5 flex justify-between text-[10px] text-faint">
          <span>{formatUsd(bins[0]?.from ?? 0)}</span>
          <span>net PnL per trade</span>
          <span>{formatUsd(bins[bins.length - 1]?.to ?? 0)}</span>
        </div>
      </div>

      <dl className="grid shrink-0 grid-cols-3 gap-4 sm:w-[280px]">
        <div>
          <dt className="text-[10px] text-faint">Best</dt>
          <dd className="tnum mt-0.5 text-[12px] text-pos">{formatSignedUsd(largestWin)}</dd>
        </div>
        <div>
          <dt className="text-[10px] text-faint">Worst</dt>
          <dd className="tnum mt-0.5 text-[12px] text-neg">{formatSignedUsd(largestLoss)}</dd>
        </div>
        <div>
          <dt className="text-[10px] text-faint">Win rate</dt>
          <dd className="tnum mt-0.5 text-[12px] text-ink">
            {values.length === 0 ? "n/a" : `${Math.round((wins.length / values.length) * 100)}%`}
          </dd>
        </div>
      </dl>
    </div>
  );
}
