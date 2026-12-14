import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const context = vi.hoisted(() => ({ mode: "live", cookie: "synthetic-session-one" as string | undefined, guest: undefined as string | undefined }));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: (name: string) => {
  const value = name === "sslab_session" ? context.cookie : name === "sslab_strategy_guest" ? context.guest : undefined;
  return value === undefined ? undefined : { value };
} }) }));
vi.mock("@/lib/api/client", async (original) => ({ ...await original<typeof import("@/lib/api/client")>(), apiMode: () => context.mode }));

import { GET, HEAD } from "@/app/api/runs/[id]/replay/v1/route";
import { GET as frames } from "@/app/api/runs/[id]/replay/v1/frames/route";
import { canonicalFixtureContent, readReplayAccess, replaySessionBinding, replaySessionCookie } from "@/lib/replay/server";

const runId = "run-replay-spot";
const directory = path.join(process.cwd(), "fixtures/replay/v1", runId);
const descriptor: unknown = JSON.parse(readFileSync(path.join(directory, "descriptor.json"), "utf8"));
const artifact = (descriptor as { artifact_hash: string }).artifact_hash;
const params = { params: Promise.resolve({ id: runId }) };
const url = `http://localhost/api/runs/${runId}/replay/v1`;
const expiresAt = () => Math.floor(Date.now() / 1000) + 600;

function backend(body: BodyInit = JSON.stringify(descriptor), headers: Record<string, string> = {}): Response {
  return new Response(body, { headers: { "x-replay-access": "private", "x-replay-session-expires-at": String(expiresAt()), ...headers } });
}

beforeEach(() => { context.mode = "live"; context.cookie = "synthetic-session-one"; context.guest = undefined; });
afterEach(() => { vi.unstubAllGlobals(); });

