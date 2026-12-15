import "server-only";

import { readFile } from "node:fs/promises";
import path from "node:path";

import { cookies } from "next/headers";
import type { z } from "zod";
import { backendBaseUrl } from "@/lib/api/backend-url";
import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { DiscoveryDocumentSchema, PoolDetailSchema } from "@/lib/contract/discovery";
import { completeCandleRows } from "@/lib/lab/candles";
import { secondsOfTimeframeLabel } from "@/lib/lab/timeframes";

import {
  AnchorConfirmResponseSchema,
  AnchorPrepareResponseSchema,
  AnchorVerifyResponseSchema,
  CandleSeriesSchema,
  CreateRunResponseSchema,
  EquityResponseSchema,
  ExportResponseSchema,
  HealthResponseSchema,
  IndicatorCatalogueSchema,
  IntentsResponseSchema,
  NonceResponseSchema,
  PaperActionResponseSchema,
  PaperCreateResponseSchema,
  PaperEventsDocumentSchema,
  PaperSessionSchema,
  PaperVerifyResponseSchema,
  PoolsDocumentSchema,
  ReproduceResponseSchema,
  ReplayDescriptorSchema,
  ReplayFramesResponseSchema,
  StrategySchema,
  RiskEventsDocumentSchema,
  RiskPresetsDocumentSchema,
  RunDetailResponseSchema,
  RunsListSchema,
  SessionResponseSchema,
  SignInVerifyResponseSchema,
  TradesResponseSchema,
  UniversesListSchema,
  UniverseDocumentSchema,
  type CreateRunRequest,
  type ExportFormat,
  type FieldError,
  type PaperCreateRequest,
  type RunEnvelope,
  type RunSummary,
  type UniverseDocument,
  type ReplayDescriptor,
  type ReplayFramesResponse,
} from "@/lib/contract";

/**
 * The one door to the backend.
 *
 * This module is server-only: the browser never calls the Python API, and it
 * never sees the API host. Route handlers under `app/api/*` call these
 * functions; components call the route handlers.
 *
 * Live cached backend data is the default. Only explicit API_MODE=fixtures
 * reads files from `web/fixtures`
 * and validates it against the same schema the live API must satisfy, so a
 * contract drift fails a test instead of reaching the screen.
 */

export type ApiMode = "fixtures" | "live";

export class ApiClientError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly fieldErrors?: FieldError[],
    readonly retryAfter?: string,
  ) {
    super(message);
    this.name = "ApiClientError";
  }
}

export class FixtureUnavailableError extends ApiClientError {
  constructor(message: string) {
    super(message, 404, "fixture_unavailable");
    this.name = "FixtureUnavailableError";
  }
}

function configuredMode(): ApiMode {
  const mode = process.env.API_MODE ?? "live";
  if (mode !== "live" && mode !== "fixtures") {
    throw new Error("API_MODE must be live or fixtures. No data source was selected.");
  }
  return mode;
}

const MODE = configuredMode();

const FIXTURES_DIR = process.env.FIXTURES_DIR ?? path.join(process.cwd(), "fixtures");

/** Run ids the fixture generator writes, in the order the Lab screen offers them. */
const FIXTURE_RUNS = {
  "run-synthetic": "run-synthetic.json",
  "run-dead-pool": "run-dead-pool.json",
  "run-liquidation": "run-liquidation.json",
  "run-short": "run-short.json",
  "run-replay-spot": "replay/v1/run-replay-spot/run.json",
  "run-replay-margin": "replay/v1/run-replay-margin/run.json",
  "run-replay-short": "replay/v1/run-replay-short/run.json",
  "run-replay-liquidation": "replay/v1/run-replay-liquidation/run.json",
} as const;

const REPLAY_FIXTURE_IDS = ["run-replay-spot", "run-replay-margin", "run-replay-short", "run-replay-liquidation"] as const;

export function isReplayFixtureId(id: string): boolean {
  return REPLAY_FIXTURE_IDS.some((known) => known === id);
}

type FixtureRunId = keyof typeof FIXTURE_RUNS;

export function apiMode(): ApiMode {
  return MODE;
}

function isFixtureRunId(value: string): value is FixtureRunId {
  return Object.prototype.hasOwnProperty.call(FIXTURE_RUNS, value);
}

