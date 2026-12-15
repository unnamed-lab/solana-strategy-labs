"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { InformationCircleIcon } from "@hugeicons/core-free-icons";

import type { ReplayData, ReplayEvent } from "@/lib/contract/replay";
import { formatPercent, formatTimestamp, formatUsd, formatSignedUsd, formatPrice, shortHash, humanise } from "@/lib/format";
import { buildReplayEvidenceIndex, reachedTradeLifecycles, tradeDiagnostics } from "@/lib/replay/evidence";
import { replayText } from "@/lib/replay/text";
import { useReplay } from "@/lib/replay/use-replay";

import { ReplayControls } from "./replay-controls";
import { ReplayDataTable } from "./replay-data-table";
import { ReplayEquityChart } from "./replay-equity-chart";
import { ReplayStage } from "./replay-stage";
import { ReplayTimeline } from "./replay-timeline";
import { ReplayHeader } from "./replay-header";
import { ReplayContext } from "./replay-context";

const ReplayChart = dynamic(() => import("./replay-chart").then((module) => module.ReplayChart), {
  ssr: false,
  loading: () => <div aria-label="Loading historical chart" className="h-[520px] bg-surface-2 motion-safe:animate-pulse" />,
});
const CONTROL = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-input border border-line-strong bg-surface px-3 text-xs text-ink hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-accent";

