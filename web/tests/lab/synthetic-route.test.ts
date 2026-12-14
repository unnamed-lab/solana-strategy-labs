import { afterEach, describe, expect, it, vi } from "vitest";

import { POST } from "@/app/api/synthetic/route";

const config = { name: "Synthetic test", seed: 42, start: "2026-06-01", timeframe: "15m", mode: "focused", scenario: "clean", starting_price: 100, noise: 0.15, gaps: false };
const requestBody = { config, detect: true, audit: false, derived_timeframe: null };
function request(body: unknown = requestBody, origin: string | null = "http://localhost"): Request {
  return new Request("http://localhost/api/synthetic", { method: "POST", headers: { "content-type": "application/json", ...(origin ? { origin } : {}) }, body: JSON.stringify(body) });
}
afterEach(() => vi.unstubAllGlobals());

describe("synthetic same-origin bounded proxy", () => {
  it.each([null, "https://other.example"])("refuses foreign or absent origin %s", async origin => {
    // #given
    const fetch = vi.fn(); vi.stubGlobal("fetch", fetch);
    // #when
    const response = await POST(request(requestBody, origin));
    // #then
    expect([response.status, fetch.mock.calls.length]).toEqual([403, 0]);
  });
  it("refuses oversized bodies by actual streamed bytes", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn());
    // #when
    const response = await POST(request({ config: { ...config, name: "é".repeat(4096) } }));
    // #then
    expect(response.status).toBe(413);
  });
  it("refuses invalid configurations without forwarding", async () => {
    // #given
    const fetch = vi.fn(); vi.stubGlobal("fetch", fetch);
    // #when
    const response = await POST(request({ ...requestBody, config: { ...config, seed: -1 } }));
    // #then
    expect([response.status, fetch.mock.calls.length]).toEqual([422, 0]);
  });
  it("never displays a malformed benchmark", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ precision: 1 })));
    // #when
    const response = await POST(request());
    // #then
    expect(response.status).toBe(502);
  });
  it("keeps safe retry advice on backend rate limiting", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ error: { message: "Try again shortly." } }, { status: 429, headers: { "Retry-After": "45" } })));
    // #when
    const response = await POST(request());
    // #then
    expect([response.status, response.headers.get("Retry-After")]).toEqual([429, "45"]);
  });
  it("does not expose transport exception details", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("private internal address")));
    // #when
    const response = await POST(request());
    // #then
    expect([response.status, JSON.stringify(await response.json()).includes("private internal address")]).toEqual([503, false]);
  });
});