async function readFixture<Schema extends z.ZodType>(
  file: string,
  schema: Schema,
): Promise<z.infer<Schema>> {
  let raw: string;
  try {
    raw = await readFile(path.join(/* turbopackIgnore: true */ FIXTURES_DIR, file), "utf8");
  } catch {
    throw new FixtureUnavailableError(
      `fixture ${file} is missing; run pnpm --dir web fixtures`,
    );
  }
  return parse(schema, JSON.parse(raw), file);
}

function parse<Schema extends z.ZodType>(
  schema: Schema,
  value: unknown,
  source: string,
): z.infer<Schema> {
  const parsed = schema.safeParse(value);
  if (parsed.success) {
    return parsed.data;
  }
  const first = parsed.error.issues[0];
  const where = first ? `${first.path.join(".") || "(root)"}: ${first.message}` : "invalid";
  throw new ApiClientError(`contract mismatch in ${source} at ${where}`, 0, "contract_mismatch");
}

async function apiFetch<Schema extends z.ZodType>(
  route: string,
  schema: Schema,
  init?: RequestInit,
): Promise<z.infer<Schema>> {
  // Assigned by the retry loop below on every non-throwing exit.
  let response!: Response;
  const headers: Record<string, string> = { accept: "application/json" };
  if (init?.body) {
    headers["content-type"] = "application/json";
  }
  const forwardedHeaders = new Headers(init?.headers);
  if (/^\/api\/runs(?:[/?]|$)/.test(route) && !forwardedHeaders.has("cookie")) {
    const jar = await cookies();
    const values = ["sslab_session", "sslab_strategy_guest", "sslab_judge"].flatMap((name) => {
      const value = jar.get(name)?.value;
      return value === undefined ? [] : [`${name}=${encodeURIComponent(value)}`];
    });
    if (values.length) headers.cookie = values.join("; ");
  }
  // The hosted backend sleeps when idle; its first answer can arrive after a
  // cold start longer than one attempt. Idempotent reads retry once, writes
  // never retry.
  const method = (init?.method ?? "GET").toUpperCase();
  const attempts = method === "GET" && !init?.body ? 2 : 1;
  const attemptFetch = async (): Promise<Response> => fetch(`${backendBaseUrl()}${route}`, {
    ...init,
    signal: init?.signal ?? AbortSignal.timeout(40_000),
    redirect: "error",
    cache: "no-store",
    headers: { ...headers, ...Object.fromEntries(forwardedHeaders) },
  });
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      response = await attemptFetch();
      break;
    } catch {
      if (attempt + 1 >= attempts) {
        throw new ApiClientError(
          "The research service did not answer. Check Runs before retrying.",
          503,
          "backend_unreachable",
        );
      }
      await new Promise((resolve) => setTimeout(resolve, 1_000));
    }
  }

  if (!response.ok) {
    const body = await response.text();
    let code: string | undefined;
    let message = `request failed with ${response.status}`;
    let fieldErrors: FieldError[] | undefined;
    try {
      const parsed = JSON.parse(body) as {
        error?: { code?: string; message?: string; field_errors?: FieldError[] };
      };
      code = parsed.error?.code;
      message = parsed.error?.message ?? message;
      fieldErrors = parsed.error?.field_errors;
    } catch {
      // A non-JSON body is a platform error page (e.g. Render's HTML 502
      // while an instance restarts), not API copy: never render it raw.
      if (body.trim()) {
        message = `The research service returned an error (${response.status}). Retry shortly.`;
      }
    }
    throw new ApiClientError(message, response.status, code, fieldErrors, response.headers.get("retry-after") ?? undefined);
  }

  return parse(schema, await response.json(), route);
}

function fixtureFileFor(runId: string): string {
  if (!isFixtureRunId(runId)) {
    throw new FixtureUnavailableError(`no fixture for run ${runId}`);
  }
  return FIXTURE_RUNS[runId];
}

// Health -------------------------------------------------------------------

export async function health() {
  if (MODE === "live") {
    return apiFetch("/api/health", HealthResponseSchema);
  }
  const run = await getRun("run-synthetic");
  return {
    status: "ok" as const,
    mode: MODE,
    engine_version: run.result.engine_version,
    time: Math.floor(Date.now() / 1000),
  };
}

// Runs ---------------------------------------------------------------------

export interface RunListQuery {
  /** Backend bound is 1 to 200. Omitted means the backend default of 50. */
  limit?: number;
  /** Zero based. */
  offset?: number;
}

