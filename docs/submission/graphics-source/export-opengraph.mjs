// Export the Open Graph card to PNG at 1200x630. Run from the repo root:
//   node docs/submission/graphics-source/export-opengraph.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const src = path.join(here, 'opengraph.html');
const outDir = path.join(root, 'web/app');
const names = ['opengraph-image.png', 'twitter-image.png'];

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
await page.goto('file:///' + src.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await page.waitForTimeout(600);

const card = page.locator('.card');
if (await card.count() !== 1) throw new Error('expected exactly one .card');
const png = await card.screenshot();

const width = png.readUInt32BE(16);
const height = png.readUInt32BE(20);
if (width !== 1200 || height !== 630) throw new Error(`expected 1200x630, got ${width}x${height}`);
if (png.length > 5 * 1024 * 1024) throw new Error(`PNG too large: ${png.length} bytes`);

for (const name of names) {
  fs.writeFileSync(path.join(outDir, name), png);
  console.log('wrote', name, `${width}x${height}`, `${(png.length / 1024).toFixed(0)}KB`);
}

await browser.close();
