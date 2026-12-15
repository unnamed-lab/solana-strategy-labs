"""Shared test fixtures.

Every test runs against a temporary SQLite file and a temporary cache. No test
touches the network: the suite must pass with outbound traffic blocked.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.store import connect


@pytest.fixture(autouse=True)
def _never_read_the_developers_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A test must not pick up a real key or host from the working `.env`."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    # Lifespan reads get_settings directly, outside dependency overrides.
    monkeypatch.setenv("DB_PATH", str(tmp_path / "lifespan.sqlite"))
    get_settings.cache_clear()


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(tmp_path / "test.sqlite")
    yield conn
    conn.close()


@pytest.fixture
def cache(connection: sqlite3.Connection) -> CandleCache:
    return CandleCache(connection)


@pytest.fixture
def ledger(connection: sqlite3.Connection) -> ApiLedger:
    return ApiLedger(connection)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        coingecko_api_key=SecretStr("placeholder-test-key"),
        coingecko_base_url="https://data.example.test/api/v3",
        db_path=tmp_path / "test.sqlite",
        cache_dir=tmp_path / "cache",
        coingecko_budget_soft=10,
        coingecko_budget_hard=20,
        coingecko_max_rpm=6_000,
    )


@pytest.fixture
def api_client(settings: Settings) -> Iterator[TestClient]:
    """A FastAPI client over the temporary database, with no seeding.

    Each test seeds the pools and bars it needs, so a fixture that silently
    provided data could make a test pass without the data it claims to exercise.
    """
    from strategy_lab.api.app import app
    from strategy_lab.api.deps import connection_dep, settings_dep

    def temp_connection() -> Iterator[sqlite3.Connection]:
        connection = connect(settings.db_file, check_same_thread=False)
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[connection_dep] = temp_connection
    app.dependency_overrides[settings_dep] = lambda: settings
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def seeded_run(settings: Settings) -> str:
    """One stored run over synthetic bars, for the routes that read a run."""
    from helpers import simple_strategy, trending_bars
    from strategy_lab.engine.runner import single_pool_run
    from strategy_lab.engine.runstore import RunStore
    from strategy_lab.ingest.cache import CandleCache
    from strategy_lab.ingest.models import PoolMeta, Timeframe

    bars = trending_bars()
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(
            PoolMeta(
                pool_id="anchor-pool",
                network="solana",
                address="anchor-pool",
                name="Anchor / USD",
                base_symbol="ANC",
                quote_symbol="USD",
            )
        )
        cache.upsert_candles("anchor-pool", Timeframe.M15, bars)
        outcome = single_pool_run(
            strategy=simple_strategy(),
            pool_id="anchor-pool",
            candles=bars,
            store=RunStore(connection),
        )
    finally:
        connection.close()
    return outcome.run_id


@pytest.fixture
def settings_for_rpc(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the deployment at a test RPC host, so no test can reach a real node."""
    monkeypatch.setattr(settings, "solana_rpc_url", "https://rpc.example.test")
    monkeypatch.setattr(settings, "solana_network", "devnet")


@pytest.fixture(autouse=True)
def _fresh_rate_limiter() -> Iterator[None]:
    """Every test starts with empty counters.

    The limiter is process-global on purpose, so without this a test that trips a
    limit would leave the next one refused for a request it never made.
    """
    from strategy_lab.api.app import _limiter

    _limiter.reset()
    yield
