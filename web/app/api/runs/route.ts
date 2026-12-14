import { NextResponse } from "next/server";

import {
  ApiClientError,
  FixtureUnavailableError,
  apiMode,
  createRun,
  getRun,
  getRunRiskEvents,
  listRuns,
} from "@/lib/api/client";
import { appOrigin, strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { CreateRunRequestSchema, formatIssues, type FieldError } from "@/lib/contract";

/*
 * The only endpoint the Lab calls. It holds the fixture paths and, in live mode,
 * the engine host. The browser never sees either, and the CoinGecko key never
 * enters this process.
 */

export const dynamic = "force-dynamic";

function fail(status: number, code: string, message: string, fieldErrors?: FieldError[]) {
  return NextResponse.json(
    { error: { code, message, ...(fieldErrors && fieldErrors.length > 0 ? { field_errors: fieldErrors } : {}) } },
    { status },
  );
}

export async function GET() {
  try {
    const runs = await listRuns();
    return NextResponse.json({ mode: apiMode(), runs });
  } catch (error) {
    return fromError(error);
  }
}

export async function POST(request: Request) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return fail(400, "invalid_json", "The request body is not JSON.");
  }

  const parsed = CreateRunRequestSchema.safeParse(body);
  if (!parsed.success) {
    return fail(
      400,
      "invalid_ticket",
      "The ticket does not describe a run the engine accepts.",
      formatIssues(parsed.error),
    );
  }

  try {
    const headers: Record<string, string> = { origin: appOrigin(request) };
    for (const name of ["cookie", "x-strategy-csrf", "sec-fetch-site"]) {
      const value = request.headers.get(name);
      if (value !== null) headers[name] = value;
    }
    const created = await createRun(parsed.data, headers);
    const [run, risk] = await Promise.all([getRun(created.run_id), getRunRiskEvents(created.run_id)]);
    const fixture = apiMode() === "fixtures";

    return NextResponse.json({
      mode: apiMode(),
      run,
      risk_events: risk.events,
      notice: fixture
        ? "Fixtures mode. The stored run closest to this ticket was loaded, not executed. Every number below came from the real engine when the fixtures were generated."
        : null,
    });
  } catch (error) {
    return fromError(error);
  }
}

function fromError(error: unknown): NextResponse {
  if (error instanceof FixtureUnavailableError) {
    return fail(404, error.code ?? "fixture_unavailable", error.message);
  }
  if (error instanceof ApiClientError) {
    const response = fail(error.status >= 400 && error.status <= 599 ? error.status : 502, error.code ?? "api_error", error.message, error.fieldErrors);
    if (error.retryAfter) response.headers.set("retry-after", error.retryAfter);
    return response;
  }
  return fail(
    500,
    "internal_error",
    "The lab could not confirm the result. Check Runs before retrying.",
  );
}
