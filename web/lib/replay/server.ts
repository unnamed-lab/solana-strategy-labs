import "server-only";

import { createHash } from "node:crypto";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";

import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { ApiClientError, apiMode, getReplayDescriptor, isReplayFixtureId } from "@/lib/api/client";
import { ReplayDescriptorSchema, ReplayFramesResponseSchema, type ReplayDescriptor } from "@/lib/contract/replay";
import type { ReplayAuthContext } from "@/lib/replay/load";

const CONTENT_TYPE = "application/vnd.strategy-lab.replay-content.v1+json";
const MAX_CHUNK_BYTES = 1024 * 1024;

/** A domain-separated comparison value, never an authentication credential. */
export function replaySessionBinding(runId: string, cookie: string | undefined): string | null {
  return cookie === undefined ? null : createHash("sha256").update(`sslab/replay/session/v1\0${runId}\0${cookie}`).digest("hex");
}

export async function replaySessionCookie(): Promise<string | undefined> {
  const jar = await cookies();
  const values = ["sslab_session", "sslab_strategy_guest", "sslab_judge"].flatMap((name) => {
    const value = jar.get(name)?.value;
    return value === undefined ? [] : [`${name}=${encodeURIComponent(value)}`];
  });
  return values.length ? values.join("; ") : undefined;
}

export function assertReplayRequest(request: Request, runId: string, cookie: string | undefined): void {
  const origin = request.headers.get("origin");
  const site = request.headers.get("sec-fetch-site");
  if ((origin !== null && origin !== new URL(request.url).origin)
    || (site !== null && site !== "same-origin" && site !== "none")) {
    throw new ApiClientError("Use the same-origin replay reader.", 403, "origin_refused");
  }
  const expected = request.headers.get("x-replay-auth");
  if (expected !== null && expected !== "public" && expected !== replaySessionBinding(runId, cookie)) {
    throw new ApiClientError("The replay session changed. Reload this run.", 401, "replay_session_changed");
  }
}

function accessContext(runId: string, response: Response, cookie: string | undefined): ReplayAuthContext {
  if (response.headers.get("x-replay-access") === "public") return { scope: "public", binding: null, expiresAt: null };
  const binding = replaySessionBinding(runId, cookie);
  const expiresAt = Number(response.headers.get("x-replay-session-expires-at"));
  if (response.headers.get("x-replay-access") !== "private" || binding === null
    || !Number.isSafeInteger(expiresAt) || expiresAt * 1000 <= Date.now()) {
    throw new ApiClientError("The replay session could not be verified.", 401, "replay_session_changed");
  }
  return { scope: "private", binding, expiresAt };
}

export function replayAccessHeaders(auth: ReplayAuthContext, artifact: string | null): Record<string, string> {
  return {
    "cache-control": "no-store, private",
    vary: "Cookie, X-Replay-Auth",
    "x-replay-access": auth.scope,
    "x-replay-auth": auth.binding ?? "public",
    ...(auth.expiresAt === null ? {} : { "x-replay-session-expires-at": String(auth.expiresAt) }),
    ...(artifact === null ? {} : { "x-replay-artifact": artifact }),
  };
}

async function backendReplay(route: string, cookie: string | undefined, signal?: AbortSignal): Promise<Response> {
  const response = await fetch(`${backendBaseUrl()}${route}`, {
    cache: "no-store", redirect: "error",
    signal: signal === undefined ? AbortSignal.timeout(5000) : AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    headers: { accept: "application/json", ...(cookie === undefined ? {} : { cookie }) },
  });
  if (!response.ok) {
    await response.body?.cancel();
    throw new ApiClientError("The replay could not be verified.", response.status, "replay_unavailable");
  }
  return response;
}

async function boundedBody(response: Response, maximum: number): Promise<Uint8Array<ArrayBuffer>> {
  const reader = response.body?.getReader();
  if (reader === undefined) throw new ApiClientError("Empty replay response.", 503);
  let total = 0;
  const parts: Uint8Array[] = [];
  try {
    while (true) {
      const part = await reader.read();
      if (part.done) break;
      total += part.value.byteLength;
      if (total > maximum) throw new ApiClientError("Replay response exceeded its limit.", 503);
      parts.push(part.value);
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) { bytes.set(part, offset); offset += part.byteLength; }
  return bytes;
}

export async function readReplayAccess(runId: string, cookie: string | undefined, signal?: AbortSignal): Promise<{ descriptor: ReplayDescriptor; auth: ReplayAuthContext }> {
  if (apiMode() === "fixtures") {
    const descriptor = await getReplayDescriptor(runId);
    if (descriptor.status === "ready" && !isReplayFixtureId(runId)) throw new ApiClientError("No public replay fixture.", 404);
    return { descriptor, auth: { scope: "public", binding: null, expiresAt: null } };
  }
  const response = await backendReplay(`/api/runs/${encodeURIComponent(runId)}/replay/v1`, cookie, signal);
  let auth: ReplayAuthContext;
  try { auth = accessContext(runId, response, cookie); }
  catch (error) { await response.body?.cancel(); throw error; }
  const descriptor = ReplayDescriptorSchema.parse(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(await boundedBody(response, 8 * 1024 * 1024))));
  if (descriptor.run_id !== runId) throw new ApiClientError("Replay identity changed.", 409);
  return { descriptor, auth };
}

