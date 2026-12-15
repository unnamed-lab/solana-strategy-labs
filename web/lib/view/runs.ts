import { StrategySchema } from "@/lib/contract";
import type {
  CostModelDocument,
  PoolRow,
  RiskConfigDocument,
  RunEnvelope,
  RunSummary,
  SplitSegment,
  Strategy,
  Trade,
} from "@/lib/contract";

/*
 * The screens read a compact view of a run, never the raw envelope. A stored
 * run carries thousands of equity points and a full decision log; serialising
 * that into the browser would cost roughly a megabyte per screen. Everything
 * here is derived from the engine's own output, nothing is invented, and the
 * run id, result hash and engine version travel with it so a figure on screen
 * can always be traced back to a stored result.
 */

export interface TradeView {
  index: number;
  side: "long" | "short";
  entryTs: number;
  exitTs: number;
  entryPrice: number;
  exitPrice: number;
  pnl: number;
  notional: number;
  leverage: number | null;
  barsHeld: number;
  exitReason: string;
  fees: number;
  financing: number;
  returnFraction: number;
}

export interface SplitView {
  name: SplitSegment["name"];
  totalReturn: number;
  maxDrawdown: number;
  trades: number;
  winRate: number | null;
  profitFactor: number | null;
  bars: number;
  startTs: number;
  endTs: number;
}

export interface FundingView {
  ts: number;
  rate: number;
  intervalHours: number;
  payment: number;
  cumulative: number;
}

export interface LiquidationView {
  ts: number;
  price: number;
  reason: string;
  loss: number;
  equityAfter: number;
}

export interface StrategyRule {
  label: string;
  detail: string;
}

export interface StrategySpecView {
  name: string;
  version: string;
  baseTimeframe: string;
  entry: StrategyRule[];
  exit: StrategyRule[];
  stops: { label: string; value: string }[];
  sizing: { label: string; value: string }[];
  direction: string;
  raw: Record<string, unknown> | null;
}

export interface RiskEventView {
  ts: number;
  rule: string;
  severity: string;
  observed: number | string | null;
  limit: number | string | null;
  action: string;
  detail: string;
  stateAfter: string | null;
}

export interface RunView {
  id: string;
  code: string;
  strategyName: string;
  strategyVersion: string;
  strategyHash: string;
  direction: string;
  leverage: number;
  timeframe: string;
  poolId: string;
  poolLabel: string;
  poolOptions: { value: string; label: string }[];
  baseSymbol: string | null;
  quoteSymbol: string | null;
  dex: string | null;
  totalReturn: number;
  maxDrawdown: number;
  trades: number;
  winRate: number | null;
  profitFactor: number | null;
  endingEquity: number;
  methodology?: string;
  initialEquity: number;
  expectedPayoff: number | null;
  liquidations: number;
  netFunding: number;
  timeInMarket?: number;
  wins?: number;
  losses?: number;
  financing?: number;
  historyWindow?: { start: number; end: number };
  fees: number;
  slippage: number;
  status: "succeeded" | "failed" | "running" | "queued";
  createdAt: number;
  anchored: boolean;
  anchorSignature: string | null;
  resultHash: string;
  universeHash: string;
  universeId: string | null;
  engineVersion: string;
  outOfSampleReturn: number | null;
  bars: number;
  startTs: number | null;
  endTs: number | null;
  splits: SplitView[];
  equity: { ts: number; value: number }[];
  tradesPreview: TradeView[];
  /** Return fraction for every trade, including those beyond the preview. */
  tradeReturns: number[];
  funding: FundingView[];
  liquidationEvents: LiquidationView[];
  riskEvents: RiskEventView[];
  assumptions: { label: string; value: string }[];
  strategy: StrategySpecView;
  /** The stored strategy document, ready to submit again. Null if it cannot be parsed. */
  strategyDocument: Strategy | null;
  riskConfig: RiskConfigDocument;
  costModel: CostModelDocument;
  universeCounts: { pools: number; alive: number; dead: number } | null;
  allocatedPools: number;
}

