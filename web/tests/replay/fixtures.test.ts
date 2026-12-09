import { createHash } from "node:crypto";
import { readFile, readdir, stat } from "node:fs/promises";
import path from "node:path";

import { beforeAll, describe, expect, it } from "vitest";
import { z } from "zod";

import { RunDetailResponseSchema } from "@/lib/contract/api";
import {
  ReplayDescriptorSchema,
  ReplayFrameSchema,
  ReplayFramesResponseSchema,
} from "@/lib/contract/replay";
import { TradeSchema } from "@/lib/contract/result";
import { RiskEventsDocumentSchema } from "@/lib/contract/risk";
import { RunsListSchema } from "@/lib/contract/runs";

const ROOT = path.join(process.cwd(), "fixtures");
const REPLAYS = path.join(ROOT, "replay", "v1");
const PROVENANCE = "synthetic, generated 2026-12-07 by generate_replay_fixtures.py";
const RUN_IDS = [
  "run-replay-spot", "run-replay-margin", "run-replay-short", "run-replay-liquidation",
] as const;

// The recorded responses are the wire contract, so these aliases are exact: a
// field the recorder emits and the client schema omits must fail a test here,
// not a browser at play time.
const RecordedFrameSchema = ReplayFrameSchema;
const RecordedChunkSchema = ReplayFramesResponseSchema;
const RecordedDescriptorSchema = ReplayDescriptorSchema;
const FixtureRunSchema = RunDetailResponseSchema;

type RunId = (typeof RUN_IDS)[number];
type RecordedFrame = z.infer<typeof RecordedFrameSchema>;
type RecordedDescriptor = z.infer<typeof RecordedDescriptorSchema>;
type RecordedChunk = z.infer<typeof RecordedChunkSchema>;
type FixtureRun = z.infer<typeof FixtureRunSchema>;

interface Fixture {
  run: FixtureRun;
  descriptor: RecordedDescriptor;
  chunks: RecordedChunk[];
  frames: RecordedFrame[];
  events: RecordedChunk["events"];
  risk: z.infer<typeof RiskEventsDocumentSchema>;
}

async function json(file: string): Promise<unknown> {
  return JSON.parse(await readFile(file, "utf8")) as unknown;
}

async function loadFixture(runId: RunId): Promise<Fixture> {
  const directory = path.join(REPLAYS, runId);
  const run = FixtureRunSchema.parse(await json(path.join(directory, "run.json")));
  const descriptor = RecordedDescriptorSchema.parse(await json(path.join(directory, "descriptor.json")));
  const chunks = await Promise.all(descriptor.chunks.map(async (chunk) => (
    RecordedChunkSchema.parse(await json(path.join(directory, `chunk-${chunk.index}.json`)))
  )));
  return {
    run, descriptor, chunks,
    frames: chunks.flatMap((chunk) => chunk.frames),
    events: chunks.flatMap((chunk) => chunk.events),
    risk: RiskEventsDocumentSchema.parse(await json(path.join(directory, "risk-events.json"))),
  };
}

function lastFrame(fixture: Fixture): RecordedFrame {
  const final = fixture.frames.at(-1);
  if (final === undefined) throw new Error("A replay fixture must have a terminal frame.");
  return final;
}

