"""All provider responses here are synthetic; outbound requests are mocked."""

from __future__ import annotations

import sqlite3
import time

import httpx
import pytest

from strategy_lab import cli
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.markets import __main__ as market_cli
from strategy_lab.markets.__main__ import _crypto_catalogue


def catalogue() -> list[dict[str, object]]:
    return [{"id": "synthetic", "symbol": "syn", "name": "Synthetic", "market_cap_rank": 1}]


async def test_keyless_never_sends_configured_key_and_does_not_spend_paid_budget(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=catalogue())

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        await client.fetch_top_crypto(keyless=True)
    # then
    assert (
        seen[0].url.host,
        "x-cg-pro-api-key" in seen[0].headers,
        "x-cg-demo-api-key" in seen[0].headers,
        ledger.budget_calls(),
    ) == (
        "api.coingecko.com",
        False,
        False,
        0,
    )


async def test_repeat_catalogue_is_served_from_recorded_raw_cache(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    calls = 0

    def respond(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=catalogue())

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        await client.fetch_top_crypto(keyless=True)
        await client.fetch_top_crypto(keyless=True)
    # then
    assert calls == 1


async def test_keyless_catalogue_works_without_a_configured_key(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    settings = settings.model_copy(update={"coingecko_api_key": None})
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, json=catalogue()))
    # when
    async with CoinGeckoClient(settings, cache, ledger, transport=transport) as client:
        result = await client.fetch_top_crypto(keyless=True)
    # then
    assert result == catalogue()


async def test_auto_catalogue_falls_back_to_configured_host_once_keyless_is_refused(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
    connection: sqlite3.Connection,
) -> None:
    # given
    hosts: list[str] = []
    headers: list[httpx.Headers] = []

    def respond(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        headers.append(request.headers)
        return (
            httpx.Response(429)
            if request.url.host == "api.coingecko.com"
            else httpx.Response(200, json=catalogue())
        )

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        await _crypto_catalogue(client, access="auto", settings=settings)
    # then
    assert (
        hosts,
        ledger.budget_calls(),
        headers[1].get("x-cg-pro-api-key"),
        [tuple(row) for row in connection.execute("SELECT source, status FROM api_ledger")],
    ) == (
        ["api.coingecko.com", "data.example.test"],
        1,
        "placeholder-test-key",
        [("keyless", "429"), ("rest", "200")],
    )


async def test_auto_catalogue_keeps_successful_keyless_request_keyless(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    hosts: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(200, json=catalogue())

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        await _crypto_catalogue(client, access="auto", settings=settings)
    # then
    assert (hosts, ledger.budget_calls()) == (["api.coingecko.com"], 0)


async def test_explicit_keyless_never_silently_spends_configured_credits(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    transport = httpx.MockTransport(lambda _request: httpx.Response(403))
    # when / then
    async with CoinGeckoClient(settings, cache, ledger, transport=transport) as client:
        with pytest.raises(CoinGeckoError):
            await _crypto_catalogue(client, access="keyless", settings=settings)


async def test_keyless_redirect_is_not_followed(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    seen: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(302, headers={"Location": "https://untrusted.invalid/"})

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        with pytest.raises(CoinGeckoError):
            await client.fetch_top_crypto(keyless=True)
    # then
    assert seen == ["api.coingecko.com"]


async def test_paid_candle_cache_hit_does_not_reserve_another_credit(
    settings: Settings,
    cache: CandleCache,
    ledger: ApiLedger,
) -> None:
    # given
    calls = 0
    end = (int(time.time()) // 86400 - 3) * 86400

    def respond(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[[end * 1000, 10, 12, 9, 11]])

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(respond)
    ) as client:
        await client.fetch_coin_ohlc("bitcoin", "1d", start=end - 86400, end=end)
        await client.fetch_coin_ohlc("bitcoin", "1d", start=end - 86400, end=end)
    # then
    assert (calls, ledger.budget_calls()) == (1, 1)


def test_ledger_records_keyless_attempts_separately(
    connection: sqlite3.Connection,
    ledger: ApiLedger,
) -> None:
    # given / when
    attempt = ledger.reserve(
        endpoint="/coins/markets",
        params_hash="synthetic",
        soft_limit=0,
        hard_limit=0,
        essential=False,
        source="keyless",
    )
    ledger.complete(attempt, status="200")
    # then
    assert tuple(connection.execute("SELECT source, status FROM api_ledger").fetchone()) == (
        "keyless",
        "200",
    )


def test_budget_report_keeps_keyless_and_cache_reads_out_of_remaining_quota(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given
    from strategy_lab.store import connect

    connection = connect(settings.db_file)
    try:
        ledger = ApiLedger(connection)
        ledger.record(
            endpoint="/coins/markets", params_hash="public", status="200", source="keyless"
        )
        ledger.record(
            endpoint="/coins/markets", params_hash="cached", status="cached", source="cache"
        )
        monkeypatch.setattr(cli, "get_settings", lambda: settings)
        # when
        code = cli.main(["budget"])
        output = capsys.readouterr().out
        # then
        assert (code, "0 paid-budget calls" in output, "remaining 20" in output) == (0, True, True)
    finally:
        connection.close()


@pytest.mark.parametrize(
    "code, advice",
    [
        (10005, "not included in the configured plan"),
        (10010, "Pro key must use pro-api.coingecko.com"),
        (10011, "Demo key must use api.coingecko.com"),
    ],
)
def test_market_cli_preserves_sanitised_provider_advice(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: int,
    advice: str,
) -> None:
    # given
    original_client = CoinGeckoClient
    transport = httpx.MockTransport(
        lambda _request: httpx.Response(
            401,
            json={"status": {"error_code": code, "error_message": "untrusted-provider-text"}},
        )
    )

    def make_client(settings: Settings, cache: CandleCache, ledger: ApiLedger) -> CoinGeckoClient:
        return original_client(settings, cache, ledger, transport=transport)

    monkeypatch.setattr(market_cli, "get_settings", lambda: settings)
    monkeypatch.setattr(market_cli, "CoinGeckoClient", make_client)
    # when
    exit_code = market_cli.main(
        ["catalogue", "--provider", "crypto", "--access", "configured", "--yes"]
    )
    error = capsys.readouterr().err
    # then
    assert (exit_code, advice in error, "untrusted-provider-text" in error) == (2, True, False)
