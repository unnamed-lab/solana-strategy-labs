import { readFile, writeFile } from "node:fs/promises";
import type { Page } from "playwright/test";

import { LabRunResponseSchema } from "@/lib/api/browser";
import { DatasetPreviewSchema, type DatasetPreview } from "@/lib/contract/dataset";
import { ResearchPoolsSchema } from "@/lib/contract/research";
import { RunEnvelopeSchema } from "@/lib/contract/result";
import { formatPrice, formatShortTimestamp, humanise } from "@/lib/format";

import { expect, type Audit } from "./fixtures";

export async function navigate(page: Page, name: string, route: string): Promise<void> {
  await page.getByRole("link", { name, exact: true }).filter({ visible: true }).first().click();
  await expect(page).toHaveURL(new RegExp(`${route}(?:\\?|$)`), { timeout: 60_000 });
  await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
}

/** Catalogue rank does not establish that a pool has native execution history. */
export async function selectHourlyMarket(page: Page, requireFourHour = false): Promise<string> {
  const response = await page.request.get("/api/research/pools?timeframe=1h&verified_only=true&min_candles=102");
  expect(response.ok()).toBe(true);
  const { pools } = ResearchPoolsSchema.parse(await response.json());
  const pool = pools.find(({ research }) => research.provider === "coingecko" &&
    (!requireFourHour || research.available_timeframes.some(row =>
      row.timeframe === "4h" && row.source === "coingecko" && row.candle_count >= 60)));
  if (!pool) throw new Error("The sandbox needs a verified hourly market with the requested intervals.");
  const selector = page.getByLabel("Specific Solana pool (required)");
  await page.getByLabel("Search cached Solana pairs, addresses or DEXes", { exact: true }).fill(pool.address);
  await expect(selector.locator("option")).toHaveCount(2);
  await selector.selectOption(pool.pool_id);
  await expect(page.getByLabel("Execution timeframe").locator('option[value="1h"]:enabled')).toHaveCount(1);
  if (requireFourHour) await expect(page.getByLabel("Execution timeframe").locator('option[value="4h"]:enabled')).toHaveCount(1);
  return pool.pool_id;
}

export async function openBuilder(page: Page): Promise<void> {
  await page.goto("/lab", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Strategy Lab", exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Create strategy", exact: true }).last().click();
  await expect(page.getByRole("heading", { name: "New strategy", exact: true })).toBeVisible();
  await expect(page.getByText("Rule configuration is valid.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Show all settings" }).click();
}

export async function configureDraft(page: Page, name: string): Promise<string> {
  const expand = page.getByRole("button", { name: "Show all settings" });
  if (await expand.isVisible()) await expand.click();
  await page.getByLabel("Strategy name (required)").fill(name);
  await page.getByLabel("Execution timeframe").selectOption("1h");
  await page.getByLabel("EMA period", { exact: true }).fill("18");
  await page.getByLabel("Initial capital (USD)").fill("12000");
  await page.getByLabel("Risk per trade (%)").fill("0.5");
  await page.getByLabel("Trading fee per side (bps)").fill("35");
  await page.getByLabel("Base slippage per side (bps)").fill("7");
  await page.getByRole("combobox", { name: "Comparison", exact: true }).first().selectOption("crossesAbove");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page).toHaveURL(/edit=/);
  await expect(page.getByText("Draft saved. Data validation is still required before a run.", { exact: true })).toBeVisible();
  const id = new URL(page.url()).searchParams.get("edit");
  expect(id).toBeTruthy();
  return id!;
}

export async function assertDraft(page: Page, name: string): Promise<void> {
  await expect(page.getByRole("heading", { name: "Edit strategy", exact: true })).toBeVisible();
  const expand = page.getByRole("button", { name: "Show all settings" });
  if (await expand.isVisible()) await expand.click();
  await expect(page.getByLabel("Strategy name (required)")).toHaveValue(name);
  await expect(page.getByLabel("EMA period", { exact: true })).toHaveValue("18");
  await expect(page.getByLabel("Initial capital (USD)")).toHaveValue("12000");
  await expect(page.getByLabel("Risk per trade (%)")).toHaveValue("0.5");
  await expect(page.getByLabel("Trading fee per side (bps)")).toHaveValue("35");
  await expect(page.getByLabel("Base slippage per side (bps)")).toHaveValue("7");
}

