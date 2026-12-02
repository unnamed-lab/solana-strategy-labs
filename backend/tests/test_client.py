from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import (
    CoinGeckoClient,
    CoinGeckoError,
    MissingFixture,
    Purpose,
    RawStore,
    candle_checksum,
)
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.ingest.limiter import RetryPolicy, TokenBucket
from strategy_lab.ingest.models import Candle, Timeframe

POOL = "POOLADDRESS"
STEP = Timeframe.M15.seconds
ALL_TS = list(range(0, 9000, STEP))


async def no_wait(_seconds: float) -> None:
    return None


def instant_retry() -> RetryPolicy:
    return RetryPolicy(
        max_attempts=3,
        base_delay=0.0,
        max_delay=0.0,
        jitter=lambda low, high: 0.0,
        sleep=no_wait,
    )


def fast_bucket() -> TokenBucket:
    return TokenBucket(6_000, sleep=no_wait)


def ohlcv_body(timestamps: list[int]) -> dict[str, object]:
    return {
        "data": {
            "id": POOL,
            "type": "ohlcv_request_response",
            "attributes": {
                # The API returns newest first; the client must not rely on it.
                "ohlcv_list": [
                    [ts, 1.0, 2.0, 0.5, 1.5, 100.0] for ts in sorted(timestamps, reverse=True)
                ]
            },
        }
    }


def paging_handler(
    *, page_size: int = 3, calls: list[httpx.Request] | None = None
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        before = int(request.url.params["before_timestamp"])
        available = [ts for ts in ALL_TS if ts < before]
        return httpx.Response(200, json=ohlcv_body(available[-page_size:]))

    return handler


def build_client(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    offline: bool = False,
    now: int = 9_000,
) -> CoinGeckoClient:
    return CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(handler),
        offline=offline,
        bucket=fast_bucket(),
        retry=instant_retry(),
        clock=lambda: now,
    )


