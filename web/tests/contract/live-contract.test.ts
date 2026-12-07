import { describe, expect, it } from "vitest";

import {
  AllocationDocumentSchema,
  CandleSeriesSchema,
  CreateRunRequestSchema,
  IndicatorCatalogueSchema,
  PaperSessionSchema,
  PoolsDocumentSchema,
  RiskPresetsDocumentSchema,
  RunsListSchema,
  UniversesListSchema,
} from "@/lib/contract";

describe("live backend contract compatibility", () => {
  it("accepts live provenance without synthetic fixture or _proposed markers", () => {
    const provenance = "strategy_lab.api, live cache";

    expect(
      UniversesListSchema.parse({
        provenance,
        universes: [],
      }),
    ).toBeDefined();

    expect(
      PoolsDocumentSchema.parse({
        provenance,
        pools: [],
      }),
    ).toBeDefined();

    expect(
      CandleSeriesSchema.parse({
        provenance,
        pool_id: "pool_1",
        timeframe: "15m",
        candles: [],
      }),
    ).toBeDefined();

    expect(
      IndicatorCatalogueSchema.parse({
        provenance,
        indicators: [],
      }),
    ).toBeDefined();

    expect(
      RiskPresetsDocumentSchema.parse({
        provenance,
        presets: [],
      }),
    ).toBeDefined();

    expect(
      RunsListSchema.parse({
        provenance,
        runs: [
          {
            id: "run_1",
            label: "demo label",
            created_at: 1_700_000_000,
            strategy_name: "ema-cross",
            strategy_version: "1.0.0",
            direction: "long",
            leverage: 1,
            universe_id: null,
            universe_hash: "a".repeat(64),
            result_hash: "b".repeat(64),
            total_return: 0.05,
            max_drawdown_fraction: 0.02,
            out_of_sample_return: 0.01,
            liquidation_count: 0,
            anchored: true,
            anchor_signature: "5sig11111111111111111111111111111111",
            status: "succeeded",
          },
        ],
      }),
    ).toBeDefined();
  });

  it("accepts portfolio allocation declaration and symbols", () => {
    const parsed = AllocationDocumentSchema.parse({
      mode: "portfolio",
      pool_ids: ["pool_a", "pool_b"],
      policy: "liquidityFirst",
      liquidity_lookback_bars: 500,
      declaration: ["pool_b", "pool_a"],
      symbols: { pool_a: "SOL", pool_b: null },
    });
    expect(parsed.declaration).toEqual(["pool_b", "pool_a"]);
    expect(parsed.symbols).toEqual({ pool_a: "SOL", pool_b: null });
  });

  it("accepts live paper session with open positions and financing_accrued_usd", () => {
    const parsed = PaperSessionSchema.parse({
      provenance: "simulation only: closed CoinGecko bars",
      id: "paper_1",
      status: "running",
      started_at: 1_700_000_000,
      uptime_seconds: 60,
      last_tick_at: 1_700_000_060,
      feed: { status: "fresh", last_bar_ts: 1_700_000_000, age_seconds: 10 },
      next_bar_at: 1_700_000_900,
      initial_equity_usd: 10_000,
      equity_usd: 10_050,
      positions: [
        {
          pool_id: "pool_a",
          entry_ts: 1_699_999_100,
          side: "long",
          quantity: 10,
          entry_price: 100,
          notional_usd: 1_000,
          mark_price: 105,
          unrealised_pnl_usd: 50,
          stop_price: 95,
          target_price: 110,
          borrowed_usd: 0,
          financing_usd: 0,
        },
      ],
      funding_accrued_usd: 0,
      financing_accrued_usd: 0,
      risk_state: "ACTIVE",
      replay: { verified: true, bars: 10, trades: 0, first_difference: null },
      strategy_name: "ema-cross",
      strategy_version: "1.0.0",
      direction: "long",
      leverage: 1,
      margin_mode: "cross",
      pools: ["pool_a"],
      funding: {
        model: "none",
        rate_per_8h: 0,
        interval_hours: 28_800,
        source: "modelled",
      },
    });
    expect(parsed.financing_accrued_usd).toBe(0);
  });

  it("defaults CreateRunRequest margin_mode to cross", () => {
    const parsed = CreateRunRequestSchema.parse({
      strategy: {
        schema: "strategy/v1",
        name: "test",
        version: "1.0.0",
        baseTimeframe: "15m",
        entry: {
          left: { ind: "ema", period: 10 },
          op: ">",
          right: { ind: "ema", period: 20 },
        },
        exit: {
          left: { ind: "rsi", period: 14 },
          op: ">",
          right: 70,
        },
        stops: {
          stopLoss: { type: "atr", tf: "15m", period: 14, mult: 2 },
        },
        sizing: { type: "riskPct", pct: 1 },
      },
      pool_ids: ["pool_a"],
    });
    expect(parsed.margin_mode).toBe("cross");
  });
});
