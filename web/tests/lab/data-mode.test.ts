import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

beforeEach(() => { vi.resetModules(); });
afterEach(() => { vi.unstubAllEnvs(); });

describe("server data mode", () => {
  it("defaults to the real cached backend without a public override", async () => {
    // #given
    vi.stubEnv("API_MODE", undefined);
    vi.stubEnv("NEXT_PUBLIC_API_MODE", "fixtures");
    // #when
    const { apiMode } = await import("@/lib/api/client");
    // #then
    expect(apiMode()).toBe("live");
  });

  it("allows synthetic data only through explicit fixtures configuration", async () => {
    // #given
    vi.stubEnv("API_MODE", "fixtures");
    // #when
    const { apiMode } = await import("@/lib/api/client");
    // #then
    expect(apiMode()).toBe("fixtures");
  });

  it("fails closed on an unknown mode instead of selecting generated data", async () => {
    // #given
    vi.stubEnv("API_MODE", "livve");
    // #when / #then
    await expect(import("@/lib/api/client")).rejects.toThrow("API_MODE must be live or fixtures");
  });
});