export function ReplayScreen({ data, onAction = (action) => action() }: { data: ReplayData; onAction?: (action: () => void) => void }): React.JSX.Element {
  const playback = useReplay(data);
  const { state, frame } = playback;
  const descriptor = data.descriptor;
  const [poolId, setPoolId] = useState(descriptor.pools[0]?.pool_id ?? "");
  const [expanded, setExpanded] = useState(false);
  const [contextVisible, setContextVisible] = useState(true);
  const [chosenPosition, setChosenPosition] = useState<string | null>(null);
  const account = frame?.account;
  const complete = state.status === "complete" && !data.buffering;
  const equitySamples = useMemo(() => data.frames.slice(Math.max(0, state.cursor - 39), state.cursor + 1).map((item) => item.account.equity_usd), [data.frames, state.cursor]);
  const endSeq = frame?.event_end ?? 0;
  const evidenceIndex = useMemo(() => buildReplayEvidenceIndex(data.events), [data.events]);
  const trades = useMemo(() => reachedTradeLifecycles(evidenceIndex, endSeq), [evidenceIndex, endSeq]);
  const entries = evidenceIndex.entries;
  const stats = useMemo(() => tradeDiagnostics(data.events, endSeq), [data.events, endSeq]);
  const exits = useMemo(() => new Map(data.events.filter((event) => ["exit", "liquidation"].includes(event.kind) && event.position_id !== null).map((event) => [event.position_id, event])), [data.events]);
  const poolEvents = playback.currentEvents.filter((event) => event.pool_id === null || event.pool_id === poolId);
  const currentEvent = playback.selectedEvent
    ?? [...poolEvents].reverse().find((event) => event.kind === "entry" || event.kind === "exit" || event.kind === "liquidation" || event.kind === "riskRejected")
    ?? [...poolEvents].reverse().find((event) => event.kind === "signal" && event.evidence.rule === "entry")
    ?? poolEvents.at(-1) ?? null;
  const indicators = frame?.indicator_values.filter((value) => value.pool_id === poolId) ?? [];
  const requestedPosition = chosenPosition ?? playback.selectedEvent?.position_id
    ?? frame?.positions.find((position) => position.pool_id === poolId)?.position_id ?? null;
  const selectedTrade = trades.find((trade) => trade.positionId === requestedPosition)
    ?? [...trades].reverse().find((trade) => trade.entryEvent.pool_id === poolId);
  const selectedPositionId = selectedTrade?.positionId ?? null;
  const signal = currentEvent?.evidence.signal;
  const signalSeq = signal !== null && typeof signal === "object" && !Array.isArray(signal) && typeof signal.seq === "number" ? signal.seq : null;
  const ruleEvent = signalSeq === null || signalSeq >= endSeq ? null : evidenceIndex.eventsBySeq.get(signalSeq) ?? null;

  function inspect(frameIndex: number): void {
    onAction(() => { playback.pause(); playback.seek(frameIndex); });
  }

  function selectEvent(id: string): void {
    const event = evidenceIndex.eventsById.get(id);
    if (event === undefined) return;
    onAction(() => {
      setChosenPosition(event.position_id);
      if (event.pool_id !== null) setPoolId(event.pool_id);
      setContextVisible(true);
      playback.selectEvent(id);
    });
  }

  function togglePlayback(): void {
    if (state.status === "playing") playback.pause();
    // "Play again" must actually play: restart alone leaves the replay paused
    // at frame 0, which reads as a failed play press.
    else if (complete) onAction(() => { playback.restart(); playback.play(); });
    else onAction(() => playback.play());
  }

  const chart = <ReplayChart data={data} cursor={state.cursor} poolId={poolId}
    reducedMotion={playback.reducedMotion} onInspect={inspect}
    selectedEventId={state.selectedEventId} selectedPositionId={selectedPositionId} onSelectEvent={selectEvent}
    onTogglePlayback={togglePlayback}
    expanded={expanded}
    onExpand={() => { playback.pause(); setExpanded(true); }}
    onPoolChange={(nextPool: string) => { playback.pause(); setChosenPosition(null); setPoolId(nextPool); }} />;
  const transport = <ReplayControls cursor={state.cursor} count={descriptor.frame_count} timestamp={frame?.close_ts ?? null}
    playing={state.status === "playing"} complete={complete} speed={state.speed} mode={state.mode}
    onPlayPause={togglePlayback}
    onRestart={() => onAction(() => { setChosenPosition(null); playback.restart(); })}
    onStep={(delta) => onAction(() => { setChosenPosition(null); delta < 0 ? playback.stepBackward() : playback.stepForward(); })}
    onTrade={(delta) => onAction(() => { setChosenPosition(null); delta < 0 ? playback.previousTrade() : playback.nextTrade(); })}
    onEvent={(delta) => onAction(() => { setChosenPosition(null); delta < 0 ? playback.previousEvent() : playback.nextEvent(); })}
    onSeek={inspect} onSpeed={(speed) => onAction(() => playback.setSpeed(speed))} onMode={(mode) => onAction(() => playback.setMode(mode))} />;

  return (
    <div className="space-y-3" data-testid="replay-screen" data-cursor={state.cursor} data-status={state.status}>
      <ReplayHeader descriptor={descriptor} status={state.status === "playing" ? "Playing" : complete ? "Completed" : state.cursor === 0 ? "Ready" : "Paused"} contextVisible={contextVisible} onToggleContext={() => setContextVisible(!contextVisible)} />
      {data.buffering ? <p role="status" className="tnum text-sm text-muted">{state.cursor === data.frames.length - 1 ? "Buffering" : "Loading ahead"} · {data.frames.length.toLocaleString("en-GB")} of {descriptor.frame_count.toLocaleString("en-GB")} candles verified. Playback continues automatically.</p> : null}

      <dl className="replay-metric-grid grid grid-cols-2 gap-2.5 sm:grid-cols-4 2xl:grid-cols-8" aria-label="Account at the historical cursor" data-testid="replay-metrics">
        <ReplayMetric label="Account equity" value={account === undefined ? "Unavailable" : formatUsd(account.equity_usd)} detail="Current marked equity" samples={equitySamples} />
        <ReplayMetric label="Cumulative return" value={account === undefined ? "Unavailable" : formatPercent(account.return_fraction)} tone={account?.return_fraction} detail="From initial equity" samples={equitySamples} />
        <ReplayMetric label="Realised PnL" value={account === undefined ? "Unavailable" : formatSignedUsd(account.realised_pnl_usd)} tone={account?.realised_pnl_usd} detail="Closed trades" />
        <ReplayMetric label="Unrealised PnL" value={account === undefined ? "Unavailable" : formatSignedUsd(account.unrealised_pnl_usd)} tone={account?.unrealised_pnl_usd} detail="Open positions" />
        <ReplayMetric label="Current drawdown" value={account === undefined ? "Unavailable" : formatPercent(-Math.abs(account.drawdown_fraction))} tone={account?.drawdown_fraction === undefined ? undefined : -Math.abs(account.drawdown_fraction)} detail="From equity peak" />
        <ReplayMetric label="Closed trades" value={String(account?.completed_trades ?? 0)} detail={`${account?.wins ?? 0}W / ${account?.losses ?? 0}L${account !== undefined && account.completed_trades > 0 ? ` (${formatPercent(account.wins / account.completed_trades, 1, false)})` : ""}`} showDetail />
        <ReplayMetric label="Fees paid" value={account === undefined ? "Unavailable" : formatUsd(account.fees_usd)} detail="Execution fees only; slippage and borrow costs are in assumptions" />
        <ReplayMetric label="Liquidations" value={String(account?.liquidations ?? 0)} detail={humanise(account?.risk_state ?? "unavailable")} />
      </dl>

      <div className={`grid items-start gap-x-4 gap-y-3 ${contextVisible ? "xl:grid-cols-[minmax(0,1fr)_300px]" : "grid-cols-1"}`}>
        <section aria-label="Historical market chart" className="min-w-0 overflow-hidden rounded-card border border-line bg-surface">
          <ReplayStage expanded={expanded} onClose={() => { playback.pause(); setExpanded(false); }}>
            {chart}
            {transport}
          </ReplayStage>
        </section>
        {contextVisible ? <aside id="replay-context" aria-label="Replay context" className="scroll-slim min-w-0 space-y-2.5 xl:col-start-2 xl:row-span-2 xl:row-start-1 xl:max-h-[735px] xl:overflow-y-auto">
          <ReplayContext data={data} frame={frame} indicators={indicators} event={currentEvent} ruleEvent={ruleEvent} trade={selectedTrade} selectedId={state.selectedEventId} selectedPositionId={selectedPositionId} onSelect={selectEvent} onPosition={(id) => { playback.pause(); setChosenPosition(id); const position = frame?.positions.find((item) => item.position_id === id); if (position !== undefined) setPoolId(position.pool_id); }} />
        </aside> : null}
      <div className="grid min-w-0 gap-3 md:grid-cols-[minmax(0,0.9fr)_minmax(0,1.05fr)] xl:col-start-1 xl:row-start-2">
        <section className="min-w-0 rounded-card border border-line bg-surface p-4" aria-labelledby="replay-equity-heading">
          <div className="flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2"><h2 id="replay-equity-heading" className="text-sm font-semibold text-ink">Equity curve</h2><HugeiconsIcon icon={InformationCircleIcon} size={14} className="text-faint" aria-hidden /></div><span className="tnum text-xs text-muted">{frame === null ? "No frame" : formatTimestamp(frame.close_ts)}</span></div>
          <ReplayEquityChart frames={data.frames} cursor={state.cursor} onSelect={inspect} />
        </section>
        <ReplayTimeline events={data.events} endSeq={endSeq} selectedId={state.selectedEventId} onSelect={(event) => selectEvent(event.id)} />
      </div>
      </div>
      <details className="rounded-panel bg-surface px-4 py-1 text-xs leading-6 text-muted">
        <summary className="min-h-11 cursor-pointer py-2 text-ink focus-visible:ring-2 focus-visible:ring-accent">Simulation diagnostics · all pools</summary>
        <p className="tnum">Signals evaluated {stats.evaluated} · true {stats.generated} · entries filled {stats.entries} · open {frame?.positions.length ?? 0} · closed {account?.completed_trades ?? 0}</p>
        <p>Rejected entries ({[...stats.rejected.values()].reduce((sum, n) => sum + n, 0)}): {[...stats.rejected].map(([reason, count]) => `${reason} (${count})`).join(" · ") || "None"}</p>
        <p>Exit reasons: {[...stats.exits].map(([reason, count]) => `${humanise(reason)} (${count})`).join(" · ") || "None"}</p>
      </details>
      <details className="rounded-panel bg-surface px-4 py-1 text-xs text-muted">
        <summary className="flex min-h-11 cursor-pointer items-center text-ink">Reading a replay: signals, fills and protection levels</summary>
        <p className="max-w-prose pb-3 leading-6">Signals use completed closes. A staged entry can fill at the next pool open after costs and risk checks. Arrows mark simulated entries, circles mark exits. Each trade keeps its short-dash stop, long-dash target and dotted trailing history up to its exit. Pan back or select a reached trade to review it. Use Events to hide individual layers.</p>
      </details>
      <details className="rounded-card border border-line bg-surface px-4 py-1"><summary className="min-h-11 cursor-pointer text-sm font-medium text-ink">Reached trades and account history</summary><div className="space-y-4 pb-4 pt-2"><ReachedTrades entries={entries} exits={exits} endSeq={endSeq} positions={frame?.positions.map((position) => position.position_id) ?? []} selectedId={selectedPositionId} onSelect={selectEvent} /><ReplayDataTable frames={data.frames} cursor={state.cursor} poolId={poolId} /></div></details>

      {complete ? <section className="rounded-card border border-accent-line bg-surface p-4" data-testid="replay-final"><h2 className="text-sm font-semibold text-accent">Replay completed</h2><p className="mt-2 text-sm leading-6 text-muted">The final recorded candle has been reached. Playback speed did not change any fill, fee or result.</p><details className="mt-2"><summary className="min-h-11 cursor-pointer text-xs text-ink">Final stored statistics</summary><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs leading-5 text-ink">{JSON.stringify(descriptor.final_metrics, null, 2)}</pre></details></section> : <p className="text-xs leading-5 text-muted">Only reached account state is shown. Final statistics remain hidden until completion. No gap is filled with an invented candle.</p>}

      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-line py-3 text-xs text-muted"><p>{descriptor.trace_origin === "reconstructedVerified" ? "Reconstructed and verified trace" : "Recorded engine trace"} · engine {descriptor.engine_version} · result <span className="font-mono">{shortHash(descriptor.result_hash, 12)}</span></p><a href="https://www.coingecko.com/" target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center underline underline-offset-4">Data by CoinGecko{descriptor.data_origin === "synthetic" ? " · Replay candles are synthetic" : ""}</a><Link href="/runs" className="inline-flex min-h-11 items-center text-accent">Back to runs</Link></footer>
    </div>
  );
}

function ReplayMetric({ label, value, detail, tone, samples, showDetail = false }: { label: string; value: string; detail?: string; tone?: number; samples?: readonly number[]; showDetail?: boolean }): React.JSX.Element {
  const min = samples === undefined ? 0 : Math.min(...samples);
  const span = samples === undefined ? 0 : Math.max(...samples) - min;
  const path = samples?.map((sample, index) => `${index === 0 ? "M" : "L"}${(index / Math.max(1, samples.length - 1) * 64).toFixed(1)},${(28 - (span === 0 ? 0.5 : (sample - min) / span) * 24).toFixed(1)}`).join(" ");
  return <div className="relative min-h-[78px] min-w-0 overflow-hidden rounded-input border border-line bg-surface px-4 py-2.5" title={detail}><dt className="relative z-10 text-xs text-muted">{label}</dt><dd className={`tnum relative z-10 mt-1 break-words text-xl font-semibold leading-6 tracking-tight ${tone === undefined || tone === 0 ? "text-ink" : tone > 0 ? "text-pos" : "text-neg"}`}>{value}</dd>{detail === undefined ? null : <dd className={showDetail ? "mt-0.5 text-xs text-accent" : "sr-only"}>{detail}</dd>}{path === undefined || (samples?.length ?? 0) < 2 ? null : <svg viewBox="0 0 66 32" aria-hidden className="absolute bottom-3 right-3 h-8 w-16 text-pos"><path d={path} fill="none" stroke="currentColor" strokeWidth="1.3" /></svg>}</div>;
}

function ReachedTrades({ entries, exits, endSeq, positions, selectedId, onSelect }: {
  entries: readonly ReplayEvent[]; exits: ReadonlyMap<string | null, ReplayEvent>; endSeq: number;
  positions: readonly string[]; selectedId: string | null; onSelect: (id: string) => void;
}): React.JSX.Element {
  const [page, setPage] = useState(0);
  let count = 0;
  while (count < entries.length && (entries[count]?.seq ?? Infinity) < endSeq) count += 1;
  const lastPage = Math.max(0, Math.ceil(count / 8) - 1);
  const currentPage = Math.min(page, lastPage);
  const until = count - currentPage * 8;
  const visible = entries.slice(Math.max(0, until - 8), until).reverse();
  if (count === 0) return <p className="border-t border-line px-4 py-6 text-sm leading-6 text-muted">No entry has filled yet. Use Next trade to reach the first recorded fill.</p>;
  return <><div className="scroll-slim max-h-96 overflow-auto" data-testid="replay-trades"><ul className="divide-y divide-line border-t border-line">{visible.map((entry) => {
    const recordedExit = exits.get(entry.position_id);
    const exit = recordedExit !== undefined && recordedExit.seq < endSeq ? recordedExit : undefined;
    const open = entry.position_id !== null && positions.includes(entry.position_id);
    return <li key={entry.id}><button type="button" aria-pressed={entry.position_id === selectedId} onClick={() => onSelect((exit ?? entry).id)} className={`flex min-h-16 w-full items-center justify-between gap-3 px-4 py-3 text-left text-xs focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent ${entry.position_id === selectedId ? "bg-accent-soft" : "hover:bg-surface-2"}`}>
      <span className="min-w-0">
        <span className="block text-sm font-medium text-ink">{entry.side === "short" ? "Short" : "Long"} · {entry.price === null ? "Fill price not recorded" : <span className="tnum">${formatPrice(entry.price)}</span>}</span>
        <span className="tnum mt-1 block text-muted">{formatTimestamp(entry.ts)}</span>
        <span className="block break-all text-muted">{entry.pool_id}</span>
      </span>
      <span className="shrink-0 text-right">
        {exit?.pnl_usd == null ? <span className="text-ink">{open ? "Open position" : "State not recorded"}</span>
          : <span className={`tnum ${exit.pnl_usd >= 0 ? "text-pos" : "text-neg"}`}>{formatSignedUsd(exit.pnl_usd)}</span>}
        <span className="mt-1 block text-muted">{exit === undefined ? "No reached exit" : humanise(exit.detail)}</span>
        {exit && exit.price !== null && <span className="tnum block text-muted">${formatPrice(exit.price)}<br/>{formatTimestamp(exit.ts)}</span>}
      </span>
    </button></li>;
  })}</ul></div><div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-2 text-xs text-muted"><span>{count} reached {count === 1 ? "entry" : "entries"} · page {currentPage + 1}/{lastPage + 1}</span><div className="flex gap-2"><button type="button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)} className={`${CONTROL} disabled:opacity-40`}>Newer trades</button><button type="button" disabled={currentPage === lastPage} onClick={() => setPage(currentPage + 1)} className={`${CONTROL} disabled:opacity-40`}>Older trades</button></div></div></>;
}
