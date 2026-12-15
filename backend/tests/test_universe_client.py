"""Synthetic HTTP transport for discovery. Never uses configured credentials."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.ledger import ApiLedger
from test_client import build_client
from test_universe_discovery import ADDRESS, NOW, synthetic_pool


@pytest.mark.parametrize(
    "kind,path,extra",
    [
        ("top", "/onchain/networks/solana/pools", {"sort": "h24_tx_count_desc"}),
        ("trending", "/onchain/networks/solana/trending_pools", {"duration": "24h"}),
        ("new", "/onchain/networks/solana/new_pools", {}),
        ("search", "/onchain/search/pools", {"network": "solana", "query": "synthetic"}),
    ],
)
async def test_discovery_uses_documented_request_and_reuses_cache(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
    kind: str,
    path: str,
    extra: dict[str, str],
) -> None:
    # given
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"data": [synthetic_pool()]})

    # when
    async with build_client(settings, cache, ledger, handler, now=NOW) as client:
        first = await client.fetch_discovery_page(
            kind, query="synthetic" if kind == "search" else ""
        )
        second = await client.fetch_discovery_page(
            kind, query="synthetic" if kind == "search" else ""
        )
    # then
    assert first == second
    assert len(calls) == 1
    assert calls[0].url.path.endswith(path)
    assert dict(calls[0].url.params) == {
        "include": "base_token,quote_token,dex",
        "page": "1",
        **extra,
    }
    assert calls[0].headers["x-cg-pro-api-key"] == "placeholder-test-key"
    assert "placeholder-test-key" not in str(calls[0].url)


async def test_equivalent_concurrent_discovery_shares_one_call(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        entered.set()
        await release.wait()
        return httpx.Response(200, json={"data": [synthetic_pool()]})

    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(handler), clock=lambda: NOW
    ) as client:
        # when: one waiter cancels but does not own the shared transport
        first = asyncio.create_task(client.fetch_discovery_page("top"))
        await entered.wait()
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        second = asyncio.create_task(client.fetch_discovery_page("top"))
        release.set()
        result = await second
    # then
    assert (calls, result.pools[0].pool_id) == (1, ADDRESS)


@pytest.mark.parametrize("status,attempts", [(401, 1), (403, 1), (429, 3), (500, 3)])
async def test_discovery_bounds_retries_and_never_caches_failures(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
    status: int,
    attempts: int,
) -> None:
    # given
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status, json={"error": "do not reflect provider content"})

    # when
    async with build_client(settings, cache, ledger, handler, now=NOW) as client:
        with pytest.raises(CoinGeckoError):
            await client.fetch_discovery_page("top")
    # then
    assert calls == attempts


async def test_discovery_transport_timeout_is_bounded(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic timeout", request=request)

    # when
    async with build_client(settings, cache, ledger, handler, now=NOW) as client:
        with pytest.raises(CoinGeckoError, match="after 3 attempts"):
            await client.fetch_discovery_page("top")
    # then
    assert ledger.total_calls() == 3


async def test_detail_must_match_requested_pool(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": synthetic_pool()})

    # when / then
    async with build_client(settings, cache, ledger, handler, now=NOW) as client:
        with pytest.raises(CoinGeckoError, match="match"):
            await client.fetch_market_pool("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")


async def test_whole_operation_ceiling_stops_dispatch_even_after_cache_gaps(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"data": [synthetic_pool()]})

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(handler), max_total_attempts=1
    ) as client:
        await client.fetch_discovery_page("top")
        with pytest.raises(CoinGeckoError, match="attempt ceiling"):
            await client.fetch_discovery_page("new")
    # then
    assert calls == 1
