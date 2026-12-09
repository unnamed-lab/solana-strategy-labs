import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const OUTPUT = path.join(process.cwd(), "screenshots", "qa-replay");
const RUN = "run-replay-spot";
const errors = [];
const measurements = [];
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "chrome" });
await mkdir(OUTPUT, { recursive: true });

function watch(page) {
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  page.on("requestfailed", (request) => {
    if (request.failure()?.errorText !== "net::ERR_ABORTED") errors.push(`${request.method()} ${new URL(request.url()).pathname}: ${request.failure()?.errorText}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400) errors.push(`${response.status()} ${new URL(response.url()).pathname}`);
  });
}

async function open(page, runId = RUN) {
  await page.goto(`${BASE}/runs/${runId}/replay`, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.getByTestId("replay-screen").waitFor({ timeout: 60_000 });
  await page.locator("canvas").first().waitFor({ timeout: 30_000 });
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
}

const cursor = (page) => page.getByTestId("replay-screen").getAttribute("data-cursor").then(Number);
const slider = (page) => page.getByLabel("Historical progress", { exact: true });

async function moreControls(page) {
  if (!await page.getByLabel("Mode", { exact: true }).isVisible()) {
    await page.getByRole("button", { name: "More controls", exact: true }).click();
  }
}

try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: "no-preference" });
  const page = await context.newPage();
  watch(page);
  await open(page);
  assert.equal(await cursor(page), 0, "replay starts at the first candle");
  assert.equal(await page.getByTestId("replay-final").count(), 0, "final metrics are hidden initially");
  assert.equal(await page.getByRole("button", { name: "Previous candle", exact: true }).isDisabled(), true);
  await page.screenshot({ path: path.join(OUTPUT, "replay-start-1440.png"), fullPage: false, caret: "initial" });

  await page.getByRole("button", { name: "Next candle", exact: true }).click();
  assert.equal(await cursor(page), 1);
  await page.getByRole("button", { name: "Previous candle", exact: true }).click();
  assert.equal(await cursor(page), 0);
  const chart = page.locator('[aria-label="Replay price, volume, recorded indicators and reached execution markers"]');
  await chart.focus();
  await page.keyboard.press("Space");
  await page.waitForFunction(() => document.querySelector('[data-testid="replay-screen"]')?.getAttribute("data-status") === "playing");
  await page.keyboard.press("Space");
  await page.waitForFunction(() => document.querySelector('[data-testid="replay-screen"]')?.getAttribute("data-status") === "paused");
  const beforeKeyboardStep = await cursor(page);
  await page.keyboard.press("ArrowRight");
  assert.equal(await cursor(page), beforeKeyboardStep + 1, "chart arrow keys step the replay");
  await page.getByLabel("Speed", { exact: true }).selectOption("10");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('[data-testid="replay-screen"]')?.getAttribute("data-cursor")) >= 5);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  const pausedAt = await cursor(page);
  await page.waitForTimeout(350);
  assert.equal(await cursor(page), pausedAt, "pause freezes the cursor");

  await moreControls(page);
  await page.getByRole("button", { name: "Next trade", exact: true }).click();
  assert.ok(await cursor(page) >= pausedAt);
  await page.screenshot({ path: path.join(OUTPUT, "replay-trade-1440.png"), fullPage: false, caret: "initial" });
  const metricAtTrade = await page.getByTestId("replay-metrics").innerText();
  const tradeCursor = await cursor(page);
  await slider(page).focus();
  const seekStart = performance.now();
  await page.keyboard.press("End");
  await page.getByTestId("replay-final").waitFor();
  measurements.push({ kind: "seek-end-browser-ms", value: performance.now() - seekStart });
  const finalCursor = await cursor(page);
  const descriptor = await page.request.get(`${BASE}/api/runs/${RUN}/replay/v1`).then((response) => response.json());
  assert.equal(finalCursor + 1, descriptor.frame_count);
  const expectedEquity = descriptor.final_metrics.final_equity_usd;
  assert.equal(typeof expectedEquity, "number");
  const formattedEquity = `$${Math.abs(expectedEquity).toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  assert.ok((await page.getByTestId("replay-metrics").innerText()).includes(formattedEquity));
  await page.screenshot({ path: path.join(OUTPUT, "replay-complete-1440.png"), fullPage: false, caret: "initial" });

  await slider(page).focus();
  await page.keyboard.press("Home");
  assert.equal(await cursor(page), 0);
  assert.equal(await page.getByTestId("replay-final").count(), 0);
  await moreControls(page);
  await page.getByRole("button", { name: "Next trade", exact: true }).click();
  if (await cursor(page) === tradeCursor) assert.equal(await page.getByTestId("replay-metrics").innerText(), metricAtTrade);

  await page.getByRole("button", { name: "Expand chart", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Historical replay chart" });
  await dialog.waitFor();
  assert.equal(await page.getByTestId("replay-chart").count(), 1, "expansion moves the existing chart, not a duplicate");
  assert.ok(await dialog.getByRole("button", { name: /Play|Pause/, exact: true }).count() > 0);
  await page.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  assert.equal(await page.getByTestId("replay-chart").count(), 1);
  await page.waitForFunction(() => document.activeElement?.getAttribute("aria-label") === "Expand chart");

  await page.getByRole("button", { name: "Restart", exact: true }).click();
  await page.getByRole("button", { name: "Step-by-step", exact: true }).click();
  assert.equal(await page.getByLabel("Speed", { exact: true }).isDisabled(), true, "step mode disables continuous speed");
  await moreControls(page);
  assert.equal(await page.getByLabel("Mode", { exact: true }).inputValue(), "candle", "segmented mode changes the real replay mode");
  await page.getByLabel("Mode", { exact: true }).selectOption("trade");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Next candle", exact: true }).click();
  assert.ok(await cursor(page) > 0);
  await page.getByRole("button", { name: "Continuous", exact: true }).click();
  assert.equal(await page.getByLabel("Speed", { exact: true }).isDisabled(), false);

  await page.getByRole("button", { name: "Hide context", exact: true }).click();
  assert.equal(await page.getByRole("complementary", { name: "Replay context" }).count(), 0);
  await page.getByRole("button", { name: "Show context", exact: true }).click();
  assert.equal(await page.getByRole("complementary", { name: "Replay context" }).count(), 1);

  for (const width of [1672, 1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: width < 500 ? 844 : 1000 });
    await page.waitForTimeout(150);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) <= 1, `no page overflow at ${width}`);
    assert.ok(await page.getByRole("button", { name: "Next candle", exact: true }).isVisible(), `essential control at ${width}`);
    const badTargets = await page.locator('section[aria-label="Replay transport"] button:visible, section[aria-label="Replay transport"] select:visible').evaluateAll((elements) => elements.filter((element) => { const box = element.getBoundingClientRect(); return box.width < 43 || box.height < 43; }).length);
    assert.equal(badTargets, 0, `44px transport at ${width}`);
    if (width === 1672) {
      const transport = await page.getByRole("region", { name: "Replay transport", exact: true }).boundingBox();
      assert.ok(transport !== null && transport.height <= 68, "wide transport stays one compact row");
    }
    await page.screenshot({ path: path.join(OUTPUT, `replay-${width}.png`), fullPage: false, caret: "initial" });
  }

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.getByRole("button", { name: "Restart", exact: true }).click();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.waitForTimeout(100);
  assert.equal(await page.getByTestId("replay-screen").getAttribute("data-status"), "paused");
  await page.getByRole("button", { name: "Next candle", exact: true }).click();
  assert.equal(await cursor(page), 1, "manual stepping survives reduced motion");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('[data-testid="replay-screen"]')?.getAttribute("data-cursor")) > 1);
  await page.getByRole("button", { name: "Pause", exact: true }).click();

  await slider(page).focus();
  await page.keyboard.press("End");
  await page.getByText("Reached trades and account history", { exact: true }).click();
  const trades = page.getByTestId("replay-trades");
  await trades.getByRole("button").first().click();
  await page.getByText("Trade lifecycle and execution evidence", { exact: true }).click();
  assert.ok(await page.getByRole("heading", { name: "Selected trade lifecycle" }).isVisible());
  assert.equal(await page.getByTestId("replay-evidence").isVisible(), false, "raw JSON is collapsed by default");
  await page.getByLabel("Event type", { exact: true }).selectOption("fill");
  assert.ok(await page.getByTestId("replay-events").getByRole("button").count() > 0);
  const timeline = page.getByRole("region", { name: "Event timeline", exact: true });
  const timelineBounds = await timeline.boundingBox();
  assert.ok(timelineBounds !== null && timelineBounds.height <= 234, "timeline stays a bounded compact panel");
  assert.ok(await page.getByTestId("replay-events").getByRole("columnheader", { name: "Time (UTC)", exact: true }).isVisible());
  await page.getByLabel("More filters", { exact: true }).click();
  await page.getByLabel("Search recorded events", { exact: true }).fill("no-such-recorded-event");
  await page.getByText("No matching event has occurred by this candle.", { exact: false }).waitFor();
  await page.getByLabel("Search recorded events", { exact: true }).fill("");

  await page.goto(`${BASE}/runs/run-short/replay`, { waitUntil: "domcontentloaded" });
  await page.getByRole("heading", { name: "Replay not recorded for this run" }).waitFor();
  assert.equal(await page.getByTestId("replay-screen").count(), 0);

  for (const id of ["run-replay-margin", "run-replay-short", "run-replay-liquidation"]) {
    await open(page, id);
    await slider(page).focus();
    await page.keyboard.press("End");
    await page.getByTestId("replay-final").waitFor();
    assert.equal(await page.getByTestId("replay-screen").getAttribute("data-status"), "complete");
  }
  await page.getByRole("link", { name: "Back to runs", exact: true }).click();
  await page.getByRole("heading", { name: "Runs", level: 1 }).waitFor();
  await page.waitForTimeout(200);
  assert.equal(await page.getByTestId("replay-screen").count(), 0);

  assert.deepEqual(errors, [], "no console/network failures introduced by replay");
  await writeFile(path.join(OUTPUT, "results.json"), JSON.stringify({ status: "passed", widths: [1672, 1440, 1024, 820, 768, 390, 320], measurements, errors }, null, 2));
  console.log(`Replay browser checks passed. Evidence: ${OUTPUT}`);
} finally {
  await browser.close();
}
