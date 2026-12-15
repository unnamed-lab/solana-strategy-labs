import type { ReplayEvent, ReplayIndicatorValue } from "@/lib/contract/replay";
import { formatPrice, humanise } from "@/lib/format";

import { replayText } from "./text";

export interface ReplayEvidenceIndex {
  readonly eventsById: ReadonlyMap<string, ReplayEvent>;
  readonly eventsBySeq: ReadonlyMap<number, ReplayEvent>;
  readonly eventsByPositionId: ReadonlyMap<string, readonly ReplayEvent[]>;
  readonly pendingBySignalSeq: ReadonlyMap<number, readonly ReplayEvent[]>;
  readonly entries: readonly ReplayEvent[];
}

export interface ReachedTradeLifecycle {
  readonly positionId: string;
  readonly entryEvent: ReplayEvent;
  readonly exitEvent?: ReplayEvent;
  readonly events: readonly ReplayEvent[];
}

export function tradeDiagnostics(events: readonly ReplayEvent[], endSeq: number): {
  evaluated: number; generated: number; entries: number; exits: Map<string, number>; rejected: Map<string, number>;
} {
  const counts = { evaluated: 0, generated: 0, entries: 0, exits: new Map<string, number>(), rejected: new Map<string, number>() };
  for (const event of events) {
    if (event.seq >= endSeq) break;
    if (event.kind === "signal" && ["true", "false", "undefined"].includes(String(event.evidence.status))) counts.evaluated++;
    if (event.kind === "signal" && event.evidence.status === "true") counts.generated++;
    if (event.kind === "entry") counts.entries++;
    if (event.kind === "exit" || event.kind === "liquidation") counts.exits.set(event.detail, (counts.exits.get(event.detail) ?? 0) + 1);
    if (event.kind === "riskRejected" && event.evidence.status !== "notEvaluated" && event.position_id === null) {
      counts.rejected.set(event.detail, (counts.rejected.get(event.detail) ?? 0) + 1);
    }
  }
  return counts;
}

function record(value: unknown): Readonly<Record<string, unknown>> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Readonly<Record<string, unknown>> : null;
}

function signalSequence(event: ReplayEvent): number | null {
  const seq = record(event.evidence.signal)?.seq;
  return typeof seq === "number" && Number.isSafeInteger(seq) && seq >= 0 ? seq : null;
}

function append<K>(map: Map<K, ReplayEvent[]>, key: K, event: ReplayEvent): void {
  const group = map.get(key);
  if (group === undefined) map.set(key, [event]);
  else group.push(event);
}

/** Index immutable recorder facts once; IDs remain opaque source-bound strings. */
export function buildReplayEvidenceIndex(events: readonly ReplayEvent[]): ReplayEvidenceIndex {
  const eventsById = new Map<string, ReplayEvent>();
  const eventsBySeq = new Map<number, ReplayEvent>();
  const eventsByPositionId = new Map<string, ReplayEvent[]>();
  const pendingBySignalSeq = new Map<number, ReplayEvent[]>();
  const entries: ReplayEvent[] = [];
  for (const event of [...events].sort((left, right) => left.seq - right.seq)) {
    if (eventsById.has(event.id) || eventsBySeq.has(event.seq)) {
      throw new Error("Replay evidence contains a duplicate event ID or sequence.");
    }
    eventsById.set(event.id, event);
    eventsBySeq.set(event.seq, event);
    if (event.position_id !== null) append(eventsByPositionId, event.position_id, event);
    if (event.kind === "entry" && event.position_id !== null) entries.push(event);
    const seq = signalSequence(event);
    if (event.kind === "pending" && seq !== null) append(pendingBySignalSeq, seq, event);
  }
  return { eventsById, eventsBySeq, eventsByPositionId, pendingBySignalSeq, entries };
}

/** endSeq is exclusive, matching a recorded frame's event_end. */
export function reachedTradeLifecycles(index: ReplayEvidenceIndex, endSeq: number): ReachedTradeLifecycle[] {
  if (!Number.isFinite(endSeq) || endSeq <= 0) return [];
  const lifecycles: ReachedTradeLifecycle[] = [];
  for (const entryEvent of index.entries) {
    if (entryEvent.seq >= endSeq) break;
    const positionId = entryEvent.position_id;
    if (positionId === null) continue;
    const reached = (index.eventsByPositionId.get(positionId) ?? []).filter((event) => event.seq < endSeq);
    const related = new Map(reached.map((event) => [event.seq, event]));
    for (const event of reached) {
      const seq = signalSequence(event);
      if (seq === null || seq >= event.seq) continue;
      const signal = index.eventsBySeq.get(seq);
      if (signal?.kind !== "signal") continue;
      related.set(signal.seq, signal);
      for (const pending of index.pendingBySignalSeq.get(seq) ?? []) {
        if (pending.seq < endSeq && pending.seq > seq && pending.seq < event.seq) {
          related.set(pending.seq, pending);
        }
      }
    }
    const events = [...related.values()].sort((left, right) => left.seq - right.seq);
    const exitEvent = reached.find((event) => event.kind === "exit" || event.kind === "liquidation");
    lifecycles.push({ positionId, entryEvent, ...(exitEvent === undefined ? {} : { exitEvent }), events });
  }
  return lifecycles;
}

export type RecordedRuleStatus = "true" | "false" | "undefined" | "notEvaluated" | "unavailable";

export interface RecordedOperandSummary {
  readonly phase: string;
  readonly role: string;
  readonly label: string;
  readonly status: string;
  readonly value: number | null;
}

