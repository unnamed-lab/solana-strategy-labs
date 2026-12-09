"""Provider status is local configuration, not a fabricated connectivity pass."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from strategy_lab.api.deps import settings_dep
from strategy_lab.api.errors import ApiError, api_error_handler
from strategy_lab.api.reference import router
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle
from strategy_lab.timeframes import Timeframe


@pytest.fixture
def status_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    def deny_provider_client(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Provider configuration must not instantiate a provider client")

    monkeypatch.setattr("strategy_lab.ingest.client.CoinGeckoClient.__init__", deny_provider_client)
    app = FastAPI()
    app.include_router(router)
    app.add_exception_handler(ApiError, api_error_handler)
    app.dependency_overrides[settings_dep] = lambda: settings
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("key,configured", [(None, False), ("   ", False), ("synthetic-key", True)])
def test_configured_never_means_connectivity_verified(
    status_client: TestClient, settings: Settings, key: str | None, configured: bool
) -> None:
    # given
    settings.coingecko_api_key = None if key is None else SecretStr(key)
    # when
    body = status_client.get("/api/providers/status").json()
    # then
    assert (body["configured"], body["connectivity"], body["connectivity_verified"]) == (
        configured,
        "not_checked",
        False,
    )


def test_status_does_not_disclose_secrets_or_provider_override(
    status_client: TestClient, settings: Settings
) -> None:
    # given
    settings.coingecko_base_url = "https://private-internal.example.test"
    # when
    text = status_client.get("/api/providers/status").text
    # then
    assert not any(
        value in text
        for value in ["placeholder-test-key", "private-internal", str(settings.db_file)]
    )


def test_missing_cache_is_reported_without_creating_it(
    status_client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    # given
    settings.db_path = tmp_path / "not-created" / "absent.sqlite"
    # when
    body = status_client.get("/api/providers/status").json()
    # then
    assert (body["cache"], settings.db_file.parent.exists()) == (
        {"available": False, "has_candles": False, "status": "unavailable"},
        False,
    )


def test_empty_cache_is_available_but_not_populated(
    status_client: TestClient, connection: sqlite3.Connection
) -> None:
    # given
    # when
    body = status_client.get("/api/providers/status").json()
    # then
    assert body["cache"] == {"available": True, "has_candles": False, "status": "available"}


def test_cached_rows_do_not_prove_the_provider_is_connected(
    status_client: TestClient, cache: CandleCache
) -> None:
    # given
    cache.upsert_candles("synthetic", Timeframe.M15, [Candle(0, 1, 2, 1, 2, 3)])
    # when
    body = status_client.get("/api/providers/status").json()
    # then
    assert (body["cache"]["has_candles"], body["connectivity_verified"]) == (True, False)


def test_capabilities_distinguish_chart_only_timeframes(status_client: TestClient) -> None:
    # given
    # when
    capabilities = status_client.get("/api/providers/status").json()["capabilities"]
    # then
    assert (
        capabilities["currency"],
        capabilities["public_reads"],
        capabilities["closed_bars_only"],
        capabilities["chart_only_timeframes"],
        "30m" in capabilities["native_timeframes"],
        capabilities["websocket"],
    ) == ("usd", "cache_only", True, ["30m"], False, False)


def test_demo_category_is_not_presented_as_a_verified_subscription_tier(
    status_client: TestClient, settings: Settings
) -> None:
    # given
    settings.coingecko_plan = "demo"
    # when
    body = status_client.get("/api/providers/status").json()
    # then
    assert (body["configured_plan"], body["connectivity_verified"]) == ("demo", False)


@pytest.mark.parametrize("path", ["/api/pools", "/api/pools/absent", "/api/pools/absent/candles"])
def test_cache_failure_is_a_sanitised_service_error(status_client: TestClient, path: str) -> None:
    # given
    # when
    response = status_client.get(path)
    # then
    assert (response.status_code, response.json()) == (
        503,
        {
            "error": {
                "code": "market_data_unavailable",
                "message": "Market data cache is unavailable.",
            }
        },
    )
