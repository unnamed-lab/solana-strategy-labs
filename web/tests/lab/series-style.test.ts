import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { createElement } from "react";
import type { IChartApi, ISeriesApi } from "lightweight-charts";

import { IndicatorLegend } from "@/components/charts/indicator-legend";
import { ReplayChart } from "@/components/replay/replay-chart";
import { bandFillPrimitive, bandSegments } from "@/lib/charts/band-fill";
import { chartLineStyle, indicatorSeriesStyle, SERIES_COLOURS, seriesThemeForSurface } from "@/lib/charts/series-style";
import { buildIndicatorGroups, studyRequest } from "@/lib/indicators/build";
import { replayIndicatorPalette } from "@/lib/replay/chart-preferences";

import { colourReplayFixture } from "../fixtures/chart-colours";

const bars = Array.from({ length: 90 }, (_, index) => ({ ts: 1800000000 + index * 900,
  o: 10 + index / 10, h: 12 + index / 10, l: 9 + index / 10, c: 11 + index / 10, v: 1000 }));
const studies = [studyRequest("ema", { period: 20 }, "15m"), studyRequest("ema", { period: 50 }, "15m"),
  studyRequest("bbands", { period: 20 }, "15m"), studyRequest("rsi", {}, "15m"), studyRequest("stoch", {}, "15m")];
const build = (selection = studies) => buildIndicatorGroups({ base: bars, display: bars, baseSeconds: 900, displaySeconds: 900, requests: [], studies: selection });
const colours = (selection = studies) => Object.fromEntries(build(selection).flatMap((group) => group.lines.map((line) => [line.id, line.color])));

function contrast(a: string, b: string): number {
  const luminance = (hex: string) => [1, 3, 5].map((offset) => parseInt(hex.slice(offset, offset + 2), 16) / 255)
    .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
    .reduce((sum, value, index) => sum + value * ([0.2126, 0.7152, 0.0722][index] ?? 0), 0);
  const values = [luminance(a), luminance(b)].sort((left, right) => right - left);
  return ((values[0] ?? 0) + 0.05) / ((values[1] ?? 0) + 0.05);
}

