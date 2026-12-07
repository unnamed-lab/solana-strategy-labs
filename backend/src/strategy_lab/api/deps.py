"""Per-request access to the cache, the run registry and the settings.

A route opens one SQLite connection and closes it when the response is ready.
One connection per request rather than a pooled global is the boring choice that
survives the threadpool FastAPI runs synchronous handlers on: SQLite connections
are not safe to share across threads, and a demo with a handful of readers does
not need a pool.

The engine stays untouched: a route that runs a backtest goes through
`engine/runner`, never through the store.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends

from strategy_lab.config import Settings, get_settings
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.paper.store import PaperStore
from strategy_lab.store import connect

__all__ = [
    "CacheDep",
    "ConnectionDep",
    "PaperStoreDep",
    "SettingsDep",
    "StoreDep",
    "cache_dep",
    "connection_dep",
    "paper_store_dep",
    "settings_dep",
    "store_dep",
]


def settings_dep() -> Settings:
    return get_settings()


def connection_dep() -> Iterator[sqlite3.Connection]:
    """Open the database for this request and close it afterwards.

    The thread check is off because FastAPI may resolve this dependency on one
    worker thread and run the endpoint on another. Only one request ever holds
    the connection, so the calls are sequential even when the threads differ.
    """
    connection = connect(get_settings().db_file, check_same_thread=False)
    try:
        yield connection
    finally:
        connection.close()


def cache_dep(
    connection: Annotated[sqlite3.Connection, Depends(connection_dep)],
) -> CandleCache:
    return CandleCache(connection)


def store_dep(
    connection: Annotated[sqlite3.Connection, Depends(connection_dep)],
) -> RunStore:
    return RunStore(connection)


def paper_store_dep(
    connection: Annotated[sqlite3.Connection, Depends(connection_dep)],
) -> PaperStore:
    return PaperStore(connection)


SettingsDep = Annotated[Settings, Depends(settings_dep)]
ConnectionDep = Annotated[sqlite3.Connection, Depends(connection_dep)]
CacheDep = Annotated[CandleCache, Depends(cache_dep)]
StoreDep = Annotated[RunStore, Depends(store_dep)]
PaperStoreDep = Annotated[PaperStore, Depends(paper_store_dep)]
