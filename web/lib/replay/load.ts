import { z } from "zod";

import {
  ReplayFramesResponseSchema,
  type ReplayData,
  type ReplayDescriptor,
  type ReplayEvent,
  type ReplayFrame,
} from "@/lib/contract/replay";

// Eager consumers retain their original budget. The player accepts a larger
// recording only when it can verify and publish the timeline progressively.
export const BROWSER_REPLAY_LIMITS = {
  frames: 10_000,
  events: 100_000,
  bytes: 32 * 1024 * 1024,
  chunks: 120,
} as const;
export const STREAM_LIMITS = { frames: 50_000, events: 200_000, bytes: 256 * 1024 * 1024, chunks: 512 } as const;
const MAX_CHUNK_BYTES = 1024 * 1024;
const MAX_RESPONSE_BYTES = MAX_CHUNK_BYTES + 4096;
const ReplayContentSchema = ReplayFramesResponseSchema.omit({ artifact_hash: true, chunk_hash: true, next_start: true, complete: true }).extend({ schema: z.literal("replay-frames-content/v1") });

export type ReplayAuthContext = { scope: "public"; binding: null; expiresAt: null }
  | { scope: "private"; binding: string; expiresAt: number };
export const REPLAY_SESSION_POLL_MS = 15_000;
export const REPLAY_SESSION_TIMEOUT_MS = 5_000;
const MAX_SESSION_TIMER_MS = 2_147_483_647;

export class ReplaySessionError extends Error {
  constructor() {
    super("Access to this private replay could not be revalidated. Its loaded frames have been cleared. Reload the page and sign in with the wallet that owns this run.");
    this.name = "ReplaySessionError";
  }
}

export function replayAuthHeaders(auth?: ReplayAuthContext): Record<string, string> {
  return auth === undefined ? {} : { "x-replay-auth": auth.binding ?? "public" };
}

function verifyAccess(response: Response, descriptor: ReplayDescriptor, auth: ReplayAuthContext): void {
  if (!response.ok || response.headers.get("x-replay-auth") !== (auth.binding ?? "public")
    || response.headers.get("x-replay-access") !== auth.scope
    || response.headers.get("x-replay-artifact") !== descriptor.artifact_hash
    || auth.scope === "private" && (auth.expiresAt * 1000 <= Date.now()
      || Number(response.headers.get("x-replay-session-expires-at")) !== auth.expiresAt)) {
    throw new ReplaySessionError();
  }
}

export interface ReplaySessionHost {
  isActive: () => boolean;
  now: () => number;
  setTimer: (callback: () => void, delay: number) => ReturnType<typeof setTimeout>;
  clearTimer: (timer: ReturnType<typeof setTimeout>) => void;
  subscribe: (listener: (event: "suspend" | "resume" | "change") => void) => () => void;
}

