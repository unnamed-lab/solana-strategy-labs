// Export the Pip infographic cards to PNG.
// Run from the repo root:  node docs/submission/graphics-source/export-infographics.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const src = path.join(here, 'infographics.html');
const outDir = path.resolve(here, '../graphics');
fs.mkdirSync(outDir, { recursive: true });

const names = ['infographic-how-it-works', 'infographic-contributing', 'infographic-operator-path'];

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
await page.goto('file:///' + src.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await page.waitForTimeout(600);

const cards = page.locator('.card');
const count = await cards.count();
if (count !== names.length) throw new Error(`expected ${names.length} cards, found ${count}`);

for (let i = 0; i < count; i++) {
  const name = names[i];
  await cards.nth(i).screenshot({ path: path.join(outDir, `${name}.png`) });
  console.log('wrote', name + '.png');
}

await browser.close();
