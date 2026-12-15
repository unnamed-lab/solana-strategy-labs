import type { Page, Route } from "playwright/test";

import type { DiscoveryPool } from "@/lib/contract/discovery";

import { expect, test } from "../support/fixtures";

// Synthetic responses for the browser boundary only. Two venues list the same pair.
const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ";
const pools: DiscoveryPool[] = Array.from({ length: 12 }, (_, index) => {
  const address = alphabet.charAt(index).repeat(43);
  return {
    id: `solana:${address}`, pool_id: address, address, network: "solana",
    name: index < 2 ? "TEST / USD" : index === 9 ? "LongSymbol".repeat(15) : `Synthetic ${index} / USD`,
    dex_id: index === 1 ? "second" : "first", dex_name: index === 1 ? "Second DEX" : "First DEX",
    base_token: { address: "P".repeat(43), symbol: "TEST", name: null, image_url: null },
    quote_token: { address: "Q".repeat(43), symbol: "USD", name: null, image_url: null },
    created_at: 1700000000 + index, observed_at: 1750000000, price_usd: index + 1,
    change_h24_pct: index - 4, volume_h24_usd: index === 2 ? 0 : 10000 * (index + 1),
    liquidity_usd: index === 0 ? null : 100000 * index, buys_h24: index === 2 ? 0 : 3,
    sells_h24: 0, issues: index === 0 ? ["Liquidity unavailable"] : [],
    status: index === 2 ? "inactive" : "active", stale: true,
  };
});
const second = pools[1]!;

async function syntheticTransport(page: Page): Promise<void> {
  await page.route(/\/api\/universe\?/, async route => {
    const dataset = new URL(route.request().url()).searchParams.get("dataset");
    const list = dataset === "trending" ? [second] : dataset === "new" ? [] : pools;
    await route.fulfill({ json: {
      dataset, network: "solana", source: "coingecko", cache_only: true, available: true,
      observed_at: 1750000000, newest_observation: 1750000000, stale: true, pools: list,
      summary: null, skipped: 0, pages: 1, provider_has_more: false, notice: "Synthetic test only",
      dexes: ["first", "second"],
    } });
  });
  await page.route("**/api/universe/pools/*", async route => {
    const pool = pools.find(row => route.request().url().endsWith(row.address));
    await route.fulfill({ json: { pool, cache_only: true, source: "coingecko", as_of: 1750000000, history: [] } });
  });
  await page.route("**/api/candles?*", async route => {
    const query = new URL(route.request().url()).searchParams;
    const pool = query.get("pool");
    const timeframe = query.get("timeframe");
    const before = query.get("before");
    const step = timeframe === "1h" ? 3600 : 900;
    const start = before ? Number(before) - 3 * step : 1728000000;
    const price = pool === second.address ? 20 : 10;
    const candles = [2, 1, 0, 0].map(index => ({ ts: start + step * index,
      o: price, c: price + index, h: price + 4, l: price - 1, v: 300, flags: 0 }));
    await route.fulfill({ json: { mode: "live", series: timeframe === "5m" ? null : {
      pool_id: pool, timeframe, candles, provider: "coingecko", currency: "usd", source_timeframe: timeframe, derived: false,
    }, notice: null, has_more: !before && timeframe === "1h", oldest_ts: start, limit: 400 } });
  });
  await page.route("**/api/research/pools?*", async route => {
    const timeframe = new URL(route.request().url()).searchParams.get("timeframe");
    const row = {pool_id: second.address, address: second.address, name: second.name, dex: second.dex_id,
      base_token: second.base_token.address, quote_token: second.quote_token.address, base_symbol: "TEST", quote_symbol: "USD",
      created_at: second.created_at, reserve_usd_seen: null, volume_h24_usd_seen: null,
      research: {timeframe, first_ts: null, last_ts: null, candle_count: 0, provider: "unknown", history_days: 0,
        retrieved_at: null, flagged_candles: 0, warnings: [], available_timeframes: []}};
    await route.fulfill({json: {pools: [row], total: 1, has_more: false}});
  });
}

test.beforeEach(async ({page}) => { await syntheticTransport(page); });

