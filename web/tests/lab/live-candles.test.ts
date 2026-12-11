import { readFile } from "node:fs/promises";
import path from "node:path";

import { createElement, isValidElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { CandleResponseSchema } from "@/lib/api/browser";
import { CandleSeriesSchema, RunEnvelopeSchema, RunsListSchema, UniverseDocumentSchema, type CandleSeries, type PoolRow, type RunEnvelope, type RunSummary } from "@/lib/contract";
import { mergeCandleRows } from "@/lib/lab/candles";
import type { InitialCandleWindow } from "@/lib/lab/use-candles";

vi.mock("@/components/lab/lab-screen", () => ({ LabScreen: () => null }));
vi.mock("@/components/markets/market-browser", () => ({ MarketBrowser: () => createElement("h1", null, "Markets") }));
// Artwork is unrelated to cache selection; loading icon catalogues hides these tests behind cold transforms.
vi.mock("@/components/ui/token-icon", () => ({ SolanaMark: () => null }));
vi.mock("@hugeicons/core-free-icons", () => ({ ArrowRight01Icon: [], ChevronDownIcon: [] }));
vi.mock("@hugeicons/react", () => ({ HugeiconsIcon: () => null }));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => undefined }) }));
vi.mock("@/components/shell/page-header", () => ({
  PageHeader: ({ title }: { title: string }) => createElement("h1", null, title),
}));

const fetchMock = vi.fn<typeof fetch>();
let candles: CandleSeries;
let universe: ReturnType<typeof UniverseDocumentSchema.parse>;
let storedRun: { summary: RunSummary; envelope: RunEnvelope };

beforeAll(async () => {
  candles = CandleSeriesSchema.parse(
    JSON.parse(await readFile(path.join(process.cwd(), "fixtures/candles.json"), "utf8")),
  );
  universe = UniverseDocumentSchema.parse(
    JSON.parse(await readFile(path.join(process.cwd(), "fixtures/universe.json"), "utf8")),
  );
  const envelope = RunEnvelopeSchema.parse(JSON.parse(await readFile(path.join(process.cwd(), "fixtures/run-synthetic.json"), "utf8")));
  const runs = RunsListSchema.parse(JSON.parse(await readFile(path.join(process.cwd(), "fixtures/runs-list.json"), "utf8")));
  const summary = runs.runs.find((run) => run.id === envelope.run_id);
  if (summary === undefined) throw new Error("The synthetic run needs a matching summary");
  storedRun = { summary, envelope };
});

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("API_MODE", "live");
  vi.stubEnv("API_BASE_URL", "http://engine.test");
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function errorResponse(status: number, code: string): Response {
  return Response.json({ error: { code, message: "Synthetic API refusal" } }, { status });
}

async function candleResponse(): Promise<Response> {
  const { GET } = await import("@/app/api/candles/route");
  return GET(new Request("http://web.test/api/candles?pool=pool_test&limit=50"));
}

