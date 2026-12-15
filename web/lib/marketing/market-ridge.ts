import type { MarketCandle } from "@/lib/markets/contracts";

/** Shape-only line used beside the real chart. Missing hourly bars break the path. */
export function buildMarketRidgePath(
  candles: readonly Pick<MarketCandle, "ts" | "c">[],
  intervalSeconds: number,
): string {
  const first = candles[0];
  const last = candles.at(-1);
  if (candles.length < 2 || first === undefined || last === undefined || last.ts <= first.ts) return "";

  const minimum = Math.min(...candles.map((candle) => candle.c));
  const maximum = Math.max(...candles.map((candle) => candle.c));
  const span = maximum - minimum || 1;
  let previous: Pick<MarketCandle, "ts" | "c"> | undefined;

  return candles.map((candle) => {
    const x = ((candle.ts - first.ts) / (last.ts - first.ts)) * 1_000;
    const y = 120 - ((candle.c - minimum) / span) * 112 - 4;
    const command = previous === undefined || candle.ts - previous.ts > intervalSeconds * 1.5 ? "M" : "L";
    previous = candle;
    return `${command}${x.toFixed(2)} ${y.toFixed(2)}`;
  }).join(" ");
}