function parseStrategyDocument(raw: string): Strategy | null {
  try {
    const parsed = StrategySchema.safeParse(JSON.parse(raw));
    return parsed.success ? parsed.data : null;
  } catch {
    return null;
  }
}

const SIDE_LABEL: Record<string, string> = { long: "Long", short: "Short" };

function operandLabel(value: unknown): string {
  if (value === null || value === undefined) return "n/a";
  if (typeof value === "number") return String(value);
  if (typeof value === "string") return value;
  if (typeof value !== "object") return String(value);

  const record = value as Record<string, unknown>;

  if (typeof record.price === "string") {
    return record.price === "close" ? "Close" : `Price ${String(record.price)}`;
  }

  if (typeof record.ind === "string") {
    const indicator = String(record.ind).toUpperCase();
    const parts: string[] = [];
    if (typeof record.period === "number") parts.push(String(record.period));
    if (typeof record.fast === "number") parts.push(String(record.fast));
    if (typeof record.slow === "number") parts.push(String(record.slow));
    if (typeof record.mult === "number") parts.push(`${record.mult}x`);
    if (typeof record.tf === "string") parts.push(`on ${String(record.tf)}`);
    return `${indicator}(${parts.join(", ")})`;
  }

  if (typeof record.period === "number" && typeof record.ind === "undefined") {
    return `${String(record.period)}`;
  }

  return "value";
}

const OPERATOR_LABEL: Record<string, string> = {
  ">": ">",
  "<": "<",
  ">=": "\u2265",
  "<=": "\u2264",
  crossesAbove: "crosses above",
  crossesBelow: "crosses below",
};

interface RuleNode {
  all?: unknown;
  any?: unknown;
  not?: unknown;
  left?: unknown;
  op?: unknown;
  right?: unknown;
  lower?: unknown;
  upper?: unknown;
  lag?: unknown;
}

function describeNode(node: unknown, depth = 0): string {
  if (node === null || node === undefined) return "";
  if (typeof node !== "object") return operandLabel(node);

  const record = node as RuleNode;

  const group = (key: "all" | "any", joiner: string) => {
    const list = record[key];
    if (!Array.isArray(list) || list.length === 0) return null;
    const parts = list.map((child) => describeNode(child, depth + 1)).filter(Boolean);
    if (parts.length === 0) return null;
    return parts.length === 1 ? (parts[0] ?? "") : parts.join(` ${joiner} `);
  };

  const anyOf = group("any", "or");
  if (anyOf !== null) return depth === 0 ? anyOf : `(${anyOf})`;

  const allOf = group("all", "and");
  if (allOf !== null) return depth === 0 ? allOf : `(${allOf})`;

  if (record.not !== null && record.not !== undefined) {
    return `not ${describeNode(record.not, depth + 1)}`;
  }

  if (record.left !== undefined && record.op !== undefined) {
    const left = operandLabel(record.left);
    const operator = OPERATOR_LABEL[String(record.op)] ?? String(record.op);
    if (record.op === "between") {
      return `${left} between ${operandLabel(record.lower)} and ${operandLabel(record.upper)}`;
    }
    return `${left} ${operator} ${operandLabel(record.right)}`;
  }

  return "";
}

function toRule(label: string, node: unknown): StrategyRule {
  const detail = describeNode(node);
  return { label, detail: detail === "" ? "No condition stored" : detail };
}

