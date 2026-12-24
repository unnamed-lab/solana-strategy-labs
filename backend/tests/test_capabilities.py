"""Canonical dataset v2 fields and capability derivation. Synthetic fixtures only."""

from __future__ import annotations

import sqlite3

from strategy_lab.config import Settings
from strategy_lab.ingest.capabilities import (
    REVISION_HORIZON_SECONDS,
    capabilities_for,
    coin_cache_max_age,
    coin_instrument_id_v2,
    pool_instrument_id,
)
from strategy_lab.ingest.datasets import DatasetWindow, describe_asset_dataset, describe_dataset
from strategy_lab.markets.store import MarketStore, initialise
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe
from test_api import POOL
from test_asset_runs import START, synthetic_asset, synthetic_daily_bars
from test_datasets import evidence
from test_markets import NOW as MARKETS_NOW
from test_markets import cache_file, candle, crypto, stock
from test_markets import client as markets_client


def test_pool_instrument_id_strips_solana_prefix() -> None:
    # given / when / then
    assert pool_instrument_id("abc123") == "pool:coingecko:solana:abc123"
    assert pool_instrument_id("solana_abc123") == "pool:coingecko:solana:abc123"


def test_coin_instrument_id_v2_format() -> None:
    # given / when / then
    assert coin_instrument_id_v2("bitcoin") == "crypto:coingecko:bitcoin"


def test_identity_only_asset_is_discoverable_not_chartable() -> None:
    # given / when
    caps = capabilities_for(
        intervals_present=[],
        intervals_complete=[],
        volume_available=False,
        short_model="none",
    )
    # then
    assert caps["discoverable"] is True
    assert caps["reference_chartable"] is False
    assert caps["backtestable_intervals"] == []
    assert caps["paper_capable"] is False
    assert caps["live_eligible"] is False


def test_coin_capabilities_volume_unavailable_and_short_not_executable() -> None:
    # given / when
    caps = capabilities_for(
        intervals_present=["1h"],
        intervals_complete=["1h"],
        volume_available=False,
        short_model="hypothetical_reference",
    )
    # then
    assert caps["reference_chartable"] is True
    assert caps["backtestable_intervals"] == ["1h"]
    assert caps["volume_available"] is False
    assert caps["short_model"] == "hypothetical_reference"
    assert caps["short_executable"] is False


def test_pool_capabilities_short_executable() -> None:
    # given / when
    caps = capabilities_for(
        intervals_present=["15m"],
        intervals_complete=["15m"],
        volume_available=True,
        short_model="margin_borrow",
    )
    # then
    assert caps["volume_available"] is True
    assert caps["short_model"] == "margin_borrow"
    assert caps["short_executable"] is True


def test_coin_cache_age_short_inside_revision_horizon() -> None:
    # given
    now = 1_800_000_000
    # when / then
    assert coin_cache_max_age(now - 3600, now) == 300
    assert coin_cache_max_age(now - REVISION_HORIZON_SECONDS - 3600, now) == 31_536_000


def test_pool_dataset_carries_v2_fields(settings: Settings) -> None:
    # given
    window = evidence(settings)
    connection = connect(settings.db_file)
    try:
        # when
        description, bars = describe_dataset(
            connection, POOL, Timeframe.M15, window, now=window.end + 3600
        )
    finally:
        connection.close()
    # then
    assert description["dataset_schema"] == "dataset/v2"
    assert description["instrument_id"].startswith("pool:coingecko:solana:")
    assert description["instrument_id"].endswith(POOL.removeprefix("solana_"))
    assert description["capabilities"]["backtestable_intervals"] == ["15m"]
    assert description["capabilities"]["volume_available"] is True
    assert len(description["fingerprint"]) == 64
    assert len(bars) > 0


def test_asset_dataset_carries_v2_capabilities(connection: sqlite3.Connection) -> None:
    # given
    initialise(connection)
    store = MarketStore(connection)
    asset = synthetic_asset()
    store.save_assets([asset])
    store.save_candles(
        asset,
        "1d",
        synthetic_daily_bars(120),
        retrieved_at=START + 121 * 86400,
        volume_unit="unavailable",
    )
    # when
    description, _ = describe_asset_dataset(
        connection,
        asset,
        Timeframe.D1,
        DatasetWindow(start=START, end=START + 120 * 86400),
        now=START + 200 * 86400,
    )
    # then
    assert description["dataset_schema"] == "dataset/v2"
    assert description["instrument_id"] == "crypto:coingecko:synthetic-coin"
    assert description["capabilities"]["backtestable_intervals"] == ["1d"]
    assert description["capabilities"]["volume_available"] is False
    assert description["capabilities"]["short_model"] == "hypothetical_reference"
    assert description["capabilities"]["short_executable"] is False
    assert description["revision_horizon_seconds"] == REVISION_HORIZON_SECONDS


def test_markets_assets_carry_derived_capabilities(settings: Settings) -> None:
    # given
    store = cache_file(settings.db_file)
    asset = crypto()
    store.save_assets([asset, stock()])
    store.save_candles(
        asset, "1d", [candle(1_699_920_000)], retrieved_at=MARKETS_NOW, volume_unit="unavailable"
    )
    store.connection.close()
    # when
    with markets_client(settings) as browser:
        body = browser.get("/api/markets/assets").json()
    # then
    by_kind = {row["kind"]: row for row in body["assets"]}
    crypto_caps = by_kind["crypto"]["capabilities"]
    assert crypto_caps["candlestick_intervals"] == ["1d"]
    assert crypto_caps["backtestable_intervals"] == []
    assert crypto_caps["volume_available"] is False
    assert crypto_caps["short_model"] == "hypothetical_reference"
    assert by_kind["crypto"]["chartOnly"] is True
    assert by_kind["stock"]["capabilities"]["reference_chartable"] is False
    assert by_kind["stock"]["capabilities"]["short_model"] == "none"
