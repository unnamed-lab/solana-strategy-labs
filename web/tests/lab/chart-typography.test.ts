import { afterEach, describe, expect, it, vi } from "vitest";

import { bindChartTypography } from "@/lib/charts/typography";

afterEach(() => vi.unstubAllGlobals());

describe("chart typography", () => {
  it("uses an already-loaded face immediately without scheduling another load", () => {
    // #given a preloaded variable face
    const load = vi.fn();
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "geist, Arial, sans-serif" }));
    vi.stubGlobal("document", { fonts: { check: () => true, load } });
    const chart = { applyOptions: vi.fn() };

    // #when the first frame is prepared
    bindChartTypography(chart, {} as HTMLElement);

    // #then the first paint can use the data family directly
    expect({ layout: chart.applyOptions.mock.calls, loads: load.mock.calls.length }).toEqual({
      layout: [[{ layout: { fontFamily: "geist, Arial, sans-serif" } }]], loads: 0,
    });
  });

  it("switches from an explicit fallback after a delayed financial font loads", async () => {
    // #given a chart mounted before the self-hosted financial face is ready
    let resolveFont: (() => void) | undefined;
    const loaded = new Promise<void>((resolve) => { resolveFont = resolve; });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => 'geist, "geist Fallback", Arial, sans-serif' }));
    vi.stubGlobal("document", { fonts: { check: () => false, load: () => loaded } });
    const chart = { applyOptions: vi.fn() };
    bindChartTypography(chart, {} as HTMLElement);

    // #when the font response arrives without rebuilding or rescaling the chart
    resolveFont?.();
    await loaded;

    // #then the changed family invalidates fallback text measurements
    expect(chart.applyOptions.mock.calls).toEqual([
      [{ layout: { fontFamily: '"geist Fallback", Arial, sans-serif' } }],
      [{ layout: { fontFamily: 'geist, "geist Fallback", Arial, sans-serif' } }],
    ]);
  });

  it("does not update a removed chart when the font finishes loading", async () => {
    // #given an unmounted chart and an outstanding font request
    let resolveFont: (() => void) | undefined;
    const loaded = new Promise<void>((resolve) => { resolveFont = resolve; });
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "geist, sans-serif" }));
    vi.stubGlobal("document", { fonts: { check: () => false, load: () => loaded } });
    const chart = { applyOptions: vi.fn() };
    const dispose = bindChartTypography(chart, {} as HTMLElement);

    // #when the component unmounts before delivery
    dispose();
    resolveFont?.();
    await loaded;

    // #then no late update reaches the disposed chart
    expect(chart.applyOptions).toHaveBeenCalledTimes(1);
  });

  it("keeps the readable fallback if font delivery fails", async () => {
    // #given unavailable font delivery
    vi.stubGlobal("getComputedStyle", () => ({ getPropertyValue: () => "geist, Arial, sans-serif" }));
    vi.stubGlobal("document", { fonts: { check: () => false, load: () => Promise.reject(new Error("offline")) } });
    const chart = { applyOptions: vi.fn() };

    // #when font loading fails
    bindChartTypography(chart, {} as HTMLElement);
    await Promise.resolve();
    await Promise.resolve();

    // #then financial content remains visible without an unhandled rejection
    expect(chart.applyOptions.mock.calls).toEqual([[{ layout: { fontFamily: "Arial, sans-serif" } }]]);
  });
});