/** Remote cookie changes are detected on polling/focus, not instantaneously. */
export function createReplaySessionGuard(descriptor: ReplayDescriptor, auth: ReplayAuthContext, host: ReplaySessionHost, callbacks: {
  suspend: () => void; validated: () => void; failed: (error: ReplaySessionError) => void;
}): { revalidate: () => Promise<boolean>; dispose: () => void } {
  let disposed = false;
  let invalidated = false;
  let suspended = true;
  let generation = 0;
  let pending: Promise<boolean> | null = null;
  let abort: AbortController | null = null;
  let cancelPending: (() => void) | null = null;
  let poll: ReturnType<typeof setTimeout> | null = null;
  let expiry: ReturnType<typeof setTimeout> | null = null;

  function clearPoll(): void {
    if (poll !== null) host.clearTimer(poll);
    poll = null;
  }
  function scheduleExpiry(): void {
    if (disposed || invalidated || auth.scope === "public") return;
    const remaining = auth.expiresAt * 1000 - host.now();
    if (remaining <= 0) { fail(); return; }
    // Browser timers overflow above 2^31-1 ms; guest sessions last 30 days.
    expiry = host.setTimer(scheduleExpiry, Math.min(remaining, MAX_SESSION_TIMER_MS));
  }
  function fail(): void {
    if (disposed || invalidated) return;
    invalidated = true;
    suspended = true;
    generation += 1;
    abort?.abort();
    cancelPending?.();
    clearPoll();
    if (expiry !== null) host.clearTimer(expiry);
    callbacks.failed(new ReplaySessionError());
  }
  async function revalidate(): Promise<boolean> {
    if (disposed || invalidated) return false;
    if (auth.scope === "public") return true;
    if (!host.isActive()) return false;
    if (auth.expiresAt * 1000 <= host.now()) { fail(); return false; }
    if (pending !== null) return pending;
    const current = generation;
    const controller = new AbortController();
    abort = controller;
    let timeout: ReturnType<typeof setTimeout> | null = null;
    const operation = (async (): Promise<boolean> => {
      try {
        const timedOut = new Promise<never>((_resolve, reject) => {
          cancelPending = () => { controller.abort(); reject(new ReplaySessionError()); };
          timeout = host.setTimer(() => { controller.abort(); reject(new ReplaySessionError()); }, REPLAY_SESSION_TIMEOUT_MS);
        });
        const response = await Promise.race([fetch(`/api/runs/${encodeURIComponent(descriptor.run_id)}/replay/v1`, {
          method: "HEAD", signal: controller.signal, cache: "no-store", credentials: "same-origin", redirect: "error",
          headers: { ...replayAuthHeaders(auth), "x-replay-artifact": descriptor.artifact_hash ?? "" },
        }), timedOut]);
        if (disposed || current !== generation || controller.signal.aborted || !host.isActive()) return false;
        verifyAccess(response, descriptor, auth);
        clearPoll();
        poll = host.setTimer(() => { void revalidate(); }, REPLAY_SESSION_POLL_MS);
        return true;
      } catch {
        if (!disposed && current === generation) fail();
        return false;
      } finally {
        if (timeout !== null) host.clearTimer(timeout);
        if (abort === controller) { abort = null; cancelPending = null; }
      }
    })();
    pending = operation;
    void operation.finally(() => { if (pending === operation) pending = null; });
    return operation;
  }
  function suspend(): void {
    if (disposed || invalidated) return;
    generation += 1;
    suspended = true;
    abort?.abort();
    cancelPending?.();
    pending = null;
    clearPoll();
    callbacks.suspend();
  }
  function resume(): void {
    if (disposed || invalidated || auth.scope === "private" && !host.isActive()) return;
    void revalidate().then((valid) => {
      if (valid && !disposed && !invalidated && suspended && (auth.scope === "public" || host.isActive())) {
        suspended = false;
        callbacks.validated();
      }
    });
  }
  const unsubscribe = auth.scope === "public" ? () => undefined : host.subscribe((event) => {
    suspend();
    if (event !== "suspend") resume();
  });
  scheduleExpiry();
  resume();
  return {
    revalidate,
    dispose: () => {
      disposed = true;
      generation += 1;
      abort?.abort();
      cancelPending?.();
      clearPoll();
      if (expiry !== null) host.clearTimer(expiry);
      unsubscribe();
    },
  };
}

export class ReplayTooLargeError extends Error {
  constructor() {
    super("This recording exceeds the playback budget. Open Runs to inspect the complete saved result or choose a shorter window for a new run.");
    this.name = "ReplayTooLargeError";
  }
}

function validateDescriptor(descriptor: ReplayDescriptor, sectioned = false): void {
  if (descriptor.status !== "ready" || descriptor.artifact_hash === null) {
    throw new Error("This run has no available replay trace.");
  }
  if (!sectioned && (descriptor.frame_count > BROWSER_REPLAY_LIMITS.frames
    || descriptor.event_count > BROWSER_REPLAY_LIMITS.events
    || descriptor.chunks.length > BROWSER_REPLAY_LIMITS.chunks)) throw new ReplayTooLargeError();
  if (descriptor.source_binding === null || descriptor.frame_count === 0 || descriptor.chunks.length === 0) {
    throw new Error("The replay source or chunk index is missing. Reload its descriptor.");
  }
  let frame = 0;
  let seq = 0;
  let bytes = 0;
  for (const [index, chunk] of descriptor.chunks.entries()) {
    if (chunk.bytes > MAX_CHUNK_BYTES) throw new ReplayTooLargeError();
    if (chunk.index !== index || chunk.start_frame !== frame || chunk.start_seq !== seq
      || chunk.end_frame <= frame || chunk.end_frame - frame > 256
      || chunk.end_seq < seq || chunk.end_seq - seq > 4096
      || chunk.bytes <= 0) {
      throw new Error("The recorded replay chunk index is inconsistent.");
    }
    frame = chunk.end_frame;
    seq = chunk.end_seq;
    bytes += chunk.bytes;
    if (!sectioned && bytes > BROWSER_REPLAY_LIMITS.bytes) throw new ReplayTooLargeError();
  }
  if (frame !== descriptor.frame_count || seq !== descriptor.event_count) {
    throw new Error("The recorded replay chunk index is incomplete.");
  }
}

interface ReplaySection {
  first: number; after: number; start: number; end: number; bytes: number;
}

