import { readFile } from "node:fs/promises";

import { SyntheticExperimentSchema } from "@/lib/contract/synthetic";

import { test, expect } from "../support/fixtures";

test("synthetic generation, causal playback and separate evidence exports use actual application results", async ({ page, audit }) => {
  // #given the actual stateless synthetic route
  await page.goto("/synthetic");
  await page.getByRole("combobox", { name: "Generation mode", exact: true }).selectOption("focused");
  async function generate(): Promise<ReturnType<typeof SyntheticExperimentSchema.parse>> {
    const answer = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/synthetic");
    await page.getByRole("button", { name: "Run full benchmark", exact: true }).click();
    const response = await answer;
    expect(response.ok()).toBe(true);
    return SyntheticExperimentSchema.parse(await response.json());
  }
  // #when repeating the same seeded experiment
  const first = await generate();
  const repeated = await generate();
  // #then the independent artifacts reproduce exactly
  expect(repeated).toEqual(first);
  expect(first.audit?.violations).toBe(0);
  expect(first.evaluation?.geometry_samples).toBeGreaterThan(0);
  await expect(page.getByText(/Mean boundary error:/)).toContainText("Mean absolute timing error: 0.00 bars");
  await expect(page.getByRole("combobox", { name: "Reached pattern", exact: true }).locator("option")).toHaveCount(1);
  await expect(page.getByTestId("research-overlay")).toHaveCount(0);
  const matched = first.evaluation?.cases.find(item => item.verdict === "true_positive");
  const event = first.predictions?.events.find(item => item.id === matched?.prediction_id);
  expect(event).toBeDefined();
  const slider = page.getByRole("slider");
  await slider.fill(String(event!.candle_index));
  await expect(page.getByTestId("research-overlay-line").first()).toHaveCSS("stroke-dasharray", "none");
  await expect(page.locator('[data-kind="boundary"] [data-testid="research-overlay-point"]')).toHaveCount(0);
  await expect(page.getByLabel("Detected pattern inspector")).toContainText("Resistance trendline · breakout");
  await expect(page.locator('[data-testid="research-overlay"][data-kind="event"]')).not.toHaveCount(0);
  await page.getByText("Overlay visibility and relevance", { exact: true }).click();
  await page.getByLabel("Breakout and breakdown markers", { exact: true }).uncheck();
  await expect(page.locator('[data-testid="research-overlay"][data-kind="event"]')).toHaveCount(0);
  await page.getByLabel("Ground truth (evaluation only)", { exact: true }).check();
  await expect(page.locator('[data-testid="research-overlay"][data-kind="truth"]')).not.toHaveCount(0);
  await slider.fill("0");
  await expect(page.getByTestId("research-overlay")).toHaveCount(0);
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect.poll(() => slider.inputValue()).not.toBe("0");
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await page.getByRole("button", { name: "Next pattern event", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Reached pattern", exact: true }).locator("option")).not.toHaveCount(1);

  for (const [name, expected] of [["Ground truth", first.ground_truth], ["Predictions", first.predictions], ["Formations", first.formations]] as const) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `Export ${name}`, exact: true }).click();
    const file = await pending;
    expect(JSON.parse(await readFile((await file.path())!, "utf8"))).toEqual(expected);
  }
  expect(JSON.stringify(first.predictions)).not.toMatch(/ground_truth|expected_rejection|polarity/);
  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await page.getByRole("combobox", { name: "Derived timeframe", exact: true }).selectOption("1h");
  const derived = await generate();
  expect([derived.ground_truth, derived.evaluation]).toEqual([[], null]);
  await expect(page.getByText("No scored benchmark.", { exact: false })).toBeVisible();
  await audit.noFatalBoundary();
  expect(audit.events.filter((item) => item.kind === "console-error")).toEqual([]);
  await page.getByRole("button", { name: "Reset lab", exact: true }).click();
  await expect(page.getByTestId("research-overlay")).toHaveCount(0);
});

test("each focused synthetic scenario executes without converting background detections into truth", async ({ page, audit }) => {
  // #given
  await page.goto("/synthetic");
  await page.getByRole("combobox", { name: "Generation mode", exact: true }).selectOption("focused");
  // Respect the production six-per-minute experiment budget, including the prior test.
  await page.waitForTimeout(60_000);
  for (const scenario of ["clean", "noisy", "failed", "near_miss", "unconfirmed", "ambiguous", "insufficient"]) {
    await page.waitForTimeout(10_100);
    // #when
    await page.getByRole("combobox", { name: "Focused scenario", exact: true }).selectOption(scenario);
    const answer = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/synthetic");
    await page.getByRole("button", { name: "Run detection", exact: true }).click();
    const response = await answer;
    expect(response.ok()).toBe(true);
    const experiment = SyntheticExperimentSchema.parse(await response.json());
    // #then
    expect(experiment.ground_truth.map((item) => item.scenario)).toEqual([scenario]);
    await expect(page.getByRole("heading", { name: "Benchmark results (full dataset)", exact: true })).toBeVisible();
  }
  await audit.noFatalBoundary();
});
