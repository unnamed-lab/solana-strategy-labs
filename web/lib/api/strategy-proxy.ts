import { NextResponse } from "next/server";

import { siteOrigin } from "@/lib/marketing/metadata";

/** Use the same external origin for both the browser check and FastAPI. */
export function appOrigin(request: Request): string {
  const configured = siteOrigin();
  if (configured) return configured.origin;
  const url = new URL(request.url);
  // NextURL normalises a numeric loopback address to localhost in development.
  if (url.hostname === "localhost") {
    const port = url.port ? `:${url.port}` : "";
    const host = request.headers.get("host");
    if (host === `127.0.0.1${port}` || host === `[::1]${port}`) return `${url.protocol}//${host}`;
  }
  return url.origin;
}

export function strategyProxyRefusal(request: Request, requireOrigin: boolean): NextResponse | null {
  const origin = request.headers.get("origin");
  const fetchSite = request.headers.get("sec-fetch-site");
  if ((requireOrigin && origin === null) || (origin !== null && origin !== appOrigin(request))) {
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
