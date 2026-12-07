import type { IconComponent } from "@web3icons/react";
import {
  NetworkSolana,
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

/*
 * Crypto marks. The library covers the majors; a long-tail symbol it does not
 * know falls back to a two-letter tile rather than a wrong logo, because a
 * mismatched token mark is worse than an initial.
 */

const TOKEN_ICONS: Record<string, IconComponent> = {
  SOL: TokenSOL,
  USDC: TokenUSDC,
  USDT: TokenUSDT,
  JUP: TokenJUP,
  POPCAT: TokenPOPCAT,
  RAY: TokenRAY,
  PYTH: TokenPYTH,
  MSOL: TokenMSOL,
  MEME: TokenMEME,
};

export function TokenIcon({
  symbol,
  size = 18,
  className,
}: {
  symbol: string | null | undefined;
  size?: number;
  className?: string;
}) {
  const key = (symbol ?? "").trim().toUpperCase();
  const Icon = TOKEN_ICONS[key];

  if (Icon !== undefined) {
    return <Icon size={size} variant="branded" className={className} aria-hidden />;
  }

  const label = key.length === 0 ? "?" : key.slice(0, 2);
  return (
    <span
      aria-hidden
      className={[
        "grid shrink-0 place-items-center rounded-full bg-surface-3 font-semibold uppercase leading-none text-accent",
        className ?? "",
      ].join(" ")}
      style={{ width: size, height: size, fontSize: Math.max(7, Math.round(size * 0.44)) }}
    >
      {label}
    </span>
  );
}

/** Base and quote marks for a pool, side by side. */
export function TokenPair({
  base,
  quote,
  size = 16,
  className,
}: {
  base: string | null | undefined;
  quote: string | null | undefined;
  size?: number;
  className?: string;
}) {
  return (
    <span className={["flex shrink-0 items-center gap-1", className ?? ""].join(" ")}>
      <TokenIcon symbol={base} size={size} />
      <TokenIcon symbol={quote} size={size} />
    </span>
  );
}

export function SolanaMark({ size = 16, className }: { size?: number; className?: string }) {
  return <NetworkSolana size={size} variant="branded" className={className} aria-hidden />;
}