/** Keep fixture number spellings (30.0, -0.0, exponents) without reserialising. */
export function canonicalFixtureContent(text: string): string {
  ReplayFramesResponseSchema.parse(JSON.parse(text));
  const fields = new Map<string, string>();
  let depth = 0;
  let quoted = false;
  let escaped = false;
  let start = text.indexOf("{") + 1;
  for (let index = start; index < text.length; index += 1) {
    const character = text[index];
    if (quoted) {
      if (escaped) escaped = false;
      else if (character === "\\") escaped = true;
      else if (character === '"') quoted = false;
    } else if (character === '"') quoted = true;
    else if (character === "{" || character === "[") depth += 1;
    else if (character === "," && depth === 0 || character === "}" && depth === 0) {
      const field = text.slice(start, index);
      const separator = field.indexOf(":");
      fields.set(JSON.parse(field.slice(0, separator)) as string, field.slice(separator + 1).trim());
      start = index + 1;
    } else if (character === "}" || character === "]") depth -= 1;
  }
  fields.set("schema", '"replay-frames-content/v1"');
  return `{${["events", "frames", "run_id", "schema", "source_hash", "start"].map((key) => {
    const value = fields.get(key);
    if (value === undefined) throw new ApiClientError("Replay content is missing.", 503);
    return `${JSON.stringify(key)}:${value}`;
  }).join(",")}}`;
}

export async function readReplayCanonicalChunk(runId: string, artifact: string, start: number, cookie: string | undefined, signal: AbortSignal): Promise<Response> {
  let bytes: Uint8Array<ArrayBuffer>;
  let auth: ReplayAuthContext;
  if (apiMode() === "fixtures") {
    const access = await readReplayAccess(runId, cookie);
    auth = access.auth;
    const expected = access.descriptor.chunks.find((chunk) => chunk.start_frame === start);
    if (access.descriptor.artifact_hash !== artifact) throw new ApiClientError("Replay identity changed.", 409);
    if (expected === undefined) throw new ApiClientError("Unknown replay range.", 422);
    const file = path.join(process.env.FIXTURES_DIR ?? path.join(process.cwd(), "fixtures"), "replay/v1", runId, `chunk-${expected.index}.json`);
    if ((await stat(file)).size > MAX_CHUNK_BYTES + 4096) throw new ApiClientError("Replay response exceeded its limit.", 503);
    bytes = new TextEncoder().encode(canonicalFixtureContent(await readFile(file, "utf8")));
    if (bytes.byteLength !== expected.bytes || createHash("sha256").update(bytes).digest("hex") !== expected.hash) {
      throw new ApiClientError("Replay fixture digest did not match.", 409);
    }
  } else {
    const query = new URLSearchParams({ artifact_hash: artifact, start: String(start), limit: "256", format: "canonical" });
    const response = await backendReplay(`/api/runs/${encodeURIComponent(runId)}/replay/v1/frames?${query}`, cookie, signal);
    try { auth = accessContext(runId, response, cookie); }
    catch (error) { await response.body?.cancel(); throw error; }
    if (response.headers.get("content-type")?.split(";")[0] !== CONTENT_TYPE) {
      await response.body?.cancel();
      throw new ApiClientError("Canonical replay transport is unavailable.", 503);
    }
    bytes = await boundedBody(response, MAX_CHUNK_BYTES);
  }
  return new Response(bytes, { headers: { ...replayAccessHeaders(auth, artifact), "content-type": CONTENT_TYPE } });
}

export function replayErrorResponse(error: unknown): NextResponse {
  const status = error instanceof ApiClientError && error.status >= 400 ? error.status : 503;
  return NextResponse.json({ error: {
    code: error instanceof ApiClientError ? error.code ?? "replay_unavailable" : "replay_unavailable",
    message: status === 403 || status === 401
      ? "Sign in with the wallet that owns this run. Only explicitly published demo replays are public."
      : "This replay could not be read. Retry, or return to the stored run. Its result has not changed.",
  } }, { status, headers: { "cache-control": "no-store" } });
}
