import { NextResponse } from "next/server";

export function strategyProxyRefusal(request: Request, requireOrigin: boolean): NextResponse | null {
  const origin = request.headers.get("origin");
  const fetchSite = request.headers.get("sec-fetch-site");
  if ((requireOrigin && origin === null) || (origin !== null && origin !== new URL(request.url).origin)) {
    return NextResponse.json(
      { error: { code: "origin_refused", message: "This request did not come from the app." } },
      { status: 403 },
    );
  }
  if (fetchSite?.toLowerCase() === "cross-site") {
    return NextResponse.json(
      { error: { code: "origin_refused", message: "Cross-site requests are not accepted." } },
      { status: 403 },
    );
  }
  return null;
}