export async function listRuns(query: RunListQuery = {}): Promise<RunSummary[]> {
  if (MODE === "live") {
    const params = new URLSearchParams();
    if (query.limit !== undefined) params.set("limit", String(query.limit));
    if (query.offset !== undefined) params.set("offset", String(query.offset));
    const search = params.toString();
    return (
      await apiFetch(`/api/runs${search === "" ? "" : `?${search}`}`, RunsListSchema)
    ).runs;
  }
  const original = (await readFixture("runs-list.json", RunsListSchema)).runs;
  const replay = await readFixture("replay/v1/runs-list.json", RunsListSchema);
  const all = [...replay.runs, ...original];
  const offset = query.offset ?? 0;
  return query.limit === undefined ? all.slice(offset) : all.slice(offset, offset + query.limit);
}

export async function getReplayDescriptor(runId: string, cookie?: string): Promise<ReplayDescriptor> {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/replay/v1`, ReplayDescriptorSchema, {
      headers: cookie === undefined ? {} : { cookie },
    });
  }
  if (isReplayFixtureId(runId)) {
    return readFixture(`replay/v1/${runId}/descriptor.json`, ReplayDescriptorSchema);
  }
  const run = await getRun(runId);
  return ReplayDescriptorSchema.parse({
    schema: "replay/v1", run_id: runId, status: "unavailable", reason: "notRecorded",
    artifact_hash: null, manifest_hash: null, result_hash: run.result.result_hash,
    engine_version: run.result.engine_version, recorder_version: "none", trace_origin: "notRecorded",
    data_origin: "unknown", base_timeframe: run.result.base_timeframe,
    initial_equity_usd: run.result.initial_equity_usd, frame_count: 0, event_count: 0,
    pools: run.manifest.allocation.pool_ids.map((pool_id) => ({ pool_id })), chunks: [],
    code_commit: null, code_dirty: null,
    candle_hashes: run.manifest.candle_hashes, source_binding: null,
    indicators: [], trace_metadata: {},
    strategy: StrategySchema.parse(JSON.parse(run.manifest.strategy)),
    risk_config: run.manifest.risk_config, cost_model: run.manifest.cost_model,
    final_metrics: run.result.metrics,
    effective_input: {
      window_start: run.manifest.window_start,
      window_end: run.manifest.window_end,
      candle_count: null,
      pools: [],
    },
  });
}

export async function getReplayFrames(runId: string, artifactHash: string, start: number, cookie?: string): Promise<ReplayFramesResponse> {
  if (MODE === "live") {
    const params = new URLSearchParams({ artifact_hash: artifactHash, start: String(start), limit: "256" });
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/replay/v1/frames?${params}`, ReplayFramesResponseSchema, {
      headers: cookie === undefined ? {} : { cookie },
    });
  }
  if (!isReplayFixtureId(runId)) throw new FixtureUnavailableError("This historical run has no recorded replay trace.");
  const descriptor = await getReplayDescriptor(runId);
  if (descriptor.artifact_hash !== artifactHash) throw new ApiClientError("The replay identity changed. Reload this run.", 409, "traceMismatch");
  const chunk = descriptor.chunks.find((item) => item.start_frame === start);
  if (chunk === undefined) throw new ApiClientError("That replay range is not available.", 422, "invalid_replay_range");
  return readFixture(`replay/v1/${runId}/chunk-${chunk.index}.json`, ReplayFramesResponseSchema);
}

export async function getRun(runId: string): Promise<RunEnvelope> {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}`, RunDetailResponseSchema);
  }
  return readFixture(fixtureFileFor(runId), RunDetailResponseSchema);
}

export async function getRunTrades(runId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/trades`, TradesResponseSchema);
  }
  const run = await getRun(runId);
  return {
    run_id: run.run_id,
    total: run.result.trades.length,
    truncated: false,
    trades: run.result.trades,
  };
}

export async function getRunEquity(runId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/equity`, EquityResponseSchema);
  }
  const run = await getRun(runId);
  return { run_id: run.run_id, downsampled: false, points: run.result.equity };
}

export async function getRunIntents(runId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/intents`, IntentsResponseSchema);
  }
  const run = await getRun(runId);
  return { run_id: run.run_id, intents: run.result.intents };
}

