import type { Page } from "playwright/test";
import { readFile } from "node:fs/promises";
import path from "node:path";

import { StrategySchema, type Strategy } from "@/lib/contract/strategy";

import { test, expect } from "../support/fixtures";

// Strategy configurations are test inputs, not simulated performance evidence.
const first: Strategy = StrategySchema.parse({
  schema: "strategy/v1", name: "Test input: dual RSI 21", version: "2.3.0", baseTimeframe: "4h",
  entry: { any: [{ left: { ind: "rsi", period: 21, tf: "4h" }, op: "crossesAbove", right: 40 }, { left: { price: "close" }, op: ">", right: 25 }] },
  shortEntry: { all: [{ left: { ind: "rsi", period: 21, tf: "4h" }, op: "crossesBelow", right: 60 }] },
  exit: { all: [{ left: { ind: "rsi", period: 21, tf: "4h" }, op: ">=", right: 80 }] },
  stops: { stopLoss: { type: "percent", pct: 4 }, takeProfit: { type: "rMultiple", r: 3 }, trailing: { type: "percent", pct: 4 }, maxHoldBars: 48 },
  sizing: { type: "riskPct", pct: 0.5 },
});
const second = StrategySchema.parse({ schema: "strategy/v1", name: "Test input: second EMA 55", version: "1.0.0", baseTimeframe: "15m",
  entry: { all: [{ left: { price: "close" }, op: "crossesAbove", right: { ind: "ema", period: 55, tf: "15m" } }] },
  shortEntry: null, exit: { all: [{ left: { ind: "rsi", period: 9, tf: "15m" }, op: ">", right: 70 }] },
  stops: { stopLoss: { type: "atr", tf: "15m", period: 10, mult: 3.5 }, takeProfit: { type: "rMultiple", r: 4 }, trailing: null, maxHoldBars: 24 },
  sizing: { type: "riskPct", pct: 0.75 } });

async function open(page: Page): Promise<void> {
  await page.goto("/strategies/new", { waitUntil: "domcontentloaded" });
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue("EMA and RSI setup", { timeout: 120_000 });
  await page.getByRole("button", { name: "Show all settings" }).click();
  await page.getByText("Import, export or edit JSON", { exact: true }).click();
}
async function apply(page: Page, strategy: Strategy): Promise<void> {
  await page.getByLabel("Strategy JSON (maximum 32 KB)").fill(JSON.stringify(strategy));
  await page.getByRole("button", { name: "Apply JSON to visual builder", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: /JSON applied to the visual builder|Valid strategy imported, partially editable/ })).toBeVisible();
}
async function document(page: Page): Promise<Strategy> {
  return StrategySchema.parse(JSON.parse(await page.getByLabel("Strategy JSON (maximum 32 KB)").inputValue()));
}

function withoutNullDefaults(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(withoutNullDefaults);
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).filter(([, child]) => child !== null).map(([key, child]) => [key, withoutNullDefaults(child)]));
  return value;
}

