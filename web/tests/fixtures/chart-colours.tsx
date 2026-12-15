"use client";

import { useMemo, useState } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { ReplayChart } from "@/components/replay/replay-chart";
import { indicatorSeriesStyle } from "@/lib/charts/series-style";
import { RunManifestSchema } from "@/lib/contract/manifest";
import { StrategySchema } from "@/lib/contract/strategy";
import type { ReplayData } from "@/lib/contract/replay";
import { buildIndicatorGroups, studyRequest } from "@/lib/indicators/build";

import syntheticRun from "../../fixtures/run-synthetic.json";

// Synthetic display fixtures only, never research evidence or backtest results.
const candles = Array.from({ length: 100 }, (_, index) => {
  const c = 100 + index / 8 + Math.sin(index / 4) * 4;
  return { ts: 1788220800 + index * 900, o: c - Math.cos(index), h: c + 2, l: c - 2, c, v: 1000, flags: 0 };
});
const studies = [studyRequest("ema", { period: 20 }, "15m"), studyRequest("ema", { period: 50 }, "15m"),
  studyRequest("bbands", { period: 20 }, "15m"), studyRequest("rsi", {}, "15m"), studyRequest("stoch", {}, "15m")];
const manifest = RunManifestSchema.parse(syntheticRun.manifest);
const groups = buildIndicatorGroups({ base: candles, display: candles, baseSeconds: 900, displaySeconds: 900, requests: [], studies });
export const colourReplayFixture: ReplayData = {
  descriptor: {
    schema: "replay/v1", run_id: "synthetic-colour-verification", status: "ready", reason: null,
    artifact_hash: "a".repeat(64), manifest_hash: "b".repeat(64), result_hash: "c".repeat(64),
    engine_version: "synthetic-test", recorder_version: "1.0.0", trace_origin: "recorded", data_origin: "synthetic",
    base_timeframe: "15m", initial_equity_usd: 10000, frame_count: candles.length, event_count: 0,
    pools: [{ pool_id: "synthetic", label: "Synthetic chart verification" }], chunks: [], code_commit: null,
    code_dirty: true, candle_hashes: {}, source_binding: null, indicators: [], trace_metadata: {},
    strategy: StrategySchema.parse(JSON.parse(manifest.strategy)), risk_config: manifest.risk_config,
    cost_model: manifest.cost_model, final_metrics: {},
    effective_input: { window_start: candles[0]!.ts, window_end: null, candle_count: candles.length, pools: [] },
  },
  events: [],
  frames: candles.map((candle, index) => ({
    frame_index: index, ts: candle.ts, close_ts: candle.ts + 900,
    active_candles: [{ pool_id: "synthetic", index, candle }],
    account: { cash_usd: 10000, position_usd: 0, equity_usd: 10000, realised_pnl_usd: 0, unrealised_pnl_usd: 0,
      return_fraction: 0, drawdown_fraction: 0, max_drawdown_fraction: 0, fees_usd: 0, slippage_usd: 0,
      financing_usd: 0, completed_trades: 0, wins: 0, losses: 0, liquidations: 0, risk_state: "ACTIVE" },
    positions: [], pending_signals: [], event_start: 0, event_end: 0,
    indicator_values: groups.flatMap((group) => group.lines.map((line) => ({
      pool_id: "synthetic", key: line.id, name: group.meta.name, tf: "15m",
      component: line.identity?.component ?? "value", parameters: line.identity?.parameters as Record<string, number>,
      value: line.history.find((point) => point.ts === candle.ts)?.value ?? null, known_at_ts: candle.ts + 900,
    }))),
  })),
};

export function ChartColourFixture(): React.JSX.Element {
  const [light, setLight] = useState(false);
  const [reversed, setReversed] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [fill, setFill] = useState(false);
  const [hour, setHour] = useState(false);
  const [cursor, setCursor] = useState(99);
  const [empty, setEmpty] = useState(false);
  const selected = useMemo(() => {
    const selection = hidden ? studies.slice(1) : studies;
    return buildIndicatorGroups({ base: candles, display: candles, baseSeconds: 900, displaySeconds: 900,
      requests: [], studies: reversed ? [...selection].reverse() : selection });
  }, [hidden, reversed]);
  const style = light ? { "--surface": "#ffffff", "--surface-2": "#f8fafc", "--text": "#182b21", "--muted": "#405c4c", color: "#182b21", backgroundColor: "#ffffff" }
    : { "--surface": "#071a12", color: "#eaf2ec", backgroundColor: "#071a12" };
  const control = "min-h-11 rounded-input border border-line-strong px-3 focus-visible:ring-2 focus-visible:ring-accent";
  return <section style={style} className="min-w-0 p-4">
    <h1>Synthetic chart colour verification</h1>
    <p>Simulation only. Synthetic display fixtures, not market or backtest evidence.</p>
    <div className="my-4 flex flex-wrap gap-2">
      <button className={control} onClick={() => setLight((value) => !value)}>Toggle light surface</button>
      <button className={control} onClick={() => setReversed((value) => !value)}>Reverse indicators</button>
      <button className={control} onClick={() => setHidden((value) => !value)}>Toggle EMA 20</button>
      <button className={control} onClick={() => setFill((value) => !value)}>Toggle band fill</button>
      <button className={control} onClick={() => setHour((value) => !value)}>Toggle chart frame</button>
      <button className={control} onClick={() => setCursor((value) => value === 99 ? 50 : 99)}>Rewind replay</button>
      <button className={control} onClick={() => setEmpty((value) => !value)}>Toggle empty chart</button>
    </div>
    <h2>Shared price chart</h2>
    <PriceChart candles={empty ? [] : candles} groups={empty ? [] : selected} bucketSeconds={900} frameKey={hour ? "synthetic:1h" : "synthetic:15m"}
      trades={[]} liquidations={[]} showEvents={false} precision={2} label="Synthetic" timeframeLabel="15m"
      loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={() => undefined} initialBars={60} bandFill={fill} hideManualTools />
    <h2>Recorded renderer</h2>
    <ReplayChart data={colourReplayFixture} cursor={cursor} poolId="synthetic" reducedMotion />
    <output aria-label="Expected series colours" className="sr-only">{JSON.stringify(selected.flatMap((group) => group.lines.map((line) => ({
      id: line.id, ...indicatorSeriesStyle(line.identity!, light ? "light" : "dark"),
    }))))}</output>
  </section>;
}
