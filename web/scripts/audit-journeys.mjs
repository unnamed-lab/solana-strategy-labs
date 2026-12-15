import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const BASE = process.env.BASE_URL ?? 'http://localhost:3000';
const OUT = path.resolve('../docs/audit');
const RUN = process.env.AUDIT_RUN ?? 'journeys';
const results = { date: new Date().toISOString(), checks: [], errors: [], screenshots: [], api: [] };
const browser = await chromium.launch({ channel: 'chrome' });
const context = await browser.newContext({ viewport: { width: 1672, height: 941 }, reducedMotion: 'reduce' });
const page = await context.newPage();
page.setDefaultTimeout(20000);
page.on('pageerror', e => results.errors.push({ kind: 'page', message: e.message }));
page.on('console', m => { if (m.type() === 'error') results.errors.push({ kind: 'console', message: m.text() }); });
page.on('response', r => { if (r.status() >= 400) results.errors.push({ kind: 'http', status: r.status(), path: new URL(r.url()).pathname }); });
page.on('requestfailed', r => { if (r.failure()?.errorText !== 'net::ERR_ABORTED') results.errors.push({ kind: 'network', path: new URL(r.url()).pathname, message: r.failure()?.errorText }); });

async function check(name, fn) {
  try { const evidence = await fn(); results.checks.push({ name, status: 'passed', evidence }); }
  catch (e) { results.checks.push({ name, status: 'failed or blocked', error: e.message }); }
  await writeFile(path.join(OUT, `${RUN}.json`), JSON.stringify(results, null, 2));
}
async function open(route) {
  await page.goto(`${BASE}${route}`, { waitUntil: 'domcontentloaded', timeout: 120000 });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1500);
  await page.addStyleTag({ content: 'nextjs-portal { display:none!important }' });
}
async function shot(name, state) {
  const file = `screenshots/${name}.png`;
  await page.screenshot({ path: path.join(OUT, file), fullPage: false, caret: 'initial', animations: 'disabled' });
  results.screenshots.push({ file, route: new URL(page.url()).pathname, viewport: page.viewportSize(), state });
  await writeFile(path.join(OUT, `${name}-snapshot.txt`), await page.locator('body').ariaSnapshot());
}

