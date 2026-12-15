import { renderToStaticMarkup } from "react-dom/server";

import { describe, expect, it } from "vitest";

import { Pip } from "@/components/brand/pip";

describe("Pip", () => {
  it("renders the wave pose with an animatable arm and no accessible name", () => {
    // #given the wave pose used on the share card
    const html = renderToStaticMarkup(<Pip pose="wave" size={400} />);

    // #then the arm carries the animation class and the svg is decorative
    expect(html).toContain("pip-arm");
    expect(html).toContain("pip-eyes");
    expect(html).toContain("pip-sprout");
    expect(html).toContain('fill="#1ff07c"');
    expect(html).toContain('aria-hidden="true"');
  });

  it("renders the react pose with wide eyes and an open mouth", () => {
    // #given the react pose used on error pages
    const html = renderToStaticMarkup(<Pip pose="react" size={160} bob />);

    // #then bobbing and laugh are on and the mouth ellipse is present
    expect(html).toContain("pip-bob");
    expect(html).toContain("pip-laugh-body");
    expect(html).toContain("pip-mouth");
    expect(html).toContain("<ellipse");
  });

  it("renders the rest pose from the three canonical lobes only", () => {
    // #given the rest pose used while loading
    const html = renderToStaticMarkup(<Pip pose="rest" size={112} />);

    // #then only the body, sprout and arm fills appear
    expect(html).toContain('fill="#a7f04b"');
    expect(html).toContain('fill="#12c98b"');
    expect(html).toContain('fill="#1ff07c"');
    expect(html).not.toContain("pip-arm");
  });
});
