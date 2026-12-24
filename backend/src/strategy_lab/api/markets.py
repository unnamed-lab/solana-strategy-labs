"""Bounded cache-only browsing, plus one guarded live coin search.

Reads never call a provider and never write. The single POST search mirrors
pool discovery: session CSRF, the shared single-flight lock and hourly
allowance, a timeout, and plain named errors. A search hit proves identity
only, never historical coverage.
"""

from __future__ import annotations

import asyncio
import sqlite3
import time
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.capabilities import capabilities_for
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.datasets import coin_instrument_id
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.ingest.limiter import RetryPolicy
from strategy_lab.markets.models import MAX_TIMESTAMP, TIMEFRAMES, AssetKind, ChartTimeframe
from strategy_lab.markets.store import MarketStore
from strategy_lab.store import connect

router = APIRouter(prefix="/api/markets", tags=["markets"])

CATALOGUE_NOTICE = (
    "No cached market catalogue. An operator must run python -m strategy_lab.markets "
    "catalogue --provider crypto|stocks|forex --yes. Public browsing never calls a provider."
)
HISTORY_NOTICE = (
    "No cached history for this asset and interval. An operator must run "
    "python -m strategy_lab.markets candles --asset <id> --tf <timeframe> --yes."
)


def _store(settings: SettingsDep) -> Iterator[MarketStore | None]:
    if settings.database_url is None and not settings.db_file.is_file():
        yield None
        return
    connection: sqlite3.Connection | None = None
    try:
        connection = connect(settings.database, read_only=True, check_same_thread=False)
        connection.execute("BEGIN")
        store = MarketStore(connection)
        yield store if store.available() else None
    except (sqlite3.Error, ValidationError):
        raise ApiError(
            503, "market_cache_unavailable", "Market cache is unreadable. Contact the operator."
        ) from None
    finally:
        if connection is not None:
            connection.close()


MarketStoreDep = Annotated[MarketStore | None, Depends(_store)]


@router.get("/assets")
def assets(
    store: MarketStoreDep,
    kind: AssetKind | None = None,
    q: Annotated[str, Query(max_length=100)] = "",
    exchange: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
) -> dict[str, object]:
    if store is None:
        return {
            "assets": [],
            "total": 0,
            "has_more": False,
            "notice": CATALOGUE_NOTICE,
            "message": CATALOGUE_NOTICE,
            "limit": limit,
            "offset": offset,
            "cache_only": True,
            "chartOnly": True,
        }
    rows, total = store.search(kind=kind, query=q, exchange=exchange, limit=limit, offset=offset)
    kinds: tuple[AssetKind, ...] = (kind,) if kind is not None else ("crypto", "stock", "forex")
    catalogue_count = sum(store.counts(asset_kind)[0] for asset_kind in kinds)
    coverage = store.coverage([asset.id for asset in rows])
    assets = []
    for asset in rows:
        document = asset.public_document()
        if asset.kind == "crypto":
            document["history"] = coverage.get(asset.id, {})
        # Catalogue coverage proves presence, not completeness of any window:
        # backtestable intervals stay empty until dataset validation proves them.
        document["capabilities"] = capabilities_for(
            intervals_present=sorted(coverage.get(asset.id, {})),
            intervals_complete=[],
            volume_available=False,
            short_model="hypothetical_reference" if asset.kind == "crypto" else "none",
        )
        assets.append(document)
    return {
        "assets": assets,
        "total": total,
        "has_more": offset + len(rows) < total,
        "notice": CATALOGUE_NOTICE if catalogue_count == 0 else None,
        "message": CATALOGUE_NOTICE if catalogue_count == 0 else None,
        "limit": limit,
        "offset": offset,
        "cache_only": True,
        "chartOnly": True,
    }


