"use client";

import { formatCompact, formatPercent, formatPrice, formatShortTimestamp } from "@/lib/format";
import { formatSignedChange, type CandleReadout } from "@/lib/lab/ohlcv";

export interface ChartTooltipValue {
  id: string;
  label: string;
  value: string;
  colour?: string;
  dashed?: boolean;
  width?: number;
}

export function CandleTooltip({ readout, left, top, indicators = [], testId = "candle-tooltip" }: {
  readout: CandleReadout;
  left: number;
  top: number;
  indicators?: readonly ChartTooltipValue[];
  testId?: string;
}): React.JSX.Element {
  return <div aria-hidden data-testid={testId}
    className="pointer-events-none absolute z-20 w-[220px] max-w-[calc(100%-16px)] overflow-hidden rounded-input border border-line-strong bg-surface-2 p-3 text-[11px] leading-4"
    style={{ left, top }}>
    <p className="tnum mb-2 text-ink">{formatShortTimestamp(readout.ts)} UTC</p>
    <dl className="tnum space-y-1">
      {([
        ["Open", formatPrice(readout.open)], ["High", formatPrice(readout.high)],
        ["Low", formatPrice(readout.low)], ["Close", formatPrice(readout.close)],
        ["Volume", readout.volume === null ? "Unavailable" : formatCompact(readout.volume)],
      ] as const).map(([label, value]) => <div key={label} className="flex justify-between gap-3">
        <dt className="text-muted">{label}</dt><dd className="text-ink">{value}</dd>
      </div>)}
      <div className="flex justify-between gap-3"><dt className="text-muted">Change</dt>
        <dd className={readout.up ? "text-pos" : "text-neg"}>{formatSignedChange(readout.change, readout.close)}{readout.changeFraction === null ? "" : ` (${formatPercent(readout.changeFraction)})`}</dd>
      </div>
    </dl>
    {indicators.length === 0 ? null : <dl className="tnum mt-2 space-y-1 border-t border-line pt-2">
      {indicators.slice(0, 4).map((item) => <div key={item.id} className="flex justify-between gap-3">
        <dt className="min-w-0 truncate text-muted">{item.label}</dt><dd className="shrink-0 text-ink" style={{ color: item.colour }}>{item.value}</dd>
      </div>)}
      {indicators.length > 4 ? <div className="text-muted">All values are in the indicator legend.</div> : null}
    </dl>}
  </div>;
}
