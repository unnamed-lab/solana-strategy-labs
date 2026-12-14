import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ listRuns: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...await original<typeof import("@/lib/api/client")>(),
  listRuns: api.listRuns,
}));

import { GET } from "@/app/api/runs/route";
import { ApiClientError } from "@/lib/api/client";

beforeEach(() => vi.resetAllMocks());

describe("run proxy error responses", () => {
  it("maps contract failures to a valid HTTP response instead of throwing a RangeError", async () => {
    // #given
    api.listRuns.mockRejectedValue(new ApiClientError("The stored result could not be validated.", 0, "contract_mismatch"));
    // #when
    const response = await GET();
    // #then
    expect(response.status).toBe(502);
  });

  it("preserves an actual backend access refusal", async () => {
    // #given
    api.listRuns.mockRejectedValue(new ApiClientError("Access refused.", 403, "forbidden"));
    // #when
    const response = await GET();
    // #then
    expect(response.status).toBe(403);
  });
});
