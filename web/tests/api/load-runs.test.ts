import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import pools from "@/fixtures/pools.json";
import risk from "@/fixtures/risk-events.json";
import envelope from "@/fixtures/run-liquidation.json";
import history from "@/fixtures/runs-list.json";

vi.mock("next/headers", () => ({ cookies: async () => new Map() }));

const summary = history.runs.find((row) => row.id === envelope.run_id)!;

function serveHistory(count: number, failId?: string) {
  const rows = Array.from({ length: count }, (_, i) => ({
    ...summary, id: `run_${i}`, created_at: summary.created_at - i,
  }));
  const paths: string[] = [];
  vi.stubGlobal("fetch", async (url: string) => {
    const { pathname, search, searchParams } = new URL(url);
    paths.push(pathname + search);
    if (pathname === "/api/pools") return Response.json(pools);
    if (pathname === "/api/runs") {
      const offset = Number(searchParams.get("offset"));
      return Response.json({ runs: rows.slice(offset, offset + Number(searchParams.get("limit") ?? 50)) });
    }
    const id = pathname.split("/")[3];
    if (id === failId) return Response.json({ error: { code: "rate_limited", message: "Slow down" } }, { status: 429 });
    const data = pathname.endsWith("/risk-events") ? risk : envelope;
    return Response.json({ ...data, run_id: id });
  });
  return paths;
}

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("API_MODE", "live");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("stored run history", { timeout: 30_000 }, () => {
  it("loads a list view without requesting unused risk logs", async () => {
    // #given
    const paths = serveHistory(2);
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    const { runs } = await loadRuns({ riskEvents: false });
    // #then
    expect({ ids: runs.map(run => run.id), paths: paths.sort() }).toEqual({
      ids: ["run_0", "run_1"],
      paths: ["/api/pools", "/api/runs/run_0", "/api/runs/run_1", "/api/runs?limit=200&offset=0"],
    });
  });

  it("keeps actual stored risk evidence for report and settings reads", async () => {
    // #given
    serveHistory(1);
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    const { runs } = await loadRuns();
    // #then
    expect(runs[0]?.riskEvents[0]?.rule).toBe("maxLeverage");
  });

  it("keeps the previous evidence window for default consumers and includes a linked report", async () => {
    // #given
    const paths = serveHistory(198);
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    const { runs, truncated } = await loadRuns({ selectedId: "run_190" });
    // #then
    expect([runs.length, truncated, runs.at(-1)?.id, paths.filter(path => path.endsWith("/risk-events")).length])
      .toEqual([51, true, "run_190", 51]);
  });

  it("does not assign a new run the same visible ID when the window advances", async () => {
    // #given
    serveHistory(201);
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    const { runs } = await loadRuns({ riskEvents: false });
    // #then
    expect(runs[0]?.code).toBe("run_0");
  });

  it.each([0, 51, 200, 201])("distinguishes a full page from truncation at %i rows", async (count) => {
    // #given
    const paths = serveHistory(count);
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    const { runs, truncated } = await loadRuns({ riskEvents: false });
    // #then
    // List views cap envelopes at the newest 100 runs by design (b2be836);
    // the summaries probe past 200 still decides the second page request,
    // and truncation surfaces whenever the window hides summaries.
    expect([runs.length, truncated, paths.filter(path => path.startsWith("/api/runs?")).length])
      .toEqual([Math.min(count, 100), count > 100, count >= 200 ? 2 : 1]);
  });

  it("propagates a refusal and stops scheduling further envelopes", async () => {
    // #given
    const paths = serveHistory(50, "run_0");
    const { loadRuns } = await import("@/lib/view/load");
    // #when
    await expect(loadRuns({ riskEvents: false })).rejects.toMatchObject({ status: 429 });
    await new Promise<void>(resolve => setImmediate(resolve));
    // #then only the first in-flight batch can have started
    expect(paths.filter(path => path.startsWith("/api/runs/"))).toHaveLength(3);
  });
});
