"""Explicit, cache-first admission of one historical Solana pool window."""

from __future__ import annotations

import asyncio
import sqlite3
import time
from threading import Lock
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.research import ResearchTimeframe
from strategy_lab.api.strategies import _mutation_guard
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CandleOrderError, CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.datasets import (
    DatasetWindow,
    describe_asset_dataset,
    describe_dataset,
    history_chunks,
)
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.ingest.limiter import RetryPolicy
from strategy_lab.ingest.models import Interval, PoolMeta
from strategy_lab.ingest.universe_models import ADDRESS_LIKE, ADDRESS_PATTERN, canonical_address
from strategy_lab.ingest.universe_store import UniverseStore
from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore
from strategy_lab.markets.store import initialise as initialise_markets
from strategy_lab.timeframes import Timeframe

router = APIRouter(prefix="/api/research", tags=["research"])
# One API process owns the shared SQLite cache. Concurrent loads retry from
# coverage rather than dispatching duplicate provider pages.
_importing = Lock()
MAX_ATTEMPTS = 42


def _remaining(connection: sqlite3.Connection, limit: int, now: int) -> int:
    used = connection.execute(
        "SELECT COUNT(*) FROM api_ledger WHERE ts >= ? AND source='rest' "
        "AND (endpoint LIKE '/onchain/networks/solana/pools/%' "
        "OR endpoint='/onchain/search/pools' "
        "OR endpoint LIKE '/coins/%/ohlc/range' OR endpoint='/search')",
        (now - 3600,),
    ).fetchone()[0]
    return limit - int(used)


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=100)
    page: int = Field(default=1, ge=1, le=10)


