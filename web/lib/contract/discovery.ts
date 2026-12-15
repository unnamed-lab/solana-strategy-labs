import { z } from "zod";

const address = z.string().regex(/^[1-9A-HJ-NP-Za-km-z]{32,44}$/);
const nonnegative = z.number().finite().nonnegative();
const epoch = nonnegative.int().max(253402300799);
const token = z.strictObject({
  address: address.nullable(), symbol: z.string().max(40).nullable(), name: z.string().max(160).nullable(),
  image_url: z.url().refine((value) => {
    const url = URL.parse(value);
    return url?.protocol === "https:" && !url.username && !url.password && !url.port &&
      ["assets.geckoterminal.com", "coin-images.coingecko.com", "assets.coingecko.com"].includes(url.hostname);
  }).nullable(),
});

export const NATIVE_POOL_INTERVALS = ["1m", "5m", "15m", "1h", "4h", "12h", "1d"] as const;
export const NativePoolIntervalSchema = z.enum(NATIVE_POOL_INTERVALS);
export type NativePoolInterval = z.infer<typeof NativePoolIntervalSchema>;
export const DiscoveryPoolSchema = z.strictObject({
  id: z.string(), pool_id: address, network: z.literal("solana"), address,
  name: z.string().max(160).nullable(), dex_id: z.string().max(128).nullable(), dex_name: z.string().max(160).nullable(),
  base_token: token, quote_token: token, created_at: epoch.nullable(),
  price_usd: z.number().finite().positive().nullable(), change_h24_pct: z.number().finite().nullable(),
  volume_h24_usd: nonnegative.nullable(), liquidity_usd: nonnegative.nullable(),
  buys_h24: nonnegative.int().nullable(), sells_h24: nonnegative.int().nullable(),
  observed_at: epoch, issues: z.array(z.string()), status: z.enum(["active", "inactive", "unknown"]), stale: z.boolean(),
}).refine((pool) => pool.id === `solana:${pool.address}` && pool.pool_id === pool.address, { message: "Pool identity does not match its network and address" });
export type DiscoveryPool = z.infer<typeof DiscoveryPoolSchema>;

export const DiscoveryDocumentSchema = z.strictObject({
  dataset: z.string(), network: z.literal("solana"), source: z.literal("coingecko"), cache_only: z.literal(true),
  available: z.boolean(), observed_at: epoch.nullable(), newest_observation: epoch.nullable(), stale: z.boolean(),
  pools: z.array(DiscoveryPoolSchema).max(200),
  preview_ids: z.array(address).max(200).optional(),
  summary: z.strictObject({ pools: nonnegative.int(), active: nonnegative.int(), inactive: nonnegative.int(), unknown: nonnegative.int(),
    volume_h24_usd: nonnegative.nullable(), volume_observations: nonnegative.int(), liquidity_usd: nonnegative.nullable(),
    liquidity_observations: nonnegative.int(), median_age_days: nonnegative.nullable(), age_observations: nonnegative.int(),
  }).nullable(),
  skipped: nonnegative.int(), pages: nonnegative.int().max(10), provider_has_more: z.boolean(), notice: z.string(), dexes: z.array(z.string()),
});
export type DiscoveryDocument = z.infer<typeof DiscoveryDocumentSchema>;

export const PoolDetailSchema = z.strictObject({
  pool: DiscoveryPoolSchema, cache_only: z.literal(true), source: z.literal("coingecko"), as_of: epoch,
  history: z.array(z.strictObject({ tf: z.string(), n: nonnegative.int(), first_ts: epoch.nullable(), last_ts: epoch.nullable() })),
});
export type PoolDetail = z.infer<typeof PoolDetailSchema>;
