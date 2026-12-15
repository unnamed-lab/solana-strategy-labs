import { expect, test } from "../support/fixtures";

test("recorded stop and trailing-stop replays keep their PnL truthful", async ({ page, audit }) => {
  // #given the built-in recorded synthetic replay demonstration
  await page.goto("/historical-replay");
  await expect(page.getByRole("heading", { name: "See what happened inside the backtest." })).toBeVisible();

  // #when the initial stop-loss fixture is selected
  await page.getByRole("button", { name: "Stop-loss hit · loss", exact: true }).click();

  // #then its loss agrees with the engine-recorded stop fill and execution costs
  await expect(page.getByText("−$218.48", { exact: true })).toBeVisible();
  await expect(page.getByText("The initial stop was below entry. This recorded trade closes at a loss after modelled costs.", { exact: true })).toBeVisible();
  await audit.shot("marketing-stop-loss-recorded-loss");

  // #when a separate trailing-stop example is selected
  await page.getByRole("button", { name: "Trailing stop · profit protected", exact: true }).click();

  // #then the recorded stop is above entry and the positive outcome is explicitly synthetic margin
  await expect(page.getByText("+$3,045.08", { exact: true })).toBeVisible();
  await expect(page.getByText("The trailing stop rose above entry before price turned. This synthetic margin trace closes with a recorded gain after modelled costs.", { exact: true })).toBeVisible();
  await expect(page.getByText("Synthetic margin · 3× cap", { exact: true })).toBeVisible();
  await audit.noFatalBoundary();
  await audit.shot("marketing-trailing-stop-recorded-gain");
});