export async function getRunRiskEvents(runId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/risk-events`, RiskEventsDocumentSchema);
  }
  if (isReplayFixtureId(runId)) {
    return readFixture(`replay/v1/${runId}/risk-events.json`, RiskEventsDocumentSchema);
  }
  const document = await readFixture("risk-events.json", RiskEventsDocumentSchema);
  if (document.run_id !== runId) {
    return { fixture: document.fixture, _proposed: document._proposed, run_id: runId, session_id: null, events: [] };
  }
  return document;
}

export async function createRun(
  request: CreateRunRequest,
  headers: Record<string, string> = {},
): Promise<z.infer<typeof CreateRunResponseSchema>> {
  if (MODE === "live") {
    return apiFetch("/api/runs", CreateRunResponseSchema, {
      method: "POST",
      body: JSON.stringify(request),
      headers,
      // Bounded runs execute in a child process; the hosted free instance
      // needs longer than the default read timeout to spawn and finish.
      signal: AbortSignal.timeout(55_000),
    });
  }
  // Fixtures mode cannot execute an arbitrary strategy. It returns the closest
  // stored run so the screen can be exercised end to end, and the UI says so.
  const runId: FixtureRunId =
    request.direction === "short" || request.direction === "both"
      ? "run-short"
      : request.leverage >= 10
        ? "run-liquidation"
        : "run-synthetic";
  return { run_id: runId, status: "succeeded" as const };
}

export async function reproduceRun(runId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/runs/${encodeURIComponent(runId)}/reproduce`, ReproduceResponseSchema, {
      method: "POST",
    });
  }
  const run = await getRun(runId);
  return {
    run_id: run.run_id,
    match: true,
    stored_hash: run.result.result_hash,
    replayed_hash: run.result.result_hash,
    first_difference: null,
    message: "Fixture replay. The engine was not executed.",
  };
}

export async function exportRun(runId: string, format: ExportFormat) {
  if (MODE === "live") {
    return apiFetch(
      `/api/runs/${encodeURIComponent(runId)}/export?format=${format}`,
      ExportResponseSchema,
    );
  }
  const run = await getRun(runId);
  const body = format === "json" ? JSON.stringify(run, null, 2) : toCsv(run);
  return {
    run_id: run.run_id,
    format,
    filename: `${run.run_id}.${format}`,
    content_type: format === "json" ? "application/json" : "text/csv",
    body,
  };
}

function toCsv(run: RunEnvelope): string {
  const header = [
    "pool_id",
    "entry_ts",
    "exit_ts",
    "side",
    "entry_price",
    "exit_price",
    "quantity",
    "entry_notional_usd",
    "fees_usd",
    "slippage_usd",
    "financing_usd",
    "pnl_usd",
    "exit_reason",
  ].join(",");
  const rows = run.result.trades.map((trade) =>
    [
      trade.pool_id,
      trade.entry_ts,
      trade.exit_ts,
      trade.side,
      trade.entry_price,
      trade.exit_price,
      trade.quantity,
      trade.entry_notional_usd,
      trade.fees_usd,
      trade.slippage_usd,
      trade.financing_usd,
      trade.pnl_usd,
      trade.exit_reason,
    ].join(","),
  );
  return [header, ...rows].join("\n");
}

// Universe -----------------------------------------------------------------

export async function getUniverseDiscovery(query: URLSearchParams) {
  return apiFetch(`/api/universe/discovery?${query}`, DiscoveryDocumentSchema, { signal: AbortSignal.timeout(15_000) });
}

export async function getUniversePool(poolId: string) {
  return apiFetch(`/api/universe/pools/${encodeURIComponent(poolId)}`, PoolDetailSchema, { signal: AbortSignal.timeout(15_000) });
}

export async function getUniverse(): Promise<UniverseDocument> {
  if (MODE === "live") {
    return apiFetch("/api/universe", UniverseDocumentSchema);
  }
  return readFixture("universe.json", UniverseDocumentSchema);
}

export async function listUniverses() {
  if (MODE === "live") {
    return apiFetch("/api/universes", UniversesListSchema);
  }
  const universe = await getUniverse();
  return {
    fixture: universe.fixture,
    universes: [
      {
        id: universe.id,
        universe_hash: universe.universe_hash,
        created_at: universe.created_at,
        pool_count: universe.pools.length,
        alive: universe.activity?.alive ?? 0,
        dead: universe.activity?.dead ?? 0,
        criteria: universe.criteria,
      },
    ],
  };
}

