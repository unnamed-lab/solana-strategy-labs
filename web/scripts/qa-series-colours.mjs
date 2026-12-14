import assert from "node:assert/strict";
import { mkdir, writeFile, unlink } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const route = path.join(web, "app/chart-colour-verification/page.tsx");
const output = path.join(web, "../.playwright-mcp/series-colours");
const base = process.env.BASE_URL ?? "http://localhost:3164";
assert(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use a local dev server, never a deployed app");
await mkdir(path.dirname(route), { recursive: true });
await mkdir(output, { recursive: true });
// Exclusive creation refuses to overwrite anybody else's route. Always remove our temporary page.
await writeFile(route, 'import { ChartColourFixture } from "@/tests/fixtures/chart-colours";\nexport default function Page() { return <ChartColourFixture />; }\n', { flag: "wx" });
let browser;
try {
  browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "msedge" });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  page.on("requestfailed", (request) => { if (request.failure()?.errorText !== "net::ERR_ABORTED") errors.push(request.url()); });
  try {
    await page.goto(`${base}/chart-colour-verification`, { waitUntil: "domcontentloaded", timeout: 120000 });
  } catch (error) {
    if (!(error instanceof Error) || !error.message.includes("ERR_ABORTED")) throw error;
    // Next can invalidate the first navigation while registering the temporary route.
    await page.goto(`${base}/chart-colour-verification`, { waitUntil: "domcontentloaded", timeout: 120000 });
  }
  await page.locator("canvas").first().waitFor();
  const swatches = () => page.locator("[data-series-id]").evaluateAll((elements) => Object.fromEntries(elements.map((element) => [element.dataset.seriesId, {
    colour: getComputedStyle(element).borderTopColor, pattern: element.dataset.linePattern,
  }])));
  const before = await swatches();
  assert.equal(new Set(Object.values(before).map((value) => value.colour)).size, 8);
  await page.getByRole("button", { name: "Reverse indicators", exact: true }).click();
  await page.getByRole("button", { name: "Toggle EMA 20", exact: true }).click();
  for (const [id, value] of Object.entries(await swatches())) assert.deepEqual(value, before[id]);
  await page.getByRole("button", { name: "Toggle EMA 20", exact: true }).click();
  await page.getByRole("button", { name: "Toggle band fill", exact: true }).click();
  await page.getByRole("button", { name: "Rewind replay", exact: true }).click();
  await page.screenshot({ path: path.join(output, "desktop.png"), fullPage: true });
  await page.getByRole("button", { name: "Toggle light surface", exact: true }).click();
  await page.waitForFunction(() => [...document.querySelectorAll("[data-series-id]")].some((element) => getComputedStyle(element).borderTopColor === "rgb(146, 64, 14)"));
  for (const width of [1440, 1024, 820, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: path.join(output, "mobile-light.png"), fullPage: true });
  await page.getByRole("button", { name: "Toggle empty chart", exact: true }).click();
  await page.getByRole("button", { name: "Toggle empty chart", exact: true }).click();
  for (const mode of ["Line", "Area", "Candlestick"]) await page.getByRole("button", { name: mode, exact: true }).click();
  assert.deepEqual(errors, []);
  process.stdout.write(`Chart colour browser regression passed. Evidence: ${output}\n`);
} finally {
  try { await browser?.close(); }
  finally { await unlink(route); }
}
