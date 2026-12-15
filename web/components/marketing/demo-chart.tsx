"use client";

import { useMemo } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { indicatorSeriesStyle } from "@/lib/charts/series-style";
import { INDICATOR_META } from "@/lib/indicators/catalogue";
import type { IndicatorGroup } from "@/lib/indicators/build";
import type { TradeLevel } from "@/lib/lab/annotations";
import { demoFrameAt, type DemoTrace } from "@/lib/marketing/demo";

const NO_PAGE = (): void => {};

export function DemoChart({ trace, cursor, tall = false }: { trace: DemoTrace; cursor: number; tall?: boolean }): React.JSX.Element {
  const reached = useMemo(() => trace.frames.filter((frame) => frame.index <= cursor), [trace.frames, cursor]);
  const candles = useMemo(() => reached.map((frame) => frame.candle), [reached]);
  const trades = useMemo(() => trace.trades.filter((trade) => trade.exit_index <= cursor), [trace.trades, cursor]);
  const frame = demoFrameAt(trace, cursor);
  const groups = useMemo((): IndicatorGroup[] => [20, 40].map((period) => {
    const points = reached.flatMap((entry) => {
      const indicator = entry.indicators.find((value) => value.name === "sma" && value.parameters.period === period);
      return indicator?.value == null ? [] : [{ time: entry.ts, value: indicator.value }];
    });
    const style = indicatorSeriesStyle({ name: "sma", parameters: { period }, component: "value" }, "dark");
    return {
      id: `marketing-sma-${period}`, label: `SMA ${period}`, pane: "price", format: "price", source: "strategy", meta: INDICATOR_META.sma,
      unavailable: points.length === 0 ? "Indicator warm-up" : null,
      lines: [{ id: `marketing-sma-${period}`, label: `SMA ${period}`, color: style.color,
        style: "line", dashed: period === 40, width: 2, points,
        history: points.map((point) => ({ ts: point.time, endTs: point.time + 900, value: point.value })), last: points.at(-1)?.value ?? null }],
    };
  }), [reached]);
  const position = frame?.position;
  const lastTrade = trades.at(-1);
  const levels: TradeLevel[] = position != null ? [
    { key: "entry", label: `${position.side} entry`, price: position.entry_price },
    ...(position.stop_price === null ? [] : [{ key: "stop" as const, label: position.trailing_stop !== null && position.trailing_stop > position.entry_price ? "Trailing stop" : "Stop loss", price: position.stop_price }]),
    ...(position.target_price === null ? [] : [{ key: "target" as const, label: "Take profit", price: position.target_price }]),
  ] : lastTrade === undefined ? [] : [
    { key: "entry", label: `${lastTrade.side} entry`, price: lastTrade.entry_price },
    ...(lastTrade.stop_price === null ? [] : [{ key: "stop" as const, label: lastTrade.exit_reason === "trailingStop" ? "Trailing stop" : "Stop loss", price: lastTrade.stop_price }]),
    ...(lastTrade.exit_reason === "takeProfit" ? [{ key: "target" as const, label: "Take profit", price: lastTrade.exit_price }] : []),
  ];
  return <div className="m-chart-shell" data-chart-reveal>
    <PriceChart candles={candles} bucketSeconds={900} frameKey={`marketing-recorded-${trace.mode}`}
      followReachedTail trades={trades} liquidations={[]} levels={levels}
      showEvents markerShapesOnly precision={4} label={trace.mode === "spot" ? "Synthetic spot pool" : "Synthetic margin pool"} timeframeLabel="15m"
      density="compact" groups={groups} loadingOlder={false} hasMore={false}
      olderError={null} onLoadOlder={NO_PAGE} initialBars={80} compact hideManualTools
      heightClass={tall ? "m-price-chart-tall" : "m-price-chart"} />
  </div>;
}
