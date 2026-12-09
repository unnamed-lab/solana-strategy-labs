import { describe, expect, it } from "vitest";

import { PaperReplaySchema, RiskEventsDocumentSchema } from "@/lib/contract";

describe("live risk log fields", () => {
  it.each(["ACTIVE", "DAY_HALTED", "WEEK_HALTED", "DRAWDOWN_HALTED", "KILLED", null])(
    "accepts final state %s without a synthetic session id",
    (state) => {
      // #given
      const document = { run_id: "run_live", state, events: [] };

      // #when
      const parsed = RiskEventsDocumentSchema.parse(document);

      // #then
      expect(parsed).toEqual(document);
    },
  );

  it("retains compatibility with a fixture that has no final state", () => {
    // #given
    const document = { run_id: "run_fixture", session_id: null, events: [] };

    // #when
    const parsed = RiskEventsDocumentSchema.parse(document);

    // #then
    expect(parsed).toEqual(document);
  });

  it.each([
    { run_id: "run_live", state: "made_up", events: [] },
    { run_id: "run_live", state: "ACTIVE", events: [], unexpected: true },
  ])("rejects invalid live risk fields: %j", (document) => {
    // #given / #when
    const parsed = RiskEventsDocumentSchema.safeParse(document);

    // #then
    expect(parsed.success).toBe(false);
  });
});

describe("paper replay timestamp", () => {
  const replay = { verified: false, bars: 0, trades: 0, first_difference: null };

  it.each([undefined, null, 1_796_631_140])("accepts checked_at %s", (checkedAt) => {
    // #given
    const document = checkedAt === undefined ? replay : { ...replay, checked_at: checkedAt };

    // #when
    const parsed = PaperReplaySchema.parse(document);

    // #then
    expect(parsed).toEqual(document);
  });

  it.each([-1, Number.NaN, Number.POSITIVE_INFINITY, "yesterday"])(
    "rejects an invalid replay timestamp %s",
    (checkedAt) => {
      // #given / #when
      const parsed = PaperReplaySchema.safeParse({ ...replay, checked_at: checkedAt });

      // #then
      expect(parsed.success).toBe(false);
    },
  );

  it("continues rejecting undeclared replay fields", () => {
    // #given / #when
    const parsed = PaperReplaySchema.safeParse({ ...replay, unexpected: true });

    // #then
    expect(parsed.success).toBe(false);
  });
});
