import { describe, expect, it } from "vitest";

import run from "@/fixtures/run-synthetic.json";
import { RunEnvelopeSchema, RunManifestSchema, RunResultSchema } from "@/lib/contract";

describe("split report provenance", () => {
  it("requires 0.9.0 evidence and keeps affected old outputs readable", () => {
    // #given a legacy run with a physically impossible sale
    const affected = { ...run.result, engine_version: "0.8.1", trades: [{ ...run.result.trades[0], exit_price: -900.05, exit_notional_usd: -900.05 }] };
    // #when / #then
    expect(RunResultSchema.parse(affected).trades[0]?.exit_price).toBe(-900.05);
    expect(RunEnvelopeSchema.safeParse({ ...run, result: { ...affected, engine_version: "0.9.0" }, manifest: { ...run.manifest, engine_version: "0.9.0" } }).success).toBe(false);
    expect(RunResultSchema.safeParse({ ...run.result, engine_version: "0.9.0" }).success).toBe(false);
  });
  it("preserves leveraged drawdown above 100 percent", () => {
    // #given / #when / #then
    expect(RunResultSchema.parse({ ...run.result, metrics: { ...run.result.metrics, max_drawdown_fraction: 1.2 } }).metrics.max_drawdown_fraction).toBe(1.2);
  });
  it("accepts marked inventory and the prior-bar method without changing older documents", () => {
    const manifest = RunManifestSchema.parse({ ...run.manifest, validation: {
      ...run.manifest.validation, execution_model: "prior-bar/v1", terminal_policy: "mark-last-close/v1",
    } });
    const result = RunResultSchema.parse({ ...run.result, realised_pnl_usd: 0,
      terminal: [{ pool_id: "a", reason: "windowEnd", source: null, missing_intervals: 0, zero_volume_bars: 0, unfilled_exits: 1 }],
      open_positions: [{ pool_id: "a", entry_ts: 900, entry_price: 5, side: "long", quantity: 2,
        mark_ts: 1800, mark_price: 6, notional_usd: 12, unrealised_pnl_usd: 2, entry_fees_usd: 1,
        entry_slippage_usd: 0, stop_price: null, target_price: null, borrowed_usd: 0, financing_usd: 0, planned_notional_usd: 10 }],
    });
    expect([manifest.validation.execution_model, result.open_positions?.[0]?.quantity, RunResultSchema.parse(run.result).terminal]).toEqual(["prior-bar/v1", 2, undefined]);
  });
  it("accepts timestamp attribution without relabelling legacy fixtures", () => {
    // #given an explicitly synthetic legacy manifest
    const manifest = run.manifest;
    // #when a new run identifies corrected derived reporting
    const parsed = RunManifestSchema.parse({
      ...manifest,
      validation: { ...manifest.validation, split_report_version: 2 },
    });
    // #then the version survives boundary validation
    expect(parsed.validation.split_report_version).toBe(2);
  });

  it("accepts opening-equity drawdown reporting as version 3", () => {
    // #given a new run identifying corrected segment drawdown
    const manifest = run.manifest;
    // #when its manifest crosses the boundary
    const parsed = RunManifestSchema.parse({
      ...manifest,
      validation: { ...manifest.validation, split_report_version: 3 },
    });
    // #then the version survives, alongside the readable older versions
    expect(parsed.validation.split_report_version).toBe(3);
  });

  it("keeps old manifests readable without inventing a version", () => {
    // #given a legacy fixture with no report version
    // #when it crosses the current API boundary
    const parsed = RunManifestSchema.parse(run.manifest);
    // #then absence is preserved
    expect(parsed.validation.split_report_version).toBeUndefined();
  });

  it("refuses an unknown split reporting version", () => {
    // #given an unsupported future report
    // #when the manifest is validated
    const parsed = RunManifestSchema.safeParse({
      ...run.manifest,
      validation: { ...run.manifest.validation, split_report_version: 999 },
    });
    // #then the client does not accept unrecognised provenance
    expect(parsed.success).toBe(false);
  });

  it("accepts an explicit legacy version consistently with reproduction", () => {
    // #given an explicitly identified legacy reporting implementation
    // #when its manifest crosses the same boundary as an unversioned legacy run
    const parsed = RunManifestSchema.parse({
      ...run.manifest,
      validation: { ...run.manifest.validation, split_report_version: 1 },
    });
    // #then the known version is retained, not upgraded
    expect(parsed.validation.split_report_version).toBe(1);
  });
});
