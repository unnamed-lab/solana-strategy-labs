import { NativePoolIntervalSchema, type DiscoveryPool, type NativePoolInterval } from "@/lib/contract/discovery";

export interface LabPoolHints {
  pool?: string;
  network?: string;
  dex?: string;
  base?: string;
  quote?: string;
  timeframe?: string;
  source?: string;
}

export function validateLabHandoff(hints: LabPoolHints, pool: DiscoveryPool): { pool: DiscoveryPool; timeframe: NativePoolInterval } {
  const timeframe = NativePoolIntervalSchema.safeParse(hints.timeframe ?? "15m");
  if (!timeframe.success || hints.pool !== pool.pool_id || hints.network !== "solana" || hints.source !== "coingecko"
    || hints.dex && hints.dex !== pool.dex_id || hints.base && hints.base !== pool.base_token.address || hints.quote && hints.quote !== pool.quote_token.address) {
    throw new Error("The selected pool or interval could not be verified. No replacement market has been selected.");
  }
  return { pool, timeframe: timeframe.data };
}
