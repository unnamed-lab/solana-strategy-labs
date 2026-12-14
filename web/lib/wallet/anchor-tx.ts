import { Connection, PublicKey, Transaction, TransactionInstruction } from "@solana/web3.js";

import type { SolanaCluster } from "@/lib/contract/primitives";

/**
 * One SPL Memo instruction, built in the browser and signed by the user's
 * wallet. The server never sees a key, and confirm reads the transaction
 * back before believing the signature.
 */

export const CLUSTER_ENDPOINTS: Record<SolanaCluster, string> = {
  devnet: "https://api.devnet.solana.com",
  "mainnet-beta": "https://api.mainnet-beta.solana.com",
};

export interface AnchorWallet {
  publicKey: PublicKey;
  signAndSendTransaction?: (transaction: Transaction) => Promise<string>;
  signTransaction?: (transaction: Transaction) => Promise<Transaction>;
}

export function buildAnchorTransaction(args: {
  payer: PublicKey;
  memo: string;
  memoProgramId: string;
  blockhash: string;
}): Transaction {
  const transaction = new Transaction({
    feePayer: args.payer,
    recentBlockhash: args.blockhash,
  });
  transaction.add(
    new TransactionInstruction({
      programId: new PublicKey(args.memoProgramId),
      keys: [],
      data: Buffer.from(args.memo, "utf8"),
    }),
  );
  return transaction;
}

export async function sendAnchorMemo(args: {
  wallet: AnchorWallet;
  cluster: SolanaCluster;
  memo: string;
  memoProgramId: string;
  endpoint?: string;
}): Promise<string> {
  const connection = new Connection(args.endpoint ?? CLUSTER_ENDPOINTS[args.cluster], "confirmed");
  const { blockhash } = await connection.getLatestBlockhash();
  const transaction = buildAnchorTransaction({
    payer: args.wallet.publicKey,
    memo: args.memo,
    memoProgramId: args.memoProgramId,
    blockhash,
  });
  if (args.wallet.signAndSendTransaction) {
    return args.wallet.signAndSendTransaction(transaction);
  }
  if (!args.wallet.signTransaction) {
    throw new Error("This wallet cannot sign transactions.");
  }
  const signed = await args.wallet.signTransaction(transaction);
  return connection.sendRawTransaction(signed.serialize());
}