function parseStrategy(raw: unknown): StrategySpecView {
  const empty: StrategySpecView = {
    name: "Unnamed strategy",
    version: "0.0.0",
    baseTimeframe: "15m",
    entry: [],
    exit: [],
    stops: [],
    sizing: [],
    direction: "long",
    raw: null,
  };

  if (typeof raw !== "string" || raw.trim() === "") return empty;

  let parsed: Record<string, unknown>;
  try {
    const value: unknown = JSON.parse(raw);
    if (value === null || typeof value !== "object") return empty;
    parsed = value as Record<string, unknown>;
  } catch {
    return empty;
  }

  const entry: StrategyRule[] = [];
  if (parsed.entry) entry.push(toRule("Entry", parsed.entry));
  if (parsed.shortEntry) entry.push(toRule("Short entry", parsed.shortEntry));

  const exit: StrategyRule[] = [];
  if (parsed.exit) exit.push(toRule("Exit", parsed.exit));

  const stops: { label: string; value: string }[] = [];
  const stopsRaw = parsed.stops as Record<string, unknown> | null | undefined;
  if (stopsRaw && typeof stopsRaw === "object") {
    if (stopsRaw.stopLoss) {
      const sl = stopsRaw.stopLoss as Record<string, unknown>;
      const detail =
        sl.type === "atr"
          ? `${String(sl.mult ?? "")} x ATR(${String(sl.period ?? "")})`
          : sl.type === "percent"
            ? `${String(sl.pct ?? "")}% from entry`
            : describeNode(sl) || JSON.stringify(sl);
      stops.push({ label: "Stop loss", value: detail });
    }
    if (stopsRaw.takeProfit) {
      const tp = stopsRaw.takeProfit as Record<string, unknown>;
      const detail =
        tp.type === "rMultiple"
          ? `${String(tp.r ?? "")}R`
          : tp.type === "percent"
            ? `${String(tp.pct ?? "")}% from entry`
            : JSON.stringify(tp);
      stops.push({ label: "Take profit", value: detail });
    }
    if (stopsRaw.trailing) {
      stops.push({ label: "Trailing stop", value: JSON.stringify(stopsRaw.trailing) });
    }
    if (typeof stopsRaw.maxHoldBars === "number") {
      stops.push({ label: "Max hold", value: `${stopsRaw.maxHoldBars} bars` });
    }
  }

  const sizing: { label: string; value: string }[] = [];
  const sizingRaw = parsed.sizing as Record<string, unknown> | null | undefined;
  if (sizingRaw && typeof sizingRaw === "object") {
    if (typeof sizingRaw.pct === "number") {
      sizing.push({ label: "Risk per trade", value: `${sizingRaw.pct.toFixed(1)}%` });
    }
    if (typeof sizingRaw.usd === "number") {
      sizing.push({ label: "Fixed notional", value: `$${sizingRaw.usd.toLocaleString("en-GB")}` });
    }
    if (typeof sizingRaw.type === "string") {
      sizing.push({ label: "Sizing method", value: String(sizingRaw.type) });
    }
  }

  const direction =
    parsed.shortEntry && parsed.entry ? "both" : parsed.shortEntry ? "short" : "long";

  return {
    name: typeof parsed.name === "string" ? parsed.name : empty.name,
    version: typeof parsed.version === "string" ? parsed.version : empty.version,
    baseTimeframe:
      typeof parsed.baseTimeframe === "string" ? parsed.baseTimeframe : empty.baseTimeframe,
    entry,
    exit,
    stops,
    sizing,
    direction,
    raw: parsed,
  };
}

function downsample<T>(items: readonly T[], maxPoints: number): T[] {
  if (items.length <= maxPoints) return [...items];
  const step = (items.length - 1) / (maxPoints - 1);
  const out: T[] = [];
  for (let i = 0; i < maxPoints; i += 1) {
    const item = items[Math.round(i * step)];
    if (item !== undefined) out.push(item);
  }
  return out;
}

function toTradeView(trade: Trade, index: number): TradeView {
  return {
    index: index + 1,
    side: trade.side,
    entryTs: trade.entry_ts,
    exitTs: trade.exit_ts,
    entryPrice: trade.entry_price,
    exitPrice: trade.exit_price,
    pnl: trade.pnl_usd,
    notional: trade.entry_notional_usd,
    leverage: trade.leverage ?? null,
    barsHeld: trade.bars_held,
    exitReason: trade.exit_reason,
    fees: trade.fees_usd,
    financing: trade.financing_usd,
    returnFraction:
      trade.entry_notional_usd === 0 ? 0 : trade.pnl_usd / trade.entry_notional_usd,
  };
}