test("duplicate symbols retain pool address, interval, chart and Lab identity", async ({page, audit}) => {
  // #given two pools with the same symbols
  await page.goto("/universe");
  const panel = page.getByRole("complementary", {name: "Selected pool details"});
  await expect(panel).toContainText("First DEX");
  await expect(page.getByText(/Stale/i).first()).toBeVisible();
  // #when selecting the non-first pool using only the keyboard
  const other = page.locator("tbody tr").filter({hasText: "Second DEX"}).getByRole("rowheader").getByRole("button");
  await other.focus();
  await other.press("Enter");
  await expect(other).toHaveAttribute("aria-pressed", "true");
  await expect(panel).toContainText("Second DEX");
  await panel.getByRole("button", {name: "5m", exact: true}).click();
  await expect(panel).toContainText("No 5m history available");
  await expect(panel.locator("canvas")).toHaveCount(0);
  await panel.getByRole("button", {name: "1h", exact: true}).click();
  await expect(panel.locator("canvas").first()).toBeVisible();
  await panel.getByText(/Chart data table/).click();
  const rows = panel.getByRole("table").locator("tbody tr");
  await expect(rows.last().locator("td").nth(3)).toHaveText("22");
  // The chart also pages older candles automatically when the visible range
  // reaches the first bars, which can unmount the button mid-click. Either
  // path must end with the older fixture candles loaded.
  if ((await rows.count()) < 6) {
    await panel.getByRole("button", {name: "Load older history"}).click({timeout: 5_000}).catch(() => undefined);
  }
  await expect(rows).toHaveCount(6);
  // Chart paging re-renders the panel; a link click can be lost while that
  // settles. Retry the click until navigation lands, then assert the URL.
  const useInLab = panel.getByRole("link", {name: "Use in Lab"});
  await expect.poll(async () => {
    if (!page.url().includes("/lab?")) await useInLab.click({timeout: 3_000}).catch(() => undefined);
    return page.url();
  }, {timeout: 20_000}).toMatch(new RegExp(`/lab\\?pool=${second.address}.*timeframe=1h`));
  // #then the Lab automatically inspects the same historical market without running
  await expect(page).toHaveURL(new RegExp(`/lab\\?pool=${second.address}.*timeframe=1h`));
  const preview = page.getByRole("region", {name: "Market carried from Universe"});
  await expect(preview).toContainText(second.address);
  await preview.getByRole("button", {name: "Inspect selected-market preview"}).click();
  await expect(preview.getByRole("region", {name: /1h historical chart/}).locator("canvas").first()).toBeVisible();
  await expect(page.getByRole("button", {name: "Run backtest", exact: true})).toBeDisabled();
  await audit.noFatalBoundary();
});

test("filters, paging and favourites keep detail within the displayed results", async ({page, audit}) => {
  // #given a stale, partially observed imported set
  await page.goto("/universe");
  const table = page.getByRole("table").first();
  await expect(table.locator("tbody tr")).toHaveCount(10);
  const row = table.locator("tr").filter({hasText: "Second DEX"});
  await row.getByRole("button", {name: /Favourite/}).click();
  await row.getByRole("rowheader").getByRole("button").click();
  // #when paging away from a selection and then searching across imported pools
  await page.getByRole("button", {name: "Next", exact: true}).click();
  await expect(table.locator("tbody tr")).toHaveCount(2);
  await expect(page.getByRole("complementary", {name: "Selected pool details"})).not.toContainText("Second DEX");
  const search = page.getByRole("searchbox");
  await search.fill("Second DEX");
  await search.press("Enter");
  await expect(table.locator("tbody tr")).toHaveCount(1);
  await page.reload();
  await page.getByRole("button", {name: "Watchlist", exact: true}).click();
  // #then the persisted favourite and filters apply to the correct address
  await expect(row.getByRole("button", {name: /Unfavourite/})).toBeVisible();
  await row.getByRole("button", {name: /Unfavourite/}).click();
  await expect(page.getByText(/No favourites/)).toBeVisible();
  await page.getByRole("button", {name: "DEX pools", exact: true}).click();
  await search.fill("");
  await search.press("Enter");
  await page.getByRole("button", {name: "Highest volume"}).click();
  await expect(table.locator("tbody tr").first()).toContainText("Synthetic 11");
  await page.getByRole("button", {name: "Inactive pools"}).click();
  await expect(table.locator("tbody tr")).toHaveCount(1);
  await expect(table.locator("tbody tr")).toContainText("Inactive");
  await page.getByRole("button", {name: "Trending"}).click();
  await expect(row).toBeVisible();
  await page.getByRole("button", {name: "Newest"}).click();
  await expect(page.getByText(/No pools/).first()).toBeVisible();
  await audit.noFatalBoundary();
});

test("transient errors recover and unsupported intervals are explicit", async ({page, audit}) => {
  // #given a failed first read
  audit.expectHttp("/api/universe", 503);
  const failOnce = (route: Route) => route.fulfill({status:503,json:{error:{code:"offline",message:"Retry later."}}});
  await page.route(/\/api\/universe\?/, failOnce);
  // #when retrying the current scope, the transient failure recovers
  await page.goto("/universe");
  await expect(page.getByRole("button", {name:"Retry pool data"})).toBeVisible();
  await page.unroute(/\/api\/universe\?/, failOnce);
  await page.getByRole("button", {name:"Retry pool data"}).click();
  await expect(page.locator("canvas").first()).toBeVisible();
  // #when opening an unsupported interval directly, it is explicit with no chart
  await page.goto("/universe?timeframe=2h");
  await expect(page.getByText(/unsupported interval/i)).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
  await page.getByRole("button", {name:"15m",exact:true}).click();
  await expect(page.locator("canvas").first()).toBeVisible();
  await audit.noFatalBoundary();
});

test("long names, focus and chart controls fit desktop, tablet and phone widths", async ({page, audit}) => {
  // #given the longest name selected
  await page.goto(`/universe?pool=${pools[9]!.address}`);
  const panel = page.getByRole("complementary", {name:"Selected pool details"});
  await expect(panel.getByRole("link", {name:"Use in Lab"})).toBeVisible();
  // #when resizing, the table may scroll, the document may not
  for (const width of [1672,1440,1280,1024,820,768,390,375,320]) {
    await page.setViewportSize({width,height:width > 1200 ? 941 : 844});
    // #then
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1);
    await expect(panel.getByRole("button", {name: "Copy pool address"})).toBeVisible();
  }
  await audit.noFatalBoundary();
});
