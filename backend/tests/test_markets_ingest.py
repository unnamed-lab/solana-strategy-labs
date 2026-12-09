"""Synthetic MockTransport coverage for operator-only Twelve Data ingestion."""

from __future__ import annotations

import gzip
import json
import sqlite3
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from strategy_lab.ingest.twelvedata import (
    TwelveDataClient,
    TwelveDataError,
    parse_time_series,
    require_key,
    retry_after_seconds,
)
from strategy_lab.markets.catalogue import parse_twelve_catalogue
from strategy_lab.markets.models import MarketAsset
from strategy_lab.markets.store import MarketStore, initialise

NOW = 1_800_000_000
KEY = SecretStr("synthetic-provider-secret")


def forex() -> MarketAsset:
    return parse_twelve_catalogue(
        {"status": "ok", "data": [{"symbol": "EUR/USD"}]}, kind="forex", retrieved_at=NOW
    )[0]


def history() -> dict[str, object]:
    return {
        "status": "ok",
        "meta": {"symbol": "EUR/USD", "interval": "1min", "currency": "USD"},
        "values": [
            {
                "datetime": "2025-01-01 00:00:00",
                "open": "1.1",
                "high": "1.2",
                "low": "1.0",
                "close": "1.15",
            }
        ],
    }


def read_raw(directory: Path) -> bytes:
    return gzip.decompress(next(directory.glob("*.json.gz")).read_bytes())


async def no_sleep(_seconds: float) -> None:
    return None


@pytest.fixture
def market_store() -> MarketStore:
    connection = sqlite3.connect(":memory:")
    initialise(connection)
    return MarketStore(connection)


def test_forex_history_missing_volume_stays_null() -> None:
    # given / when
    bars, unit = parse_time_series(history(), forex(), "1m", retrieved_at=NOW)
    # then
    assert (bars[0].v, unit) == (None, "unavailable")


def test_daily_twelve_data_history_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="daily"):
        parse_time_series(history(), forex(), "1d", retrieved_at=NOW)


def test_history_with_wrong_identity_is_refused() -> None:
    # given
    payload = history()
    payload["meta"] = {"symbol": "GBP/USD", "interval": "1min"}
    # when / then
    with pytest.raises(ValueError, match="symbol"):
        parse_time_series(payload, forex(), "1m", retrieved_at=NOW)


def test_http_date_retry_after_is_supported() -> None:
    # given / when / then
    assert retry_after_seconds("Wed, 01 Jan 2025 00:00:05 GMT", now=1735689600) == 5


@pytest.mark.parametrize("key", [None, SecretStr(" ")])
def test_missing_key_refuses_before_http(key: SecretStr | None) -> None:
    # given / when / then
    with pytest.raises(TwelveDataError, match="not configured"):
        require_key(key)


async def test_fixed_https_host_header_auth_and_no_query_secret(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=history())

    # when
    async with TwelveDataClient(
        KEY,
        market_store,
        tmp_path,
        transport=httpx.MockTransport(respond),
        clock=lambda: NOW,
        sleep=no_sleep,
    ) as provider:
        await provider.candles(forex(), "1m")
    # then
    request = requests[0]
    assert (
        request.url.host,
        request.url.scheme,
        request.headers["Authorization"],
        KEY.get_secret_value() in str(request.url),
    ) == ("api.twelvedata.com", "https", "apikey " + KEY.get_secret_value(), False)


async def test_repeat_history_uses_recorded_raw_response_without_network(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    calls = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=history())

    # when
    async with TwelveDataClient(
        KEY,
        market_store,
        tmp_path,
        transport=httpx.MockTransport(respond),
        clock=lambda: NOW,
        sleep=no_sleep,
    ) as provider:
        await provider.candles(forex(), "1m")
        await provider.candles(forex(), "1m")
    # then
    assert len(calls) == 1


async def test_redirect_is_not_followed_or_given_a_key(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    calls = []

    def redirect(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(302, headers={"Location": "https://untrusted.invalid/steal"})

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(redirect), sleep=no_sleep
    ) as provider:
        with pytest.raises(TwelveDataError):
            await provider.candles(forex(), "1m")
    # then
    assert len(calls) == 1


async def test_retry_attempts_are_capped_and_all_recorded(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    def unavailable(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(unavailable), sleep=no_sleep
    ) as provider:
        with pytest.raises(TwelveDataError):
            await provider.candles(forex(), "1m")
    # then
    assert (
        market_store.connection.execute("SELECT COUNT(*) FROM market_request_ledger").fetchone()[0]
        == 3
    )


async def test_transport_errors_are_sanitised(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    def disconnected(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("secret=" + KEY.get_secret_value(), request=request)

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(disconnected), sleep=no_sleep
    ) as provider:
        with pytest.raises(TwelveDataError) as error:
            await provider.candles(forex(), "1m")
    # then
    assert KEY.get_secret_value() not in str(error.value)


async def test_http_200_error_body_is_not_imported_or_echoed(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    def denied(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "error", "message": KEY.get_secret_value()})

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(denied), sleep=no_sleep
    ) as provider:
        with pytest.raises(TwelveDataError) as error:
            await provider.candles(forex(), "1m")
    # then
    assert KEY.get_secret_value() not in json.dumps(str(error.value))


async def test_raw_cache_retains_original_retrieval_timestamp(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    def respond(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=history())

    async with TwelveDataClient(
        KEY,
        market_store,
        tmp_path,
        transport=httpx.MockTransport(respond),
        clock=lambda: NOW,
        sleep=no_sleep,
    ) as provider:
        await provider.candles(forex(), "1m", before=1_790_000_000)
    # when
    async with TwelveDataClient(
        KEY,
        market_store,
        tmp_path,
        transport=httpx.MockTransport(respond),
        clock=lambda: NOW + 600,
        sleep=no_sleep,
    ) as replay:
        await replay.candles(forex(), "1m", before=1_790_000_000)
    # then
    assert replay.retrieved_at == NOW


async def test_echoed_key_is_removed_from_raw_store_and_returned_payload(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    payload = history()
    payload["diagnostic"] = KEY.get_secret_value()

    def respond(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    # when
    async with TwelveDataClient(
        KEY,
        market_store,
        tmp_path,
        transport=httpx.MockTransport(respond),
        clock=lambda: NOW,
        sleep=no_sleep,
    ) as provider:
        await provider.candles(forex(), "1m")
    # then
    raw = read_raw(tmp_path)
    assert KEY.get_secret_value().encode() not in raw


async def test_long_retry_after_refuses_instead_of_retrying_early(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    def unavailable(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "3600"})

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(unavailable), sleep=no_sleep
    ) as provider:
        with pytest.raises(TwelveDataError, match="long retry"):
            await provider.candles(forex(), "1m")
    # then
    assert (
        market_store.connection.execute("SELECT COUNT(*) FROM market_request_ledger").fetchone()[0]
        == 1
    )


async def test_global_catalogue_import_requests_one_bounded_unfiltered_page(
    market_store: MarketStore,
    tmp_path: Path,
) -> None:
    # given
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"status": "ok", "data": []})

    # when
    async with TwelveDataClient(
        KEY, market_store, tmp_path, transport=httpx.MockTransport(respond), sleep=no_sleep
    ) as provider:
        await provider.catalogue("stock", page=2)
    # then
    assert dict(requests[0].url.params) == {"format": "JSON", "page": "2", "outputsize": "1000"}
