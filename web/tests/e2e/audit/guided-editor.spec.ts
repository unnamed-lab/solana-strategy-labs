import { test, expect } from "../support/fixtures";
import { ResearchPoolsSchema } from "@/lib/contract/research";

test("undoing a change of dates does not revive previous eligibility", async ({ page, audit }) => {
  // #given an exact real cached range
  const search = await page.request.get("/api/research/pools?timeframe=1h&verified_only=true&min_candles=102");
  expect(search.ok()).toBe(true);
  const pool = ResearchPoolsSchema.parse(await search.json()).pools[0];
  if (!pool?.research.last_ts || !pool.research.first_ts) { audit.block("editor-dates", "No verified hourly pool"); return; }
  const end = pool.research.last_ts + 3600;
  const start = Math.max(pool.research.first_ts, end - 720 * 3600);
  await page.goto(`/strategies/new?pool=${pool.pool_id}&start=${start}&end=${end}`);
  await page.getByRole("button", { name: "Show all settings" }).click();
  await page.getByRole("button", { name: "Validate historical data" }).click();
  const save = page.getByRole("button", { name: "Save strategy", exact: true });
  await expect(save).toBeEnabled();
  // #when dates change and the edit is undone
  await page.getByLabel("Historical period", { exact: true }).selectOption("3");
  await expect(save).toBeDisabled();
  await page.getByRole("button", { name: "Undo edit" }).click();
  // #then date fields are restored, but the validation is not
  await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue("custom");
  await expect(save).toBeDisabled();
});

test("guided editor preserves disabled rules across steps and protects cancellation", async ({ page }) => {
  // #given an editable starter
  await page.goto("/strategies/new?starter=rsi");
  const nav = page.getByRole("navigation", { name: "Strategy sections" });
  await expect(nav.getByRole("button")).toHaveCount(6);
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue("RSI recovery");
  await expect(page.getByLabel("RSI period")).not.toBeVisible();
  // #when staging a disabled rule
  await nav.getByRole("button", { name: /Entry/ }).click();
  await page.getByRole("button", { name: "Add condition", exact: true }).click();
  await page.getByLabel("Enabled", { exact: true }).last().uncheck();
  await nav.getByRole("button", { name: /Exit/ }).click();
  await nav.getByRole("button", { name: /Entry/ }).click();
  await expect(page.getByLabel("Enabled", { exact: true }).last()).not.toBeChecked();
  await page.getByRole("button", { name: "Cancel editing" }).click();
  // #then Escape keeps the edits and explicit discard exits the editor
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByLabel("Enabled", { exact: true }).last()).not.toBeChecked();
  await page.getByRole("button", { name: "Cancel editing" }).click();
  await page.getByRole("button", { name: "Discard changes" }).click();
  await expect(page).toHaveURL(/\/strategies$/);
});