describe("live candle route", () => {
  it("forwards the selected chart interval and bounded exclusive history page", async () => {
    // #given
    fetchMock.mockResolvedValue(Response.json({ ...candles, pool_id: "pool_test", timeframe: "30m", candles: candles.candles.slice(0, 2), has_more: false }));
    const { GET } = await import("@/app/api/candles/route");
    // #when
    const result = await GET(new Request("http://web.test/api/candles?pool=pool_test&timeframe=30m&before=1788220800&limit=400"));
    // #then
    expect({ status: result.status, query: new URL(String(fetchMock.mock.calls[0]?.[0])).searchParams.toString(), hasMore: (await result.json()).has_more }).toEqual({
      status: 200, query: "include_metadata=true&timeframe=30m&end=1788220800&limit=400", hasMore: false,
    });
  });

  it.each(["timeframe=1w", "before=1.5", "before=Infinity", "limit=1.5", "limit=0"])("refuses invalid history input %s before the backend read", async (query) => {
    // #given
    const { GET } = await import("@/app/api/candles/route");
    // #when
    const response = await GET(new Request(`http://web.test/api/candles?pool=pool_test&${query}`));
    // #then
    expect({ status: response.status, calls: fetchMock.mock.calls.length }).toEqual({ status: 400, calls: 0 });
  });

  it("reports no stored series only for the API's no_data response", async () => {
    // #given
    fetchMock.mockResolvedValue(errorResponse(404, "no_data"));

    // #when
    const response = await candleResponse();

    // #then
    expect({ status: response.status, body: await response.json() }).toEqual({
      status: 200,
      body: {
        mode: "live",
        series: null,
        notice: "No stored candle series exists for this pool, so there is no price action to draw.",
        has_more: false,
        oldest_ts: null,
        limit: 50,
      },
    });
  });

  it.each([
    [404, "not_found"],
    [401, "unauthorised"],
    [429, "rate_limited"],
    [500, "internal_error"],
  ])("does not disguise %s %s as missing data", async (status, code) => {
    // #given
    fetchMock.mockResolvedValue(errorResponse(status, code));

    // #when
    const response = await candleResponse();

    // #then
    expect(response.status).toBe(502);
  });

  it("reports a disconnected backend as an error rather than an empty chart", async () => {
    // #given
    fetchMock.mockRejectedValue(new TypeError("Synthetic offline state"));

    // #when
    const response = await candleResponse();

    // #then
    expect(response.status).toBe(502);
  });

  it("returns stored bars and paging metadata unchanged", async () => {
    // #given
    const series = { ...candles, pool_id: "pool_test", candles: candles.candles.slice(0, 50) };
    fetchMock.mockResolvedValue(Response.json(series));

    // #when
    const response = await candleResponse();

    // #then
    expect(await response.json()).toEqual({
      mode: "live",
      series,
      notice: null,
      has_more: series.candles.length >= 50,
      oldest_ts: series.candles[0]?.ts ?? null,
      limit: 50,
    });
  });

  it("preserves the loaded candles when the next older page is exhausted", async () => {
    // #given
    const series = { ...candles, pool_id: "pool_test", candles: candles.candles.slice(0, 50) };
    fetchMock.mockResolvedValueOnce(Response.json(series));
    const previous = CandleResponseSchema.parse(await (await candleResponse()).json());
    fetchMock.mockResolvedValueOnce(errorResponse(404, "no_data"));
    const { GET } = await import("@/app/api/candles/route");

    // #when
    const response = await GET(
      new Request(`http://web.test/api/candles?pool=pool_test&before=${series.candles[0]?.ts}&limit=50`),
    );
    const older = CandleResponseSchema.parse(await response.json());
    const merged = mergeCandleRows(previous.series?.candles ?? [], older.series?.candles ?? []);

    // #then
    expect({ series: older.series, hasMore: older.has_more, notice: older.notice, merged }).toEqual({
      series: { pool_id: "pool_test", timeframe: "15m", candles: [] },
      hasMore: false,
      notice: null,
      merged: { candles: series.candles, added: 0 },
    });
  });
});

function pool(poolId: string, lastBarTs: number | null | undefined): PoolRow {
  const template = universe.pools[0];
  if (template === undefined) throw new Error("The synthetic universe needs a pool template");
  return { ...template, pool_id: poolId, last_bar_ts: lastBarTs, quality: undefined };
}

function pageReads(
  pools: ReturnType<typeof pool>[],
  seriesFor: (poolId: string) => Response,
  catalogue: ReturnType<typeof pool>[] = pools,
  storedRuns: { summary: RunSummary; envelope: RunEnvelope }[] = [],
): void {
  fetchMock.mockImplementation(async (input) => {
    const url = new URL(String(input));
    if (url.pathname === "/api/universe") return Response.json({ ...universe, pools });
    if (url.pathname === "/api/pools") return Response.json({ pools: catalogue });
    if (url.pathname === "/api/risk-presets") return Response.json({ presets: [] });
    if (url.pathname === "/api/runs") return Response.json({ runs: storedRuns.map((run) => run.summary) });
    const run = storedRuns.find((candidate) => url.pathname === `/api/runs/${candidate.summary.id}`);
    if (run) return Response.json(run.envelope);
    const risk = storedRuns.find((candidate) => url.pathname === `/api/runs/${candidate.summary.id}/risk-events`);
    if (risk) return Response.json({ run_id: risk.summary.id, state: null, events: [] });
    const match = /^\/api\/pools\/([^/]+)\/candles$/.exec(url.pathname);
    if (match?.[1]) return seriesFor(match[1]);
    throw new Error(`Unexpected synthetic request: ${url.pathname}`);
  });
}

async function initialWindow(): Promise<InitialCandleWindow | undefined> {
  const { default: LabPage } = await import("@/app/lab/page");
  const screen = await LabPage({ searchParams: Promise.resolve({}) });
  return labProps(screen)?.initialWindow;
}