describe.each(RUN_IDS)("recorded synthetic fixture %s", (runId) => {
  let fixture: Fixture;
  beforeAll(async () => { fixture = await loadFixture(runId); });

  it("is accepted by the same strict run envelope as the fixture client", async () => {
    // #given the generated, explicitly labelled source envelope
    const raw = await json(path.join(REPLAYS, runId, "run.json"));
    // #when the client contract parses it
    // #then provenance does not require a client-only bypass
    expect(() => RunDetailResponseSchema.parse(raw)).not.toThrow();
  });

  it("is accepted by the strict descriptor used by the fixture and live clients", async () => {
    // #given the unmodified ReplayStore response
    const raw = await json(path.join(REPLAYS, runId, "descriptor.json"));
    // #when the client contract parses it
    // #then source identity must not need silently stripped fields
    expect(() => ReplayDescriptorSchema.parse(raw)).not.toThrow();
  });

  it("has complete chunks accepted by the strict frames response contract", async () => {
    // #given every indexed ReplayStore response, not only the first page
    const raw = await Promise.all(fixture.descriptor.chunks.map((chunk) => (
      json(path.join(REPLAYS, runId, `chunk-${chunk.index}.json`))
    )));
    // #when the client parses every response
    // #then recorded fields cannot make a later chunk unreadable
    expect(() => raw.map((chunk) => ReplayFramesResponseSchema.parse(chunk))).not.toThrow();
  });

  it("labels synthetic input and recorded evidence without proposed enrichment", () => {
    // #given a canonical engine run and its separately stored evidence
    // #when its provenance and result keys are inspected
    const result = fixture.run.result;
    // #then no placeholder perpetual funding or position rows become evidence
    expect({
      runId: fixture.run.run_id,
      descriptorRunId: fixture.descriptor.run_id,
      origin: fixture.descriptor.data_origin,
      trace: fixture.descriptor.trace_origin,
      status: fixture.descriptor.status,
      reason: fixture.descriptor.reason,
      proposed: result._proposed,
      positions: result.positions,
      funding: result.funding_accruals,
      liquidations: result.liquidations,
      apiCalls: fixture.run.manifest.api_calls,
    }).toEqual({
      runId, descriptorRunId: runId, origin: "synthetic", trace: "recorded",
      status: "ready", reason: null, proposed: undefined, positions: undefined,
      funding: undefined, liquidations: undefined, apiCalls: 0,
    });
  });

  it("binds the sidecar to the actual strategy, assumptions, result and source hashes", () => {
    // #given hashes already verified by the backend during fixture generation
    const { descriptor, run } = fixture;
    // #when the source and descriptor identities are compared
    // #then a sidecar from another run cannot masquerade as this result
    expect({
      result: descriptor.result_hash, metrics: descriptor.final_metrics,
      engine: descriptor.engine_version, strategy: descriptor.strategy,
      risk: descriptor.risk_config, costs: descriptor.cost_model,
      initial: descriptor.initial_equity_usd, candles: descriptor.candle_hashes,
    }).toEqual({
      result: run.result.result_hash, metrics: run.result.metrics,
      engine: run.manifest.engine_version, strategy: JSON.parse(run.manifest.strategy),
      risk: run.manifest.risk_config, costs: run.manifest.cost_model,
      initial: run.manifest.initial_equity_usd, candles: run.manifest.candle_hashes,
    });
  });

  it("contains every candle and event exactly once across contiguous chunks", () => {
    // #given the full indexed artifact
    const { chunks, frames, events, descriptor } = fixture;
    // #when boundaries, identities and all sequence coordinates are inspected
    const ranges = chunks.map((chunk, index) => ({
      run: chunk.run_id, artifact: chunk.artifact_hash, start: chunk.start,
      next: chunk.next_start, complete: chunk.complete, hash: chunk.chunk_hash,
      firstFrame: chunk.frames[0]?.frame_index,
      endFrame: (chunk.frames.at(-1)?.frame_index ?? -1) + 1,
      firstSeq: chunk.events[0]?.seq, endSeq: (chunk.events.at(-1)?.seq ?? -1) + 1,
      expected: descriptor.chunks[index],
    }));
    // #then neither chunk boundaries nor terminal publication omit or repeat facts
    expect({
      frameIndices: frames.map((frame) => frame.frame_index),
      sequences: events.map((event) => event.seq),
      ids: new Set(events.map((event) => event.id)).size,
      ranges: ranges.map(({ expected, ...range }) => ({
        ...range, expected: {
          index: expected?.index, start_frame: range.start, end_frame: range.endFrame,
          start_seq: range.firstSeq, end_seq: range.endSeq, hash: range.hash, bytes: expected?.bytes,
        },
      })),
    }).toEqual({
      frameIndices: Array.from({ length: descriptor.frame_count }, (_, index) => index),
      sequences: Array.from({ length: descriptor.event_count }, (_, index) => index),
      ids: descriptor.event_count,
      ranges: ranges.map(({ expected }, index) => ({
        run: runId, artifact: descriptor.artifact_hash, start: expected?.start_frame,
        next: chunks[index + 1]?.start ?? null, complete: index === chunks.length - 1,
        hash: expected?.hash, firstFrame: expected?.start_frame, endFrame: expected?.end_frame,
        firstSeq: expected?.start_seq, endSeq: expected?.end_seq, expected,
      })),
    });
  });

  it("keeps a full 240 to 480 candle source window rather than a truncated chart view", () => {
    // #given a run-bound complete source series
    const { frames, descriptor, run } = fixture;
    // #when its global and local coordinates are checked
    // #then every source candle and the manifest's effective bounds are retained
    expect({
      enough: frames.length >= 240 && frames.length <= 480,
      bars: frames.length,
      indices: frames.flatMap((frame) => frame.active_candles.map((active) => active.index)),
      start: frames[0]?.ts,
      end: lastFrame(fixture).close_ts,
      hashes: descriptor.effective_input?.pools.map((pool) => pool.candle_hash),
    }).toEqual({
      enough: true, bars: run.result.bars,
      indices: Array.from({ length: run.result.bars }, (_, index) => index),
      start: run.manifest.window_start, end: run.manifest.window_end,
      hashes: Object.values(run.manifest.candle_hashes),
    });
  });

  it("never puts future candles, indicator samples, entries or events into a reached frame", () => {
    // #given authoritative complete frames, not prefix-refolded engine runs
    // #when each reached snapshot and its event range are inspected
    const violations = fixture.frames.flatMap((frame) => {
      const reached = fixture.events.slice(frame.event_start, frame.event_end);
      return [
        ...frame.active_candles.filter((active) => active.candle.ts !== frame.ts || active.index > frame.frame_index),
        ...frame.indicator_values.filter((sample) => sample.known_at_ts > frame.close_ts),
        ...frame.positions.filter((position) => position.entry_ts > frame.ts || position.mark_ts > frame.ts),
        ...reached.filter((event) => event.frame_index !== frame.frame_index || event.ts > frame.close_ts
          || (event.candle_index !== null && event.candle_index > frame.frame_index)),
      ];
    });
    // #then no coordinate or published indicator value belongs to a future frame
    expect(violations).toEqual([]);
  });

  it("recognises only reached exits in trade counts and realised PnL", () => {
    // #given closed trades in the original complete run as an independent oracle
    // #when every cursor is compared with exits reached by that candle
    const counts = (columns: readonly (readonly [number, number, number, number, number])[]) =>
      columns.map(([completed, wins, losses, liquidations]) => [completed, wins, losses, liquidations]);
    const actual = fixture.frames.map((frame) => [
      frame.account.completed_trades, frame.account.wins, frame.account.losses,
      frame.account.liquidations, frame.account.realised_pnl_usd,
    ] as const);
    const expected = fixture.frames.map((frame) => {
      const closed = fixture.run.result.trades.filter((trade) => trade.exit_ts <= frame.ts);
      return [
        closed.length, closed.filter((trade) => trade.pnl_usd > 0).length,
        closed.filter((trade) => trade.pnl_usd < 0).length,
        closed.filter((trade) => trade.exit_reason === "liquidation").length,
        closed.reduce((sum, trade) => sum + trade.pnl_usd, 0),
      ] as const;
    });
    // #then future trade outcomes never contaminate a prefix account, and the
    // running sum agrees with the replay of the same trades to float precision
    expect(counts(actual)).toEqual(counts(expected));
    actual.forEach((row, index) => expect(row[4]).toBeCloseTo(expected[index]?.[4] ?? Number.NaN, 6));
  });

  it("recognises only paid costs, including the current open position", () => {
    // #given reached closed trades and contemporaneous recorded positions
    // #when costs are summed without borrowing eventual exit costs
    const expected = fixture.frames.map((frame) => {
      const closed = fixture.run.result.trades.filter((trade) => trade.exit_ts <= frame.ts);
      return {
        fees: closed.reduce((sum, trade) => sum + trade.fees_usd, 0)
          + frame.positions.reduce((sum, position) => sum + position.entry_fees_usd, 0),
        slippage: closed.reduce((sum, trade) => sum + trade.slippage_usd, 0)
          + frame.positions.reduce((sum, position) => sum + position.entry_slippage_usd, 0),
        financing: closed.reduce((sum, trade) => sum + trade.financing_usd, 0)
          + frame.positions.reduce((sum, position) => sum + position.financing_usd, 0),
      };
    });
    // #then paid-to-cursor totals agree at every frame. Independent sums in
    // Python and JavaScript can differ by an ulp, not by a financial amount.
    fixture.frames.forEach((frame, index) => {
      expect(frame.account.fees_usd).toBeCloseTo(expected[index]?.fees ?? Number.NaN, 7);
      expect(frame.account.slippage_usd).toBeCloseTo(expected[index]?.slippage ?? Number.NaN, 7);
      expect(frame.account.financing_usd).toBeCloseTo(expected[index]?.financing ?? Number.NaN, 7);
    });
  });

  it("matches every original marked equity point exactly", () => {
    // #given the stored engine curve and replay close snapshots
    // #when their cash, signed position value and equity are compared
    // #then replay has not re-marked or downsampled the original run
    expect(fixture.frames.map((frame) => ({
      ts: frame.ts, cash_usd: frame.account.cash_usd,
      position_usd: frame.account.position_usd, equity_usd: frame.account.equity_usd,
    }))).toEqual(fixture.run.result.equity);
  });

  it("records each actual exit once with its full trade, PnL and exit reason", () => {
    // #given exit events emitted where the real engine closed each position
    const exits = fixture.events.filter((event) => event.kind === "exit" || event.kind === "liquidation");
    // #when the contemporaneous trade evidence is parsed
    const trades = exits.map((event) => TradeSchema.parse(event.evidence.trade));
    // #then all trade fields, including costs and reasons, match the canonical payload
    expect(trades.map((trade, index) => ({
      trade, price: exits[index]?.price, pnl: exits[index]?.pnl_usd, reason: exits[index]?.detail,
    }))).toEqual(fixture.run.result.trades.map((trade) => ({
      trade, price: trade.exit_price, pnl: trade.pnl_usd, reason: trade.exit_reason,
    })));
  });

  it("preserves the engine risk log and terminal risk state", () => {
    // #given risk interventions copied at the authoritative monitor calls
    const observed = fixture.events.filter((event) => event.kind === "riskState");
    // #when wire-only foreign keys are separated from the engine RiskEvent fields
    const expected = fixture.risk.events.map((event) => {
      const { run_id: runId, session_id: sessionId, ...engineEvent } = event;
      return { runId, sessionId, engineEvent };
    });
    // #then no warning, liquidation or halt was inferred from the final result
    expect({
      events: observed.map((event) => event.evidence.risk_event),
      state: lastFrame(fixture).account.risk_state,
      foreignKeys: expected.map(({ runId, sessionId }) => [runId, sessionId]),
    }).toEqual({
      events: expected.map(({ engineEvent }) => engineEvent), state: fixture.risk.state,
      foreignKeys: expected.map(() => [runId, null]),
    });
  });

  it("ends flat with the engine's final equity, costs, drawdown and counters", () => {
    // #given the terminal recorded account and original full-run metrics
    const final = lastFrame(fixture);
    const metrics = fixture.run.result.metrics;
    // #when terminal supported metrics are compared
    // #then no replay accumulator substitutes a different financial definition
    expect({
      positions: final.positions, cash: final.account.cash_usd, position: final.account.position_usd,
      equity: final.account.equity_usd, trades: final.account.completed_trades,
      wins: final.account.wins, losses: final.account.losses, liquidations: final.account.liquidations,
      fees: final.account.fees_usd, slippage: final.account.slippage_usd,
      financing: final.account.financing_usd, maxDrawdown: final.account.max_drawdown_fraction,
    }).toEqual({
      positions: [], cash: metrics.final_equity_usd, position: 0,
      equity: metrics.final_equity_usd, trades: metrics.trade_count,
      wins: metrics.winning_trades, losses: metrics.losing_trades, liquidations: metrics.liquidation_count,
      fees: metrics.fees_usd, slippage: metrics.slippage_usd,
      financing: metrics.financing_usd, maxDrawdown: metrics.max_drawdown_fraction,
    });
  });

  it("reconciles final net PnL without subtracting slippage twice", () => {
    // #given net trade PnL that already contains execution costs
    const netPnl = fixture.run.result.trades.reduce((sum, trade) => sum + trade.pnl_usd, 0);
    // #when reconciled with the account's cash movement
    // #then only floating-point accumulation tolerance is needed
    expect(lastFrame(fixture).account.equity_usd - fixture.run.result.initial_equity_usd)
      .toBeCloseTo(netPnl, 7);
  });
});