@router.post("/discovery")
async def discover_pools(
    body: DiscoveryRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Private, explicit metadata lookup. Only the raw response and quota ledger persist."""
    _mutation_guard(request, connection, settings, csrf)
    if settings.restricted or not settings.has_api_key:
        raise ApiError(503, "discovery_offline", "Discovery is offline. Search cached pools.")
    query = body.q.removeprefix("solana_").removeprefix("solana:")
    address = bool(ADDRESS_PATTERN.fullmatch(query))
    if not query.isprintable() or (
        (query != body.q or ADDRESS_LIKE.fullmatch(query)) and not address
    ):
        raise ApiError(422, "invalid_search", "Enter a token name, symbol or Solana address.")
    if not _importing.acquire(blocking=False):
        raise ApiError(409, "discovery_busy", "Another data request is running. Retry shortly.")
    try:
        ledger = ApiLedger(connection)
        limit = _remaining(connection, settings.web_history_hourly_limit, int(time.time()))
        # The adapter serves fresh raw cache hits before checking its dispatch ceiling.
        attempts = max(0, min(limit, 2, settings.coingecko_max_attempts))
        async with (
            CoinGeckoClient(
                settings,
                CandleCache(connection),
                ledger,
                retry=RetryPolicy(max_attempts=max(1, attempts)),
                max_total_attempts=attempts,
            ) as client,
            asyncio.timeout(25),
        ):
            page = await client.fetch_discovery_page("search", query=query, page=body.page)
        if not page.pools and page.skipped:
            raise CoinGeckoError("Invalid search results")
        now = int(time.time())
        pools = [
            UniverseStore.public_pool(pool, now=now)
            for pool in page.pools
            if not address
            or query in (pool.address, pool.base_token.address, pool.quote_token.address)
        ]
        return {
            "q": body.q,
            "page": body.page,
            "source": "coingecko",
            "network": "solana",
            "cache_hit": client.dispatched_attempts == 0,
            "observed_at": page.observed_at,
            "has_more": page.raw_count == 20 and body.page < 10,
            "skipped": page.skipped + len(page.pools) - len(pools),
            "pools": pools,
        }
    except BudgetRefused as exc:
        raise ApiError(429, "discovery_limit", "Data budget reached. Use cached pools.") from exc
    except TimeoutError as exc:
        raise ApiError(504, "discovery_timeout", "Discovery timed out. Retry the search.") from exc
    except CoinGeckoError as exc:
        if limit <= 0:
            raise ApiError(
                429, "discovery_limit", "Hourly data limit reached. Retry later."
            ) from exc
        if exc.status in (401, 403, 404):
            raise ApiError(
                403,
                "discovery_unsupported",
                "Pool search is unavailable with this provider access. Use cached pools.",
            ) from exc
        if exc.status == 429:
            raise ApiError(429, "discovery_limit", "CoinGecko is busy. Retry later.") from exc
        raise ApiError(
            502, "discovery_failed", "CoinGecko search failed. Retry the search."
        ) from exc
    finally:
        _importing.release()


class PoolHistoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    pool_id: str = Field(max_length=51)
    base_mint: str | None = Field(default=None, pattern=r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
    quote_mint: str | None = Field(default=None, pattern=r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
    timeframe: ResearchTimeframe
    start: int = Field(ge=0)
    end: int = Field(gt=0)

    def check_identity(self, meta: PoolMeta) -> None:
        if (
            meta.network != "solana"
            or meta.address != canonical_address(self.pool_id)
            or meta.pool_id != meta.address
            or (
                self.base_mint and self.base_mint != (meta.base_token or "").removeprefix("solana_")
            )
            or (
                self.quote_mint
                and self.quote_mint != (meta.quote_token or "").removeprefix("solana_")
            )
        ):
            raise ApiError(
                409,
                "identity_changed",
                "Pool identity changed. Check both mints and select the pool again.",
            )


@router.post("/history")
async def load_pool_history(
    body: PoolHistoryRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Fetch only uncovered intervals. No forced refresh, provider URL or bulk mode."""
    _mutation_guard(request, connection, settings, csrf)
    if bool(body.base_mint) != bool(body.quote_mint):
        raise ApiError(422, "invalid_identity", "Select a pool with both token mints.")
    now = int(time.time())
    tf = Timeframe(body.timeframe)
    try:
        pool = canonical_address(body.pool_id)
        window = DatasetWindow(start=body.start, end=body.end)
    except ValueError as exc:
        raise ApiError(422, "invalid_history", "Choose a Solana pool and up to 366 days.") from exc
    if window.start % tf.seconds or window.end % tf.seconds or window.end + 15 > now:
        raise ApiError(422, "invalid_history", "Use aligned UTC dates and closed candles only.")
    cache = CandleCache(connection)
    known = cache.get_pool(pool)
    if known:
        body.check_identity(known)
    elif connection.execute(
        "SELECT 1 FROM pools WHERE network='solana' "
        "AND (base_token IN (?,?) OR quote_token IN (?,?)) LIMIT 1",
        (pool, f"solana_{pool}", pool, f"solana_{pool}"),
    ).fetchone():
        raise ApiError(
            422, "token_mint", "This is a token mint. Search for it and select a pool first."
        )
    parts = history_chunks(window)
    missing = [gap for part in parts for gap in cache.missing(pool, tf, part)]
    if missing or known is None:
        if not settings.has_api_key:
            raise ApiError(503, "history_offline", "New imports are offline. Use a cached range.")
        if settings.coingecko_plan == "demo" and missing and missing[0].start < now - 180 * 86400:
            raise ApiError(
                422, "history_limit", "Choose a range in the last 180 days on this plan."
            )
        if not _importing.acquire(blocking=False):
            raise ApiError(409, "history_busy", "A history load is running. Retry shortly.")
        try:
            allowance = min(
                MAX_ATTEMPTS, _remaining(connection, settings.web_history_hourly_limit, now)
            )
            page_seconds = tf.seconds * 1000
            planned = sum(
                (part.end - part.start + page_seconds - 1) // page_seconds for part in missing
            )
            planned += int(known is None)
            if allowance < planned:
                raise ApiError(
                    429,
                    "history_limit",
                    "Hourly data limit reached. Use cached dates or retry later.",
                )
            async with (
                asyncio.timeout(100),
                CoinGeckoClient(
                    settings, cache, ApiLedger(connection), max_total_attempts=allowance
                ) as client,
            ):
                if known is None:
                    snapshot = await client.fetch_market_pool(pool)
                    if not snapshot.base_token.address or not snapshot.quote_token.address:
                        raise CoinGeckoError("Incomplete token identity")
                    body.check_identity(
                        PoolMeta(
                            pool_id=snapshot.pool_id,
                            address=snapshot.address,
                            network=snapshot.network,
                            base_token=snapshot.base_token.address,
                            quote_token=snapshot.quote_token.address,
                        )
                    )
                    UniverseStore(connection).save_pool(snapshot)
                for gap in missing:
                    await client.fetch_pool_ohlcv(pool, tf, start=gap.start, end=gap.end)
        except BudgetRefused as exc:
            raise ApiError(
                429, "history_limit", "Data budget reached. Choose cached history."
            ) from exc
        except TimeoutError as exc:
            raise ApiError(
                504, "history_timeout", "History timed out. Retry or shorten the range."
            ) from exc
        except CandleOrderError as exc:
            raise ApiError(502, exc.code, str(exc)) from exc
        except CoinGeckoError as exc:
            if exc.status == 404:
                raise ApiError(
                    404,
                    "unknown_pool",
                    "Pool not indexed. Check the Solana pool address, not the token mint.",
                ) from exc
            if exc.status == 429:
                raise ApiError(
                    429, "history_limit", "Provider busy. Retry later or use cached dates."
                ) from exc
            raise ApiError(
                502,
                "history_unavailable",
                "CoinGecko could not supply this history. Retry or choose a shorter range.",
            ) from exc
        finally:
            _importing.release()
    try:
        dataset, _ = describe_dataset(connection, pool, tf, window, now=now)
    except ValueError as exc:
        raise ApiError(
            422, "invalid_dataset", "Invalid candles. Choose another pool or period."
        ) from exc
    return {"dataset": dataset, "cache_hit": not missing and known is not None}


class AssetHistoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    coin_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,127}$")
    symbol: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=300)
    timeframe: Literal["1h", "1d"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)


