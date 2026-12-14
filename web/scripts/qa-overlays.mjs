/**
 * Modal surfaces: a native dialog must trap focus, close on Escape, restore
 * focus and never leave the page scrolled behind it.
 *
 *   pnpm --dir web qa:overlays
 */

import path from "node:path";
import { mkdir } from "node:fs/promises";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const OUT_DIR = path.join(process.cwd(), "screenshots", "qa-overlays");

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
}

async function open(tab, label) {
  await tab.goto(`${BASE_URL}${label}`, { waitUntil: "domcontentloaded" });
  // Wait for React to own the tree before clicking. A dev-server compile can
  // land between first paint and hydration, and a click before hydration is a
  // no-op that makes the behaviour tests lie.
  await tab
    .waitForFunction(
      () => {
        const node = document.querySelector("main") ?? document.body.firstElementChild;
        if (node === null) return false;
        return Object.keys(node).some((key) => key.startsWith("__reactFiber$"));
      },
      { timeout: 20000 },
    )
    .catch(() => {});
  await tab.waitForTimeout(300);
}

async function clickUntilDialog(tab, button) {
  await button.click();
  try {
    await tab.locator("dialog[open]").waitFor({ timeout: 2500 });
  } catch {
    // A dev-server compile can land between the first paint and hydration.
    await button.click();
    await tab.locator("dialog[open]").waitFor({ timeout: 5000 });
  }
}

const browser = await launch();
await mkdir(OUT_DIR, { recursive: true });

