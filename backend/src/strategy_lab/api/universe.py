"""Read-only discovery snapshots. No provider client is reachable from these routes."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query

from strategy_lab.api.deps import SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.ingest.universe_models import canonical_address
from strategy_lab.ingest.universe_store import UniverseStore
from strategy_lab.store import connect

router = APIRouter(prefix="/api/universe", tags=["universe"])


def _store(settings: SettingsDep) -> Iterator[UniverseStore | None]:
    if settings.database_url is None and not settings.db_file.is_file():
        yield None
        return
    connection: sqlite3.Connection | None = None
    try:
        connection = connect(settings.database, read_only=True, check_same_thread=False)
        connection.execute("BEGIN")
        yield UniverseStore(connection)
    except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ApiError(
            503,
            "universe_unavailable",
            "Stored pool data could not be read. Retry or contact the operator.",
        ) from exc
    finally:
        if connection is not None:
            connection.close()


StoreDep = Annotated[UniverseStore | None, Depends(_store)]


@router.get("/discovery")
def discovery(
    store: StoreDep,
    dataset: Literal["top", "trending", "new", "search", "catalogue"] = "top",
    q: Annotated[str, Query(max_length=100)] = "",
) -> dict[str, Any]:
    key = f"search:{q.strip().casefold()}" if dataset == "search" else dataset
    if store is None:
        return UniverseStore.empty_catalogue(key)
    return store.catalogue(key, now=int(time.time()))


@router.get("/pools/{pool_id}")
def pool_detail(pool_id: str, store: StoreDep) -> dict[str, Any]:
    try:
        canonical_address(pool_id)
    except ValueError as exc:
        raise ApiError(422, "invalid_pool", "Choose a valid Solana pool address.") from exc
    if store is None:
        raise ApiError(
            503, "universe_unavailable", "The pool data service is not ready. Retry shortly."
        )
    detail = store.detail(pool_id, now=int(time.time()))
    if detail is None:
        raise ApiError(
            404,
            "pool_unavailable",
            "This pool has no imported CoinGecko snapshot. No other pool has been substituted.",
        )
    return detail
