"""Budget reservations use real temporary SQLite connections and mocked HTTP only."""

from __future__ import annotations

import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Literal

import httpx
import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError, Purpose, RawStore
from strategy_lab.ingest.ledger import ApiLedger, BudgetGuard, BudgetRefused
from strategy_lab.ingest.limiter import RetryPolicy
from strategy_lab.ingest.models import Timeframe
from strategy_lab.ingest.universes import UniverseCriteria
from strategy_lab.store import connect

Endpoint = Literal["ohlcv", "metadata", "discovery"]


def guard(ledger: ApiLedger, *, soft: int = 1, hard: int = 1) -> BudgetGuard:
    return BudgetGuard(ledger, soft_limit=soft, hard_limit=hard)


def test_pending_reservation_is_committed_and_counts_before_completion(
    connection: sqlite3.Connection, settings: Settings, ledger: ApiLedger
) -> None:
    # #given
    other = connect(settings.db_file)
    try:
        # #when
        guard(ledger).reserve(endpoint="/pool", params_hash="a", essential=False)
        pending = other.execute("SELECT status, source FROM api_ledger").fetchone()
        # #then
        assert (
            connection.in_transaction,
            ApiLedger(other).total_calls(),
            ApiLedger(other).budget_calls(),
            tuple(pending),
        ) == (False, 1, 1, ("pending", "rest"))
    finally:
        other.close()


def test_completion_updates_the_reserved_row_without_counting_a_second_attempt(
    ledger: ApiLedger, connection: sqlite3.Connection
) -> None:
    # #given
    reservation = guard(ledger).reserve(endpoint="/pool", params_hash="a", essential=False)
    # #when
    ledger.complete(reservation, status="200")
    # #then
    assert (
        ledger.total_calls(),
        connection.execute("SELECT status FROM api_ledger").fetchone()[0],
    ) == (
        1,
        "200",
    )


def test_refusal_rolls_back_its_transaction_without_inserting_an_attempt(
    ledger: ApiLedger, connection: sqlite3.Connection
) -> None:
    # #given
    budget = guard(ledger)
    budget.reserve(endpoint="/pool", params_hash="a", essential=False)
    # #when
    with pytest.raises(BudgetRefused):
        budget.reserve(endpoint="/pool", params_hash="b", essential=True)
    # #then
    assert (connection.in_transaction, ledger.total_calls()) == (False, 1)


def test_a_caller_transaction_cannot_keep_a_reservation_uncommitted(
    ledger: ApiLedger, connection: sqlite3.Connection
) -> None:
    # #given
    connection.execute("BEGIN")
    try:
        # #when
        with pytest.raises(RuntimeError, match="own committed transaction"):
            guard(ledger).reserve(endpoint="/pool", params_hash="a", essential=False)
        # #then
        assert (connection.in_transaction, ledger.total_calls()) == (True, 0)
    finally:
        connection.execute("ROLLBACK")


def test_fixture_activity_is_preserved_but_does_not_consume_the_paid_budget(
    ledger: ApiLedger,
) -> None:
    # #given
    ledger.record(endpoint="/pool", params_hash="fixture", status="offline", source="fixture")
    # #when
    guard(ledger).reserve(endpoint="/pool", params_hash="live", essential=False)
    # #then
    assert (ledger.total_calls(), ledger.budget_calls()) == (2, 1)


def test_simultaneous_connections_cannot_reserve_the_same_last_call(
    connection: sqlite3.Connection, settings: Settings
) -> None:
    # #given
    barrier = Barrier(2)

    def reserve() -> str:
        db = connect(settings.db_file)
        try:
            barrier.wait(timeout=5)
            try:
                guard(ApiLedger(db)).reserve(endpoint="/pool", params_hash="a", essential=False)
            except BudgetRefused:
                return "refused"
            return "reserved"
        finally:
            db.close()

    # #when
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(lambda _: reserve(), range(2)))
    # #then
    assert sorted(results) == ["refused", "reserved"]


