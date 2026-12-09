import { readFile } from "node:fs/promises";
import path from "node:path";

import { beforeAll, describe, expect, it } from "vitest";

import { PoolsDocumentSchema, RunEnvelopeSchema, type RunEnvelope } from "@/lib/contract";
import { buildRunView } from "@/lib/view/runs";

let run: RunEnvelope;
let catalogue: Parameters<typeof buildRunView>[0]["pools"];

beforeAll(async () => {
  run = RunEnvelopeSchema.parse(
    JSON.parse(await readFile(path.join(process.cwd(), "fixtures/run-synthetic.json"), "utf8")),
  );
  const document = PoolsDocumentSchema.parse(
    JSON.parse(await readFile(path.join(process.cwd(), "fixtures/pools.json"), "utf8")),
  );
  catalogue = new Map(document.pools.map((pool) => [pool.pool_id, pool]));
});

describe("new run pool choices", () => {
  it("uses real allocation addresses rather than a portfolio result placeholder", () => {
    // #given
    const portfolio = {
      ...run,
      result: { ...run.result, pool_id: "portfolio" },
      manifest: {
        ...run.manifest,
        allocation: { ...run.manifest.allocation, pool_ids: ["pool_a", "pool_b"] },
      },
    };

    // #when
    const view = buildRunView({ run: portfolio, pools: new Map(), code: "R-test" });

    // #then
    expect(view.poolOptions).toEqual([
      { value: "pool_a", label: "pool_a" },
      { value: "pool_b", label: "pool_b" },
    ]);
  });

  it("labels a known pool with its own catalogue name and DEX", () => {
    // #given
    const poolId = run.manifest.allocation.pool_ids[0];
    const pool = poolId === undefined ? undefined : catalogue.get(poolId);
    if (pool === undefined) throw new Error("Synthetic fixtures need a matching catalogue pool");

    // #when
    const view = buildRunView({ run, pools: catalogue, code: "R-test" });

    // #then
    expect(view.poolOptions[0]).toEqual({
      value: pool.pool_id,
      label: pool.dex ? `${pool.name ?? pool.pool_id} · ${pool.dex}` : pool.name ?? pool.pool_id,
    });
  });

  it("does not invent a pool when the allocation is empty", () => {
    // #given
    const noPools = {
      ...run,
      manifest: { ...run.manifest, allocation: { ...run.manifest.allocation, pool_ids: [] } },
    };

    // #when
    const view = buildRunView({ run: noPools, pools: catalogue, code: "R-test" });

    // #then
    expect(view.poolOptions).toEqual([]);
  });
});
