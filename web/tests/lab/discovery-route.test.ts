import { afterEach, beforeEach, expect, it, vi } from "vitest";

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("API_MODE", "live");
  vi.stubEnv("SITE_URL", "");
});

async function POST(input: Request): Promise<Response> {
  const route = await import("@/app/api/research/discovery/route");
  return route.POST(input);
}

function request(body: unknown, origin = "http://localhost"): Request {
  return new Request("http://localhost/api/research/discovery", { method: "POST", body: JSON.stringify(body),
    headers: { origin, "content-type": "application/json", "x-strategy-csrf": "test", cookie: "session=test" } });
}

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

it("keeps example mode offline", async () => {
  // #given
  vi.stubEnv("API_MODE", "fixtures");
  const send = vi.fn(); vi.stubGlobal("fetch", send);
  // #when / #then
  expect([(await POST(request({ q: "SOL" }))).status, send.mock.calls.length]).toEqual([403, 0]);
});

it.each([["http://localhost", { q: "", page: 1 }, 422], ["http://localhost", { q: "SOL", page: 11 }, 422],
  ["https://other.example", { q: "SOL" }, 403]] as const)("blocks invalid discovery before dispatch: %s %j", async (origin, body, status) => {
  // #given
  const send = vi.fn(); vi.stubGlobal("fetch", send);
  // #when / #then
  expect([(await POST(request(body, origin))).status, send.mock.calls.length]).toEqual([status, 0]);
});

it("preserves the CSRF session and distinguishes a valid empty discovery", async () => {
  // #given
  const body = { q: "SPCXx", page: 1, pools: [], observed_at: 1750000000, skipped: 0, has_more: false, cache_hit: false, source: "coingecko", network: "solana" };
  const send = vi.fn().mockResolvedValue(Response.json(body)); vi.stubGlobal("fetch", send);
  // #when
  const response = await POST(request({ q: body.q }));
  // #then
  const [url, init] = send.mock.calls[0]!;
  expect([new URL(url).pathname, init.headers.get("x-strategy-csrf"), init.headers.get("cookie"), await response.json()])
    .toEqual(["/api/research/discovery", "test", "session=test", body]);
});

it("refuses to show an answer for an earlier search", async () => {
  // #given / #when / #then
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ q: "earlier", page: 1, pools: [], observed_at: 1750000000,
    skipped: 0, has_more: false, cache_hit: false, source: "coingecko", network: "solana" })));
  expect((await POST(request({ q: "latest" }))).status).toBe(502);
});
