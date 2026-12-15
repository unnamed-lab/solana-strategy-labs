import { z } from "zod";

export const MAX_DRAWINGS = 40;
const MAX_HISTORY = 50;

export const DrawingPointSchema = z.object({
  time: z.number().int().nonnegative(),
  price: z.number().positive().finite(),
}).strict();

const DrawingSchema = z.object({
  id: z.string().min(1).max(80),
  kind: z.enum(["horizontal", "trendline"]),
  label: z.string().trim().min(1).max(60),
  points: z.array(DrawingPointSchema).min(1).max(2),
  visible: z.boolean(),
}).strict().superRefine((drawing, context) => {
  if (drawing.points.length !== (drawing.kind === "horizontal" ? 1 : 2)) {
    context.addIssue({ code: "custom", message: "A level needs one point; a trendline needs two." });
  }
  if (drawing.kind === "trendline" && drawing.points[0]?.time === drawing.points[1]?.time) {
    context.addIssue({ code: "custom", message: "Choose two different candle times." });
  }
});

export type DrawingPoint = z.infer<typeof DrawingPointSchema>;
export type ChartDrawing = z.infer<typeof DrawingSchema>;
export type DrawingTool = "inspect" | ChartDrawing["kind"];

export interface DrawingHistory {
  readonly past: readonly (readonly ChartDrawing[])[];
  readonly present: readonly ChartDrawing[];
  readonly future: readonly (readonly ChartDrawing[])[];
}

export const EMPTY_DRAWINGS: DrawingHistory = { past: [], present: [], future: [] };

export function createDrawing(
  id: string, kind: ChartDrawing["kind"], points: readonly DrawingPoint[],
): ChartDrawing {
  return DrawingSchema.parse({ id, kind, label: kind === "horizontal" ? "Manual level" : "Manual trendline",
    points: [...points].sort((left, right) => left.time - right.time), visible: true });
}

export function editDrawing(drawing: ChartDrawing, label: string, points: readonly DrawingPoint[]): ChartDrawing {
  return DrawingSchema.parse({ ...drawing, label, points: [...points].sort((left, right) => left.time - right.time) });
}

export function commitDrawings(history: DrawingHistory, drawings: readonly ChartDrawing[]): DrawingHistory {
  const parsed = z.array(DrawingSchema).max(MAX_DRAWINGS).parse(drawings);
  if (new Set(parsed.map((drawing) => drawing.id)).size !== parsed.length) {
    throw new Error("Drawing identities must be unique.");
  }
  if (JSON.stringify(parsed) === JSON.stringify(history.present)) return history;
  return { past: [...history.past, history.present].slice(-MAX_HISTORY), present: parsed, future: [] };
}

export function undoDrawing(history: DrawingHistory): DrawingHistory {
  const previous = history.past.at(-1);
  return previous === undefined ? history : { past: history.past.slice(0, -1), present: previous,
    future: [history.present, ...history.future] };
}

export function redoDrawing(history: DrawingHistory): DrawingHistory {
  const next = history.future[0];
  return next === undefined ? history : { past: [...history.past, history.present], present: next,
    future: history.future.slice(1) };
}

export function projectDrawing(drawing: ChartDrawing, time: number): number | null {
  const first = drawing.points[0];
  if (first === undefined || !Number.isFinite(time)) return null;
  if (drawing.kind === "horizontal") return first.price;
  const last = drawing.points[1];
  if (last === undefined || last.time === first.time) return null;
  const price = first.price + (last.price - first.price) * (time - first.time) / (last.time - first.time);
  return Number.isFinite(price) && price > 0 ? price : null;
}
