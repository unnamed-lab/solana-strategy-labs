import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

import { CandleResponseSchema, LabRunResponseSchema } from "@/lib/api/browser";
import { CreateRunRequestSchema } from "@/lib/contract";

/**
 * The web client and the Lab's own route handlers, against a running engine.
 *
 * Skipped unless `LIVE_API=1`, because it needs the FastAPI process on
 * `API_BASE_URL` (default `http://127.0.0.1:8000`) and a seeded database:
 *
 *     $env:LIVE_API="1"; pnpm --dir web exec vitest run tests/contract/live-api
 *
 * `LIVE_WRITES=1` additionally runs the one test that creates a run, which
 * appends a row to the demo database.
 *
 * This is the check that a fixture-shaped client claim is also true against the
 * real engine: every document the pages read is parsed with the same zod schema
 * the pages use, so a field the backend renames fails here rather than on a
 * screen.
 */

vi.mock("server-only", () => ({}));

const live = process.env.LIVE_API === "1";
const writes = live && process.env.LIVE_WRITES === "1";

const BASE_URL = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";

/** The document the Lab ticket builds, written out so it can be posted. */
const strategy = {
  schema: "strategy/v1",
  name: "Wiring check",
  version: "1.0.0",
  baseTimeframe: "15m",
  entry: {
    all: [
      {
        left: { ind: "ema", tf: "15m", period: 20 },
        op: "crossesAbove",
        right: { ind: "ema", tf: "15m", period: 50 },
      },
    ],
  },
  exit: {
    any: [{ left: { ind: "rsi", tf: "15m", period: 14 }, op: ">", right: 65 }],
  },
  stops: {
    stopLoss: { type: "atr", tf: "15m", period: 14, mult: 2 },
    takeProfit: { type: "rMultiple", r: 2 },
    maxHoldBars: 192,
  },
  sizing: { type: "riskPct", pct: 1 },
};

type Client = typeof import("@/lib/api/client");
type RunsRoute = typeof import("@/app/api/runs/route");
type CandlesRoute = typeof import("@/app/api/candles/route");

