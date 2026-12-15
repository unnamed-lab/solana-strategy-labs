import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ getRun: vi.fn(), getRunRiskEvents: vi.fn() }));
vi.mock("@/lib/api/client", async (original) => ({
  ...await original<typeof import("@/lib/api/client")>(),
  getRun: api.getRun,
  getRunRiskEvents: api.getRunRiskEvents,
}));
vi.mock("@/components/lab/completed-run", () => ({ CompletedRun: () => <p>Persisted result</p> }));

import ResearchPage from "@/app/runs/[id]/research/page";
import { ApiClientError } from "@/lib/api/client";

beforeEach(() => {
  vi.resetAllMocks();
  api.getRunRiskEvents.mockResolvedValue({ events: [] });
});

describe("completed research route failures", () => {
  it.each([401, 403, 404])("handles inaccessible run status %s without exposing backend details", async (status) => {
    // #given a missing run or a browser without its owning session
    api.getRun.mockRejectedValue(new ApiClientError("private backend details", status));
    // #when the server renders the completed research route
    const html = renderToStaticMarkup(await ResearchPage({ params: Promise.resolve({ id: "private-run" }) }));
    // #then recovery stays generic and no private result or exception is rendered
    expect({ recovery: html.includes("Open run history"), scope: html.includes("Simulation only"),
      access: html.includes("not accessible in this session"), leaked: /private backend details|Persisted result/.test(html) })
      .toEqual({ recovery: true, scope: true, access: true, leaked: false });
  });

  it("handles a risk event service failure without exposing a partial result", async () => {
    // #given the result loads but its risk evidence cannot be read
    api.getRun.mockResolvedValue({});
    api.getRunRiskEvents.mockRejectedValue(new ApiClientError("internal path and SQL", 503));
    // #when the route renders
    const html = renderToStaticMarkup(await ResearchPage({ params: Promise.resolve({ id: "owned-run" }) }));
    // #then the user gets a safe recovery state instead of incomplete evidence
    expect({ retry: html.includes("Retry later"), leaked: /internal path|SQL|Persisted result/.test(html) })
      .toEqual({ retry: true, leaked: false });
  });

  it("does not swallow unexpected programming errors", async () => {
    // #given an unexpected implementation error rather than an API refusal
    const failure = new Error("unexpected implementation error");
    api.getRun.mockRejectedValue(failure);
    // #when rendering the route
    // #then the framework error boundary still receives unexpected faults
    await expect(ResearchPage({ params: Promise.resolve({ id: "owned-run" }) })).rejects.toBe(failure);
  });

  it("does not hide API contract drift as a transient service failure", async () => {
    // #given a response that no longer satisfies the authoritative contract
    const failure = new ApiClientError("contract mismatch", 0, "contract_mismatch");
    api.getRun.mockRejectedValue(failure);
    // #when rendering the route
    // #then the framework boundary receives the non-retryable fault
    await expect(ResearchPage({ params: Promise.resolve({ id: "owned-run" }) })).rejects.toBe(failure);
  });

  it("renders a complete result when both reads succeed", async () => {
    // #given successful result and risk reads
    api.getRun.mockResolvedValue({});
    // #when rendering the route
    const html = renderToStaticMarkup(await ResearchPage({ params: Promise.resolve({ id: "owned-run" }) }));
    // #then a service recovery state does not replace the completed result
    expect(html).toBe("<p>Persisted result</p>");
  });

  it("keeps direct result service errors out of the recovery message", async () => {
    // #given a result service failure carrying private backend details
    api.getRun.mockRejectedValue(new ApiClientError("private backend path", 500));
    // #when rendering the route
    const html = renderToStaticMarkup(await ResearchPage({ params: Promise.resolve({ id: "owned-run" }) }));
    // #then the error stays generic with a recovery action
    expect({ retry: html.includes("Retry later"), leaked: html.includes("private backend path") })
      .toEqual({ retry: true, leaked: false });
  });
});
