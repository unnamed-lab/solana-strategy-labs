// Export the six 1600x900 landscape cards to PNG and build a contact sheet.
// Run from the repo root:  node docs/submission/graphics-source/export.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const src = path.join(here, 'index.html');
const outDir = path.resolve(here, '../graphics');
fs.mkdirSync(outDir, { recursive: true });

const names = ['01-problem','02-strategy-lab','03-coingecko-data','04-strategy-testing','05-data-quality','06-pipp-goodbye'];

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
await page.goto('file:///' + src.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await page.waitForTimeout(600);

const cards = page.locator('.card');
const count = await cards.count();
if (count !== 6) throw new Error(`expected 6 cards, found ${count}`);

for (let i = 0; i < count; i++) {
  const name = names[i];
  await cards.nth(i).screenshot({ path: path.join(outDir, `${name}.png`) });
  console.log('wrote', name + '.png');
}

// Contact sheet: 2 columns x 3 rows at 800x450 each.
const sheetPath = path.join(outDir, 'contact-sheet.html');
const imgs = names.map(n => `<img src="./${n}.png" style="width:800px;height:450px;display:block">`).join('');
fs.writeFileSync(sheetPath, `<!doctype html><body style="margin:0;background:#111;display:grid;grid-template-columns:repeat(2,800px);gap:8px;width:1612px;padding:6px">${imgs}</body>`);
const sheet = await browser.newPage({ viewport: { width: 1630, height: 1400 } });
await sheet.goto('file:///' + sheetPath.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await sheet.waitForTimeout(800);
await sheet.screenshot({ path: path.join(outDir, 'contact-sheet.png'), clip: { x: 0, y: 0, width: 1612, height: 1378 } });
fs.unlinkSync(sheetPath);
console.log('wrote contact-sheet.png');

await browser.close();
