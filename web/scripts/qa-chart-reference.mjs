import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const OUT = path.join(process.cwd(), "screenshots", "chart-reference");
const fixture = JSON.parse(await readFile(new URL("../fixtures/candles.json", import.meta.url), "utf8"));
const errors = [];
const layoutGaps = [];
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "chrome" });
await mkdir(OUT, { recursive: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: "reduce" });
page.on("pageerror", (error) => errors.push(error.message));
page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
page.on("requestfailed", (request) => { if (request.failure()?.errorText !== "net::ERR_ABORTED") errors.push(request.failure()?.errorText); });
page.on("response", (response) => { if (response.status() >= 400) errors.push(`${response.status()} ${new URL(response.url()).pathname}`); });

// Synthetic, browser-intercepted review data only. No provider or backend writes.
const asset = { id: "synthetic-chart-review", provider_asset_id: "bitcoin", symbol: "TEST", name: "Synthetic chart review",
  kind: "crypto", exchange: null, mic_code: null, country: null, currency: "USD", rank: 1, provider: "coingecko", updated_at: 1788220800, chart_only: true };
let missingVolume = false;
await page.route("**/api/markets/assets?**", (route) => route.fulfill({ json: { assets: [asset], total: 1, has_more: false, notice: "Synthetic browser QA" } }));
await page.route("**/api/markets/candles?**", (route) => {
  const timeframe = new URL(route.request().url()).searchParams.get("timeframe");
  const seconds = timeframe === "1d" ? 86400 : 3600;
  return route.fulfill({ json: { asset_id: asset.id, timeframe, provider: "coingecko", currency: "USD", volume_unit: missingVolume ? "unavailable" : "base",
    retrieved_at: 1788220800, has_more: false, notice: "Synthetic browser QA", delay: "unknown",
    candles: fixture.candles.slice(0, 180).map((bar, index) => ({ ...bar, ts: 1788220800 + index * seconds, v: missingVolume ? null : bar.v })) } });
});

