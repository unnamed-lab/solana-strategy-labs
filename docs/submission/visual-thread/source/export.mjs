// Export the eight 1080x1350 cards to PNG and build a contact sheet.
// Run from the repo root:  node docs/submission/visual-thread/source/export.mjs
// Uses the Playwright install already present in web/node_modules.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const src = path.join(here, 'index.html');
const outDir = path.resolve(here, '../assets');
fs.mkdirSync(outDir, { recursive: true });

const names = ['01-hook','02-meet','03-data','04-strategy','05-test','06-risk','07-chain','08-goodbye'];

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
await page.goto('file:///' + src.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await page.waitForTimeout(600);

const cards = page.locator('.card');
const count = await cards.count();
if (count !== 8) throw new Error(`expected 8 cards, found ${count}`);

for (let i = 0; i < count; i++) {
  const name = names[i];
  await cards.nth(i).screenshot({ path: path.join(outDir, `${name}.png`) });
  console.log('wrote', name + '.png');
}

// Contact sheet: 4 columns x 2 rows at half size. Written to a real file so
// the PNG images load under a file:// origin (setContent blocks them).
const sheetPath = path.join(outDir, 'contact-sheet.html');
const imgs = names.map(n => `<img src="./${n}.png" style="width:540px;height:675px;display:block">`).join('');
fs.writeFileSync(sheetPath, `<!doctype html><body style="margin:0;background:#111;display:grid;grid-template-columns:repeat(4,540px);gap:8px;width:2192px;padding:4px">${imgs}</body>`);
const sheet = await browser.newPage({ viewport: { width: 2200, height: 1450 } });
await sheet.goto('file:///' + sheetPath.replace(/\\/g, '/'), { waitUntil: 'networkidle' });
await sheet.waitForTimeout(800);
await sheet.screenshot({ path: path.join(outDir, 'contact-sheet.png'), clip: { x: 0, y: 0, width: 2192, height: 1366 } });
fs.unlinkSync(sheetPath);
console.log('wrote contact-sheet.png');

await browser.close();
