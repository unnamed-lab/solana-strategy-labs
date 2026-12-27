from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from datetime import UTC, datetime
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
from strategy_lab.ingest.models import Candle, Interval, Timeframe
from strategy_lab.ingest.pools import DiscoveryError
from strategy_lab.ingest.universes import UniverseCriteria

POOL = "POOLADDRESS"


async def test_oversized_response_costs_one_attempt_without_caching(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    def oversized(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-length": "20000000"}, json=ohlcv_body([0]))

    async with build_client(settings, cache, ledger, oversized) as client:
        with pytest.raises(CoinGeckoError, match="size"):
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    assert ledger.budget_calls() == 1
    assert not list(settings.cache_path.rglob("*.gz"))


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
    now: int = 9_015,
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


async def test_api_usage_reads_remaining_account_credits_without_exposing_key(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "plan": "Analyst",
                "rate_limit_request_per_minute": 500,
                "monthly_call_credit": 500_000,
                "current_total_monthly_calls": 123_456,
                "current_remaining_monthly_calls": 376_544,
                "api_key_rate_limit_request_per_minute": 500,
                "api_key_monthly_call_credit": 500_000,
                "api_key_current_total_monthly_calls": 12_345,
            },
        )

    # when
    async with build_client(settings, cache, ledger, handler) as client:
        usage = await client.fetch_api_usage()

    # then account scope is explicit, the credential stays in the header,
    # and this authenticated request is included in local usage accounting
    assert usage.plan == "Analyst"
    assert usage.current_remaining_monthly_calls == 376_544
    assert usage.api_key_current_total_monthly_calls == 12_345
    assert len(calls) == 1
    assert calls[0].url.path.endswith("/api/v3/key")
    assert calls[0].headers[settings.coingecko_key_header] == "placeholder-test-key"
    assert ledger.budget_calls() == 1


async def test_api_usage_refuses_malformed_credit_counts(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "plan": "Analyst",
                "rate_limit_request_per_minute": 500,
                "monthly_call_credit": 500_000,
                "current_total_monthly_calls": -1,
                "current_remaining_monthly_calls": 376_544,
                "api_key_rate_limit_request_per_minute": 500,
                "api_key_monthly_call_credit": 500_000,
                "api_key_current_total_monthly_calls": 12_345,
            },
        )

    # when / then malformed usage never becomes a spend budget
    async with build_client(settings, cache, ledger, handler) as client:
        with pytest.raises(CoinGeckoError, match="API usage"):
            await client.fetch_api_usage()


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


async def test_a_forming_bar_is_left_for_the_next_run(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given: now sits inside the newest bar the page can return
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ohlcv_body([1_800, 900, 0]))

    client = build_client(settings, cache, ledger, handler, now=2_250)

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=2_250)

    # then
    assert outcome.new_rows == 2
    assert [candle.ts for candle in cache.read_candles(POOL, Timeframe.M15)] == [0, 900]
    assert outcome.requested == Interval(0, 1_800)
    assert outcome.covered == Interval(0, 1_800)


async def test_a_second_run_inside_the_same_bar_spends_no_calls(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given: a range whose newest bar has already been settled
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ohlcv_body([900, 0]))

    async with build_client(settings, cache, ledger, handler, now=2_250) as first:
        first_outcome = await first.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=2_250)

    # when: two and a half minutes later, still inside the same forming bar
    async with build_client(settings, cache, ledger, handler, now=2_400) as second:
        second_outcome = await second.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=2_400)

    # then
    assert first_outcome.api_calls == 1
    assert second_outcome.api_calls == 0
    assert second_outcome.new_rows == 0


async def test_a_forming_bar_is_fetched_once_it_closes(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given: the first request sees a bar that has not closed yet
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ohlcv_body([1_800, 900, 0]))

    async with build_client(settings, cache, ledger, handler, now=2_250) as first:
        await first.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=2_250)

    # when: the bar has closed, so only the unsettled tail is asked for again
    async with build_client(settings, cache, ledger, handler, now=3_600) as second:
        outcome = await second.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=3_600)

    # then
    assert outcome.api_calls == 1
    assert outcome.new_rows == 1
    assert [candle.ts for candle in cache.read_candles(POOL, Timeframe.M15)] == [0, 900, 1_800]


