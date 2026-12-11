import { NextResponse } from "next/server";
import { ApiClientError, getPools } from "@/lib/api/client";

export const dynamic = "force-dynamic";
export async function GET(request: Request): Promise<NextResponse> {
  const query = new URL(request.url).searchParams.get("q") ?? "";
  if (query.length > 200) return NextResponse.json({ error: { message: "Search must be 200 characters or fewer." } }, { status: 400 });
  try {
    return NextResponse.json(await getPools({ q: query, ranked: true }));
  } catch (error) {
    return NextResponse.json({ error: { message: error instanceof ApiClientError ? error.message : "Pool search is unavailable. Retry." } }, { status: 503 });
  }
}
