"""Bounded cache-only browsing. No provider calls or schema writes on reads."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import ValidationError

from strategy_lab.api.deps import SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.markets.models import MAX_TIMESTAMP, TIMEFRAMES, AssetKind, ChartTimeframe
from strategy_lab.markets.store import MarketStore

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
    if not settings.db_file.is_file():
        yield None
        return
    connection: sqlite3.Connection | None = None
    try:
        uri = settings.db_file.resolve().as_uri() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, check_same_thread=False)
        connection.execute("PRAGMA query_only = ON")
        connection.execute("BEGIN")
        store = MarketStore(connection)
        yield store if store.available() else None
    except (sqlite3.Error, ValidationError):
        raise ApiError(
            503, "market_cache_unavailable", "Market cache is unreadable. Contact the operator."
        ) from None
    finally:
        if connection is not None:
            if connection.in_transaction:
                connection.rollback()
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
    return {
        "assets": [asset.public_document() for asset in rows],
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
        "notice": "Chart-only cached data. No stock or forex backtesting.",
    }