async def test_two_clients_share_the_hard_limit_while_the_first_response_is_pending(
    connection: sqlite3.Connection, settings: Settings, ledger: ApiLedger
) -> None:
    # #given
    settings.coingecko_budget_soft = settings.coingecko_budget_hard = 1
    other = connect(settings.db_file)
    started = asyncio.Event()
    release = asyncio.Event()
    requests = 0

    async def response(request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        started.set()
        await release.wait()
        pool_id = request.url.path.rsplit("/", 1)[1]
        return httpx.Response(
            200,
            json={"data": {"id": f"solana_{pool_id}", "attributes": {"address": pool_id}}},
        )

    first = CoinGeckoClient(
        settings,
        CandleCache(connection),
        ledger,
        transport=httpx.MockTransport(response),
        store_raw=False,
    )
    second = CoinGeckoClient(
        settings,
        CandleCache(other),
        ApiLedger(other),
        transport=httpx.MockTransport(response),
        store_raw=False,
    )
    try:
        async with first, second:
            pending = asyncio.create_task(first.fetch_pool_metadata("PoolA"))
            try:
                await asyncio.wait_for(started.wait(), timeout=5)
                # #when
                with pytest.raises(BudgetRefused):
                    await second.fetch_pool_metadata("PoolB")
                # #then
                assert (requests, ledger.budget_calls(), connection.in_transaction) == (1, 1, False)
            finally:
                release.set()
                await pending
    finally:
        other.close()


async def fetch(
    client: CoinGeckoClient,
    endpoint: Endpoint,
    *,
    approved: bool = False,
    purpose: Purpose = Purpose.BACKFILL,
) -> None:
    if endpoint == "ohlcv":
        await client.fetch_pool_ohlcv(
            "PoolA",
            Timeframe.M15,
            start=0,
            end=900,
            purpose=purpose,
            allow_over_soft_budget=approved,
        )
    elif endpoint == "metadata":
        await client.fetch_pool_metadata("PoolA", allow_over_soft_budget=approved)
    else:
        await client.discover_pools(UniverseCriteria(), allow_over_soft_budget=approved)


@pytest.mark.parametrize("endpoint", ["ohlcv", "metadata", "discovery"])
async def test_bulk_retries_stop_when_the_first_attempt_reaches_the_soft_limit(
    settings: Settings, cache: CandleCache, ledger: ApiLedger, endpoint: Endpoint
) -> None:
    # #given
    settings.coingecko_budget_soft = 1
    settings.coingecko_budget_hard = 10
    settings.coingecko_plan = "pro"
    requests = 0

    def response(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(503)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        store_raw=False,
        retry=RetryPolicy(max_attempts=3, base_delay=0, max_delay=0),
    )
    # #when
    async with client:
        with pytest.raises(BudgetRefused):
            await fetch(client, endpoint)
    # #then
    assert (requests, ledger.total_calls()) == (1, 1)


@pytest.mark.parametrize("endpoint", ["ohlcv", "metadata", "discovery"])
async def test_explicit_soft_approval_reaches_retries_but_never_bypasses_hard_limit(
    settings: Settings, cache: CandleCache, ledger: ApiLedger, endpoint: Endpoint
) -> None:
    # #given
    settings.coingecko_budget_soft = 1
    settings.coingecko_budget_hard = 2
    settings.coingecko_plan = "pro"
    requests = 0

    def response(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(503)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        store_raw=False,
        retry=RetryPolicy(max_attempts=3, base_delay=0, max_delay=0),
    )
    # #when
    async with client:
        with pytest.raises(BudgetRefused):
            await fetch(client, endpoint, approved=True)
    # #then
    assert (requests, ledger.total_calls()) == (2, 2)


async def test_essential_refresh_keeps_its_policy_for_retries(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # #given
    settings.coingecko_budget_soft = 1
    settings.coingecko_budget_hard = 2
    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(lambda _: httpx.Response(503)),
        store_raw=False,
        retry=RetryPolicy(max_attempts=3, base_delay=0, max_delay=0),
    )
    # #when
    async with client:
        with pytest.raises(BudgetRefused):
            await fetch(client, "ohlcv", purpose=Purpose.REFRESH)
    # #then
    assert ledger.total_calls() == 2


async def test_transport_failure_completes_the_existing_reservation(
    settings: Settings, cache: CandleCache, ledger: ApiLedger, connection: sqlite3.Connection
) -> None:
    # #given
    def response(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Synthetic timeout", request=request)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        store_raw=False,
        retry=RetryPolicy(max_attempts=1),
    )
    # #when
    async with client:
        with pytest.raises(CoinGeckoError):
            await fetch(client, "ohlcv")
    # #then
    assert [row[0] for row in connection.execute("SELECT status FROM api_ledger")] == [
        "transport_error"
    ]


async def test_cancelled_metadata_request_keeps_its_spent_reservation(
    settings: Settings, cache: CandleCache, ledger: ApiLedger, connection: sqlite3.Connection
) -> None:
    # #given
    started = asyncio.Event()

    async def response(_request: httpx.Request) -> httpx.Response:
        started.set()
        await asyncio.Event().wait()
        return httpx.Response(200)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        store_raw=False,
    )
    async with client:
        request = asyncio.create_task(client.fetch_pool_metadata("PoolA"))
        await asyncio.wait_for(started.wait(), timeout=5)
        # #when
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request
    # #then
    assert (
        ledger.budget_calls(),
        connection.execute("SELECT status FROM api_ledger").fetchone()[0],
    ) == (
        1,
        "cancelled",
    )


async def test_offline_replay_remains_available_when_the_live_budget_is_exhausted(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # #given
    ledger.note(settings.coingecko_budget_hard, "Synthetic exhausted budget")
    path = "/onchain/networks/solana/pools/PoolA/ohlcv/minute"
    params: dict[str, str | int] = {
        "aggregate": 15,
        "before_timestamp": 900,
        "limit": 1000,
        "currency": "usd",
    }
    RawStore(settings.cache_path / "http").save(
        RawStore.key_of(path, params),
        {"data": {"attributes": {"ohlcv_list": [[0, 1, 2, 0.5, 1.5, 100]]}}},
    )

    def refuse_network(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("Offline replay must not dispatch HTTP")

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        offline=True,
        transport=httpx.MockTransport(refuse_network),
    )
    # #when
    async with client:
        await fetch(client, "ohlcv")
    # #then
    assert (ledger.budget_calls(), ledger.total_calls()) == (
        settings.coingecko_budget_hard,
        settings.coingecko_budget_hard + 1,
    )
