import { test, expect } from "../support/fixtures";
import { openBuilder, selectHourlyMarket } from "../support/journey";
import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { ResearchPoolsSchema } from "@/lib/contract/research";

test("choosing another actual search result updates the full pool identity", async ({ page, audit }) => {
  // #given observed search results, not hardcoded pool addresses
  const pending = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/research/pools", { timeout: 60_000 });
  await page.goto("/lab");
  const response = await pending;
  expect(response.ok()).toBe(true);
  const pools = ResearchPoolsSchema.parse(await response.json()).pools.slice(0, 2);
  if (pools.length < 2) {
    audit.block("market-switch", "Fewer than two eligible cached pools were returned. Switching identities cannot be verified without another actual result.");
    return;
  }
  // #when selecting each actual row
  for (const pool of pools) {
    const row = page.locator("#market-selection li").filter({ hasText: pool.address });
    await row.getByRole("button", { name: "Select pool", exact: true }).click();
    await expect(row.getByRole("button", { name: "Selected", exact: true })).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: /3\. Validate history/ }).click();
    const history = page.locator("section").filter({ has: page.getByRole("heading", { name: "Historical data readiness", exact: true }) });
    if (!(await history.locator("details").evaluate((element) => (element as HTMLDetailsElement).open))) await history.getByText("Pool and token identity", { exact: true }).click();
    // #then the active identity, not just its abbreviated symbol, changes
    await expect(history).toContainText(pool.address);
    await expect(history).toContainText("Solana");
    await page.getByRole("button", { name: /1\. Choose market/ }).click();
  }
});

test("history loading and retry states preserve the selected pool after an injected failure", async ({ page, audit }) => {
  // #given a deliberate, classified history-service failure
  audit.expectHttp("/api/dataset", 503);
  await openBuilder(page);
  const selector = page.getByLabel("Specific Solana pool (required)");
  const pool = await selectHourlyMarket(page);
  let release: (() => void) | undefined;
  const gate = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/dataset?*", async (route) => {
    await gate;
    await route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: { code: "qa_injected", message: "QA injected historical service failure. Retry validation." } }) });
  });
  try {
    // #when validation is pending, then fails
    await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
    await expect(page.getByRole("button", { name: "Validating history…", exact: true })).toBeDisabled();
    await audit.shot("history-loading-injected");
  } finally { release?.(); }
  await expect(page.getByRole("alert").filter({ hasText: "QA injected historical service failure" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await page.unroute("**/api/dataset?*");
  const retried = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/dataset");
  await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
  expect((await retried).ok()).toBe(true);
  // #then the real validation result returns without replacing the pool
  await expect(selector).toHaveValue(pool);
  await expect(page.getByRole("heading", { name: /History eligible for backtesting|History is not eligible/ })).toBeVisible();
});

test("empty market search is explicit and does not create performance metrics", async ({ page, audit }) => {
  // #given actual cached search, not a replacement result
  await page.goto("/lab");
  // #when searching a deliberately unmatched name
  await page.getByLabel("Search pair, token address, pool address or DEX").fill("zz-no-such-playwright-pool");
  await page.getByRole("button", { name: "Search markets", exact: true }).click();
  // #then no pool or result is fabricated
  await expect(page.getByRole("heading", { name: "No eligible markets found", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await audit.shot("market-empty");
});

test("Enter submits draft filters and relaxing an empty result preserves the applied query", async ({ page, audit }) => {
  // #given real cache search with disclosed default thresholds
  await page.goto("/lab");
  const search = page.getByLabel("Search pair, token address, pool address or DEX");
  await page.getByRole("button", { name: "Advanced filters" }).click();
  await expect(page.getByText(/Defaults require verified CoinGecko candles/)).toBeVisible();
  await search.fill("zz-final-gate-no-pool");
  await page.getByLabel("Minimum cached candles", { exact: true }).fill("999999");
  // #then editing alone does not change applied criteria
  await expect(page.getByText(/^Applied\./)).toContainText("no search text");
  // #when the keyboard submits the actual form
  const submitted = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/research/pools" && response.url().includes("zz-final-gate-no-pool"));
  await search.press("Enter");
  expect((await submitted).ok()).toBe(true);
  await expect(page.getByRole("heading", { name: "No eligible markets found", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Relax thresholds, keep search", exact: true }).click();
  // #then query stays applied and only the thresholds are relaxed
  await expect(search).toHaveValue("zz-final-gate-no-pool");
  await expect(page.getByText(/^Applied\./)).toContainText('search "zz-final-gate-no-pool"');
  await expect(page.getByLabel("Minimum cached candles", { exact: true })).toHaveValue("");
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await audit.noFatalBoundary();
});

test("market API failure offers retry and recovers after the service returns", async ({ page, audit }) => {
  // #given an explicitly injected service outage, never used by the real demo
  audit.expectHttp("/api/research/pools", 503);
  await page.route("**/api/research/pools?*", (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: { code: "qa_injected", message: "QA injected market outage. Retry after checking the service." } }) }));
  // #when loading the Lab during the outage
  await page.goto("/lab");
  await expect(page.getByRole("alert").filter({ hasText: "QA injected market outage" })).toBeVisible();
  await audit.shot("market-error-injected");
  await page.unroute("**/api/research/pools?*");
  await page.getByRole("button", { name: "Retry markets", exact: true }).click();
  // #then the real cache search replaces the error state
  await expect(page.getByRole("alert").filter({ hasText: "QA injected market outage" })).toHaveCount(0);
  await expect(page.getByText(/matching pools on 1h|No eligible markets found/).first()).toBeVisible();
});

test("unverified or insufficient actual history cannot enable builder execution", async ({ page, audit }) => {
  // #given only actual cache data
  await openBuilder(page);
  await selectHourlyMarket(page);
  // #when requesting a full year of native hourly data
  await page.getByLabel("Historical period", { exact: true }).selectOption("12");
  const answer = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/dataset");
  await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
  const response = await answer;
  expect(response.ok()).toBe(true);
  const preview = DatasetPreviewSchema.parse(await response.json());
  const complete = preview.dataset.coverage_complete && preview.dataset.provider === "coingecko" && preview.dataset.candle_count >= 60 && preview.dataset.actual_start === preview.dataset.requested_start && preview.dataset.actual_end === preview.dataset.requested_end;
  // #then readiness agrees with authoritative coverage, never a fake success
  await expect(page.getByRole("heading", { name: complete ? "History eligible for backtesting" : "History is not eligible", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  if (preview.dataset.provider !== "coingecko") await expect(page.getByText("Unverified local cache", { exact: true })).toBeVisible();
  await audit.shot("history-one-year-actual-readiness");
});
