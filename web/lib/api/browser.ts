import { z } from "zod";
import { sameStrategyMeaning } from "@/lib/ai/strategy";
import { getStrategySession, SavedStrategyApiError } from "./strategies";

import {
  ApiErrorSchema,
  CandleSeriesSchema,
  RiskEventSchema,
  RunEnvelopeSchema,
  StrategySchema,
  type CreateRunRequest,
  type FieldError,
} from "@/lib/contract";

/**
 * The browser never reaches the data door directly. It calls the app's own
 * route handlers, which hold the CoinGecko key, the fixture paths and the
 * engine client. This module is the typed half of that seam.
 */

export class BrowserApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly fieldErrors: FieldError[] = [],
  ) {
    super(message);
    this.name = "BrowserApiError";
  }
}

export const LabRunResponseSchema = z.strictObject({
  mode: z.enum(["fixtures", "live"]),
  run: RunEnvelopeSchema,
  risk_events: z.array(RiskEventSchema),
  notice: z.string().nullable(),
});
export type LabRunResponse = z.infer<typeof LabRunResponseSchema>;

function sameSettings(expected: object | undefined, actual: object): boolean {
  if (!expected) return true;
  // JSON documents may arrive with keys sorted by the persistence layer.
  const ordered = (value: object): string => JSON.stringify(value, (_key, item: unknown) =>
    item && typeof item === "object" && !Array.isArray(item)
      ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => a.localeCompare(b))) : item);
  return ordered(expected) === ordered(actual);
}

function reviewedRun(request: CreateRunRequest, completed: LabRunResponse): boolean {
  const { manifest, result } = completed.run;
  const pool = request.pool_ids?.[0];
  const dataset = pool ? manifest.validation.datasets?.[pool] : undefined;
  if (!dataset || !request.dataset || completed.mode !== "live" || dataset.fingerprint !== request.dataset.fingerprint
    || dataset.requested_start !== request.dataset.start || dataset.requested_end !== request.dataset.end
    || dataset.pool_id !== pool || dataset.timeframe !== request.strategy.baseTimeframe
    || result.pool_id !== pool || manifest.result_hash !== result.result_hash
    || manifest.strategy_hash !== result.strategy_hash || manifest.risk_hash !== result.risk_hash
    || manifest.initial_equity_usd !== request.initial_equity_usd || !sameSettings(request.costs, manifest.cost_model)
    || !sameSettings(request.risk, manifest.risk_config)) return false;
  try {
    return sameStrategyMeaning(request.strategy, StrategySchema.parse(JSON.parse(manifest.strategy)));
  } catch { return false; }
}

export async function postRun(request: CreateRunRequest, mode: "live" | "fixtures" = "live"): Promise<LabRunResponse> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  if (mode === "live") {
    try {
      const session = await getStrategySession();
      headers["x-strategy-csrf"] = session.csrf_token;
    } catch (error) {
      if (error instanceof SavedStrategyApiError) throw new BrowserApiError(error.message, error.status, "session_unavailable");
      throw new BrowserApiError("The session could not be refreshed. Retry before starting a run.", 503, "session_unavailable");
    }
  }
  const response = await fetch("/api/runs", {
    method: "POST",
    headers,
    body: JSON.stringify(request),
  });

  const body: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(body);
    if (parsed.success) {
      throw new BrowserApiError(
        parsed.data.error.message,
        response.status,
        parsed.data.error.code,
        parsed.data.error.field_errors ?? [],
      );
    }
    throw new BrowserApiError(
      "The lab could not read the answer. Try again, and check the console if it repeats.",
      response.status,
      "unreadable_response",
    );
  }

  const parsed = LabRunResponseSchema.safeParse(body);
  if (!parsed.success) {
    throw new BrowserApiError(
      "The run response did not match the contract. This is a bug, not a bad ticket.",
      200,
      "contract_mismatch",
    );
  }
  if (mode === "live" && request.dataset && !reviewedRun(request, parsed.data)) {
    throw new BrowserApiError("The result differs from the reviewed setup. Check Runs before retrying.", 502, "run_mismatch");
  }
  return parsed.data;
}

export const CandleResponseSchema = z.strictObject({
  mode: z.enum(["fixtures", "live"]),
  series: CandleSeriesSchema.nullable(),
  notice: z.string().nullable(),
  /** True when the page came back full: older bars may exist, not that they do. */
  has_more: z.boolean(),
  oldest_ts: z.number().int().nonnegative().nullable(),
  limit: z.number().int().positive(),
});
export type CandleResponse = z.infer<typeof CandleResponseSchema>;

export interface CandleRequest {
  /** Exclusive upper bound: the oldest bar already held. */
  before?: number;
  limit?: number;
  timeframe?: string;
}

/**
 * One pool's stored bars. A missing series comes back as `series: null` with a
 * notice, so the chart can say what is missing rather than render nothing.
 * `before` pages backwards through genuine history.
 */
export async function getCandleSeries(
  poolId: string,
  request: CandleRequest = {},
): Promise<CandleResponse> {
  const params = new URLSearchParams({ pool: poolId });
  if (request.before !== undefined) params.set("before", String(request.before));
  if (request.limit !== undefined) params.set("limit", String(request.limit));
  if (request.timeframe !== undefined) params.set("timeframe", request.timeframe);

  const response = await fetch(`/api/candles?${params.toString()}`, {
    cache: "no-store",
  });

  const body: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(body);
    throw new BrowserApiError(
      parsed.success ? parsed.data.error.message : "The candle series could not be read.",
      response.status,
      parsed.success ? parsed.data.error.code : "candles_unavailable",
    );
  }

  const parsed = CandleResponseSchema.safeParse(body);
  if (!parsed.success) {
    throw new BrowserApiError(
      "The candle response did not match the contract. This is a bug, not a bad pool.",
      200,
      "contract_mismatch",
    );
  }
  return parsed.data;
}
