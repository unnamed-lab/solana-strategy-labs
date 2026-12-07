import { describe, expect, it } from "vitest";

import { monogramFor, resolveTokenIdentity, tintFor } from "@/lib/tokens";

const SOL_MINT = "So11111111111111111111111111111111111111112";
const USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";

describe("resolveTokenIdentity", () => {
  it("confirms a symbol against its verified mint", () => {
    // #given the wrapped SOL mint and the SOL ticker
    // #when identity is resolved
    const resolved = resolveTokenIdentity("SOL", SOL_MINT);

    // #then the symbol's own mark is allowed
    expect(resolved).toEqual({ kind: "confirmed", symbol: "SOL" });
  });

  it("refuses a symbol whose mint belongs to a different asset", () => {
    // #given the USDC mint labelled as ETH
    // #when identity is resolved
    const resolved = resolveTokenIdentity("ETH", USDC_MINT);

    // #then the conflict is named and no mark may be drawn from the ticker
    expect(resolved.kind).toBe("conflict");
    if (resolved.kind === "conflict") expect(resolved.reason).toContain("USDC");
  });

  it("treats an unknown mint as a hint rather than a conflict", () => {
    // #given a long-tail mint that is not verified
    // #when identity is resolved
    const resolved = resolveTokenIdentity("BONK", "VxcwrWVZweDCtZXhgsC7VLA6btymh3fSVipgiBg1va54");

    // #then the symbol is kept as unverified so the caller can fall back
    expect(resolved).toEqual({ kind: "unverified", symbol: "BONK" });
  });

  it("normalises whitespace and case", () => {
    expect(resolveTokenIdentity("  usdc ", null)).toEqual({ kind: "unverified", symbol: "USDC" });
  });
});

describe("monogramFor", () => {
  it("keeps at most two letters and strips script from a hostile name", () => {
    expect(monogramFor("BONK")).toBe("BO");
    expect(monogramFor("<img src=x>")).toBe("IM");
    expect(monogramFor("")).toBe("?");
    expect(monogramFor("\u0000\u0007")).toBe("?");
  });
});

describe("tintFor", () => {
  it("is deterministic and stays inside the palette", () => {
    // #given two calls for one symbol
    const first = tintFor("BONK");
    const again = tintFor("BONK");

    // #then the colour is stable and is a real tint, not an arbitrary value
    expect(first).toEqual(again);
    expect(first.foreground).toMatch(/^#[0-9a-f]{6}$/);
    expect(first.background).toMatch(/^rgba\(\d+,\s*\d+,\s*\d+,\s*0\.\d+\)$/);
  });
});
