import { describe, expect, it } from "vitest";

import { sameProjection } from "@/components/charts/research-overlay-layer";

import {
  filterResearchOverlays,
  orderedReachedPoints,
  projectResearchOverlays,
  selectResearchOverlayLabels,
  type ProjectedResearchOverlay,
  type ResearchOverlay,
  type ResearchOverlayKind,
} from "@/lib/charts/research-overlays";

function overlay(
  id: string,
  kind: ResearchOverlayKind,
  points: ResearchOverlay["points"],
  label = id,
  selected = false,
): ResearchOverlay {
  return { id, label, kind, points, selected };
}

function projectedAt(
  id: string,
  label: string,
  kind: ResearchOverlayKind,
  x: number,
  y: number,
  time: number,
  selected = false,
): ProjectedResearchOverlay {
  return {
    id,
    label,
    kind,
    selected,
    sourcePoints: 1,
    points: [{ time, price: 1, index: 0, x, y }],
  };
}

describe("orderedReachedPoints", () => {
  it("keeps only candle timestamps, sorts chronologically and de-duplicates", () => {
    // #given records out of order, one absent, one repeated and two invalid
    const candleTimes = new Set([100, 200, 300]);
    const points: ResearchOverlay["points"] = [
      { time: 300, price: 3 },
      { time: 100, price: 1 },
      { time: 200, price: 2 },
      { time: 200, price: 9 },
      { time: 400, price: 4 },
      { time: 150.5, price: 1.5 },
      { time: 100, price: Number.NaN },
    ];

    // #when the reached-only filter is applied
    const reached = orderedReachedPoints(points, candleTimes);

    // #then absent and invalid records are refused and the first record wins
    expect(reached).toEqual([
      { time: 100, price: 1 },
      { time: 200, price: 2 },
      { time: 300, price: 3 },
    ]);
  });

  it("never invents a point past the last actual candle", () => {
    // #given a detector record after the available history
    const candleTimes = new Set([1_000, 2_000]);

    // #when it is filtered against the loaded candles
    const reached = orderedReachedPoints([{ time: 2_060, price: 10 }], candleTimes);

    // #then the future point is dropped rather than projected
    expect(reached).toHaveLength(0);
  });
});

describe("projectResearchOverlays", () => {
  it("preserves disconnected clipped subpaths without inventing an edge stroke", () => {
    // #given / #when
    const result = projectResearchOverlays([overlay("truth", "truth", [{ time: 100, price: 5 }, { time: 200, price: -5 }, { time: 300, price: 5 }])], {
      candleTimes: [100, 200, 300], visibleRange: null, timeToCoordinate: time => (time - 100) / 20,
      priceToCoordinate: price => price, plot: { width: 10, height: 10 },
    });
    // #then
    expect(result[0]?.segments?.map(segment => segment.map(point => [point.x, point.y]))).toEqual([[[0, 5], [2.5, 0]], [[7.5, 0], [10, 5]]]);
  });
  it("keeps a boundary visible when zoomed between off-screen anchors", () => {
    // #given a line whose anchors are outside the viewport
    const result = projectResearchOverlays([overlay("line", "boundary", [
      { time: 100, price: 10 }, { time: 500, price: 50 },
    ])], {
      candleTimes: [100, 200, 300, 400, 500], visibleRange: { from: 1, to: 3 },
      timeToCoordinate: time => (time - 200) / 10, priceToCoordinate: price => price,
      plot: { width: 20, height: 100 },
    });
    // #when / #then only real reached timestamps between the anchors are drawn
    expect(result[0]?.points.map(point => [point.time, point.price, point.x])).toEqual([
      [200, 20, 0], [300, 30, 10], [400, 40, 20],
    ]);
  });
  it("maps reached points through the real time and price coordinate functions", () => {
    // #given a chart whose scales are known exactly and an unsorted overlay
    const input = {
      candleTimes: [100, 200, 300],
      visibleRange: { from: 0, to: 2 },
      timeToCoordinate: (time: number) => ((time - 100) / 100) * 10,
      priceToCoordinate: (price: number) => 100 - price,
      plot: { width: 40, height: 120 },
    };

    // #when the overlay is projected
    const result = projectResearchOverlays(
      [overlay("boundary-1", "boundary", [
        { time: 300, price: 3 },
        { time: 100, price: 1 },
        { time: 200, price: 2 },
      ])],
      input,
    );

    // #then pixel coordinates, indices and the source count are exposed
    expect(result).toHaveLength(1);
    expect(result[0]?.sourcePoints).toBe(3);
    expect(result[0]?.points).toEqual([
      { time: 100, price: 1, index: 0, x: 0, y: 99 },
      { time: 200, price: 2, index: 1, x: 10, y: 98 },
      { time: 300, price: 3, index: 2, x: 20, y: 97 },
    ]);
  });

  it("drops points outside the visible logical range", () => {
    // #given three reached bars with only the middle and last on screen
    const result = projectResearchOverlays(
      [overlay("pivot-1", "pivot", [
        { time: 100, price: 1 },
        { time: 200, price: 2 },
        { time: 300, price: 3 },
      ])],
      {
        candleTimes: [100, 200, 300],
        visibleRange: { from: 1.2, to: 2 },
        timeToCoordinate: (time) => time / 10,
        priceToCoordinate: (price) => price,
        plot: { width: 100, height: 100 },
      },
    );

    // #then the off-screen first bar is not rendered
    expect(result[0]?.points.map((point) => point.time)).toEqual([200, 300]);
  });

  it("clips null, negative and non-finite coordinates without treating zero as missing", () => {
    // #given coordinates that return null and out-of-plot values
    const result = projectResearchOverlays(
      [
        overlay("event-1", "event", [
          { time: 100, price: 1 },
          { time: 200, price: 2 },
          { time: 300, price: 3 },
        ]),
      ],
      {
        candleTimes: [100, 200, 300],
        visibleRange: null,
        timeToCoordinate: (time) => (time === 200 ? null : time === 300 ? 25 : 0),
        priceToCoordinate: (price) => (price === 2 ? -4 : price === 3 ? 10 : 0),
        plot: { width: 20, height: 20 },
      },
    );

    // #then zero survives, while null, negative and over-width points are clipped
    expect(result[0]?.points).toEqual([{ time: 100, price: 1, index: 0, x: 0, y: 0 }]);
  });

  it("returns nothing for empty candles, a zero-sized plot or unreached records", () => {
    // #given no candles, a hidden plot and a record with no matching bar
    const base = {
      candleTimes: [100],
      visibleRange: null,
      timeToCoordinate: () => 5,
      priceToCoordinate: () => 5,
      plot: { width: 10, height: 10 },
    };

    // #when the projector runs
    expect(projectResearchOverlays([overlay("o", "truth", [{ time: 100, price: 1 }])], { ...base, candleTimes: [] })).toEqual([]);
    expect(projectResearchOverlays([overlay("o", "truth", [{ time: 100, price: 1 }])], { ...base, plot: { width: 0, height: 10 } })).toEqual([]);
    expect(projectResearchOverlays([overlay("o", "truth", [{ time: 400, price: 1 }])], base)).toEqual([]);
  });
});

