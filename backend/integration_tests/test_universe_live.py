"""Explicit operator opt-in. Uses the normal ledger, raw store and budget guard."""

from __future__ import annotations

import asyncio
import os
import time

import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.universe_store import UniverseStore
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(
        os.environ.get("UNIVERSE_API_INTEGRATION_TESTS") != "true",
        reason="Set UNIVERSE_API_INTEGRATION_TESTS=true to authorise up to eight provider attempts",
    ),
]


def test_configured_discovery_detail_and_real_ohlcv() -> None:
    # given: no credential value is printed or returned
    settings = Settings(coingecko_max_attempts=1)
    settings.require_api_key()
    connection = connect(settings.db_file)
    ledger = ApiLedger(connection)
    store = UniverseStore(connection)
    store.initialise()
    before = ledger.budget_calls()

    async def check() -> None:
        async with CoinGeckoClient(
            settings, CandleCache(connection), ledger, max_total_attempts=8
        ) as client:
            for kind in ("top", "trending", "new", "search"):
                query = "SOL" if kind == "search" else ""
                key = "search:sol" if kind == "search" else kind
                existing = store.catalogue(key, now=int(time.time()))
                if not existing["available"]:
                    page = await client.fetch_discovery_page(kind, query=query)
                    store.save_page(key, page, page=1, observed_at=page.observed_at)
                assert store.catalogue(key, now=int(time.time()))["available"]
            dexes = await client.fetch_pool_dexes()
            assert dexes and all(dex["id"] for dex in dexes)
            top = store.catalogue("top", now=int(time.time()))["pools"]
            assert top
            chosen = max(top, key=lambda pool: pool["liquidity_usd"] or 0)
            snapshot = await client.fetch_market_pool(chosen["pool_id"])
            assert snapshot.pool_id == chosen["pool_id"]
            store.save_pool(snapshot)
            end = ((int(time.time()) - 15) // 900) * 900
            await client.fetch_pool_ohlcv(
                snapshot.pool_id, Timeframe.M15, start=end - 400 * 900, end=end, max_pages=2
            )
            bars = CandleCache(connection).read_candles(snapshot.pool_id, Timeframe.M15)
            assert bars and all(
                bar.ts % 900 == 0 and bar.ts + 915 <= int(time.time()) for bar in bars
            )

    # when / then
    try:
        asyncio.run(check())
        assert ledger.budget_calls() - before <= 8
    finally:
        connection.close()
