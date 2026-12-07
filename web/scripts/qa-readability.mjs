/**
 * Read the chart like a beginner: full words, a tooltip that stays inside the
 * chart, and a candle you can inspect from the keyboard.
 *
 *   pnpm --dir web qa:readability
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const OUT_DIR = path.join(process.cwd(), "screenshots", "qa-readability");
const CHART = '[aria-label^="Candlestick price chart"]';

const problems = [];
const fail = (detail) => problems.push(detail);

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

async function expectText(tab, selector, words, label) {
  const text = await tab.locator(selector).innerText().catch(() => "");
  for (const word of words) {
    if (!text.includes(word)) fail(`${label} is missing "${word}" (saw: ${text.slice(0, 120)})`);
  }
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
  watch(tab, "readability");

  await tab.goto(`${BASE_URL}/lab`, { waitUntil: "domcontentloaded" });
  await tab.waitForSelector(`${CHART} canvas`, { timeout: 30_000 });
  await tab.waitForTimeout(800);

  // The legend names every field in full.
  await expectText(
    tab,
    '[data-testid="ohlcv-legend"]',
    ["Open", "High", "Low", "Close", "Volume", "UTC"],
    "the compact candle legend",
  );

  const box = await tab.locator(CHART).boundingBox();
  if (box === null) {
    fail("the chart host has no box");
    await browser.close();
    return;
  }

  // Hover a candle: the tooltip carries the same fields plus the change.
  await tab.mouse.move(box.x + box.width * 0.62, box.y + box.height * 0.45);
  await tab.waitForTimeout(350);
  await expectText(
    tab,
    '[data-testid="candle-tooltip"]',
    ["Open", "High", "Low", "Close", "Change", "Volume"],
    "the candle tooltip",
  );

  const tooltip = await tab.locator('[data-testid="candle-tooltip"]').boundingBox();
  if (tooltip === null) {
    fail("the candle tooltip did not render");
  } else {
    if (tooltip.x < box.x - 1) fail("the tooltip escaped the chart on the left");
    if (tooltip.x + tooltip.width > box.x + box.width + 1) {
      fail("the tooltip escaped the chart on the right");
    }
    if (tooltip.y < box.y - 1) fail("the tooltip escaped the chart at the top");
    if (tooltip.y + tooltip.height > box.y + box.height + 1) {
      fail("the tooltip escaped the chart at the bottom");
    }
  }

  await tab.screenshot({
    path: path.join(OUT_DIR, "01-tooltip.png"),
    clip: {
      x: Math.max(0, box.x - 24),
      y: Math.max(0, box.y - 70),
      width: Math.min(1672, box.width + 48),
      height: Math.min(941, box.height + 120),
    },
  });

  // The expanded legend adds the change and persists across a reload.
  await tab.getByRole("button", { name: "Show expanded candle details" }).click();
  await tab.waitForTimeout(250);
  await expectText(
    tab,
    '[data-testid="ohlcv-legend"]',
    ["Open", "High", "Low", "Close", "Volume"],
    "the expanded candle legend",
  );
  const expandedText = await tab.locator('[data-testid="ohlcv-legend"]').innerText();
  if (!/[+−]?\d/.test(expandedText)) fail("the expanded legend has no change figure");
  await tab.screenshot({
    path: path.join(OUT_DIR, "02-expanded.png"),
    clip: {
      x: Math.max(0, box.x - 24),
      y: Math.max(0, box.y - 70),
      width: Math.min(1672, box.width + 48),
      height: Math.min(941, box.height + 120),
    },
  });

  await tab.reload({ waitUntil: "domcontentloaded" });
  await tab.waitForSelector(`${CHART} canvas`, { timeout: 30_000 });
  await tab.waitForTimeout(700);
  const persisted = await tab.getByRole("button", { name: "Show compact candle details" }).count();
  if (persisted === 0) fail("the expanded candle preference was not remembered");
  await tab.getByRole("button", { name: "Show compact candle details" }).click();

  // Keyboard inspection moves the readout, not just the mouse.
  await tab.locator(CHART).focus();
  await tab.keyboard.press("ArrowLeft");
  await tab.waitForTimeout(250);
  const live = await tab.locator('p[aria-live="polite"]').last().innerText();
  if (!live.includes("Candle")) fail(`the live region did not announce a candle (saw: ${live})`);
  const focusedLegend = await tab.locator('[data-testid="ohlcv-legend"]').innerText();
  if (!focusedLegend.includes("Open")) fail("the legend did not follow the keyboard cursor");

  // Executed trades can be annotated with the levels the engine recorded.
  const levelsButton = tab.locator('button[aria-label="Trade levels"]');
  if ((await levelsButton.count()) === 0) {
    fail("the fixture run has trades but no trade level control");
  } else {
    await levelsButton.click();
    await tab.waitForTimeout(250);
    const panel = tab.getByRole("group", { name: "Trade level options" });
    const panelText = await panel.innerText();
    if (!/entry, stop and target/i.test(panelText)) {
      fail("the level panel does not say which levels it draws");
    }
    if (!/target appears only/i.test(panelText)) {
      fail("the level panel does not explain when a target exists");
    }
    const trades = await panel.getByRole("radio").count();
    if (trades < 1) fail("the level panel lists no trade to annotate");
    const checkbox = panel.getByRole("checkbox");
    await checkbox.uncheck();
    if (await checkbox.isChecked()) fail("the level toggle did not turn off");
    await checkbox.check();
    await tab.screenshot({
      path: path.join(OUT_DIR, "03-levels.png"),
      clip: {
        x: Math.max(0, box.x - 24),
        y: Math.max(0, box.y - 70),
        width: Math.min(1672, box.width + 48),
        height: Math.min(941, box.height + 120),
      },
    });
    await levelsButton.click();
  }

  await browser.close();

  if (problems.length > 0) {
    console.error(`\n${problems.length} problem(s):`);
    for (const problem of problems) console.error(`- ${problem}`);
    process.exit(1);
  }
  console.log("readability QA passed. Screenshots in web/screenshots/qa-readability/");
}

await main();
