import { StrategySchema, type RunManifest, type Strategy } from "@/lib/contract";

/**
 * The manifest stores the strategy as canonical JSON, not as an object, so what
 * was run can be hashed byte for byte. Parse it rather than guess at it; a
 * malformed document is not worth crashing a results screen over.
 */
export function strategyOf(manifest: RunManifest): Strategy | null {
  try {
    return StrategySchema.parse(JSON.parse(manifest.strategy));
  } catch {
    return null;
  }
}

export function poolName(
  poolId: string,
  pools: ReadonlyArray<{ pool_id: string; base_symbol: string | null; quote_symbol: string | null }>,
): string {
  const pool = pools.find((candidate) => candidate.pool_id === poolId);
  if (pool === undefined || pool.base_symbol === null || pool.quote_symbol === null) {
    return `${poolId.slice(0, 10)}\u2026`;
  }
  return `${pool.base_symbol}/${pool.quote_symbol}`;
}
