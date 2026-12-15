import { describe, expect, it } from "vitest";

import { commitDrawings, createDrawing, editDrawing, EMPTY_DRAWINGS, projectDrawing, redoDrawing, undoDrawing } from "@/lib/charts/drawings";

describe("manual chart drawing domain", () => {
  it("stores sorted chart times and prices, not viewport pixels", () => {
    // #given / #when
    const drawing = createDrawing("line", "trendline", [{ time: 1800, price: 12 }, { time: 900, price: 10 }]);
    // #then
    expect(drawing.points).toEqual([{ time: 900, price: 10 }, { time: 1800, price: 12 }]);
  });
  it("projects a line using elapsed time without changing its anchors", () => {
    // #given
    const drawing = createDrawing("line", "trendline", [{ time: 900, price: 10 }, { time: 1800, price: 12 }]);
    // #when / #then
    expect(projectDrawing(drawing, 1350)).toBe(11);
  });
  it.each([0, -1, NaN, Infinity])("refuses invalid price %s", (price) => {
    // #given / #when / #then
    expect(() => createDrawing("level", "horizontal", [{ time: 0, price }])).toThrow();
  });
  it("refuses a trendline with one timestamp for both endpoints", () => {
    // #given / #when / #then
    expect(() => createDrawing("line", "trendline", [{ time: 900, price: 10 }, { time: 900, price: 12 }])).toThrow();
  });
  it("does not fabricate a second endpoint", () => {
    // #given / #when / #then
    expect(() => createDrawing("line", "trendline", [{ time: 900, price: 10 }])).toThrow();
  });
  it("undoes and redoes coordinate edits", () => {
    // #given
    const original = createDrawing("level", "horizontal", [{ time: 900, price: 10 }]);
    const added = commitDrawings(EMPTY_DRAWINGS, [original]);
    const edited = commitDrawings(added, [editDrawing(original, "Support", [{ time: 900, price: 9 }])]);
    // #when / #then
    expect(redoDrawing(undoDrawing(edited)).present).toEqual(edited.present);
  });
  it("drops the redo branch after a new edit", () => {
    // #given
    const original = createDrawing("level", "horizontal", [{ time: 900, price: 10 }]);
    const history = undoDrawing(commitDrawings(EMPTY_DRAWINGS, [original]));
    // #when
    const branched = commitDrawings(history, [editDrawing(original, "New level", [{ time: 900, price: 12 }])]);
    // #then
    expect(branched.future).toEqual([]);
  });
  it("refuses duplicate drawing identities", () => {
    // #given
    const original = createDrawing("level", "horizontal", [{ time: 900, price: 10 }]);
    // #when / #then
    expect(() => commitDrawings(EMPTY_DRAWINGS, [original, original])).toThrow("unique");
  });
  it("caps per-chart annotations", () => {
    // #given
    const drawings = Array.from({ length: 41 }, (_, index) => createDrawing(String(index), "horizontal", [{ time: 900, price: 10 }]));
    // #when / #then
    expect(() => commitDrawings(EMPTY_DRAWINGS, drawings)).toThrow();
  });
  it("does not create a history entry for a no-op", () => {
    // #given / #when / #then
    expect(commitDrawings(EMPTY_DRAWINGS, [])).toBe(EMPTY_DRAWINGS);
  });
});
