import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const appDir = path.resolve(__dirname, "../../app");
const pubPath = path.join(__dirname, "../../public/og-card.png");

describe("open graph image", () => {
  it("ships the card as a 1200x630 static public asset under the size limits", () => {
    // #given the public card file
    const pub = readFileSync(pubPath);

    // #then it is a 1200x630 PNG well under the card size limits
    expect(pub.readUInt32BE(16)).toBe(1200);
    expect(pub.readUInt32BE(20)).toBe(630);
    expect(pub.length).toBeLessThan(5 * 1024 * 1024);
  });

  it("has no file-convention images left to override the public asset", () => {
    // #given Next 16.5 precedence: a colocated opengraph-image file replaces
    // layout-configured images, and the hosted deployment 404s file routes
    // #when the root segment is inspected

    // #then no opengraph-image or twitter-image files remain beside the layout
    expect(existsSync(path.join(appDir, "opengraph-image.png"))).toBe(false);
    expect(existsSync(path.join(appDir, "twitter-image.png"))).toBe(false);
  });

  it("points every metadata surface at the public card", () => {
    // #given both metadata surfaces
    const metadata = readFileSync(path.join(__dirname, "../../lib/marketing/metadata.ts"), "utf8");
    const layout = readFileSync(path.join(appDir, "layout.tsx"), "utf8");

    // #then marketing and app routes both reference the same asset, with alt text
    expect(metadata).toContain('url: "/og-card.png"');
    expect(metadata.match(/images: \[cardImage\]/g)).toHaveLength(2);
    expect(metadata).toContain("Pip, the lime pod mascot");
    expect(metadata).not.toMatch(/content="https?:\/\//);
    expect(layout).toContain("/og-card.png");
  });
});
