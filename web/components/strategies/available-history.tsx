"use client";

import Link from "next/link";
import { useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { utc } from "@/lib/lab/readiness";
import { useResearchResource } from "@/lib/lab/use-research-resource";
import { isResearchTimeframe } from "@/components/lab/research-market-selector";

interface Props {
  poolId: string;
  timeframe: string;
  seconds: number;
  disabled: boolean;
  onChoose: (window: { start: number; end: number }) => void;
}

export function AvailableHistory({ poolId, timeframe, seconds, disabled, onChoose }: Props): ReactElement {
  const [open, setOpen] = useState(false);
  const params = new URLSearchParams({ q: `solana_${poolId.replace(/^solana_/, "")}`, timeframe, verified_only: "false" });
  const supported = isResearchTimeframe(timeframe);
  const { resource, retry } = useResearchResource(open && poolId && supported ? `/api/research/pools?${params}` : null, ResearchPoolsSchema);
  const pool = resource.kind === "ready" ? resource.data.pools.find((item) => item.pool_id === poolId.replace(/^solana_/, "")) : null;
  const coverage = pool?.research.available_timeframes.find((item) => item.timeframe === timeframe);
  const window = coverage?.first_ts != null && coverage.last_ts != null
    ? { start: coverage.first_ts, end: coverage.last_ts + seconds } : null;
  const withinLimit = window !== null && window.end > window.start && window.end - window.start <= 366 * 86400
    && (window.end - window.start) / seconds <= 40_000;

  return <div className="min-w-0 space-y-3 border-t border-line pt-3">
    {!supported ? <p role="status" className="text-sm text-warn">History validation supports 15m, 1h, 4h and 1d. Your {timeframe} strategy is preserved; explicitly select a supported execution interval to validate history.</p> : null}
    <div className="flex flex-wrap gap-3">
      <Button type="button" variant="secondary" disabled={!poolId || disabled || !supported} aria-expanded={open} onClick={() => setOpen((value) => !value)}>{open ? "Hide available history" : "View available history"}</Button>
      <Link href="/lab#market-selection" className="inline-flex min-h-11 items-center text-sm text-accent underline focus-visible:outline-2 focus-visible:outline-accent">Browse other markets</Link>
    </div>
    {open ? <section aria-label="Available cached history" aria-busy={resource.kind === "loading"} className="min-w-0 space-y-3 text-sm leading-6 text-muted">
      <p>Availability comes from the server cache. Viewing it does not download data or change your selection.</p>
      {resource.kind === "loading" ? <div role="status"><p>Checking available history…</p><div className="h-16 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none" /></div> : null}
      {resource.kind === "error" ? <div role="alert"><p>Available history could not be loaded. Your selection is unchanged.</p><Button type="button" variant="secondary" disabled={disabled} onClick={retry}>Retry available history</Button></div> : null}
      {resource.kind === "ready" ? <>
        {window ? <><p className="tnum break-words">{timeframe}: {coverage?.candle_count} cached candles, {utc(window.start)} to {utc(window.end)} (exclusive).</p>
          <p>This is availability, not an eligibility result. Choose the range explicitly, then validate its source, coverage and quality before running.</p>
          {withinLimit ? <Button type="button" variant="secondary" disabled={disabled} onClick={() => onChoose(window)}>Use available {timeframe} range</Button>
            : <p>The full cache exceeds the one-year or 40,000-interval limit. Choose a smaller exact UTC range below.</p>}</>
          : <p>No native {timeframe} candles are cached for this pool. Choose another market or inspect a different interval. Your strategy interval has not changed.</p>}
        {pool?.research.available_timeframes.length ? <p>Other cached intervals: {pool.research.available_timeframes.filter((item) => item.timeframe !== timeframe).map((item) => `${item.timeframe} (${item.candle_count} candles)`).join(" · ") || "None"}. Changing execution interval changes your strategy and must be done explicitly.</p> : null}
        <Link className="inline-flex min-h-11 items-center text-accent underline" href={`/lab?pool=${encodeURIComponent(poolId)}&timeframe=${timeframe}`} target="_blank" rel="noopener">Load missing history in Lab (new tab)</Link>
      </> : null}
    </section> : null}
  </div>;
}
