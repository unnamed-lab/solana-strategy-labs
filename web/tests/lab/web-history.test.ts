import { afterEach, expect, it, vi } from "vitest";
import { historyWindow, loadHistory } from "@/lib/lab/history";

const address = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2";
const selection = { poolId: address, timeframe: "15m", start: 1781336700, end: 1797147900 } as const;
afterEach(() => vi.unstubAllGlobals());

it("uses six calendar months with a 15-second settlement cutoff", () => {
  // #given / #when / #then
  expect(historyWindow("15m", 6, selection.end + 15)).toEqual({ start: selection.start, end: selection.end });
  expect(historyWindow("15m", 6, selection.end + 14).end).toBe(selection.end - 900);
});

it("clamps months to the last real calendar day", () => {
  // #given / #when / #then
  const leap = historyWindow("1d", 6, Date.UTC(2024, 7, 31, 4) / 1000);
  expect(leap.start).toBe(Date.UTC(2024, 1, 29) / 1000);
});

it("reports provider limits without submitting a run", async () => {
  // #given
  const server = vi.fn().mockResolvedValueOnce(Response.json({ csrf_token: "a".repeat(64) }))
    .mockResolvedValueOnce(Response.json({ error: { code: "history_limit", message: "Choose a shorter period." } }, { status: 429 }));
  vi.stubGlobal("fetch", server);
  // #when / #then
  await expect(loadHistory(selection, new AbortController().signal)).rejects.toThrow("Choose a shorter period.");
  expect(server.mock.calls.map(call => call[0])).toEqual(["/api/strategies/session", "/api/research/history"]);
});

it("requests the selected pool with both expected mints, never the mint as a pool", async () => {
  // #given
  const server = vi.fn().mockResolvedValueOnce(Response.json({ csrf_token: "a".repeat(64) }))
    .mockResolvedValueOnce(Response.json({ error: { code: "identity_changed", message: "Check the mint." } }, { status: 409 }));
  vi.stubGlobal("fetch", server);
  const baseMint = "B".repeat(44), quoteMint = "C".repeat(44);
  // #when
  await expect(loadHistory({ ...selection, baseMint, quoteMint }, new AbortController().signal)).rejects.toThrow("Check the mint.");
  // #then
  expect(JSON.parse(server.mock.calls[1]![1].body)).toMatchObject({ pool_id: address, base_mint: baseMint, quote_mint: quoteMint });
});
