import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";

const channel = process.env.PW_CHANNEL;
let browser;
if (channel !== undefined && channel !== "") {
  browser = await chromium.launch({ channel });
} else {
  try {
    browser = await chromium.launch();
  } catch {
    browser = await chromium.launch({ channel: "chrome" });
  }
}

const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on("console", (message) => {
  if (message.type() === "error") console.log(`console error: ${message.text()}`);
});
page.on("pageerror", (error) => console.log(`page error: ${error.message}`));
page.on("response", async (response) => {
  if (response.url().includes("/api/runs") && response.request().method() === "POST") {
    console.log(`POST /api/runs -> ${response.status()}`);
    console.log((await response.text()).slice(0, 1200));
  }
});

await page.goto(`${BASE_URL}/runs`, { waitUntil: "domcontentloaded" });
await page
  .waitForFunction(() => {
    const node = document.querySelector("main") ?? document.body.firstElementChild;
    if (node === null) return false;
    return Object.keys(node).some((key) => key.startsWith("__reactFiber$"));
  }, { timeout: 20000 })
  .catch(() => {});
await page.waitForTimeout(300);

await page.getByRole("button", { name: "New run", exact: true }).click();
await page.locator("dialog[open]").waitFor({ timeout: 5000 });
const dialog = page.getByRole("dialog", { name: "New run" });
await dialog.getByRole("button", { name: "Create run", exact: true }).click();
await page.waitForTimeout(4000);
console.log("---- dialog text ----");
console.log(await dialog.innerText());

await browser.close();
