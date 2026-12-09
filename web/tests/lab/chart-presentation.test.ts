import { describe, expect, it } from "vitest";

import { layoutCallouts, type CalloutPoint } from "@/lib/lab/chart-presentation";

describe("layoutCallouts", () => {
  it("keeps positions inside the chart and separates close fills", () => {
    // #given two actual fills at nearly the same candle and price
    const points: CalloutPoint[] = [
      { id: "entry", x: 200, y: 100 },
      { id: "exit", x: 204, y: 101 },
    ];

    // #when callouts are laid out in a small chart
    const result = layoutCallouts(points, { width: 300, height: 180 });

    // #then both labels remain in bounds without occupying the same rectangle
    expect(result).toHaveLength(2);
    expect(result[0]?.left).toBeGreaterThanOrEqual(0);
    expect(result[0]?.top).toBeGreaterThanOrEqual(0);
    expect(result[0]?.top).not.toBe(result[1]?.top);
  });

  it("caps visible labels at eight and keeps the newest actual events", () => {
    // #given more actual fills than can be labelled
    const points = Array.from({ length: 12 }, (_, index) => ({
      id: String(index),
      x: 40 + index * 150,
      y: 40,
    }));

    // #when the chart lays them out
    const result = layoutCallouts(points, { width: 2200, height: 180 });

    // #then it shows at most eight, prioritising the newest actual events
    expect(result).toHaveLength(8);
    expect(result.map(({ id }) => id)).toContain("11");
    expect(result.map(({ id }) => id)).not.toContain("0");
  });
});
