"""Synthetic coin endpoint responses never substitute for real application data."""

from __future__ import annotations

import httpx
import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.ledger import ApiLedger


async def test_top_crypto_uses_one_market_cap_ordered_page(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    seen: list[httpx.Request] = []

    def response(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json=[
                {"id": "synthetic-coin", "symbol": "SYN", "name": "Synthetic", "market_cap_rank": 1}
            ],
        )

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(response)
    ) as client:
        await client.fetch_top_crypto()
    # then
    assert (seen[0].url.path, seen[0].url.params["order"], seen[0].url.params["per_page"]) == (
        "/api/v3/coins/markets",
        "market_cap_desc",
        "100",
    )


async def test_coin_ohlc_converts_close_milliseconds_to_open_seconds(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[[172800000, 10, 12, 9, 11], [86400000, 9, 11, 8, 10]])

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(response), clock=lambda: 200000
    ) as client:
        bars = await client.fetch_coin_ohlc("bitcoin", "1d", start=0, end=172800)
    # then
    assert bars == [[0.0, 9.0, 11.0, 8.0, 10.0], [86400.0, 10.0, 12.0, 9.0, 11.0]]


async def test_inconsistent_coin_candle_refuses_instead_of_fabricating_prices(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[[86400000, 10, 9, 8, 11]])

    # when / #then
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(response), clock=lambda: 200000
    ) as client:
        with pytest.raises(CoinGeckoError, match="Invalid coin OHLC"):
            await client.fetch_coin_ohlc("bitcoin", "1d", start=0, end=86400)
