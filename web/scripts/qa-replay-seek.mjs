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
  // #given a chart mounted with only the first verified chunk of the 15m fixture
  const chart = page.getByTestId("replay-chart");
  const canvas = chart.locator("canvas").first();
  const loading = page.getByText(/Loading ahead|Buffering ·/);
  let mountedBeforeNextChunk = false;
  await page.route("**/replay/v1/frames?*", async (route) => {
    if (!mountedBeforeNextChunk && new URL(route.request().url()).searchParams.get("start") !== "0") {
      await canvas.waitFor();
      mountedBeforeNextChunk = await loading.isVisible();
    }
    await route.continue();
  });
  await page.goto(`${base}/runs/run-replay-spot/replay`, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.getByTestId("replay-screen").waitFor({ timeout: 60_000 });
  await canvas.waitFor();
  await loading.waitFor({ state: "hidden" });
  assert.ok(mountedBeforeNextChunk, "The chart must be mounted while later pages are held");
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await mkdir(output, { recursive: true });
  await page.screenshot({ path: `${output}/seek-start.png` });
  const progress = page.getByLabel("Historical progress", { exact: true });

  // #when playing far enough past bar 188 that the entire viewport is new
  await page.getByLabel("Visible history").selectOption("30");
  await page.getByLabel("Speed", { exact: true }).selectOption("10");
  await progress.fill("180");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('[name="replay-progress"]').value) >= 230);
  await page.getByRole("button", { name: "Pause", exact: true }).click();

  // #then the plot itself contains both candles and volume, even if the clock and EMAs kept moving
  const painted = await canvas.evaluate((plot) => {
    const colours = ["--pos", "--neg"].map((name) => parseInt(getComputedStyle(plot).getPropertyValue(name).trim().slice(1), 16));
    const { width, height } = plot;
    const pixels = plot.getContext("2d").getImageData(0, 0, width, height).data;
    let candles = 0, volume = 0;
    for (let x = Math.floor(width / 2); x < width; x++) {
      let solid = 0, translucent = 0;
      for (let y = 0; y < height; y++) {
        const i = 4 * (y * width + x);
        if (pixels[i + 3] === 255 && colours.includes((pixels[i] << 16) + (pixels[i + 1] << 8) + pixels[i + 2])) solid++;
        if (y > 0.8 * height && pixels[i + 3] > 0 && pixels[i + 3] < 255) translucent++;
      }
      if (solid > 3) candles++;
      if (translucent > 3) volume++;
    }
    return { candles: candles > 30, volume: volume > 30 };
  });
  assert.deepEqual(painted, { candles: true, volume: true }, "Both plots must extend beyond the first chunk");

  // #given an active replay, a drag pauses playback and previews only the thumb
  await progress.press("Home");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('[name="replay-progress"]').value) > 0);
  const box = await progress.boundingBox();
  const y = box.y + box.height / 2;
  await page.mouse.move(box.x + 8, y);
  await page.mouse.down();
  const held = await chart.getAttribute("data-cursor");
  assert.equal(await page.getByTestId("replay-screen").getAttribute("data-status"), "paused");
  await page.mouse.move(box.x + box.width / 2, y, { steps: 4 });
  await progress.dispatchEvent("lostpointercapture", { pointerId: 999, pointerType: "touch", isPrimary: false });
  await page.mouse.move(box.x + box.width * 0.8, y, { steps: 8 });
  const preview = await progress.inputValue();
  const during = await chart.getAttribute("data-cursor");
  // #when released, only the final target is committed
  await page.mouse.up();
  assert.ok(Number(preview) > 290, "The thumb follows the pointer");
  assert.equal(during, held, "Only the active pointer can finish the drag");
  assert.equal(await chart.getAttribute("data-cursor"), preview, "Release must reach the last input");
  await progress.press("ArrowLeft");
  assert.equal(Number(await chart.getAttribute("data-cursor")), Number(preview) - 1);
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction((target) => Number(document.querySelector('[name="replay-progress"]').value) > target, Number(preview));
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await page.getByLabel("Visible history").selectOption("auto");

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