test("explicit JSON application replaces every supported field, stays bidirectional and survives save/reload", async ({ page, audit }) => {
  // #given initial defaults, with independent builder-only metadata
  await open(page);
  await page.getByLabel("Description (optional)").fill("Test description retained outside rule JSON");
  await page.getByLabel("Initial capital (USD)").fill("12500");
  await page.getByLabel("Trading fee per side (bps)").fill("35");
  await page.getByLabel("Base slippage per side (bps)").fill("8");
  await page.getByLabel("Maximum open positions").fill("2");
  await page.getByLabel("Historical period", { exact: true }).selectOption("3");
  const entry = page.getByRole("region", { name: "Entry conditions", exact: true });
  // #when applying a substantially different strategy, without any save request
  let writes = 0;
  page.on("request", (request) => { if (new URL(request.url()).pathname.startsWith("/api/") && request.method() === "POST") writes += 1; });
  await apply(page, first);
  // #then every relevant selector and number reflects canonical rules
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(first.name);
  await expect(page.getByLabel("Execution timeframe")).toHaveValue("4h");
  await expect(page.getByLabel("Direction", { exact: true })).toHaveValue("both");
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("21");
  await expect(page.getByLabel("EMA period", { exact: true })).toHaveCount(0);
  await expect(page.getByLabel("Entry conditions logic", { exact: true })).toHaveValue("any");
  await expect(entry.getByLabel("Comparison", { exact: true }).first()).toHaveValue("crossesAbove");
  await expect(entry.getByLabel("Threshold value").first()).toHaveValue("40");
  await expect(page.getByLabel("Stop-loss type")).toHaveValue("percent");
  await expect(page.getByLabel("Stop distance (%)")).toHaveValue("4");
  await expect(page.getByLabel("Take profit (R multiple)")).toHaveValue("3");
  await expect(page.getByLabel("Maximum holding candles")).toHaveValue("48");
  await expect(page.getByLabel("Risk per trade (%)")).toHaveValue("0.5");
  await expect(page.getByLabel("Enable trailing stop using the selected stop distance")).toBeChecked();
  const short = page.getByRole("region", { name: "Short entry conditions", exact: true });
  const exit = page.getByRole("region", { name: "Exit conditions", exact: true });
  await expect(short.getByLabel("Comparison", { exact: true })).toHaveValue("crossesBelow");
  await expect(short.getByLabel("Threshold value")).toHaveValue("60");
  await expect(exit.getByLabel("Comparison", { exact: true })).toHaveValue(">=");
  await expect(exit.getByLabel("Threshold value")).toHaveValue("80");
  await expect(page.getByLabel("Exit conditions logic", { exact: true })).toHaveValue("all");
  expect(await document(page)).toEqual(first);
  expect(writes).toBe(0);

  // #when changing registry parameters, group logic, thresholds and condition order
  await page.getByLabel("RSI period", { exact: true }).fill("22");
  await page.getByRole("button", { name: "Undo edit", exact: true }).click();
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("21");
  await page.getByRole("button", { name: "Redo edit", exact: true }).click();
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("22");
  await entry.getByLabel("Threshold value").first().fill("41");
  await page.getByLabel("Entry conditions logic", { exact: true }).selectOption("all");
  await entry.getByRole("button", { name: "Move up", exact: true }).nth(1).click();
  // #then the same JSON follows each visual edit, and unrelated short/exit thresholds stay intact
  const edited = await document(page);
  expect(edited.entry.all?.map((rule) => rule.right)).toEqual([25, 41]);
  expect(edited.shortEntry?.all?.[0]?.right).toBe(60);
  expect(edited.exit?.all?.[0]?.left).toMatchObject({ ind: "rsi", period: 22 });
  await entry.getByRole("button", { name: "Add condition", exact: true }).click();
  await entry.getByLabel("Threshold value").last().fill("99");
  await entry.getByLabel("Enabled", { exact: true }).last().uncheck();
  expect((await document(page)).entry.all).toHaveLength(2);
  await entry.getByRole("button", { name: "Remove condition", exact: true }).last().click();

  // #when applying a second document
  await apply(page, second);
  // #then no previous rule, study, timeframe or stop survives
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(second.name);
  await expect(page.getByLabel("Execution timeframe")).toHaveValue("15m");
  await expect(page.getByLabel("Direction", { exact: true })).toHaveValue("long");
  await expect(page.getByRole("region", { name: "Short entry conditions", exact: true })).toHaveCount(0);
  await expect(page.getByLabel("EMA period", { exact: true })).toHaveValue("55");
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("9");
  await expect(page.getByLabel("ATR period", { exact: true })).toHaveValue("10");
  await expect(page.getByLabel("ATR multiplier", { exact: true })).toHaveValue("3.5");
  await expect(page.getByLabel("ATR for stop", { exact: true })).not.toHaveValue("");
  await expect(page.getByLabel("Enable trailing stop using the selected stop distance")).not.toBeChecked();
  expect(await document(page)).toEqual(second);
  await expect(page.getByLabel("Description (optional)")).toHaveValue("Test description retained outside rule JSON");
  await expect(page.getByLabel("Initial capital (USD)")).toHaveValue("12500");
  await expect(page.getByLabel("Trading fee per side (bps)")).toHaveValue("35");
  await expect(page.getByLabel("Base slippage per side (bps)")).toHaveValue("8");
  await expect(page.getByLabel("Maximum open positions")).toHaveValue("2");
  await expect(page.getByLabel("Historical period", { exact: true })).toHaveValue("3");
  await expect(exit.getByLabel("Threshold value")).toHaveValue("70");
  await expect(exit.getByLabel("Comparison", { exact: true })).toHaveValue(">");

  // #when malformed JSON remains unapplied and a visual edit happens
  await page.getByLabel("Strategy JSON (maximum 32 KB)").fill("{invalid");
  await page.getByRole("button", { name: "Apply JSON to visual builder", exact: true }).click();
  await expect(page.locator("#import-error")).toContainText("Invalid JSON");
  await page.getByLabel("Risk per trade (%)").fill("0.6");
  // #then the text is preserved and cannot be mistaken for saved/executable rules
  await expect(page.getByLabel("Strategy JSON (maximum 32 KB)")).toHaveValue("{invalid");
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Save strategy", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Undo edit", exact: true })).toBeDisabled();
  await expect(page.getByLabel("Strategy JSON (maximum 32 KB)")).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByLabel("Strategy JSON (maximum 32 KB)")).toHaveAttribute("aria-describedby", "import-status import-error");
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(second.name);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Discard JSON draft", exact: true }).click();
  expect((await document(page)).sizing).toEqual({ type: "riskPct", pct: 0.6 });
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  await page.reload();
  await page.getByRole("button", { name: "Show all settings" }).click();
  await expect(page.getByLabel("EMA period", { exact: true })).toHaveValue("55");
  await expect(page.getByLabel("Risk per trade (%)")).toHaveValue("0.6");
  await expect(page.getByLabel("Description (optional)")).toHaveValue("Test description retained outside rule JSON");
  await audit.noFatalBoundary();
});

