import type { ReplayAccount, ReplayCandle, ReplayIndicatorValue, ReplayPosition } from "@/lib/contract/replay";
import type { Trade } from "@/lib/contract/result";

export interface DemoFrame {
  index: number;
  ts: number;
  candle: ReplayCandle;
  account: ReplayAccount;
  position: ReplayPosition | null;
  indicators: readonly ReplayIndicatorValue[];
}

export interface DemoEvent {
  id: string;
  index: number;
  ts: number;
  kind: string;
  detail: string;
  price: number | null;
  pnl: number | null;
}

export type DemoTraceId = "spot" | "margin";

export interface DemoTrace {
  mode: "spot" | "synthetic margin";
  maxLeverage: number;
  provenance: string;
  frames: readonly DemoFrame[];
  events: readonly DemoEvent[];
  trades: readonly Trade[];
}

export interface MarketingDemo {
  traces: Readonly<Record<DemoTraceId, DemoTrace>>;
}

export interface DemoScenario {
  id: "stop-loss" | "trailing-stop" | "take-profit";
  label: string;
  trace: DemoTraceId;
  start: number;
  end: number;
}

export const DEMO_SCENARIOS = [
  { id: "trailing-stop", label: "Trailing stop · profit protected", trace: "margin", start: 60, end: 102 },
  { id: "stop-loss", label: "Stop-loss hit · loss", trace: "spot", start: 52, end: 64 },
  { id: "take-profit", label: "Take-profit · gain", trace: "spot", start: 136, end: 152 },
] as const satisfies readonly DemoScenario[];

export function demoFrameAt(trace: DemoTrace, cursor: number): DemoFrame | null {
  if (!Number.isFinite(cursor)) return null;
  return trace.frames[Math.max(0, Math.min(trace.frames.length - 1, Math.floor(cursor)))] ?? null;
}

export function reachedDemoEvents(trace: DemoTrace, cursor: number): readonly DemoEvent[] {
  return trace.events.filter((event) => event.index <= cursor);
}

export function demoEventTitle(event: DemoEvent | undefined): string {
  if (event === undefined) return "Waiting for an entry";
  if (event.kind === "entry") return "Long entry filled";
  if (event.kind === "stopUpdated") return "Trailing stop updated";
  if (event.kind === "exit") {
    if (event.detail === "stopLoss") return "Stop-loss exit";
    if (event.detail === "trailingStop") return "Trailing stop · profit protected";
    if (event.detail === "takeProfit") return "Take-profit exit";
    return "Position closed";
  }
  return "Signal queued for next open";
}