export interface BuildContext {
  run: RunEnvelope;
  summary?: RunSummary;
  pools: ReadonlyMap<string, PoolRow>;
  riskEvents?: readonly RunView["riskEvents"][number][];
  code: string;
}

export function buildRunView({
  run,
  summary,
  pools,
  riskEvents = [],
  code,
}: BuildContext): RunView {
  const { manifest, result } = run;
  const metrics = result.metrics;
  const pool = pools.get(result.pool_id);
  const strategy = parseStrategy(manifest.strategy);

  const fundingTotal = (result.funding_accruals ?? []).reduce(
    (total, accrual) => total + accrual.payment_usd,
    0,
  );

  const allocatedPools = manifest.allocation.pool_ids.length;
  const costModel = manifest.cost_model;

  const assumptions: { label: string; value: string }[] = [
    { label: "Engine version", value: result.engine_version },
    { label: "Fee per side", value: `${String(costModel.fee_bps)} bps` },
    { label: "Network fee", value: `$${String(costModel.network_fee_usd)} per fill` },
    { label: "Slippage model", value: costModel.slippage_model },
    { label: "Base timeframe", value: result.base_timeframe },
    { label: "Bars evaluated", value: String(result.bars) },
    {
      label: "Account model",
      value: manifest.risk_config.market_mode === "margin" ? "Margin, simulated" : "Spot, simulated",
    },
    {
      label: "Max leverage",
      value: `${String(manifest.risk_config.max_leverage)}x`,
    },
    {
      label: "Split",
      value: `train ${String(manifest.validation.splits.trainPct)}% / validation ${String(
        manifest.validation.splits.validationPct,
      )}% / out of sample ${String(manifest.validation.splits.outOfSamplePct)}%`,
    },
  ];

  return {
    id: run.run_id,
    code,
    strategyName: summary?.strategy_name ?? strategy.name,
    strategyVersion: summary?.strategy_version ?? strategy.version,
    strategyHash: manifest.strategy_hash,
    direction: summary?.direction ?? strategy.direction,
    leverage: summary?.leverage ?? 1,
    timeframe: result.base_timeframe,
    poolId: result.pool_id,
    poolLabel: pool?.name ?? `${result.pool_id.slice(0, 10)}\u2026`,
    poolOptions: manifest.allocation.pool_ids.map((poolId) => {
      const allocated = pools.get(poolId);
      const label = allocated?.name ?? poolId;
      return { value: poolId, label: allocated?.dex ? `${label} · ${allocated.dex}` : label };
    }),
    baseSymbol: pool?.base_symbol ?? null,
    quoteSymbol: pool?.quote_symbol ?? null,
    dex: pool?.dex ?? null,
    totalReturn: metrics.total_return,
    maxDrawdown: metrics.max_drawdown_fraction,
    trades: metrics.trade_count,
    winRate: metrics.win_rate,
    profitFactor: metrics.profit_factor,
    endingEquity: metrics.final_equity_usd,
    methodology: manifest.validation.execution_model && result.terminal
      ? `Engine ${manifest.engine_version} · Prior interval capacity. Last-close marks include ${result.open_positions?.length ?? 0} open positions. ${result.terminal.reduce((n, end) => n + end.unfilled_exits, 0)} unexecutable exits.`
      : `Engine ${manifest.engine_version} · Legacy fills and terminal assumptions. Rerun the saved strategy to compare.`,
    initialEquity: result.initial_equity_usd,
    expectedPayoff: metrics.expected_payoff_usd,
    liquidations: metrics.liquidation_count ?? (result.liquidations ?? []).length,
    netFunding: fundingTotal,
    timeInMarket: metrics.time_in_market,
    wins: metrics.winning_trades,
    losses: metrics.losing_trades,
    financing: metrics.financing_usd,
    historyWindow: Object.values(manifest.validation.datasets ?? {}).length === 1 ? {
      start: Object.values(manifest.validation.datasets!)[0]!.requested_start,
      end: Object.values(manifest.validation.datasets!)[0]!.requested_end,
    } : undefined,
    fees: metrics.fees_usd,
    slippage: metrics.slippage_usd,
    status:
      summary?.status === "failed"
        ? "failed"
        : summary?.status === "running"
          ? "running"
          : summary?.status === "queued"
            ? "queued"
            : "succeeded",
    createdAt: summary?.created_at ?? result.start_ts ?? 0,
    anchored: summary?.anchored ?? false,
    anchorSignature: summary?.anchor_signature ?? null,
    resultHash: result.result_hash,
    universeHash: manifest.universe_hash,
    universeId: summary?.universe_id ?? null,
    engineVersion: result.engine_version,
    outOfSampleReturn:
      summary?.out_of_sample_return ??
      result.splits.segments.find((segment) => segment.name === "outOfSample")?.total_return ??
      null,
    bars: result.bars,
    startTs: result.start_ts,
    endTs: result.end_ts,
    splits: result.splits.segments.map((segment) => ({
      name: segment.name,
      totalReturn: segment.total_return,
      maxDrawdown: segment.max_drawdown_fraction,
      trades: segment.trade_count,
      winRate: segment.win_rate,
      profitFactor: segment.profit_factor,
      bars: segment.bars,
      startTs: segment.start_ts,
      endTs: segment.end_ts,
    })),
    equity: downsample(result.equity, 180).map((point) => ({
      ts: point.ts,
      value: point.equity_usd,
    })),
    tradesPreview: result.trades.slice(0, 120).map(toTradeView),
    tradeReturns: result.trades.map((trade) =>
      trade.entry_notional_usd === 0 ? 0 : trade.pnl_usd / trade.entry_notional_usd,
    ),
    funding: (result.funding_accruals ?? []).map((accrual) => ({
      ts: accrual.ts,
      rate: accrual.rate,
      intervalHours: accrual.interval_hours,
      payment: accrual.payment_usd,
      cumulative: accrual.cumulative_usd,
    })),
    liquidationEvents: (result.liquidations ?? []).map((event) => ({
      ts: event.ts,
      price: event.price,
      reason: event.reason,
      loss: event.loss_usd,
      equityAfter: event.equity_after_usd,
    })),
    riskEvents: [...riskEvents],
    assumptions,
    strategy,
    strategyDocument: parseStrategyDocument(manifest.strategy),
    riskConfig: manifest.risk_config,
    costModel: manifest.cost_model,
    universeCounts: null,
    allocatedPools,
  };
}