test("unknown keys, invalid groups and invalid versions never partially apply", async ({ page, audit }) => {
  // #given the real editor
  await open(page);
  const original = await document(page);
  // #when each unsupported or invalid input is applied
  const cases: { input: unknown; message: string }[] = [
    { input: { ...first, unknown: true }, message: "Unrecognized key" },
    { input: { ...first, schema: "strategy/v2" }, message: "Unsupported schema version" },
    { input: { ...first, entry: { all: [] } }, message: "at least one condition" },
    { input: { ...first, sizing: { type: "riskPct", pct: -1 } }, message: "sizing.pct" },
  ];
  for (const item of cases) {
    await page.getByLabel("Strategy JSON (maximum 32 KB)").fill(JSON.stringify(item.input));
    await page.getByRole("button", { name: "Apply JSON to visual builder", exact: true }).click();
    // #then the old active strategy remains and the draft and error are visible
    await expect(page.locator("#import-error")).toContainText(item.message);
    await expect(page.getByLabel("Strategy name (required)")).toHaveValue(original.name);
    await expect(page.getByLabel("Execution timeframe")).toHaveValue(original.baseTimeframe);
  }
  await page.getByLabel("Strategy JSON (maximum 32 KB)").fill("");
  await page.getByRole("button", { name: "Apply JSON to visual builder", exact: true }).click();
  await expect(page.locator("#import-error")).toContainText("JSON is empty");
  await audit.noFatalBoundary();
});

test("a supported document round-trips through a fresh real editor", async ({ page }) => {
  // #given
  await open(page);
  await apply(page, first);
  await page.getByLabel("RSI period", { exact: true }).fill("23");
  await page.getByLabel("Risk per trade (%)").fill("0.8");
  const serialised = await document(page);
  // #when
  await open(page);
  await apply(page, serialised);
  // #then
  expect(await document(page)).toEqual(serialised);
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("23");
  await expect(page.getByLabel("Risk per trade (%)")).toHaveValue("0.8");
});

test("saved visual metadata cannot silently overwrite a different saved document", async ({ page }) => {
  // #given a real saved draft, with a controlled mismatched read response
  await open(page);
  const response = page.waitForResponse((candidate) => new URL(candidate.url()).pathname === "/api/strategies" && candidate.request().method() === "POST");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  const stored = await (await response).json() as { strategy: { id: string; document: Strategy } };
  await expect(page).toHaveURL(/edit=/);
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeEnabled();
  await page.route(`**/api/strategies/${stored.strategy.id}`, async (route) => {
    const original = await route.fetch();
    const payload = await original.json() as { strategy: { document: Strategy; builder: Record<string, unknown> } };
    payload.strategy.document = { ...payload.strategy.document, name: "Test input: authoritative saved name" };
    delete payload.strategy.builder.preserves_document;
    await route.fulfill({ response: original, json: payload });
  });
  // #when the editor reopens stale builder metadata
  await page.reload();
  // #then fail closed rather than presenting the stale form as the saved document
  await expect(page.getByRole("heading", { name: "Strategy unavailable", exact: true })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Saved visual settings disagree" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Open original strategy in Lab", exact: true })).toBeVisible();
});

