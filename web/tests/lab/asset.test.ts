import { describe, expect, it } from "vitest";

import { DatasetDescriptionSchema, type DatasetPreview } from "@/lib/contract/dataset";
import type { RiskPreset } from "@/lib/contract";
import {
  assetCoverage, coinIdOfInstrument, isAssetInstrument, type AssetCandidate,
} from "@/lib/lab/asset";
import { researchRequest, starterConfig } from "@/lib/lab/setup";
import { strategyFromBuilder } from "@/lib/strategy-builder";

const DAY = 86_400;
const START = 1_728_000_000;

function coinDataset(): DatasetPreview {
  const candles = Array.from({ length: 180 }, (_, index) => {
    const close = 100 + index;
    return {
      ts: START + index * DAY, o: close, h: close + 2, l: close - 2, c: close + 1, v: 0, flags: 0,
    };
  });
  return {
    dataset: {
      schema: "dataset/v1", provider: "coingecko", source_type: "coin_ohlcv", network: null,
      pool_id: "coin:bitcoin", timeframe: "1d", currency: "usd", token_side: "reference",
      asset_id: "coingecko:crypto:bitcoin", coin_id: "bitcoin", symbol: "BTC", name: "Bitcoin",
      volume_unit: "unavailable", execution_model: "referencePrice",
      requested_start: START, requested_end: START + 180 * DAY,
      content_hash: "a".repeat(64), fingerprint: "b".repeat(64),
      endpoint: "/coins/bitcoin/ohlc/range", pair: "BTC / USD", dex: null,
      base_token: null, quote_token: null,
      actual_start: START, actual_end: START + 180 * DAY,
      first_verified_ts: START, last_verified_ts: START + 179 * DAY,
      candle_count: 180, missing_intervals: 0, flagged_candles: 0,
      retrieved_at: START + 180 * DAY, coverage_complete: true,
      unfetched_ranges: [], warnings: ["Volume unavailable."],
    },
    indicators: [],
    candles,
  };
}

const preset: RiskPreset = {
  id: "conservative", name: "Conservative", description: "Test preset",
  config: {
    profile: "conservative", market_mode: "spot",
    risk_per_trade_pct: 0.25, max_open_stop_risk_pct: 2, daily_loss_limit_pct: 1.5,
    weekly_loss_limit_pct: 4, max_drawdown_pct: 10, max_gross_exposure_pct: 100,
    max_symbol_notional_pct: 20, max_correlated_group_risk_pct: null,
    max_positions: 3, max_leverage: 1, leverage_ceiling: 40, allow_short: false,
    maintenance_margin_pct: 5, liquidation_fee_bps: 50, borrow_rate_bps_per_day: 3,
    liquidation_before_stop: true, min_notional_usd: 10, quantity_increment: 0.000001,
    drawdown_ladder: [{ min_pct: 0, max_pct: 5, multiplier: 1 }],
    require_defined_risk: true, ambiguous_bar_policy: "stopFirst",
    flatten_on_halt: false, require_explicit_rearm: true,
  },
};

describe("asset instrument identity", () => {
  it("recognises coin instruments and extracts the coin id", () => {
    expect(isAssetInstrument("coin:ethereum")).toBe(true);
    expect(isAssetInstrument("58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2")).toBe(false);
    expect(coinIdOfInstrument("coin:ethereum")).toBe("ethereum");
    expect(coinIdOfInstrument("solana_abc")).toBeNull();
  });
});

describe("asset coverage", () => {
  const candidate: AssetCandidate = {
    assetId: "coingecko:crypto:bitcoin", coinId: "bitcoin", instrumentId: "coin:bitcoin",
    symbol: "BTC", name: "Bitcoin", rank: 1,
    history: {
      "1d": { candles: 180, first_ts: START, last_ts: START + 182 * DAY, retrieved_at: START + 183 * DAY },
      "1h": { candles: 0, first_ts: null, last_ts: null, retrieved_at: null },
    },
  };

  it("counts missing intervals from stored bounds without inventing bars", () => {
    const coverage = assetCoverage(candidate, "1d");
    expect(coverage?.provider).toBe("coingecko");
    expect(coverage?.candle_count).toBe(180);
    expect(coverage?.gaps).toBe(3);
    expect(coverage?.flagged_candles).toBe(0);
  });

  it("returns no coverage where nothing is stored", () => {
    expect(assetCoverage(candidate, "1h")).toBeUndefined();
    expect(assetCoverage(candidate, "15m")).toBeUndefined();
  });
});

describe("coin dataset contract", () => {
  it("accepts a coin_ohlcv description with unavailable volume", () => {
    const parsed = DatasetDescriptionSchema.safeParse(coinDataset().dataset);
    expect(parsed.success).toBe(true);
  });

  it("rejects unknown source types", () => {
    const parsed = DatasetDescriptionSchema.safeParse({ ...coinDataset().dataset, source_type: "invented" });
    expect(parsed.success).toBe(false);
  });

  it("rejects a coin dataset dressed as a Solana pool", () => {
    const parsed = DatasetDescriptionSchema.safeParse({
      ...coinDataset().dataset, network: "solana", token_side: "base",
    });
    expect(parsed.success).toBe(false);
  });
});

describe("asset run request", () => {
  it("sends referencePrice costs with no network fee for coin instruments", () => {
    const config = starterConfig("ema", "coin:bitcoin", "1d");
    const document = strategyFromBuilder(config);
    const request = researchRequest(config, document, [preset], {
      poolId: "coin:bitcoin", timeframe: "1d", start: START, end: START + 180 * DAY,
    }, coinDataset());
    expect(request.pool_ids).toEqual(["coin:bitcoin"]);
    expect(request.costs?.slippage_model).toBe("referencePrice");
    expect(request.costs?.network_fee_usd).toBe(0);
    expect(request.direction).toBe("long");
    expect(request.leverage).toBe(1);
  });

  it("keeps pool costs unchanged for Solana pools", () => {
    const config = starterConfig("ema", "some-pool", "1d");
    const document = strategyFromBuilder(config);
    const preview = coinDataset();
    const poolPreview: DatasetPreview = {
      ...preview,
      dataset: {
        ...preview.dataset, source_type: "pool_ohlcv", network: "solana", token_side: "base",
        pool_id: "some-pool", asset_id: undefined, coin_id: undefined, symbol: undefined,
        name: undefined, volume_unit: undefined, execution_model: undefined,
        pair: "SOL / USD", base_token: "base-mint", quote_token: "quote-mint",
      },
    };
    const request = researchRequest(config, document, [preset], {
      poolId: "some-pool", timeframe: "1d", start: START, end: START + 180 * DAY,
      baseMint: "base-mint", quoteMint: "quote-mint",
    }, poolPreview);
    expect(request.costs?.slippage_model).toBe("volumeParticipation");
    expect(request.costs?.network_fee_usd).toBe(0.02);
  });
});
