import { createHash } from "node:crypto";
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
import { BROWSER_REPLAY_LIMITS, fetchReplayData, replaySections, ReplayTooLargeError, validateReplayData } from "@/lib/replay/load";
import { canonicalFixtureContent } from "@/lib/replay/server";
import { createReplayIndex } from "@/lib/replay/state";
import { createReplayController } from "@/lib/replay/use-replay";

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
  it("verifies 200,000 events and plays all 50,000 frames in order with one play action", async () => {
    // #given signed synthetic chunks made on demand to avoid a large test file
    const { descriptor, pages } = fixture();
    const first = pages[0]!;
    const frame = first.frames[0]!;
    const event = first.events[0]!;
    descriptor.frame_count = 50_000;
    descriptor.event_count = 200_000;
    const makeBody = (start: number): string => {
      const frames = Array.from({ length: 200 }, (_, offset) => {
        const index = start + offset;
        const ts = frame.ts + 900 * index;
        return { ...frame, frame_index: index, ts, close_ts: ts + 900,
          active_candles: frame.active_candles.map(c => ({ ...c, index, candle: { ...c.candle, ts } })),
          indicator_values: [], event_start: index * 4, event_end: (index + 1) * 4 };
      });
      const events = frames.flatMap(f => Array.from({ length: 4 }, (_, j) => ({ ...event,
        id: `synthetic-${f.event_start + j}`, frame_index: f.frame_index, ts: f.ts, seq: f.event_start + j, evidence: {} })));
      return JSON.stringify({ events, frames, run_id: descriptor.run_id, start,
        schema: "replay-frames-content/v1", source_hash: first.source_hash });
    };
    descriptor.chunks = Array.from({ length: 250 }, (_, index) => {
      const body = makeBody(index * 200);
      return { index, start_frame: index * 200, end_frame: (index + 1) * 200,
        start_seq: index * 800, end_seq: (index + 1) * 800,
        hash: createHash("sha256").update(body).digest("hex"), bytes: Buffer.byteLength(body) };
    });
    let calls = 0;
    vi.stubGlobal("fetch", async (url: string) => {
      const start = Number(new URL(url, "http://replay.test").searchParams.get("start"));
      if (calls++ * 200 !== start) throw new Error("Repeated or skipped chunk");
      return new Response(makeBody(start));
    });
    // #when playback catches the buffer repeatedly
    let player: ReturnType<typeof createReplayController> | undefined;
    let reached = 0;
    const advance = (data: Parameters<typeof createReplayIndex>[0]): void => {
      const index = createReplayIndex(data);
      if (!player) { player = createReplayController(index); player.play(); }
      else player.extend(index);
      while (reached < index.frameCount) {
        if (player.getSnapshot().cursor !== reached++) throw new Error("Playback skipped a frame");
        player.dispatch({ type: "advance" });
      }
    };
    const loaded = await fetchReplayData(descriptor, new AbortController().signal, () => {}, undefined, prefix => {
      advance(prefix);
      reached--; // the last verified frame stays on screen until the next batch arrives
    });
    advance(loaded);
    // #then
    expect([calls, reached, loaded.events.at(-1)?.seq, player?.getSnapshot().status]).toEqual([250, 50_000, 199_999, "complete"]);
  }, 120_000);
  it("admits one continuous 50,000 frame and 200,000 event timeline", () => {
    // #given a 250 chunk recording
    const { descriptor } = fixture();
    descriptor.frame_count = 50_000;
    descriptor.event_count = 200_000;
    descriptor.chunks = Array.from({ length: 250 }, (_, index) => ({
      index, start_frame: index * 200, end_frame: (index + 1) * 200,
      start_seq: index * 800, end_seq: (index + 1) * 800, bytes: 960000, hash: "a".repeat(64),
    }));
    // #when / #then
    expect(replaySections(descriptor).at(-1)?.end).toBe(50_000);
  });
  it("continues from the verified frontier without a second Play or resetting the cursor", () => {
    // #given a prefix ending just before the last frame
    const { descriptor, pages } = fixture();
    const frames = pages.flatMap(page => page.frames);
    const events = pages.flatMap(page => page.events);
    const prefix = createReplayIndex({ descriptor, frames: frames.slice(0, -1),
      events: events.slice(0, frames.at(-1)!.event_start), buffering: true });
    const player = createReplayController(prefix);
    player.seek(frames.length - 3);
    player.play();
    // #when the scheduler reaches the buffer before verification catches up
    player.dispatch({ type: "advance" });
    player.dispatch({ type: "advance" });
    const waiting = player.getSnapshot();
    player.extend(createReplayIndex({descriptor, frames, events}));
    player.dispatch({ type: "advance" });
    // #then
    expect([waiting.cursor, waiting.status, player.getSnapshot().cursor, player.getSnapshot().status])
      .toEqual([frames.length - 2, "playing", frames.length - 1, "complete"]);
  });
  it("partitions the six-month trace without gaps or increasing the resident budget", () => {
    // #given the scale of the six-month 15m capture
    const { descriptor } = fixture();
    descriptor.frame_count = 17568; descriptor.event_count = 71323;
    descriptor.chunks = Array.from({length:112}, (_, index) => ({
      index, start_frame: index*157, end_frame: index===111 ? 17568 : (index+1)*157,
      start_seq: index*637, end_seq: index===111 ? 71323 : (index+1)*637,
      bytes: 960000, hash: "a".repeat(64),
    }));
    // #when
    const parts = replaySections(descriptor);
    // #then
    expect(parts.flatMap(part => descriptor.chunks.slice(part.first, part.after))).toEqual(descriptor.chunks);
    expect(parts.every(part => part.end - part.start <= 10000 && part.bytes <= 32*1024*1024)).toBe(true);
    expect(parts.at(-1)?.end).toBe(17568);
  });

  it("rejects a gap in the final section before fetching the first section", () => {
    // #given / #when / #then
    const { descriptor } = fixture();
    descriptor.chunks.at(-1)!.start_seq++;
    expect(() => replaySections(descriptor)).toThrow(/inconsistent/);
  });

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