describe("filterResearchOverlays", () => {
  it("hides chosen categories and refuses duplicate or empty identities", () => {
    // #given two categories and a repeated identity
    const overlays = [
      overlay("a", "boundary", [{ time: 1, price: 1 }]),
      overlay("b", "pivot", [{ time: 2, price: 2 }]),
      overlay("a", "truth", [{ time: 3, price: 3 }]),
      overlay("", "event", [{ time: 4, price: 4 }]),
    ];

    // #when pivots are hidden
    const visible = filterResearchOverlays(overlays, ["pivot"]);

    // #then only the first unique, visible identity remains
    expect(visible.map((item) => item.id)).toEqual(["a"]);
  });
});

describe("selectResearchOverlayLabels", () => {
  it("does not retain stale defining anchors behind identical sampled geometry", () => {
    // #given
    const line = projectedAt("line", "Line", "boundary", 10, 20, 100);
    const before = { ...line, anchorPoints: line.points };
    const after = { ...line, anchorPoints: line.points.map(point => ({ ...point, time: 200 })) };
    // #when / #then
    expect(sameProjection([before], [after])).toBe(false);
  });
  it("does not retain stale disconnected segment topology", () => {
    // #given
    const line = projectedAt("line", "Line", "boundary", 10, 20, 100);
    const before = { ...line, segments: [line.points] };
    const after = { ...line, segments: [line.points, line.points] };
    // #when / #then
    expect(sameProjection([before], [after])).toBe(false);
  });
  it("assigns one primary label to a multi-boundary formation", () => {
    // #given
    const overlays = [projectedAt("upper", "Triangle", "boundary", 10, 20, 300), projectedAt("lower", "Triangle", "boundary", 10, 80, 300)]
      .map(item => ({ ...item, labelGroup: "triangle" }));
    // #when / #then
    expect(selectResearchOverlayLabels(overlays, { plotWidth: 300, plotHeight: 120 })).toHaveLength(1);
  });
  it("prefers the selected overlay, labels only the last point and skips collisions", () => {
    // #given three overlays, one selected and two competing for the same corner
    const overlays = [
      projectedAt("newer", "Newer event", "event", 12, 52, 300),
      projectedAt("selected", "Selected truth", "truth", 10, 50, 100, true),
      projectedAt("right-edge", "Right boundary", "boundary", 150, 80, 200),
    ];

    // #when two labels are allowed
    const labels = selectResearchOverlayLabels(overlays, { plotWidth: 200, plotHeight: 100, maxLabels: 2 });

    // #then the selected label comes first, the collision is skipped and the edge label flips
    expect(labels.map((label) => label.overlayId)).toEqual(["selected", "right-edge"]);
    expect(labels[0]).toMatchObject({ anchor: "start", selected: true, x: 18, y: 42 });
    expect(labels[1]).toMatchObject({ anchor: "end", selected: false, x: 142, y: 72 });
  });

  it("clamps a label into the plot and respects the cap", () => {
    // #given a point at the very top-left and a one-label cap
    const labels = selectResearchOverlayLabels([projectedAt("edge", "Edge", "pivot", 1, 1, 10)], {
      plotWidth: 120,
      plotHeight: 60,
      maxLabels: 1,
    });

    // #then the label stays inside the drawing area
    expect(labels).toEqual([
      { overlayId: "edge", text: "Edge", x: 2, y: 10, anchor: "start", selected: false },
    ]);
  });

  it("caps the default label count at four", () => {
    // #given six spread-out overlays
    const overlays = Array.from({ length: 6 }, (_, index) =>
      projectedAt(`o${index}`, `O${index}`, "event", 5, 10 + index * 20, 100 + index),
    );

    // #when labels are selected with defaults
    const labels = selectResearchOverlayLabels(overlays, { plotWidth: 300, plotHeight: 120 });

    // #then the newest four are labelled
    expect(labels.map((label) => label.overlayId)).toEqual(["o5", "o4", "o3", "o2"]);
  });
});
