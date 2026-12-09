import { NextResponse } from "next/server";

import { ApiClientError, FixtureUnavailableError, apiMode, getCandles } from "@/lib/api/client";
import { isChartTimeframe } from "@/lib/lab/timeframes";

/*
 * The candle series the price chart draws. The browser asks for one pool at a
 * time; this route holds the fixture path and, in live mode, the engine host.
 * A pool with no stored series is a normal answer, not an error, so the chart
 * can say so instead of drawing an empty axis.
 *
 * `before` pages backwards: it is exclusive, so a page never repeats the oldest
 * bar the chart already holds. `has_more` is an inference from a full page and
 * is worded as "may be more" on screen until an empty page proves otherwise.
 */

export const dynamic = "force-dynamic";

const DEFAULT_LIMIT = 400;
const MAX_LIMIT = 5_000;

export async function GET(request: Request) {
  const url = new URL(request.url);
  const pool = url.searchParams.get("pool");
  const timeframe = url.searchParams.get("timeframe");
  const beforeRaw = url.searchParams.get("before");
  const limitRaw = url.searchParams.get("limit");

  if (pool === null || pool === "") {
    return NextResponse.json(
      { error: { code: "bad_request", message: "a pool id is required" } },
      { status: 400 },
    );
  }

  if (timeframe !== null && !isChartTimeframe(timeframe)) {
    return NextResponse.json(
      { error: { code: "bad_request", message: "unknown timeframe" } },
      { status: 400 },
    );
  }

  const before = beforeRaw === null ? undefined : Number(beforeRaw);
  if (before !== undefined && (!Number.isSafeInteger(before) || before <= 0)) {
    return NextResponse.json(
      { error: { code: "bad_request", message: "before must be an epoch second" } },
      { status: 400 },
    );
  }

  const parsedLimit = limitRaw === null ? DEFAULT_LIMIT : Number(limitRaw);
  if (!Number.isSafeInteger(parsedLimit) || parsedLimit < 1) {
    return NextResponse.json(
      { error: { code: "bad_request", message: "limit must be a positive count" } },
      { status: 400 },
    );
  }
  const limit = Math.min(MAX_LIMIT, Math.trunc(parsedLimit));

  try {
    const series = await getCandles(pool, {
      timeframe: timeframe ?? undefined,
      end: before,
      limit,
    });
    const oldest = series.candles[0]?.ts ?? null;
    return NextResponse.json({
      mode: apiMode(),
      series,
      notice: null,
       has_more: series.has_more ?? series.candles.length >= limit,
      oldest_ts: oldest,
      limit,
    });
  } catch (error) {
    const noData = error instanceof ApiClientError && error.status === 404 && error.code === "no_data";
    if (
      error instanceof FixtureUnavailableError ||
      noData
    ) {
      // An empty historical page exhausts paging, not the pool's existing series.
      const exhausted = noData && before !== undefined;
      return NextResponse.json({
        mode: apiMode(),
        series: exhausted
          ? { pool_id: pool, timeframe: timeframe ?? "15m", candles: [] }
          : null,
        notice: exhausted
          ? null
           : timeframe === null
             ? "No stored candle series exists for this pool, so there is no price action to draw."
             : `No stored ${timeframe} candles are available for this pool. Select another interval or ask the operator to seed finer history. Chart reads never fetch provider data.`,
        has_more: false,
        oldest_ts: null,
        limit,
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
