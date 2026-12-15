import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { ReplayFramesResponseSchema, ReplayDescriptorSchema } from "@/lib/contract/replay";
import { buildReplayChartIndex, projectReplaySeriesSegments, projectTradeHistory } from "@/lib/replay/chart-data";
import { tradeDiagnostics } from "@/lib/replay/evidence";

// #given a recorded stop at frame 64, followed by a second long at 136
const root = "fixtures/replay/v1/run-replay-spot/";
const descriptor = ReplayDescriptorSchema.parse(JSON.parse(readFileSync(root + "descriptor.json", "utf8")));
const page = ReplayFramesResponseSchema.parse(JSON.parse(readFileSync(root + "chunk-0.json", "utf8")));
const index = buildReplayChartIndex({ ...page, descriptor }, descriptor.pools[0]!.pool_id);

it("projects the same levels before the stop as loading only the first 64 candles", () => {
  // #given
  const truncated = buildReplayChartIndex({ descriptor, frames: page.frames.slice(0, 64), events: page.events.filter(e => e.frame_index <= 63) }, index.poolId);
  // #when / #then
  expect(projectTradeHistory(index, 63, new Set())).toEqual(projectTradeHistory(truncated, 63, new Set()));
});

it("keeps the closed trade's fills, original protection and final trail when a new long opens", () => {
  // #when
  const history = projectTradeHistory(index, 142, new Set(["signal", "pending"]));
  const first = history.markers[0]!.positionId;
  // #then
  expect({ fills: history.markers.map(m => m.frameIndex),
    legs: history.links.map(({ entry, exit }) => [entry.time, entry.price, exit.time, exit.price]),
    levels: history.levels.filter(line => line.positionId === first).map(line => {
      const points = projectReplaySeriesSegments(line, 142, 900)[0]!;
      return [line.level, points[0]?.time, points.at(-1)?.time, points.at(-1)?.value];
    }) }).toEqual({ fills: [60, 64, 136], legs: [[1788274800, 1.9262138893028153, 1788278400, 1.8674682809110452]],
    levels: [["entry", 1788274800, 1788278400, 1.9262138893028153], ["stop", 1788274800, 1788278400, 1.8684274726237309],
      ["target", 1788274800, 1788278400, 2.0417867226609845], ["trailing", 1788274800, 1788278400, 1.8551566465]] });
});

it("uses reached exits only for visibility, including when exits themselves are hidden", () => {
  // #when
  const history = (cursor: number, completed = true) => projectTradeHistory(index, cursor, new Set(["exit", "signal", "pending"]), { completed, active: !completed, stop: false, target: true, trailing: false, shade: false });
  // #then
  expect([history(142), history(63), history(63, false), history(142, false), history(142)].map(h =>
    [h.markers.map(m => m.frameIndex), h.levels.map(l => l.level), h.links.length])).toEqual([
    [[60], ["entry", "target"], 0], [[], [], 0], [[60], ["entry", "target"], 0], [[136], ["entry", "target"], 0], [[60], ["entry", "target"], 0],
  ]);
});

it("reports the stop only once it fills", () => {
  // #when
  const counts = [63, 64, 142].map(cursor => tradeDiagnostics(page.events, page.frames[cursor]!.event_end));
  // #then
  expect(counts.map(row => [row.entries, row.exits.get("stopLoss") ?? 0])).toEqual([[1, 0], [1, 1], [2, 1]]);
});
