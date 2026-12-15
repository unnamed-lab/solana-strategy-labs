import { describe, expect, it } from "vitest";

import { runBlockers, strategyStatusLabel } from "@/lib/lab/readiness";

const ready = {
  signInRequired: false,
  hasInstrument: true,
  strategyState: "saved" as const,
  historyState: "validated" as const,
  historyProblem: null,
};

describe("#given a complete setup, #when readiness is derived, #then no blockers are reported", () => {
  it("reports an empty blocker list", () => {
    expect(runBlockers({ ...ready, stage: 3 })).toEqual([]);
  });
});

describe("#given missing prerequisites, #when readiness is derived, #then each blocker names its step", () => {
  it("names sign-in, market, strategy and history in workflow order", () => {
    const blockers = runBlockers({
      signInRequired: true,
      hasInstrument: false,
      strategyState: "none",
      historyState: "not-validated",
      historyProblem: null,
      stage: 3,
    });
    expect(blockers.map((blocker) => blocker.id)).toEqual(["sign-in", "market", "strategy", "history"]);
    expect(blockers[0]?.message).toContain("Sign in");
    expect(blockers[2]?.stage).toBe(1);
    expect(blockers[3]?.stage).toBe(2);
  });

  it("passes the actual history problem through instead of a generic message", () => {
    const blockers = runBlockers({
      ...ready,
      historyState: "invalid",
      historyProblem: "Insufficient candles: 40 available; at least 60 required.",
      stage: 3,
    });
    expect(blockers).toHaveLength(1);
    expect(blockers[0]?.message).toContain("40 available");
  });

  it("treats a starter strategy as runnable but flags it invalid when validation failed", () => {
    expect(runBlockers({ ...ready, strategyState: "starter-unsaved", stage: 3 })).toEqual([]);
    const invalid = runBlockers({ ...ready, strategyState: "invalid", stage: 3 });
    expect(invalid[0]?.id).toBe("strategy");
    expect(invalid[0]?.message).toContain("Save a valid strategy");
  });
});

describe("#given strategy lifecycle states, #when labels are derived, #then saved and unsaved stay distinct", () => {
  it("labels each state without implying a starter was saved", () => {
    expect(strategyStatusLabel("none")).toBe("Not selected");
    expect(strategyStatusLabel("starter-unsaved")).toBe("Starter, not saved");
    expect(strategyStatusLabel("saved")).toBe("Saved and ready");
    expect(strategyStatusLabel("invalid")).toBe("Invalid configuration");
  });
});