/** Validate the entire index before seeking. Never split a signed chunk. */
export function replaySections(descriptor: ReplayDescriptor): ReplaySection[] {
  validateDescriptor(descriptor, true);
  const { chunks, frame_count: end, event_count: events } = descriptor;
  const bytes = chunks.reduce((sum, chunk) => sum + chunk.bytes, 0);
  if (end > STREAM_LIMITS.frames || events > STREAM_LIMITS.events || bytes > STREAM_LIMITS.bytes
    || chunks.length > STREAM_LIMITS.chunks) throw new ReplayTooLargeError();
  const limits = BROWSER_REPLAY_LIMITS;
  if (end <= limits.frames && events <= limits.events && chunks.length <= limits.chunks && bytes <= limits.bytes) {
    return [{ first: 0, after: chunks.length, start: 0, end, bytes }];
  }
  // Publish verified prefixes less often as the recording grows: rebuilding
  // chart and trade indexes on every network response is quadratic.
  const sections: ReplaySection[] = [];
  for (let first = 0; first < chunks.length;) {
    const group = chunks.slice(first, first + Math.min(24, Math.max(4, first)));
    sections.push({ first, after: first + group.length, start: group[0]!.start_frame,
      end: group[group.length - 1]!.end_frame, bytes: group.reduce((n, chunk) => n + chunk.bytes, 0) });
    first += group.length;
  }
  return sections;
}

async function sourceHash(descriptor: ReplayDescriptor): Promise<string> {
  // replaystore._hash(binding): sorted keys, compact JSON, ensure_ascii=True.
  // These fixed keys and hex digest values are ASCII strings only, so JSON's
  // cross-runtime number formatting cannot affect this particular checksum.
  const binding = descriptor.source_binding;
  if (binding === null) throw new Error("The replay source binding is missing.");
  const canonical = JSON.stringify({
    manifest_document_hash: binding.manifest_document_hash,
    result_payload_hash: binding.result_payload_hash,
    risk_log_hash: binding.risk_log_hash,
  });
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonical));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function readChunk(response: Response, signal: AbortSignal): Promise<{ document: unknown; bytes: number; digest: string }> {
  const length = response.headers.get("content-length");
  if (length !== null && Number(length) > MAX_RESPONSE_BYTES) {
    await response.body?.cancel();
    throw new ReplayTooLargeError();
  }
  const reader = response.body?.getReader();
  if (reader === undefined) throw new Error("The recorded replay chunk is empty.");
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let text = "";
  let bytes = 0;
  const parts: Uint8Array[] = [];
  let complete = false;
  try {
    while (!complete) {
      signal.throwIfAborted();
      const part = await reader.read();
      signal.throwIfAborted();
      complete = part.done;
      if (part.value !== undefined) {
        bytes += part.value.byteLength;
        if (bytes > MAX_RESPONSE_BYTES) throw new ReplayTooLargeError();
        parts.push(part.value);
        text += decoder.decode(part.value, { stream: true });
      }
    }
    text += decoder.decode();
    const content = new Uint8Array(bytes);
    let offset = 0;
    for (const part of parts) { content.set(part, offset); offset += part.byteLength; }
    const digest = await crypto.subtle.digest("SHA-256", content);
    signal.throwIfAborted();
    return { document: JSON.parse(text) as unknown, bytes,
      digest: Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("") };
  } finally {
    try {
      if (!complete) await reader.cancel();
    } finally {
      reader.releaseLock();
    }
  }
}

export function validateReplayData(data: ReplayData): void {
  const { descriptor, frames, events } = data;
  if (data.buffering ? frames.length >= descriptor.frame_count || events.length > descriptor.event_count
    : frames.length !== descriptor.frame_count || events.length !== descriptor.event_count) {
    throw new Error("The replay is incomplete. Reload its recorded trace.");
  }
  let previousTs = -1;
  let expectedEvent = 0;
  for (const [index, frame] of frames.entries()) {
    if (frame.frame_index !== index || frame.ts <= previousTs || frame.close_ts <= frame.ts || frame.event_start !== expectedEvent || frame.event_end < frame.event_start) {
      throw new Error("The recorded replay order is inconsistent.");
    }
    if (frame.indicator_values.some((value) => value.known_at_ts > frame.close_ts)) {
      throw new Error("The trace contains an indicator before it was available.");
    }
    if (frame.positions.some((position) => position.entry_ts > frame.ts || position.mark_ts > frame.ts)) {
      throw new Error("The trace contains a position from a future candle.");
    }
    if (frame.pending_signals.some((pending) => pending.signal !== null && (pending.signal.ts > frame.ts || pending.signal.known_at_ts > frame.close_ts))) {
      throw new Error("The trace contains a pending signal from a future candle.");
    }
    previousTs = frame.ts;
    expectedEvent = frame.event_end;
  }
  for (const [index, event] of events.entries()) {
    const frame = frames[event.frame_index];
    if (event.seq !== index || frame === undefined || index < frame.event_start || index >= frame.event_end || event.ts > frame.close_ts) {
      throw new Error("An event does not belong to its recorded candle.");
    }
  }
  if (expectedEvent !== events.length) throw new Error("Some replay events were not assigned to a frame.");
}

