/** Opt-in, one real simulation on the dedicated loopback evaluation stack only. */
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright";

const origin = "http://127.0.0.1:18270";
const output = fileURLToPath(new URL("../../.cache/public-eval/browser/", import.meta.url));
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? "chromium" });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
const unexpected = [];
page.setDefaultTimeout(45000);
page.on("pageerror", () => unexpected.push("page error"));
page.on("response", response => {
  const url = new URL(response.url());
  if (response.status() >= 400) unexpected.push(`${response.status()} ${url.pathname}`);
});
await page.route("**/*", route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
const account = page.locator("#account");
const button = name => page.getByRole("button", { name, exact: true });
const capture = async name => {
  await page.evaluate(() => document.fonts.ready);
  await account.screenshot({ path: `${output}${name}.png`, animations: "disabled" });
};
try {
  // #given a reviewed example and no previous session
  await page.goto(`${origin}/access`);
  await button("Sign in with Solana").waitFor();
  const sample = await account.getByRole("link", { name: "Inspect the saved example" }).getAttribute("href");
  assert.match(sample, /^\/runs\/run_\w+\/research$/);
  await capture("guest");

  // #when a short-lived, unfunded test wallet signs the actual login message
  await page.evaluate(async () => {
    const key = await crypto.subtle.generateKey("Ed25519", false, ["sign", "verify"]);
    const raw = new Uint8Array(await crypto.subtle.exportKey("raw", key.publicKey));
    let value = raw.reduce((n, byte) => n * 256n + BigInt(byte), 0n);
    let publicKey = "";
    while (value) {
      publicKey = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"[Number(value % 58n)] + publicKey;
      value /= 58n;
    }
    for (const byte of raw) {
      if (byte !== 0) break;
      publicKey = `1${publicKey}`;
    }
    const approval = new Promise(resolve => { window.approveTestLogin = resolve; });
    window.solana = {
      connect: async () => ({ publicKey }),
      signMessage: async bytes => {
        const message = new TextDecoder().decode(bytes);
        if (!message.startsWith(`127.0.0.1:18270 wants you to sign in with your Solana account:\n${publicKey}\n`)) {
          throw new Error("Expected the loopback test login");
        }
        await approval;
        return { signature: new Uint8Array(await crypto.subtle.sign("Ed25519", key.privateKey, bytes)) };
      },
    };
  });
  await button("Sign in with Solana").press("Enter");
  await button("Check your wallet…").waitFor();
  await capture("confirm");
  await page.evaluate(() => window.approveTestLogin());
  await button("Sign out").waitFor();
  assert.match(await account.innerText(), /Free access for .*0 of 3 backtests/);
  await capture("signed");
  await page.goto(`${origin}/lab`);
  await button("Open cached experiment").click();
  const run = button("Run backtest");
  const response = page.waitForResponse(r => r.url() === `${origin}/api/runs` && r.request().method() === "POST", { timeout: 90000 });
  await run.click();
  const answer = await response;
  assert.equal(answer.status(), 200);
  const result = await answer.json();
  assert.equal(result.mode, "live");
  assert.equal(result.run.manifest.result_hash, result.run.result.result_hash);
  const id = result.run.run_id;
  assert.match(id, /^run_\w+$/);
  assert.ok(!sample.includes(id));
  // #then private history survives a full navigation and the allowance changes once
  await page.waitForURL(`${origin}/lab?run=${id}`);
  await page.goto(`${origin}/runs/${id}/research`);
  await page.getByRole("heading", { name: "Backtest results" }).waitFor();
  assert.ok((await page.locator("main").innerText()).includes(id));
  await page.goto(`${origin}/access`);
  await button("Sign out").waitFor();
  assert.match(await account.innerText(), /1 of 3 backtests/);
  await capture("used");
  await button("Sign out").click();
  await button("Sign in with Solana").waitFor();
  assert.deepEqual(unexpected, []);
  process.stdout.write(`Passed guest, signed login, live ${id}, private report, 1/3 used and sign-out.\n`);
} catch (error) {
  process.stderr.write(`Stopped on ${new URL(page.url()).pathname}: ${error.name}. HTTP issues: ${unexpected.join(", ")}\n`);
  await page.screenshot({ path: `${output}stopped.png` });
  process.exitCode = 1;
} finally {
  await browser.close();
}
