import type { PriceCandle } from "@/lib/charts/presentation";
import { formatFixed } from "@/lib/format";

/**
 * One candle, read for display.
 *
 * The chart already knows which candle the pointer or the keyboard is on. This
 * module turns that candle into the numbers the readout shows, so the legend,
 * the tooltip and the screen-reader announcement cannot disagree with each
 * other or with the bar the crosshair is on.
 */

export type OhlcvDensity = "compact" | "expanded";

export interface CandleReadout {
  ts: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
  /** Close minus open. */
  change: number;
  /** Change as a fraction of the open, or null when the open is zero. */
  changeFraction: number | null;
  up: boolean;
}

export function readCandle(candle: PriceCandle | null | undefined): CandleReadout | null {
  if (candle === null || candle === undefined) return null;
  if (!Number.isFinite(candle.o) || !Number.isFinite(candle.c)) return null;

  const change = candle.c - candle.o;
  return {
    ts: candle.ts,
    open: candle.o,
    high: candle.h,
    low: candle.l,
    close: candle.c,
    volume: candle.v,
    change,
    changeFraction: candle.o === 0 ? null : change / candle.o,
    up: change >= 0,
  };
}

/**
 * Signed price change at the price's own precision.
 *
 * The change is not a price, so its own magnitude must not choose the digits:
 * a 0.014 move on a 1.4363 asset is a four-decimal figure, not a six-decimal
 * one. `reference` is the price the change belongs to.
 */
export function formatSignedChange(value: number, reference: number): string {
  const digits = Math.abs(reference) >= 100 ? 2 : Math.abs(reference) >= 1 ? 4 : 6;
  const sign = value > 0 ? "+" : value < 0 ? "\u2212" : "";
  return `${sign}${formatFixed(Math.abs(value), digits)}`;
}
