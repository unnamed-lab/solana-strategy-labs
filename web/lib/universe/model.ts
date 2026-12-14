import type { DiscoveryPool, NativePoolInterval } from "@/lib/contract/discovery";
import { formatCompactUsd, formatDuration, formatPrice } from "@/lib/format";

const SORT_KEYS = {
  liquidity: "liquidity_usd", volume: "volume_h24_usd", newest: "created_at",
  price: "price_usd", change: "change_h24_pct",
} as const;

export function dollars(value: number | null, price = false): string {
  if (value === null) return "Unavailable";
  if (price) return `$${value < 0.0001 ? value.toPrecision(4) : formatPrice(value)}`;
  return value > 0 && value < 1 ? "<$1" : formatCompactUsd(value);
}

export function age(days: number | null): string {
  if (days === null || days < 0) return "Unknown";
  if (days < 1) return formatDuration(Math.floor(days * 86400));
  return `${Math.floor(days)}d`;
}

export function change(value: number | null): string {
  if (value === null) return "Unavailable";
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}%`;
}

export interface PoolFilters {
  query?: string;
  dex?: string;
  status?: string;
  minLiquidity?: number;
  minVolume?: number;
  sort?: string;
  direction?: "asc" | "desc";
  favourites?: ReadonlySet<string>;
}

export function uniquePools(pools: readonly DiscoveryPool[]): DiscoveryPool[] {
  const unique = new Map<string, DiscoveryPool>();
  for (const pool of pools) {
    const prior = unique.get(pool.id);
    if (!prior || pool.observed_at > prior.observed_at) unique.set(pool.id, pool);
  }
  return [...unique.values()];
}

export function filterPools(pools: readonly DiscoveryPool[], filters: PoolFilters): DiscoveryPool[] {
  const literal = filters.query?.trim() ?? "";
  const normalise = (text: string) => text.toLowerCase().replace(/\s*\/\s*/g, "/");
  const needle = normalise(literal);
  const { minLiquidity = 0, minVolume = 0 } = filters;
  const rows = uniquePools(pools).filter((pool) => {
    if (filters.dex && filters.dex !== "all" && pool.dex_id !== filters.dex) return false;
    if (filters.status && filters.status !== "all" && pool.status !== filters.status) return false;
    if (filters.favourites && !favouritePool(pool, filters.favourites)) return false;
    if (minLiquidity > 0 && (pool.liquidity_usd === null || pool.liquidity_usd < minLiquidity)) return false;
    if (minVolume > 0 && (pool.volume_h24_usd === null || pool.volume_h24_usd < minVolume)) return false;
    if (!needle) return true;
    const { base_token: base, quote_token: quote } = pool;
    const mints = [pool.address, base.address, quote.address];
    const address = literal.replace(/^solana[:_]/, "");
    if (mints.includes(address)) return true;
    if (/^[A-Za-z0-9]{32,44}$/.test(address)) return false;
    return [pool.name, pool.dex_id, pool.dex_name, base.symbol, quote.symbol, base.name, quote.name,
      `${base.symbol ?? ""}/${quote.symbol ?? ""}`].some((value) => value && normalise(value).includes(needle));
  });
  if (!filters.sort || !Object.hasOwn(SORT_KEYS, filters.sort)) return rows;
  const field = SORT_KEYS[filters.sort as keyof typeof SORT_KEYS];
  return rows.sort((left, right) => {
    const a = left[field], b = right[field];
    if (a === null) return b === null ? left.id.localeCompare(right.id) : 1;
    if (b === null) return -1;
    return (filters.direction === "asc" ? a - b : b - a) || left.id.localeCompare(right.id);
  });
}

export function pagePools(pools: readonly DiscoveryPool[], requested: number, size: number): { rows: DiscoveryPool[]; page: number; pages: number; start: number; end: number } {
  const safeSize = Math.max(1, Math.min(100, Number.isFinite(size) ? Math.floor(size) : 10));
  const pages = Math.max(1, Math.ceil(pools.length / safeSize));
  const page = Math.max(1, Math.min(pages, Number.isFinite(requested) ? Math.floor(requested) : 1));
  const offset = (page - 1) * safeSize;
  return { rows: pools.slice(offset, offset + safeSize), page, pages, start: pools.length ? offset + 1 : 0, end: Math.min(pools.length, offset + safeSize) };
}

export interface PoolSummary {
  count: number; active: number | null; assessed: number;
  volume: number | null; volumeCount: number; liquidity: number | null;
  liquidityCount: number; medianAge: number | null; ageCount: number;
}

export function summarisePools(input: readonly DiscoveryPool[], now: number): PoolSummary {
  const pools = uniquePools(input);
  const volume = pools.flatMap((pool) => pool.volume_h24_usd === null ? [] : [pool.volume_h24_usd]);
  const liquidity = pools.flatMap((pool) => pool.liquidity_usd === null ? [] : [pool.liquidity_usd]);
  const ages = pools.flatMap((pool) => pool.created_at === null || pool.created_at > now ? [] : [(now - pool.created_at) / 86400]).sort((a, b) => a - b);
  const middle = Math.floor(ages.length / 2);
  const assessed = pools.filter((pool) => pool.status !== "unknown").length;
  return { count: pools.length, assessed, ageCount: ages.length,
    active: assessed ? pools.filter((pool) => pool.status === "active").length : null,
    volume: volume.length ? volume.reduce((a, b) => a + b, 0) : null, volumeCount: volume.length,
    liquidity: liquidity.length ? liquidity.reduce((a, b) => a + b, 0) : null, liquidityCount: liquidity.length,
    medianAge: ages.length ? ((ages[middle] ?? 0) + (ages[Math.floor((ages.length - 1) / 2)] ?? 0)) / 2 : null };
}

export function labPoolHref(pool: DiscoveryPool, timeframe: NativePoolInterval): string {
  const query = new URLSearchParams({ pool: pool.pool_id, network: pool.network, dex: pool.dex_id ?? "",
    base: pool.base_token.address ?? "", quote: pool.quote_token.address ?? "", timeframe, source: "coingecko" });
  return `/lab?${query}`;
}

export function favouritePool(pool: DiscoveryPool, favourites: ReadonlySet<string>): boolean {
  return favourites.has(pool.id) || favourites.has(pool.pool_id) || favourites.has(`solana_${pool.pool_id}`);
}
