"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowLeft01Icon, ArrowRight01Icon, ChevronDownIcon, FilterHorizontalIcon, PlayListIcon } from "@hugeicons/core-free-icons";

import type { ReplayEvent } from "@/lib/contract/replay";
import { formatPrice, formatShortTimestamp, formatTimestamp, formatSignedUsd, humanise } from "@/lib/format";
import { isSignificantReplayEvent } from "@/lib/replay/state";
import { recordedEventTime } from "@/lib/replay/evidence";
import { replayText } from "@/lib/replay/text";

const FILTERS = [
  ["all", "All events"], ["signal", "Signals and rules"], ["fill", "Entry and exit fills"],
  ["protection", "Stops and targets"], ["risk", "Risk and refusals"], ["cost", "Borrow financing"],
  ["diagnostic", "All recorded events"],
] as const;
const PAGE_SIZE = 8;
const CONTROL = "min-h-11 min-w-11 rounded-input border border-line-strong bg-surface px-3 text-xs text-ink focus-visible:ring-2 focus-visible:ring-accent";

function eventLabel(event: ReplayEvent): string {
  if (event.kind === "entry") return event.side === null ? "Entry filled" : `${event.side === "short" ? "Short" : "Long"} entry`;
  if (event.kind === "exit") return "Position closed";
  if (event.kind === "pending") return "Order staged";
  return humanise(event.kind);
}

function matchesCategory(event: ReplayEvent, category: string): boolean {
  switch (category) {
    case "diagnostic": return true;
    case "signal": return event.kind === "signal" || event.kind === "pending";
    case "fill": return ["entry", "exit", "liquidation"].includes(event.kind);
    case "protection": return event.kind === "stopUpdated" && event.evidence.changed !== false;
    case "risk": return ["riskState", "riskRejected", "unfilled", "cancelled", "liquidation"].includes(event.kind);
    case "cost": return event.kind === "financing";
    default: return isSignificantReplayEvent(event);
  }
}

