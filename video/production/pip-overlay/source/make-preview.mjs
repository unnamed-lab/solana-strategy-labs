// Build the contact sheet and a 1080p overlay-size preview from rendered frames.
// Run after render.mjs:  node video/production/pip-overlay/source/make-preview.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const framesDir = path.resolve(here, '../frames');
const outDir = path.resolve(here, '../output');
// Peak-pose frame per state (frame index at 30 fps).
const cells = [
  ['idle / listening', 'idle/frame0033.png'],
  ['confident', 'confident/frame0045.png'],
  ['curious / analysing', 'curious/frame0045.png'],
  ['questioning', 'questioning/frame0039.png'],
  ['positive reaction', 'positive/frame0018.png'],
  ['wave goodbye', 'wave_goodbye/frame0066.png']
];
const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const fileUrl = (p) => 'file:///' + p.replace(/\\/g, '/');

// Contact sheet: 3 x 2 grid on the product ground colour, with labels.
// Written to a real .html file first: setContent pages cannot load file:// images.
const cellHtml = cells.map(([label, rel]) => {
  const url = fileUrl(path.join(framesDir, rel));
  return `<figure><img src="${url}"><figcaption>${label}</figcaption></figure>`;
}).join('');
const sheetHtmlPath = path.join(outDir, 'contact-sheet.src.html');
fs.writeFileSync(sheetHtmlPath, `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#04120d;font-family:sans-serif}
.grid{display:grid;grid-template-columns:repeat(3,500px)}
figure{margin:0}img{width:470px;height:470px;display:block;margin:0 auto}
figcaption{color:#eaf2ec;font-size:26px;text-align:center;padding:10px 0 18px}
</style></head><body><div class="grid">${cellHtml}</div></body></html>`);
const page = await browser.newPage({ viewport: { width: 1500, height: 1080 }, deviceScaleFactor: 1 });
await page.goto(fileUrl(sheetHtmlPath), { waitUntil: 'networkidle' });
await page.waitForTimeout(500);
await page.screenshot({ path: path.join(outDir, 'contact-sheet.png'), fullPage: true });
fs.unlinkSync(sheetHtmlPath);
console.log('wrote contact-sheet.png');

// 1080p preview: wave-goodbye frame at demo overlay size (300 px wide, about
// 16% of frame width) over a real product screenshot, above the caption strip.
const shot = path.join(root, 'video/production/project/assets/details/workspace.png');
const wave = path.join(framesDir, 'wave_goodbye/frame0066.png');
const previewHtmlPath = path.join(outDir, 'preview-1080p.src.html');
fs.writeFileSync(previewHtmlPath, `<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#04120d}
.bg{position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover}
.pip{position:absolute;right:56px;bottom:190px;width:300px;height:300px}
.strip{position:absolute;left:0;right:0;bottom:0;height:150px;background:rgba(4,18,13,.72);display:flex;align-items:center;justify-content:center;color:#eaf2ec;font:28px sans-serif}
</style></head><body>
<img class="bg" src="${fileUrl(shot)}">
<img class="pip" src="${fileUrl(wave)}">
<div class="strip">caption strip stays clear</div>
</body></html>`);
const page2 = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await page2.goto(fileUrl(previewHtmlPath), { waitUntil: 'networkidle' });
await page2.waitForTimeout(500);
await page2.screenshot({ path: path.join(outDir, 'preview-1080p.png') });
fs.unlinkSync(previewHtmlPath);
console.log('wrote preview-1080p.png');
await browser.close();
