"""Synthetic cache evidence tests, never proof of live CoinGecko connectivity."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from helpers import trending_bars
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe


def seed(settings: Settings, pool_id: str, *, source: str = "coingecko", days: int = 100) -> None:
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(
            PoolMeta(
                pool_id=pool_id,
                address=pool_id,
                network="solana",
                dex="synthetic-dex",
                name=f"{pool_id} / USD",
                base_symbol=pool_id,
                quote_symbol="USD",
                created_at=1796980000 - days * 86400,
                reserve_usd=20000,
                volume_h24_usd=2000,
            )
        )
        bars = [replace(bar, ts=bar.ts * 4) for bar in trending_bars()]
        cache.upsert_candles(pool_id, Timeframe.H1, bars)
        if source in {"coingecko", "fixture"}:
            record_candle_provenance(
                connection,
                pool_id,
                Timeframe.H1,
                bars,
                source="coingecko" if source == "coingecko" else "fixture",
                observed_at=1796980000,
            )
    finally:
        connection.close()


def test_default_selector_excludes_fixtures_and_unverified_cache(
    api_client: TestClient, settings: Settings
) -> None:
    # #given
    for name, source in [("verified", "coingecko"), ("fixture", "fixture"), ("unknown", "unknown")]:
        seed(settings, name, source=source)
    # #when
    response = api_client.get("/api/research/pools", params={"timeframe": "1h"})
    # #then
    assert response.status_code == 200, response.text
    assert [pool["pool_id"] for pool in response.json()["pools"]] == ["verified"]


def test_mutated_candle_loses_verified_eligibility(
    api_client: TestClient, settings: Settings
) -> None:
    # #given
    seed(settings, "changed")
    connection = connect(settings.db_file)
    connection.execute("UPDATE candles SET c = c + 0.01 WHERE pool_id = ?", ("changed",))
    connection.close()
    # #when
    body = api_client.get("/api/research/pools?timeframe=1h").json()
    # #then
    assert body["pools"] == []


def test_mixed_valid_provider_and_fixture_rows_are_not_provider_history(
    api_client: TestClient, settings: Settings
) -> None:
    # #given synthetic candles labelled with mixed, individually valid provenance
    seed(settings, "mixed")
    connection = connect(settings.db_file)
    connection.execute(
        "UPDATE candle_provenance SET source = 'fixture' "
        "WHERE pool_id = ? AND ts = (SELECT MIN(ts) FROM candles WHERE pool_id = ?)",
        ("mixed", "mixed"),
    )
    connection.close()
    # #when the default and opt-in unverified lists are read
    verified = api_client.get("/api/research/pools?timeframe=1h").json()
    unverified = api_client.get("/api/research/pools?timeframe=1h&verified_only=false").json()[
        "pools"
    ][0]["research"]
    # #then no single provider is claimed or admitted by default
    assert (
        verified["pools"],
        unverified["provider"],
        any("mixed provider and fixture" in warning for warning in unverified["warnings"]),
    ) == ([], "unknown", True)


def test_unverified_entries_are_explicitly_labelled(
    api_client: TestClient, settings: Settings
) -> None:
    # #given
    seed(settings, "unknown", source="unknown")
    # #when
    body = api_client.get("/api/research/pools?timeframe=1h&verified_only=false").json()
    # #then
    assert (
        body["pools"][0]["research"]["provider"],
        bool(body["pools"][0]["research"]["warnings"]),
    ) == ("unknown", True)


@pytest.mark.parametrize(
    "criteria",
    [
        "min_candles=100",
        "min_history_days=30",
        "min_liquidity_usd_seen=30000",
        "min_volume_h24_usd_seen=3000",
    ],
)
def test_explicit_criteria_exclude_insufficient_coverage(
    api_client: TestClient, settings: Settings, criteria: str
) -> None:
    # #given
    seed(settings, "candidate")
    # #when
    body = api_client.get(f"/api/research/pools?timeframe=1h&{criteria}").json()
    # #then
    assert body["total"] == 0


def test_no_token_symbol_blacklist(api_client: TestClient, settings: Settings) -> None:
    # #given
    seed(settings, "USDC")
    # #when
    body = api_client.get("/api/research/pools?timeframe=1h&q=USDC").json()
    # #then
    assert body["pools"][0]["pool_id"] == "USDC"


def test_selected_timeframe_changes_real_coverage(
    api_client: TestClient, settings: Settings
) -> None:
    # #given
    seed(settings, "hourly")
    # #when
    body = api_client.get("/api/research/pools?timeframe=15m").json()
    # #then
    assert body["pools"] == []


def test_search_is_literal_not_sql(api_client: TestClient, settings: Settings) -> None:
    # #given
    seed(settings, "candidate")
    # #when
    body = api_client.get(
        "/api/research/pools", params={"timeframe": "1h", "q": "' OR 1=1 --"}
    ).json()
    # #then
    assert body["total"] == 0


def test_pagination_is_stable_and_bounded(api_client: TestClient, settings: Settings) -> None:
    # #given
    seed(settings, "a")
    seed(settings, "b")
    # #when
    body = api_client.get("/api/research/pools?timeframe=1h&limit=1&offset=1").json()
    # #then
    assert ([pool["pool_id"] for pool in body["pools"]], body["total"], body["has_more"]) == (
        ["b"],
        2,
        False,
    )
