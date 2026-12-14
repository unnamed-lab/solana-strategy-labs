import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { postRun } from "@/lib/api/browser";
import run from "@/fixtures/run-synthetic.json";
import { CreateRunRequestSchema } from "@/lib/contract";
import { buildStrategy, DEFAULT_TICKET } from "@/lib/lab/ticket";

const fetchMock = vi.fn<typeof fetch>();
const request = CreateRunRequestSchema.parse({ strategy: buildStrategy(DEFAULT_TICKET), pool_ids: ["pool_test"] });
const refusedRun = (): Response => Response.json({ error: { code: "synthetic_refusal", message: "Synthetic test refusal, no run created" } }, { status: 422 });

beforeEach(() => { fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); });
afterEach(() => { vi.unstubAllGlobals(); });

describe("run session CSRF", () => {
  it("rejects unrelated rules returned for a dataset-bound request", async () => {
    // #given
    fetchMock.mockResolvedValueOnce(Response.json({ csrf_token: "a".repeat(64) }))
      .mockResolvedValueOnce(Response.json({ mode: "live", run, risk_events: [], notice: null }));
    // #when / #then
    await expect(postRun({ ...request, dataset: { start: 0, end: 90000, fingerprint: "b".repeat(64), allow_partial: false } }))
      .rejects.toMatchObject({ code: "run_mismatch" });
  });
  it("refreshes the session and forwards its current CSRF token before a live run", async () => {
    // #given
    const token = "a".repeat(64);
    fetchMock.mockResolvedValueOnce(Response.json({ csrf_token: token })).mockResolvedValueOnce(refusedRun());
    // #when
    await expect(postRun(request, "live")).rejects.toMatchObject({ code: "synthetic_refusal" });
    // #then
    expect(fetchMock.mock.calls.map(([url, init]) => ({ url, csrf: new Headers(init?.headers).get("x-strategy-csrf") }))).toEqual([
      { url: "/api/strategies/session", csrf: null }, { url: "/api/runs", csrf: token },
    ]);
  });

  it("does not reuse the previous session token after a session changes", async () => {
    // #given
    const first = "a".repeat(64);
    const second = "b".repeat(64);
    fetchMock.mockResolvedValueOnce(Response.json({ csrf_token: first })).mockResolvedValueOnce(refusedRun())
      .mockResolvedValueOnce(Response.json({ csrf_token: second })).mockResolvedValueOnce(refusedRun());
    // #when
    await expect(postRun(request, "live")).rejects.toMatchObject({ code: "synthetic_refusal" });
    await expect(postRun(request, "live")).rejects.toMatchObject({ code: "synthetic_refusal" });
    // #then
    expect(fetchMock.mock.calls.filter(([url]) => url === "/api/runs").map(([, init]) => new Headers(init?.headers).get("x-strategy-csrf"))).toEqual([first, second]);
  });

  it("does not create a run when session refresh fails", async () => {
    // #given
    fetchMock.mockRejectedValueOnce(new TypeError("Synthetic offline session"));
    // #when
    await expect(postRun(request, "live")).rejects.toMatchObject({ code: "session_unavailable" });
    // #then
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/strategies/session"]);
  });

  it("keeps explicit fixture QA independent of the live session service", async () => {
    // #given
    fetchMock.mockResolvedValueOnce(refusedRun());
    // #when
    await expect(postRun(request, "fixtures")).rejects.toMatchObject({ code: "synthetic_refusal" });
    // #then
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/runs"]);
  });
});
