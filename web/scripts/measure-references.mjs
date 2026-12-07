/**
 * Measures the supplied design references: dominant colours, column edges and
 * a few named probes per image. The output feeds docs/ui-design/DESIGN_SPEC.md;
 * nothing here ships.
 *
 *   node scripts/measure-references.mjs
 */

import path from "node:path";
import { readFile } from "node:fs/promises";

import { chromium } from "playwright";

const REFS = path.join(process.cwd(), "..", "docs", "ui-design");

const FILES = [
  "Neon Green Strategy Lab Dashboard.webp",
  "Neon Strategy Lab Dashboard.png",
  "Solana Strategy Lab Backtesting Dashboard.webp",
  "Solana DEX Universe Dashboard.png",
  "Strategy Lab Performance Dashboard.png",
  "Strategy Lab Settings Dashboard.png",
];

function toDataUrl(buffer, file) {
  const mime = file.endsWith(".webp") ? "image/webp" : "image/png";
  return `data:${mime};base64,${buffer.toString("base64")}`;
}

async function main() {
  const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? undefined }).catch(() =>
    chromium.launch({ channel: "chrome" }),
  );
  const page = await browser.newPage();

  for (const file of FILES) {
    const buffer = await readFile(path.join(REFS, file));
    const dataUrl = toDataUrl(buffer, file);

    const result = await page.evaluate(async (src) => {
      const image = new Image();
      image.src = src;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      ctx.drawImage(image, 0, 0);
      const { data } = ctx.getImageData(0, 0, image.width, image.height);

      const at = (x, y) => {
        const i = (y * image.width + x) * 4;
        return [data[i], data[i + 1], data[i + 2]];
      };
      const hex = ([r, g, b]) =>
        `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;

      // Dominant colours, quantised to 4-bit steps so gradients group.
      const counts = new Map();
      for (let y = 0; y < image.height; y += 2) {
        for (let x = 0; x < image.width; x += 2) {
          const [r, g, b] = at(x, y);
          const key = `${r >> 3},${g >> 3},${b >> 3}`;
          counts.set(key, (counts.get(key) ?? 0) + 1);
        }
      }
      const total = [...counts.values()].reduce((a, b) => a + b, 0);
      const dominant = [...counts.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 10)
        .map(([key, n]) => {
          const [r, g, b] = key.split(",").map((v) => (Number(v) << 3) + 4);
          return { hex: hex([r, g, b]), pct: Number(((n / total) * 100).toFixed(2)) };
        });

      // Column edges along a quiet row: report x where the colour changes by
      // more than a small threshold and the new colour holds for 8 px.
      function edgesAtRow(y) {
        const out = [];
        let last = at(0, y);
        for (let x = 1; x < image.width; x += 1) {
          const cur = at(x, y);
          const delta =
            Math.abs(cur[0] - last[0]) + Math.abs(cur[1] - last[1]) + Math.abs(cur[2] - last[2]);
          if (delta > 12) out.push({ x, from: hex(last), to: hex(cur) });
          last = cur;
        }
        return out.slice(0, 40);
      }

      // Rows where a horizontal band starts and stops along a column.
      function edgesAtColumn(x) {
        const out = [];
        let last = at(x, 0);
        for (let y = 1; y < image.height; y += 1) {
          const cur = at(x, y);
          const delta =
            Math.abs(cur[0] - last[0]) + Math.abs(cur[1] - last[1]) + Math.abs(cur[2] - last[2]);
          if (delta > 12) out.push({ y, from: hex(last), to: hex(cur) });
          last = cur;
        }
        return out.slice(0, 40);
      }

      return {
        width: image.width,
        height: image.height,
        dominant,
        rowY: { y: Math.round(image.height * 0.5), edges: edgesAtRow(Math.round(image.height * 0.5)) },
        columnX: { x: 600, edges: edgesAtColumn(600) },
        probes: {
          background: hex(at(600, 30)),
          sidebar: hex(at(100, 500)),
          contentGap: hex(at(250, 500)),
          panel: hex(at(600, 300)),
          panelAlt: hex(at(900, 200)),
        },
      };
    }, dataUrl);

    console.log(`\n=== ${file}`);
    console.log(`size ${result.width}x${result.height}`);
    console.log("dominant:", result.dominant.map((d) => `${d.hex} ${d.pct}%`).join(", "));
    console.log("probes:", result.probes);
    console.log(
      "row edges y=" + result.rowY.y + ":",
      result.rowY.edges.map((e) => `${e.x} ${e.from}->${e.to}`).join(" | "),
    );
    console.log(
      "col edges x=" + result.columnX.x + ":",
      result.columnX.edges.map((e) => `${e.y} ${e.from}->${e.to}`).join(" | "),
    );
  }

  await browser.close();
}

await main();