export async function getPools(query?: { q?: string; ranked?: boolean }, signal?: AbortSignal) {
  if (MODE === "live") {
    const params = new URLSearchParams();
    if (query?.q) params.set("q", query.q);
    if (query?.ranked) params.set("ranked", "true");
    return apiFetch(`/api/pools${params.size ? `?${params}` : ""}`, PoolsDocumentSchema, { signal });
  }
  return readFixture("pools.json", PoolsDocumentSchema);
}

export interface CandleQuery {
  timeframe?: string;
  /** Inclusive lower bound, epoch seconds. */
  start?: number;
  /** Exclusive upper bound, epoch seconds. Older pages end here. */
  end?: number;
  /** At most this many bars, taken from the newest end of the selection. */
  limit?: number;
}

/**
 * One pool's stored bars. A window is a real read of the cache: `end` and
 * `limit` page backwards through history that already exists, so a chart can
 * reveal older candles without the browser ever inventing one.
 */
export async function getCandles(poolId: string, query: CandleQuery = {}) {
  if (MODE === "live") {
    const params = new URLSearchParams({ include_metadata: "true" });
    if (query.timeframe !== undefined) params.set("timeframe", query.timeframe);
    if (query.start !== undefined) params.set("start", String(query.start));
    if (query.end !== undefined) params.set("end", String(query.end));
    if (query.limit !== undefined) params.set("limit", String(query.limit));
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return apiFetch(`/api/pools/${encodeURIComponent(poolId)}/candles${suffix}`, CandleSeriesSchema);
  }

  const series = await readFixture("candles.json", CandleSeriesSchema);
  if (series.pool_id !== poolId) {
    throw new FixtureUnavailableError(`no candle fixture for pool ${poolId}`);
  }
  let rows = series.candles;
  if (query.timeframe && query.timeframe !== series.timeframe) {
    const base = secondsOfTimeframeLabel(series.timeframe);
    const target = secondsOfTimeframeLabel(query.timeframe);
    if (base === null || target === null || target < base || target % base !== 0) {
      throw new FixtureUnavailableError(`the candle fixture cannot produce ${query.timeframe} bars`);
    }
    rows = completeCandleRows(rows, target, base);
  }
  if (query.start !== undefined) rows = rows.filter((row) => row.ts >= query.start!);
  if (query.end !== undefined) rows = rows.filter((row) => row.ts < query.end!);
  const hasMore = query.limit !== undefined && rows.length > query.limit;
  if (query.limit !== undefined) rows = rows.slice(-Math.max(1, query.limit));

  return { ...series, timeframe: query.timeframe ?? series.timeframe, candles: rows, has_more: hasMore };
}

export async function getIndicators() {
  if (MODE === "live") {
    return apiFetch("/api/indicators", IndicatorCatalogueSchema);
  }
  return readFixture("indicators.json", IndicatorCatalogueSchema);
}

export async function getDataset(poolId: string, query: URLSearchParams) {
  if (MODE !== "live") throw new FixtureUnavailableError("Dataset validation requires the real data service, not example runs.");
  return apiFetch(`/api/pools/${encodeURIComponent(poolId)}/dataset?${query.toString()}`, DatasetPreviewSchema);
}

export async function getRunDataset(runId: string) {
  return apiFetch(`/api/runs/${encodeURIComponent(runId)}/dataset`, DatasetPreviewSchema);
}

export async function getResearchPools(query: URLSearchParams) {
  if (MODE !== "live") throw new FixtureUnavailableError("Research eligibility requires the real data service, not example markets.");
  return apiFetch(`/api/research/pools?${query}`, ResearchPoolsSchema);
}

export async function getRiskPresets() {
  if (MODE === "live") {
    return apiFetch("/api/risk-presets", RiskPresetsDocumentSchema);
  }
  return readFixture("risk-presets.json", RiskPresetsDocumentSchema);
}

// Paper --------------------------------------------------------------------

export async function getPaperSession() {
  if (MODE === "live") {
    return apiFetch("/api/paper/sessions/current", PaperSessionSchema);
  }
  return readFixture("paper-session.json", PaperSessionSchema);
}

export async function getPaperEvents() {
  if (MODE === "live") {
    return apiFetch("/api/paper/sessions/current/events", PaperEventsDocumentSchema);
  }
  return readFixture("paper-events.json", PaperEventsDocumentSchema);
}

