// Verify every post in x-thread.md fits the 280 character unverified-account limit.
// Run from repo root: node docs/submission/graphics-source/check-thread.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const file = path.resolve(here, '../x-thread.md');
const text = fs.readFileSync(file, 'utf8');
const blocks = [...text.matchAll(/```text\n([\s\S]*?)```/g)].map(m => m[1].replace(/\n$/, ''));

if (blocks.length !== 6) {
  console.error(`expected 6 post blocks, found ${blocks.length}`);
  process.exit(1);
}
let ok = true;
blocks.forEach((b, i) => {
  console.log(`post ${i + 1}: ${b.length} chars`);
  if (b.length > 280) ok = false;
});
console.log(ok ? 'all posts fit 280 characters' : 'FAIL: a post exceeds 280 characters');
process.exit(ok ? 0 : 1);
