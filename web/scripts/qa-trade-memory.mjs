import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";

// #given a fixture-mode Next server and the recorded spot replay
const browser = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? "chromium" });
const output = "../.cache/argus";
await mkdir(output, { recursive: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
const errors = [];
page.on("pageerror", error => errors.push(error.message));
page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
page.on("response", response => { if (response.status() >= 400) errors.push([response.status(), new URL(response.url()).pathname]); });
try {
  await page.goto(`${process.env.BASE_URL ?? "http://localhost:3175"}/runs/run-replay-spot/replay`, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.addStyleTag({ content: "nextjs-portal{display:none}" });
  const chart = page.getByTestId("replay-chart");
  await chart.locator("canvas").first().waitFor();
  await page.getByText(/Loading ahead|Buffering ·/).waitFor({ state: "hidden" });
  await page.getByLabel("Visible history").selectOption("120");
  const history = page.getByLabel("Historical progress", { exact: true });
  const kinds = () => page.getByTestId("trade-path").evaluateAll(nodes => nodes.map(n => n.dataset.kind));
  const settle = () => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  // #when the same recording crosses two fills, rewinds and reaches them again
  for (const frame of [64, 142, 63, 142]) {
    await history.fill(String(frame));
    await page.mouse.move(0, 0);
    await chart.evaluate(element => element.scrollIntoView());
    await page.waitForFunction(f => Number(document.querySelector('[data-testid=replay-screen]').dataset.cursor) === f, frame);
    await page.waitForFunction(n => document.querySelectorAll('[data-testid=replay-fill-callout]').length === n, frame === 142 ? 3 : frame === 64 ? 2 : 1);
    await settle();
    await page.screenshot({ path: `${output}/replay-${frame}-after.png` });
    // #then only reached closed geometry is present, including every original protection layer
    assert.deepEqual(await kinds(), frame < 64 ? [] : ["entry", "stop", "target", "trailing", "fill"]);
    assert.equal(await page.getByTestId("replay-fill-callout").count(), frame === 142 ? 3 : frame === 64 ? 2 : 1);
  }
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.waitForFunction(() => Number(document.querySelector('[name=replay-progress]').value) > 143);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  assert.ok((await kinds()).includes("target"));
  await page.getByRole("button", { name: "Events", exact: true }).click();
  await page.getByLabel("Completed trades", { exact: true }).uncheck();
  await settle();
  assert.deepEqual(await kinds(), []);
  await page.getByLabel("Completed trades", { exact: true }).check();
  await page.keyboard.press("Escape");
  await settle();
  assert.ok((await kinds()).includes("stop"));
  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await settle();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `overflow at ${width}`);
    if (width === 390) await page.screenshot({ path: `${output}/replay-after-phone.png` });
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
