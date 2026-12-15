"""Explicit, cache-first admission of one historical Solana pool window."""

from __future__ import annotations

import asyncio
import sqlite3
import time
from threading import Lock
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.research import ResearchTimeframe
from strategy_lab.api.strategies import _mutation_guard
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CandleOrderError, CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.datasets import DatasetWindow, describe_dataset, history_chunks
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.ingest.limiter import RetryPolicy
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universe_models import ADDRESS_LIKE, ADDRESS_PATTERN, canonical_address
from strategy_lab.ingest.universe_store import UniverseStore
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
        "OR endpoint='/onchain/search/pools')",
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
