import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const OUT = path.resolve('../docs/audit');
const API = 'http://127.0.0.1:8100';
const BASE = 'http://localhost:3101';
const results = { date: new Date().toISOString(), input: 'Isolated synthetic sandbox only; no provider, wallet or original database writes', checks: [] };
const browser = await chromium.launch({ channel: 'chrome' });
const context = await browser.newContext({ viewport: { width: 1672, height: 941 }, reducedMotion: 'reduce' });
const page = await context.newPage();
async function check(name, fn) {
  try { results.checks.push({ name, status: 'executed', evidence: await fn() }); }
  catch (e) { results.checks.push({ name, status: 'failed or blocked', error: e.message }); }
  await writeFile(path.join(OUT,'safety-probes.json'),JSON.stringify(results,null,2));
}
try {
  await check('Actual Lab submit to engine and stored result retrieval', async () => {
    await page.goto(`${BASE}/lab`, { waitUntil: 'domcontentloaded', timeout: 120000 });
    const disclosure = page.locator('details').filter({ has: page.locator('summary').filter({ hasText: 'Solana pool strategy lab' }) }).first();
    await disclosure.locator(':scope > summary').click();
    const heading = page.getByRole('heading', { name: 'Strategy Lab', exact: true });
    await heading.scrollIntoViewIfNeeded();
    await page.getByRole('button', { name: 'Run backtest', exact: true }).waitFor();
    await page.addStyleTag({ content: 'nextjs-portal{display:none!important}' });
    const requestPromise = page.waitForRequest(r => r.method() === 'POST' && new URL(r.url()).pathname === '/api/runs');
    const responsePromise = page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/runs');
    await page.getByRole('button', { name: 'Run backtest', exact: true }).click();
    const request = await requestPromise;
    const response = await responsePromise;
    const body = await response.json();
    await writeFile(path.join(OUT,'sandbox-lab-request.json'),JSON.stringify(request.postDataJSON(),null,2));
    if (!response.ok()) return { status: response.status(), error: body.error };
    const run = body.run;
    assert.ok(run.run_id);
    await heading.scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(OUT,'screenshots/sandbox-lab-completed.png'),fullPage:false,caret:'initial' });
    const reproduced = await context.request.post(`${API}/api/runs/${run.run_id}/reproduce`).then(r => r.json());
    const exported = await context.request.get(`${API}/api/runs/${run.run_id}/export?format=json`).then(r => r.json());
    const file = JSON.parse(exported.body);
    const other = await browser.newContext();
    const otherRun = await other.request.get(`${API}/api/runs/${run.run_id}`);
    const replay = await context.request.get(`${API}/api/runs/${run.run_id}/replay/v1`);
    await other.close();
    return { status: response.status(), runId: run.run_id, requestPoolIds: request.postDataJSON().pool_ids,
      manifestPools: run.manifest.allocation.pool_ids, baseTimeframe: run.manifest.base_timeframe,
      resultHash: run.result.result_hash, exportHashMatches: (file.result?.result_hash ?? file.result_hash) === run.result.result_hash,
      reproduction: reproduced, secondAnonymousContextCanRead: otherRun.status(), ownReplayStatus: replay.status(),
      actualTrades: run.result.trades.length, source: 'synthetic sandbox' };
  });
  await check('Chunked body limit, bounded harmless oversized JSON', async () => {
    const payload = JSON.stringify({ address: 'invalid-audit-address', padding: 'x'.repeat(270000) });
    const stream = new ReadableStream({ start(controller) { controller.enqueue(new TextEncoder().encode(payload)); controller.close(); } });
    const response = await fetch(`${API}/api/auth/nonce`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: stream, duplex: 'half' });
    const body = await response.json();
    return { bytes: payload.length, contentLengthSupplied: false, expectedStatus: 413, actualStatus: response.status, errorCode: body.error?.code, bodyCapEnforced: response.status === 413 };
  });
  await check('Security headers on actual frontend versus API', async () => {
    const result = {};
    for (const url of [`${BASE}/settings`,`${API}/api/health`]) {
      const response = await fetch(url);
      result[new URL(url).port] = Object.fromEntries(['content-security-policy','strict-transport-security','x-content-type-options','x-frame-options','referrer-policy'].map(k => [k,response.headers.get(k)]));
    }
    return result;
  });
  await check('Pool selection handoff from Universe to Lab', async () => {
    await page.goto(`${BASE}/universe`,{waitUntil:'domcontentloaded'});
    const link = page.getByRole('link',{name:/Analyze in Lab/i});
    const href = await link.getAttribute('href');
    await link.click();
    await page.getByLabel('Chart pool').waitFor();
    return { href, selected: await page.getByLabel('Chart pool').inputValue(), note:'One-pool sandbox verifies route/control execution but cannot detect first-pool fallback; source review required for multi-pool identity.' };
  });
} finally {
  await writeFile(path.join(OUT,'safety-probes.json'),JSON.stringify(results,null,2));
  await browser.close();
}
console.log(JSON.stringify(results,null,2));
