export interface PriceCandle {
  ts: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number | null;
}

export function tooltipPosition(point: { x: number; y: number }, bounds: { width: number; height: number }, height = 280): { left: number; top: number } {
  const width = Math.min(220, Math.max(0, bounds.width - 16));
  return {
    left: Math.max(8, Math.min(point.x + 14, bounds.width - width - 8)),
    top: Math.max(8, Math.min(point.y + 14, bounds.height - height - 8)),
  };
}

export function oscillatorGuides(name: string): readonly number[] {
  if (name === "rsi") return [30, 70];
  if (name === "stoch") return [20, 80];
  if (name === "macd" || name === "returns" || name === "ema_slope") return [0];
  return [];
}
