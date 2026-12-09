import { describe, expect, it } from "vitest";

import { formatMarketPrice, formatMarketTime } from "@/lib/markets/presentation";

describe("market price presentation", () => {
  it("formats a cached USD close with its currency", () => {
    // #given / #when / #then
    expect(formatMarketPrice(112418.27, "USD")).toBe("US$112,418.27");
  });
  it("keeps small prices visible instead of rounding to zero", () => {
    // #given / #when / #then
    expect(formatMarketPrice(0.00001234, "USD")).toContain("0.00001234");
  });
  it("does not assign USD when currency is unavailable", () => {
    // #given / #when / #then
    expect(formatMarketPrice(14.5, null)).toBe("14.5");
  });
  it("retains an unrecognised quote unit without treating it as currency", () => {
    // #given / #when / #then
    expect(formatMarketPrice(14.5, "USDT")).toBe("14.5 USDT");
  });
  it("uses UTC explicitly regardless of the host timezone", () => {
    // #given / #when / #then
    expect(formatMarketTime(86400)).toBe("02 Jan 1970, 00:00 UTC");
  });
});