export function verifyCandles(preview: DatasetPreview, poolId: string): void {
  const data = preview.dataset;
  expect(data.pool_id).toBe(poolId);
  expect(data.network).toBe("solana");
  expect(data.timeframe).toBe("1h");
  expect(data.provider).toBe("coingecko");
  expect(data.coverage_complete).toBe(true);
  expect(data.actual_start).toBe(data.requested_start);
  expect(data.actual_end).toBe(data.requested_end);
  expect(data.candle_count).toBe(preview.candles.length);
  expect(data.candle_count).toBeGreaterThanOrEqual(60);
  let previous = -1;
  for (const candle of preview.candles) {
    expect(candle.ts).toBeGreaterThan(previous);
    expect(candle.ts % 3600).toBe(0);
    expect(candle.ts).toBeGreaterThanOrEqual(data.requested_start);
    expect(candle.ts + 3600).toBeLessThanOrEqual(data.requested_end);
    expect(candle.l).toBeLessThanOrEqual(Math.min(candle.o, candle.c));
    expect(candle.h).toBeGreaterThanOrEqual(Math.max(candle.o, candle.c));
    previous = candle.ts;
  }
}

export async function productJourney(page: Page, audit: Audit): Promise<void> {
  await audit.stage("01-homepage", async () => {
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Test your strategy before you risk capital.", exact: true })).toBeVisible();
    await expect(page.getByText("Simulation only. No live orders.", { exact: true })).toBeVisible();
    await audit.noFatalBoundary();
    await audit.shot("01-homepage-marketing");
    await page.locator(".m-hero").getByRole("link", { name: "Open Strategy Lab", exact: true }).click();
    await expect(page).toHaveURL(/\/lab$/);
    await expect(page.getByRole("heading", { name: "Strategy Lab", exact: true })).toBeVisible();
    await navigate(page, "Lab", "/lab");
  });
  await audit.stage("02-lab-initial-state", async () => {
    await expect(page.getByRole("heading", { name: "Select a market", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
    await expect(page.getByText("Performance figures are not shown for an unexecuted setup.", { exact: false })).toBeVisible();
    await audit.shot("02-lab-initial-state");
  });
  const name = "Playwright demo: EMA 18 and RSI (simulation only)";
  const id = await audit.stage("03-create-and-reopen-strategy", async () => {
    await page.getByRole("link", { name: "Create strategy", exact: true }).last().click();
    await expect(page.getByRole("heading", { name: "New strategy", exact: true })).toBeVisible();
    const savedId = await configureDraft(page, name);
    await page.getByRole("link", { name: "Reopen saved configuration", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Edit strategy", exact: true })).toBeVisible();
    await assertDraft(page, name);
    await audit.shot("03-strategy-builder-saved-draft");
    return savedId;
  });
  await navigate(page, "Lab", "/lab");
  await page.getByRole("combobox", { name: "Saved strategy", exact: true }).selectOption(id);
  const selected = await audit.stage("04-search-and-select-market", async () => {
    const query = process.env.E2E_MARKET_QUERY ?? "SOL";
    await page.getByLabel("Search pair, token address, pool address or DEX").fill(query);
    const search = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/research/pools" && new URL(response.url()).searchParams.get("q") === query);
    await page.getByRole("button", { name: "Search markets", exact: true }).click();
    const response = await search;
    expect(response.ok(), "Real cache search must succeed").toBe(true);
    const document = ResearchPoolsSchema.parse(await response.json());
    await expect(page.getByText(/matching pools on 1h|No eligible markets found/).first()).toBeVisible();
    const pool = document.pools.find((candidate) => candidate.research.provider === "coingecko" && candidate.research.candle_count >= 60 && candidate.research.first_ts !== null && candidate.research.last_ts !== null);
    if (!pool) {
      await audit.shot("04-no-eligible-market-blocked");
      audit.block("04-market-data", "The supported search returned no source-verified Solana pool with at least 60 native hourly candles. No alternate or synthetic pool was substituted.");
      return null;
    }
    const row = page.locator("#market-selection li").filter({ hasText: pool.address });
    await expect(row).toHaveCount(1);
    await row.getByRole("button", { name: "Select pool", exact: true }).click();
    await expect(row.getByRole("button", { name: "Selected", exact: true })).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Continue to strategy" }).click();
    await page.getByRole("button", { name: "Continue to history" }).click();
    await page.getByRole("button", { name: "Use this pool\u2019s verified range", exact: true }).click();
    const validation = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/dataset");
    await page.getByRole("button", { name: "Validate historical data", exact: true }).click();
    const history = await validation;
    if (!history.ok()) {
      await expect(page.getByRole("alert")).toBeVisible();
      await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
      await audit.shot("04-history-request-blocked");
      audit.block("04-market-data", `History validation returned HTTP ${history.status()}. See historical-data event and visible alert; no run submitted.`);
      return null;
    }
    const preview = DatasetPreviewSchema.parse(await history.json());
    await expect(page.getByRole("heading", { name: "Dataset evidence", exact: true })).toBeVisible();
    const data = preview.dataset;
    if (!data.coverage_complete || data.actual_start !== data.requested_start || data.actual_end !== data.requested_end || data.provider !== "coingecko" || data.candle_count < 60) {
      await expect(page.getByRole("button", { name: "Run backtest", exact: true })).toBeDisabled();
      await audit.shot("04-insufficient-history-blocked");
      audit.block("04-market-data", `Requested ${data.requested_start}..${data.requested_end}; actual ${data.actual_start}..${data.actual_end}; ${data.candle_count} candles; provider ${data.provider}; coverage complete ${data.coverage_complete}. ${data.warnings.join(" ")}`);
      return null;
    }
    verifyCandles(preview, pool.pool_id);
    await page.getByText("Pool and token identity", { exact: true }).click();
    await expect(page.locator("main")).toContainText(pool.address);
    await audit.shot("04-market-data-readiness");
    return { pool, preview };
  });
  if (!selected) {
    for (const step of ["05-backtest", "06-result", "07-trades", "08-report-consistency"]) audit.block(step, "Depends on eligible, verified real history. Not executed.");
    await independentPages(page, audit);
    return;
  }
  const run = await audit.stage("05-configure-and-run-backtest", async () => {
    await page.getByRole("button", { name: "Review backtest", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Backtest ready", exact: true })).toBeVisible();
    await page.locator("#run-readiness").scrollIntoViewIfNeeded();
    await audit.shot("05-backtest-configuration");
    const terminal = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/runs" && response.request().method() === "POST", { timeout: 180_000 });
    await page.getByRole("button", { name: "Run backtest", exact: true }).click();
    const response = await terminal;
    if (!response.ok()) {
      await expect(page.getByRole("alert").filter({ hasText: "Backtest failed" })).toBeVisible();
      await audit.shot("06-backtest-failed");
      audit.block("05-backtest", `Run refused with HTTP ${response.status()}; error retained in UI. No successful metrics claimed.`);
      return null;
    }
    const body = LabRunResponseSchema.parse(await response.json());
    expect(body.mode).toBe("live");
    expect(body.run.run_id).toMatch(/^run_/);
    expect(body.run.manifest.base_timeframe).toBe("1h");
    expect(body.run.manifest.allocation.pool_ids).toEqual([selected.pool.pool_id]);
    expect(body.run.manifest.initial_equity_usd).toBe(12000);
    expect(body.run.manifest.cost_model.fee_bps).toBe(35);
    expect(body.run.manifest.cost_model.base_slippage_bps).toBe(7);
    const executedStrategy: unknown = JSON.parse(body.run.manifest.strategy);
    expect(executedStrategy).toMatchObject({ name, baseTimeframe: "1h", entry: { all: [{ left: { price: "close" }, op: "crossesAbove", right: { ind: "ema", period: 18 } }] }, sizing: { type: "riskPct", pct: 0.5 } });
    expect(Object.values(body.run.manifest.validation.datasets ?? {})[0]?.fingerprint).toBe(selected.preview.dataset.fingerprint);
    await expect(page.getByRole("heading", { name: "Backtest results", exact: true })).toBeVisible();
    return body.run;
  });
  if (!run) {
    for (const step of ["06-result", "07-trades", "08-report-consistency"]) audit.block(step, "Run did not complete. Not executed.");
    await independentPages(page, audit);
    return;
  }
  await audit.stage("06-result-persistence", async () => {
    await expect(page).toHaveURL(new RegExp(`run=${run.run_id}`));
    await page.reload();
    await expect(page.getByRole("heading", { name: "Backtest results", exact: true })).toBeVisible();
    await expect(page.locator("main")).toContainText(run.run_id);
    await audit.shot("06-backtest-result");
    if (run.result.trades.length === 0) await expect(page.getByRole("heading", { name: "Completed with zero trades", exact: true })).toBeVisible();
    const net = run.result.trades.reduce((sum, trade) => sum + trade.pnl_usd, 0);
    expect(run.result.metrics.final_equity_usd).toBeCloseTo(run.manifest.initial_equity_usd + net, 5);
    expect(run.result.metrics.fees_usd).toBeCloseTo(run.result.trades.reduce((sum, trade) => sum + trade.fees_usd, 0), 5);
    expect(run.result.metrics.slippage_usd).toBeCloseTo(run.result.trades.reduce((sum, trade) => sum + trade.slippage_usd, 0), 5);
  });
  await audit.stage("07-persisted-trades", async () => {
    // The completed-run route uses the shared, newest-exit-first results table.
    await page.goto(`/runs/${run.run_id}/research`);
    const ledger = page.getByRole("table", { name: "Closed trades, most recent exit first. PnL is net of fees, slippage, borrow and funding.", exact: true });
    await expect(ledger.locator("tbody tr")).toHaveCount(run.result.trades.length);
    const first = run.result.trades.slice().sort((a, b) => b.exit_ts - a.exit_ts)[0];
    if (first) {
      await expect(ledger.locator("tbody tr").first()).toContainText(formatShortTimestamp(first.entry_ts));
      await expect(ledger.locator("tbody tr").first()).toContainText(formatPrice(first.entry_price));
      await expect(ledger.locator("tbody tr").first()).toContainText(humanise(first.exit_reason));
    }
    await ledger.scrollIntoViewIfNeeded();
    await audit.shot("07-trades");
  });
  await audit.stage("08-report-consistency", async () => {
    await page.getByRole("link", { name: "Report for this run", exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`/reports\\?run=${run.run_id}`));
    await expect(page.getByLabel("Run", { exact: true })).toHaveValue(run.run_id);
    await audit.shot("08-report");
    await page.getByRole("button", { name: "Export report", exact: true }).click();
    const downloadEvent = page.waitForEvent("download");
    await page.getByRole("dialog", { name: "Export report", exact: true }).getByRole("button", { name: /Selected run JSON/ }).click();
    const download = await downloadEvent;
    const downloaded = JSON.parse(await readFile((await download.path())!, "utf8"));
    const exported = RunEnvelopeSchema.parse(downloaded);
    expect(exported.run_id).toBe(run.run_id);
    expect(exported.manifest).toEqual(run.manifest);
    expect(exported.result).toEqual(run.result);
    await writeFile(audit.info.outputPath("run-verification.json"), JSON.stringify({ runId: run.run_id, pool: selected.pool.pool_id, timeframe: run.manifest.base_timeframe,
      fingerprint: selected.preview.dataset.fingerprint, trades: run.result.trades.length, finalEquity: run.result.metrics.final_equity_usd,
      verified: ["UI persistence", "frozen ledger row count", "report export equals stored engine response", "fees and PnL reconcile"] }, null, 2));
    await page.reload();
    await expect(page.getByLabel("Run", { exact: true })).toHaveValue(run.run_id);
  });
  await independentPages(page, audit);
  await audit.noFatalBoundary();
}

async function independentPages(page: Page, audit: Audit): Promise<void> {
  for (const [name, route] of [["Runs", "/runs"], ["Reports", "/reports"], ["Settings", "/settings"]] as const) {
    await audit.stage(`independent-${name.toLowerCase()}`, async () => {
      await navigate(page, name!, route!);
      await audit.noFatalBoundary();
    });
  }
}