try {
  await page.goto(`${BASE}/lab?run=run-replay-spot`, { timeout: 120000 });
  await page.getByTestId("market-price-chart").waitFor();
  await page.getByLabel("Add market indicator").selectOption("ema");
  await page.getByLabel("Add market indicator").selectOption("rsi");
  await page.getByLabel("Add market indicator").selectOption("macd");
  const market = page.getByTestId("market-price-chart");
  const host = market.getByRole("group", { name: "Candlestick price chart with volume, indicators and trade markers", exact: true });
  await host.focus();
  await page.keyboard.press("ArrowLeft");
  await market.getByTestId("candle-tooltip").waitFor();
  assert.equal(await market.getByTestId("indicator-pane-legend").count(), 2);
  await market.screenshot({ path: path.join(OUT, "market-studies.png") });

  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: width < 500 ? 844 : 1000 });
    await host.scrollIntoViewIfNeeded();
    await host.focus();
    await page.keyboard.press("End");
    await page.waitForTimeout(100);
    const bounds = await host.boundingBox();
    const tip = await market.getByTestId("candle-tooltip").boundingBox();
    assert.ok(bounds !== null && tip !== null);
    assert.ok(tip.x >= bounds.x && tip.x + tip.width <= bounds.x + bounds.width + 1, `tooltip width ${width}`);
    assert.ok(tip.y >= bounds.y && tip.y + tip.height <= bounds.y + bounds.height + 1, `tooltip height ${width}`);
    const overflow = await page.evaluate(() => [...document.querySelectorAll("main *")].filter((element) => {
      const rect = element.getBoundingClientRect(); return rect.right > innerWidth + 1 && rect.width > 0 && getComputedStyle(element).position !== "absolute";
    }).slice(0, 8).map((element) => `${element.tagName} ${element.className}`));
    if (!await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)) layoutGaps.push({ width, outsideChart: overflow });
    const chartBox = await market.boundingBox();
    assert.ok(chartBox !== null && chartBox.x + chartBox.width <= width + 1, `chart overflow ${width}`);
    if (width === 390) await market.screenshot({ path: path.join(OUT, "market-mobile.png") });
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.keyboard.press("Escape");
  await market.getByRole("button", { name: "Remove MACD", exact: false }).click();
  assert.equal(await market.getByTestId("indicator-pane-legend").count(), 1);
  await market.getByRole("button", { name: "Remove RSI", exact: false }).click();
  await page.getByLabel("Add market indicator").selectOption("macd");
  await market.getByTestId("indicator-pane-legend").waitFor();
  await page.waitForTimeout(100);
  const legendBox = await market.getByTestId("indicator-pane-legend").boundingBox();
  const chartBounds = await host.boundingBox();
  assert.ok(legendBox !== null && chartBounds !== null && legendBox.y > chartBounds.y + 150 && legendBox.y < chartBounds.y + chartBounds.height - 50, "replacement pane legend stays within its chart");
  await market.getByRole("button", { name: "Reset view" }).click();

  const labHost = page.getByRole("group", { name: "Candlestick price chart with volume, indicators and trade markers", exact: true }).last();
  await labHost.scrollIntoViewIfNeeded();
  await labHost.focus();
  await page.keyboard.press("ArrowLeft");
  await page.getByTestId("candle-tooltip").last().waitFor();
  await labHost.locator("../..").screenshot({ path: path.join(OUT, "lab-inspection.png") });

  missingVolume = true;
  await page.reload();
  await page.getByTestId("market-price-chart").waitFor();
  assert.ok((await page.getByTestId("market-price-chart").innerText()).includes("Unavailable"));

  await page.goto(`${BASE}/runs/run-replay-spot/replay`, { timeout: 120000 });
  await page.getByTestId("replay-screen").waitFor();
  await page.getByLabel("Historical progress", { exact: true }).focus();
  await page.keyboard.press("End");
  await page.getByTestId("replay-final").waitFor();
  await page.getByTestId("replay-chart").screenshot({ path: path.join(OUT, "replay.png") });
  await page.getByTestId("replay-chart-toolbar").getByRole("button", { name: "Indicators", exact: false }).click();
  const display = page.getByTestId("replay-chart-display");
  await display.waitFor({ state: "visible" });
  await display.locator("select").selectOption("rsi");
  await page.getByRole("button", { name: "Add visual indicator" }).click();
  await page.keyboard.press("Escape");
  await page.getByTestId("replay-pane-legend").first().waitFor();
  await page.getByTestId("replay-chart").screenshot({ path: path.join(OUT, "replay-oscillator.png") });
  await page.getByLabel("Historical progress", { exact: true }).focus();
  await page.keyboard.press("Home");
  assert.equal(await page.getByTestId("replay-chart").getAttribute("data-candle-count"), "1");
  assert.ok((await page.getByTestId("replay-pane-legend").innerText()).includes("Unavailable"));
  await page.getByRole("group", { name: "Replay price, volume, recorded indicators and reached execution markers", exact: true }).focus();
  await page.keyboard.press("ArrowRight");
  assert.equal(await page.getByTestId("replay-chart").getAttribute("data-candle-count"), "2", "Right intentionally advances replay like Next candle, rather than inspecting unseen data at the old cursor");

  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: width < 500 ? 844 : 1000 });
    await page.waitForTimeout(100);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1), `replay overflow ${width}`);
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${BASE}/universe`, { timeout: 120000 });
  const preview = page.getByRole("group", { name: "Candlestick price chart with volume, indicators and trade markers", exact: true }).first();
  await preview.waitFor();
  await preview.focus();
  await page.keyboard.press("ArrowLeft");
  await page.getByTestId("candle-tooltip").waitFor();
  await preview.locator("../..").screenshot({ path: path.join(OUT, "universe-preview.png") });

  assert.deepEqual(errors, [], "No console errors or failed requests introduced in the staged chart flow");
  await writeFile(path.join(OUT, "result.json"), JSON.stringify({ passed: true, fixture: "Synthetic intercepted browser QA", viewports: [1440, 1024, 820, 768, 390, 320], errors, layoutGaps }, null, 2));
  console.log(`Chart reference QA passed. Evidence: ${OUT}`);
} finally {
  await browser.close();
}
