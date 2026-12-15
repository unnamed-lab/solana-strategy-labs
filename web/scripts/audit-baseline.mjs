import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const base = process.env.BASE_URL ?? 'http://localhost:3000';
const output = path.resolve('../docs/audit');
const browser = await chromium.launch({ channel: 'chrome' });
const evidence = { date: new Date().toISOString(), base, captures: [], errors: [] };
await mkdir(path.join(output, 'screenshots'), { recursive: true });
try {
  for (const route of ['lab', 'runs', 'strategies', 'universe', 'reports', 'settings']) {
    const context = await browser.newContext({ viewport: { width: 1672, height: 941 }, reducedMotion: 'reduce', colorScheme: 'dark' });
    const page = await context.newPage();
    page.on('pageerror', error => evidence.errors.push({ route, kind: 'page', message: error.message }));
    page.on('console', message => { if (message.type() === 'error') evidence.errors.push({ route, kind: 'console', message: message.text() }); });
    page.on('response', response => { if (response.status() >= 400) evidence.errors.push({ route, kind: 'http', status: response.status(), path: new URL(response.url()).pathname }); });
    page.on('requestfailed', request => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') evidence.errors.push({ route, kind: 'network', path: new URL(request.url()).pathname, message: request.failure()?.errorText }); });
    const response = await page.goto(`${base}/${route}`, { waitUntil: 'networkidle', timeout: 120000 });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(700);
    await page.addStyleTag({ content: 'nextjs-portal { display: none !important; }' });
    await writeFile(path.join(output, `${route}-rendered.txt`), await page.locator('body').innerText());
    await writeFile(path.join(output, `${route}-snapshot.txt`), await page.locator('body').ariaSnapshot());
    for (const width of [1672, 1440, 1024, 820, 768, 390, 320]) {
      const height = width < 500 ? 844 : width === 1672 ? 941 : 900;
      await page.setViewportSize({ width, height });
      await page.waitForTimeout(200);
      const metrics = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        headings: [...document.querySelectorAll('h1')].map(n => n.textContent),
        canvasCount: document.querySelectorAll('canvas').length,
        smallTargets: [...document.querySelectorAll('button,a,input,select,summary')].filter(n => {
          const r = n.getBoundingClientRect();
          return r.width > 0 && r.height > 0 && (r.width < 40 || r.height < 40);
        }).length,
        tokens: Object.fromEntries(['--bg','--surface','--surface-2','--text','--accent','--accent-ink','--pos','--neg'].map(t => [t, getComputedStyle(document.documentElement).getPropertyValue(t).trim()])),
      }));
      const name = `${route}-${width}.png`;
      await page.screenshot({ path: path.join(output, 'screenshots', name), fullPage: false, caret: 'initial', animations: 'disabled' });
      evidence.captures.push({ route: `/${route}`, width, height, status: response?.status(), state: 'initial, fresh browser context, current cached service', file: `screenshots/${name}`, ...metrics });
    }
    await context.close();
  }
} finally {
  await writeFile(path.join(output, 'browser-baseline.json'), JSON.stringify(evidence, null, 2));
  await browser.close();
}
console.log(JSON.stringify({ captures: evidence.captures.length, errors: evidence.errors, overflows: evidence.captures.filter(c => c.overflow > 1) }, null, 2));
