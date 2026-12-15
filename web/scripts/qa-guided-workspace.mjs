import { chromium } from "playwright";
import { existsSync } from "node:fs";
import { mkdir, writeFile } from "node:fs/promises";

const url = new URL(process.env.E2E_BASE_URL ?? "http://localhost:3142");
if (!["localhost", "127.0.0.1"].includes(url.hostname)) throw new Error("Use a local sandbox.");
const output = "../.cache/ux-redesign/after";
const axe = "../.cache/package/axe.min.js";
const sizes = [[1440, 900], [1024, 768], [820, 1180], [768, 1024], [390, 844], [320, 800]];
const results = [];
const errors = [];
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? "msedge" });
try {
  const page = await browser.newPage({ locale: "en-GB", timezoneId: "UTC", reducedMotion: "reduce" });
  page.on("pageerror", error => errors.push(error.name));
  page.on("console", entry => { if (entry.type() === "error") errors.push("Console error on " + new URL(page.url()).pathname); });
  page.on("response", response => { if (response.status() >= 400) errors.push([new URL(response.url()).pathname, response.status()]); });
  for (const route of process.argv.length > 2 ? process.argv.slice(2) : ["lab", "strategies/new", "strategies", "runs", "reports", "universe", "settings"]) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(new URL(`/${route}`, url).href, { waitUntil: "networkidle", timeout: 120000 });
    await page.locator("main h1").first().waitFor({ timeout: 60000 });
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    if (existsSync(axe)) await page.addScriptTag({ path: axe });
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height });
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const data = await page.evaluate(async scan => {
        const report = scan && window.axe ? await window.axe.run(".workspace", {
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
        }) : null;
        return {
          title: document.querySelector("main h1").textContent,
          overflow: document.documentElement.scrollWidth - innerWidth,
          violations: report?.violations.map(item => [item.id, item.nodes.map(node => node.target)]),
          incomplete: report?.incomplete.map(item => item.id),
        };
      }, width === 1440 || width === 390);
      results.push({ route, width, ...data });
      if ([1440, 390, 320].includes(width)) await page.screenshot({ path: `${output}/${route.replaceAll("/", "-")}-${width}.png` });
    }
  }
} finally {
  await browser.close();
  await writeFile(`${output}/checks.json`, JSON.stringify({ results, errors }, null, 2));
}
const failures = results.filter(row => row.overflow > 0 || row.violations?.length);
process.stdout.write(JSON.stringify({ checks: results.length, errors, failures }));
if (failures.length || errors.length) process.exitCode = 1;
