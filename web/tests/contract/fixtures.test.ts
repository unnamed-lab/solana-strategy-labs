import { readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import {
  CandleSeriesSchema,
  IndicatorCatalogueSchema,
  PaperEventsDocumentSchema,
  PaperSessionSchema,
  PoolsDocumentSchema,
  RiskEventsDocumentSchema,
  RiskPresetsDocumentSchema,
  RunDetailResponseSchema,
  RunsListSchema,
  UniverseDocumentSchema,
} from "@/lib/contract";

/**
 * Contract drift gate.
 *
 * Every fixture is parsed through the same schema the live API must satisfy.
 * A backend rename that the contract did not follow fails here, before it can
 * reach a screen as `undefined`.
 */

const FIXTURES = path.join(process.cwd(), "fixtures");

async function read<T>(file: string, schema: { parse: (value: unknown) => T }): Promise<T> {
  const raw = await readFile(path.join(FIXTURES, file), "utf8");
  return schema.parse(JSON.parse(raw));
}

const RUN_FILES = [
  "run-synthetic.json",
  "run-dead-pool.json",
  "run-liquidation.json",
  "run-short.json",
] as const;

describe("run fixtures", () => {
  for (const file of RUN_FILES) {
    it(`parses ${file} and carries provenance`, async () => {
      const run = await read(file, RunDetailResponseSchema);

      expect(run._proposed).toBe("placeholder, not engine output");
      expect(run.result.result_hash).toMatch(/^[0-9a-f]{64}$/);
      expect(run.result.equity.length).toBeGreaterThan(0);
      expect(run.result.splits.segments.map((segment) => segment.name)).toEqual([
        "train",
        "validation",
        "outOfSample",
      ]);
      expect(run.result.cost_sensitivity.runs.length).toBeGreaterThan(1);
    });
  }

  it("keeps the training and out-of-sample numbers apart", async () => {
    const run = await read("run-synthetic.json", RunDetailResponseSchema);
    const train = run.result.splits.segments.find((segment) => segment.name === "train");
    const outOfSample = run.result.splits.segments.find(
      (segment) => segment.name === "outOfSample",
    );

    expect(train).not.toBeUndefined();
    expect(outOfSample).not.toBeUndefined();
    expect(train?.total_return).not.toBe(outOfSample?.total_return);
    expect(run.result.splits.holdout_evaluations).toBeGreaterThan(0);
  });

  it("records a pool that ended while a position was open", async () => {
    const run = await read("run-dead-pool.json", RunDetailResponseSchema);

    expect(run.result.trades.some((trade) => trade.exit_reason === "poolEnded")).toBe(true);
  });

  it("records the liquidation at the adverse extreme", async () => {
    const run = await read("run-liquidation.json", RunDetailResponseSchema);
    const liquidations = run.result.trades.filter((trade) => trade.exit_reason === "liquidation");

    expect(liquidations).toHaveLength(1);
    expect(run.result.metrics.liquidation_count).toBe(1);
    expect(run.result.metrics.final_equity_usd).toBeLessThan(run.result.initial_equity_usd);
    expect(liquidations[0]?.exit_price).toBeLessThan(liquidations[0]?.entry_price ?? 0);
  });

  it("keeps every trade in a short run short and charges borrow interest", async () => {
    const run = await read("run-short.json", RunDetailResponseSchema);

    expect(run.result.trades.length).toBeGreaterThan(0);
    expect(run.result.trades.every((trade) => trade.side === "short")).toBe(true);
    expect(run.result.trades.some((trade) => trade.financing_usd > 0)).toBe(true);
  });
});

describe("history fixtures", () => {
  it("parses the run list and allows effective leverage below one", async () => {
    const list = await read("runs-list.json", RunsListSchema);

    expect(list.runs.length).toBeGreaterThan(0);
    expect(list.runs.some((run) => run.leverage < 1)).toBe(true);
    expect(list.runs.some((run) => run.out_of_sample_return !== null)).toBe(true);
  });
});

describe("universe fixtures", () => {
  it("includes dead pools and counts every pool exactly once", async () => {
    const universe = await read("universe.json", UniverseDocumentSchema);
    const activity = universe.activity;

    expect(activity).not.toBeUndefined();
    expect(activity?.dead).toBeGreaterThan(0);
    expect((activity?.alive ?? 0) + (activity?.dead ?? 0) + (activity?.unknown ?? 0)).toBe(
      universe.pools.length,
    );
    expect(universe.criteria.include_dead_pools).toBe(true);
  });

  it("parses the pool and candle documents", async () => {
    const pools = await read("pools.json", PoolsDocumentSchema);
    const series = await read("candles.json", CandleSeriesSchema);

    expect(pools.pools.length).toBeGreaterThan(0);
    expect(series.candles.length).toBeGreaterThan(0);

    for (let index = 1; index < series.candles.length; index += 1) {
      const previous = series.candles[index - 1];
      const current = series.candles[index];
      expect(current?.ts).toBeGreaterThan(previous?.ts ?? 0);
    }
  });
});

describe("risk fixtures", () => {
  it("shows the liquidation decision with the observed value and the limit", async () => {
    const document = await read("risk-events.json", RiskEventsDocumentSchema);
    const liquidation = document.events.find((event) => event.rule === "maintenanceMargin");

    expect(liquidation).not.toBeUndefined();
    expect(liquidation?.severity).toBe("liquidation");
    expect(typeof liquidation?.observed).toBe("number");
    expect(typeof liquidation?.limit).toBe("number");
  });

  it("parses the named presets", async () => {
    const document = await read("risk-presets.json", RiskPresetsDocumentSchema);

    expect(document.presets.length).toBeGreaterThan(0);
    expect(document.presets.every((preset) => preset.config.market_mode.length > 0)).toBe(true);
  });
});

describe("paper fixtures", () => {
  it("carries the session state, a modelled funding rate and a verified replay", async () => {
    const session = await read("paper-session.json", PaperSessionSchema);

    expect(session.positions.length).toBeGreaterThan(0);
    expect(session.funding.source).toBe("modelled");
    expect(session.replay.verified).toBe(true);
    expect(session.feed.status).toBe("fresh");
  });

  it("parses the session event log", async () => {
    const events = await read("paper-events.json", PaperEventsDocumentSchema);

    expect(events.events.length).toBeGreaterThan(0);
    expect(events.events.every((event) => event.ts > 0)).toBe(true);
  });
});

describe("metadata fixtures", () => {
  it("parses the indicator catalogue", async () => {
    const catalogue = await read("indicators.json", IndicatorCatalogueSchema);

    expect(catalogue.indicators.length).toBeGreaterThan(0);
    expect(catalogue.indicators.every((indicator) => indicator.params.length >= 0)).toBe(true);
  });
});
