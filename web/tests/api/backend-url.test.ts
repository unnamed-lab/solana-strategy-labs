import { afterEach, describe, expect, it, vi } from "vitest";
import { backendBaseUrl } from "@/lib/api/backend-url";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("backendBaseUrl", () => {
  it("prefers the Vercel service binding over API_BASE_URL", () => {
    // #given
    vi.stubEnv("BACKEND_URL", "http://backend.internal");
    vi.stubEnv("API_BASE_URL", "http://127.0.0.1:8000");
    // #when
    const url = backendBaseUrl();
    // #then
    expect(url).toBe("http://backend.internal");
  });

  it("falls back to API_BASE_URL when no binding is injected", async () => {
    // #given
    delete process.env.BACKEND_URL;
    vi.stubEnv("API_BASE_URL", "http://engine.test");
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      Response.json({ status: "ok", mode: "live", engine_version: "test", time: 1 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    vi.stubEnv("API_MODE", "live");
    vi.resetModules();
    const { health } = await import("@/lib/api/client");
    // #when
    await health();
    // #then
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe("http://engine.test/api/health");
  });

  it("defaults to the local API when neither variable is set", () => {
    // #given
    delete process.env.BACKEND_URL;
    delete process.env.API_BASE_URL;
    // #when
    const url = backendBaseUrl();
    // #then
    expect(url).toBe("http://127.0.0.1:8000");
  });
});
