import { afterEach, expect, it, vi } from "vitest";

afterEach(() => vi.unstubAllGlobals());

it("does not announce a copied result when the clipboard rejects a write", async () => {
  // #given
  vi.stubGlobal("navigator", { clipboard: { writeText: async () => { throw new Error("denied"); } } });
  const { copyWithFeedback } = await import("@/lib/clipboard");
  const notices: string[] = [];
  // #when
  await copyWithFeedback("run_1", "Run ID copied", message => notices.push(message));
  // #then
  expect(notices).toEqual([expect.stringMatching(/could not copy/i)]);
});
