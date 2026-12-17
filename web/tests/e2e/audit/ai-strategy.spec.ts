import { readFile } from "node:fs/promises";

import { LabRunResponseSchema } from "@/lib/api/browser";
import { RunEnvelopeSchema } from "@/lib/contract/result";

import { test, expect } from "../support/fixtures";

test("known incompatible Copilot provider is disclosed and blocked before credential transmission", async ({ page, audit }) => {
  // #given a restricted provider selected without credentials
  await page.goto("/strategies/new");
  await page.getByText("AI Strategy Copilot", { exact: true }).click();
  await page.getByRole("combobox", { name: "Provider", exact: true }).selectOption("custom");
  let sent = 0;
  await page.route("https://api.xingchiapi.com/**", async (route) => { sent += 1; await route.abort(); });
  // #when the destination is configured
  await page.getByLabel("Provider base URL", { exact: true }).fill("https://api.xingchiapi.com/v1");
  await page.getByLabel("Model identifier (required)").fill("test-model");
  // #then guidance appears even before a key is entered
  await expect(page.getByRole("status").filter({ hasText: "Xingchi is not compatible" })).toBeVisible();
  await page.getByLabel("API key (required)", { exact: true }).fill("ai-test-only-not-a-real-key");
  await page.getByRole("checkbox", { name: "I approve direct requests", exact: false }).check();
  await page.getByLabel("Message to Copilot").fill("A test request that must not leave the browser");
  await expect(page.getByRole("button", { name: "Test provider connection", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Send to provider", exact: true })).toBeDisabled();
  expect(sent).toBe(0);
  await audit.noFatalBoundary();
});

test("Copilot distinguishes authentication, forbidden access and unreadable network failures", async ({ page, audit }) => {
  // #given controlled provider errors, never real credentials or an external request
  await page.goto("/strategies/new");
  await page.getByText("AI Strategy Copilot", { exact: true }).click();
  await page.getByLabel("Model identifier (required)").fill("test-model");
  await page.getByLabel("API key (required)", { exact: true }).fill("ai-test-only-not-a-real-key");
  await page.getByRole("checkbox", { name: "I approve direct requests", exact: false }).check();
  for (const [status, message] of [[401, "rejected the API key"], [403, "denied access"], [0, "could not be reached"]] as const) {
    await page.route("https://api.openai.com/v1/chat/completions", async (route) => {
      if (status === 0) await route.abort("failed");
      else await route.fulfill({ status, body: "Private response must not be rendered" });
    });
    // #when the browser-direct probe fails
    await page.getByRole("button", { name: "Test provider connection", exact: true }).click();
    // #then safe, distinct recovery guidance is shown
    await expect(page.getByRole("alert").filter({ hasText: message })).toBeVisible();
    await expect(page.locator("body")).not.toContainText("Private response must not be rendered");
    await expect(page.locator("body")).not.toContainText("ai-test-only-not-a-real-key");
    await page.unroute("https://api.openai.com/v1/chat/completions");
  }
  await audit.noFatalBoundary();
});

test("JSON proposals and direct provider drafts never silently save or run", async ({ page, audit }) => {
  // #given an actual builder with a controlled external-provider response
  await page.goto("/strategies/new", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Strategy workspace", exact: true })).toBeVisible({ timeout: 120_000 });
  const backendBodies: string[] = [];
  const providerRequests: { url: string; authenticated: boolean }[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.startsWith("/api/") && request.method() === "POST") backendBodies.push(request.postData() ?? "");
  });
  await page.getByText("Import, export or edit JSON", { exact: true }).click();
  const json = page.getByLabel("Strategy JSON (maximum 32 KB)");
  const original = JSON.parse(await json.inputValue()) as { name: string };
  await json.fill("{invalid");
  await page.getByRole("button", { name: "Apply JSON to visual builder" }).click();
  await expect(page.locator("#import-error")).toContainText("Invalid JSON");
  const proposed = { ...original, name: "Controlled mock AI draft" };
  await json.fill(JSON.stringify(proposed));
  await page.getByRole("button", { name: "Apply JSON to visual builder" }).click();
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(proposed.name);
  await json.fill("{invalid-after-valid");
  await page.getByRole("button", { name: "Apply JSON to visual builder" }).click();
  await expect(page.getByRole("button", { name: "Apply to visual builder", exact: true })).toHaveCount(0);
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(proposed.name);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Discard JSON draft", exact: true }).click();
  await page.getByRole("button", { name: "Undo edit", exact: true }).click();
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(original.name);

  await page.route("https://api.openai.com/v1/chat/completions", async (route) => {
    providerRequests.push({ url: route.request().url(), authenticated: route.request().headers().authorization === "Bearer ai-test-only-not-a-real-key" });
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ choices: [{ message: { content: JSON.stringify(proposed) } }] }) });
  });
  await page.getByText("AI Strategy Copilot", { exact: true }).click();
  await page.getByLabel("Model identifier (required)").fill("controlled-test-model");
  await expect(page.getByRole("button", { name: "Test provider connection", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Send to provider", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Stop generation", exact: true })).toBeDisabled();
  const key = page.getByLabel("API key (required)", { exact: true });
  await key.fill("ai-test-only-not-a-real-key");
  await expect(key).not.toHaveAttribute("value", "ai-test-only-not-a-real-key");
  await page.getByRole("button", { name: "Remember encrypted credentials" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Encrypted credentials saved" })).toBeVisible();
  await page.getByRole("button", { name: "Clear in-memory key", exact: true }).click();
  await page.getByRole("button", { name: "Load local credentials", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Local credentials loaded" })).toBeVisible();
  await expect(key).toHaveValue("ai-test-only-not-a-real-key");
  const stored = await page.evaluate(async () => {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open("strategy-lab-ai-vault");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new Error("Test store unavailable"));
    });
    try {
      const store = db.transaction("secrets", "readonly").objectStore("secrets");
      const record = store.get("provider-record");
      const cryptoKey = store.get("provider-key");
      return await new Promise<{ fields: string[]; extractable: boolean; sealed: boolean }>((resolve) => {
        store.transaction.oncomplete = () => resolve({ fields: Object.keys(record.result).sort(), extractable: cryptoKey.result.extractable,
          sealed: record.result.ciphertext instanceof ArrayBuffer && record.result.iv instanceof ArrayBuffer });
      });
    } finally { db.close(); }
  });
  expect(stored).toEqual({ fields: ["ciphertext", "iv", "version"], extractable: false, sealed: true });
  await page.getByRole("checkbox", { name: "I approve direct requests", exact: false }).check();
  await page.getByRole("button", { name: "Test provider connection", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Provider answered" })).toBeVisible();

  // #when a draft is generated, reviewed, rejected and then explicitly accepted
  await page.getByLabel("Message to Copilot").fill("AI-PRIVATE-TEST-HYPOTHESIS");
  await page.getByRole("button", { name: "Send to provider", exact: true }).click();
  await page.getByRole("button", { name: "Review as strategy draft", exact: true }).click();
  await page.getByRole("button", { name: "Reject proposal", exact: true }).click();
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(original.name);
  await page.getByRole("button", { name: "Review as strategy draft", exact: true }).click();
  await json.fill("{pending-draft");
  await page.getByRole("button", { name: "Review as strategy draft", exact: true }).click();
  await expect(page.getByRole("button", { name: "Apply to visual builder", exact: true })).toBeDisabled();
  await expect(page.getByText("Apply or discard the JSON draft before applying an AI proposal.", { exact: true })).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Discard JSON draft", exact: true }).click();
  await page.getByRole("button", { name: "Apply to visual builder", exact: true }).click();

  // #then provider communication is external, application writes need explicit save
  expect(providerRequests).toEqual([
    { url: "https://api.openai.com/v1/chat/completions", authenticated: true },
    { url: "https://api.openai.com/v1/chat/completions", authenticated: true },
  ]);
  expect(backendBodies).toEqual([]);
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain("ai-test-only-not-a-real-key");
  expect(await page.evaluate(() => JSON.stringify(sessionStorage) + document.cookie)).not.toContain("ai-test-only-not-a-real-key");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  expect(backendBodies.join(" ")).not.toMatch(/ai-test-only-not-a-real-key|AI-PRIVATE-TEST-HYPOTHESIS|controlled-test-model/);
  await page.getByRole("button", { name: "Delete local credentials", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Local credentials deleted" })).toBeVisible();
  await expect(key).toHaveValue("");
  await page.getByRole("button", { name: "Load local credentials", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "No local credentials" })).toBeVisible();
  await audit.noFatalBoundary();
});

test("cancelling Copilot preserves the strategy and does not duplicate sends", async ({ page, audit }) => {
  // #given a deliberately pending, controlled provider request
  await page.goto("/strategies/new", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Strategy workspace", exact: true })).toBeVisible({ timeout: 120_000 });
  const original = await page.getByLabel("Strategy name (required)").inputValue();
  let calls = 0;
  let release: (() => void) | undefined;
  const pending = new Promise<void>((resolve) => { release = resolve; });
  await page.route("https://api.openai.com/v1/chat/completions", async (route) => {
    calls += 1;
    await pending;
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ choices: [{ message: { content: "Late controlled response" } }] }) }).catch(() => undefined);
  });
  try {
    await page.getByText("AI Strategy Copilot", { exact: true }).click();
    await page.getByLabel("Model identifier (required)").fill("controlled-test-model");
    await page.getByLabel("API key (required)", { exact: true }).fill("ai-test-only-not-a-real-key");
    await page.getByRole("checkbox", { name: "I approve direct requests", exact: false }).check();
    await page.getByLabel("Message to Copilot").fill("A cancelled hypothesis");
    // #when two immediate activations are attempted and the active request is stopped
    await page.getByRole("button", { name: "Send to provider", exact: true }).evaluate((button) => {
      (button as HTMLButtonElement).click(); (button as HTMLButtonElement).click();
    });
    await expect.poll(() => calls).toBe(1);
    await page.getByRole("button", { name: "Stop generation", exact: true }).click();
    await expect(page.getByRole("alert").filter({ hasText: "request was cancelled" })).toBeVisible();
    release?.();
    // #then no late response or draft changes the authoritative editor
    await expect(page.getByLabel("Strategy name (required)")).toHaveValue(original);
    await expect(page.getByRole("button", { name: "Review as strategy draft", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Retry message", exact: true })).toBeEnabled();
    expect(calls).toBe(1);
    await audit.noFatalBoundary();
  } finally { release?.(); }
});

test("an accepted JSON strategy respects history eligibility before running and reporting", async ({ page, audit }) => {
  // #given an engine-compatible imported strategy and verified cached pool history
  await page.goto("/strategies/new", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Strategy workspace", exact: true })).toBeVisible({ timeout: 120_000 });
  await page.getByRole("button", { name: "Show all settings" }).click();
  await page.getByText("Import, export or edit JSON", { exact: true }).click();
  const field = page.getByLabel("Strategy JSON (maximum 32 KB)");
  const imported = { ...JSON.parse(await field.inputValue()) as Record<string, unknown>, name: "Imported research E2E hypothesis" };
  await field.fill(JSON.stringify(imported));
  await page.getByRole("button", { name: "Apply JSON to visual builder", exact: true }).click();
  const searchResponse = page.waitForResponse((candidate) => new URL(candidate.url()).pathname === "/api/research/pools" && new URL(candidate.url()).searchParams.get("q") === "SOL");
  await page.getByLabel("Search cached Solana pairs, addresses or DEXes", { exact: true }).fill("SOL");
  expect((await searchResponse).ok()).toBe(true);
  const pool = page.getByLabel("Specific Solana pool (required)");
  const address = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2";
  await page.getByLabel("Search cached Solana pairs, addresses or DEXes", { exact: true }).fill(address);
  await expect(pool.locator(`option[value="${address}"]`)).toContainText(/SOL\s*\/\s*USDC/);
  await pool.selectOption(address);
  await page.getByRole("button", { name: "View available history" }).click();
  const available = page.getByRole("region", { name: "Available cached history" });
  await expect(available).toContainText(/cached candles|No native|full cache exceeds/);
  const useAvailable = available.getByRole("button", { name: /Use available .* range/ });
  if (await useAvailable.isVisible()) await useAvailable.click();
  await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
  const eligible = page.getByRole("heading", { name: "History eligible for backtesting", exact: true });
  const ineligible = page.getByRole("heading", { name: "History is not eligible", exact: true });
  await expect(eligible.or(ineligible)).toBeVisible();
  if (await ineligible.isVisible()) {
    // #then an incomplete real cache cannot be promoted to a backtest result
    await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Save strategy", exact: true })).toBeDisabled();
    audit.block("import-to-backtest-report", "The validated cached range is not eligible for this strategy. Run and ready-save stay disabled. No fabricated candles or eligibility override was used.");
    await audit.noFatalBoundary();
    return;
  }
  await page.getByRole("button", { name: "Save strategy", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  // #when the user explicitly starts the backtest
  const response = page.waitForResponse((candidate) => new URL(candidate.url()).pathname === "/api/runs" && candidate.request().method() === "POST");
  await page.getByRole("button", { name: "Run backtest", exact: true }).click();
  const completed = await response;
  expect(completed.ok()).toBe(true);
  const run = LabRunResponseSchema.parse(await completed.json()).run;
  // #then the immutable run snapshot and reopened report contain the imported rules
  expect(JSON.parse(run.manifest.strategy)).toMatchObject(imported);
  expect(run.manifest.validation.datasets).toBeDefined();
  await expect(page).toHaveURL(new RegExp(`/runs/${run.run_id}/research$`));
  await page.getByRole("link", { name: "Report for this run", exact: true }).click();
  await expect(page.getByLabel("Run", { exact: true })).toHaveValue(run.run_id);
  await page.getByRole("button", { name: "Export report", exact: true }).click();
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("dialog", { name: "Export report", exact: true }).getByRole("button", { name: /Selected run JSON/ }).click();
  const download = await downloadEvent;
  const reopened = RunEnvelopeSchema.parse(JSON.parse(await readFile((await download.path())!, "utf8")));
  expect(reopened.result).toEqual(run.result);
  await audit.noFatalBoundary();
});
