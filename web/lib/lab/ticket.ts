import type {
  CostModelDocument,
  CreateRunRequest,
  Direction,
  RiskConfigDocument,
  RiskPreset,
  Strategy,
} from "@/lib/contract";

/**
 * The ticket is the only place a user describes a run. Everything here is a
 * description of intent: the engine owns every number that comes back, and the
 * screen never recomputes a fill, a fee or a liquidation.
 */

export type MarketModel = "spot" | "margin";
export type TrendTimeframe = "15m" | "1h" | "4h";

export interface TicketState {
  name: string;
  market: MarketModel;
  direction: Direction;
  leverage: number;
  trendTimeframe: TrendTimeframe;
  fastPeriod: number;
  slowPeriod: number;
  exitLevel: number;
  atrMultiple: number;
  targetR: number;
  maxHoldBars: number;
  riskPct: number;
  maxPositions: number;
  dailyLossPct: number;
  maxDrawdownPct: number;
}

export const DEFAULT_TICKET: TicketState = {
  name: "EMA trend, ATR stop",
  market: "margin",
  direction: "long",
  leverage: 3,
  trendTimeframe: "1h",
  fastPeriod: 20,
  slowPeriod: 50,
  exitLevel: 65,
  atrMultiple: 2,
  targetR: 2,
  maxHoldBars: 96,
  riskPct: 1,
  maxPositions: 3,
  dailyLossPct: 3,
  maxDrawdownPct: 20,
};

/**
 * The charge model the ticket sends. It is displayed beside the run so the
 * reader sees the same numbers the engine was given, rather than a claim about
 * them. Dead-pool haircut stays at zero and is called out on the results.
 */
export const TICKET_COSTS: CostModelDocument = {
  fee_bps: 30,
  network_fee_usd: 0.02,
  slippage_model: "volumeParticipation",
  base_slippage_bps: 5,
  impact_bps: 100,
  max_participation: 0.05,
  liquidity_usd: null,
  dead_pool_haircut: 0,
};

export const LEVERAGE_PRESETS = [1, 2, 3, 5, 10, 20] as const;
export const LEVERAGE_CEILING = 40;
export const LEVERAGE_WARNING_ABOVE = 10;

export function clampLeverage(value: number): number {
  if (!Number.isFinite(value)) return DEFAULT_TICKET.leverage;
  return Math.min(LEVERAGE_CEILING, Math.max(1, Math.round(value)));
}

function emaCross(timeframe: TrendTimeframe, fast: number, slow: number, above: boolean): Strategy["entry"] {
  return {
    all: [
      {
        left: { ind: "ema", tf: timeframe, period: fast },
        op: above ? ">" : "<",
        right: { ind: "ema", tf: timeframe, period: slow },
      },
    ],
  };
}

export function buildStrategy(state: TicketState): Strategy {
  const needsShort = state.market === "margin" && state.direction !== "long";

  return {
    schema: "strategy/v1",
    name: state.name.trim() === "" ? "Untitled setup" : state.name.trim(),
    version: "1.0.0",
    baseTimeframe: "15m",
    entry: emaCross(state.trendTimeframe, state.fastPeriod, state.slowPeriod, true),
    shortEntry: needsShort
      ? emaCross(state.trendTimeframe, state.fastPeriod, state.slowPeriod, false)
      : null,
    exit: {
      any: [
        {
          left: { ind: "rsi", tf: "15m", period: 14 },
          op: ">",
          right: state.exitLevel,
        },
      ],
    },
    stops: {
      stopLoss: { type: "atr", tf: "15m", period: 14, mult: state.atrMultiple },
      takeProfit: { type: "rMultiple", r: state.targetR },
      trailing: null,
      maxHoldBars: state.maxHoldBars,
    },
    sizing: { type: "riskPct", pct: state.riskPct },
  };
}

/**
 * The presets are the backend's, so the ticket inherits limits it did not
 * invent. The leverage control only changes the numbers it owns.
 */
export function pickPreset(presets: readonly RiskPreset[], state: TicketState): RiskPreset {
  const byId = (id: string) => presets.find((preset) => preset.id === id);
  if (state.market === "spot") {
    return byId("conservative") ?? presets[0]!;
  }
  if (state.leverage >= 10) {
    return byId("aggressive-10x") ?? presets[1] ?? presets[0]!;
  }
  return byId("long-short-3x") ?? presets[1] ?? presets[0]!;
}

export function buildRiskConfig(base: RiskConfigDocument, state: TicketState): RiskConfigDocument {
  const spot = state.market === "spot";
  const leverage = spot ? 1 : clampLeverage(state.leverage);

  return {
    ...base,
    profile: `ticket-${spot ? "spot" : "margin"}-${leverage}x`,
    market_mode: spot ? "spot" : "margin",
    max_leverage: leverage,
    leverage_ceiling: Math.max(base.leverage_ceiling, leverage),
    allow_short: !spot && state.direction !== "long",
    risk_per_trade_pct: state.riskPct,
    max_positions: state.maxPositions,
    daily_loss_limit_pct: state.dailyLossPct,
    max_drawdown_pct: state.maxDrawdownPct,
  };
}

/**
 * The request the ticket sends.
 *
 * One pool, because the chart, the markers and the ticket header all describe
 * one pool. The engine accepts a portfolio, but a Lab run that silently covered
 * the whole universe would put one pool's trades on a chart labelled with
 * another's price, and the ticket would still say "the pool is chosen above".
 *
 * A label is optional and only travels when the caller has one. The strategy
 * name is always in the document, so a run stays identifiable without it.
 */
export function buildRequest(
  state: TicketState,
  presets: readonly RiskPreset[],
  poolId: string,
  label?: string,
  strategyOverride?: Strategy,
): CreateRunRequest {
  const spot = state.market === "spot";
  const leverage = spot ? 1 : clampLeverage(state.leverage);
  const preset = pickPreset(presets, state);

  return {
    strategy: strategyOverride ?? buildStrategy(state),
    direction: spot ? "long" : state.direction,
    ...(label === undefined || label.trim() === "" ? {} : { label: label.trim().slice(0, 120) }),
    leverage,
    // The engine models one cross-margin account; isolated margin is refused.
    margin_mode: "cross",
    pool_ids: [poolId],
    initial_equity_usd: 10_000,
    risk: buildRiskConfig(preset.config, state),
    costs: TICKET_COSTS,
  };
}

/** Sentence the screen uses for the rule as it is currently set. */
export function describeRules(state: TicketState): {
  entry: string;
  shortEntry: string | null;
  exit: string;
  stop: string;
  target: string;
  hold: string;
} {
  const fast = `EMA ${state.fastPeriod}`;
  const slow = `EMA ${state.slowPeriod}`;
  return {
    entry: `${fast} above ${slow} on ${state.trendTimeframe}`,
    shortEntry:
      state.market === "margin" && state.direction !== "long"
        ? `${fast} below ${slow} on ${state.trendTimeframe}`
        : null,
    exit: `RSI 14 above ${state.exitLevel} on 15m`,
    stop: `ATR 14 \u00d7 ${state.atrMultiple} on 15m`,
    target: `${state.targetR}R`,
    hold: `${state.maxHoldBars} bars`,
  };
}
