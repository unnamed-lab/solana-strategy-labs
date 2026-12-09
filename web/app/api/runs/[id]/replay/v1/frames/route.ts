import { NextResponse } from "next/server";

import { getReplayFrames } from "@/lib/api/client";
import { assertReplayRequest, readReplayCanonicalChunk, replayErrorResponse, replaySessionCookie } from "@/lib/replay/server";

export const dynamic = "force-dynamic";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
  const { id } = await params;
  const query = new URL(request.url).searchParams;
  const artifact = query.get("artifact_hash") ?? "";
  const start = Number(query.get("start") ?? 0);
  if (!/^[0-9a-f]{64}$/.test(artifact) || !Number.isInteger(start) || start < 0 || start > 100_000) {
    return NextResponse.json({ error: { code: "invalid_replay_range", message: "Choose a valid frame in this replay." } }, { status: 422, headers: { "cache-control": "no-store" } });
  }
  try {
    const cookie = await replaySessionCookie();
    assertReplayRequest(request, id, cookie);
    if (query.get("format") === "canonical") return await readReplayCanonicalChunk(id, artifact, start, cookie, request.signal);
    const data = await getReplayFrames(id, artifact, start, cookie);
    return NextResponse.json(data, { headers: { "cache-control": "no-store" } });
  } catch (error) {
    return replayErrorResponse(error);
  }
}
