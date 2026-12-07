import { describe, expect, it } from "vitest";

import {
  FixtureUnavailableError,
  createRun,
  getCandles,
  getPaperEvents,
  getPaperSession,
  getRun,
  getRunRiskEvents,
  getUniverse,
  health,
  listRuns,
} from "@/lib/api/client";
import { CreateRunRequestSchema } from "@/lib/contract";

/**
 * Fixtures mode is the default and the only mode that works before the backend
 * exposes HTTP routes. Every function is exercised here so the screens are
 * built against validated data, not against unchecked JSON.
 */

const POOL = "solana_9dwtq5H8YqVXiRsE7Y2zvRUfqr1mVJotFe7zM222ib1y";

describe("fixtures mode", () => {
  it("reports health from a stored run", async () => {
    // #given fixtures mode
    // #when health is read
    const response = await health();

    // #then the mode and engine version come from the stored run
    expect(response.mode).toBe("fixtures");
    expect(response.engine_version.length).toBeGreaterThan(0);
  });

  it("lists runs and loads each one by id", async () => {
    // #given the run history
    const runs = await listRuns();

    // #when each run is loaded
    const loaded = await Promise.all(runs.map((run) => getRun(run.id)));

    // #then every stored run parses and the hash matches the list
    expect(loaded).toHaveLength(runs.length);
    for (const [index, run] of loaded.entries()) {
      expect(run.result.result_hash).toBe(runs[index]?.result_hash);
    }
  });

  it("refuses a run id with no fixture instead of returning an empty run", async () => {
    // #given an unknown run id
    // #when it is loaded
    const attempt = getRun("run-does-not-exist");

    // #then the caller gets a typed error, not an undefined result
    await expect(attempt).rejects.toBeInstanceOf(FixtureUnavailableError);
  });

  it("maps a backtest request onto the closest stored run", async () => {
    // #given a parsed run request for a short setup
    const request = CreateRunRequestSchema.parse({
      strategy: {
        name: "Short the break",
        version: "1.0.0",
        baseTimeframe: "15m",
        entry: { left: { price: "close" }, op: "<", right: 1 },
        shortEntry: { left: { price: "close" }, op: ">", right: 1 },
        stops: { stopLoss: { type: "percent", pct: 2 } },
        sizing: { type: "riskPct", pct: 1 },
      },
      direction: "short",
      pool_ids: [POOL],
    });

    // #when the run is created
    const created = await createRun(request);

    // #then the short fixture is returned and its trades are short
    expect(created.run_id).toBe("run-short");
    const run = await getRun(created.run_id);
    expect(run.result.trades.every((trade) => trade.side === "short")).toBe(true);
  });

  it("returns an empty risk log for a run that had none", async () => {
    // #given a run with no recorded risk events
    // #when the risk log is read
    const document = await getRunRiskEvents("run-synthetic");

    // #then the log is empty but the document is still valid
    expect(document.run_id).toBe("run-synthetic");
    expect(document.events).toEqual([]);
  });

  it("returns the liquidation log for the liquidated run", async () => {
    // #given the liquidated run
    // #when the risk log is read
    const document = await getRunRiskEvents("run-liquidation");

    // #then the maintenance breach is present
    expect(document.events.some((event) => event.rule === "maintenanceMargin")).toBe(true);
  });

  it("serves the universe, the paper session and its events", async () => {
    // #given fixtures mode
    // #when the universe, session and events are read
    const [universe, session, events] = await Promise.all([
      getUniverse(),
      getPaperSession(),
      getPaperEvents(),
    ]);

    // #then each parses and agrees on the session id
    expect(universe.pools.length).toBeGreaterThan(0);
    expect(events.session_id).toBe(session.id);
  });

  it("serves candles for the seeded pool only", async () => {
    // #given the candle fixture's pool
    // #when candles are read at the fixture timeframe
    const series = await getCandles(POOL, { timeframe: "15m" });

    // #then they parse, and another pool is refused rather than faked
    expect(series.pool_id).toBe(POOL);
    await expect(getCandles("solana_other")).rejects.toBeInstanceOf(FixtureUnavailableError);
  });
});