function labProps(node: unknown): { initialWindow?: InitialCandleWindow; universe: { pools: PoolRow[] }; availablePools: PoolRow[] } | undefined {
  if (!isValidElement<{ children?: unknown; universe?: { pools: PoolRow[] }; availablePools?: PoolRow[]; initialWindow?: InitialCandleWindow }>(node)) return undefined;
  if (node.props.universe !== undefined && node.props.availablePools !== undefined) {
    return { universe: node.props.universe, availablePools: node.props.availablePools, initialWindow: node.props.initialWindow };
  }
  const children = Array.isArray(node.props.children) ? node.props.children : [node.props.children];
  for (const child of children) {
    const found = labProps(child);
    if (found !== undefined) return found;
  }
  return undefined;
}

describe("live Lab first paint", () => {
  it("prefers rich cached history over a one-bar pool from the latest universe", async () => {
    // #given
    pageReads([pool("thin", 1_700_000_000)], (poolId) => Response.json({
      ...candles, pool_id: poolId, candles: poolId === "thin" ? candles.candles.slice(0, 1) : candles.candles.slice(0, 240),
    }), [pool("thin", 1_700_000_000), pool("rich", 1_700_000_000)]);
    // #when
    const initial = await initialWindow();
    // #then
    expect({ pool: initial?.poolId, bars: initial?.series?.candles.length }).toEqual({ pool: "rich", bars: 240 });
  });

  it("passes the cached catalogue separately without changing the frozen universe", async () => {
    // #given
    pageReads([pool("thin", 1_700_000_000)], (poolId) => Response.json({ ...candles, pool_id: poolId }), [pool("rich", 1_700_000_000)]);
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const screen = await LabPage({ searchParams: Promise.resolve({}) });
    const props = labProps(screen);
    // #then
    expect({ frozen: props?.universe.pools.map((item) => item.pool_id), catalogue: props?.availablePools.map((item) => item.pool_id) }).toEqual({ frozen: ["thin"], catalogue: ["thin", "rich"] });
  });

  it("retains the longest thin series when no inspected pool has enough history", async () => {
    // #given
    pageReads([pool("one", 1_700_000_000), pool("twenty", 1_700_000_000)], (poolId) => Response.json({
      ...candles, pool_id: poolId, candles: candles.candles.slice(0, poolId === "one" ? 1 : 20),
    }));
    // #when
    const initial = await initialWindow();
    // #then
    expect({ pool: initial?.poolId, notice: initial?.notice?.includes("Only 20 stored 15m candles") }).toEqual({ pool: "twenty", notice: true });
  });

  it("prioritises cache quality row counts before the six-request probe cap", async () => {
    // #given
    const thin = Array.from({ length: 10 }, (_, index) => pool(`thin_${index}`, 1_700_000_000));
    const rich = { ...pool("rich", 1_700_000_000), quality: { rows: 4175, first_ts: 1_699_000_000, last_ts: 1_700_000_000, gaps: 0, missing_bars: 0, flagged_bars: 0, zero_volume_bars: 0 } };
    pageReads(thin, (poolId) => {
      if (poolId !== "rich") throw new Error("Requested thin history ahead of known rich coverage");
      return Response.json({ ...candles, pool_id: poolId });
    }, [...thin, rich]);
    // #when
    const initial = await initialWindow();
    // #then
    expect(initial?.poolId).toBe("rich");
  });

  it("uses recorded run candle counts to rank the catalogue when live quality counts are absent", async () => {
    // #given
    const thin = Array.from({ length: 10 }, (_, index) => pool(`thin_${index}`, 1_700_000_000));
    const rich = pool("rich", 1_700_000_000);
    const quality = Object.values(storedRun.envelope.manifest.validation.candles)[0];
    if (quality === undefined) throw new Error("The synthetic run needs candle quality");
    const envelope = {
      ...storedRun.envelope,
      manifest: { ...storedRun.envelope.manifest, validation: { ...storedRun.envelope.manifest.validation, candles: { "rich:15m": { ...quality, rows: 4175 } } } },
    };
    pageReads(thin, (poolId) => {
      if (poolId !== "rich") throw new Error("Requested thin history ahead of recorded rich coverage");
      return Response.json({ ...candles, pool_id: poolId });
    }, [...thin, rich], [{ summary: storedRun.summary, envelope }]);
    // #when
    const initial = await initialWindow();
    // #then
    expect(initial?.poolId).toBe("rich");
  });

  it("tries known candle coverage before an unseeded pool", async () => {
    // #given
    pageReads([pool("unseeded", null), pool("seeded", 1_700_000_000)], (poolId) => {
      if (poolId !== "seeded") throw new Error("Requested an unseeded pool before known coverage");
      return Response.json({ ...candles, pool_id: poolId });
    });

    // #when
    const initial = await initialWindow();

    // #then
    expect(initial?.poolId).toBe("seeded");
  });

  it("skips no_data from stale coverage and tries the next candidate", async () => {
    // #given
    pageReads([pool("stale", 1_700_000_000), pool("seeded", undefined)], (poolId) =>
      poolId === "stale"
        ? errorResponse(404, "no_data")
        : Response.json({ ...candles, pool_id: poolId }),
    );

    // #when
    const initial = await initialWindow();

    // #then
    expect(initial?.poolId).toBe("seeded");
  });

  it("keeps the missing state when every pool has no data", async () => {
    // #given
    pageReads([pool("unseeded", null)], () => errorResponse(404, "no_data"));

    // #when
    const initial = await initialWindow();

    // #then
    expect(initial).toEqual({ poolId: "unseeded", series: null, hasMore: false, notice: null });
  });

  it("returns an empty window without requesting candles for an empty universe", async () => {
    // #given
    pageReads([], () => {
      throw new Error("An empty universe has no candle requests");
    });

    // #when
    const initial = await initialWindow();

    // #then
    expect(initial).toEqual({ poolId: "", series: null, hasMore: false, notice: null });
  });

  it("tries another pool when a successful response contains no bars", async () => {
    // #given
    pageReads([pool("empty", undefined), pool("seeded", undefined)], (poolId) =>
      Response.json({ ...candles, pool_id: poolId, candles: poolId === "empty" ? [] : candles.candles }),
    );

    // #when
    const initial = await initialWindow();

    // #then
    expect(initial?.poolId).toBe("seeded");
  });

  it("does not spend candle requests on 61 pools with explicitly absent coverage", async () => {
    // #given
    pageReads(Array.from({ length: 61 }, (_, index) => pool(`unseeded_${index}`, null)), () => {
      throw new Error("Explicitly absent coverage must not be probed");
    });

    // #when
    await initialWindow();

    // #then
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/candles"))).toHaveLength(0);
  });

  it.each([undefined, 1_700_000_000])("caps automatic probes when coverage is %s", async (coverage) => {
    // #given
    pageReads(
      Array.from({ length: 61 }, (_, index) => pool(`stale_${index}`, coverage)),
      () => errorResponse(404, "no_data"),
    );

    // #when
    await initialWindow();

    // #then
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/candles"))).toHaveLength(6);
  });

  it.each([[404, "not_found"], [503, "unavailable"]])(
    "shows a recoverable Lab state for %s %s without generated data",
    async (status, code) => {
      // #given
      pageReads([pool("seeded", 1_700_000_000)], () => errorResponse(status, code));

      // #when
      const { default: LabPage } = await import("@/app/lab/page");
      const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve({}) }));
      // #then
      expect(markup).toContain("The Lab could not load stored data");
    },
  );

  it("keeps an offline backend out of the RSC error overlay and preserves the retry selection", async () => {
    // #given
    fetchMock.mockRejectedValue(new TypeError("Synthetic network outage"));
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve({ strategy: "saved_test" }) }));
    // #then
    expect({ offline: markup.includes("The data service is offline"), retry: markup.includes('href="/lab?strategy=saved_test"'), instructions: markup.includes("pnpm api"), leakedError: markup.includes("Synthetic network outage") }).toEqual({ offline: true, retry: true, instructions: true, leakedError: false });
  });

  it.each([{}, { strategy: "saved_test" }, { run: "run_test" }])("keeps Markets first during an outage and opens Solana only for an explicit selection %j", async (selection) => {
    // #given
    fetchMock.mockRejectedValue(new TypeError("Synthetic backend outage"));
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve(selection) }));
    // #then
    expect({ marketsFirst: markup.indexOf("Markets") < markup.indexOf("Solana pool strategy lab"), open: markup.includes("<details open="), h1: markup.match(/<h1/g)?.length }).toEqual({ marketsFirst: true, open: "strategy" in selection || "run" in selection, h1: 1 });
  });
});
