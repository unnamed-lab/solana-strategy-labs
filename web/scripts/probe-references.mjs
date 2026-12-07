/** Focused colour probes: flat regions, accent surfaces and text hues. */
import path from "node:path";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";

const REFS = path.join(process.cwd(), "..", "docs", "ui-design");

const PROBES = {
  "Solana Strategy Lab Backtesting Dashboard.webp": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["sidebar-flat-2", 150, 700, 40, 30],
    ["content-gap", 238, 640, 8, 40],
    ["page-under-chart", 600, 590, 20, 8],
    ["panel-inside", 400, 250, 30, 20],
    ["panel-inside-2", 900, 470, 30, 10],
    ["ticket-panel", 1400, 200, 40, 10],
    ["ticket-section", 1400, 250, 40, 10],
    ["run-button", 1465, 813, 40, 6],
    ["active-nav", 120, 117, 40, 6],
    ["header-bg", 700, 20, 40, 10],
    ["sim-pill", 1400, 33, 40, 6],
    ["kpi-card", 320, 550, 30, 10],
  ],
  "Neon Green Strategy Lab Dashboard.webp": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["content-gap", 238, 640, 8, 40],
    ["panel-inside", 400, 300, 30, 20],
    ["table-row", 600, 573, 30, 8],
    ["table-header", 600, 536, 30, 6],
    ["right-panel", 1400, 700, 40, 10],
    ["active-row", 600, 573, 20, 4],
    ["nav-active", 120, 166, 40, 6],
    ["new-run-button", 1588, 98, 40, 6],
    ["tab-active", 305, 92, 40, 6],
    ["tab-idle", 420, 92, 40, 6],
  ],
  "Solana DEX Universe Dashboard.png": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["panel-inside", 400, 300, 30, 20],
    ["table-row-alt", 600, 445, 30, 6],
    ["row-active", 600, 406, 30, 6],
    ["detail-panel", 1400, 700, 40, 10],
    ["analyze-button", 1480, 839, 40, 6],
    ["pill-active", 302, 256, 30, 6],
  ],
  "Strategy Lab Settings Dashboard.png": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["panel-inside", 600, 350, 30, 20],
    ["plan-card", 1400, 700, 40, 10],
    ["tab-active", 320, 103, 30, 6],
    ["toggle-on", 1146, 477, 10, 4],
  ],
  "Strategy Lab Performance Dashboard.png": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["panel-inside", 600, 300, 30, 20],
    ["insight-card", 1400, 700, 40, 10],
    ["export-button", 1500, 286, 40, 6],
  ],
  "Neon Strategy Lab Dashboard.png": [
    ["sidebar-flat", 60, 600, 40, 40],
    ["panel-inside", 600, 700, 30, 10],
    ["list-active", 400, 340, 30, 6],
    ["run-backtest", 1490, 859, 40, 6],
    ["star-row", 600, 200, 30, 6],
  ],
};

async function main() {
  const browser = await chromium
    .launch({ channel: process.env.PW_CHANNEL ?? undefined })
    .catch(() => chromium.launch({ channel: "chrome" }));
  const page = await browser.newPage();

  for (const [file, probes] of Object.entries(PROBES)) {
    const buffer = await readFile(path.join(REFS, file));
    const mime = file.endsWith(".webp") ? "image/webp" : "image/png";
    const dataUrl = `data:${mime};base64,${buffer.toString("base64")}`;

    const out = await page.evaluate(
      async ({ src, probes }) => {
        const image = new Image();
        image.src = src;
        await image.decode();
        const canvas = document.createElement("canvas");
        canvas.width = image.width;
        canvas.height = image.height;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        ctx.drawImage(image, 0, 0);
        const { data } = ctx.getImageData(0, 0, image.width, image.height);

        const median = (x, y, w, h) => {
          const rs = [];
          const gs = [];
          const bs = [];
          for (let j = 0; j < h; j += 1) {
            for (let i = 0; i < w; i += 1) {
              const idx = ((y + j) * image.width + (x + i)) * 4;
              rs.push(data[idx]);
              gs.push(data[idx + 1]);
              bs.push(data[idx + 2]);
            }
          }
          const mid = (arr) => arr.sort((a, b) => a - b)[Math.floor(arr.length / 2)];
          return [mid(rs), mid(gs), mid(bs)];
        };
        const hex = ([r, g, b]) =>
          `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;

        return probes.map(([name, x, y, w, h]) => ({ name, hex: hex(median(x, y, w, h)) }));
      },
      { src: dataUrl, probes },
    );

    console.log(`\n=== ${file}`);
    for (const row of out) console.log(`  ${row.name}: ${row.hex}`);
  }

  await browser.close();
}

await main();