export function sideLabel(side: string): string {
  return SIDE_LABEL[side] ?? side;
}

export interface Aggregate {
  total: number;
  completed: number;
  running: number;
  failed: number;
  best: number | null;
  worst: number | null;
  average: number | null;
  winRate: number | null;
  profitFactor: number | null;
  totalTrades: number;
  liquidations: number;
  netFunding: number;
  anchored: number;
}

export function aggregate(runs: readonly RunView[]): Aggregate {
  if (runs.length === 0) {
    return {
      total: 0,
      completed: 0,
      running: 0,
      failed: 0,
      best: null,
      worst: null,
      average: null,
      winRate: null,
      profitFactor: null,
      totalTrades: 0,
      liquidations: 0,
      netFunding: 0,
      anchored: 0,
    };
  }

  const returns = runs.map((run) => run.totalReturn);
  const winRates = runs.map((run) => run.winRate).filter((value): value is number => value !== null);
  const factors = runs
    .map((run) => run.profitFactor)
    .filter((value): value is number => value !== null && Number.isFinite(value));

  return {
    total: runs.length,
    completed: runs.filter((run) => run.status === "succeeded").length,
    running: runs.filter((run) => run.status === "running").length,
    failed: runs.filter((run) => run.status === "failed").length,
    best: Math.max(...returns),
    worst: Math.min(...returns),
    average: returns.reduce((a, b) => a + b, 0) / returns.length,
    winRate: winRates.length === 0 ? null : winRates.reduce((a, b) => a + b, 0) / winRates.length,
    profitFactor: factors.length === 0 ? null : factors.reduce((a, b) => a + b, 0) / factors.length,
    totalTrades: runs.reduce((total, run) => total + run.trades, 0),
    liquidations: runs.reduce((total, run) => total + run.liquidations, 0),
    netFunding: runs.reduce((total, run) => total + run.netFunding, 0),
    anchored: runs.filter((run) => run.anchored).length,
  };
}