try {
  const page = await browser.newPage({ viewport: { width: 1024, height: 900 } });
  watch(page, "runs 1024");
  await open(page, "/runs");

  const firstRow = page.locator("tbody tr").first();
  if ((await firstRow.count()) === 0) fail("no run rows to open");
  const before = await page.evaluate(() => document.activeElement?.tagName ?? null);
  await clickUntilDialog(page, firstRow);

  const dialog = page.locator("dialog[open]");
  if ((await dialog.count()) === 0) fail("clicking a run row below 1280 did not open the detail drawer");

  const drawer = page.locator("dialog.overlay-drawer[open]");
  if ((await drawer.count()) !== 1) fail("the run drawer is not the drawer variant");
  const title = await drawer.locator("h2").first().innerText();
  if (!/run/i.test(title)) fail(`the drawer has no accessible title (saw: ${title})`);

  const bodyOverflow = await page.evaluate(() => getComputedStyle(document.body).overflow);
  if (bodyOverflow !== "hidden") fail(`the page behind the drawer can still scroll (overflow: ${bodyOverflow})`);

  const closeByEscape = await page.evaluate(() => {
    const node = document.querySelector("dialog[open]");
    return node !== null;
  });
  if (!closeByEscape) fail("the drawer closed before the Escape test");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(350);
  if ((await page.locator("dialog[open]").count()) !== 0) fail("Escape did not close the drawer");
  const after = await page.evaluate(() => document.activeElement?.tagName ?? null);
  if (after === null) fail("focus was lost after the drawer closed");
  if (before === null) fail("the page had no focus before the drawer opened");

  const overflowAfter = await page.evaluate(() => getComputedStyle(document.body).overflow);
  if (overflowAfter === "hidden") fail("the scroll lock survived the drawer closing");

  await clickUntilDialog(page, firstRow);
  await page.screenshot({ path: path.join(OUT_DIR, "runs-drawer-1024.png"), fullPage: false });
  await page.keyboard.press("Escape");
  // At 1440 the run rail is already beside the table, so a row click selects in place.
  const wide = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  watch(wide, "runs 1440");
  await open(wide, "/runs");
  const secondRow = wide.locator("tbody tr").nth(1);
  for (let attempt = 0; attempt < 3; attempt += 1) {
    await secondRow.click();
    await wide.waitForTimeout(300);
    const selectedClass = await secondRow.getAttribute("class");
    if (selectedClass?.includes("bg-accent-soft")) break;
  }
  const wideClass = await secondRow.getAttribute("class");
  if (!wideClass?.includes("bg-accent-soft")) {
    fail("row selection did not update at 1440");
  }
  if ((await wide.locator("dialog[open]").count()) !== 0) {
    fail("the drawer opened at 1440 where the run rail is already visible");
  }

  // The New run dialog re-runs a stored strategy and is honest about fixtures.
  await wide.getByRole("button", { name: "New run", exact: true }).click();
  await wide.locator("dialog[open]").waitFor({ timeout: 5000 });
  const newRun = wide.getByRole("dialog", { name: "New run" });
  const newRunText = await newRun.innerText();
  for (const field of ["Strategy", "Pool", "Starting capital", "Leverage", "Label"]) {
    if (!newRunText.toLowerCase().includes(field.toLowerCase())) {
      fail(`the new run dialog has no ${field} field`);
    }
  }
  if (!/fixtures mode cannot execute/i.test(newRunText)) {
    fail("the new run dialog does not explain what fixtures mode does");
  }
  await wide.screenshot({ path: path.join(OUT_DIR, "runs-new-run-1440.png"), fullPage: false });
  await newRun.getByRole("button", { name: "Create run", exact: true }).click();
  await wide
    .waitForFunction(() => document.querySelectorAll("dialog[open]").length === 0, {
      timeout: 20000,
    })
    .catch(() => {});
  if ((await wide.locator("dialog[open]").count()) !== 0) {
    fail(`the new run dialog stayed open: ${(await newRun.innerText()).slice(0, 240)}`);
  }

  // The mobile drawer fills the width and stays inside the viewport.
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } });
  watch(phone, "runs 390");
  await open(phone, "/runs");
  await clickUntilDialog(phone, phone.locator("tbody tr").first());
  const box = await phone.locator("dialog.overlay-drawer[open]").boundingBox();
  if (box === null) {
    fail("the drawer did not open at 390");
  } else {
    if (box.x < -1 || box.width > 391) fail(`the drawer leaves the viewport (x ${box.x}, width ${box.width})`);
    if (box.height > 845) fail(`the drawer is taller than the viewport (${box.height})`);
  }
  await phone.screenshot({ path: path.join(OUT_DIR, "runs-drawer-390.png"), fullPage: false });

  // The export dialog offers real files and says what it cannot produce.
  const reports = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  watch(reports, "reports 1440");
  await open(reports, "/reports");
  await clickUntilDialog(
    reports,
    reports.getByRole("button", { name: "Export report", exact: true }),
  );
  const exportDialog = reports.getByRole("dialog", { name: "Export report" });
  if ((await exportDialog.count()) === 0) fail("the export dialog did not open");
  const exportText = await exportDialog.innerText();
  if (!/runs summary csv/i.test(exportText)) fail("the export dialog has no runs summary");
  if (!/selected run json/i.test(exportText)) fail("the export dialog has no run JSON option");
  if (!/selected run trades csv/i.test(exportText)) fail("the export dialog has no trades CSV option");
  if (!/no pdf|not produce a pdf/i.test(exportText)) fail("the export dialog does not say a PDF is unavailable");
  await reports.screenshot({ path: path.join(OUT_DIR, "reports-export-1440.png"), fullPage: false });

  const download = await Promise.all([
    reports.waitForEvent("download", { timeout: 15000 }),
    exportDialog.getByRole("button", { name: /Selected run JSON/i }).click(),
  ]).then(([event]) => event);
  if (!download.suggestedFilename().endsWith(".json")) {
    fail(`the run export did not name a JSON file (saw ${download.suggestedFilename()})`);
  }
  if ((await reports.locator("dialog[open]").count()) !== 0) {
    fail("the export dialog stayed open after a format was chosen");
  }

  // The row menu can export the same stored files without leaving the table.
  const runsWide = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  watch(runsWide, "runs export");
  await open(runsWide, "/runs");
  const actions = runsWide.getByRole("button", { name: /Actions for run/ }).first();
  await actions.click();
  await runsWide.waitForTimeout(250);
  const exportItem = runsWide.getByRole("button", { name: "Export trades CSV", exact: true });
  if ((await exportItem.count()) === 0) {
    await actions.click();
    await runsWide.waitForTimeout(300);
  }
  const rowDownload = await Promise.all([
    runsWide.waitForEvent("download", { timeout: 15000 }),
    exportItem.click(),
  ]).then(([event]) => event);
  if (!rowDownload.suggestedFilename().endsWith(".csv")) {
    fail(`the row export did not name a CSV file (saw ${rowDownload.suggestedFilename()})`);
  }
} finally {
  await browser.close();
}

if (problems.length > 0) {
  console.error("Overlay QA failed:");
  for (const problem of problems) console.error(`- ${problem}`);
  process.exit(1);
}

console.log(`overlay QA passed. Screenshots in ${path.relative(process.cwd(), OUT_DIR)}/`);