await mkdir(path.join(OUT, 'screenshots'), { recursive: true });
try {
  await check('Cache-only API inventory and provenance', async () => {
    for (const endpoint of ['/api/health','/api/providers/status','/api/markets/status','/api/markets/assets?kind=crypto&limit=100','/api/markets/assets?kind=stock','/api/markets/assets?kind=forex','/api/pools?include_metadata=true','/api/runs']) {
      const response = await context.request.get(`http://127.0.0.1:8000${endpoint}`);
      const body = await response.json();
      results.api.push({ endpoint, status: response.status(), keys: Object.keys(body), count: body.total ?? body.assets?.length ?? body.pools?.length ?? body.runs?.length, notice: body.notice, cache_only: body.cache_only, provider: body.provider, providers: body.providers, connectivity: body.connectivity, runs: body.runs?.map(r => ({ id: r.id, status: r.status, anchored: r.anchored })) });
    }
    return 'Only localhost cache reads; provider credentials and candle payloads not retained.';
  });
  await check('Market default chart, missing volume, interval switching and search', async () => {
    await open('/lab');
    await page.getByTestId('market-close').waitFor();
    await page.locator('[data-testid="market-browser"] canvas').first().waitFor();
    assert.match(await page.getByTestId('market-browser').innerText(), /BTC\/USD/);
    await shot('lab-settled-1672', 'BTC default, hydrated cached daily chart');
    await page.getByRole('radio', { name: '1h', exact: true }).check();
    await page.waitForTimeout(700);
    await shot('market-hourly', 'Hourly selection: cached history or honest missing state');
    await page.getByRole('radio', { name: 'D', exact: true }).check();
    await page.getByRole('searchbox', { name: 'Search symbol or pair' }).fill('zzzz-no-such-audit-symbol');
    await page.getByText('No matching instruments', { exact: true }).waitFor();
    await shot('market-empty-search', 'No search matches; selected chart may be retained');
    await page.getByRole('searchbox', { name: 'Search symbol or pair' }).fill('');
    await page.getByRole('radio', { name: 'Global stocks', exact: true }).check();
    await page.waitForTimeout(800);
    await shot('market-stocks', 'Stock catalogue availability');
    await page.getByRole('radio', { name: 'Forex pairs', exact: true }).check();
    await page.waitForTimeout(800);
    await shot('market-forex', 'Forex catalogue availability');
    return 'BTC/USD selected separately from pool strategy; search, daily/hourly, stock and forex controls exercised.';
  });
  await check('Solana workspace, chart intervals, indicators, zoom and pan', async () => {
    await open('/lab');
    const disclosure = page.locator('details').filter({ has: page.locator('summary').filter({ hasText: 'Solana pool strategy lab' }) }).first();
    await disclosure.locator(':scope > summary').click();
    await page.getByRole('heading', { name: 'Strategy Lab', exact: true }).scrollIntoViewIfNeeded();
    const chart = page.locator('[aria-label^="Candlestick price chart"]').last();
    await chart.locator('canvas').first().waitFor();
    await shot('lab-workspace-1672', 'Expanded pool workspace with stored run and current ticket');
    await page.getByRole('button', { name: 'Indicators', exact: true }).click();
    await page.getByLabel('Add a study indicator').selectOption('rsi');
    await page.keyboard.press('Escape');
    const intervals = [];
    for (const interval of ['15m','1h','4h','1d','15m']) {
      await page.getByRole('button', { name: 'Chart timeframe', exact: true }).click();
      await page.getByRole('group', { name: 'Chart timeframe options' }).getByRole('button', { name: interval, exact: true }).click();
      await page.waitForTimeout(600);
      intervals.push({ interval, visibleCanvases: await chart.locator('canvas:visible').count() });
    }
    await chart.focus();
    await page.keyboard.press('ArrowLeft');
    const box = await chart.boundingBox();
    if (box) { await page.mouse.move(box.x + box.width / 2, box.y + 100); await page.mouse.wheel(0,-500); await page.mouse.wheel(0,800); await page.mouse.down(); await page.mouse.move(box.x + box.width / 2 + 150,box.y + 100,{steps:8}); await page.mouse.up(); }
    await page.getByRole('heading', { name: 'Strategy Lab', exact: true }).scrollIntoViewIfNeeded();
    await shot('lab-indicators-1672', 'RSI study and pool chart after repeated interval switches');
    return intervals;
  });
  await check('Risk ticket spot constraints and high leverage warning', async () => {
    const ticket = page.locator('aside').filter({ has: page.getByRole('heading', { name: 'Strategy ticket', exact: true }) });
    await ticket.getByRole('button', { name: 'Spot', exact: true }).click();
    assert.match(await ticket.innerText(), /Spot is 1× and long only/);
    await ticket.getByRole('button', { name: 'Margin', exact: true }).click();
    await ticket.getByLabel('Leverage', { exact: true }).selectOption('20');
    assert.match(await ticket.innerText(), /single-digit adverse move/);
    await shot('lab-high-leverage', '20x warning; no live execution controls');
    await ticket.getByLabel('Leverage', { exact: true }).selectOption('3');
    return 'Spot locks 1x/long; 20x warning shown; reset to 3x. No run submitted to user cache in this check.';
  });
  await check('Runs rail, comparison, export and replay availability', async () => {
    await open('/runs');
    await page.locator('tbody tr').first().click();
    await page.getByRole('button', { name: 'Close run detail', exact: true }).waitFor();
    await shot('runs-selected-1672', 'Selected run in right rail');
    await page.getByRole('tab', { name: 'Comparison', exact: true }).click();
    await shot('runs-comparison', 'Actual comparison disclosure and assumption fields');
    await page.getByRole('button', { name: 'New run', exact: true }).click();
    const dialog = page.getByRole('dialog', { name: 'New run', exact: true });
    await dialog.waitFor();
    await shot('runs-new-dialog', 'New-run fields, without submitting');
    await page.keyboard.press('Escape');
    assert.equal(await dialog.isVisible(), false);
    return 'Rail and modal exercised; create not submitted; download checked separately.';
  });
  await check('Report JSON and summary CSV are real, correctly scoped downloads', async () => {
    await open('/reports');
    await page.getByRole('button', { name: 'Export report', exact: true }).click();
    await shot('reports-export-dialog', 'Available export formats; PDF explicitly unavailable');
    const dialog = page.getByRole('dialog', { name: 'Export report', exact: true });
    const [download] = await Promise.all([page.waitForEvent('download'),dialog.getByRole('button', { name: /Selected run JSON/ }).click()]);
    const filename = download.suggestedFilename();
    const body = JSON.parse(await readFile(await download.path(), 'utf8'));
    assert.ok(body.run_id || body.result?.run_id || body.manifest);
    await page.getByRole('button', { name: 'Export report', exact: true }).click();
    const [csv] = await Promise.all([page.waitForEvent('download'),page.getByRole('dialog').getByRole('button', { name: /Runs summary CSV/ }).click()]);
    const text = await readFile(await csv.path(), 'utf8');
    assert.match(text, /run_id/);
    return { jsonFilename: filename, jsonKeys: Object.keys(body), csvFilename: csv.suggestedFilename(), csvRows: text.split('\n').length, csvHeader: text.split('\n')[0], note: 'Downloads parsed in browser temporary directory, no market-data export copied into repository.' };
  });
  await check('Create, edit and refresh private saved strategy', async () => {
    await open('/strategies');
    await page.getByText('No saved drafts yet', { exact: true }).waitFor();
    await page.getByRole('button', { name: 'New strategy', exact: true }).click();
    await page.getByRole('textbox', { name: /Strategy name/ }).fill('Audit draft 2026-12-09 (test only)');
    await shot('strategy-create-dialog', 'Named private guest draft creation form');
    await page.getByRole('button', { name: 'Create strategy', exact: true }).click();
    await page.waitForURL(/strategy=/);
    const editor = page.getByLabel('Strategy JSON', { exact: true });
    await editor.waitFor();
    const document = JSON.parse(await editor.inputValue());
    document.name = 'Audit draft edited 2026-12-09 (test only)';
    await editor.fill(JSON.stringify(document, null, 2));
    await page.getByRole('button', { name: 'Save draft', exact: true }).click();
    await page.getByText(/Saved revision/).waitFor();
    await shot('strategy-editor-saved', 'JSON editor, saved revision and effective assumptions');
    const url = page.url();
    await page.reload({ waitUntil: 'domcontentloaded' });
    await editor.waitFor();
    assert.equal(JSON.parse(await editor.inputValue()).name, document.name);
    return { persistedAfterReload: true, route: new URL(url).pathname, note: 'One explicitly labelled test-only guest draft added; no prior data changed.' };
  });
  await check('Universe filters and empty-state handling', async () => {
    await open('/universe');
    await page.getByRole('searchbox').fill('zzzz-no-such-pool');
    await shot('universe-empty-search', 'No matching cached pools');
    assert.match(await page.locator('main').innerText(), /no pool|no match|0 of/i);
    await page.getByRole('searchbox').fill('');
    await page.getByRole('button', { name: 'Dead pools', exact: true }).click();
    await shot('universe-dead-filter', 'Dead-pool filter on current frozen universe');
    return 'Search and dead-pool filter exercised. Latest universe contains no dead pools, not proof no stopped pools exist in catalogue.';
  });
  await check('Settings persist, sidebar collapse and mobile drawer', async () => {
    await open('/settings');
    await page.getByRole('button', { name: 'Rename', exact: true }).click();
    await shot('settings-rename', 'Workspace rename control');
    await page.keyboard.press('Escape');
    await open('/runs');
    await page.getByRole('button', { name: 'Collapse the sidebar', exact: true }).click();
    await shot('runs-sidebar-collapsed', 'Collapsed navigation');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator('tbody tr').first().click();
    await page.locator('dialog[open]').waitFor();
    await shot('runs-mobile-drawer', '390px run details drawer');
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('dialog[open]').count(),0);
    return 'Rename opened, sidebar collapsed, mobile run drawer opened and Escape closed; persistence not claimed from opening alone.';
  });
} finally {
  await writeFile(path.join(OUT, `${RUN}.json`), JSON.stringify(results, null, 2));
  await context.close();
  await browser.close();
}
console.log(JSON.stringify(results.checks, null, 2));
