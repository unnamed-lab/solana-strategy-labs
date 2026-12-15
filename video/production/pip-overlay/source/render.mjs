// Render every Pip overlay state to transparent PNG frames, then encode
// lossless alpha MOV (qtrle) and animated WebP with ffmpeg. Alpha WebM was
// tested and rejected: this ffmpeg build drops the alpha plane when muxing
// VP8/VP9 (decoded frames come back fully opaque).
// Run from the repository root:  node video/production/pip-overlay/source/render.mjs
// Requires: Playwright (web/package.json) and ffmpeg on PATH.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../../../..');
const require = createRequire(path.join(root, 'web/package.json'));
const { chromium } = require('playwright');

const FPS = 30;
const STATES = [
  { name: 'idle', file: 'pipp_idle_loop', loop: 0 },
  { name: 'confident', file: 'pipp_confident', loop: 1 },
  { name: 'curious', file: 'pipp_curious', loop: 1 },
  { name: 'questioning', file: 'pipp_questioning', loop: 1 },
  { name: 'positive', file: 'pipp_positive_reaction', loop: 1 },
  { name: 'wave_goodbye', file: 'pipp_wave_goodbye', loop: 1 }
];
const src = path.join(here, 'states.html');
const outDir = path.resolve(here, '../output');
const framesRoot = path.resolve(here, '../frames');
fs.mkdirSync(outDir, { recursive: true });
fs.mkdirSync(framesRoot, { recursive: true });

const exe = process.env.PLAYWRIGHT_CHROMIUM_EXE
  || path.join(process.env.LOCALAPPDATA || '', 'ms-playwright', 'chromium-1255', 'chrome-win64', 'chrome.exe');
const browser = await chromium.launch(fs.existsSync(exe) ? { executablePath: exe } : {});
const page = await browser.newPage({ viewport: { width: 600, height: 600 }, deviceScaleFactor: 1 });

function ff(args) { execFileSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', ...args], { stdio: 'inherit' }); }

for (const s of STATES) {
  const url = 'file:///' + src.replace(/\\/g, '/') + '?state=' + s.name;
  await page.goto(url, { waitUntil: 'networkidle' });
  const duration = await page.evaluate(() => window.__duration);
  const count = Math.round(duration * FPS);
  const dir = path.join(framesRoot, s.name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  for (let i = 0; i < count; i++) {
    const t = i / FPS;
    await page.evaluate((tt) => window.__seek(tt), t);
    await page.screenshot({ path: path.join(dir, `frame${String(i).padStart(4, '0')}.png`), omitBackground: true });
  }
  const pattern = path.join(dir, 'frame%04d.png');
  ff(['-framerate', String(FPS), '-i', pattern,
    '-c:v', 'qtrle', '-pix_fmt', 'argb',
    path.join(outDir, s.file + '.mov')]);
  ff(['-framerate', String(FPS), '-i', pattern,
    '-c:v', 'libwebp_anim', '-lossless', '1', '-loop', String(s.loop),
    path.join(outDir, s.file + '.webp')]);
  console.log(s.file, duration + 's', count + 'frames');
}

// Canonical static pose (SVG source plus a 600px transparent PNG of the first frame).
const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200" role="img" aria-label="Pip">
  <rect x="112" y="4" width="27" height="62" rx="13.5" fill="#12c98b" transform="rotate(-27 125.5 64)"/>
  <rect x="61" y="34" width="78" height="132" rx="39" fill="#a7f04b"/>
  <rect x="39" y="122" width="18" height="36" rx="9" fill="#1ff07c" transform="rotate(40 48 140)"/>
  <rect x="72.8" y="105.8" width="12.4" height="12.4" rx="6.2" fill="#06130f"/>
  <rect x="114.8" y="105.8" width="12.4" height="12.4" rx="6.2" fill="#06130f"/>
</svg>`;
fs.writeFileSync(path.join(outDir, 'pipp_static.svg'), svg);
const idleFirst = path.join(framesRoot, 'idle', 'frame0000.png');
fs.copyFileSync(idleFirst, path.join(outDir, 'pipp_static.png'));

await browser.close();
console.log('done. Frames kept in', framesRoot, '(delete after checking encodes)');
