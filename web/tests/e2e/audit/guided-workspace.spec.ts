import { DatasetPreviewSchema } from "@/lib/contract/dataset";
import { LabRunResponseSchema } from "@/lib/api/browser";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { test, expect } from "../support/fixtures";

test("the guide can be resumed, skipped and restarted with the keyboard", async ({ page }) => {
  // #given a first visit
  await page.goto("/lab");
  const guide = page.getByRole("region", { name: "Quick guide" });
  await expect(guide).toContainText("Welcome to Strategy Lab");
  // #when progressing and reloading
  await guide.getByRole("button", { name: "Start guide" }).press("Enter");
  await page.reload();
  await expect(guide).toContainText("Choose a market");
  await guide.getByRole("button", { name: "Skip guide" }).press("Space");
  await page.reload();
  await expect(guide).toHaveCount(0);
  // #then Settings can restore the guide without changing any strategy
  await page.goto("/settings");
  await page.getByRole("link", { name: "Restart guide" }).press("Enter");
  await expect(guide).toContainText("Welcome to Strategy Lab");
});

test("a starter run binds the reviewed rules to a freshly validated range", async ({ page, audit }) => {
  // #given a real pool with source-verified candles
  const search = page.waitForResponse(response => new URL(response.url()).pathname === "/api/research/pools");
  await page.goto("/lab");
  const pool = ResearchPoolsSchema.parse(await (await search).json()).pools.find(row => row.research.candle_count >= 102);
  if (!pool) { audit.block("starter", "No cached pool with sufficient candles for EMA 50."); return; }
  const stages = page.getByRole("navigation", { name: "Research stages" });
  await expect(stages.getByRole("button")).toHaveCount(4);
  await page.locator("#market-selection li").filter({ hasText: pool.address }).getByRole("button", { name: "Select pool" }).click();
  await page.getByRole("button", { name: "Continue to strategy" }).click();
  await page.getByRole("button", { name: "Use EMA crossover" }).click();
  await page.getByRole("button", { name: "Continue to history" }).click();
  // Use a bounded native range even when a developer has imported years of history.
  await page.getByRole("button", { name: "Use this pool\u2019s verified range" }).click();
  const range = page.getByRole("group", { name: "Exact historical range" });
  const last = pool.research.last_ts;
  if (last === null || pool.research.timeframe !== "1h") throw new Error("Expected a settled hourly pool");
  const start = Math.max(pool.research.first_ts ?? 0, last - 719 * 3600);
  await range.getByLabel("Start (UTC, inclusive)").fill(new Date(start * 1000).toISOString().slice(0, 16));
  const validate = async () => {
    const response = page.waitForResponse(r => new URL(r.url()).pathname === "/api/dataset");
    await page.getByRole("button", { name: "Validate historical data" }).click();
    return DatasetPreviewSchema.parse(await (await response).json());
  };
  await validate();
  const review = page.getByRole("button", { name: "Review backtest", exact: true });
  await expect(review).toBeEnabled();
  // #when editing a date, the earlier evidence is immediately invalid
  const end = range.getByLabel("End (UTC, exclusive)");
  const value = await end.inputValue();
  await end.fill("");
  await expect(review).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await end.fill(value);
  await expect(review).toHaveCount(0);
  await expect(page.locator("#run-readiness")).toContainText("Not validated");
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  const preview = await validate();
  await page.getByRole("button", { name: "Review backtest", exact: true }).click();
  await expect(page.getByText(/EMA 20 .*crosses above EMA 50/).first()).toBeVisible();
  await audit.shot("starter-review");
  const result = page.waitForResponse(r => new URL(r.url()).pathname === "/api/runs" && r.request().method() === "POST");
  await page.getByRole("button", { name: "Run backtest", exact: true }).click();
  // #then verify the engine's returned evidence, not just navigation
  const response = await result;
  expect(response.ok()).toBe(true);
  const { run, mode } = LabRunResponseSchema.parse(await response.json());
  expect(mode).toBe("live");
  expect(JSON.parse(run.manifest.strategy)).toMatchObject({ entry: { all: [{ left: { ind: "ema", period: 20 }, op: "crossesAbove", right: { ind: "ema", period: 50 } }] } });
  expect(run.manifest.validation.datasets?.[pool.pool_id]?.fingerprint).toBe(preview.dataset.fingerprint);
  await expect(page).toHaveURL(new RegExp(`run=${run.run_id}`));
  await expect(page.getByRole("heading", { name: "Backtest results" })).toBeVisible();
  await audit.noFatalBoundary();
});