const RETURN_BUCKETS: readonly { label: string; min: number; max: number }[] = [
  { label: "-50%", min: Number.NEGATIVE_INFINITY, max: -0.4 },
  { label: "-25%", min: -0.4, max: -0.2 },
  { label: "-10%", min: -0.2, max: -0.05 },
  { label: "0%", min: -0.05, max: 0.05 },
  { label: "+10%", min: 0.05, max: 0.15 },
  { label: "+25%", min: 0.15, max: 0.3 },
  { label: "+50%", min: 0.3, max: 0.6 },
  { label: "+100%", min: 0.6, max: Number.POSITIVE_INFINITY },
];

export function tradeReturnBuckets(
  runs: readonly RunView[],
): { label: string; value: number }[] {
  const counts = RETURN_BUCKETS.map((bucket) => ({ label: bucket.label, value: 0 }));
  for (const run of runs) {
    for (const returnFraction of run.tradeReturns) {
      const index = RETURN_BUCKETS.findIndex(
        (bucket) => returnFraction >= bucket.min && returnFraction < bucket.max,
      );
      const bucket = counts[index === -1 ? counts.length - 1 : index];
      if (bucket) bucket.value += 1;
    }
  }
  return counts;
}

export function equitySeriesFor(run: RunView): { ts: number; value: number }[] {
  if (run.equity.length > 0) return run.equity;
  return [
    { ts: run.startTs ?? 0, value: run.initialEquity },
    { ts: run.endTs ?? 1, value: run.endingEquity },
  ];
}

export function flatSeries(
  series: readonly { ts: number; value: number }[],
  value: number,
): { ts: number; value: number }[] {
  if (series.length === 0) return [];
  const first = series[0];
  const last = series[series.length - 1];
  if (!first || !last) return [];
  return [
    { ts: first.ts, value },
    { ts: last.ts, value },
  ];
}

/* --------------------------------------------------------------- grouping */

/** Stored runs grouped by the strategy document that produced them. */
export interface StrategyGroup {
  hash: string;
  name: string;
  version: string;
  timeframe: string;
  direction: string;
  leverage: number;
  runs: RunView[];
  latest: RunView;
  bestReturn: number;
  averageReturn: number;
  worstReturn: number;
  totalTrades: number;
  averageWinRate: number | null;
  anchors: number;
}

export function groupStrategies(runs: readonly RunView[]): StrategyGroup[] {
  const byHash = new Map<string, RunView[]>();
  for (const run of runs) {
    const bucket = byHash.get(run.strategyHash);
    if (bucket === undefined) byHash.set(run.strategyHash, [run]);
    else bucket.push(run);
  }

  const groups: StrategyGroup[] = [];
  for (const [hash, bucket] of byHash) {
    const latest = bucket[0];
    if (latest === undefined) continue;

    const returns = bucket.map((run) => run.totalReturn);
    const winRates = bucket
      .map((run) => run.winRate)
      .filter((value): value is number => value !== null);

    groups.push({
      hash,
      name: latest.strategyName,
      version: latest.strategyVersion,
      timeframe: latest.timeframe,
      direction: latest.direction,
      leverage: latest.leverage,
      runs: bucket,
      latest,
      bestReturn: Math.max(...returns),
      averageReturn: returns.reduce((a, b) => a + b, 0) / returns.length,
      worstReturn: Math.min(...returns),
      totalTrades: bucket.reduce((total, run) => total + run.trades, 0),
      averageWinRate:
        winRates.length === 0 ? null : winRates.reduce((a, b) => a + b, 0) / winRates.length,
      anchors: bucket.filter((run) => run.anchored).length,
    });
  }

  return groups.sort((a, b) => b.latest.createdAt - a.latest.createdAt);
}
