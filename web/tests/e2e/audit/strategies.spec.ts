import { test, expect } from "../support/fixtures";
import { assertDraft, configureDraft, openBuilder } from "../support/journey";

test("UI-created strategy restores indicators, rules and execution assumptions after reload", async ({ page, audit }) => {
  // #given the real form builder and a fresh guest context
  await openBuilder(page);
  // #when saving through the UI then reopening from persisted storage
  await configureDraft(page, "Playwright regression draft");
  await page.reload();
  // #then all configured fields persist, not just the strategy title
  await assertDraft(page, "Playwright regression draft");
  await audit.shot("strategy-persisted");
});

test("missing name prevents saving and provides a field error", async ({ page }) => {
  // #given an otherwise valid builder
  await openBuilder(page);
  // #when the required name is empty
  await page.getByLabel("Strategy name (required)").fill("");
  // #then no incomplete strategy can be saved
  await expect(page.getByRole("alert").filter({ hasText: /name/i })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
});

test("removing an indicator used by a rule rejects the broken configuration", async ({ page }) => {
  // #given a rule referencing EMA
  await openBuilder(page);
  // #when the referenced indicator is removed
  await page.getByRole("button", { name: "Remove EMA", exact: true }).click();
  // #then the user sees a useful error and execution stays unavailable
  await expect(page.getByRole("alert").filter({ hasText: "removed indicator" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
});

test("invalid capital cannot enable a backtest", async ({ page }) => {
  // #given the risk and cost form
  await openBuilder(page);
  // #when capital falls below the supported minimum
  await page.getByLabel("Initial capital (USD)").fill("0");
  // #then the invalid configuration is explained and refused
  await expect(page.getByRole("alert").filter({ hasText: "initial_capital" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
});
