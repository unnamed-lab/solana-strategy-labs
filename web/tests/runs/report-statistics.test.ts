import { readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { RunEnvelopeSchema } from "@/lib/contract";
import { buildRunView, tradeReturnBuckets } from "@/lib/view/runs";

describe("report statistics over complete trades", () => {
  it("counts every trade in the return distribution, not only the preview", async () => {
    // #given a run with 200 trades: 120 flat in the preview, 80 losers beyond it
    const fixture = JSON.parse(
      await readFile(path.join(process.cwd(), "fixtures/run-synthetic.json"), "utf8"),
    ) as {
      result: {
        trades: Record<string, unknown>[];
        metrics: Record<string, unknown>;
      };
    };
    const template = fixture.result.trades[0];
    if (!template) throw new Error("Synthetic fixture needs a trade template");
    const flat = { ...template, pnl_usd: 0, entry_notional_usd: 100, exit_notional_usd: 100 };
    const loser = { ...template, pnl_usd: -30, entry_notional_usd: 100, exit_notional_usd: 70 };
    fixture.result.trades = [
      ...Array.from({ length: 120 }, () => ({ ...flat })),
      ...Array.from({ length: 80 }, () => ({ ...loser })),
    ];
    fixture.result.metrics = {
      ...fixture.result.metrics,
      trade_count: 200,
      winning_trades: 0,
      losing_trades: 80,
    };
    const run = RunEnvelopeSchema.parse(fixture);

    // #when the run view and report buckets are built
    const view = buildRunView({ run, pools: new Map(), code: "R-test" });
    const buckets = tradeReturnBuckets([view]);

    // #then the histogram covers all 200 trades and wins/losses stay complete
    expect(buckets.reduce((total, bucket) => total + bucket.value, 0)).toBe(200);
    expect(buckets.find((bucket) => bucket.label === "-25%")?.value).toBe(80);
    expect(view.trades).toBe(200);
    expect(view.losses).toBe(80);
  });
});
