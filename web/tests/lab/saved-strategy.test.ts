import { describe, expect, it } from "vitest";

import { StrategySchema } from "@/lib/contract";
import { buildStrategy, DEFAULT_TICKET } from "@/lib/lab/ticket";
import { parseStrategyDocument, savedStrategyAccountState } from "@/lib/lab/saved-strategy";

describe("saved strategy editor helpers", () => {
  it("reports JSON syntax details without throwing", () => {
    // #given a document with a JSON syntax error
    const result = parseStrategyDocument('{"name": }');

    // #then the editor receives a precise, recoverable error
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.message).toContain("not valid JSON");
    expect(result.fields[0]?.message).toContain("Unexpected token");
  });

  it("reports strategy field errors while preserving the input boundary", () => {
    // #given valid JSON that is not a valid strategy document
    const result = parseStrategyDocument(JSON.stringify({ name: "Broken" }));

    // #then validation errors identify the document fields
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.message).toContain("strategy/v1");
    expect(result.fields.length).toBeGreaterThan(0);
    expect(result.fields.some((field) => field.path === "baseTimeframe")).toBe(true);
  });

  it("returns the validated document without rewriting its rules", () => {
    // #given a strategy produced by the existing Lab builder
    const document = buildStrategy({ ...DEFAULT_TICKET, name: "Saved setup" });

    // #when the saved editor parses it
    const result = parseStrategyDocument(JSON.stringify(document));

    // #then the parsed document is the same strategy document
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data).toEqual(StrategySchema.parse(document));
  });

  it("uses visible spot defaults for a long-only saved strategy", () => {
    // #given a saved strategy without a short entry group
    const document = buildStrategy({ ...DEFAULT_TICKET, market: "spot", direction: "long", leverage: 1 });

    // #then the account policy is explicit and cannot inherit the hidden ticket
    const account = savedStrategyAccountState(document);
    expect(account.market).toBe("spot");
    expect(account.direction).toBe("long");
    expect(account.leverage).toBe(1);
  });

  it("uses visible cross-margin defaults when a saved strategy has short rules", () => {
    // #given a saved strategy with a short entry group
    const document = buildStrategy({ ...DEFAULT_TICKET, market: "margin", direction: "both" });

    // #then the account policy exposes the synthetic margin assumptions
    const account = savedStrategyAccountState(document);
    expect(account.market).toBe("margin");
    expect(account.direction).toBe("both");
    expect(account.leverage).toBe(DEFAULT_TICKET.leverage);
  });
});
