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
 * The same selected candle is used by the chart, tooltip and keyboard readout.
 */

function Metric({
  label,
  fullLabel,
  value,
  tone = "ink",
}: {
  label: string;
  fullLabel: string;
  value: string;
  tone?: "ink" | "pos" | "neg";
}) {
  const colour = tone === "pos" ? "text-pos" : tone === "neg" ? "text-neg" : "text-muted";
  return (
    <span aria-label={`${fullLabel}: ${value}`} className="tnum inline-flex items-baseline gap-1 whitespace-nowrap text-muted">
      <abbr title={fullLabel} className="no-underline">{label}</abbr>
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
      className="flex w-full min-w-0 flex-wrap items-center gap-x-3 gap-y-1 px-1 py-1 text-[11px] leading-4"
      aria-label="Selected candle"
    >
      <span className="mr-1 min-w-0 max-w-full truncate font-medium text-ink" title={label}>{label}</span>

      {readout === null ? (
        <span className="text-faint">No bars</span>
      ) : (
        <>
          <Metric label="O" fullLabel="Open" value={formatPrice(readout.open)} />
          <Metric label="H" fullLabel="High" value={formatPrice(readout.high)} />
          <Metric label="L" fullLabel="Low" value={formatPrice(readout.low)} />
          <Metric
            label="C"
            fullLabel="Close"
            value={formatPrice(readout.close)}
            tone={readout.up ? "pos" : "neg"}
          />
          <Metric label="Vol" fullLabel="Volume" value={readout.volume === null ? "Unavailable" : formatCompact(readout.volume)} />
            <span className={`tnum whitespace-nowrap ${readout.up ? "text-pos" : "text-neg"}`}>
              <span className="sr-only">Change from open </span>
              {formatSignedChange(readout.change, readout.close)}
              {readout.changeFraction === null
                ? null
                : ` (${formatPercent(readout.changeFraction)})`}
            </span>

          <span className="ml-auto flex min-w-0 items-center gap-2">
            <span className={`tnum truncate text-muted ${expanded ? "" : "hidden sm:inline"}`}>
              {formatShortTimestamp(readout.ts)} UTC · {timeframe}
            </span>
            {onDensityChange === undefined ? null : (
              <button
                type="button"
                aria-pressed={expanded}
                aria-label={expanded ? "Show compact candle details" : "Show expanded candle details"}
                onClick={() => onDensityChange(expanded ? "compact" : "expanded")}
                 className="inline-flex min-h-11 items-center gap-0.5 rounded-full border border-line bg-surface-2 px-2 text-[10px] font-medium text-muted transition-colors hover:border-line-strong hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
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