async def test_pages_backwards_until_the_range_is_covered(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    calls: list[httpx.Request] = []
    client = build_client(settings, cache, ledger, paging_handler(calls=calls))

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert outcome.quality.rows == 10
    assert outcome.new_rows == 10
    assert outcome.api_calls == 4
    assert len(calls) == 4
    assert cache.row_count(POOL, Timeframe.M15) == 10
    assert cache.coverage(POOL, Timeframe.M15)[0].start == 0


async def test_second_fetch_of_the_same_range_spends_no_calls(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    client = build_client(settings, cache, ledger, paging_handler())
    async with client:
        await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

        # when
        again = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert again.api_calls == 0
    assert again.new_rows == 0
    assert again.fetched_from_cache
    assert ledger.total_calls() == 4


async def test_only_the_uncovered_tail_is_fetched(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    client = build_client(settings, cache, ledger, paging_handler())
    async with client:
        await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=3600)

        # when
        tail = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=3600, end=7200)

    # then
    assert tail.api_calls == 2
    assert cache.row_count(POOL, Timeframe.M15) == 8


async def test_every_attempt_is_ledgered(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    client = build_client(settings, cache, ledger, paging_handler(page_size=10))

    # when
    async with client:
        await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert ledger.total_calls() == 1
    assert ledger.calls_by_endpoint() == {
        "/onchain/networks/solana/pools/POOLADDRESS/ohlcv/minute": 1
    }


async def test_rate_limited_requests_are_retried(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        if len(attempts) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(200, json=ohlcv_body(ALL_TS))

    client = build_client(settings, cache, ledger, handler)

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert len(attempts) == 2
    assert outcome.quality.rows == 10
    assert ledger.total_calls() == 2


async def test_client_errors_are_not_retried(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(404, json={"status": {"error_message": "pool not found"}})

    client = build_client(settings, cache, ledger, handler)

    # when / then
    async with client:
        with pytest.raises(CoinGeckoError) as caught:
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    assert caught.value.status == 404
    assert len(attempts) == 1


async def test_server_errors_give_up_after_the_retry_budget(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    client = build_client(settings, cache, ledger, handler)

    # when / then
    async with client:
        with pytest.raises(CoinGeckoError):
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    assert ledger.total_calls() == 3


async def test_api_key_goes_in_a_header_never_the_url(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=ohlcv_body(ALL_TS))

    client = build_client(settings, cache, ledger, handler)

    # when
    async with client:
        await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert seen[0].headers["x-cg-pro-api-key"] == "placeholder-test-key"
    assert "placeholder-test-key" not in str(seen[0].url)


async def test_bulk_fetch_is_refused_at_the_soft_budget_limit(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    ledger.note(settings.coingecko_budget_soft, "seeding")
    client = build_client(settings, cache, ledger, paging_handler(page_size=10))

    # when / then
    async with client:
        with pytest.raises(BudgetRefused):
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)


async def test_bulk_fetch_can_proceed_past_soft_with_explicit_approval(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    ledger.note(settings.coingecko_budget_soft, "seeding")
    client = build_client(settings, cache, ledger, paging_handler(page_size=10))

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(
            POOL, Timeframe.M15, start=0, end=9000, allow_over_soft_budget=True
        )

    # then
    assert outcome.quality.rows == 10


async def test_gaps_are_stored_as_no_trades_and_never_invented(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    sparse = [0, STEP, STEP * 5]

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ohlcv_body(sparse))

    client = build_client(settings, cache, ledger, handler)

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=STEP * 6)

    # then
    assert outcome.quality.rows == 3
    assert outcome.quality.gaps == 1
    assert outcome.quality.missing_bars == 3
    assert [bar.ts for bar in cache.read_candles(POOL, Timeframe.M15)] == sparse


async def test_offline_mode_replays_a_recorded_page(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    path = f"/onchain/networks/solana/pools/{POOL}/ohlcv/minute"
    params: dict[str, str | int] = {
        "aggregate": 15,
        "before_timestamp": 9000,
        "limit": 1000,
        "currency": "usd",
    }
    key = RawStore.key_of(path, params)
    store_dir = settings.cache_path / "http"
    store_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(store_dir / f"{key}.json.gz", "wt", encoding="utf-8") as handle:
        json.dump(ohlcv_body(ALL_TS), handle)

    client = build_client(
        settings,
        cache,
        ledger,
        lambda request: httpx.Response(500),
        offline=True,
    )

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert outcome.quality.rows == 10
    assert outcome.api_calls == 0
    assert ledger.total_calls() == 1  # recorded as offline, not quota


async def test_offline_mode_names_the_missing_fixture(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    client = build_client(
        settings,
        cache,
        ledger,
        lambda request: httpx.Response(500),
        offline=True,
    )

    # when / then
    async with client:
        with pytest.raises(MissingFixture) as caught:
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    assert "No recorded response" in str(caught.value)


async def test_malformed_payload_is_rejected_not_cached(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"attributes": {}}})

    client = build_client(settings, cache, ledger, handler)

    # when / then
    async with client:
        with pytest.raises(CoinGeckoError):
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    assert cache.row_count(POOL, Timeframe.M15) == 0


async def test_refresh_purpose_counts_as_essential(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    ledger.note(settings.coingecko_budget_soft, "seeding")
    client = build_client(settings, cache, ledger, paging_handler(page_size=10))

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(
            POOL, Timeframe.M15, start=0, end=9000, purpose=Purpose.REFRESH
        )

    # then
    assert outcome.quality.rows == 10


async def test_range_longer_than_six_months_is_refused_before_any_call(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    six_months = 200 * 86_400
    client = build_client(settings, cache, ledger, paging_handler(), now=six_months + 1)

    # when / then
    async with client:
        with pytest.raises(ValueError):
            await client.fetch_pool_ohlcv(POOL, Timeframe.D1, start=0, end=six_months + 1)
    assert ledger.total_calls() == 0


def test_candle_checksum_is_stable_and_order_sensitive() -> None:
    # given
    a = Candle(ts=0, o=1, h=1, l=1, c=1, v=1)
    b = Candle(ts=900, o=1, h=1, l=1, c=1, v=1)

    # when / then
    assert candle_checksum([a, b]) == candle_checksum([a, b])
    assert candle_checksum([a, b]) != candle_checksum([b, a])


def test_pool_directories_are_created_for_the_raw_store(settings: Settings, tmp_path: Path) -> None:
    # given
    store = RawStore(tmp_path / "nested" / "http")

    # when
    store.save("abc", {"data": 1})

    # then
    assert store.load("abc") == {"data": 1}
