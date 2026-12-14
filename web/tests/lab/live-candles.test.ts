import { readFile } from "node:fs/promises";
import path from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { CandleResponseSchema } from "@/lib/api/browser";
import { CandleSeriesSchema, type CandleSeries } from "@/lib/contract";
import { mergeCandleRows } from "@/lib/lab/candles";

vi.mock("@/components/lab/research-lab", () => ({ ResearchLab: () => createElement("h1", null, "Research setup") }));
vi.mock("@/components/lab/completed-run", () => ({ CompletedRun: () => createElement("h1", null, "Completed run") }));
// First paint without a Universe handoff must not load its interactive chart tree.
vi.mock("@/components/universe/lab-market-preview", () => ({ LabMarketPreview: () => { throw new Error("Unexpected market preview"); } }));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => undefined }) }));
const fetchMock = vi.fn<typeof fetch>();
let candles: CandleSeries;
beforeAll(async () => { candles = CandleSeriesSchema.parse(JSON.parse(await readFile(path.join(process.cwd(), "fixtures/candles.json"), "utf8"))); });
beforeEach(() => { vi.resetModules(); vi.stubEnv("API_MODE", "live"); vi.stubEnv("API_BASE_URL", "http://engine.test"); fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); });
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });
function refused(status: number, code: string): Response { return Response.json({ error: { code, message: "Synthetic API refusal" } }, { status }); }
async function request(query = ""): Promise<Response> {
  const { GET } = await import("@/app/api/candles/route");
  return GET(new Request(`http://web.test/api/candles?pool=pool_test&limit=50${query}`));
}

describe("live candle route", () => {
  it("forwards the selected interval and exclusive history page", async () => {
    // #given
    fetchMock.mockResolvedValue(Response.json({ ...candles, pool_id: "pool_test", timeframe: "30m", has_more: false }));
    // #when
    await request("&timeframe=30m&before=1788220800");
    // #then
    expect(new URL(String(fetchMock.mock.calls[0]?.[0])).searchParams.toString()).toBe("include_metadata=true&timeframe=30m&end=1788220800&limit=50");
  });
  it.each(["timeframe=1w", "before=1.5", "before=Infinity", "limit=1.5", "limit=0"])("refuses invalid history %s before reading backend", async (query) => {
    // #given
    const { GET } = await import("@/app/api/candles/route");
    // #when
    const response = await GET(new Request(`http://web.test/api/candles?pool=pool_test&${query}`));
    // #then
    expect([response.status, fetchMock.mock.calls.length]).toEqual([400, 0]);
  });
  it("reports no_data as missing history without generated bars", async () => {
    // #given
    fetchMock.mockResolvedValue(refused(404, "no_data"));
    // #when
    const body = CandleResponseSchema.parse(await (await request()).json());
    // #then
    expect([body.series, body.has_more]).toEqual([null, false]);
  });
  it.each([[404, "not_found"], [401, "unauthorised"], [429, "rate_limited"], [500, "internal_error"]])("does not disguise %s %s as no data", async (status, code) => {
    // #given
    fetchMock.mockResolvedValue(refused(status as number, code as string));
    // #when
    const response = await request();
    // #then
    expect(response.status).toBe(502);
  });
  it("reports a disconnected backend as an error", async () => {
    // #given
    fetchMock.mockRejectedValue(new TypeError("Synthetic offline state"));
    // #when
    const response = await request();
    // #then
    expect(response.status).toBe(502);
  });
  it("returns actual stored bars unchanged", async () => {
    // #given
    const series = { ...candles, pool_id: "pool_test", candles: candles.candles.slice(0, 50) };
    fetchMock.mockResolvedValue(Response.json(series));
    // #when
    const body = CandleResponseSchema.parse(await (await request()).json());
    // #then
    expect(body.series).toEqual(series);
  });
  it("preserves loaded bars after exhausting older history", async () => {
    // #given
    fetchMock.mockResolvedValue(refused(404, "no_data"));
    // #when
    const body = CandleResponseSchema.parse(await (await request("&before=1788220800")).json());
    const merged = mergeCandleRows(candles.candles, body.series?.candles ?? []);
    // #then
    expect([body.has_more, merged]).toEqual([false, { candles: candles.candles, added: 0 }]);
  });
});

describe("research Lab first paint", () => {
  it("does not pick a cached pool, probe candles or auto-open a stored run", async () => {
    // #given
    fetchMock.mockResolvedValue(Response.json({ presets: [] }));
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve({}) }));
    // #then
    expect({ setup: markup.includes("Research setup"), requests: fetchMock.mock.calls.map(([url]) => new URL(String(url)).pathname) }).toEqual({ setup: true, requests: ["/api/risk-presets"] });
  });
  it("preserves an explicit strategy selection in offline recovery", async () => {
    // #given
    fetchMock.mockRejectedValue(new TypeError("Synthetic private failure"));
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve({ strategy: "saved_test" }) }));
    // #then
    expect({ offline: markup.includes("The data service is offline"), retry: markup.includes('href="/lab?strategy=saved_test"'), instructions: markup.includes("pnpm api"), leaked: markup.includes("Synthetic private failure") }).toEqual({ offline: true, retry: true, instructions: true, leaked: false });
  });
  it("does not replace an unavailable requested run with another run", async () => {
    // #given
    fetchMock.mockImplementation(async () => refused(404, "not_found"));
    const { default: LabPage } = await import("@/app/lab/page");
    // #when
    const markup = renderToStaticMarkup(await LabPage({ searchParams: Promise.resolve({ run: "missing" }) }));
    // #then
    expect({ unavailable: markup.includes("This run is unavailable"), listRead: fetchMock.mock.calls.some(([url]) => String(url).endsWith("/api/runs")) }).toEqual({ unavailable: true, listRead: false });
  });
});
