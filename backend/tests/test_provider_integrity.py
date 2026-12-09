"""Synthetic provider payloads, never external requests or developer credentials."""

from __future__ import annotations

import httpx
import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.timeframes import Timeframe


@pytest.mark.parametrize(
    "row",
    [
        [0, True, 2, 1, 1, 100],
        [0, "secret-reflection", 2, 1, 1, 100],
        [0, 1, 2, 1, 1],
        [0, 1, 2, 1, 1, 100, 999],
        [0, 1, 2, 1, None, 100],
    ],
)
async def test_schema_changes_raise_a_safe_provider_error(
    settings: Settings, cache: CandleCache, ledger: ApiLedger, row: list[object]
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"attributes": {"ohlcv_list": [row]}}})

    client = CoinGeckoClient(settings, cache, ledger, transport=httpx.MockTransport(response))
    # when / then
    async with client:
        with pytest.raises(CoinGeckoError, match="Malformed numeric candle row"):
            await client.fetch_pool_ohlcv("pool", Timeframe.M15, start=0, end=900)


async def test_transport_errors_never_echo_the_request_or_credentials(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    from strategy_lab.ingest.limiter import RetryPolicy

    def response(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("secret-reflection", request=request)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        retry=RetryPolicy(max_attempts=1),
    )
    # when
    async with client:
        with pytest.raises(CoinGeckoError) as caught:
            await client.fetch_pool_ohlcv("pool", Timeframe.M15, start=0, end=900)
    # then
    assert "secret-reflection" not in str(caught.value)


async def test_error_bodies_are_not_reflected_into_user_messages(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"status": {"error_message": "secret-reflection"}})

    client = CoinGeckoClient(settings, cache, ledger, transport=httpx.MockTransport(response))
    # when
    async with client:
        with pytest.raises(CoinGeckoError) as caught:
            await client.fetch_pool_ohlcv("pool", Timeframe.M15, start=0, end=900)
    # then
    assert "secret-reflection" not in str(caught.value)


async def test_every_retry_checks_the_hard_budget_before_spending(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    from strategy_lab.ingest.limiter import RetryPolicy

    settings.coingecko_budget_soft = 1
    settings.coingecko_budget_hard = 1

    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    client = CoinGeckoClient(
        settings,
        cache,
        ledger,
        transport=httpx.MockTransport(response),
        retry=RetryPolicy(max_attempts=3, base_delay=0, max_delay=0),
    )
    # when
    async with client:
        with pytest.raises(BudgetRefused):
            await client.fetch_pool_ohlcv("pool", Timeframe.M15, start=0, end=900)
    # then
    assert ledger.total_calls() == 1


async def test_known_pool_metadata_is_validated_cached_and_ledgered(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "id": "solana_Pool123",
                    "type": "pool",
                    "attributes": {"address": "Pool123", "name": "Synthetic / USD"},
                }
            },
        )

    client = CoinGeckoClient(settings, cache, ledger, transport=httpx.MockTransport(response))
    # when
    async with client:
        await client.fetch_pool_metadata("solana_Pool123")
        again = await client.fetch_pool_metadata("Pool123")
    # then
    assert (again.pool_id, ledger.total_calls()) == ("Pool123", 1)


async def test_metadata_for_a_different_pool_is_refused(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "id": "solana_Other",
                    "attributes": {"address": "Other"},
                }
            },
        )

    client = CoinGeckoClient(settings, cache, ledger, transport=httpx.MockTransport(response))
    # when / then
    async with client:
        with pytest.raises(CoinGeckoError, match="mismatched"):
            await client.fetch_pool_metadata("Pool123")
