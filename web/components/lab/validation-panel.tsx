"use client";

import type { SplitSegment, Splits } from "@/lib/contract";
import { formatDate, formatNumber, formatPercent } from "@/lib/format";

import { Chip } from "@/components/ui/primitives";

const SEGMENT_LABEL: Record<SplitSegment["name"], string> = {
  train: "Train",
  validation: "Validation",
  outOfSample: "Out of sample",
};

function SegmentCard({ segment }: { segment: SplitSegment }) {
  const holdout = segment.name === "outOfSample";
  const tone =
    segment.total_return > 0 ? "text-pos" : segment.total_return < 0 ? "text-neg" : "text-ink";

  return (
    <div
      className={[
        "min-w-0 rounded-panel border px-3.5 py-3",
        holdout ? "border-accent/35 bg-surface-2" : "border-line bg-surface-2/50",
      ].join(" ")}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-[11px] font-medium text-muted">{SEGMENT_LABEL[segment.name]}</p>
        {holdout ? <Chip tone="accent">Holdout</Chip> : null}
      </div>

      <p className={`tnum mt-1.5 text-[22px] font-medium leading-7 tracking-[-0.01em] ${tone}`}>
        {formatPercent(segment.total_return)}
      </p>
      <p className="truncate text-[10px] leading-4 text-faint">
        {formatNumber(segment.bars, 0)} bars &middot; {formatDate(segment.start_ts)} to{" "}
        {formatDate(segment.end_ts)}
      </p>

      <dl className="mt-2 space-y-1 border-t border-line pt-2 text-[11px]">
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-faint">Trades</dt>
          <dd className="tnum text-ink">{formatNumber(segment.trade_count, 0)}</dd>
        </div>
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-faint">Win rate</dt>
          <dd className="tnum text-ink">
            {segment.win_rate === null ? "n/a" : formatPercent(segment.win_rate, 1, false)}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-faint">Max drawdown</dt>
          <dd className="tnum text-neg">{formatPercent(-segment.max_drawdown_fraction)}</dd>
        </div>
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-faint">Liquidations</dt>
          <dd className={`tnum ${segment.liquidation_count > 0 ? "text-liq" : "text-ink"}`}>
            {formatNumber(segment.liquidation_count, 0)}
          </dd>
        </div>
      </dl>
    </div>
  );
}

export function ValidationPanel({ splits }: { splits: Splits }) {
  const ordered = ["train", "validation", "outOfSample"] as const;
  const segments = ordered
    .map((name) => splits.segments.find((segment) => segment.name === name) ?? null)
    .filter((segment): segment is SplitSegment => segment !== null);

  const config = splits.config;
  const total = config.trainPct + config.validationPct + config.outOfSamplePct;

  return (
    <section
      aria-label="Train, validation and out of sample"
      className="rounded-card border border-line bg-surface"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3.5">
        <div className="min-w-0">
          <h2 className="text-[13px] font-medium text-ink">Train, validation, out of sample</h2>
          <p className="mt-0.5 max-w-[70ch] text-[11px] leading-4 text-muted">
            One run cut into three contiguous bar segments. A position opened in training stays open
            through validation, so the holdout is not flattered.
          </p>
        </div>
        <Chip tone="neutral">
          {formatNumber(splits.holdout_evaluations, 0)} holdout evaluations
        </Chip>
      </div>

      <div className="px-4 pt-3">
        <div
          className="flex h-1.5 overflow-hidden rounded-full bg-surface-3"
          role="img"
          aria-label={`Split ${config.trainPct} percent train, ${config.validationPct} percent validation, ${config.outOfSamplePct} percent out of sample`}
        >
          <span className="bg-pos/45" style={{ width: `${(config.trainPct / total) * 100}%` }} />
          <span className="bg-info/45" style={{ width: `${(config.validationPct / total) * 100}%` }} />
          <span
            className="bg-accent/70"
            style={{ width: `${(config.outOfSamplePct / total) * 100}%` }}
          />
        </div>
      </div>

      <div className="grid gap-2.5 p-4 sm:grid-cols-3">
        {segments.map((segment) => (
          <SegmentCard key={segment.name} segment={segment} />
        ))}
      </div>

      <p className="border-t border-line px-4 py-2.5 text-[11px] leading-4 text-faint">
        Segments are counted in bars, not calendar time. A segment with fewer than 30 trades is
        marked low confidence by the engine.
      </p>
    </section>
  );
}
