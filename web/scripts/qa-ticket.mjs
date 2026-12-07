/**
 * Capture the Lab at the widths the Strategy Ticket has to survive.
 *
 *   pnpm --dir web qa:ticket
 *   BASE_URL=http://localhost:3100 pnpm --dir web qa:ticket
 *
 * Below the side-panel breakpoint it opens the ticket sheet, so the narrow
 * layout is verified rather than assumed. Fails on overflow or a missing
 * control. Files land in web/screenshots/qa-ticket/.
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const OUT_DIR = path.join(process.cwd(), "screenshots", "qa-ticket");

const WIDTHS = [
  { label: "1920", width: 1920, height: 1080 },
  { label: "1440", width: 1440, height: 900 },
  { label: "1280", width: 1280, height: 900 },
  { label: "1024", width: 1024, height: 800 },
];

const SIDE_PANEL_MIN = 1360;
const problems = [];

async function launch() {
  const channel = process.env.PW_CHANNEL;
  if (channel !== undefined && channel !== "") return chromium.launch({ channel });
  try {
    return await chromium.launch();
  } catch {
    return chromium.launch({ channel: "chrome" });
  }
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true });
  const browser = await launch();

  for (const size of WIDTHS) {
    const context = await browser.newContext({
      viewport: { width: size.width, height: size.height },
      deviceScaleFactor: 1,
      colorScheme: "dark",
      reducedMotion: "reduce",
    });
    const tab = await context.newPage();
    tab.on("console", (message) => {
      if (message.type() === "error") problems.push(`console error @ ${size.label}: ${message.text()}`);
    });
    tab.on("pageerror", (error) => problems.push(`page error @ ${size.label}: ${error.message}`));

    await tab.goto(`${BASE_URL}/lab`, { waitUntil: "networkidle", timeout: 120_000 });
    await tab.getByRole("heading", { name: "Strategy Lab", level: 1 }).waitFor({ timeout: 20_000 });
    await tab.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await tab.waitForTimeout(700);

    const overflow = await tab.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    if (overflow > 1) problems.push(`horizontal overflow @ ${size.label}: ${overflow}px`);

    await tab.screenshot({ path: path.join(OUT_DIR, `lab-${size.label}.png`), animations: "disabled" });

    if (size.width >= SIDE_PANEL_MIN) {
      const select = tab.getByRole("combobox", { name: "Leverage" });
      if ((await select.count()) === 0) {
        problems.push(`leverage control missing @ ${size.label}`);
      } else {
        const box = await select.boundingBox();
        if (box === null || box.height < 28) problems.push(`leverage control is ${box?.height ?? 0}px tall @ ${size.label}`);
        const panel = await tab
          .locator("aside")
          .filter({ has: tab.getByRole("heading", { name: "Strategy ticket" }) })
          .boundingBox();
        if (panel !== null) {
          const share = panel.width / size.width;
          if (share > 0.33) problems.push(`ticket is ${(share * 100).toFixed(0)}% of ${size.label}px`);
          if (panel.width > 400) problems.push(`ticket is ${Math.round(panel.width)}px wide @ ${size.label}`);
        }
      }
      await tab.locator("aside").filter({ has: tab.getByRole("heading", { name: "Strategy ticket" }) }).screenshot({
        path: path.join(OUT_DIR, `ticket-${size.label}.png`),
        animations: "disabled",
      });
    } else {
      // Narrow desktop: the ticket is a sheet opened from the header.
      await tab.getByRole("button", { name: "Ticket" }).click();
      await tab.waitForTimeout(500);
      await tab.screenshot({ path: path.join(OUT_DIR, `lab-${size.label}-ticket.png`), animations: "disabled" });
      // Run backtest must remain reachable inside the sheet.
      if ((await tab.getByRole("button", { name: /Run backtest/ }).count()) === 0) {
        problems.push(`Run backtest is missing from the ticket sheet @ ${size.label}`);
      }
    }

    await context.close();
  }

  await browser.close();

  if (problems.length > 0) {
    console.error(`\n${problems.length} problem(s):`);
    for (const problem of problems) console.error(`- ${problem}`);
    process.exit(1);
  }
  console.log("ticket QA passed. Screenshots in web/screenshots/qa-ticket/");
}

await main();
