import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const session = vi.hoisted(() => ({ value: "synthetic-owner-one" as string | undefined, guest: undefined as string | undefined }));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) => {
      const value = name === "sslab_session" ? session.value : name === "sslab_strategy_guest" ? session.guest : undefined;
      return value === undefined ? undefined : { value };
    },
  }),
}));

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("API_MODE", "live");
  session.value = "synthetic-owner-one";
  session.guest = undefined;
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("run ownership forwarding", { timeout: 30_000 }, () => {
  it.each([
    ["wallet", "sslab_session=synthetic-owner-one"],
    ["guest", "sslab_strategy_guest=synthetic-guest"],
  ])("keeps the %s identity on paged history and its truncation probe", async (kind, cookie) => {
    // #given
    if (kind === "guest") {
      session.value = undefined;
      session.guest = "synthetic-guest";
    }
    const reads: (string | null)[][] = [];
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      reads.push([new URL(url).search, new Headers(init.headers).get("cookie"), init.cache ?? null]);
      return Response.json({ runs: [] });
    });
    const { listRuns } = await import("@/lib/api/client");
    // #when
    await listRuns({ limit: 200, offset: 0 });
    await listRuns({ limit: 1, offset: 200 });
    // #then
    expect(reads).toEqual([["?limit=200&offset=0", cookie, "no-store"], ["?limit=1&offset=200", cookie, "no-store"]]);
  });

  it("forwards a guest identity for run reads without exposing it in the response", async () => {
    // #given
    session.value = undefined;
    session.guest = "synthetic-guest";
    const request = vi.fn<typeof fetch>().mockResolvedValue(Response.json({runs: []}));
    vi.stubGlobal("fetch", request);
    const client = await import("@/lib/api/client");
    // #when
    await client.listRuns();
    // #then
    expect(new Headers(request.mock.calls[0]?.[1]?.headers).get("cookie"))
      .toBe("sslab_strategy_guest=synthetic-guest");
  });
  it("forwards the current server session for every run read and reproduction", async () => {
    // #given an owner request and a backend refusal to avoid synthetic success data
    const request = vi.fn<typeof fetch>().mockImplementation(async () => Response.json(
      { error: { code: "not_found", message: "No accessible run was found." } }, { status: 404 },
    ));
    vi.stubGlobal("fetch", request);
    const client = await import("@/lib/api/client");
    const operations = [
      () => client.listRuns(),
      () => client.getRun("private-run"),
      () => client.getRunTrades("private-run"),
      () => client.getRunEquity("private-run"),
      () => client.getRunIntents("private-run"),
      () => client.getRunRiskEvents("private-run"),
      () => client.exportRun("private-run", "json"),
      () => client.reproduceRun("private-run"),
    ];
    // #when all run requests are made
    for (const operation of operations) await expect(operation()).rejects.toBeInstanceOf(client.ApiClientError);
    // #then credentials remain backend-only and every request is uncacheable
    expect(request.mock.calls.map(([, init]) => ({
      cookie: new Headers(init?.headers).get("cookie"), cache: init?.cache,
    }))).toEqual(operations.map(() => ({ cookie: "sslab_session=synthetic-owner-one", cache: "no-store" })));
  });

  it("reads cookies per request and never reuses a previous owners cookie", async () => {
    // #given a session that changes between requests
    const request = vi.fn<typeof fetch>().mockImplementation(async () => Response.json({ runs: [] }));
    vi.stubGlobal("fetch", request);
    const client = await import("@/lib/api/client");
    // #when the owner changes and then signs out
    await client.listRuns();
    session.value = "synthetic-owner-two";
    await client.listRuns();
    session.value = undefined;
    await client.listRuns();
    // #then no module-level credentials survive either transition
    expect(request.mock.calls.map(([, init]) => new Headers(init?.headers).get("cookie")))
      .toEqual(["sslab_session=synthetic-owner-one", "sslab_session=synthetic-owner-two", null]);
  });

  it("preserves an explicitly supplied replay cookie over implicit request cookies", async () => {
    // #given a replay call whose caller supplied its verified session
    const request = vi.fn<typeof fetch>().mockResolvedValue(Response.json(
      { error: { code: "not_found", message: "No accessible run was found." } }, { status: 404 },
    ));
    vi.stubGlobal("fetch", request);
    const client = await import("@/lib/api/client");
    // #when the descriptor is requested
    await expect(client.getReplayDescriptor("private-run", "sslab_session=explicit"))
      .rejects.toBeInstanceOf(client.ApiClientError);
    // #then the supplied cookie is not overwritten
    expect(new Headers(request.mock.calls[0]?.[1]?.headers).get("cookie"))
      .toBe("sslab_session=explicit");
  });
});
