import { describe, expect, it } from "vitest";

import { ENGINE_CATALOGUE, exportStrategy } from "@/lib/ai/strategy";
import { BuilderSchema, DEFAULT_BUILDER, minimumBuilderBars, parseSavedBuilder, strategyFromBuilder } from "@/lib/strategy-builder";
import { createStrategyEditor, strategyEditorReducer } from "@/lib/strategy-editor";
import { SavedEditorMetadataSchema } from "@/lib/strategy-projection";

const history = { start: 1_780_000_200, end: 1_780_900_200 };

describe("explicit cached history selection", () => {
  it("recognises current document-preserving saved settings in Lab readiness", () => {
    // #given / #when
    const parsed = parseSavedBuilder({ ...DEFAULT_BUILDER, history_window: history, preserves_document: true });
    // #then
    expect(parsed?.history_window).toEqual(history);
  });
  it("accounts for preserved coarser operands and lag before calling history eligible", () => {
    // #given
    const config = { ...DEFAULT_BUILDER, indicators: [{ ...DEFAULT_BUILDER.indicators[0]!, period: 50, tf: "4h" as const }] };
    const document = strategyFromBuilder(DEFAULT_BUILDER);
    document.entry = { left: { ind: "ema", period: 50, tf: "4h" }, op: ">", right: 1, lag: 12 };
    // #when / #then
    expect(minimumBuilderBars(config, document)).toBe(420);
  });
  it("keeps existing saved builder records backwards compatible", () => {
    // #given / #when
    const parsed = BuilderSchema.parse(DEFAULT_BUILDER);
    // #then
    expect(parsed.history_window).toBeUndefined();
  });

  it("changes history metadata without changing strategy semantics", () => {
    // #given
    const original = createStrategyEditor(DEFAULT_BUILDER);
    // #when
    const next = strategyEditorReducer(original, { type: "edit", patch: { history_window: history } });
    // #then
    expect({ document: next.document, range: next.config.history_window, error: next.visualError })
      .toEqual({ document: original.document, range: history, error: null });
  });

  it("retains the exact range through rule import and saved partial-editor metadata", () => {
    // #given
    const original = createStrategyEditor({ ...DEFAULT_BUILDER, history_window: history });
    // #when
    const imported = strategyEditorReducer(original, { type: "apply-json", text: exportStrategy(original.document!), catalogue: ENGINE_CATALOGUE });
    const metadata = SavedEditorMetadataSchema.parse({ ...imported.config, preserves_document: true });
    // #then
    expect(metadata.history_window).toEqual(history);
  });

  it("does not accept an invalid date range as a valid visual edit", () => {
    // #given
    const original = createStrategyEditor(DEFAULT_BUILDER);
    // #when
    const next = strategyEditorReducer(original, { type: "edit", patch: { history_window: { start: history.end, end: history.start } } });
    // #then
    expect(next.visualError).toContain("history_window");
  });

  it("never persists a partial-history exemption or old fingerprint from selection metadata", () => {
    // #given / #when
    const parsed = BuilderSchema.parse({ ...DEFAULT_BUILDER, history_window: { ...history, allow_partial: true, fingerprint: "a".repeat(64) } });
    // #then
    expect(parsed.history_window).toEqual(history);
  });
});