describe("persistent indicator presentation", () => {
  it("does not shift surviving colours after adding, removing or reordering indicators", () => {
    // #given a full chart and unrelated new study
    const original = colours();
    const next = [studyRequest("macd", {}, "15m"), ...studies.slice(1).reverse()];
    // #when rebuilding the selected series
    const changed = colours(next);
    // #then all surviving identities retain their colour
    expect(Object.entries(original).filter(([id]) => id in changed).every(([id, colour]) => changed[id] === colour)).toBe(true);
  });

  it("distinguishes the proposed defaults and every multi-output component", () => {
    // #given EMA 20/50, BB, RSI and stochastic
    // #when resolving their styles
    const actual = build().map((group) => group.lines.map((line) => line.color));
    // #then each output has a known, separate colour
    expect(actual).toEqual([["#f59e0b"], ["#38bdf8"], ["#a78bfa", "#c4b5fd", "#d8b4fe"], ["#f472b6"], ["#a3e635", "#fb7185"]]);
  });

  it("uses solid/dashed EMA lines so overlapping lines have another identifying cue", () => {
    // #given the two default EMA periods
    // #when built in either position
    // #then the slow EMA is dashed and both are two pixels wide
    expect(build().slice(0, 2).map((group) => group.lines.map(({ width, dashed }) => ({ width, dashed })))).toEqual([[{ width: 2, dashed: false }], [{ width: 2, dashed: true }]]);
  });

  it("keeps study, strategy, timeframe and replay metadata on one colour contract", () => {
    // #given identical semantics with distinct transport identities
    const request = studyRequest("ema", { period: 50 }, "1h");
    // #when using the registry from recorded/recomputed data
    const replay = indicatorSeriesStyle({ name: "ema", parameters: { period: 50 }, component: "value" });
    const strategy = buildIndicatorGroups({ base: bars, display: bars, baseSeconds: 900, displaySeconds: 900,
      requests: [{ ...request, id: "different-session", source: "strategy" }], studies: [] });
    // #then the same style is used without relying on IDs or ordering
    expect(strategy[0]?.lines[0]?.color).toBe(replay.color);
  });

  it("preserves explicit per-output styling through theme changes", () => {
    // #given a supplied custom colour, width and dash
    const request = { ...studies[0]!, styles: { value: { color: "#123456", width: 3 as const, dashed: true } } };
    const line = build([request])[0]!.lines[0]!;
    // #when the surface changes theme
    // #then no default replaces the custom style
    expect(chartLineStyle(line, "light")).toMatchObject({ color: "#123456", width: 3, dashed: true });
  });

  it("preserves existing caller-supplied ChartLine colours", () => {
    // #given a line overridden outside the builder
    const line = { ...build()[0]!.lines[0]!, color: "#abcdef" };
    // #when themes change
    // #then caller styling remains authoritative
    expect(chartLineStyle(line, "light").color).toBe("#abcdef");
  });

  it.each(["dark", "light"] as const)("meets 4.5:1 for every default on %s chart surfaces", (theme) => {
    // #given the supported dark surfaces and white/light test surfaces
    const backgrounds = theme === "dark" ? ["#04120d", "#071a12", "#06261a"] : ["#ffffff", "#f8fafc"];
    // #when measuring the entire colour registry
    const ratios = Object.values(SERIES_COLOURS).flatMap((pair) => backgrounds.map((background) => contrast(pair[theme], background)));
    // #then legends as well as non-text lines meet the contrast floor
    expect(Math.min(...ratios)).toBeGreaterThanOrEqual(4.5);
  });

  it("detects hex and computed RGB surfaces consistently", () => {
    // #given canvas-compatible theme tokens
    // #when the chart surface is read
    // #then both representations resolve the appropriate contrast palette
    expect(["#ffffff", "rgb(248, 250, 252)", "#071a12", "rgb(7, 26, 18)"].map(seriesThemeForSurface)).toEqual(["light", "light", "dark", "dark"]);
  });

  it("gives each legend output the exact series colour and identity", () => {
    // #given a multi-line stochastic group
    const group = build().find((item) => item.meta.name === "stoch")!;
    // #when rendering the shared legend
    const html = renderToStaticMarkup(createElement(IndicatorLegend, { label: group.label,
      values: group.lines.map((line) => ({ id: line.id, label: line.label, colour: line.color, dashed: line.dashed, value: "50" })) }));
    // #then both labelled swatches carry their actual line colour
    expect(group.lines.every((line) => html.includes(`data-series-id="${line.id.replaceAll('"', "&quot;")}"`) && html.includes(`border-top-color:${line.color}`) && html.includes(line.label) && html.includes(`data-line-pattern="${line.dashed ? "dashed" : "solid"}"`))).toBe(true);
  });

  it("changes only presentation, not calculated points or histories", () => {
    // #given unchanged candle and indicator inputs
    const before = build();
    // #when custom styling is supplied
    const after = build(studies.map((request) => ({ ...request, styles: { value: { color: "#ffffff" } } })));
    // #then all calculated data is identical
    const values = (groups: ReturnType<typeof build>) => groups.flatMap((group) => group.lines.map(({ points, history, last }) => ({ points, history, last })));
    expect(values(after)).toEqual(values(before));
  });

  it("keeps legacy replay palette assignments stable across changes to the set", () => {
    // #given a recorded series set
    const first = replayIndicatorPalette(["ema20", "ema50"]);
    // #when another identity sorts before the survivors
    const changed = replayIndicatorPalette(["aaa", "ema50"]);
    // #then the surviving series keeps its slot
    expect(changed.get("ema50")).toBe(first.get("ema50"));
  });

  it("pairs band boundaries without filling across missing samples", () => {
    // #given one unavailable lower boundary and a later candle gap
    const upper = [0, 1, 2, 4, 5].map((time) => ({ time, value: 20 }));
    const lower = [0, 1, 4, 5].map((time) => ({ time, value: 10 }));
    // #when constructing optional fill polygons
    // #then they stop before each unavailable interval
    expect(bandSegments(upper, lower, 1).map((segment) => segment.map((point) => point.time))).toEqual([[0, 1], [4, 5]]);
  });

  it("renders the actual replay price legend using the shared registry and line patterns", () => {
    // #given recorded synthetic EMA and band components
    // #when the actual replay renderer produces its initial price legend
    const html = renderToStaticMarkup(createElement(ReplayChart, { data: colourReplayFixture, cursor: 99, poolId: "synthetic" }));
    // #then its rendered swatches match the chart style resolver rather than semantic info/accent colours
    expect(["border-top-color:#f59e0b", "border-top-color:#38bdf8", "border-top-color:#a78bfa", 'data-line-pattern="dashed"'].every((value) => html.includes(value))).toBe(true);
  });

  it("names the MACD line and signal separately rather than distinguishing them by colour alone", () => {
    // #given the multi-output MACD study
    const request = studyRequest("macd", {}, "15m");
    // #when building its legend labels
    const labels = build([request])[0]?.lines.map((line) => line.label);
    // #then each component can be identified without colour vision
    expect(labels).toEqual(["MACD 12 26 9 line", "MACD 12 26 9 signal", "MACD 12 26 9 hist"]);
  });

  it("draws an optional band polygon at six percent opacity below the candles", () => {
    // #given coordinate-only chart adapters and a fresh drawing context
    const chart = { timeScale: () => ({ timeToCoordinate: (time: number) => time }) } as unknown as IChartApi;
    const price = { priceToCoordinate: (value: number) => value } as unknown as ISeriesApi<"Candlestick">;
    const calls: { opacity: number; colour: string; first: number[] }[] = [];
    const first: number[] = [];
    const context = { save: vi.fn(), restore: vi.fn(), beginPath: vi.fn(), closePath: vi.fn(),
      moveTo: (x: number, y: number) => first.push(x, y), lineTo: vi.fn(), globalAlpha: 1, fillStyle: "",
      fill: () => calls.push({ opacity: context.globalAlpha, colour: context.fillStyle, first }) };
    const primitive = bandFillPrimitive(chart, price, [[{ time: 1, upper: 20, lower: 10 }, { time: 2, upper: 21, lower: 11 }]], "#a78bfa");
    // #when the lightweight-charts primitive renderer draws its bottom-layer view
    const view = primitive.paneViews?.()[0];
    const renderer = view?.renderer();
    if (renderer === null || renderer === undefined) throw new Error("Missing band renderer");
    // The renderer only needs this canvas target method, not an actual browser canvas.
    const target = { useMediaCoordinateSpace: (draw: (scope: { context: typeof context }) => void) => draw({ context }) } as unknown as Parameters<typeof renderer.draw>[0];
    renderer.draw(target);
    // #then the polygon uses its upper boundary rather than zero and stays below all candle series
    expect({ layer: view?.zOrder?.(), calls }).toEqual({ layer: "bottom", calls: [{ opacity: 0.06, colour: "#a78bfa", first: [1, 20] }] });
  });
});
