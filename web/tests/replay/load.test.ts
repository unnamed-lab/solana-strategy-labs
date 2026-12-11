import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import {
  ReplayDescriptorSchema,
  ReplayFramesResponseSchema,
  ReplayPendingSignalSchema,
  type ReplayDescriptor,
  type ReplayFramesResponse,
} from "@/lib/contract/replay";
import { BROWSER_REPLAY_LIMITS, fetchReplayData, ReplayTooLargeError, validateReplayData } from "@/lib/replay/load";
import { canonicalFixtureContent } from "@/lib/replay/server";

let recordedDescriptor: ReplayDescriptor;
let recordedPages: ReplayFramesResponse[];
let recordedBodies: string[];

beforeAll(() => {
  const directory = path.join(process.cwd(), "fixtures/replay/v1/run-replay-spot");
  recordedDescriptor = ReplayDescriptorSchema.parse(JSON.parse(readFileSync(path.join(directory, "descriptor.json"), "utf8")));
  recordedPages = recordedDescriptor.chunks.map((chunk) => ReplayFramesResponseSchema.parse(
    JSON.parse(readFileSync(path.join(directory, `chunk-${chunk.index}.json`), "utf8")),
  ));
  recordedBodies = recordedDescriptor.chunks.map((chunk) => canonicalFixtureContent(readFileSync(path.join(directory, `chunk-${chunk.index}.json`), "utf8")));
});

afterEach(() => { vi.unstubAllGlobals(); });

function fixture(): { descriptor: ReplayDescriptor; pages: ReplayFramesResponse[] } {
  return { descriptor: structuredClone(recordedDescriptor), pages: structuredClone(recordedPages) };
}

function serve(pages: readonly ReplayFramesResponse[]): ReturnType<typeof vi.fn<typeof fetch>> {
  const request = vi.fn<typeof fetch>();
  for (const page of pages) request.mockResolvedValueOnce(new Response(canonicalBody(page)));
  vi.stubGlobal("fetch", request);
  return request;
}

function canonicalBody(page: ReplayFramesResponse): string {
  const index = recordedPages.findIndex((original) => JSON.stringify(original) === JSON.stringify(page));
  if (index >= 0) return recordedBodies[index]!;
  return JSON.stringify({ events: page.events, frames: page.frames, run_id: page.run_id,
    schema: "replay-frames-content/v1", source_hash: page.source_hash, start: page.start });
}

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let complete: ((value: T) => void) | undefined;
  const promise = new Promise<T>((resolve) => { complete = resolve; });
  return {
    promise,
    resolve: (value) => {
      if (complete === undefined) throw new Error("Deferred promise was not initialised");
      complete(value);
    },
  };
}

describe("replay browser admission", () => {
  it.each(["frames", "events", "chunks", "bytes"] as const)("refuses excess %s before making any request", async (limit) => {
    // #given an artifact larger than the documented full-snapshot browser budget
    const { descriptor } = fixture();
    if (limit === "frames") descriptor.frame_count = BROWSER_REPLAY_LIMITS.frames + 1;
    if (limit === "events") descriptor.event_count = BROWSER_REPLAY_LIMITS.events + 1;
    if (limit === "chunks") descriptor.chunks = Array.from({ length: BROWSER_REPLAY_LIMITS.chunks + 1 }, () => descriptor.chunks[0]!);
    if (limit === "bytes") {
      descriptor.frame_count = 33;
      descriptor.event_count = 0;
      descriptor.chunks = Array.from({ length: 33 }, (_, index) => ({
        index, start_frame: index, end_frame: index + 1, start_seq: 0, end_seq: 0,
        bytes: 1024 * 1024, hash: "a".repeat(64),
      }));
    }
    const request = serve([]);
    // #when the loader considers the descriptor
    const load = fetchReplayData(descriptor, new AbortController().signal, vi.fn());
    // #then it refuses without partial delivery or network expenditure
    await expect(load).rejects.toBeInstanceOf(ReplayTooLargeError);
    expect(request).not.toHaveBeenCalled();
  });

  it.each(["missingSource", "missingChunk", "gap", "sequenceGap", "end", "chunkIndex", "oversizedChunk"])("refuses a malformed %s index before fetching", async (defect) => {
    // #given a recorded descriptor with a broken admission/index invariant
    const { descriptor } = fixture();
    const first = descriptor.chunks[0];
    if (first === undefined) throw new Error("Missing fixture chunk");
    if (defect === "missingSource") descriptor.source_binding = null;
    if (defect === "missingChunk") descriptor.chunks = [];
    if (defect === "gap") first.start_frame = 1;
    if (defect === "sequenceGap") first.start_seq = 1;
    if (defect === "end") descriptor.frame_count += 1;
    if (defect === "chunkIndex") first.index = 1;
    if (defect === "oversizedChunk") first.bytes = 1024 * 1024 + 1;
    const request = serve([]);
    // #when loading is attempted
    // #then no unindexed chunk is requested
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toThrow();
    expect(request).not.toHaveBeenCalled();
  });
});