describe.runIf(live)("the live engine", () => {
  let client: Client;
  let runsRoute: RunsRoute;
  let candlesRoute: CandlesRoute;
  let seededPoolId: string;
  let unseededPoolId: string;

  beforeAll(async () => {
    vi.resetModules();
    vi.stubEnv("API_MODE", "live");
    vi.stubEnv("API_BASE_URL", BASE_URL);
    client = await import("@/lib/api/client");
    runsRoute = await import("@/app/api/runs/route");
    candlesRoute = await import("@/app/api/candles/route");

    const pools = await client.getPools();
    const seeded = pools.pools.find((pool) => pool.last_bar_ts != null);
    const unseeded = pools.pools.find((pool) => pool.last_bar_ts == null);
    expect(seeded, "the database must hold a seeded pool").toBeTruthy();
    expect(unseeded, "the catalogue must also hold a pool with no bars").toBeTruthy();
    seededPoolId = seeded?.pool_id ?? "";
    unseededPoolId = unseeded?.pool_id ?? "";
  }, 120_000);

  afterAll(() => {
    vi.unstubAllEnvs();
  });

  it("is in live mode", () => {
    expect(client.apiMode()).toBe("live");
  });

  it(
    "answers every read document the pages parse",
    async () => {
      const health = await client.health();
      expect(health.status).toBe("ok");

      const runs = await client.listRuns();
      const first = runs[0];
      expect(first, "the demo database must hold at least one run").toBeTruthy();
      if (!first) return;

      await client.getRun(first.id);
      await client.getRunTrades(first.id);
      await client.getRunEquity(first.id);
      await client.getRunIntents(first.id);
      const risk = await client.getRunRiskEvents(first.id);
      expect(risk.run_id).toBe(first.id);
      await client.exportRun(first.id, "json");

      await client.getIndicators();
      await client.getRiskPresets();
      await client.listUniverses();
      await client.getUniverse();
      await client.getCandles(seededPoolId, { limit: 20 });

      await client.getPaperSession();
      await client.getPaperEvents();
      expect((await client.getSession()).address).toBeNull();
    },
    180_000,
  );

  it(
    "replays a stored run from cache and reproduces its hash",
    async () => {
      const runs = await client.listRuns();
      const first = runs[0];
      if (!first) throw new Error("no stored run to reproduce");
      const replay = await client.reproduceRun(first.id);
      expect(replay.match).toBe(true);
      expect(replay.replayed_hash).toBe(replay.stored_hash);
    },
    120_000,
  );

  it("answers an unseeded pool with no series, not a failure", async () => {
    const response = await candlesRoute.GET(
      new Request(`http://localhost/api/candles?pool=${unseededPoolId}`),
    );
    expect(response.status).toBe(200);
    const body = (await response.json()) as { series: unknown; notice: string | null };
    expect(body.series).toBeNull();
    expect(body.notice).toContain("No stored candle series");
  });

  it("serves a seeded pool's closed bars", async () => {
    const response = await candlesRoute.GET(
      new Request(`http://localhost/api/candles?pool=${seededPoolId}&limit=50`),
    );
    expect(response.status).toBe(200);
    const body = CandleResponseSchema.parse(await response.json());
    const count = body.series?.candles.length ?? 0;
    expect({ poolId: body.series?.pool_id, populated: count > 0 && count <= 50, hasMore: body.has_more })
      .toEqual({ poolId: seededPoolId, populated: true, hasMore: count === 50 });
  });

  it("refuses a malformed candle request before reaching the engine", async () => {
    const response = await candlesRoute.GET(
      new Request("http://localhost/api/candles?pool=abc&limit=0"),
    );
    expect(response.status).toBe(400);
  });

  it("lists stored runs through the Lab's route handler", async () => {
    const response = await runsRoute.GET();
    expect(response.status).toBe(200);
    const body = (await response.json()) as { mode: string; runs: unknown[] };
    expect(body.mode).toBe("live");
    expect(body.runs.length).toBeGreaterThan(0);
  });

  it.runIf(writes)(
    "runs a backtest from the posted ticket and returns the stored result",
    async () => {
      // #given: a candle-read smoke can use one bar, but a run needs three.
      const summaries = await client.listRuns();
      const source = summaries[0];
      if (source === undefined) throw new Error("The live write check needs a stored run");
      const storedSource = await client.getRun(source.id);
      let writePoolId: string | undefined;
      for (const poolId of storedSource.manifest.allocation.pool_ids.slice(0, 10)) {
        const series = await client.getCandles(poolId, { limit: 3 });
        if (series.candles.length >= 3) {
          writePoolId = poolId;
          break;
        }
      }
      if (writePoolId === undefined) {
        throw new Error("The live write check needs a stored run pool with at least three cached bars");
      }
      const request = CreateRunRequestSchema.parse({
        strategy,
        direction: "long",
        leverage: 1,
        margin_mode: "cross",
        pool_ids: [writePoolId],
        initial_equity_usd: 10_000,
      });

      // #when
      const response = await runsRoute.POST(
        new Request("http://localhost/api/runs", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(request),
        }),
      );

      expect(response.status).toBe(200);
      const body = LabRunResponseSchema.parse(await response.json());
      const stored = await client.getRun(body.run.run_id);
      const storedStrategy: unknown = JSON.parse(stored.manifest.strategy);

      // #then
      expect({
        mode: body.mode,
        strategy: storedStrategy,
        poolIds: stored.manifest.allocation.pool_ids,
        leverage: stored.manifest.risk_config.max_leverage,
        initialEquity: stored.manifest.initial_equity_usd,
        hash: stored.result.result_hash,
      }).toMatchObject({
        mode: "live",
        strategy: request.strategy,
        poolIds: request.pool_ids,
        leverage: request.leverage,
        initialEquity: request.initial_equity_usd,
        hash: body.run.result.result_hash,
      });
    },
    300_000,
  );
});
