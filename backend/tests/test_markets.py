"""Synthetic, offline market catalogue and cache tests. No production seeds."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from strategy_lab.api.deps import settings_dep
from strategy_lab.api.errors import ApiError, api_error_handler
from strategy_lab.api.markets import router
from strategy_lab.config import Settings
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.markets import __main__ as market_cli
from strategy_lab.markets.__main__ import _crypto_candles, main
from strategy_lab.markets.catalogue import parse_crypto, parse_twelve_catalogue
from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore, initialise

NOW = 1_800_000_000


def stock(exchange: str = "SYNTHETIC", country: str = "Test country") -> MarketAsset:
    return parse_twelve_catalogue(
        {
            "status": "ok",
            "data": [
                {
                    "symbol": "SYN",
                    "name": "Synthetic instrument",
                    "exchange": exchange,
                    "country": country,
                    "currency": "USD",
                }
            ],
        },
        kind="stock",
        retrieved_at=NOW,
    )[0]


def crypto() -> MarketAsset:
    return parse_crypto(
        [{"id": "synthetic-coin", "symbol": "syn", "name": "Synthetic coin", "market_cap_rank": 1}],
        NOW,
    )[0]


def candle(ts: int = 1_700_000_000, volume: float | None = None) -> MarketCandle:
    return MarketCandle(ts=ts, o=10, h=12, l=9, c=11, v=volume)


def cache_file(path: Path) -> MarketStore:
    connection = sqlite3.connect(path)
    initialise(connection)
    return MarketStore(connection)


def client(settings: Settings) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.add_exception_handler(ApiError, api_error_handler)
    app.dependency_overrides[settings_dep] = lambda: settings
    return TestClient(app)


def test_stock_identity_distinguishes_exchange_and_country() -> None:
    # given / when
    assets = [stock(), stock(exchange="OTHER"), stock(country="Elsewhere")]
    # then
    assert len({asset.id for asset in assets}) == 3


def test_stock_catalogue_is_not_ranked() -> None:
    # given / when / then
    assert stock().rank is None


@pytest.mark.parametrize("rank", [None, 0, 101, True, 1.5])
def test_crypto_catalogue_refuses_invalid_market_cap_rank(rank: object) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        parse_crypto(
            [{"id": "synthetic", "symbol": "SYN", "name": "Synthetic", "market_cap_rank": rank}],
            NOW,
        )


def test_controls_are_removed_from_display_metadata() -> None:
    # given / when / then
    assert stock(exchange="EX\x00CHANGE").exchange == "EXCHANGE"


@pytest.mark.parametrize(
    "updates",
    [{"h": 8}, {"l": 11}, {"o": float("nan")}, {"c": float("inf")}, {"v": -1}, {"o": True}],
)
def test_bad_ohlc_and_volume_are_rejected(updates: dict[str, object]) -> None:
    # given / when / then
    with pytest.raises(ValidationError):
        MarketCandle.model_validate({**candle().model_dump(), **updates})


def test_read_constructor_does_not_initialise_tables() -> None:
    # given
    connection = sqlite3.connect(":memory:")
    # when / then
    try:
        assert not MarketStore(connection).available()
    finally:
        connection.close()


def test_search_treats_wildcards_and_sql_as_literal(tmp_path: Path) -> None:
    # given
    store = cache_file(tmp_path / "markets.sqlite")
    store.save_assets([stock()])
    # when / then
    try:
        assert [store.search(query=q)[1] for q in ("%", "_", "' OR 1=1 --")] == [0, 0, 0]
    finally:
        store.connection.close()


def test_search_is_case_insensitive_and_exchange_scoped(tmp_path: Path) -> None:
    # given
    store = cache_file(tmp_path / "markets.sqlite")
    store.save_assets([stock(), stock(exchange="OTHER")])
    # when / then
    try:
        assert store.search(query="synthetic", exchange="other")[1] == 1
    finally:
        store.connection.close()


def test_candle_cursor_is_exclusive_and_volume_stays_null(tmp_path: Path) -> None:
    # given
    store = cache_file(tmp_path / "markets.sqlite")
    asset = stock()
    store.save_assets([asset])
    store.save_candles(
        asset,
        "1m",
        [candle(1000), candle(1060), candle(1120)],
        retrieved_at=NOW,
        volume_unit="unavailable",
    )
    # when
    page = store.candles(asset.id, "1m", before=1120, limit=1)
    # then
    try:
        assert (page.candles[0].ts, page.candles[0].v, page.has_more) == (1060, None, True)
    finally:
        store.connection.close()


def test_completed_candles_are_immutable_on_repeat_import(tmp_path: Path) -> None:
    # given
    store = cache_file(tmp_path / "markets.sqlite")
    asset = stock()
    store.save_assets([asset])
    store.save_candles(asset, "1m", [candle()], retrieved_at=NOW, volume_unit="shares")
    # when
    written = store.save_candles(
        asset, "1m", [candle(volume=999)], retrieved_at=NOW, volume_unit="shares"
    )
    # then
    try:
        assert (written, store.candles(asset.id, "1m").candles[0].v) == (0, None)
    finally:
        store.connection.close()


def test_unsettled_bar_is_refused_by_storage(tmp_path: Path) -> None:
    # given
    store = cache_file(tmp_path / "markets.sqlite")
    asset = stock()
    store.save_assets([asset])
    # when / then
    try:
        with pytest.raises(ValueError, match="incomplete"):
            store.save_candles(asset, "1m", [candle(NOW)], retrieved_at=NOW, volume_unit="shares")
    finally:
        store.connection.close()


def test_missing_cache_reads_return_operator_notice_without_creating_file(
    settings: Settings,
) -> None:
    # given
    with client(settings) as browser:
        # when
        responses = [
            browser.get("/api/markets/assets?kind=crypto"),
            browser.get("/api/markets/candles?asset_id=missing&timeframe=1d"),
        ]
    # then
    assert all(response.status_code == 200 and response.json()["notice"] for response in responses)
    assert not settings.db_file.exists()


def test_existing_pool_database_does_not_gain_market_tables_on_read(settings: Settings) -> None:
    # given
    connection = sqlite3.connect(settings.db_file)
    connection.execute("CREATE TABLE unrelated (id INTEGER)")
    connection.close()
    # when
    with client(settings) as browser:
        browser.get("/api/markets/assets")
    # then
    connection = sqlite3.connect(settings.db_file)
    try:
        assert not MarketStore(connection).available()
    finally:
        connection.close()


def test_crypto_chart_uses_cached_ohlc_with_unavailable_volume(settings: Settings) -> None:
    # given
    store = cache_file(settings.db_file)
    asset = crypto()
    store.save_assets([asset])
    store.save_candles(
        asset, "1d", [candle(1_699_920_000)], retrieved_at=NOW, volume_unit="unavailable"
    )
    store.connection.close()
    # when
    with client(settings) as browser:
        response = browser.get(
            "/api/markets/candles", params={"asset_id": asset.id, "timeframe": "1d"}
        )
    # then
    body = response.json()
    assert (body["provider"], body["volume_unit"], body["candles"][0]["v"], body["notice"]) == (
        "coingecko",
        "unavailable",
        None,
        None,
    )


def test_api_search_returns_total_and_original_wire_aliases(settings: Settings) -> None:
    # given
    store = cache_file(settings.db_file)
    store.save_assets([stock(), stock(exchange="OTHER")])
    store.connection.close()
    # when
    with client(settings) as browser:
        body = browser.get("/api/markets/assets?kind=stock&limit=1").json()
    # then
    assert (
        body["total"],
        body["has_more"],
        body["assets"][0]["chart_only"],
        body["assets"][0]["chartOnly"],
    ) == (2, True, True, True)


@pytest.mark.parametrize("query", ["limit=0", "offset=10001", "kind=bonds", "limit=101"])
def test_asset_query_bounds_are_enforced(settings: Settings, query: str) -> None:
    # given / when / then
    with client(settings) as browser:
        assert browser.get("/api/markets/assets?" + query).status_code == 422


def test_auto_chart_interval_is_refused(settings: Settings) -> None:
    # given / when / then
    with client(settings) as browser:
        assert browser.get("/api/markets/candles?asset_id=x&timeframe=auto").status_code == 422


def test_corrupt_cache_returns_sanitised_error(settings: Settings) -> None:
    # given
    settings.db_file.write_bytes(b"not sqlite")
    # when
    with client(settings) as browser:
        response = browser.get("/api/markets/assets")
    # then
    assert response.status_code == 503 and str(settings.db_file) not in response.text


def test_cli_dry_run_does_not_need_credentials_or_storage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given / when
    code = main(["catalogue", "--provider", "crypto"])
    # then
    assert code == 0 and "Dry run" in capsys.readouterr().out


def test_crypto_adapter_accepts_integral_float_timestamp_and_keeps_volume_absent() -> None:
    # given / when
    bars = _crypto_candles(
        [[1_699_920_000.0, 10, 12, 9, 11]],
        start=1_699_920_000,
        end=1_700_006_400,
        seconds=86400,
        now=NOW,
    )
    # then
    assert bars[0].v is None


def test_crypto_cli_imports_via_existing_client_with_bounded_daily_range(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    calls: list[tuple[str, str, int, int]] = []

    async def top(_self: CoinGeckoClient, *, keyless: bool = False) -> list[dict[str, object]]:
        return [
            {
                "id": "synthetic-coin",
                "symbol": "syn",
                "name": "Synthetic coin",
                "market_cap_rank": 1,
            }
        ]

    async def ohlc(
        _self: CoinGeckoClient, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]:
        calls.append((coin_id, timeframe, start, end))
        return [[float(start), 10, 12, 9, 11]]

    monkeypatch.setattr(market_cli, "get_settings", lambda: settings)
    monkeypatch.setattr(CoinGeckoClient, "fetch_top_crypto", top)
    monkeypatch.setattr(CoinGeckoClient, "fetch_coin_ohlc", ohlc)
    # when
    assert main(["catalogue", "--provider", "crypto", "--yes"]) == 0
    code = main(
        [
            "candles",
            "--asset",
            "coingecko:crypto:synthetic-coin",
            "--tf",
            "1d",
            "--limit",
            "5000",
            "--yes",
        ]
    )
    # then
    assert code == 0 and calls[0][3] - calls[0][2] == 180 * 86400


def test_crypto_cli_missing_key_does_not_create_database(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    monkeypatch.setattr(
        market_cli, "get_settings", lambda: settings.model_copy(update={"coingecko_api_key": None})
    )
    # when
    code = main(["catalogue", "--provider", "crypto", "--access", "configured", "--yes"])
    # then
    assert code == 2 and not settings.db_file.exists()