export interface RecordedRuleSummary {
  readonly path: string;
  readonly operator: string;
  readonly status: RecordedRuleStatus;
  readonly reason: string | null;
  readonly lag: number | null;
  readonly operands: readonly RecordedOperandSummary[];
}

const INDICATOR_NAMES: Readonly<Record<string, string>> = {
  sma: "Simple moving average", ema: "Exponential moving average",
  rsi: "Relative strength index", atr: "Average true range",
  macd: "Moving average convergence divergence", bbands: "Bollinger bands",
  stoch: "Stochastic oscillator", volSma: "Volume moving average", vol_sma: "Volume moving average",
  donchian: "Donchian channel", returns: "Price returns", ema_cross: "Exponential moving average cross",
  ema_slope: "Exponential moving average slope", adx: "Average directional index",
  bollinger_pos: "Bollinger band position", volume_spike: "Volume spike",
};

const PARAMETER_NAMES: Readonly<Record<string, string>> = {
  period: "period", fast: "fast period", slow: "slow period", signal: "signal period",
  mult: "multiplier", stddev: "standard deviations", k: "%K period", d: "%D period",
  smooth: "smoothing", n: "lookback", fast_period: "fast period", slow_period: "slow period",
  signal_period: "signal period", k_period: "%K period", d_period: "%D period",
};

const OPERATOR_NAMES: Readonly<Record<string, string>> = {
  ">": "is greater than", "<": "is less than", ">=": "is at least", "<=": "is at most",
  crossesAbove: "crosses above", crossesBelow: "crosses below", between: "is between",
};

function text(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? replayText(value, 500) : null;
}

function valueLabel(value: unknown): string {
  if (typeof value === "number") return String(value);
  if (typeof value === "string") return replayText(value, 80);
  if (typeof value === "boolean") return value ? "yes" : "no";
  return "unavailable";
}

function indicatorName(name: string, parameters: Readonly<Record<string, unknown>>): string {
  const label = INDICATOR_NAMES[name] ?? humanise(replayText(name));
  const params = Object.entries(parameters).map(([key, value]) => `${PARAMETER_NAMES[key] ?? humanise(replayText(key))} ${valueLabel(value)}`);
  return params.length === 0 ? label : `${label} (${params.join(", ")})`;
}

export function replayIndicatorLabel(indicator: ReplayIndicatorValue): string {
  const component = indicator.component === null || indicator.component === "value" ? "" : ` · ${humanise(replayText(indicator.component))}`;
  return `${indicatorName(indicator.name, indicator.parameters)} · ${replayText(indicator.tf)}${component}`;
}

function operandLabel(definition: unknown, source: unknown): string {
  if (typeof definition === "number") return `Constant ${formatPrice(definition)}`;
  const operand = record(definition);
  if (operand === null) return "Operand unavailable";
  const timeframe = text(operand.tf) ?? text(record(source)?.tf);
  const suffix = timeframe === null ? "" : ` · ${timeframe}`;
  if (typeof operand.price === "string") return `${humanise(replayText(operand.price))}${suffix}`;
  if (typeof operand.ind !== "string") return "Operand unavailable";
  const parameters = { ...(record(operand.params) ?? {}) };
  for (const [key, value] of Object.entries(operand)) {
    if (!["ind", "tf", "component", "params"].includes(key)) parameters[key] = value;
  }
  const component = text(operand.component);
  return `${indicatorName(operand.ind, parameters)}${suffix}${component === null || component === "value" ? "" : ` · ${humanise(component)}`}`;
}

export function recordedRuleStatus(value: unknown): RecordedRuleStatus {
  return value === "true" || value === "false" || value === "undefined" || value === "notEvaluated" ? value : "unavailable";
}

export function recordedDecisionReason(event: ReplayEvent): string {
  return text(event.evidence.reason) ?? "Decision reason unavailable";
}

/** Preserve the difference between a candle's open coordinate and a close decision. */
export function recordedEventTime(event: ReplayEvent): { timestamp: number; label: string } {
  const known = event.evidence.known_at_ts;
  if (typeof known === "number" && Number.isFinite(known)) return { timestamp: known, label: "Known at" };
  const pending = event.kind === "pending" ? record(event.evidence.signal)?.known_at_ts : null;
  if (typeof pending === "number" && Number.isFinite(pending)) return { timestamp: pending, label: "Known at" };
  return { timestamp: event.ts, label: ["entry", "exit", "liquidation"].includes(event.kind) ? "Fill candle" : "Candle open" };
}

/** Summarise only recorder operands, never chart overlays or inferred conditions. */
export function summariseRecordedRules(event: ReplayEvent): readonly RecordedRuleSummary[] {
  if (!Array.isArray(event.evidence.rules)) return [];
  return event.evidence.rules.flatMap((value) => {
    const rule = record(value);
    if (rule === null) return [];
    const operands = Array.isArray(rule.operands) ? rule.operands.flatMap((raw) => {
      const operand = record(raw);
      if (operand === null) return [];
      return [{
        phase: text(operand.phase) ?? "unavailable", role: text(operand.role) ?? "operand",
        label: operandLabel(operand.definition, operand.source),
        status: text(operand.status) ?? "unavailable",
        value: typeof operand.value === "number" && Number.isFinite(operand.value) ? operand.value : null,
      }];
    }) : [];
    return [{
      path: text(rule.path) ?? "Recorded rule", operator: OPERATOR_NAMES[String(rule.op)] ?? text(rule.op) ?? "Operator unavailable",
      status: recordedRuleStatus(rule.status), reason: text(rule.reason),
      lag: typeof rule.lag === "number" && Number.isFinite(rule.lag) ? rule.lag : null, operands,
    }];
  });
}
