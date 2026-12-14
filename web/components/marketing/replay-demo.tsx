"use client";

import { useEffect, useId, useRef, useState } from "react";
import { NextIcon, PauseIcon, PlayIcon, RefreshIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";

import { AreaChart } from "@/components/charts/area-chart";
import { formatPrice, formatTimestamp, formatUsd, formatUsdWhole } from "@/lib/format";
import { DEMO_SCENARIOS, demoFrameAt, type MarketingDemo } from "@/lib/marketing/demo";

import { ProductPreview } from "./product-preview";

export function ReplayDemo({ demo }: { demo: MarketingDemo }): React.JSX.Element {
  const [scenarioId, setScenarioId] = useState<string>("trailing-stop");
  const scenario = DEMO_SCENARIOS.find((item) => item.id === scenarioId) ?? DEMO_SCENARIOS[0];
  const trace = demo.traces[scenario.trace];
  const [cursor, setCursor] = useState<number>(scenario.end);
  const [playing, setPlaying] = useState(false);
  const [reduced, setReduced] = useState(false);
  const [visible, setVisible] = useState(false);
  const [hidden, setHidden] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const rangeId = useId();
  const frame = demoFrameAt(trace, cursor);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = (): void => { const reduce = media.matches || document.documentElement.classList.contains("reduce-motion"); setReduced(reduce); if (reduce) setPlaying(false); };
    update();
    media.addEventListener("change", update);
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => { media.removeEventListener("change", update); observer.disconnect(); };
  }, []);

  useEffect(() => {
    const node = root.current;
    if (node === null) return;
    const observer = new IntersectionObserver(([entry]) => { setVisible(entry?.isIntersecting ?? false); }, { threshold: 0.1 });
    observer.observe(node);
    const onVisibility = (): void => setHidden(document.hidden);
    onVisibility();
    document.addEventListener("visibilitychange", onVisibility);
    return () => { observer.disconnect(); document.removeEventListener("visibilitychange", onVisibility); };
  }, []);

  useEffect(() => {
    if (!playing || reduced || !visible || hidden || cursor >= scenario.end) return;
    const timer = window.setTimeout(() => setCursor((value) => Math.min(scenario.end, value + 1)), 500);
    return () => window.clearTimeout(timer);
  }, [cursor, hidden, playing, reduced, scenario.end, visible]);

  function seek(value: number): void { setPlaying(false); setCursor(Math.max(scenario.start, Math.min(scenario.end, value))); }
  const finished = cursor === scenario.end;
  const progressing = playing && !finished && visible && !hidden && !reduced;
  const points = trace.frames.filter((entry) => entry.index >= scenario.start && entry.index <= cursor).map((entry) => ({ ts: entry.ts, value: entry.account.equity_usd }));
  return <div ref={root} className="m-replay-demo" data-testid="replay-demo">
    <div className="m-demo-presets" role="group" aria-label="Recorded sample trade" style={{ marginBottom: "var(--m-space-md)" }}>
      {DEMO_SCENARIOS.map((item) => <button key={item.id} type="button" aria-pressed={scenarioId === item.id} onClick={() => { setScenarioId(item.id); setCursor(item.end); setPlaying(false); }}>{item.label}</button>)}
    </div>
    <ProductPreview trace={trace} cursor={cursor} interactive />
    <div className="m-product-frame" style={{ marginTop: "var(--m-space-sm)" }}>
      <div className="m-replay-controls">
        <button type="button" className="m-play" disabled={reduced} onClick={() => { if (finished) { setCursor(scenario.start); setPlaying(true); return; } setPlaying((value) => !value); }}><HugeiconsIcon icon={progressing ? PauseIcon : PlayIcon} size={18} aria-hidden />{progressing ? "Pause" : finished ? "Replay from entry" : "Play demo"}</button>
        <button type="button" onClick={() => seek(scenario.start)} aria-label="Restart demonstration"><HugeiconsIcon icon={RefreshIcon} size={18} aria-hidden /></button>
        <button type="button" onClick={() => seek(cursor + 1)} disabled={finished}><HugeiconsIcon icon={NextIcon} size={18} aria-hidden />Step</button>
        <div className="m-replay-progress"><label htmlFor={rangeId}><span>Replay position</span><span className="tnum" data-testid="replay-position">{cursor - scenario.start + 1} / {scenario.end - scenario.start + 1}</span></label><input id={rangeId} type="range" min={scenario.start} max={scenario.end} value={cursor} onChange={(event) => seek(Number(event.target.value))} aria-valuetext={frame ? formatTimestamp(frame.ts) : "Unavailable"} /></div>
      </div>
      <p className="m-demo-note" role="status">{reduced ? "Reduced motion is on. Use Step or the timeline to inspect the recording." : finished ? "Recorded outcome shown. Replay from entry or choose a different stop example." : "Press Play or Step. Playback pauses when this demonstration leaves the screen."} No live market connection or order execution.</p>
      <div className="m-equity-preview"><p>Recorded {trace.mode} equity through the selected candle · {frame ? formatTimestamp(frame.ts) : "Unavailable"}</p><AreaChart points={points} height={120} tickCount={3} formatValue={formatUsd} formatTick={formatUsdWhole} formatTime={formatTimestamp} seriesLabel={`Recorded synthetic ${trace.mode} equity`} /></div>
      <details className="m-data-disclosure"><summary>Read the reached candles as a table</summary><div className="m-data-scroll" tabIndex={0} role="region" aria-label="Reached synthetic candles"><table><caption className="sr-only">Synthetic candles reached by the replay, with recorded account equity. Prices in USD.</caption><thead><tr><th scope="col">Time (UTC)</th><th scope="col">Close</th><th scope="col">Equity</th></tr></thead><tbody>{trace.frames.filter((entry) => entry.index >= scenario.start && entry.index <= cursor).map((entry) => <tr key={entry.index}><th scope="row">{formatTimestamp(entry.ts)}</th><td>{formatPrice(entry.candle.c)}</td><td>{formatUsd(entry.account.equity_usd)}</td></tr>)}</tbody></table></div></details>
      <p className="m-demo-note">Illustrative synthetic recording, not market performance. {trace.provenance}. Account model: {trace.mode}{trace.mode === "synthetic margin" ? ` with a configured ${trace.maxLeverage}× leverage cap` : ""}. The trace has five trades, below the engine’s 30-trade low-confidence threshold. Fixture parameters demonstrate events and are not a recommended risk profile.</p>
    </div>
  </div>;
}
