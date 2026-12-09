import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { ReplayDescriptorSchema } from "@/lib/contract/replay";
import { fetchReplayData } from "@/lib/replay/load";
import { canonicalFixtureContent } from "@/lib/replay/server";

function recorded(id = "run-replay-spot") {
  const directory = path.join(process.cwd(), "fixtures/replay/v1", id);
  const descriptor = ReplayDescriptorSchema.parse(JSON.parse(readFileSync(path.join(directory, "descriptor.json"), "utf8")));
  const bodies = descriptor.chunks.map((chunk) => canonicalFixtureContent(readFileSync(path.join(directory, `chunk-${chunk.index}.json`), "utf8")));
  return { descriptor, bodies };
}

afterEach(() => { vi.unstubAllGlobals(); });

describe("canonical replay transport integrity", () => {
  it.each(["spot", "margin", "short", "liquidation"])("retains the exact Python content digest for every %s fixture chunk", (kind) => {
    // #given engine-generated fixture envelopes containing Python float spellings
    const { descriptor, bodies } = recorded(`run-replay-${kind}`);
    // #when only the envelope is removed, without a JSON number round-trip
    const identity = bodies.map((body) => ({ hash: createHash("sha256").update(body).digest("hex"), bytes: Buffer.byteLength(body) }));
    // #then the exact sealed byte identities survive unchanged
    expect(identity).toEqual(descriptor.chunks.map(({ hash, bytes }) => ({ hash, bytes })));
  });

  it("rejects schema-valid equal-length evidence tampering without trusting hash metadata", async () => {
    // #given a body with the same indexed length but different recorded account evidence
    const { descriptor, bodies } = recorded();
    const original = bodies[0]!;
    const changed = original.replace('"equity_usd":10000.0', '"equity_usd":10001.0');
    expect({ changed: changed !== original, sameLength: changed.length === original.length }).toEqual({ changed: true, sameLength: true });
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(new Response(changed, { headers: { "x-replay-chunk-hash": descriptor.chunks[0]!.hash } })));
    const progress = vi.fn();
    // #when the browser checks the actual bytes rather than the server's echo
    // #then corrupt data cannot publish any progress
    await expect(fetchReplayData(descriptor, new AbortController().signal, progress)).rejects.toThrow("checksum");
    expect(progress).not.toHaveBeenCalled();
  });

  it("refuses a proxy's numeric reserialisation even when the parsed JSON values are equal", async () => {
    // #given canonical Python bytes and an otherwise equivalent JS JSON round-trip
    const { descriptor, bodies } = recorded();
    const original = bodies[0]!;
    const roundTrip = JSON.stringify(JSON.parse(original));
    expect(JSON.parse(original)).toEqual(JSON.parse(roundTrip));
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(new Response(roundTrip)));
    // #when that changed wire representation is delivered
    // #then it cannot claim the original content digest
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toThrow("checksum");
  });

  it("checks the raw UTF-8 bytes including a leading byte-order mark", async () => {
    // #given a response whose decoded text matches but whose exact byte identity changed
    const { descriptor, bodies } = recorded();
    const bytes = new TextEncoder().encode(`\uFEFF${bodies[0]!}`);
    descriptor.chunks[0]!.bytes = bytes.byteLength;
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockResolvedValue(new Response(bytes)));
    // #when TextDecoder discards the BOM while parsing
    // #then the independent raw-byte digest still detects it
    await expect(fetchReplayData(descriptor, new AbortController().signal, vi.fn())).rejects.toThrow("checksum");
  });

  it("refuses valid canonical bytes delivered under a different private session binding", async () => {
    // #given authentic evidence returned after the browser's wallet session changed
    const { descriptor, bodies } = recorded();
    const auth = { scope: "private", binding: "a".repeat(64), expiresAt: Math.floor(Date.now() / 1000) + 600 } as const;
    const request = vi.fn<typeof fetch>().mockResolvedValue(new Response(bodies[0], { headers: {
      "x-replay-access": "private", "x-replay-auth": "b".repeat(64), "x-replay-artifact": descriptor.artifact_hash!,
      "x-replay-session-expires-at": String(auth.expiresAt),
    } }));
    vi.stubGlobal("fetch", request);
    const progress = vi.fn();
    // #when that response reaches the session-bound browser load
    // #then even authentic content cannot enter another loaded-data session
    await expect(fetchReplayData(descriptor, new AbortController().signal, progress, auth)).rejects.toMatchObject({ name: "ReplaySessionError" });
    expect(progress).not.toHaveBeenCalled();
    expect(request.mock.calls[0]?.[1]).toMatchObject({ credentials: "same-origin", headers: { "x-replay-auth": auth.binding } });
  });
});