export function ReplayTimeline({ events, endSeq, selectedId, onSelect }: {
  events: readonly ReplayEvent[];
  endSeq: number;
  selectedId: string | null;
  onSelect: (event: ReplayEvent) => void;
}): React.JSX.Element {
  const id = useId();
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [order, setOrder] = useState("latest");
  const filters = useRef<HTMLDetailsElement | null>(null);

  useEffect(() => {
    function closeOutside(event: PointerEvent): void {
      const disclosure = filters.current;
      if (disclosure?.open && event.target instanceof Node && !disclosure.contains(event.target)) disclosure.open = false;
    }
    function closeOnEscape(event: KeyboardEvent): void {
      const disclosure = filters.current;
      if (event.key !== "Escape" || !disclosure?.open) return;
      event.preventDefault();
      event.stopPropagation();
      disclosure.open = false;
      disclosure.querySelector("summary")?.focus();
    }
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeOnEscape, true);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeOnEscape, true);
    };
  }, []);

  // Build the search index once per filter change, not once per playback tick.
  const filtered = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("en-GB");
    return events.filter((event) => matchesCategory(event, category) && (needle === ""
      || `${event.kind} ${event.side ?? ""} ${event.pool_id ?? ""} ${event.detail}`.toLocaleLowerCase("en-GB").includes(needle)));
  }, [events, category, query]);
  let low = 0;
  let high = filtered.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if ((filtered[middle]?.seq ?? Infinity) < endSeq) low = middle + 1;
    else high = middle;
  }
  const reachedCount = low;
  const lastPage = Math.max(0, Math.ceil(reachedCount / PAGE_SIZE) - 1);
  const currentPage = Math.min(page, lastPage);
  const start = currentPage * PAGE_SIZE;
  const visible = order === "oldest"
    ? filtered.slice(start, Math.min(reachedCount, start + PAGE_SIZE))
    : filtered.slice(Math.max(0, reachedCount - start - PAGE_SIZE), reachedCount - start).reverse();

  return (
    <section aria-labelledby="replay-events-heading" className="@container relative flex h-[232px] min-w-0 flex-col rounded-card border border-line bg-surface">
      <header className="flex shrink-0 items-center justify-between gap-2 border-b border-line px-3">
        <h2 id="replay-events-heading" className="flex min-w-0 items-center gap-2 whitespace-nowrap text-sm font-semibold text-ink"><HugeiconsIcon icon={PlayListIcon} size={16} className="shrink-0 text-accent" aria-hidden />Event timeline</h2>
        <div className="flex min-w-0 items-center gap-1">
          <label className="sr-only" htmlFor={`${id}-type`}>Event type</label>
          <div className="relative min-w-0"><select id={`${id}-type`} name="replay-event-type" autoComplete="off" value={category} onChange={(event) => { setCategory(event.target.value); setPage(0); }} className="min-h-11 w-28 max-w-full cursor-pointer truncate rounded-input border border-transparent bg-transparent pl-2 pr-6 text-xs text-ink hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-accent @min-[32rem]:w-36">
            {FILTERS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select><HugeiconsIcon icon={ChevronDownIcon} size={12} aria-hidden className="pointer-events-none absolute right-2 top-4 text-muted" /></div>
          <details ref={filters} className="relative shrink-0 text-xs">
            <summary aria-label="More filters" title="More filters" className="flex min-h-11 min-w-11 cursor-pointer list-none items-center justify-center rounded-input text-muted hover:bg-surface-2 hover:text-ink focus-visible:ring-2 focus-visible:ring-accent [&::-webkit-details-marker]:hidden"><HugeiconsIcon icon={FilterHorizontalIcon} size={16} aria-hidden /><span className="sr-only">More filters</span></summary>
            <div className="absolute right-0 top-full z-30 w-64 max-w-[calc(100vw-2rem)] space-y-3 rounded-panel border border-line-strong bg-surface p-3">
              <p className="leading-5 text-muted">Select a reached event to inspect its candle and recorded decision. Future events stay hidden.</p>
              <label className="flex min-w-0 flex-col gap-1 text-muted" htmlFor={`${id}-search`}>Search recorded events
                <input id={`${id}-search`} type="search" name="replay-event-search" autoComplete="off" value={query} onChange={(event) => { setQuery(event.target.value); setPage(0); }} placeholder="Reason, side or market…" className={`${CONTROL} w-full placeholder:text-muted`} />
              </label>
              <label className="flex flex-col gap-1 text-muted" htmlFor={`${id}-order`}>Event order
                <select id={`${id}-order`} name="replay-event-order" autoComplete="off" value={order} onChange={(event) => { setOrder(event.target.value); setPage(0); }} className={CONTROL}><option value="latest">Latest first</option><option value="oldest">Oldest first</option></select>
              </label>
              <p className="text-muted">{order === "latest" ? "Reverse engine sequence" : "Engine sequence"}, including events sharing one timestamp. Fees are recorded with fills; this account has no venue funding.</p>
              <button type="button" onClick={() => { setCategory("all"); setQuery(""); setOrder("latest"); setPage(0); }} className={`${CONTROL} w-full hover:bg-surface-2`}>Reset filters</button>
            </div>
          </details>
        </div>
      </header>
      <div className="scroll-slim min-h-0 flex-1 overflow-auto rounded-b-card" tabIndex={0} role="region" aria-label="Reached event rows">
      {visible.length === 0 ? <div className="flex min-h-full flex-col items-start justify-center gap-2 px-4 py-3"><p className="text-xs leading-5 text-muted">No matching event has occurred by this candle. {query !== "" || category !== "all" ? "Clear the filters to see other reached events." : "Advance the replay to reveal recorded events."}</p>{query !== "" || category !== "all" ? <button type="button" onClick={() => { setCategory("all"); setQuery(""); setPage(0); }} className={`${CONTROL} hover:bg-surface-2`}>Clear filters</button> : <button type="button" className={`${CONTROL} hover:bg-surface-2`} onClick={() => { const transport = document.querySelector('section[aria-label="Replay transport"]'); transport?.scrollIntoView({ block: "nearest" }); transport?.querySelector<HTMLButtonElement>('button[aria-label="Next candle"]')?.focus(); }}>Go to replay controls</button>}</div> : (
        <table className="w-full min-w-[34rem] table-fixed border-collapse text-left text-xs" data-testid="replay-events">
          <caption className="sr-only">Reached engine events. Select an event to inspect its recorded decision.</caption>
          <colgroup><col className="w-28" /><col className="w-36" /><col /><col className="w-24" /></colgroup>
          <thead className="sticky top-0 z-10 bg-surface text-muted"><tr className="h-6 border-b border-line"><th scope="col" className="px-3 font-normal">Time (UTC)</th><th scope="col" className="pr-2 font-normal">Event</th><th scope="col" className="pr-2 font-normal">Details</th><th scope="col" className="pr-3 text-right font-normal">PnL (USD)</th></tr></thead>
          <tbody className="divide-y divide-line">{visible.map((event) => {
            const time = recordedEventTime(event);
            const detail = `${event.price === null ? "" : `$${formatPrice(event.price)} · `}${replayText(humanise(event.detail), 180)}`;
            return <tr key={event.id} className={`relative ${selectedId === event.id ? "bg-accent-soft" : "hover:bg-surface-2"}`}>
              <td className="tnum whitespace-nowrap px-3 text-muted" title={`${time.label}: ${formatTimestamp(time.timestamp)}`}>{formatShortTimestamp(time.timestamp)}</td>
              <td className="pr-2"><button type="button" aria-pressed={selectedId === event.id} aria-controls="replay-context" aria-label={`${eventLabel(event)}, ${time.label}: ${formatTimestamp(time.timestamp)}, event ${event.seq}`} onClick={() => onSelect(event)} className={`min-h-8 w-full truncate text-left font-medium after:absolute after:inset-0 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent [@media(pointer:coarse)]:min-h-11 ${event.kind === "liquidation" ? "text-warn" : event.kind === "riskRejected" ? "text-neg" : "text-ink"}`}>{eventLabel(event)}</button></td>
              <td className="truncate pr-2 text-muted" title={detail}>{detail}</td>
              <td className={`tnum whitespace-nowrap pr-3 text-right font-medium ${event.pnl_usd === null ? "text-muted" : event.pnl_usd >= 0 ? "text-pos" : "text-neg"}`}>{event.pnl_usd === null ? "–" : formatSignedUsd(event.pnl_usd)}</td>
            </tr>;
          })}</tbody>
        </table>
      )}
      {lastPage > 0 ? <div className="flex items-center justify-between gap-2 border-t border-line px-3 text-xs text-muted">
        <span className="tnum">{reachedCount.toLocaleString("en-GB")} reached · {currentPage + 1}/{lastPage + 1}</span>
        <div className="flex gap-2"><button type="button" aria-label="Previous page" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)} className={`${CONTROL} hover:bg-surface-2 disabled:opacity-40`}><HugeiconsIcon icon={ArrowLeft01Icon} size={14} aria-hidden /></button><button type="button" aria-label="Next page" disabled={currentPage === lastPage} onClick={() => setPage(currentPage + 1)} className={`${CONTROL} hover:bg-surface-2 disabled:opacity-40`}><HugeiconsIcon icon={ArrowRight01Icon} size={14} aria-hidden /></button></div>
      </div> : null}
      </div>
    </section>
  );
}
