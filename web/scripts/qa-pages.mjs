/**
 * Captures every screen at the reference size and at the widths the layout has
 * to survive, and fails on a console error, a failed request or an overflow.
 *
 *   pnpm --dir web qa
 *   BASE_URL=http://localhost:3100 node scripts/qa-pages.mjs --only runs
 *
 * The dev server has to be running. Files land in web/screenshots/qa/.
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const OUT_DIR = path.join(process.cwd(), "screenshots", "qa");

const PAGES = [
  { slug: "lab", route: "/lab", title: "Strategy Lab" },
  { slug: "runs", route: "/runs", title: "Runs" },
  { slug: "strategies", route: "/strategies", title: "Strategies" },
  { slug: "universe", route: "/universe", title: "Universe" },
  { slug: "reports", route: "/reports", title: "Reports" },
  { slug: "settings", route: "/settings", title: "Settings" },
];

const SIZES = [
  { label: "reference", width: 1672, height: 941 },
  { label: "desktop", width: 1440, height: 900 },
  { label: "tablet", width: 1024, height: 900 },
  { label: "mobile", width: 390, height: 844 },
];

const only = (() => {
  const index = process.argv.indexOf("--only");
  if (index === -1) return null;
  return process.argv[index + 1] ?? null;
})();

const problems = [];

function record(kind, detail) {
  problems.push(`${kind}: ${detail}`);
}

function watch(tab, label) {
  tab.on("console", (message) => {
    if (message.type() === "error") record("console error", `${label}: ${message.text()}`);
  });
  tab.on("pageerror", (error) => record("page error", `${label}: ${error.message}`));
  tab.on("requestfailed", (request) => {
    const failure = request.failure();
    if (failure?.errorText === "net::ERR_ABORTED") return;
    record("request failed", `${label}: ${request.url()} (${failure?.errorText ?? "unknown"})`);
  });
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

async function capture(browser, page, size) {
  const context = await browser.newContext({
    viewport: { width: size.width, height: size.height },
    deviceScaleFactor: 1,
    colorScheme: "dark",
    reducedMotion: "reduce",
  });
  const tab = await context.newPage();

  tab.on("console", (message) => {
    if (message.type() === "error") record("console error", `${page.slug} @ ${size.label}: ${message.text()}`);
  });
  tab.on("pageerror", (error) => {
    record("page error", `${page.slug} @ ${size.label}: ${error.message}`);
  });
  tab.on("requestfailed", (request) => {
    const failure = request.failure();
    if (failure?.errorText === "net::ERR_ABORTED") return;
    record("request failed", `${page.slug} @ ${size.label}: ${request.url()} (${failure?.errorText ?? "unknown"})`);
  });

  // `networkidle` never settles reliably against a dev server that keeps an HMR
  // socket open, and a cold Turbopack compile can exceed its default timeout.
  // Wait for the document, then for the rendered heading below.
  const response = await tab.goto(`${BASE_URL}${page.route}`, {
    waitUntil: "domcontentloaded",
    timeout: 120_000,
  });
  if (response === null || !response.ok()) {
    record("status", `${page.slug} @ ${size.label}: ${response?.status() ?? "no response"}`);
  }
  await tab.waitForLoadState("load").catch(() => undefined);

  await tab.getByRole("heading", { name: page.title, level: 1 }).waitFor({ timeout: 15000 }).catch(() => {
    record("heading", `${page.slug} @ ${size.label}: no level-1 heading "${page.title}"`);
  });

  // The dev indicator (the Next.js "N" badge) is not part of the page and
  // would sit on top of the sidebar art in every capture.
  await tab.addStyleTag({ content: "nextjs-portal { display: none !important; }" });

  // Charts mount into a canvas after hydration. Wait for the canvas to exist
  // (it is created after the dynamic chunk loads, which can trail networkidle),
  // then for two frames so its first paint has landed.
  const chart = await tab
    .waitForSelector("canvas", { state: "attached", timeout: 8000 })
    .catch(() => null);
  if (chart !== null) {
    await tab
      .waitForFunction(
        () => Array.from(document.querySelectorAll("canvas")).some((canvas) => canvas.width > 0),
        undefined,
        { timeout: 8000 },
      )
      .catch(() => record("chart", `${page.slug} @ ${size.label}: no sized canvas`));
    await tab.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
    );
  }

  await tab.waitForTimeout(350);

  const overflow = await tab.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  if (overflow > 1) record("horizontal overflow", `${page.slug} @ ${size.label}: ${overflow}px`);

  const badge = await tab
    .getByText("Simulation only", { exact: true })
    .evaluateAll((nodes) =>
      nodes.some((node) => {
        const rect = node.getBoundingClientRect();
        const style = window.getComputedStyle(node);
        return (
          rect.width > 0 &&
          rect.height > 0 &&
          style.visibility !== "hidden" &&
          style.display !== "none"
        );
      }),
    )
    .catch(() => false);
  if (!badge) record("missing badge", `${page.slug} @ ${size.label}: simulation badge not visible`);

  await tab.screenshot({
    path: path.join(OUT_DIR, `${page.slug}-${size.label}.png`),
    fullPage: size.label !== "reference",
    animations: "disabled",
    // Playwright's default caret hiding writes an inline `caret-color` style onto
    // every input. If that lands before React hydrates, React reports a hydration
    // mismatch that belongs to the tool, not the page. Nothing is focused here.
    caret: "initial",
  });

  await context.close();
}

async function checkSidebar(browser) {
  const context = await browser.newContext({
    viewport: { width: 1672, height: 941 },
    deviceScaleFactor: 1,
    colorScheme: "dark",
    reducedMotion: "reduce",
  });
  const tab = await context.newPage();
  watch(tab, "sidebar");

  await tab.goto(`${BASE_URL}/lab`, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await tab.getByRole("heading", { name: "Strategy Lab", level: 1 }).waitFor({ timeout: 20_000 });
  await tab.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await tab.waitForTimeout(600);

  const content = tab.locator("#content");
  const rail = tab.locator("#primary-rail");
  const widthOf = (locator) => locator.evaluate((element) => element.getBoundingClientRect().width);

  const contentBefore = await widthOf(content);
  const railBefore = await widthOf(rail);

  await tab.getByRole("button", { name: "Collapse the sidebar" }).click();
  await tab.waitForTimeout(500);

  const contentAfter = await widthOf(content);
  const railAfter = await widthOf(rail);

  if (railBefore < 200) record("sidebar", `expanded rail is only ${railBefore}px`);
  if (railAfter > 100) record("sidebar", `collapsed rail is still ${railAfter}px`);
  if (contentAfter - contentBefore < 100) {
    record("sidebar", `content did not widen: ${contentBefore}px to ${contentAfter}px`);
  }

  // A collapsed rail labels its items with a tooltip on hover.
  await tab.locator('#primary-rail a[aria-label="Runs"]').hover();
  await tab.waitForTimeout(300);
  const tooltipOpacity = await tab
    .locator('#primary-rail a[aria-label="Runs"] [role="tooltip"]')
    .evaluate((element) => Number(window.getComputedStyle(element).opacity))
    .catch(() => 0);
  if (tooltipOpacity < 0.9) record("sidebar", "collapsed nav item has no visible tooltip");

  await tab.screenshot({ path: path.join(OUT_DIR, "shell-collapsed.png"), animations: "disabled" });

  // The choice is remembered across a reload.
  await tab.reload({ waitUntil: "domcontentloaded" });
  await tab.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await tab.waitForTimeout(800);
  const railAfterReload = await widthOf(rail);
  if (railAfterReload > 100) record("sidebar", `collapsed state was not remembered (${railAfterReload}px)`);

  await tab.getByRole("button", { name: "Expand the sidebar" }).click();
  await tab.waitForTimeout(500);
  const railRestored = await widthOf(rail);
  if (railRestored < 200) record("sidebar", `expand did not restore the rail (${railRestored}px)`);
  await tab.screenshot({ path: path.join(OUT_DIR, "shell-expanded.png"), animations: "disabled" });

  await context.close();
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true });
  const browser = await launch();

  const pages = only === null ? PAGES : PAGES.filter((page) => page.slug === only);
  if (pages.length === 0) throw new Error(`No page matches --only ${String(only)}`);

  try {
    for (const page of pages) {
      for (const size of SIZES) {
        await capture(browser, page, size);
      }
      console.log(`captured ${page.slug}`);
    }
    if (only === null) {
      await checkSidebar(browser);
      console.log("checked sidebar collapse");
    }
  } finally {
    await browser.close();
  }

  if (problems.length > 0) {
    console.error(`\n${problems.length} problem(s):`);
    for (const problem of problems) console.error(`- ${problem}`);
    process.exitCode = 1;
    return;
  }

  console.log(`\nCaptured ${pages.length} screen(s) into ${OUT_DIR} with no console, network or overflow problems.`);
}

await main();
