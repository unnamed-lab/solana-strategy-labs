import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { chromium } from "playwright";

const base = process.env.BASE_URL ?? "http://localhost:3000";
const output = "screenshots/qa-replay";
const errors = [];
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "chrome" });
try {
  const page = await browser.newPage({ viewport: { width: 1672, height: 941 } });
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  await page.goto(`${base}/runs/run-replay-spot/replay`, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.getByTestId("replay-screen").waitFor({ timeout: 60_000 });
  await page.locator("canvas").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await mkdir(output, { recursive: true });
  await page.screenshot({ path: `${output}/seek-start.png` });
  const progress = page.getByLabel("Historical progress", { exact: true });

  // #given a fully reached trace, with a real chart inspection active
  await progress.focus();
  await page.keyboard.press("End");
  await page.getByTestId("replay-final").waitFor();
  const plot = page.locator('[aria-label="Replay price, volume, recorded indicators and reached execution markers"]');
  await plot.hover({ position: { x: 360, y: 150 } });
  await plot.click({ position: { x: 360, y: 150 } });

  // #when the user repeatedly seeks backwards and forwards across inspected bars
  await progress.focus();
  for (let repeat = 0; repeat < 8; repeat += 1) {
    for (const key of ["Home", "End", "ArrowLeft", "Home", "ArrowRight", "End"]) {
      await page.keyboard.press(key);
    }
  }
  await page.keyboard.press("Home");
  await page.waitForTimeout(200);

  // #then the cursor remains usable, future metrics are hidden and no feedback error occurred
  assert.equal(await page.getByTestId("replay-screen").getAttribute("data-cursor"), "0");
  assert.equal(await page.getByTestId("replay-final").count(), 0);
  await page.getByRole("button", { name: "Next candle", exact: true }).click();
  assert.equal(await page.getByTestId("replay-screen").getAttribute("data-cursor"), "1");
  await page.screenshot({ path: `${output}/seek-result.png` });
  await writeFile(`${output}/seek-results.json`, JSON.stringify({ status: errors.length === 0 ? "passed" : "failed", errors }, null, 2));
  assert.deepEqual(errors, []);
  console.log("Rapid-seek browser regression passed (48 seeks plus chart inspection).");
} finally {
  await browser.close();
}
