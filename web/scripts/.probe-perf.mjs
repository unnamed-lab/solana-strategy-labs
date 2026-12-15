import { chromium } from "playwright";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });

page.on("pageerror", (error) => {
  console.log("PAGEERROR:", error.message);
  console.log(error.stack ?? "(no stack)");
});
page.on("console", (message) => {
  if (message.type() === "error" || message.type() === "warning") {
    console.log(`CONSOLE ${message.type()}:`, message.text());
    const location = message.location();
    if (location.url) console.log("  at", `${location.url}:${location.lineNumber}:${location.columnNumber}`);
  }
});

for (const path of ["/lab", "/runs", "/reports", "/runs/run-replay-spot/replay"]) {
  console.log("\n=== " + path);
  await page.goto(BASE + path, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.waitForTimeout(4000);
  console.log("title:", await page.title());
  console.log("h1:", await page.locator("h1").first().innerText().catch(() => "(none)"));
}

await browser.close();