describe("replay chunk source and boundary validation", () => {
  it("accepts a recorded maximum-hold exit with no invented strategy signal", () => {
    // #given the engine's pending maximum-hold shape, which is not a signal exit
    const { descriptor, pages } = fixture();
    const frames = pages.flatMap((page) => page.frames);
    const pending = ReplayPendingSignalSchema.parse({
      pool_id: descriptor.pools[0]!.pool_id, side: "long", action: "exit",
      intent_id: "pool:exit:42:0", reason: "maxHold", signal: null,
    });
    frames[0]!.pending_signals.push(pending);
    // #when the full trace's temporal validation runs
    // #then absence stays explicit without preventing recorded playback
    expect(() => validateReplayData({ descriptor, frames, events: pages.flatMap((page) => page.events) })).not.toThrow();
  });

  it.each([
    { action: "entry", reason: "maxHold", intent_id: "entry" },
    { action: "exit", reason: "signal", intent_id: "exit" },
    { action: "exit", reason: "maxHold", intent_id: null },
    { action: "exit", intent_id: "exit" },
  ])("refuses missing signal evidence for $action/$reason/$intent_id", (pending) => {
    // #given an entry, signal exit or unbound holding-limit exit with no signal
    const input = { pool_id: "pool", side: "long", ...pending, signal: null };
    // #when the recorded wire shape is parsed
    // #then null is not a blanket escape hatch for missing strategy evidence
    expect(ReplayPendingSignalSchema.safeParse(input).success).toBe(false);
  });

  it("loads every recorded chunk against the actual backend source-binding checksum", async () => {
    // #given unmodified engine-generated chunks whose source hash came from replaystore._hash
    const { descriptor, pages } = fixture();
    const request = serve(pages);
    const progress = vi.fn();
    // #when the browser independently hashes the source binding and loads all indexed pages
    const data = await fetchReplayData(descriptor, new AbortController().signal, progress);
    // #then complete evidence is retained exactly, without truncation
    expect({ frames: data.frames, events: data.events }).toEqual({
      frames: pages.flatMap((page) => page.frames), events: pages.flatMap((page) => page.events),
    });
    expect(request).toHaveBeenCalledTimes(descriptor.chunks.length);
    expect(progress.mock.calls.flat()).toEqual(descriptor.chunks.map((chunk) => chunk.end_frame));
  });

  it.each(["run", "source", "start", "frameEnd", "frameIndex", "sequenceEnd", "sequenceIndex", "rangeStart", "rangeEnd"])("refuses a changed chunk %s before publishing progress", async (defect) => {
    // #given a schema-valid chunk with one incorrect identity or range coordinate
    const { descriptor, pages } = fixture();
    const first = pages[0];
    if (first === undefined) throw new Error("Missing fixture page");
    if (defect === "run") first.run_id = "another-run";
    if (defect === "source") first.source_hash = "b".repeat(64);
    if (defect === "start") first.start = 1;
    if (defect === "frameEnd") first.frames.pop();
    if (defect === "frameIndex") first.frames[0]!.frame_index = 1;
    if (defect === "sequenceEnd") first.events.pop();
    if (defect === "sequenceIndex") first.events[0]!.seq += 1;
    if (defect === "rangeStart") first.frames[0]!.event_start += 1;
    if (defect === "rangeEnd") first.frames.at(-1)!.event_end -= 1;
    const request = serve(pages);
    const progress = vi.fn();
    // #when the response is checked against its descriptor index
    // #then it cannot enter the replay arrays or trigger a following chunk
    await expect(fetchReplayData(descriptor, new AbortController().signal, progress)).rejects.toThrow();
    expect({ requests: request.mock.calls.length, progress: progress.mock.calls.length }).toEqual({ requests: 1, progress: 0 });
  });

  it("computes the source hash rather than accepting an unchanged echoed hash", async () => {
    // #given a descriptor whose source binding changed while its chunk headers did not
    const { descriptor, pages } = fixture();
    if (descriptor.source_binding === null) throw new Error("Missing source fixture");
    descriptor.source_binding.risk_log_hash = "d".repeat(64);
    serve(pages);
    // #when the browser hashes the binding itself
    // #then the original source_hash is no longer accepted
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toThrow("source changed");
  });

  it("refuses a changed final chunk instead of accepting echoed hash metadata", async () => {
    // #given valid earlier chunks and an invalid terminal cursor
    const { descriptor, pages } = fixture();
    pages.at(-1)!.frames[0]!.account.equity_usd += 1;
    serve(pages);
    // #when terminal delivery is considered
    // #then an extra unindexed fetch is never used to discover completion
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toThrow("checksum");
  });

  it.each(["signalTime", "knownAt"])("refuses a pending signal's future %s", (coordinate) => {
    // #given otherwise recorded frames with a pending signal from an unreached candle
    const { descriptor, pages } = fixture();
    const frames = pages.flatMap((page) => page.frames);
    const frame = frames[0]!;
    frame.pending_signals.push({
      pool_id: descriptor.pools[0]!.pool_id, side: "long", action: "entry", intent_id: null,
      signal: {
        seq: 0, candle_index: 0,
        ts: coordinate === "signalTime" ? frame.ts + 1 : frame.ts,
        known_at_ts: coordinate === "knownAt" ? frame.close_ts + 1 : frame.close_ts,
      },
    });
    // #when the complete data projection is validated
    // #then the pending proposal cannot leak before its recorded availability
    expect(() => validateReplayData({ descriptor, frames, events: pages.flatMap((page) => page.events) }))
      .toThrow("pending signal from a future candle");
  });

  it.each([true, false])("bounds decoded HTTP content before parsing (content-length: %s)", async (withLength) => {
    // #given a response exceeding one indexed chunk plus its transport envelope
    const { descriptor } = fixture();
    const body = " ".repeat(1024 * 1024 + 4097);
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(new Response(body, {
      headers: withLength ? { "content-length": String(body.length) } : {},
    })));
    // #when the stream is read
    // #then the loader refuses before an oversized JSON document is parsed
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toBeInstanceOf(ReplayTooLargeError);
  });
});