test("the supplied Hybrid v2 imports without crashing and RSI edits preserve nested exit groups through export and save/reopen", async ({ page, audit }) => {
  // #given the exact user-supplied document, not a simplified visual replacement
  const source = JSON.parse(await readFile(path.resolve("../fixtures/strategies/hybrid-trend-momentum-v2.json"), "utf8")) as unknown;
  const original = StrategySchema.parse(source);
  await open(page);
  // #when applying an engine-valid document with a partially editable exit tree
  await apply(page, original);
  // #then supported fields update and validity is not confused with visual capability
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(original.name);
  await expect(page.getByLabel("Execution timeframe")).toHaveValue("15m");
  await expect(page.getByLabel("Direction", { exact: true })).toHaveValue("both");
  await expect(page.getByLabel("Risk per trade (%)")).toHaveValue("1");
  await expect(page.getByLabel("ATR multiplier", { exact: true })).toHaveValue("2");
  await expect(page.getByLabel("Take profit (R multiple)")).toHaveValue("3");
  await expect(page.getByLabel("Maximum holding candles")).toHaveValue("96");
  await expect(page.getByRole("region", { name: "Entry conditions", exact: true }).getByLabel("Comparison", { exact: true })).toHaveCount(8);
  await expect(page.getByRole("region", { name: "Short entry conditions", exact: true }).getByLabel("Comparison", { exact: true })).toHaveCount(8);
  await expect(page.getByText("exit.any[0]: nested ALL group is preserved; edit its structure in JSON.", { exact: true })).toBeVisible();
  await expect(page.getByText("exit.any[1]: nested ALL group is preserved; edit its structure in JSON.", { exact: true })).toBeVisible();
  const preserved = page.getByLabel("Exit conditions preserved JSON", { exact: true });
  expect(JSON.parse(await preserved.innerText())).toEqual(original.exit);
  await expect(page.getByRole("region", { name: "Exit conditions", exact: true }).getByLabel("Comparison", { exact: true })).toHaveCount(0);
  expect(await document(page)).toEqual(original);

  // #when RSI changes from 14 to 21 through the real parameter control
  await page.getByLabel("RSI period", { exact: true }).fill("21");
  const expected = JSON.parse(JSON.stringify(original), (_key, value: unknown) => {
    if (value && typeof value === "object" && "ind" in value && value.ind === "rsi") return { ...value, period: 21 };
    return value;
  }) as unknown;
  // #then no unrelated threshold, operand, group, stop or timeframe changes
  expect(withoutNullDefaults(await document(page))).toEqual(withoutNullDefaults(expected));
  expect(JSON.parse(await preserved.innerText())).toEqual(StrategySchema.parse(expected).exit);
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export strategy JSON", exact: true }).click();
  const download = await downloadEvent;
  expect(JSON.parse(await readFile((await download.path())!, "utf8"))).toEqual(expected);
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  await page.reload();
  await page.getByRole("button", { name: "Show all settings" }).click();
  await expect(page.getByLabel("RSI period", { exact: true })).toHaveValue("21");
  await page.getByText("Import, export or edit JSON", { exact: true }).click();
  expect(withoutNullDefaults(await document(page))).toEqual(withoutNullDefaults(expected));
  await expect(page.getByText("exit.any[0]: nested ALL group is preserved; edit its structure in JSON.", { exact: true })).toBeVisible();
  await audit.noFatalBoundary();
});

test("changing execution timeframe keeps subsequent RSI edits synchronised", async ({ page }) => {
  // #given a native-timeframe strategy
  await open(page);
  await apply(page, first);
  // #when changing execution then editing the projected study
  await page.getByLabel("Execution timeframe").selectOption("1h");
  await page.getByLabel("RSI period", { exact: true }).fill("23");
  // #then every matching reference follows both changes, including the short signal
  const actual = await document(page);
  expect([actual.baseTimeframe, actual.entry.any?.[0]?.left, actual.shortEntry?.all?.[0]?.left, actual.exit?.all?.[0]?.left])
    .toEqual(["1h", { ind: "rsi", tf: "1h", period: 23 }, { ind: "rsi", tf: "1h", period: 23 }, { ind: "rsi", tf: "1h", period: 23 }]);
});

test("valid imported sizing outside the visual profile survives saving and reopening", async ({ page }) => {
  // #given engine-valid sizing that is intentionally read-only in the visual risk profile
  const source = JSON.parse(await readFile(path.resolve("../fixtures/strategies/hybrid-trend-momentum-v2.json"), "utf8")) as Record<string, unknown>;
  const strategy = StrategySchema.parse({ ...source, sizing: { type: "riskPct", pct: 3 } });
  await open(page);
  await apply(page, strategy);
  // #when saving the full projection payload and reopening it
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  await page.reload();
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(strategy.name);
  await page.getByText("Import, export or edit JSON", { exact: true }).click();
  // #then it remains valid and preserved, not misclassified as a corrupt legacy builder
  expect(withoutNullDefaults(await document(page))).toEqual(withoutNullDefaults(strategy));
  await expect(page.getByLabel("Risk per trade (%)")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Strategy unavailable", exact: true })).toHaveCount(0);
  const savedId = new URL(page.url()).searchParams.get("edit")!;
  await page.goto(`/lab?strategy=${encodeURIComponent(savedId)}`);
  await expect(page.getByRole("combobox", { name: /^Saved strategy/ })).toHaveValue(savedId);
  await expect(page.locator("#strategy-selection")).toContainText("Risk limit per trade");
  await expect(page.locator("#strategy-selection")).toContainText("3%");
  await page.getByText("Complete saved rules", { exact: true }).click();
  expect(withoutNullDefaults(JSON.parse(await page.getByLabel("Complete saved strategy document").innerText()))).toEqual(withoutNullDefaults(strategy));
  await expect(page.locator("#strategy-selection")).not.toContainText("legacy");
  await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
});
