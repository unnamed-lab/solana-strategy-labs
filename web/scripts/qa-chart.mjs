/**
 * Drive the Lab chart like a reader and capture what happens.
 *
 *   pnpm --dir web qa:chart
 *   BASE_URL=http://localhost:3100 pnpm --dir web qa:chart
 *
 * It fails on a console error, a failed request or a missing control, so a
 * broken chart cannot pass quietly. Files land in web/screenshots/qa-chart/.
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const OUT_DIR = path.join(process.cwd(), "screenshots", "qa-chart");

const problems = [];
function fail(detail) {
  problems.push(detail);
}

async function launch() {
  const channel = process.env.PW_CHANNEL;
  if (channel !== undefined && channel !== "") return chromium.launch({ channel });
  try {
    return await chromium.launch();
  } catch {
    return chromium.launch({ channel: "chrome" });
  }
}

function watch(tab, label) {
  tab.on("console", (message) => {
    if (message.type() === "error") fail(`console error (${label}): ${message.text()}`);
  });
  tab.on("pageerror", (error) => fail(`page error (${label}): ${error.message}`));
  tab.on("requestfailed", (request) => {
    const failure = request.failure();
    if (failure?.errorText === "net::ERR_ABORTED") return;
    fail(`request failed (${label}): ${request.url()} (${failure?.errorText ?? "unknown"})`);
  });
}

const chartHost = '[aria-label^="Candlestick price chart"]';

async function waitForChart(tab, label) {
  try {
    await tab.waitForSelector(`${chartHost} canvas`, { timeout: 30_000 });
  } catch {
    fail(`chart did not render (${label})`);
  }
  await tab.waitForTimeout(700);
}

async function shot(tab, name) {
  await tab.screenshot({ path: path.join(OUT_DIR, `${name}.png`) });
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true });
  const browser = await launch();
  const context = await browser.newContext({
    viewport: { width: 1672, height: 941 },
    deviceScaleFactor: 1,
    colorScheme: "dark",
    reducedMotion: "reduce",
  });
  const tab = await context.newPage();
  watch(tab, "desktop");

  const olderPages = [];
  tab.on("request", (request) => {
    if (request.url().includes("/api/candles") && request.url().includes("before=")) {
      olderPages.push(request.url());
    }
  });

  await tab.goto(`${BASE_URL}/lab`, { waitUntil: "networkidle" });
  await waitForChart(tab, "initial load");
  await shot(tab, "01-initial-15m");

  // #given the chart host's box
  const box = await tab.locator(chartHost).boundingBox();
  if (box === null) {
    fail("chart host has no box");
    await browser.close();
    return;
  }
  const centreX = box.x + box.width / 2;
  const centreY = box.y + box.height / 2;

  // #when the wheel zooms in
  await tab.mouse.move(centreX, centreY);
  await tab.mouse.wheel(0, -600);
  await tab.waitForTimeout(500);
  await shot(tab, "02-zoom-in");

  // #when the wheel zooms out past the initial window
  await tab.mouse.wheel(0, 1_400);
  await tab.waitForTimeout(700);
  await shot(tab, "03-zoom-out");

  // #when the chart is dragged and released
  await tab.mouse.move(centreX, centreY);
  await tab.mouse.down();
  await tab.mouse.move(centreX + 320, centreY, { steps: 12 });
  await tab.mouse.up();
  await tab.waitForTimeout(500);
  await shot(tab, "04-pan");

  // #when the reader zooms out far enough to reach the oldest loaded bar
  for (let step = 0; step < 22; step += 1) {
    await tab.mouse.wheel(0, 500);
    await tab.waitForTimeout(60);
  }
  await tab.waitForTimeout(1200);

  // #then paging older history asked the cache for a real earlier window
  if (olderPages.length === 0) {
    fail("reaching the oldest loaded bar never requested an older candle page");
  } else {
    await shot(tab, "04b-older-history");
  }

  // #when the viewport is reset with a double click
  await tab.mouse.dblclick(centreX, centreY);
  await tab.waitForTimeout(400);
  await shot(tab, "05-reset");

  // #when a coarser timeframe is chosen
  await tab.locator('button[aria-label="Chart timeframe"]').click();
  await tab.getByRole("button", { name: "1h", exact: true }).click();
  await tab.waitForTimeout(900);
  await shot(tab, "06-timeframe-1h");

  // #given the indicator panel
  await tab.getByRole("button", { name: "Indicators" }).click();
  await tab.waitForTimeout(300);
  const panel = tab.getByRole("group", { name: "Chart indicators" });
  await shot(tab, "07-indicators-open");

  // #then the timeframe menu closed when the indicator panel opened
  if ((await tab.getByRole("group", { name: "Chart timeframe options" }).count()) > 0) {
    fail("the timeframe menu stayed open behind the indicator panel");
  }

  // #then the ticket's indicators are offered with their parameters
  for (const label of ["EMA 20", "EMA 50", "RSI 14", "ATR 14"]) {
    if ((await tab.getByText(label, { exact: false }).count()) === 0) {
      fail(`indicator ${label} is not listed in the panel or legend`);
    }
  }

  // #when a study is added
  const studySelect = panel.locator("select").last();
  await studySelect.selectOption("rsi");
  await tab.waitForTimeout(800);
  const studiesChip = await tab.getByText("study", { exact: true }).count();
  if (studiesChip === 0) fail("a study was added but not labelled as a study");
  await shot(tab, "08-study-added");

  // #when the equity view is opened
  await tab.getByRole("button", { name: "Equity curve" }).click();
  await tab.waitForTimeout(900);
  await shot(tab, "09-equity");
  for (const label of ["All", "Train", "Validation", "Out of sample"]) {
    if ((await tab.getByRole("button", { name: label, exact: true }).count()) === 0) {
      fail(`equity range ${label} is missing`);
    }
  }

  // #when a split range is chosen
  const validation = tab.getByRole("button", { name: "Validation", exact: true });
  if ((await validation.count()) > 0) {
    await validation.click();
    await tab.waitForTimeout(500);
    await shot(tab, "10-equity-validation");
  }

  // #given a narrower viewport
  await tab.setViewportSize({ width: 390, height: 844 });
  await tab.goto(`${BASE_URL}/lab`, { waitUntil: "networkidle" });
  await waitForChart(tab, "mobile");
  await shot(tab, "11-mobile-lab");

  // #when the universe list is opened, every token mark is drawn locally
  await tab.setViewportSize({ width: 1440, height: 900 });
  await tab.goto(`${BASE_URL}/universe`, { waitUntil: "networkidle" });
  await tab.waitForTimeout(600);
  const brokenImages = await tab.evaluate(() =>
    [...document.querySelectorAll("img")].filter((image) => image.complete && image.naturalWidth === 0).length,
  );
  if (brokenImages > 0) fail(`${brokenImages} broken image element(s) on /universe`);
  await shot(tab, "12-universe-icons");

  await browser.close();

  if (problems.length > 0) {
    console.error(`\n${problems.length} problem(s):`);
    for (const problem of problems) console.error(`- ${problem}`);
    process.exit(1);
  }
  console.log("chart QA passed. Screenshots in web/screenshots/qa-chart/");
}

await main();
