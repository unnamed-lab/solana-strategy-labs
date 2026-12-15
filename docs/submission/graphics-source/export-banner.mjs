// Export the README banner card to PNG.
// Run from the repo root:  node docs/submission/graphics-source/export-banner.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const src = path.join(here, 'banner.html');
const outDir = path.resolve(here, '../graphics');
fs.mkdirSync(outDir, { recursive: true });

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 1600, height: 640 }, deviceScaleFactor: 1 });
await page.goto('file:///' + src.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await page.waitForTimeout(600);

const card = page.locator('.banner');
const count = await card.count();
if (count !== 1) throw new Error(`expected 1 banner, found ${count}`);

const out = path.join(outDir, 'readme-banner.png');
await card.screenshot({ path: out });
console.log('wrote', out);

await browser.close();
