import { afterEach, describe, expect, it, vi } from "vitest";

import { providerCompatibilityNotice, requestCompletion, testProviderConnection } from "@/lib/ai/provider";

afterEach(() => vi.unstubAllGlobals());

describe("provider compatibility and safe failures", () => {
  it("refuses the known incompatible host before transmitting credentials", async () => {
    // #given
    const fetch = vi.fn(); vi.stubGlobal("fetch", fetch);
    // #when
    const result = requestCompletion({ family: "custom", model: "test-model", baseUrl: "https://api.xingchiapi.com/v1" },
      "synthetic-test-credential", "system", [{ role: "user", content: "hello" }]);
    // #then
    await expect(result).rejects.toMatchObject({ code: "policy" });
    expect(fetch).not.toHaveBeenCalled();
  });
  it("connection probes use the same policy guard", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn());
    // #when / #then
    await expect(testProviderConnection({ family: "custom", model: "test-model", baseUrl: "https://API.XINGCHIAPI.COM/v1" },
      "synthetic-test-credential")).rejects.toMatchObject({ code: "policy" });
  });
  it.each([undefined, "bad-url", "https://api.xingchiapi.com.evil.example/v1", "https://api.openai.com/v1"])("does not misidentify another hostname: %s", base => {
    // #given / #when / #then
    expect(providerCompatibilityNotice(base)).toBeNull();
  });
  it("does not label unreadable network responses as authentication failures", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("synthetic-test-credential")));
    // #when / #then
    await expect(testProviderConnection({ family: "openai", model: "test-model" }, "synthetic-test-credential"))
      .rejects.toMatchObject({ code: "network", message: expect.not.stringContaining("synthetic-test-credential") });
  });
  it("does not infer invalid credentials from forbidden access", async () => {
    // #given
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("private-provider-policy-body", { status: 403 })));
    // #when / #then
    await expect(testProviderConnection({ family: "openai", model: "test-model" }, "synthetic-test-credential"))
      .rejects.toMatchObject({ code: "request_rejected", message: expect.not.stringContaining("private-provider-policy-body") });
  });
});
