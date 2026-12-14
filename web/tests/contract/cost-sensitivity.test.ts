import { describe, expect, it } from "vitest";

import run from "@/fixtures/run-synthetic.json";
import { CreateRunRequestSchema, PaperCreateRequestSchema, RunManifestSchema } from "@/lib/contract";

describe("CPMM cost sensitivity provenance", () => {
  it("preserves the recorded method and any compounded baseline factor", () => {
    // #given a previously stressed cost model used as the next run's baseline
    const { validation, cost_model } = run.manifest;
    // #when
    const parsed = RunManifestSchema.parse({
      ...run.manifest,
      cost_model: {
        ...cost_model,
        slippage_model: "cpmmLiquidity",
        liquidity_usd: 100_000,
        cpmm_impact_multiplier: 1.5,
      },
      validation: { ...validation, cost_sensitivity: { ...validation.cost_sensitivity, version: 2 } },
    });
    // #then
    expect(parsed).toMatchObject({
      validation: { cost_sensitivity: { version: 2 } },
      cost_model: { cpmm_impact_multiplier: 1.5 },
    });
  });

  it("keeps the recorded impact factor out of run and paper inputs", () => {
    // #given ordinary costs are valid for both requests
    const request = {
      strategy: JSON.parse(run.manifest.strategy),
      universe_id: "synthetic",
      costs: { ...run.manifest.cost_model, slippage_model: "cpmmLiquidity", liquidity_usd: 100_000 },
    };
    // #when an output-only factor is submitted
    const changed = { ...request, costs: { ...request.costs, cpmm_impact_multiplier: 1.5 } };
    // #then
    for (const schema of [CreateRunRequestSchema, PaperCreateRequestSchema]) {
      expect(schema.safeParse(request).success).toBe(true);
      expect(schema.safeParse(changed).success).toBe(false);
    }
  });

  it("keeps the original unversioned evidence readable without assigning a new method", () => {
    // #given / #when
    const parsed = RunManifestSchema.parse(run.manifest);
    // #then
    expect(parsed.validation.cost_sensitivity).toEqual(run.manifest.validation.cost_sensitivity);
    expect(parsed.cost_model).toEqual(run.manifest.cost_model);
  });

  it("rejects an unknown method", () => {
    // #given
    const { validation } = run.manifest;
    // #when
    const result = RunManifestSchema.safeParse({
      ...run.manifest,
      validation: { ...validation, cost_sensitivity: { ...validation.cost_sensitivity, version: 3 } },
    });
    // #then
    expect(result.success).toBe(false);
  });
});