async function fetchPage(url: string, signal: AbortSignal, auth?: ReplayAuthContext): Promise<Response> {
  for (let attempt = 0; ; attempt++) {
    signal.throwIfAborted();
    const response = await fetch(url, {
      signal, cache: "no-store", credentials: "same-origin", redirect: "error", headers: replayAuthHeaders(auth),
    });
    if (response.status !== 429 || attempt >= 3) return response;
    // Resume at this exact digest after the shared one-minute read window.
    await response.body?.cancel();
    const seconds = Number(response.headers.get("retry-after")) || 61;
    signal.throwIfAborted();
    await new Promise<void>((resolve, reject) => {
      const cancel = (): void => { clearTimeout(timer); reject(signal.reason); };
      const timer = setTimeout(() => {
        signal.removeEventListener("abort", cancel);
        resolve();
      }, Math.min(65, Math.max(1, seconds)) * 1000);
      signal.addEventListener("abort", cancel, { once: true });
    });
  }
}

export async function fetchReplayData(
  descriptor: ReplayDescriptor,
  signal: AbortSignal,
  onProgress: (loaded: number) => void,
  auth?: ReplayAuthContext,
  onVerified?: (prefix: ReplayData) => void,
): Promise<ReplayData> {
  signal.throwIfAborted();
  if (!onVerified) validateDescriptor(descriptor);
  const batches = replaySections(descriptor);
  const checkpoints = new Set(batches.map(batch => batch.end));
  const chunks = descriptor.chunks;
  const expectedSource = await sourceHash(descriptor);
  signal.throwIfAborted();
  const frames: ReplayFrame[] = [];
  const events: ReplayEvent[] = [];
  let responseBytes = 0;
  for (const expected of chunks) {
    signal.throwIfAborted();
    const start = frames.length;
    if (expected.start_frame !== start) throw new Error("The replay chunk is not indexed at this cursor.");
    const params = new URLSearchParams({ artifact_hash: descriptor.artifact_hash ?? "", start: String(start), limit: "256", format: "canonical" });
    const response = await fetchPage(`/api/runs/${encodeURIComponent(descriptor.run_id)}/replay/v1/frames?${params}`, signal, auth);
    signal.throwIfAborted();
    try {
      if (auth !== undefined) verifyAccess(response, descriptor, auth);
      if (!response.ok) throw new Error("A recorded replay chunk could not be loaded. Retry, or return to the run.");
    } catch (error) { await response.body?.cancel(); throw error; }
    const chunk = await readChunk(response, signal);
    responseBytes += chunk.bytes;
    if (responseBytes > (onVerified ? STREAM_LIMITS : BROWSER_REPLAY_LIMITS).bytes) throw new ReplayTooLargeError();
    if (chunk.bytes !== expected.bytes || chunk.digest !== expected.hash) {
      throw new Error("The replay chunk content checksum does not match its recorded digest.");
    }
    const page = ReplayContentSchema.parse(chunk.document);
    signal.throwIfAborted();
    if (page.run_id !== descriptor.run_id || page.source_hash !== expectedSource || page.start !== start) {
      throw new Error("The replay source changed while it was loading. Reload this run.");
    }
    if (page.frames.length !== expected.end_frame - start
      || page.events.length !== expected.end_seq - expected.start_seq
      || page.frames.some((frame, offset) => frame.frame_index !== start + offset)
      || page.events.some((event, offset) => event.seq !== expected.start_seq + offset)
      || page.frames[0]?.event_start !== expected.start_seq
      || page.frames.at(-1)?.event_end !== expected.end_seq) {
      throw new Error("The replay chunk does not match its recorded boundaries or digest metadata.");
    }
    frames.push(...page.frames);
    events.push(...page.events);
    // Preserve absolute frame, event and signal identities. Never mutate arrays
    // owned by the active player when further verified pages arrive.
    if (onVerified && frames.length < descriptor.frame_count && (expected.index === 0 || checkpoints.has(frames.length))) {
      const prefix = { descriptor, frames: frames.slice(), events: events.slice(), buffering: true };
      validateReplayData(prefix);
      onVerified(prefix);
    }
    onProgress(frames.length);
    signal.throwIfAborted();
  }
  const data: ReplayData = { descriptor, frames, events };
  validateReplayData(data);
  return data;
}
