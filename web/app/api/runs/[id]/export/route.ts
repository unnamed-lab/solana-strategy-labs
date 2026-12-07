import { NextResponse } from "next/server";

import {
  ApiClientError,
  FixtureUnavailableError,
  exportRun,
} from "@/lib/api/client";
import type { ExportFormat } from "@/lib/contract";

/*
 * The stored run is the only source. The route never rebuilds a result, so a
 * downloaded file always matches the run the screen showed.
 */

export const dynamic = "force-dynamic";

function safeName(name: string, format: ExportFormat): string {
  const cleaned = name.replace(/[^A-Za-z0-9._-]/g, "-");
  return cleaned.toLowerCase().endsWith(`.${format}`) ? cleaned : `${cleaned}.${format}`;
}

export async function GET(
  request: Request,
  context: { params: Promise<{ id: string }> },
) {
  const { id } = await context.params;
  const format: ExportFormat = new URL(request.url).searchParams.get("format") === "json" ? "json" : "csv";

  try {
    const file = await exportRun(decodeURIComponent(id), format);
    return new NextResponse(file.body, {
      headers: {
        "content-type": `${file.content_type}; charset=utf-8`,
        "content-disposition": `attachment; filename="${safeName(file.filename, format)}"`,
        "cache-control": "no-store",
      },
    });
  } catch (error) {
    if (error instanceof FixtureUnavailableError) {
      return NextResponse.json(
        { error: { code: error.code ?? "fixture_unavailable", message: error.message } },
        { status: 404 },
      );
    }
    if (error instanceof ApiClientError) {
      return NextResponse.json(
        { error: { code: error.code ?? "api_error", message: error.message } },
        { status: error.status },
      );
    }
    return NextResponse.json(
      {
        error: {
          code: "export_failed",
          message: "That run could not be exported. The stored result is still available on screen.",
        },
      },
      { status: 500 },
    );
  }
}
