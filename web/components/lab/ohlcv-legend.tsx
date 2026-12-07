"use client";

import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowDown01Icon, ArrowUp01Icon } from "@hugeicons/core-free-icons";

import {
  formatCompact,
  formatPercent,
  formatPrice,
  formatShortTimestamp,
} from "@/lib/format";
import { formatSignedChange, type CandleReadout, type OhlcvDensity } from "@/lib/lab/ohlcv";

/**
 * The candle the crosshair is on, in full words.
 *
 * Open, High, Low and Close are spelled out rather than abbreviated, because
 * the reader who needs this panel most is the one who does not yet know what
 * `O` and `C` mean. The compact form keeps the five fields and the timestamp;
 * the expanded form adds the change. The toggle is a preference, not a modal,
 * so the chart never loses height to it.
 */

function Metric({
  label,
  value,
  tone = "ink",
}: {
  label: string;
  value: string;
  tone?: "ink" | "pos" | "neg";
}) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-muted";
  return (
    <span className="tnum inline-flex items-baseline gap-1 whitespace-nowrap text-faint">
      <span>{label}</span>
      <span className={colour}>{value}</span>
    </span>
  );
}

export function OhlcvLegend({
  readout,
  label,
  timeframe,
  density,
  onDensityChange,
}: {
  readout: CandleReadout | null;
  label: string;
  timeframe: string;
  density: OhlcvDensity;
  onDensityChange?: (density: OhlcvDensity) => void;
}) {
  const expanded = density === "expanded";

  return (
    <div
      data-testid="ohlcv-legend"
      className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1 px-1 pb-1 text-[10px] leading-4"
      aria-label="Selected candle"
    >
      <span className="mr-1 text-[11.5px] font-medium text-ink">{label}</span>

      {readout === null ? (
        <span className="text-faint">No bars</span>
      ) : (
        <>
          <Metric label="Open" value={formatPrice(readout.open)} />
          <Metric label="High" value={formatPrice(readout.high)} />
          <Metric label="Low" value={formatPrice(readout.low)} />
          <Metric
            label="Close"
            value={formatPrice(readout.close)}
            tone={readout.up ? "pos" : "neg"}
          />
          {expanded ? (
            <span className={`tnum whitespace-nowrap ${readout.up ? "text-pos" : "text-neg"}`}>
              {formatSignedChange(readout.change, readout.close)}
              {readout.changeFraction === null
                ? null
                : ` (${formatPercent(readout.changeFraction)})`}
            </span>
          ) : null}
          <Metric label="Volume" value={formatCompact(readout.volume)} />

          <span className="ml-auto flex items-center gap-2 whitespace-nowrap">
            <span className="tnum text-faint">
              {formatShortTimestamp(readout.ts)} UTC · {timeframe}
            </span>
            {onDensityChange === undefined ? null : (
              <button
                type="button"
                aria-pressed={expanded}
                aria-label={expanded ? "Show compact candle details" : "Show expanded candle details"}
                onClick={() => onDensityChange(expanded ? "compact" : "expanded")}
                className="inline-flex h-5 items-center gap-0.5 rounded-full border border-line bg-surface-2 px-1.5 text-[9.5px] font-medium text-muted transition-colors hover:border-line-strong hover:text-ink"
              >
                <HugeiconsIcon
                  icon={expanded ? ArrowUp01Icon : ArrowDown01Icon}
                  size={10}
                  strokeWidth={2}
                  aria-hidden
                />
                {expanded ? "Less" : "More"}
              </button>
            )}
          </span>
        </>
      )}
    </div>
  );
}
