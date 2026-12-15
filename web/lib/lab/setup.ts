import type { CreateRunRequest, RiskPreset, Strategy } from "@/lib/contract";
import type { DatasetPreview } from "@/lib/contract/dataset";
import type { Condition, Operand, TargetStop } from "@/lib/contract/strategy";
import { DEFAULT_BUILDER, minimumBuilderBars, OPERATOR_LABELS, type BuilderConfig } from "@/lib/strategy-builder";
import { historyBlocker, type DatasetSelection } from "./readiness";
import { buildRequest, DEFAULT_TICKET } from "./ticket";

export const STARTERS = [
  { id: "ema", name: "EMA crossover", description: "Enter when the 20-period moving average crosses above the 50. Exit on a cross below." },
  { id: "rsi", name: "RSI recovery", description: "Enter when RSI (14) crosses above 30. Exit when RSI is above 70." },
] as const;
export type Starter = (typeof STARTERS)[number]["id"];

export function starterConfig(id: Starter, poolId: string, timeframe: BuilderConfig["timeframe"]): BuilderConfig {
  const base = structuredClone(DEFAULT_BUILDER);
  const [ema, rsi, atr] = base.indicators;
  const crossover = id === "ema";
  return {
    ...base, name: STARTERS.find(item => item.id === id)!.name, pool_id: poolId, timeframe,
    indicators: crossover ? [ema!, { ...ema!, id: "ema-2", period: 50 }, atr!] : [rsi!, atr!],
    entry: [{ ...base.entry[0]!, left: crossover ? "ema-1" : "rsi-1", right: crossover ? "ema-2" : "number", value: crossover ? 0 : 30 }],
    exit: crossover ? [{ ...base.exit[0]!, left: "ema-1", op: "crossesBelow", right: "ema-2" }] : base.exit,
    short_entry: crossover ? base.short_entry : [{ ...base.short_entry[0]!, left: "rsi-1", right: "number", value: 70 }],
  };
}

function operand(value: Operand | null | undefined, interval: string): string {
  if (value == null) return "Unavailable";
  if (typeof value === "number") return String(value);
  if ("price" in value) return `Candle ${value.price}`;
  const { ind, component, tf, period, ...rest } = value;
  const params = Object.entries(rest).filter(([, number]) => number != null).map(([key, number]) => `${key} ${number}`);
  return [ind.toUpperCase(), period, ...params, component, tf ?? interval].filter(item => item != null).join(" ");
}

export function describeCondition(rule: Condition | null | undefined, interval: string): string {
  if (!rule) return "No signal configured";
  if (rule.not) return `NOT (${describeCondition(rule.not, interval)})`;
  const group = rule.all ?? rule.any;
  if (group) {
    const text = group.map(item => describeCondition(item, interval)).join(rule.all ? " AND " : " OR ");
    return group.length > 1 ? `(${text})` : text;
  }
  if (!rule.op) return "Unavailable";
  const comparison = rule.op === "between" ? "between" : OPERATOR_LABELS[rule.op].toLowerCase();
  const upper = rule.op === "between" ? ` and ${operand(rule.upper, interval)}` : "";
  return `${operand(rule.left, interval)} ${comparison} ${operand(rule.right, interval)}${upper}${rule.lag ? ` (lag: ${rule.lag} bars)` : ""}`;
}

export function distanceLabel(stop: TargetStop | null | undefined): string {
  if (!stop) return "Off";
  if (stop.type === "percent") return `${stop.pct}%`;
  if (stop.type === "rMultiple") return `${stop.r}× initial risk`;
  return `${stop.mult}× ATR ${stop.period} · ${stop.tf}`;
}

export function researchRequest(config: BuilderConfig, document: Strategy, presets: RiskPreset[],
  selection: DatasetSelection, preview: DatasetPreview): CreateRunRequest {
  if (!presets[0]) throw new Error("Risk settings are unavailable. Reload the workspace before running.");
  if (selection.timeframe !== document.baseTimeframe) throw new Error("Validate the strategy’s execution interval first.");
  const reason = historyBlocker(preview, selection, minimumBuilderBars(config, document));
  if (reason) throw new Error(reason);
  const ticket = { ...DEFAULT_TICKET, market: config.direction === "long" ? "spot" as const : "margin" as const,
    direction: config.direction, leverage: 1, riskPct: config.risk_pct, maxPositions: config.max_positions,
    dailyLossPct: presets[0].config.daily_loss_limit_pct, maxDrawdownPct: presets[0].config.max_drawdown_pct };
  const request = buildRequest(ticket, presets, selection.poolId, undefined, document);
  const isAsset = selection.poolId.startsWith("coin:");
  return { ...request, initial_equity_usd: config.initial_capital,
    costs: { ...request.costs!, fee_bps: config.fee_bps, base_slippage_bps: config.slippage_bps,
      // Asset reference candles carry no volume or pool depth to model. The
      // review step states this; the run sends exactly that model.
      ...(isAsset ? { slippage_model: "referencePrice" as const, network_fee_usd: 0 } : {}) },
    dataset: { start: selection.start, end: selection.end, fingerprint: preview.dataset.fingerprint, allow_partial: false } };
}
