import { ResearchPoolsSchema } from "@/lib/contract/research";

import { test, expect } from "../support/fixtures";
import { openBuilder, selectHourlyMarket } from "../support/journey";

test("cached history recovery changes dates only on explicit selection and persists them", async ({ page, audit }) => {
  // #given a real editor reading an isolated copy of existing market evidence
  await openBuilder(page);
  const selector = page.getByLabel("Specific Solana pool (required)");
  await expect.poll(() => selector.locator("option").count()).toBeGreaterThan(1);
  const pool = (await selector.locator("option").nth(1).getAttribute("value"))!;
  await selector.selectOption(pool);
  const originalPeriod = await page.getByLabel("Historical period", { exact: true }).inputValue();
  let writes = 0;
  page.on("request", (request) => { if (new URL(request.url()).pathname.startsWith("/api/") && request.method() !== "GET") writes += 1; });
  const answer = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/research/pools");
  // #when inspecting available coverage
  await page.getByRole("button", { name: "View available history", exact: true }).click();
  const response = await answer;
  expect(response.ok()).toBe(true);
  const result = ResearchPoolsSchema.parse(await response.json()).pools.find((item) => item.pool_id === pool);
  const coverage = result?.research.available_timeframes.find((item) => item.timeframe === "1h");
  await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue(originalPeriod);
  expect(writes).toBe(0);
  await expect(page.locator("body")).not.toContainText("python -m");
  if (coverage?.first_ts == null || coverage.last_ts == null || coverage.last_ts + 3600 - coverage.first_ts > 366 * 86400) {
    audit.block("history-range-selection", "The first actual cached pool has no bounded native hourly range. Inspection passed; explicit selection/persistence needs suitable real cache evidence.");
    return;
  }
  // #when explicitly choosing cached dates, not changing rules or validating automatically
  await page.getByRole("button", { name: "Use available 1h range", exact: true }).click();
  await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue("custom");
  await expect(page.getByLabel("Execution timeframe")).toHaveValue("1h");
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  const date = (ts: number): string => new Date(ts * 1000).toISOString().slice(0, 16);
  await expect(page.getByLabel("History start (UTC, inclusive)")).toHaveValue(date(coverage.first_ts));
  await expect(page.getByLabel("History end (UTC, exclusive)")).toHaveValue(date(coverage.last_ts + 3600));
  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  // #then draft save/reopen keeps exact dates independently from strategy rules
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  await page.reload();
  await page.getByRole("button", { name: "Show all settings" }).click();
  await expect(page.getByLabel("History start (UTC, inclusive)")).toHaveValue(date(coverage.first_ts));
  await expect(page.getByLabel("History end (UTC, exclusive)")).toHaveValue(date(coverage.last_ts + 3600));
  const validation = page.waitForResponse((candidate) => new URL(candidate.url()).pathname === "/api/dataset");
  await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
  const validated = await validation;
  expect(validated.ok()).toBe(true);
  await expect(page.getByRole("heading", { name: "History eligible for backtesting", exact: true })).toBeVisible();
  const savedReady = page.waitForResponse((candidate) => new URL(candidate.url()).pathname.startsWith("/api/strategies/") && candidate.request().method() === "PATCH");
  await page.getByRole("button", { name: "Save strategy", exact: true }).click();
  expect((await savedReady).ok()).toBe(true);
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeEnabled();
  const completed = page.waitForResponse((candidate) => new URL(candidate.url()).pathname === "/api/runs" && candidate.request().method() === "POST", { timeout: 120_000 });
  await page.getByRole("button", { name: "Run backtest", exact: true }).click();
  const resultResponse = await completed;
  expect(resultResponse.ok()).toBe(true);
  const body = await resultResponse.json();
  await expect(page).toHaveURL(new RegExp(`/runs/${body.run.run_id}/research$`));
  await expect(page.getByRole("heading", { name: /Completed backtest|Completed with zero trades/ })).toBeVisible();
  await audit.noFatalBoundary();
});

test("history availability retries a failed read without changing the selected period", async ({ page, audit }) => {
  // #given an explicitly injected availability outage
  await openBuilder(page);
  const selector = page.getByLabel("Specific Solana pool (required)");
  await expect.poll(() => selector.locator("option").count()).toBeGreaterThan(1);
  await selector.selectOption((await selector.locator("option").nth(1).getAttribute("value"))!);
  audit.expectHttp("/api/research/pools", 503);
  await page.route("**/api/research/pools?*", (route) => route.fulfill({ status: 503, json: { error: { code: "qa_injected", message: "Test outage" } } }));
  // #when inspection fails
  await page.getByRole("button", { name: "View available history", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Available history could not be loaded" })).toBeVisible();
  await page.unroute("**/api/research/pools?*");
  await page.getByRole("button", { name: "Retry available history", exact: true }).click();
  // #then the real cache replaces the error, without applying a range
  await expect(page.getByLabel("Available cached history")).toContainText("Load missing history in Lab");
  await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue("2");
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await audit.noFatalBoundary();
});

test("chart-only execution intervals cannot be selected", async ({ page, audit }) => {
  // #given the actual builder and a selected cache identity
  await openBuilder(page);
  const selector = page.getByLabel("Specific Solana pool (required)");
  await expect.poll(() => selector.locator("option").count()).toBeGreaterThan(1);
  await selector.selectOption((await selector.locator("option").nth(1).getAttribute("value"))!);
  const reads: string[] = [];
  page.on("request", (request) => { if (/\/api\/(dataset|research\/pools)/.test(new URL(request.url()).pathname)) reads.push(request.url()); });
  for (const interval of ["1m", "5m", "12h"]) {
    // #when / #then each chart-only option is absent, including after selecting a market
    await expect(page.getByLabel("Execution timeframe").locator(`option[value="${interval}"]`)).toHaveCount(0);
  }
  expect(reads.filter(url => ["1m", "5m", "12h"].includes(new URL(url).searchParams.get("timeframe") ?? ""))).toEqual([]);
  await audit.noFatalBoundary();
});

test("a late availability response cannot apply dates from the previous interval", async ({ page }) => {
  // #given a delayed real availability response
  await openBuilder(page);
  await selectHourlyMarket(page, true);
  let release: (() => void) | undefined;
  const gate = new Promise<void>((resolve) => { release = resolve; });
  let markIntercepted: (() => void) | undefined;
  const intercepted = new Promise<void>((resolve) => { markIntercepted = resolve; });
  let markDelivered: (() => void) | undefined;
  const delivered = new Promise<void>((resolve) => { markDelivered = resolve; });
  await page.route("**/api/research/pools?*", async (route) => {
    const response = await route.fetch();
    markIntercepted?.();
    await gate;
    await route.fulfill({ response });
    markDelivered?.();
  });
  try {
    await page.getByRole("button", { name: "View available history", exact: true }).click();
    await intercepted;
    // #when switching interval before the old response completes
    await page.getByLabel("Execution timeframe").selectOption("4h");
    release?.();
    await delivered;
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    // #then old availability cannot select dates or grant readiness
    await expect(page.getByRole("button", { name: "Use available 1h range", exact: true })).toHaveCount(0);
    await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue("2");
    await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  } finally { release?.(); await page.unrouteAll({ behavior: "wait" }); }
});
