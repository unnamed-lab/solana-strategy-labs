/**
 * Renders every screen at the widths the design is judged at, drives the real
 * flows, and fails on a console error, a failed request or horizontal overflow.
 *
 *   pnpm --dir web screenshots
 *   BASE_URL=http://localhost:3100 pnpm --dir web screenshots
 *
 * The server has to be running first. Screenshots land in web/screenshots/.
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";
const WIDTHS = [1440, 1024, 820, 768, 390, 320];
const OUT_DIR = path.join(process.cwd(), "screenshots");

const problems = [];

function record(kind, detail) {
  problems.push(`${kind}: ${detail}`);
}

async function capture(browser, { name, width, height = 900, prepare, check }) {
  const context = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 1,
    colorScheme: "dark",
    reducedMotion: "reduce",
  });
  const page = await context.newPage();

  page.on("console", (message) => {
    if (message.type() === "error") {
      record("console error", `${name} @ ${width}: ${message.text()}`);
    }
  });
  page.on("pageerror", (error) => {
    record("page error", `${name} @ ${width}: ${error.message}`);
  });
  page.on("requestfailed", (request) => {
    const failure = request.failure();
    if (failure?.errorText === "net::ERR_ABORTED") return;
    record(
      "request failed",
      `${name} @ ${width}: ${request.url()} (${failure?.errorText ?? "unknown"})`,
    );
  });

  await page.goto(`${BASE_URL}/lab`, { waitUntil: "domcontentloaded" });
  await page.getByRole("heading", { name: "Strategy Lab", level: 1 }).waitFor();

  if (prepare) await prepare(page);

  await page.waitForTimeout(400);

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  if (overflow > 1) {
    record("horizontal overflow", `${name} @ ${width}: ${overflow}px`);
  }

  const badge = await page.getByText("Simulation only", { exact: true }).first().isVisible();
  if (!badge) record("missing badge", `${name} @ ${width}: SIMULATION badge not visible`);

  if (check) await check(page);

  await page.screenshot({
    path: path.join(OUT_DIR, `${name}-${width}.png`),
    fullPage: true,
    animations: "disabled",
  });

  await context.close();
}

async function isPressed(page, name) {
  const control = page.getByRole("button", { name, exact: true }).first();
  return (await control.getAttribute("aria-pressed")) === "true";
}

async function expectPressed(page, name, label) {
  if (!(await isPressed(page, name))) record("state", `${label}: "${name}" is not pressed`);
}

async function expectChart(page, label) {
  const canvases = await page.locator("canvas").count();
  if (canvases === 0) record("state", `${label}: no chart canvas rendered`);
}

async function openTicket(page) {
  if (await page.getByRole("button", { name: "Run backtest", exact: true }).isVisible().catch(() => false)) {
    return;
  }
  await page
    .getByRole("button", { name: "Strategy ticket", exact: true })
    .click({ timeout: 1500 })
    .catch(() => {});
}

async function runBacktest(page) {
  await retryUntil(
    async () => {
      await openTicket(page);
      await page
        .getByRole("button", { name: "Run backtest", exact: true })
        .click({ timeout: 1500 });
    },
    () => page.getByText("Total return", { exact: true }).first(),
  );
}

// A click before hydration is a no-op, so the trigger is repeated until the
// expected surface appears. A submit is ignored while a run is in flight, so
// repeating it cannot start a second run.
async function retryUntil(trigger, expectation) {
  for (let attempt = 0; attempt < 30; attempt += 1) {
    if (await expectation().isVisible().catch(() => false)) return;
    await trigger().catch(() => {});
    try {
      await expectation().waitFor({ timeout: 2000 });
      return;
    } catch {
      // Either the click landed before hydration or the run is still in flight.
    }
  }
  throw new Error("The expected surface never appeared after 30 attempts.");
}

async function pressUntil(page, name) {
  const control = page.getByRole("button", { name, exact: true });
  for (let attempt = 0; attempt < 30; attempt += 1) {
    if ((await control.getAttribute("aria-pressed")) === "true") return;
    await control.click({ timeout: 1500 }).catch(() => {});
    await page.waitForTimeout(150);
  }
  throw new Error(`The control "${name}" never became pressed.`);
}

async function launch() {
  const channel = process.env.PW_CHANNEL;
  if (channel !== undefined && channel !== "") return chromium.launch({ channel });
  try {
    return await chromium.launch();
  } catch {
    // The pinned Playwright build may not have its own browser downloaded while a
    // system Chrome is present. Drive that rather than block the review.
    return chromium.launch({ channel: "chrome" });
  }
}

async function main() {
  await mkdir(OUT_DIR, { recursive: true });
  const browser = await launch();

  try {
    for (const width of WIDTHS) {
      await capture(browser, {
        name: "lab-idle",
        width,
        check: async (page) => {
          await expectPressed(page, "Price action", "lab-idle");
          await expectChart(page, "lab-idle");
        },
      });

      await capture(browser, {
        name: "lab-result",
        width,
        prepare: runBacktest,
        check: async (page) => {
          await expectPressed(page, "Equity curve", "lab-result");
          await expectChart(page, "lab-result");
        },
      });
    }

    await capture(browser, {
      name: "lab-price-markers",
      width: 1440,
      prepare: async (page) => {
        await runBacktest(page);
        await page.getByRole("button", { name: "Price action", exact: true }).click();
      },
      check: (page) => expectPressed(page, "Price action", "lab-price-markers"),
    });

    await capture(browser, {
      name: "lab-liquidation",
      width: 1440,
      prepare: async (page) => {
        await pressUntil(page, "20\u00d7");
        await runBacktest(page);
        await page.getByText(/^1 liquidation/).waitFor();
      },
    });

    await capture(browser, {
      name: "lab-short",
      width: 1440,
      prepare: async (page) => {
        await pressUntil(page, "Short");
        await runBacktest(page);
      },
    });

    await capture(browser, {
      name: "lab-ticket-sheet",
      width: 390,
      prepare: async (page) => {
        await openTicket(page);
        await page.getByRole("button", { name: "Run backtest", exact: true }).waitFor();
      },
    });

    await capture(browser, {
      name: "lab-reference",
      width: 1648,
      height: 928,
    });
  } finally {
    await browser.close();
  }

  if (problems.length > 0) {
    console.error(`\n${problems.length} problem(s):`);
    for (const problem of problems) console.error(`- ${problem}`);
    process.exitCode = 1;
    return;
  }

  console.log(`\nCaptured screenshots into ${OUT_DIR} with no console, network, state or overflow problems.`);
}

await main();
