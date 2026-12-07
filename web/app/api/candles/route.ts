import { NextResponse } from "next/server";

import { FixtureUnavailableError, apiMode, getCandles } from "@/lib/api/client";
import { TimeframeSchema } from "@/lib/contract";

/*
 * The candle series the price chart draws. The browser asks for one pool at a
 * time; this route holds the fixture path and, in live mode, the engine host.
 * A pool with no stored series is a normal answer, not an error, so the chart
 * can say so instead of drawing an empty axis.
 */

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const pool = url.searchParams.get("pool");
  const timeframe = url.searchParams.get("timeframe");

  if (pool === null || pool === "") {
    return NextResponse.json(
      { error: { code: "bad_request", message: "a pool id is required" } },
      { status: 400 },
    );
  }

  if (timeframe !== null && !TimeframeSchema.safeParse(timeframe).success) {
    return NextResponse.json(
      { error: { code: "bad_request", message: "unknown timeframe" } },
      { status: 400 },
    );
  }

  try {
    const series = await getCandles(pool, timeframe ?? undefined);
    return NextResponse.json({ mode: apiMode(), series, notice: null });
  } catch (error) {
    if (error instanceof FixtureUnavailableError) {
      return NextResponse.json({
        mode: apiMode(),
        series: null,
        notice: "No stored candle series exists for this pool, so there is no price action to draw.",
      });
    }
    return NextResponse.json(
      {
        error: {
          code: "candles_unavailable",
          message: "The candle series could not be read. Nothing was changed.",
        },
      },
      { status: 502 },
    );
  }
}
