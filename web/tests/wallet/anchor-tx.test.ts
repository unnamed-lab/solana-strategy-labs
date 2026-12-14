import { Keypair } from "@solana/web3.js";
import { describe, expect, it } from "vitest";

import { buildAnchorTransaction } from "@/lib/wallet/anchor-tx";

const MEMO_PROGRAM = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr";

describe("anchor transaction", () => {
  it("builds exactly one memo instruction paid by the wallet", () => {
    // #given a payer and a fixed blockhash
    const payer = Keypair.generate().publicKey;
    const blockhash = Keypair.generate().publicKey.toBase58();
    const memo = "SL1:run_1:0123456789abcdef0123456789abcdef";

    // #when the transaction is built
    const transaction = buildAnchorTransaction({
      payer,
      memo,
      memoProgramId: MEMO_PROGRAM,
      blockhash,
    });

    // #then one instruction carries the memo bytes to the memo program
    expect(transaction.feePayer?.equals(payer)).toBe(true);
    expect(transaction.recentBlockhash).toBe(blockhash);
    expect(transaction.instructions).toHaveLength(1);
    const instruction = transaction.instructions[0];
    expect(instruction?.programId.toBase58()).toBe(MEMO_PROGRAM);
    expect(instruction?.keys).toHaveLength(0);
    expect(Buffer.from(instruction?.data ?? []).toString("utf8")).toBe(memo);
  });
});