describe("cancelled and stale replay delivery", () => {
  it("does not fetch for an already aborted request", async () => {
    // #given an abandoned load generation
    const { descriptor } = fixture();
    const abort = new AbortController();
    abort.abort();
    const request = serve([]);
    // #when that generation is invoked
    // #then no work reaches the transport
    await expect(fetchReplayData(descriptor, abort.signal, vi.fn())).rejects.toMatchObject({ name: "AbortError" });
    expect(request).not.toHaveBeenCalled();
  });

  it("rejects a late fetch response even when the transport ignored cancellation", async () => {
    // #given a fetch that can resolve after abort has lost the race
    const { descriptor, pages } = fixture();
    const response = deferred<Response>();
    const request = vi.fn<typeof fetch>().mockReturnValueOnce(response.promise);
    vi.stubGlobal("fetch", request);
    const abort = new AbortController();
    const progress = vi.fn();
    const load = fetchReplayData(descriptor, abort.signal, progress);
    await vi.waitFor(() => expect(request).toHaveBeenCalledOnce());
    // #when the old generation is cancelled before its response arrives
    abort.abort();
    response.resolve(new Response(canonicalBody(pages[0]!)));
    // #then stale data never publishes progress or starts another request
    await expect(load).rejects.toMatchObject({ name: "AbortError" });
    expect({ requests: request.mock.calls.length, progress: progress.mock.calls.length }).toEqual({ requests: 1, progress: 0 });
  });

  it("rejects a late body read and cancels its reader", async () => {
    // #given response headers but a delayed streaming body
    const { descriptor, pages } = fixture();
    const body = deferred<void>();
    const cancelled = vi.fn();
    let reading = false;
    const stream = new ReadableStream<Uint8Array>({
      async pull(controller) {
        reading = true;
        await body.promise;
        controller.enqueue(new TextEncoder().encode(canonicalBody(pages[0]!)));
      },
      cancel: cancelled,
    });
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(new Response(stream)));
    const abort = new AbortController();
    const progress = vi.fn();
    const load = fetchReplayData(descriptor, abort.signal, progress);
    await vi.waitFor(() => expect(reading).toBe(true));
    // #when the body arrives only after this load was abandoned
    abort.abort();
    body.resolve();
    // #then it is discarded and the response stream is released
    await expect(load).rejects.toMatchObject({ name: "AbortError" });
    expect({ cancelled: cancelled.mock.calls.length, progress: progress.mock.calls.length }).toEqual({ cancelled: 1, progress: 0 });
  });

  it("does not start the next page after cancellation inside a progress subscriber", async () => {
    // #given an owner that abandons the load after the first complete page
    const { descriptor, pages } = fixture();
    const request = serve(pages);
    const abort = new AbortController();
    // #when that subscriber invalidates its load generation
    const load = fetchReplayData(descriptor, abort.signal, () => abort.abort());
    // #then the obsolete continuation is stopped before a second fetch
    await expect(load).rejects.toMatchObject({ name: "AbortError" });
    expect(request).toHaveBeenCalledOnce();
  });

  it("does not mix an obsolete response with a newer successful load", async () => {
    // #given two generations, with the earlier fetch still outstanding
    const { descriptor, pages } = fixture();
    const stale = deferred<Response>();
    const request = vi.fn<typeof fetch>().mockReturnValueOnce(stale.promise);
    for (const page of pages) request.mockResolvedValueOnce(new Response(canonicalBody(page)));
    vi.stubGlobal("fetch", request);
    const abort = new AbortController();
    const oldProgress = vi.fn();
    const oldLoad = fetchReplayData(descriptor, abort.signal, oldProgress);
    await vi.waitFor(() => expect(request).toHaveBeenCalledOnce());
    // #when a replacement completes before the old response finally arrives
    abort.abort();
    const replacement = await fetchReplayData(descriptor, new AbortController().signal, vi.fn());
    stale.resolve(new Response(canonicalBody(pages[0]!)));
    // #then the obsolete generation cannot publish into the replacement
    await expect(oldLoad).rejects.toMatchObject({ name: "AbortError" });
    expect({ staleProgress: oldProgress.mock.calls.length, frames: replacement.frames.length })
      .toEqual({ staleProgress: 0, frames: descriptor.frame_count });
  });
});
