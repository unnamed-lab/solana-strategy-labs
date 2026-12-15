// Derive magenta chroma-key WebM versions from the animated WebP masters.
// Alpha WebM cannot be muxed by this ffmpeg build (VP8/VP9/AV1 all drop the
// alpha plane, verified on decoded frames) and the MOV (qtrle) does not play
// in browsers or Windows players. Magenta #ff00ff is far from every Pip
// colour, so it keys cleanly in any editor. The WebPs remain the transparent
// option for browsers and HyperFrames.
// Run: node video/production/pip-overlay/source/encode-magenta.mjs
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(here, '../output');
const tmpRoot = path.resolve(here, '../frames-magenta');
fs.mkdirSync(tmpRoot, { recursive: true });

function ff(args) { execFileSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', ...args], { stdio: 'inherit' }); }

const states = ['idle_loop', 'confident', 'curious', 'questioning', 'positive_reaction', 'wave_goodbye'];
for (const s of states) {
  const name = 'pipp_' + s;
  const dir = path.join(tmpRoot, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  ff(['-i', path.join(outDir, name + '.webp'), path.join(dir, 'frame%04d.png')]);
  const count = fs.readdirSync(dir).filter(f => f.endsWith('.png')).length;
  ff([
    '-f', 'lavfi', '-i', 'color=c=magenta:s=600x600:r=30',
    '-framerate', '30', '-i', path.join(dir, 'frame%04d.png'),
    '-filter_complex', '[0][1]overlay=0:0:eof_action=endall,format=yuv420p',
    '-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '12', '-row-mt', '1',
    '-frames:v', String(count),
    path.join(outDir, name + '_magenta.webm')
  ]);
  console.log(name + '_magenta.webm');
}
fs.rmSync(tmpRoot, { recursive: true, force: true });
console.log('done');
