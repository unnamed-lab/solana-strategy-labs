import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buildStrategy, DEFAULT_TICKET } from "@/lib/lab/ticket";

const fetchMock = vi.fn<typeof fetch>();
const CSRF = "a".repeat(64);
const document = buildStrategy(DEFAULT_TICKET);

function saved(index: number) {
  return {
    id: `s${index}`,
    document,
    strategy_hash: index.toString(16).padStart(64, "0"),
    revision: 1,
    created_at: 1_700_000_000 + index,
    updated_at: 1_700_000_000 + index,
    archived_at: null,
  };
}

function page(indexes: number[]): Response {
  return Response.json({ strategies: indexes.map(saved) });
}

async function loadDrafts() {
  const { listSavedStrategies } = await import("@/lib/api/strategies");
  return listSavedStrategies();
}

beforeEach(() => {
  vi.resetModules();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("saved strategy pagination", () => {
  it("asks for the backend ceiling and stops after a short page", async () => {
    // #given
    fetchMock
      .mockResolvedValueOnce(Response.json({ csrf_token: CSRF }))
      .mockResolvedValueOnce(page([1, 2, 3]));

    // #when
    const drafts = await loadDrafts();

    // #then
    expect(drafts.map((draft) => draft.id)).toEqual(["s1", "s2", "s3"]);
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/strategies/session",
      "/api/strategies?limit=100&offset=0",
    ]);
  });

  it("reads the next page when a full page comes back and keeps one copy of each draft", async () => {
    // #given
    const firstPage = Array.from({ length: 100 }, (_, index) => index + 1);
    fetchMock
      .mockResolvedValueOnce(Response.json({ csrf_token: CSRF }))
      .mockResolvedValueOnce(page(firstPage))
      .mockResolvedValueOnce(page([100, 101]));

    // #when
    const drafts = await loadDrafts();

    // #then
    expect(drafts).toHaveLength(101);
    expect(drafts.at(-1)?.id).toBe("s101");
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "/api/strategies/session",
      "/api/strategies?limit=100&offset=0",
      "/api/strategies?limit=100&offset=100",
    ]);
  });

  it("surfaces a failed page instead of returning a partial list", async () => {
    // #given
    fetchMock
      .mockResolvedValueOnce(Response.json({ csrf_token: CSRF }))
      .mockResolvedValueOnce(Response.json({ error: { code: "backend_unreachable", message: "Saved strategies are temporarily unavailable." } }, { status: 503 }));

    // #when / #then
    await expect(loadDrafts()).rejects.toMatchObject({ status: 503 });
  });

  it("does not publish the first 100 drafts when the next read fails", async () => {
    // #given
    fetchMock.mockResolvedValueOnce(Response.json({ csrf_token: CSRF }))
      .mockResolvedValueOnce(page(Array.from({ length: 100 }, (_, i) => i)))
      .mockResolvedValueOnce(Response.json({}, { status: 429 }));
    // #when / #then
    await expect(loadDrafts()).rejects.toMatchObject({ status: 429 });
  });

  it("refuses to present repeated full pages as a complete history", async () => {
    // #given
    fetchMock.mockResolvedValueOnce(Response.json({ csrf_token: CSRF }))
      .mockImplementation(async () => page(Array.from({ length: 100 }, (_, i) => i)));
    // #when / #then
    await expect(loadDrafts()).rejects.toMatchObject({ status: 502 });
  });
});