describe("replay fixture suite integrity", () => {
  let fixtures: Fixture[];
  beforeAll(async () => { fixtures = await Promise.all(RUN_IDS.map(loadFixture)); });

  it("exercises actual static stops, targets, trailing stops and liquidation", () => {
    // #given engine-generated trades from all four scenarios
    // #when the recorded exit paths are collected
    const reasons = new Set(fixtures.flatMap((fixture) => fixture.run.result.trades.map((trade) => trade.exit_reason)));
    // #then coverage is an engine outcome, not a scenario name or invented event
    expect(["stopLoss", "takeProfit", "trailingStop", "liquidation"].every((reason) => reasons.has(reason as z.infer<typeof TradeSchema>["exit_reason"]))).toBe(true);
  });

  it("keeps spot fully funded and both margin directions genuinely borrowed", () => {
    // #given account models declared in the canonical manifests
    const spot = fixtures[0];
    const margin = fixtures[1];
    const short = fixtures[2];
    if (spot === undefined || margin === undefined || short === undefined) throw new Error("Missing scenario.");
    // #when contemporaneous holdings and cost evidence are inspected
    // #then borrowing is real recorder evidence, not a requested-leverage assumption
    expect({
      spotCash: spot.frames.every((frame) => frame.account.cash_usd >= 0),
      spotFinancing: lastFrame(spot).account.financing_usd,
      spotLiquidations: lastFrame(spot).account.liquidations,
      marginBorrow: margin.frames.some((frame) => frame.positions.some((position) => position.borrowed_usd > 0)),
      marginCash: margin.frames.some((frame) => frame.account.cash_usd < 0),
      shortBorrow: short.frames.some((frame) => frame.positions.some((position) => position.borrowed_quantity > 0)),
      shortOnly: short.run.result.trades.every((trade) => trade.side === "short"),
    }).toEqual({
      spotCash: true, spotFinancing: 0, spotLiquidations: 0,
      marginBorrow: true, marginCash: true, shortBorrow: true, shortOnly: true,
    });
  });

  it("lists exactly four explicitly labelled summaries using canonical run numbers", async () => {
    // #given the new list, independent of the legacy history fixture
    const list = RunsListSchema.parse(await json(path.join(REPLAYS, "runs-list.json")));
    // #when the same schema used by listRuns parses every summary
    // #then no made-up universe, anchor or effective leverage is attached
    expect({ fixture: list.fixture, runs: list.runs }).toEqual({
      fixture: PROVENANCE,
      runs: fixtures.map((fixture) => ({
        id: fixture.run.run_id,
        label: `Synthetic replay: ${fixture.run.run_id.replace("run-replay-", "")}`,
        created_at: fixture.run.manifest.started_at,
        strategy_name: fixture.descriptor.strategy.name,
        strategy_version: fixture.descriptor.strategy.version,
        direction: fixture.run.run_id === "run-replay-short" ? "short" : "long",
        leverage: fixture.run.manifest.risk_config.max_leverage,
        universe_id: null, universe_hash: fixture.run.manifest.universe_hash,
        result_hash: fixture.run.result.result_hash,
        total_return: fixture.run.result.metrics.total_return,
        max_drawdown_fraction: fixture.run.result.metrics.max_drawdown_fraction,
        out_of_sample_return: fixture.run.result.splits.segments.find((segment) => segment.name === "outOfSample")?.total_return,
        liquidation_count: fixture.run.result.metrics.liquidation_count,
        anchored: false, anchor_signature: null, status: "succeeded",
      })),
    });
  });

  it("keeps every generated file below two MiB and names only complete indexed chunks", async () => {
    // #given every generated source and sidecar file
    const entries = await Promise.all(RUN_IDS.map(async (runId) => {
      const names = await readdir(path.join(REPLAYS, runId));
      const sizes = await Promise.all(names.map(async (name) => (await stat(path.join(REPLAYS, runId, name))).size));
      return { names: names.sort(), bounded: sizes.every((size) => size < 2 * 1024 * 1024) };
    }));
    // #when output inventory is compared with the descriptor index
    // #then stale, unindexed chunks and oversized artifacts cannot slip into the suite
    expect(entries).toEqual(fixtures.map((fixture) => ({
      names: ["run.json", "descriptor.json", "risk-events.json", ...fixture.descriptor.chunks.map((chunk) => `chunk-${chunk.index}.json`)].sort(),
      bounded: true,
    })));
  });
});

describe("historical fixture immutability", () => {
  it.each([
    ["run-synthetic.json", "7ddc9a05868b7eeccca8f72cb8202a14eaaae8e6028240febb6acd18ca3002ec"],
    ["run-dead-pool.json", "20b78bde75daffc7f39086ae9cb685704bd4af738c4670283950a75ef7c95a80"],
    ["run-short.json", "dc736fe5420984f9a27394568e2fb169b78fd17377d71b8dad2239f3b5a1522f"],
    ["run-liquidation.json", "7ea3525b2760a8f564e932b9fb774df7fdb08517250773f84cc5af88ded49dd2"],
  ])("leaves %s byte-identical to the original 0.7.0 fixture", async (name, digest) => {
    // #given the exact pre-replay fixture bytes, including their existing formatting
    const bytes = await readFile(path.join(ROOT, name));
    // #when compared with the pre-generation byte checksum
    // #then a replay fixture cannot rewrite historical provenance
    expect(createHash("sha256").update(bytes).digest("hex")).toBe(digest);
  });
});
