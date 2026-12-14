import type { ReactElement } from "react";
import type { Strategy } from "@/lib/contract";
import { describeCondition, distanceLabel } from "@/lib/lab/setup";

export function RuleReview({ strategy }: { strategy: Strategy }): ReactElement {
  const { baseTimeframe, entry, shortEntry, exit, stops, sizing } = strategy;
  return <dl className="workflow-facts">
    <div><dt>Enter long</dt><dd>{describeCondition(entry, baseTimeframe)}</dd></div>
    {shortEntry ? <div><dt>Enter short</dt><dd>{describeCondition(shortEntry, baseTimeframe)}</dd></div> : null}
    <div><dt>Exit signal</dt><dd>{describeCondition(exit, baseTimeframe)}</dd></div>
    <div><dt>Position sizing</dt><dd>{sizing.type === "fixedUsd" ? `$${sizing.usd} fixed` : `${sizing.pct}% ${sizing.type === "riskPct" ? "risk per trade" : "of equity"}`}</dd></div>
    <div><dt>Stop loss</dt><dd>{distanceLabel(stops.stopLoss)}</dd></div>
    <div><dt>Take profit</dt><dd>{distanceLabel(stops.takeProfit)}</dd></div>
    <div><dt>Trailing stop</dt><dd>{distanceLabel(stops.trailing)}</dd></div>
    <div><dt>Maximum hold</dt><dd>{stops.maxHoldBars ? `${stops.maxHoldBars} candles` : "No limit"}</dd></div>
  </dl>;
}
