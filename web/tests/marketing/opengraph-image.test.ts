import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const appDir = path.resolve(__dirname, "../../app");

function pngSize(name: string): { width: number; height: number; bytes: number } {
  const png = readFileSync(path.join(appDir, name));
  return { width: png.readUInt32BE(16), height: png.readUInt32BE(20), bytes: png.length };
}

describe("open graph image", () => {
  it("ships a 1200x630 PNG for both cards", () => {
    // #given the exported card files in the root segment
    // #when their headers are read
    const og = pngSize("opengraph-image.png");
    const twitter = pngSize("twitter-image.png");

    // #then both meet the card dimensions and size limits
    expect(og).toMatchObject({ width: 1200, height: 630 });
    expect(twitter).toMatchObject({ width: 1200, height: 630 });
    expect(og.bytes).toBeLessThan(5 * 1024 * 1024);
    expect(readFileSync(path.join(appDir, "opengraph-image.png")).equals(readFileSync(path.join(appDir, "twitter-image.png")))).toBe(true);
  });

  it("carries alt text with no URL on the image", () => {
    // #given the alt text files beside the images
    const ogAlt = readFileSync(path.join(appDir, "opengraph-image.alt.txt"), "utf8");
    const twitterAlt = readFileSync(path.join(appDir, "twitter-image.alt.txt"), "utf8");

    // #then both describe Pip and neither contains a link
    expect(ogAlt).toContain("Pip");
    expect(twitterAlt).toBe(ogAlt);
    expect(ogAlt).not.toMatch(/https?:\/\//);
  });
});