async def test_a_bar_closed_exactly_at_the_grace_boundary_is_stored(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given: the 1,800 bar closes at 2,700 and the grace ends at 2,715
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ohlcv_body([1_800, 900, 0]))

    client = build_client(settings, cache, ledger, handler, now=2_715)

    # when
    async with client:
        outcome = await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=2_715)

    # then
    assert outcome.new_rows == 3
    assert cache.row_count(POOL, Timeframe.M15) == 3
    assert not any("forming" in note for note in outcome.notes)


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


# Pool discovery -----------------------------------------------------------

DISCOVERY_BASE = 1_700_000_000
SOL_MINT = "So11111111111111111111111111111111111111112"


def megafilter_pool(index: int, created_at: int) -> dict[str, object]:
    return {
        "id": f"solana_{index}",
        "type": "pool",
        "attributes": {
            "address": f"POOL{index}",
            "name": f"TOK{index} / SOL",
            "pool_created_at": datetime.fromtimestamp(created_at, tz=UTC).isoformat(),
            "reserve_in_usd": "1000.0",
            "volume_usd": {"h24": "10.0"},
        },
        "relationships": {
            "base_token": {"data": {"id": f"BASE{index}", "type": "token"}},
            "quote_token": {"data": {"id": SOL_MINT, "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    }


def megafilter_handler(
    pages: dict[int, list[dict[str, object]]],
    calls: list[httpx.Request] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"data": pages.get(page, [])})

    return handler


async def test_discovery_pages_until_a_short_page(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    calls: list[httpx.Request] = []
    first = [megafilter_pool(index, DISCOVERY_BASE + index) for index in range(20)]
    second = [megafilter_pool(100 + index, DISCOVERY_BASE) for index in range(5)]
    client = build_client(
        settings, cache, ledger, megafilter_handler({1: first, 2: second}, calls=calls)
    )
    criteria = UniverseCriteria(created_after=DISCOVERY_BASE - 86_400, max_pools=100)

    # when
    async with client:
        outcome = await client.discover_pools(criteria)

    # then
    assert outcome.api_calls == 2
    assert len(calls) == 2
    assert len(outcome.pools) == 25
    assert not outcome.truncated
    assert len(cache.iter_pools()) == 25
    assert cache.get_pool("POOL3") is not None


async def test_discovery_stops_once_a_page_reaches_before_the_window(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    calls: list[httpx.Request] = []
    first = [megafilter_pool(index, DISCOVERY_BASE + 100 + index) for index in range(19)]
    first.append(megafilter_pool(999, DISCOVERY_BASE - 1))
    client = build_client(
        settings, cache, ledger, megafilter_handler({1: first, 2: []}, calls=calls)
    )
    criteria = UniverseCriteria(created_after=DISCOVERY_BASE, max_pools=100)

    # when
    async with client:
        outcome = await client.discover_pools(criteria)

    # then
    assert outcome.api_calls == 1
    assert len(calls) == 1


async def test_discovery_never_sends_a_liquidity_or_volume_filter(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    calls: list[httpx.Request] = []
    client = build_client(
        settings,
        cache,
        ledger,
        megafilter_handler({1: []}, calls=calls),
    )
    criteria = UniverseCriteria(min_liquidity_usd_seen=25_000.0, max_pools=20)

    # when
    async with client:
        await client.discover_pools(criteria)

    # then
    params = calls[0].url.params
    assert "reserve_in_usd_min" not in params
    assert "h24_volume_usd_min" not in params
    assert params["sort"] == "pool_created_at_desc"
    assert params["include"] == "base_token,quote_token"


async def test_discovery_keeps_paging_while_a_page_only_reaches_the_window_edge(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    first = [megafilter_pool(index, DISCOVERY_BASE + 100 + index) for index in range(19)]
    first.append(megafilter_pool(19, DISCOVERY_BASE))
    second = [megafilter_pool(100 + index, DISCOVERY_BASE) for index in range(3)]
    client = build_client(settings, cache, ledger, megafilter_handler({1: first, 2: second}))
    criteria = UniverseCriteria(created_after=DISCOVERY_BASE, max_pools=100)

    # when
    async with client:
        outcome = await client.discover_pools(criteria)

    # then
    assert outcome.api_calls == 2
    assert len(outcome.pools) == 23


async def test_discovery_caps_at_the_universe_size(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    first = [megafilter_pool(index, DISCOVERY_BASE + index) for index in range(20)]
    second = [megafilter_pool(100 + index, DISCOVERY_BASE) for index in range(20)]
    client = build_client(settings, cache, ledger, megafilter_handler({1: first, 2: second}))
    criteria = UniverseCriteria(created_after=DISCOVERY_BASE - 86_400, max_pools=25)

    # when
    async with client:
        outcome = await client.discover_pools(criteria)

    # then
    assert len(outcome.pools) == 25
    assert outcome.api_calls == 2


async def test_discovery_keeps_one_row_per_pool_across_pages(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    first = [megafilter_pool(index, DISCOVERY_BASE + index) for index in range(20)]
    second = [first[19]] + [megafilter_pool(200 + index, DISCOVERY_BASE) for index in range(4)]
    client = build_client(settings, cache, ledger, megafilter_handler({1: first, 2: second}))
    criteria = UniverseCriteria(created_after=DISCOVERY_BASE - 86_400, max_pools=100)

    # when
    async with client:
        outcome = await client.discover_pools(criteria)

    # then
    assert len(outcome.pools) == 24
    assert len({meta.pool_id for meta in outcome.pools}) == 24


async def test_discovery_refuses_to_pretend_it_can_replay_offline(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    client = build_client(
        settings, cache, ledger, lambda request: httpx.Response(500), offline=True
    )

    # when / then
    async with client:
        with pytest.raises(DiscoveryError):
            await client.discover_pools(UniverseCriteria())


async def test_discovery_counts_as_bulk_work_for_the_budget_guard(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    ledger.note(settings.coingecko_budget_soft, "seeding")
    client = build_client(settings, cache, ledger, megafilter_handler({1: []}))

    # when / then
    async with client:
        with pytest.raises(BudgetRefused):
            await client.discover_pools(UniverseCriteria())


# Key plan ----------------------------------------------------------------


async def test_a_demo_key_uses_the_demo_host_and_header(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    demo = settings.model_copy(update={"coingecko_plan": "demo", "coingecko_base_url": ""})
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=ohlcv_body(ALL_TS))

    client = build_client(demo, cache, ledger, handler)

    # when
    async with client:
        await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)

    # then
    assert seen[0].headers["x-cg-demo-api-key"] == "placeholder-test-key"
    assert "x-cg-pro-api-key" not in seen[0].headers
    assert seen[0].url.host == "api.coingecko.com"


async def test_a_pro_key_host_mismatch_names_the_correct_host(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={
                "status": {
                    "error_code": 10010,
                    "error_message": "Invalid API key",
                }
            },
        )

    client = build_client(settings, cache, ledger, handler)

    # when / then
    async with client:
        with pytest.raises(CoinGeckoError) as caught:
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    message = str(caught.value)
    assert "Pro key must use pro-api.coingecko.com" in message


async def test_a_demo_key_host_mismatch_names_the_correct_host(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"status": {"error_code": 10011}})

    client = build_client(settings, cache, ledger, handler)

    # when / then
    async with client:
        with pytest.raises(CoinGeckoError) as caught:
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=0, end=9000)
    assert "Demo key must use api.coingecko.com" in str(caught.value)


async def test_discovery_is_refused_on_a_demo_key_without_spending_a_call(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    demo = settings.model_copy(update={"coingecko_plan": "demo", "coingecko_base_url": ""})
    calls: list[httpx.Request] = []
    client = build_client(demo, cache, ledger, megafilter_handler({1: []}, calls=calls))

    # when / then
    async with client:
        with pytest.raises(DiscoveryError) as caught:
            await client.discover_pools(UniverseCriteria())
    assert "Analyst" in str(caught.value)
    assert calls == []
