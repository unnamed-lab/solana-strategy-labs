"use client";

import { useId, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ChevronDownIcon, MoreHorizontalIcon, PauseIcon, PlayIcon, RotateCcwIcon, SkipBackIcon, SkipForwardIcon } from "@hugeicons/core-free-icons";

import { formatTimestamp } from "@/lib/format";
import { REPLAY_SPEEDS } from "@/lib/replay/state";
import type { ReplayMode } from "@/lib/replay/state";

export interface ReplayControlsProps {
  cursor: number;
  count: number;
  timestamp: number | null;
  playing: boolean;
  complete: boolean;
  speed: number;
  mode: ReplayMode;
  onPlayPause: () => void;
  onRestart: () => void;
  onStep: (delta: -1 | 1) => void;
  onTrade: (delta: -1 | 1) => void;
  onEvent: (delta: -1 | 1) => void;
  onSeek: (frame: number) => void;
  onSpeed: (value: number) => void;
  onMode: (value: ReplayMode) => void;
}

const CONTROL = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-input border text-xs transition-colors duration-100 motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-40";
const SECONDARY_CONTROL = `${CONTROL} border-line-strong bg-surface-2 px-3 text-ink enabled:hover:bg-surface-3 enabled:active:bg-surface`;

export function ReplayControls(props: ReplayControlsProps): React.JSX.Element {
  const rangeId = useId();
  const speedId = useId();
  const modeId = useId();
  const helpId = useId();
  const moreId = useId();
  const [drag, setDrag] = useState<{ pointerId: number; target: number } | null>(null);
  const unavailable = props.count === 0;
  const atStart = props.cursor <= 0;
  const atEnd = props.cursor >= props.count - 1;
  const cursor = Math.max(0, Math.min(Math.max(0, props.count - 1), drag?.target ?? props.cursor));
  const progress = unavailable ? 0 : props.count === 1 ? 100 : Math.round(cursor / (props.count - 1) * 100);
  const time = drag !== null ? "Seek to" : props.timestamp === null ? "No candle" : formatTimestamp(props.timestamp);
  const position = `${unavailable ? 0 : cursor + 1} / ${props.count}`;
  function cancelDrag(event: React.PointerEvent<HTMLInputElement>): void {
    if (event.pointerId === drag?.pointerId) setDrag(null);
  }
  const playLabel = props.playing ? "Pause" : props.complete ? "Play again"
    : props.mode === "candle" ? "Step candle" : props.mode === "trade" ? "Step trade" : "Play";

  return (
    <section aria-label="Replay transport" className="@container border-t border-line bg-surface px-3 py-2.5">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 @min-[28rem]:grid-cols-[auto_minmax(0,1fr)_auto] @min-[52rem]:grid-cols-[auto_minmax(0,1fr)_auto_auto_auto]">
        <div className="col-start-1 row-start-2 flex items-center gap-2 @min-[52rem]:row-start-1">
          <button type="button" aria-label={playLabel} title={playLabel} onClick={props.onPlayPause} disabled={unavailable} aria-describedby={helpId} className={`${CONTROL} shrink-0 border-accent bg-accent font-semibold text-accent-ink enabled:hover:brightness-110 enabled:active:brightness-95`}>
            <HugeiconsIcon icon={props.playing ? PauseIcon : PlayIcon} size={18} aria-hidden />
          </button>
          <button type="button" aria-label="Restart" title="Restart" className={`${SECONDARY_CONTROL} shrink-0`} onClick={props.onRestart} disabled={unavailable}><HugeiconsIcon icon={RotateCcwIcon} size={18} aria-hidden /></button>
          <div className="flex items-center gap-2" role="group" aria-label="Step one candle">
            <button type="button" className={SECONDARY_CONTROL} aria-label="Previous candle" title="Previous candle" onClick={() => props.onStep(-1)} disabled={unavailable || atStart}><HugeiconsIcon icon={SkipBackIcon} size={18} aria-hidden /></button>
            <button type="button" className={SECONDARY_CONTROL} aria-label="Next candle" title="Next candle" onClick={() => props.onStep(1)} disabled={unavailable || atEnd}><HugeiconsIcon icon={SkipForwardIcon} size={18} aria-hidden /></button>
          </div>
        </div>
        <div className="relative col-span-full row-start-1 h-11 min-w-0 @min-[52rem]:col-span-1 @min-[52rem]:col-start-2">
          <div className="pointer-events-none flex items-center justify-between gap-2 text-xs">
            <label htmlFor={rangeId} className="shrink-0 text-muted">Historical progress</label>
            <span className="tnum truncate text-right text-ink" title={`${time} · ${position} · ${progress}%`} data-testid="replay-clock">{drag ? `${time} ${progress}%` : time} <span className="text-muted">({unavailable ? 0 : cursor + 1}/{props.count})</span></span>
          </div>
        <input
          id={rangeId}
          name="replay-progress"
          type="range"
          autoComplete="off"
          min={0}
          max={Math.max(0, props.count - 1)}
          step={1}
          value={cursor}
          disabled={unavailable}
          onPointerDown={(event) => {
            if (!event.isPrimary || event.button !== 0 || drag !== null) return;
            event.currentTarget.setPointerCapture(event.pointerId);
            if (props.playing) props.onPlayPause();
            setDrag({ pointerId: event.pointerId, target: cursor });
          }}
          onChange={(event) => {
            const target = event.currentTarget.valueAsNumber;
            if (drag === null) props.onSeek(target); // Keyboard and assistive input.
            else setDrag({ ...drag, target });
          }}
          onPointerUp={(event) => {
            if (event.pointerId !== drag?.pointerId) return;
            const target = event.currentTarget.valueAsNumber;
            setDrag(null);
            if (target !== props.cursor) props.onSeek(target);
          }}
          onPointerCancel={cancelDrag}
          onLostPointerCapture={cancelDrag}
          onBlur={() => setDrag(null)}
          aria-valuetext={`Candle ${unavailable ? 0 : cursor + 1} of ${props.count}, ${progress}%, ${drag ? "release to seek" : time}`}
          className="absolute inset-x-0 -bottom-2 min-h-11 w-full cursor-pointer accent-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        />
        </div>
        <div className="col-start-1 row-start-3 flex items-center gap-2 text-xs text-muted @min-[52rem]:col-start-3 @min-[52rem]:row-start-1">
          <label htmlFor={speedId}>Speed</label>
          <div className="relative"><select id={speedId} name="replay-speed" autoComplete="off" value={props.speed} disabled={unavailable || props.mode !== "continuous"} onChange={(event) => props.onSpeed(Number(event.target.value))} className={`${SECONDARY_CONTROL} tnum min-w-16 pr-7`}>
              {REPLAY_SPEEDS.map((speed) => <option key={speed} value={speed}>{speed}×</option>)}
            </select><HugeiconsIcon icon={ChevronDownIcon} size={12} aria-hidden className="pointer-events-none absolute right-2 top-4" /></div>
        </div>
        <div role="group" aria-label="Playback mode" className="col-span-full row-start-4 flex min-w-0 items-center gap-2 @min-[28rem]:col-span-1 @min-[28rem]:col-start-2 @min-[28rem]:row-start-3 @min-[52rem]:col-start-4 @min-[52rem]:row-start-1">
          <span className="text-xs text-muted">Mode</span>
          <div className="inline-flex rounded-input border border-line-strong bg-surface-2">
            <button type="button" disabled={unavailable} aria-pressed={props.mode === "continuous"} onClick={() => props.onMode("continuous")} className={`${CONTROL} rounded-r-none border-transparent px-2 ${props.mode === "continuous" ? "bg-accent font-medium text-accent-ink" : "text-ink hover:bg-surface-3"}`}>Continuous</button>
            <button type="button" disabled={unavailable} aria-pressed={props.mode !== "continuous"} onClick={() => props.onMode(props.mode === "trade" ? "trade" : "candle")} className={`${CONTROL} rounded-l-none border-transparent px-2 ${props.mode !== "continuous" ? "bg-accent font-medium text-accent-ink" : "text-ink hover:bg-surface-3"}`}>Step-by-step</button>
          </div>
        </div>
        <button type="button" aria-label="More controls" title="More controls" popoverTarget={moreId} className={`${SECONDARY_CONTROL} col-start-2 row-start-2 justify-self-end @min-[28rem]:col-start-3 @min-[52rem]:col-start-5 @min-[52rem]:row-start-1`}><HugeiconsIcon icon={MoreHorizontalIcon} size={18} aria-hidden /></button>
        <div id={moreId} popover="auto" aria-label="More replay controls" className="m-2 w-72 max-w-[calc(100vw-1rem)] rounded-panel border border-line-strong bg-surface p-3 text-xs text-ink" style={{ positionArea: "top span-left" }}>
          <label htmlFor={modeId} className="mb-1 block text-muted">Mode</label>
          <select id={modeId} name="replay-mode" autoComplete="off" value={props.mode} disabled={unavailable} onChange={(event) => props.onMode(event.target.value as ReplayMode)} className={`${SECONDARY_CONTROL} mb-3 w-full`}>
            <option value="continuous">Continuous</option><option value="candle">Step-through candles</option><option value="trade">Step-through trades</option>
          </select>
          <div className="grid grid-cols-2 gap-2" role="group" aria-label="Jump between relevant events">
            <button type="button" className={SECONDARY_CONTROL} onClick={() => props.onEvent(-1)} disabled={unavailable}>Previous event</button>
            <button type="button" className={SECONDARY_CONTROL} onClick={() => props.onEvent(1)} disabled={unavailable}>Next event</button>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2" role="group" aria-label="Jump between trades">
            <button type="button" className={SECONDARY_CONTROL} onClick={() => props.onTrade(-1)} disabled={unavailable}>Previous trade</button>
            <button type="button" className={SECONDARY_CONTROL} onClick={() => props.onTrade(1)} disabled={unavailable}>Next trade</button>
          </div>
          <p id={helpId} className="mt-3 border-t border-line pt-3 leading-5 text-muted">{props.mode === "continuous" ? "1× = 2 closed bars/sec, not market time." : "Step-through advances once and stays paused."} Candle buttons always move one bar. Use the progress slider to seek; Home and End reach the first and last candle.</p>
        </div>
      </div>
    </section>
  );
}