def _coin_chunks(window: DatasetWindow, tf: Timeframe, present: set[int]) -> list[Interval]:
    """Missing ranges split to provider caps: hourly 31 days, daily 180."""
    step = tf.seconds
    cap = 31 * 86_400 if tf is Timeframe.H1 else 180 * 86_400
    chunks: list[Interval] = []
    cursor = window.start
    while cursor < window.end:
        if cursor in present:
            cursor += step
            continue
        missing_end = cursor
        while missing_end < window.end and missing_end not in present:
            missing_end += step
        chunk_start = cursor
        while chunk_start < missing_end:
            chunk_end = min(chunk_start + cap, missing_end)
            chunks.append(Interval(chunk_start, chunk_end))
            chunk_start = chunk_end
        cursor = missing_end
    return chunks


@router.post("/asset-history")
async def load_asset_history(
    body: AssetHistoryRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Fetch only missing native coin OHLC chunks. No volume is invented."""
    _mutation_guard(request, connection, settings, csrf)
    now = int(time.time())
    tf = Timeframe(body.timeframe)
    try:
        window = DatasetWindow(start=body.start, end=body.end)
    except ValueError as exc:
        raise ApiError(422, "invalid_history", "Choose an asset and up to 366 days.") from exc
    if window.start % tf.seconds or window.end % tf.seconds or window.end + 15 > now:
        raise ApiError(422, "invalid_history", "Use aligned UTC dates and closed candles only.")
    initialise_markets(connection)
    store = MarketStore(connection)
    asset_id = f"coingecko:crypto:{body.coin_id}"
    asset = store.asset(asset_id)
    present = (
        {
            bar.ts
            for bar in store.candles_range(asset_id, tf.value, start=window.start, end=window.end)
        }
        if asset is not None
        else set()
    )
    chunks = _coin_chunks(window, tf, present)
    if chunks:
        if not settings.has_api_key:
            raise ApiError(503, "history_offline", "New imports are offline. Use a cached range.")
        if not _importing.acquire(blocking=False):
            raise ApiError(409, "history_busy", "A history load is running. Retry shortly.")
        try:
            allowance = min(
                MAX_ATTEMPTS, _remaining(connection, settings.web_history_hourly_limit, now)
            )
            if allowance < len(chunks):
                raise ApiError(
                    429,
                    "history_limit",
                    "Hourly data limit reached. Use cached dates or retry later.",
                )
            async with (
                asyncio.timeout(100),
                CoinGeckoClient(
                    settings,
                    CandleCache(connection),
                    ApiLedger(connection),
                    max_total_attempts=allowance,
                ) as client,
            ):
                # A new catalogue identity is persisted only after the provider
                # answers for this coin id. A failed load leaves no row behind
                # for the catalogue search to present as fact.
                for chunk in chunks:
                    raw_bars = await client.fetch_coin_ohlc(
                        body.coin_id, tf.value, start=chunk.start, end=chunk.end
                    )
                    bars = [
                        MarketCandle(
                            ts=int(row[0]),
                            o=float(row[1]),
                            h=float(row[2]),
                            l=float(row[3]),
                            c=float(row[4]),
                        )
                        for row in raw_bars
                    ]
                    if bars:
                        if asset is None:
                            if not body.symbol or not body.name:
                                raise ApiError(
                                    422,
                                    "unknown_asset",
                                    "Search for this asset first, then load its history.",
                                )
                            asset = MarketAsset(
                                id=asset_id,
                                provider_asset_id=body.coin_id,
                                symbol=body.symbol.upper(),
                                name=body.name,
                                kind="crypto",
                                currency="USD",
                                rank=None,
                                provider="coingecko",
                                updated_at=now,
                            )
                            store.save_assets([asset])
                        store.save_candles(
                            asset,
                            tf.value,
                            bars,
                            retrieved_at=int(time.time()),
                            volume_unit="unavailable",
                        )
                if asset is None:
                    # The provider answered with no bars in range. Describe the
                    # empty result without persisting an identity.
                    if not body.symbol or not body.name:
                        raise ApiError(
                            422,
                            "unknown_asset",
                            "Search for this asset first, then load its history.",
                        )
                    asset = MarketAsset(
                        id=asset_id,
                        provider_asset_id=body.coin_id,
                        symbol=body.symbol.upper(),
                        name=body.name,
                        kind="crypto",
                        currency="USD",
                        rank=None,
                        provider="coingecko",
                        updated_at=now,
                    )
        except BudgetRefused as exc:
            raise ApiError(
                429, "history_limit", "Data budget reached. Choose cached history."
            ) from exc
        except TimeoutError as exc:
            raise ApiError(
                504, "history_timeout", "History timed out. Retry or shorten the range."
            ) from exc
        except ValueError as exc:
            raise ApiError(
                422,
                "invalid_identity",
                "The asset identity is not usable. Search and select it again.",
            ) from exc
        except CoinGeckoError as exc:
            if exc.status == 404:
                raise ApiError(
                    404,
                    "unknown_asset",
                    "CoinGecko does not index this coin id. Search and select a listed asset.",
                ) from exc
            if exc.status == 429:
                raise ApiError(
                    429, "history_limit", "Provider busy. Retry later or use cached dates."
                ) from exc
            raise ApiError(
                502,
                "history_unavailable",
                "CoinGecko could not supply this history. Retry or choose a shorter range.",
            ) from exc
        finally:
            _importing.release()
    assert asset is not None
    try:
        dataset, _ = describe_asset_dataset(connection, asset, tf, window, now=now)
    except ValueError as exc:
        raise ApiError(
            422, "invalid_dataset", "Invalid candles. Choose another asset or period."
        ) from exc
    return {"dataset": dataset, "cache_hit": not chunks}
