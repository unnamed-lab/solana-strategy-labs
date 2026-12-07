import type { IconComponent } from "@web3icons/react";
import {
  NetworkSolana,
  TokenBTC,
  TokenDOGE,
  TokenETH,
  TokenJUP,
  TokenMEME,
  TokenMSOL,
  TokenPOPCAT,
  TokenPYTH,
  TokenRAY,
  TokenSOL,
  TokenUSDC,
  TokenUSDT,
} from "@web3icons/react";

import { monogramFor, resolveTokenIdentity, tintFor } from "@/lib/tokens";

/*
 * Crypto marks. Only symbols this package actually ships a mark for are mapped:
 * a long-tail symbol it does not know gets a tinted monogram rather than a
 * wrong logo, because a mismatched token mark is worse than an initial.
 *
 * The package has no BONK, WIF, MEW or SLERF mark, so those stay monograms. The
 * Ledger icon set was evaluated and not adopted: it declares react-native and
 * three Lumen UI packages as peers and needs a registry build step, which is a
 * design system this web app does not otherwise use.
 */
const TOKEN_ICONS: Readonly<Record<string, IconComponent>> = {
  SOL: TokenSOL,
  USDC: TokenUSDC,
  USDT: TokenUSDT,
  BTC: TokenBTC,
  ETH: TokenETH,
  DOGE: TokenDOGE,
  JUP: TokenJUP,
  POPCAT: TokenPOPCAT,
  RAY: TokenRAY,
  PYTH: TokenPYTH,
  MSOL: TokenMSOL,
  MEME: TokenMEME,
};

export function TokenIcon({
  symbol,
  mint,
  size = 18,
  className,
}: {
  symbol: string | null | undefined;
  /** The pool token's mint, when the row carries one. Used to confirm identity. */
  mint?: string | null;
  size?: number;
  className?: string;
}) {
  const resolution = resolveTokenIdentity(symbol, mint);
  const key = resolution.kind === "conflict" ? "" : resolution.symbol;
  const Icon = resolution.kind === "conflict" ? undefined : TOKEN_ICONS[key];
  const title =
    resolution.kind === "conflict"
      ? resolution.reason
      : key === ""
        ? "Unknown token"
        : key;

  if (Icon !== undefined) {
    return (
      <span title={title} className={["inline-flex shrink-0", className ?? ""].join(" ")}>
        <Icon size={size} variant="branded" aria-hidden />
      </span>
    );
  }

  const tint = tintFor(key === "" ? "?" : key);
  return (
    <span
      aria-hidden
      title={title}
      className={["grid shrink-0 place-items-center rounded-full font-semibold uppercase leading-none", className ?? ""].join(
        " ",
      )}
      style={{
        width: size,
        height: size,
        fontSize: Math.max(7, Math.round(size * 0.44)),
        backgroundColor: tint.background,
        color: tint.foreground,
      }}
    >
      {monogramFor(key)}
    </span>
  );
}

/** Base and quote marks for a pool, side by side. */
export function TokenPair({
  base,
  quote,
  baseMint,
  quoteMint,
  size = 16,
  className,
}: {
  base: string | null | undefined;
  quote: string | null | undefined;
  baseMint?: string | null;
  quoteMint?: string | null;
  size?: number;
  className?: string;
}) {
  return (
    <span className={["flex shrink-0 items-center gap-1", className ?? ""].join(" ")}>
      <TokenIcon symbol={base} mint={baseMint} size={size} />
      <TokenIcon symbol={quote} mint={quoteMint} size={size} />
    </span>
  );
}

export function SolanaMark({ size = 16, className }: { size?: number; className?: string }) {
  return <NetworkSolana size={size} variant="branded" className={className} aria-hidden />;
}
