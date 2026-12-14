import { describe, expect, it } from "vitest";

import {
  AnchorConfirmResponseSchema,
  AnchorPrepareResponseSchema,
  AnchorVerifyResponseSchema,
  ForwardReceiptSchema,
  ForwardSessionDocumentSchema,
} from "@/lib/contract";

const HASH = "a".repeat(64);
const ADDRESS = "11111111111111111111111111111111";

describe("anchor and forward paper contracts", () => {
  it("accepts a prepare response naming the exact memo", () => {
    // #given / #when / #then
    expect(
      AnchorPrepareResponseSchema.parse({
        run_id: "run_1",
        memo: "SL1:run_1:0123456789abcdef0123456789abcdef",
        memo_program_id: "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
        cluster: "devnet",
        result_hash: HASH,
      }).cluster,
    ).toBe("devnet");
  });

  it("accepts an unmatched verify result with empty hashes", () => {
    // #given / #when / #then
    expect(
      AnchorVerifyResponseSchema.parse({
        signature: "5".repeat(80),
        cluster: "devnet",
        run_id: null,
        memo: null,
        stored_hash: null,
        recomputed_hash: null,
        match: false,
        explorer_url: "https://explorer.solana.com/tx/x?cluster=devnet",
      }).match,
    ).toBe(false);
  });

  it("accepts a confirm response", () => {
    expect(
      AnchorConfirmResponseSchema.parse({
        run_id: "run_1",
        signature: "5".repeat(80),
        cluster: "devnet",
        confirmed_at: 1760000000,
      }).run_id,
    ).toBe("run_1");
  });

  it("accepts a stopping forward session document", () => {
    // #given / #when / #then
    const document = ForwardSessionDocumentSchema.parse({
      id: "paper_1",
      status: "stopping",
      revision: 3,
      started_at: 1760000000,
      simulation_only: true,
      strategy_name: "test",
      strategy_version: "1.0.0",
      saved_id: "saved_1",
      saved_revision: 2,
      strategy_hash: HASH,
      first_open_ts: 1760000900,
      last_processed_ts: null,
      last_data_at: 1760000000,
      data_status: "current",
      next_bar_at: 1760001800,
      account: {
        cash_usd: 10000,
        equity_usd: 10000,
        peak_usd: 10000,
        realised_usd: 0,
        fees_usd: 0,
        risk_state: "ACTIVE",
        pending: null,
      },
      market: {
        pool_id: ADDRESS,
        dex: "raydium",
        base_mint: ADDRESS,
        quote_mint: ADDRESS,
        decimals: 6,
        fee_bps: 25,
      },
    });
    expect(document.status).toBe("stopping");
    expect(
      ForwardReceiptSchema.parse({ session_id: "paper_1", status: "paused", revision: 2 }).revision,
    ).toBe(2);
  });
});
