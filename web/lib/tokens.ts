/**
 * Token identity for icons.
 *
 * A ticker alone is not identity: the same three letters can be a different
 * asset on another chain, or a copycat on this one. Where a pool row carries a
 * mint address we use it to confirm the symbol, and refuse the symbol's mark
 * when the mint is known to belong to something else. Unknown mints are treated
 * as a hint, not a conflict, because a long-tail mint will not be in this table.
 *
 * Only mints that have been verified by hand belong here. An unverified mint is
 * worse than no entry: it would put a real logo on the wrong asset.
 */

export interface VerifiedToken {
  symbol: string;
  name: string;
}

export const VERIFIED_SOLANA_MINTS: Readonly<Record<string, VerifiedToken>> = {
  So11111111111111111111111111111111111111112: { symbol: "SOL", name: "Solana" },
  EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v: { symbol: "USDC", name: "USD Coin" },
  Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB: { symbol: "USDT", name: "Tether" },
};

export type Resolution =
  | { kind: "confirmed"; symbol: string }
  | { kind: "conflict"; reason: string }
  | { kind: "unverified"; symbol: string };

/**
 * Confirm a symbol against a mint when one is available.
 *
 * `confirmed` means the symbol's own mark may be used. `unverified` means the
 * mint is not in the verified table, so the symbol is used as a hint and the
 * caller decides. `conflict` means the mint belongs to a different verified
 * asset, so the symbol's mark must not be used.
 */
export function resolveTokenIdentity(
  symbol: string | null | undefined,
  mint: string | null | undefined,
): Resolution {
  const cleaned = (symbol ?? "").trim().toUpperCase();
  if (mint === null || mint === undefined || mint === "") {
    return { kind: "unverified", symbol: cleaned };
  }
  const verified = VERIFIED_SOLANA_MINTS[mint];
  if (verified === undefined) {
    return { kind: "unverified", symbol: cleaned };
  }
  if (cleaned !== "" && verified.symbol !== cleaned) {
    return {
      kind: "conflict",
      reason: `mint ${mint.slice(0, 4)}…${mint.slice(-4)} is ${verified.symbol}, not ${cleaned}`,
    };
  }
  return { kind: "confirmed", symbol: verified.symbol };
}

const TINTS = [
  { background: "rgba(184,243,75,0.14)", foreground: "#c7f36f" },
  { background: "rgba(127,168,255,0.16)", foreground: "#9dbcff" },
  { background: "rgba(246,196,83,0.16)", foreground: "#f6c453" },
  { background: "rgba(255,107,125,0.16)", foreground: "#ff97a2" },
  { background: "rgba(126,224,196,0.16)", foreground: "#8ee6cd" },
  { background: "rgba(200,166,255,0.16)", foreground: "#d3b9ff" },
] as const;

/** A stable tint per symbol, so a long-tail token keeps one colour everywhere. */
export function tintFor(symbol: string): { background: string; foreground: string } {
  let hash = 0;
  for (let index = 0; index < symbol.length; index += 1) {
    hash = (hash * 31 + symbol.charCodeAt(index)) | 0;
  }
  const tint = TINTS[Math.abs(hash) % TINTS.length] ?? TINTS[0];
  return { background: tint.background, foreground: tint.foreground };
}

/** Two characters at most, and never a control character from a hostile name. */
export function monogramFor(symbol: string): string {
  const safe = symbol.replace(/[^\p{L}\p{N}]/gu, "");
  if (safe.length === 0) return "?";
  return safe.slice(0, 2).toUpperCase();
}
