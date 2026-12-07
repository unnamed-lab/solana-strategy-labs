/** Finds long vertical and horizontal edges, i.e. panel and column boundaries. */
import path from "node:path";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";

const REFS = path.join(process.cwd(), "..", "docs", "ui-design");
const FILES = process.argv.slice(2);

async function main() {
  const browser = await chromium
    .launch({ channel: process.env.PW_CHANNEL ?? undefined })
    .catch(() => chromium.launch({ channel: "chrome" }));
  const page = await browser.newPage();

  for (const file of FILES) {
    const buffer = await readFile(path.join(REFS, file));
    const mime = file.endsWith(".webp") ? "image/webp" : "image/png";
    const dataUrl = `data:${mime};base64,${buffer.toString("base64")}`;

    const out = await page.evaluate(async (src) => {
      const image = new Image();
      image.src = src;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      ctx.drawImage(image, 0, 0);
      const { data, width, height } = ctx.getImageData(0, 0, image.width, image.height);

      const lum = (x, y) => {
        const i = (y * width + x) * 4;
        return data[i] + data[i + 1] + data[i + 2];
      };

      const vertical = [];
      for (let x = 2; x < width - 2; x += 1) {
        let hits = 0;
        for (let y = 0; y < height; y += 1) {
          if (Math.abs(lum(x, y) - lum(x - 1, y)) > 18) hits += 1;
        }
        if (hits > height * 0.45) vertical.push({ x, pct: +(hits / height).toFixed(2) });
      }
      const horizontal = [];
      for (let y = 2; y < height - 2; y += 1) {
        let hits = 0;
        for (let x = 0; x < width; x += 1) {
          if (Math.abs(lum(x, y) - lum(x, y - 1)) > 18) hits += 1;
        }
        if (hits > width * 0.45) horizontal.push({ y, pct: +(hits / width).toFixed(2) });
      }
      return { width, height, vertical, horizontal };
    }, dataUrl);

    const group = (arr, key) => {
      const out = [];
      for (const item of arr) {
        const prev = out[out.length - 1];
        if (prev && item[key] - prev.end <= 2) prev.end = item[key];
        else out.push({ start: item[key], end: item[key] });
      }
      return out.map((r) => (r.start === r.end ? `${r.start}` : `${r.start}-${r.end}`));
    };

    console.log(`\n=== ${file} ${out.width}x${out.height}`);
    console.log("vertical:", group(out.vertical, "x").join(", "));
    console.log("horizontal:", group(out.horizontal, "y").join(", "));
  }
  await browser.close();
}

await main();