export async function startPaperSession(request: PaperCreateRequest) {
  if (MODE === "live") {
    return apiFetch("/api/paper/sessions", PaperCreateResponseSchema, {
      method: "POST",
      body: JSON.stringify(request),
    });
  }
  const session = await getPaperSession();
  return { session_id: session.id, status: session.status };
}

export async function pausePaperSession(sessionId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/paper/sessions/${encodeURIComponent(sessionId)}/pause`, PaperActionResponseSchema, {
      method: "POST",
      body: JSON.stringify({}),
    });
  }
  return { session_id: sessionId, status: "paused" as const };
}

export async function killPaperSession(sessionId: string, reason?: string) {
  if (MODE === "live") {
    return apiFetch(`/api/paper/sessions/${encodeURIComponent(sessionId)}/kill`, PaperActionResponseSchema, {
      method: "POST",
      body: JSON.stringify(reason ? { reason } : {}),
    });
  }
  return { session_id: sessionId, status: "killed" as const };
}

export async function verifyPaperSession(sessionId: string) {
  if (MODE === "live") {
    return apiFetch(`/api/paper/sessions/${encodeURIComponent(sessionId)}/verify`, PaperVerifyResponseSchema, {
      method: "POST",
    });
  }
  const session = await getPaperSession();
  return {
    session_id: sessionId,
    verified: session.replay.verified,
    bars: session.replay.bars,
    trades: session.replay.trades,
    first_difference: session.replay.first_difference,
  };
}

// Wallet -------------------------------------------------------------------

export async function requestNonce(address: string) {
  if (MODE === "live") {
    return apiFetch("/api/auth/nonce", NonceResponseSchema, {
      method: "POST",
      body: JSON.stringify({ address }),
    });
  }
  const issued = Math.floor(Date.now() / 1000);
  return {
    nonce: `fixture-${address.slice(0, 8)}-${issued}`,
    message: `Sign in to Strategy Lab (fixtures).\nAddress: ${address}\nNonce: fixture-${address.slice(0, 8)}-${issued}`,
    expires_at: issued + 300,
  };
}

export async function verifySignIn(address: string, signature: string, message: string) {
  if (MODE === "live") {
    return apiFetch("/api/auth/verify", SignInVerifyResponseSchema, {
      method: "POST",
      body: JSON.stringify({ address, signature, message }),
    });
  }
  return { address, expires_at: Math.floor(Date.now() / 1000) + 86_400 };
}

export async function getSession() {
  if (MODE === "live") {
    return apiFetch("/api/auth/session", SessionResponseSchema);
  }
  return { address: null, expires_at: null };
}

export async function signOut() {
  if (MODE === "live") {
    return apiFetch("/api/auth/session", SessionResponseSchema, { method: "DELETE" });
  }
  return { address: null, expires_at: null };
}

// Anchor -------------------------------------------------------------------

export async function prepareAnchor(runId: string, cluster: "devnet" | "mainnet-beta") {
  if (MODE === "live") {
    return apiFetch("/api/anchor/prepare", AnchorPrepareResponseSchema, {
      method: "POST",
      body: JSON.stringify({ run_id: runId, cluster }),
    });
  }
  const run = await getRun(runId);
  const prefix = cluster === "devnet" ? "SL-DEV" : "SL-MAIN";
  return {
    run_id: runId,
    memo: `${prefix}:${runId.slice(0, 8)}:${run.result.result_hash.slice(0, 32)}`,
    memo_program_id: "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
    cluster,
    result_hash: run.result.result_hash,
  };
}

export async function confirmAnchor(runId: string, signature: string, cluster: "devnet" | "mainnet-beta") {
  if (MODE === "live") {
    return apiFetch("/api/anchor/confirm", AnchorConfirmResponseSchema, {
      method: "POST",
      body: JSON.stringify({ run_id: runId, signature, cluster }),
    });
  }
  return {
    run_id: runId,
    signature,
    cluster,
    confirmed_at: Math.floor(Date.now() / 1000),
  };
}

export async function verifyAnchor(signature: string, cluster: "devnet" | "mainnet-beta") {
  if (MODE === "live") {
    return apiFetch(
      `/api/anchor/verify/${encodeURIComponent(signature)}?cluster=${cluster}`,
      AnchorVerifyResponseSchema,
    );
  }
  return {
    signature,
    cluster,
    run_id: null,
    memo: null,
    stored_hash: null,
    recomputed_hash: null,
    match: false,
    explorer_url: `https://explorer.solana.com/tx/${signature}?cluster=${cluster}`,
  };
}