@router.get("/candles")
def candles(
    store: MarketStoreDep,
    asset_id: Annotated[str, Query(min_length=1, max_length=256)],
    timeframe: ChartTimeframe = "15m",
    before: Annotated[int | None, Query(ge=1, le=MAX_TIMESTAMP)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 500,
) -> dict[str, object]:
    asset = store.asset(asset_id) if store is not None else None
    response: dict[str, object] = {
        "asset_id": asset_id,
        "timeframe": timeframe,
        "provider": asset.provider if asset is not None else None,
        "currency": asset.currency if asset is not None else None,
        "volume_unit": "unavailable",
        "retrieved_at": None,
        "candles": [],
        "has_more": False,
        "notice": HISTORY_NOTICE,
        "delay": "unknown",
        "asset": asset.public_document() if asset is not None else None,
        "source": asset.provider if asset is not None else None,
        "cache_only": True,
        "chartOnly": True,
        "timezone": "UTC",
        "adjustment": "none",
        "next_before": None,
        "message": HISTORY_NOTICE,
    }
    if asset is None or store is None:
        response["notice"] = "Asset is not in the imported catalogue. " + CATALOGUE_NOTICE
        response["message"] = response["notice"]
        return response
    if asset.kind == "crypto" and timeframe not in {"1h", "1d"}:
        response["notice"] = "CoinGecko crypto charts support explicit 1h and 1d intervals only."
        response["message"] = response["notice"]
        return response
    if asset.kind != "crypto" and timeframe == "1d":
        response["notice"] = (
            "Daily stock and forex charts are unavailable; select an intraday interval."
        )
        response["message"] = response["notice"]
        return response
    page = store.candles(asset_id, timeframe, before=before, limit=limit)
    response.update(
        {
            "candles": [
                {
                    **bar.model_dump(),
                    "open": bar.o,
                    "high": bar.h,
                    "low": bar.l,
                    "close": bar.c,
                    "volume": bar.v,
                }
                for bar in page.candles
            ],
            "has_more": page.has_more,
            "retrieved_at": page.retrieved_at,
            "volume_unit": page.volume_unit,
            "notice": None if page.candles else HISTORY_NOTICE,
            "message": None if page.candles else HISTORY_NOTICE,
            "next_before": page.candles[0].ts if page.has_more else None,
            "adjustment": "unknown" if asset.kind == "crypto" else "none",
        }
    )
    return response


@router.get("/status")
def status(store: MarketStoreDep, settings: SettingsDep) -> dict[str, object]:
    providers = []
    kinds: tuple[AssetKind, ...] = ("crypto", "stock", "forex")
    for kind in kinds:
        count, updated = store.counts(kind) if store is not None else (0, None)
        key = settings.coingecko_api_key if kind == "crypto" else settings.twelvedata_api_key
        providers.append(
            {
                "kind": kind,
                "provider": "coingecko" if kind == "crypto" else "twelvedata",
                "configured": key is not None and bool(key.get_secret_value().strip()),
                "cached_assets": count,
                "updated_at": updated,
                "ranking": "market_cap_top_100" if kind == "crypto" else "unranked_catalogue",
                "timeframes": ["1h", "1d"]
                if kind == "crypto"
                else [tf for tf in TIMEFRAMES if tf != "1d"],
            }
        )
    return {
        "cache_only": True,
        "chart_only": True,
        "connectivity": "not_checked",
        "cache_available": store is not None,
        "providers": providers,
        "delay": "unknown",
        "notice": "Cached chart data. Lab backtests use stored run datasets, not this browser.",
    }


class AssetSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=100)


@router.post("/search")
async def search_assets(
    body: AssetSearchRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """One bounded live identity lookup. Only the raw response and ledger persist."""
    from strategy_lab.api.history import _importing, _remaining
    from strategy_lab.api.strategies import _mutation_guard

    _mutation_guard(request, connection, settings, csrf)
    if settings.restricted or not settings.has_api_key:
        raise ApiError(
            503, "asset_search_offline", "Asset search is offline. Use the cached catalogue."
        )
    if not _importing.acquire(blocking=False):
        raise ApiError(409, "asset_search_busy", "Another data request is running. Retry shortly.")
    try:
        limit = _remaining(connection, settings.web_history_hourly_limit, int(time.time()))
        attempts = max(0, min(limit, 2, settings.coingecko_max_attempts))
        async with (
            CoinGeckoClient(
                settings,
                CandleCache(connection),
                ApiLedger(connection),
                retry=RetryPolicy(max_attempts=max(1, attempts)),
                max_total_attempts=attempts,
            ) as client,
            asyncio.timeout(25),
        ):
            coins = await client.fetch_coin_search(body.q)
        dispatched = client.dispatched_attempts
    except BudgetRefused as exc:
        raise ApiError(
            429, "asset_search_limit", "Data budget reached. Use the cached catalogue."
        ) from exc
    except TimeoutError as exc:
        raise ApiError(
            504, "asset_search_timeout", "Asset search timed out. Retry the search."
        ) from exc
    except ValueError as exc:
        raise ApiError(422, "invalid_search", "Enter 1 to 100 printable characters.") from exc
    except CoinGeckoError as exc:
        if limit <= 0:
            raise ApiError(
                429, "asset_search_limit", "Hourly data limit reached. Retry later."
            ) from exc
        if exc.status in (401, 403, 404):
            raise ApiError(
                403,
                "asset_search_unsupported",
                "Coin search is unavailable with this provider access. Use the cached catalogue.",
            ) from exc
        if exc.status == 429:
            raise ApiError(429, "asset_search_limit", "CoinGecko is busy. Retry later.") from exc
        raise ApiError(502, "asset_search_failed", "Coin search failed. Retry the search.") from exc
    finally:
        _importing.release()
    store = MarketStore(connection)
    catalogue = store if store.available() else None
    results = []
    for coin in coins:
        coin_id = str(coin["id"])
        asset_id = f"coingecko:crypto:{coin_id}"
        results.append(
            {
                "id": coin_id,
                "coin_id": coin_id,
                "asset_id": asset_id,
                "instrument_id": coin_instrument_id(coin_id),
                "symbol": coin["symbol"],
                "name": coin["name"],
                "market_cap_rank": coin["market_cap_rank"],
                "in_catalogue": catalogue.asset(asset_id) is not None if catalogue else False,
            }
        )
    return {
        "q": body.q,
        "source": "coingecko",
        "cache_hit": dispatched == 0,
        "coins": results,
    }
