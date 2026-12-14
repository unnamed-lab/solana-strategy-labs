import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { HistoryRequestSchema, ResearchPoolsSchema } from "@/lib/contract/research";

import { DEFAULT_RESEARCH_CRITERIA, ResearchMarketSelector, describeExclusions, describeResearchCriteria,
  inspectableResearchCriteria, relaxResearchCriteria, researchPoolsUrl } from "@/components/lab/research-market-selector";

describe("cache-only market search", () => {
  it("distinguishes a hidden match from an absent market", () => {
    // #given / #when / #then
    const results = { pools: [], total: 0, has_more: false, hidden: 1, excluded: { volume: 1 } };
    expect(ResearchPoolsSchema.parse(results)).toEqual(results);
  });
  it("keeps a pool and both token addresses distinct across the history proxy", () => {
    // #given / #when / #then
    const body = { pool_id: "A".repeat(44), base_mint: "B".repeat(44), quote_mint: "C".repeat(44), timeframe: "1h", start: 0, end: 3600 };
    expect(HistoryRequestSchema.safeParse(body)).toMatchObject({ success: true, data: body });
  });
  it("exposes discovery as a separate action from local search", () => {
    // #given / #when
    const html = renderToStaticMarkup(<ResearchMarketSelector timeframe="1h" selectedId="" onSelect={() => {}} disabled={false} />);
    // #then
    expect(html).toContain("Discover on CoinGecko");
  });
  it("encodes a literal applied query with the active timeframe", () => {
    // #given / #when
    const url = researchPoolsUrl({ ...DEFAULT_RESEARCH_CRITERIA, q: " SOL / USDC & DEX " }, "1h");
    // #then
    expect(new URL(url, "http://localhost").searchParams.get("q")).toBe("SOL / USDC & DEX");
  });
  it("omits blank minimums rather than filtering out unknown liquidity", () => {
    // #given / #when
    const url = researchPoolsUrl(inspectableResearchCriteria(), "1h");
    // #then
    expect(url).not.toMatch(/min_(liquidity|volume|candles|history)/);
  });
  it("relaxes thresholds without dropping the applied query", () => {
    // #given / #when
    const criteria = relaxResearchCriteria({ ...DEFAULT_RESEARCH_CRITERIA, q: "SOL" });
    // #then
    expect([criteria.q, criteria.minCandles, criteria.minHistoryDays]).toEqual(["SOL", "", ""]);
  });
  it("discloses restrictive defaults before the user searches", () => {
    // #given / #when
    const summary = describeResearchCriteria(DEFAULT_RESEARCH_CRITERIA, "1h");
    // #then
    expect(summary).toContain("60 cached candles; at least 30 days of history");
  });
  it("names every exclusion reason with its own count and drops empty rules", () => {
    // #given / #when
    const summary = describeExclusions({ candles: 2, span: 0, verification: 1, liquidity: 3 });
    // #then
    expect(summary).toBe("liquidity seen (3), cached candles (2), CoinGecko verification (1)");
  });
  it("renders no exclusion summary when nothing was filtered out", () => {
    // #given / #when / #then
    expect(describeExclusions({})).toBe("");
  });
  it("prevents native form submission until hydration attaches the search handler", () => {
    // #given / #when
    const html = renderToStaticMarkup(<ResearchMarketSelector timeframe="1h" selectedId="" onSelect={() => {}} disabled={false} />);
    // #then
    expect(html).toMatch(/<fieldset disabled=""/);
  });
});