describe("server-bound replay session validation", () => {
  it("forwards the guest cookie server-side and keeps replay private", async () => {
    // #given
    context.cookie = undefined;
    context.guest = "synthetic-guest-one";
    const request = vi.fn<typeof fetch>().mockResolvedValue(backend());
    vi.stubGlobal("fetch", request);
    // #when
    const access = await readReplayAccess(runId, await replaySessionCookie());
    // #then
    expect({cookie: new Headers(request.mock.calls[0]?.[1]?.headers).get("cookie"),
      scope: access.auth.scope, leaked: JSON.stringify(access).includes("synthetic-guest-one")})
      .toEqual({cookie: "sslab_strategy_guest=synthetic-guest-one", scope: "private", leaked: false});
  });

  it("rejects a previous guest binding after the guest cookie changes", async () => {
    // #given
    context.cookie = undefined;
    context.guest = "synthetic-guest-one";
    const old = replaySessionBinding(runId, await replaySessionCookie())!;
    context.guest = "synthetic-guest-two";
    const request = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", request);
    // #when
    const response = await HEAD(new Request(url, {headers: {"x-replay-auth": old}}), params);
    // #then
    expect([response.status, request.mock.calls.length]).toEqual([401, 0]);
  });
  it.each(["notRecorded", "tooLarge", "candleMismatch", "engineUnsupported", "missingCandles"])("preserves live unavailable reason %s with absent trace metadata", async (reason) => {
    // #given the backend's honest unavailable descriptor, not a fixture substitute
    const unavailable = { ...(descriptor as Record<string, unknown>), status: "unavailable", reason,
      artifact_hash: null, recorder_version: null, trace_origin: null, final_metrics: null, effective_input: null,
      chunks: [], frame_count: 0, event_count: 0 };
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend(JSON.stringify(unavailable))));
    // #when the owning session reads it through the live proxy
    const access = await readReplayAccess(runId, await replaySessionCookie());
    // #then missing evidence stays absent and the specific explanation survives
    expect([access.descriptor.reason, access.descriptor.final_metrics]).toEqual([reason, null]);
  });

  it("refuses a ready descriptor with absent evidence", async () => {
    // #given a malformed ready descriptor
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend(JSON.stringify({ ...(descriptor as Record<string, unknown>), final_metrics: null }))));
    // #when the live proxy validates it
    // #then nullable unavailable metadata cannot weaken ready replay validation
    await expect(readReplayAccess(runId, await replaySessionCookie())).rejects.toThrow();
  });
  it("derives a run-scoped noncredential binding and serialises no session cookie", async () => {
    // #given a private replay whose backend authorises the current owner
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend()));
    const cookie = await replaySessionCookie();
    // #when the server reads the descriptor and prepares loader props
    const access = await readReplayAccess(runId, cookie);
    // #then the opaque high-entropy cookie stays server-only and the binding is domain separated
    expect(access.auth).toMatchObject({ scope: "private", binding: replaySessionBinding(runId, cookie) });
    expect(JSON.stringify(access)).not.toContain("synthetic-session-one");
    expect(replaySessionBinding("another-run", cookie)).not.toEqual(access.auth.binding);
  });

  it("performs a real backend descriptor read for every HEAD revalidation", async () => {
    // #given a loaded private descriptor and unchanged browser cookie
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(backend()).mockResolvedValueOnce(new Response(null, { status: 404 }));
    vi.stubGlobal("fetch", request);
    const binding = replaySessionBinding(runId, await replaySessionCookie())!;
    const head = () => HEAD(new Request(url, { method: "HEAD", headers: { "x-replay-auth": binding, "x-replay-artifact": artifact } }), params);
    // #when the same cookie is revoked server-side between reads
    const first = await head();
    const second = await head();
    // #then a local cookie fingerprint match never replaces backend session validation
    expect({ statuses: [first.status, second.status], requests: request.mock.calls.length, firstBody: await first.text() }).toEqual({ statuses: [200, 404], requests: 2, firstBody: "" });
    expect(first.headers.get("x-replay-auth")).toBe(binding);
    expect(first.headers.get("cache-control")).toContain("no-store");
  });

  it.each(["missing", "different"])("refuses an old binding against a %s cookie without reading private data", async (change) => {
    // #given a client holding a binding from a previously loaded session
    const old = replaySessionBinding(runId, await replaySessionCookie())!;
    context.cookie = change === "missing" ? undefined : "synthetic-session-two";
    const request = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", request);
    // #when logout or wallet replacement changes the HTTP cookie
    const response = await HEAD(new Request(url, { headers: { "x-replay-auth": old } }), params);
    // #then the old data session cannot inherit access from another signed-in wallet
    expect({ status: response.status, backendReads: request.mock.calls.length }).toEqual({ status: 401, backendReads: 0 });
  });

  it.each(["absentMetadata", "expiredMetadata"])("fails closed on %s rather than treating the cookie as proof", async (defect) => {
    // #given a backend that did not assert current session validity
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(defect === "absentMetadata"
      ? new Response(JSON.stringify(descriptor))
      : backend(undefined, { "x-replay-session-expires-at": "1" })));
    // #when the descriptor proxy considers returning loaded-data access
    const response = await GET(new Request(url), params);
    // #then no loader auth context is returned
    expect(response.status).toBe(401);
  });

  it("refuses an artifact change during HEAD validation", async () => {
    // #given a currently authorised session requesting a no-longer-current descriptor
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend()));
    // #when its previously loaded artifact differs
    const response = await HEAD(new Request(url, { headers: { "x-replay-artifact": "b".repeat(64) } }), params);
    // #then the existing frame arrays must be discarded
    expect(response.status).toBe(409);
  });

  it.each<[Record<string, string>]>([[{ origin: "https://outside.example" }], [{ "sec-fetch-site": "cross-site" }], [{ "sec-fetch-site": "same-site" }]])("rejects foreign-origin revalidation before forwarding cookies: %j", async (headers) => {
    // #given a request that did not originate on this app's origin
    const request = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", request);
    // #when it asks for replay evidence
    const response = await GET(new Request(url, { headers }), params);
    // #then no backend request or credential forwarding occurs
    expect({ status: response.status, backendReads: request.mock.calls.length }).toEqual({ status: 403, backendReads: 0 });
  });

  it("proxies original canonical bytes without passing them through NextResponse.json", async () => {
    // #given original Python bytes containing integral float spellings
    const content = canonicalFixtureContent(readFileSync(path.join(directory, "chunk-0.json"), "utf8"));
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend(content, { "content-type": "application/vnd.strategy-lab.replay-content.v1+json" })));
    // #when the browser requests the opt-in canonical representation
    const response = await frames(new Request(`${url}/frames?artifact_hash=${artifact}&format=canonical`), params);
    // #then its exact checksum input is preserved and session binding accompanies it
    expect(await response.text()).toBe(content);
    expect(response.headers.get("x-replay-auth")).toBe(replaySessionBinding(runId, await replaySessionCookie()));
  });

  it("does not silently fall back to unverified JSON when the backend lacks canonical delivery", async () => {
    // #given an older backend returning a reserialised JSON envelope
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend("{}", { "content-type": "application/json" })));
    // #when browser integrity needs exact sealed bytes
    const response = await frames(new Request(`${url}/frames?artifact_hash=${artifact}&format=canonical`), params);
    // #then the transport mismatch is an explicit refusal
    expect(response.status).toBe(503);
  });

  it("preserves explicitly allowlisted public access without a session cookie", async () => {
    // #given a backend that explicitly classifies this demo as public
    context.cookie = undefined;
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(backend(undefined, { "x-replay-access": "public" })));
    // #when an anonymous reader asks for its descriptor
    const access = await readReplayAccess(runId, undefined);
    // #then the loader has no private binding or invented expiry
    expect(access.auth).toEqual({ scope: "public", binding: null, expiresAt: null });
  });

  it("serves canonical fixture bytes anonymously without any backend fetch", async () => {
    // #given an explicitly known fixture run in fixture mode
    context.mode = "fixtures";
    context.cookie = undefined;
    const request = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", request);
    // #when its canonical bytes are read
    const response = await frames(new Request(`${url}/frames?artifact_hash=${artifact}&format=canonical`), params);
    // #then its original content identity is usable offline
    expect({ status: response.status, scope: response.headers.get("x-replay-access"), backendReads: request.mock.calls.length }).toEqual({ status: 200, scope: "public", backendReads: 0 });
  });

  it("preserves the unavailable explanation for a known legacy demo fixture", async () => {
    // #given an explicitly known synthetic run that predates trace recording
    context.mode = "fixtures";
    context.cookie = undefined;
    // #when its existing replay entry point is opened
    const access = await readReplayAccess("run-synthetic", undefined);
    // #then it remains a not-recorded explanation rather than an unrelated 404
    expect({ status: access.descriptor.status, reason: access.descriptor.reason, scope: access.auth.scope })
      .toEqual({ status: "unavailable", reason: "notRecorded", scope: "public" });
  });
});
