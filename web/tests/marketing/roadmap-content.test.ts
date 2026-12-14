import { describe, expect, it } from "vitest";

import { FAQ_ITEMS, ROADMAP_GROUPS, WORKFLOW } from "@/lib/marketing/content";

const STATUS_ORDER = ["Available", "In development", "Planned"] as const;

function roadmapEntry(id: string): { status: string; description: string } | undefined {
  for (const group of ROADMAP_GROUPS) {
    const item = group.items.find((candidate) => candidate.id === id);
    if (item !== undefined) return { status: group.status, description: item.description };
  }
  return undefined;
}

describe("public roadmap claims", () => {
  it("keeps the three statuses in the approved order", () => {
    // #given roadmap content used by the public pages
    // #when the status columns are prepared
    // #then they match the supplied status language
    expect(ROADMAP_GROUPS.map((group) => group.status)).toEqual(STATUS_ORDER);
  });

  it("marks live trading and multi-account coordination as planned", () => {
    // #given the current site has no venue connection or account coordination
    // #when a visitor inspects the roadmap entries
    // #then those future capabilities cannot appear as available or in development
    expect(roadmapEntry("live-market-data")?.status).toBe("Planned");
    expect(roadmapEntry("live-execution")?.status).toBe("Planned");
    expect(roadmapEntry("multi-account-workspace")?.status).toBe("Planned");
    expect(roadmapEntry("automatic-stop-management")?.status).toBe("Planned");
  });

  it("does not present the experimental paper backend as an available workflow", () => {
    // #given only experimental paper-session backend support and no public page
    // #when paper trading is listed as a future stage
    // #then its copy discloses both constraints
    const paperTrading = roadmapEntry("paper-trading-workflow");
    expect(paperTrading?.status).toBe("Planned");
    expect(paperTrading?.description).toMatch(/experimental backend/i);
    expect(paperTrading?.description).toMatch(/no supported public paper session/i);
  });

  it("keeps verified research and recorded replay in Available", () => {
    // #given the source-audited marketing capability matrix
    // #when current product capabilities are grouped
    // #then the real research and replay flows remain discoverable as available
    expect(roadmapEntry("strategy-builder")?.status).toBe("Available");
    expect(roadmapEntry("cached-history-backtests")?.status).toBe("Available");
    expect(roadmapEntry("recorded-replay")?.status).toBe("Available");
    expect(roadmapEntry("simulated-risk-analysis")?.status).toBe("Available");
  });

  it("describes the six research-to-execution stages with their actual availability", () => {
    // #given the complete customer journey in the marketing brief
    // #when the homepage workflow is rendered
    // #then its four supported stages precede the paper beta and the planned live stage
    expect(WORKFLOW.map(({ title, status }) => [title, status])).toEqual([
      ["Research", "Available"],
      ["Backtest", "Available"],
      ["Replay", "Available"],
      ["Evaluate risk", "Available"],
      ["Paper trade", "In development"],
      ["Live trade", "Planned"],
    ]);
  });

  it("answers clearly that live execution and multi-account controls are not available", () => {
    // #given a visitor asks whether Strategy Labs connects trading accounts
    const liveExecution = FAQ_ITEMS.find((item) => item.id === "live");
    const accounts = FAQ_ITEMS.find((item) => item.id === "accounts");

    // #when they read the public FAQ
    // #then no answer implies connected venues, active orders or multi-account support
    expect(liveExecution?.answer).toMatch(/does not place live orders/i);
    expect(liveExecution?.answer).toMatch(/planned/i);
    expect(accounts?.answer).toMatch(/planned/i);
    expect(accounts?.answer).toMatch(/no accounts are connected/i);
  });
});
