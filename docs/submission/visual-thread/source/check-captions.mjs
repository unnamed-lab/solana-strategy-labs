import fs from 'node:fs';
import path from 'node:path';

const file = path.resolve(process.cwd(), 'docs/submission/visual-thread/captions.md');
const text = fs.readFileSync(file, 'utf8');
const blocks = [...text.matchAll(/```text\r?\n([\s\S]*?)\r?\n```/g)].map(m => m[1]);
let fail = false;
blocks.forEach((b, i) => {
  const over = b.length > 280;
  if (over) fail = true;
  console.log(`post ${i + 1}: ${b.length} chars${over ? ' OVER 280' : ''}`);
});
console.log('blocks:', blocks.length);
if (blocks.length !== 8 || fail) process.exit(1);
console.log('all posts fit 280 characters');
