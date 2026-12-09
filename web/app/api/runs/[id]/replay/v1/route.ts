import { NextResponse } from "next/server";

import { ApiClientError } from "@/lib/api/client";
import { assertReplayRequest, readReplayAccess, replayAccessHeaders, replayErrorResponse, replaySessionCookie } from "@/lib/replay/server";

export const dynamic = "force-dynamic";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }): Promise<NextResponse> {
  const { id } = await params;
  try {
    const cookie = await replaySessionCookie();
    assertReplayRequest(request, id, cookie);
    const { descriptor, auth } = await readReplayAccess(id, cookie, request.signal);
    const expected = request.headers.get("x-replay-artifact");
    if (expected !== null && expected !== descriptor.artifact_hash) throw new ApiClientError("Replay identity changed.", 409);
    return NextResponse.json(descriptor, { headers: replayAccessHeaders(auth, descriptor.artifact_hash) });
  } catch (error) {
    return replayErrorResponse(error);
  }
}

export async function HEAD(request: Request, context: { params: Promise<{ id: string }> }): Promise<Response> {
  const response = await GET(request, context);
  return new Response(null, { status: response.status, headers: response.headers });
}
