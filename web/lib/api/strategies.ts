import {
  ApiErrorSchema,
  CreateSavedStrategySchema,
  SavedStrategiesSchema,
  SavedStrategyEnvelopeSchema,
  StrategySchema,
  StrategySessionSchema,
  UpdateSavedStrategySchema,
  type SavedStrategy,
  type Strategy,
} from "@/lib/contract";

export class SavedStrategyApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "SavedStrategyApiError";
  }
}

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;

/** Matches the backend's maximum `limit`, so a full page means "ask again". */
const SAVED_STRATEGY_PAGE_SIZE = 100;
/** Backend stores at most 100 drafts per owner; the cap only guards a runaway loop. */
const SAVED_STRATEGY_MAX_PAGES = 10;

async function requestJson<T>(url: string, schema: { safeParse(value: unknown): { success: true; data: T } | { success: false } }, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { cache: "no-store", ...init });
  } catch {
    throw new SavedStrategyApiError("Saved strategies are offline. Check the connection and retry.", 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsed = ApiErrorSchema.safeParse(body);
    const code = parsed.success ? parsed.data.error.code : null;
    if (code === "origin_refused") {
      throw new SavedStrategyApiError("This workspace address is not approved for saved strategies or runs. Open the configured app address or ask the administrator to check the web origin.", response.status);
    }
    if (code === "csrf_refused") {
      csrfToken = null;
      throw new SavedStrategyApiError("Your session changed. Check that you are in the right workspace, then retry to refresh the session.", response.status);
    }
    throw new SavedStrategyApiError(
      parsed.success ? parsed.data.error.message : "Saved strategies could not be read. Retry in a moment.",
      response.status,
    );
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) throw new SavedStrategyApiError("Saved strategy response did not match its contract.", 502);
  return parsed.data;
}

export async function listSavedStrategies(): Promise<SavedStrategy[]> {
  await getCsrfToken();
  /*
   * The backend pages drafts at 100 per request and stores at most 100 per
   * owner, but the route defaults to 50, so ask for the ceiling and keep
   * paging until a short page proves the list is complete.
   */
  const collected = new Map<string, SavedStrategy>();
  for (let page = 0; page < SAVED_STRATEGY_MAX_PAGES; page += 1) {
    const query = new URLSearchParams({
      limit: String(SAVED_STRATEGY_PAGE_SIZE),
      offset: String(page * SAVED_STRATEGY_PAGE_SIZE),
    });
    const { strategies } = await requestJson(`/api/strategies?${query.toString()}`, SavedStrategiesSchema);
    const previous = collected.size;
    for (const strategy of strategies) collected.set(strategy.id, strategy);
    if (strategies.length < SAVED_STRATEGY_PAGE_SIZE) return [...collected.values()];
    if (collected.size === previous) break;
  }
  throw new SavedStrategyApiError("Could not verify the full list of saved strategies. Retry the read.", 502);
}

export async function createSavedStrategy(document: Strategy, builder?: Record<string, unknown>): Promise<SavedStrategy> {
  const token = await getCsrfToken();
  const body = CreateSavedStrategySchema.parse({ document, builder });
  return (await requestJson("/api/strategies", SavedStrategyEnvelopeSchema, {
    method: "POST",
    headers: { "content-type": "application/json", "x-strategy-csrf": token },
    body: JSON.stringify(body),
  })).strategy;
}

export async function updateSavedStrategy(
  id: string,
  expectedRevision: number,
  changes: { document?: Strategy; archived?: boolean; builder?: Record<string, unknown> },
): Promise<SavedStrategy> {
  const token = await getCsrfToken();
  const body = UpdateSavedStrategySchema.parse({ ...changes, expected_revision: expectedRevision });
  return (await requestJson(`/api/strategies/${encodeURIComponent(id)}`, SavedStrategyEnvelopeSchema, {
    method: "PATCH",
    headers: { "content-type": "application/json", "x-strategy-csrf": token },
    body: JSON.stringify(body),
  })).strategy;
}

export async function getSavedStrategy(id: string): Promise<SavedStrategy> {
  await getCsrfToken();
  const envelope = await requestJson(`/api/strategies/${encodeURIComponent(id)}`, SavedStrategyEnvelopeSchema);
  return { ...envelope.strategy, document: StrategySchema.parse(envelope.strategy.document) };
}

/** Refresh before a live run, since signing in can replace the session cookie. */
export async function getStrategySession(): Promise<{ csrf_token: string }> {
  const session = await requestJson("/api/strategies/session", StrategySessionSchema);
  csrfToken = session.csrf_token;
  return session;
}

async function getCsrfToken(): Promise<string> {
  if (csrfToken !== null) return csrfToken;
  csrfRequest ??= requestJson("/api/strategies/session", StrategySessionSchema)
    .then((session) => {
      csrfToken = session.csrf_token;
      return session.csrf_token;
    })
    .finally(() => {
      csrfRequest = null;
    });
  return csrfRequest;
}
