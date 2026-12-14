import "server-only";

import { readFile } from "node:fs/promises";
import path from "node:path";
import { cache } from "react";

import { ReplayDescriptorSchema, ReplayFramesResponseSchema } from "@/lib/contract/replay";
import { TradeSchema } from "@/lib/contract/result";

import type { DemoTrace, DemoTraceId, MarketingDemo } from "./demo";

const TRACE_FILES: Readonly<Record<DemoTraceId, string>> = {
  spot: "run-replay-spot",
  margin: "run-replay-margin",
};

async function loadTrace(traceId: DemoTraceId, frameLimit: number): Promise<DemoTrace> {
  const directory = path.join(process.cwd(), "fixtures/replay/v1", TRACE_FILES[traceId]);
  const [descriptorText, chunkText] = await Promise.all([
    readFile(path.join(directory, "descriptor.json"), "utf8"),
    readFile(path.join(directory, "chunk-0.json"), "utf8"),
  ]);
  const descriptor = ReplayDescriptorSchema.parse(JSON.parse(descriptorText));
  const chunk = ReplayFramesResponseSchema.parse(JSON.parse(chunkText));
  if (descriptor.status !== "ready" || descriptor.data_origin !== "synthetic" || chunk.run_id !== descriptor.run_id) {
    throw new Error(`The ${traceId} marketing trace is not an admitted synthetic recording.`);
  }

  const frames = chunk.frames.filter((frame) => frame.frame_index < frameLimit).map((frame) => {
    const candle = frame.active_candles[0]?.candle;
    if (candle === undefined) throw new Error(`The ${traceId} marketing trace is missing a candle.`);
    return { index: frame.frame_index, ts: frame.ts, candle, account: frame.account,
      position: frame.positions[0] ?? null, indicators: frame.indicator_values };
  });
  const events = chunk.events.filter((event) => event.frame_index < frameLimit &&
    ["entry", "exit", "stopUpdated", "pending"].includes(event.kind));
  return {
    mode: descriptor.risk_config.market_mode === "margin" ? "synthetic margin" : "spot",
    maxLeverage: descriptor.risk_config.max_leverage,
    provenance: `Recorded engine fixture · ${descriptor.pools[0]?.pool_id ?? traceId} · engine ${descriptor.engine_version}`,
    frames,
    events: events.map((event) => ({ id: event.id, index: event.frame_index, ts: event.ts,
      kind: event.kind, detail: event.detail, price: event.price, pnl: event.pnl_usd })),
    trades: events.filter((event) => event.kind === "exit").map((event) => TradeSchema.parse(event.evidence.trade)),
  };
}

export const getMarketingDemo = cache(async (): Promise<MarketingDemo> => {
  // Only a committed synthetic recording is admitted. Never read the operator's
  // cache or ask a provider to populate a public marketing demonstration.
  return {
    traces: {
      spot: await loadTrace("spot", 159),
      margin: await loadTrace("margin", 103),
    },
  };
});
