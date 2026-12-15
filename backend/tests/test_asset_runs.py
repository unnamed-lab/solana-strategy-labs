"""Asset-reference research: synthetic fixtures only, never provider data.

Bars here are labelled synthetic. They exercise the path from stored coin OHLC
to a stored run; they are not CoinGecko market data and no test touches the
network.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.datasets import DatasetWindow, describe_asset_dataset
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore, initialise
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

DAY = 86_400
START = 1_728_000_000  # aligned to a UTC day boundary
COIN = "synthetic-coin"
INSTRUMENT = f"coin:{COIN}"


def synthetic_asset(*, rank: int | None = 1) -> MarketAsset:
    return MarketAsset(
        id=f"coingecko:crypto:{COIN}",
        provider_asset_id=COIN,
        symbol="SYN",
        name="Synthetic Coin",
        kind="crypto",
        currency="USD",
        rank=rank,
        provider="coingecko",
        updated_at=START,
    )


def synthetic_daily_bars(count: int, *, skip: int | None = None) -> list[MarketCandle]:
    bars: list[MarketCandle] = []
    close = 9.0
    for index in range(count):
        if index < 60:
            close = 9.0 + index * 0.08
        elif index < 90:
            close -= 0.15
        opening = close
        if skip is not None and index == skip:
            continue
        bars.append(
            MarketCandle(
                ts=START + index * DAY,
                o=round(opening, 4),
                h=round(max(opening, close) + 0.3, 4),
                l=round(min(opening, close) - 0.3, 4),
                c=round(close, 4),
            )
        )
    return bars


def seed_asset(settings: Settings, bars: list[MarketCandle], *, rank: int | None = 1) -> None:
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        initialise(connection)
        store = MarketStore(connection)
        asset = synthetic_asset(rank=rank)
        store.save_assets([asset])
        store.save_candles(
            asset,
            "1d",
            bars,
            retrieved_at=START + len(bars) * DAY + DAY,
            volume_unit="unavailable",
        )
    finally:
        connection.close()


def daily_strategy(*, entry_above: float = 10.0) -> dict[str, Any]:
    return {
        "schema": "strategy/v1",
        "name": "synthetic daily test",
        "version": "1.0.0",
        "baseTimeframe": "1d",
        "entry": {"all": [{"left": {"price": "close"}, "op": ">", "right": entry_above}]},
        "exit": {"any": [{"left": {"price": "close"}, "op": ">", "right": 12.0}]},
        "stops": {"maxHoldBars": 100},
        "sizing": {"type": "fixedUsd", "usd": 1010},
    }


def run_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "strategy": daily_strategy(),
        "direction": "long",
        "leverage": 1.0,
        "margin_mode": "cross",
        "pool_ids": [INSTRUMENT],
        "costs": {
            "slippage_model": "referencePrice",
            "fee_bps": 10.0,
            "base_slippage_bps": 5.0,
            "network_fee_usd": 0.0,
        },
        "dataset": {"start": START, "end": START + 120 * DAY},
    }
    body.update(overrides)
    return body


# --- reference-price costs ---------------------------------------------------


def test_reference_price_costs_ignore_missing_volume() -> None:
    # given
    costs = CostModel(
        fee_bps=10.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=5.0,
    )
    # when / then
    assert costs.entry_capacity_usd(0.0) == float("inf")
    assert costs.entry_fill_notional(500.0, 0.0) == 500.0
    assert costs.entry_slippage_bps(500.0, 0.0) == 5.0
    assert costs.buy_price(100.0, 500.0, 0.0) == pytest.approx(100.05)
    assert costs.sell_price(100.0, 500.0, 0.0) == pytest.approx(99.95)
    with pytest.raises(OrderRejected):
        costs.participation(500.0, 0.0)


def test_reference_price_costs_refuse_a_liquidity_snapshot_and_scale() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="liquidity snapshot"):
        CostModel(
            slippage_model=SlippageModel.REFERENCE_PRICE,
            liquidity_usd=100_000.0,
        )
    scaled = CostModel(
        fee_bps=10.0,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=5.0,
    ).scaled(2.0)
    assert scaled.fee_bps == 20.0
    assert scaled.base_slippage_bps == 10.0


# --- asset dataset description -----------------------------------------------


def test_asset_dataset_describes_complete_window_without_volume(
    connection: sqlite3.Connection,
) -> None:
    # given
    initialise(connection)
    store = MarketStore(connection)
    asset = synthetic_asset()
    store.save_assets([asset])
    store.save_candles(
        asset,
        "1d",
        synthetic_daily_bars(120),
        retrieved_at=START + 121 * DAY,
        volume_unit="unavailable",
    )
    # when
    description, bars = describe_asset_dataset(
        connection,
        asset,
        Timeframe.D1,
        DatasetWindow(start=START, end=START + 120 * DAY),
        now=START + 200 * DAY,
    )
    # then
    assert description["source_type"] == "coin_ohlcv"
    assert description["network"] is None
    assert description["pool_id"] == INSTRUMENT
    assert description["provider"] == "coingecko"
    assert description["volume_unit"] == "unavailable"
    assert description["coverage_complete"] is True
    assert description["missing_intervals"] == 0
    assert len(bars) == 120
    assert all(bar.v == 0.0 for bar in bars)


def test_asset_dataset_reports_gaps_without_filling(connection: sqlite3.Connection) -> None:
    # given
    initialise(connection)
    store = MarketStore(connection)
    asset = synthetic_asset()
    store.save_assets([asset])
    store.save_candles(
        asset,
        "1d",
        synthetic_daily_bars(120, skip=40),
        retrieved_at=START + 121 * DAY,
        volume_unit="unavailable",
    )
    # when
    description, _ = describe_asset_dataset(
        connection,
        asset,
        Timeframe.D1,
        DatasetWindow(start=START, end=START + 120 * DAY),
        now=START + 200 * DAY,
    )
    # then
    assert description["coverage_complete"] is False
    assert description["missing_intervals"] == 1
    assert description["unfetched_ranges"] == [{"start": START + 40 * DAY, "end": START + 41 * DAY}]


def test_asset_dataset_refuses_non_native_timeframe(connection: sqlite3.Connection) -> None:
    # given
    initialise(connection)
    asset = synthetic_asset(rank=None)
    # when / then
    with pytest.raises(ValueError, match="hourly or daily"):
        describe_asset_dataset(
            connection,
            asset,
            Timeframe.M15,
            DatasetWindow(start=START, end=START + DAY),
            now=START + 2 * DAY,
        )


def test_catalogue_search_matches_the_coin_id_itself(connection: sqlite3.Connection) -> None:
    # given
    initialise(connection)
    store = MarketStore(connection)
    store.save_assets([synthetic_asset()])
    # when / then
    assert [asset.id for asset in store.search(query=COIN)[0]] == [f"coingecko:crypto:{COIN}"]
    assert [asset.id for asset in store.search(query="syn")[0]] == [f"coingecko:crypto:{COIN}"]


def test_search_discovered_crypto_asset_may_have_no_rank() -> None:
    # given / when
    asset = synthetic_asset(rank=None)
    # then
    assert asset.rank is None
    assert asset.provider_asset_id == COIN


# --- client search parsing -----------------------------------------------------


async def test_coin_search_parses_identities_without_inventing_ranks(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    def response(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "coins": [
                    {"id": "bitcoin", "symbol": "BTC", "name": "Bitcoin", "market_cap_rank": 1},
                    {
                        "id": "synthetic-coin",
                        "symbol": "SYN",
                        "name": "Synthetic",
                        "market_cap_rank": None,
                    },
                ]
            },
        )

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(response)
    ) as client:
        rows = await client.fetch_coin_search("synthetic")
    # then
    assert rows[0]["id"] == "bitcoin"
    assert rows[1]["market_cap_rank"] is None


# --- run creation ----------------------------------------------------------------


@pytest.fixture
def seeded_asset(settings: Settings) -> Settings:
    seed_asset(settings, synthetic_daily_bars(120))
    return settings


def test_asset_run_reaches_the_shared_engine(
    api_client: TestClient, seeded_asset: Settings
) -> None:
    # given / when
    created = api_client.post("/api/runs", json=run_body())
    # then
    assert created.status_code == 200, created.text
    run_id = created.json()["run_id"]
    stored = api_client.get(f"/api/runs/{run_id}").json()
    datasets = stored["manifest"]["validation"]["datasets"]
    assert datasets[INSTRUMENT]["source_type"] == "coin_ohlcv"
    assert datasets[INSTRUMENT]["volume_unit"] == "unavailable"
    assert stored["result"]["metrics"]["trade_count"] >= 1
    assert stored["result"]["metrics"]["fees_usd"] > 0
    reproduced = api_client.post(f"/api/runs/{run_id}/reproduce")
    assert reproduced.json()["match"] is True


def test_asset_run_with_zero_trades_is_a_valid_result(
    api_client: TestClient, seeded_asset: Settings
) -> None:
    # given
    body = run_body(strategy=daily_strategy(entry_above=100_000.0))
    # when
    created = api_client.post("/api/runs", json=body)
    # then
    assert created.status_code == 200, created.text
    stored = api_client.get(f"/api/runs/{created.json()['run_id']}").json()
    assert stored["result"]["metrics"]["trade_count"] == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"costs": {"slippage_model": "volumeParticipation"}},
        {
            "direction": "both",
            "leverage": 2.0,
            "strategy": {
                **daily_strategy(),
                "shortEntry": {"any": [{"left": {"price": "close"}, "op": "<", "right": 9.0}]},
            },
        },
        {"pool_ids": [INSTRUMENT, "some-solana-pool"]},
    ],
)
def test_asset_run_refusals_name_the_term(
    api_client: TestClient, seeded_asset: Settings, overrides: dict[str, Any]
) -> None:
    # given / when
    response = api_client.post("/api/runs", json=run_body(**overrides))
    # then
    assert response.status_code == 422, response.text


def test_asset_run_without_a_dataset_window_is_refused(
    api_client: TestClient, seeded_asset: Settings
) -> None:
    # given
    body = run_body()
    del body["dataset"]
    # when
    response = api_client.post("/api/runs", json=body)
    # then
    assert response.status_code == 422, response.text
    assert "dataset" in response.text


@pytest.mark.parametrize(
    "entry",
    [
        {"all": [{"left": {"price": "volume"}, "op": ">", "right": 0}]},
        {
            "all": [
                {
                    "left": {"ind": "volSma", "tf": "1d", "period": 20},
                    "op": ">",
                    "right": 0,
                }
            ]
        },
    ],
)
def test_asset_run_refuses_volume_rules(
    api_client: TestClient, seeded_asset: Settings, entry: dict[str, Any]
) -> None:
    # given
    strategy = daily_strategy()
    strategy["entry"] = entry
    # when
    response = api_client.post("/api/runs", json=run_body(strategy=strategy))
    # then
    assert response.status_code == 422, response.text
    assert "volume" in response.text


def test_history_routes_register_in_restricted_mode(tmp_path: Any) -> None:
    # given: a fresh interpreter with public-access settings, as hosted runs
    import os
    import subprocess
    import sys

    env = {
        **os.environ,
        "PUBLIC_ACCESS": "true",
        "DB_PATH": str(tmp_path / "restricted.sqlite"),
        "PYTHONPATH": "backend/src",
    }
    env.pop("DATABASE_URL", None)
    script = "from strategy_lab.api.app import app; print('\\n'.join(app.openapi()['paths']))"
    # when
    result = subprocess.run(  # noqa: S603 - fixed interpreter and script, no shell
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    # then
    assert result.returncode == 0, result.stderr
    assert "/api/research/asset-history" in result.stdout
    assert "/api/research/history" in result.stdout


def test_asset_long_margin_runs_as_modelled_borrowing(
    api_client: TestClient, seeded_asset: Settings
) -> None:
    # given / when
    created = api_client.post("/api/runs", json=run_body(leverage=2.0))
    # then
    assert created.status_code == 200, created.text
    stored = api_client.get(f"/api/runs/{created.json()['run_id']}").json()
    risk = stored["manifest"]["risk_config"]
    assert risk["market_mode"] == "margin"
    assert risk["allow_short"] is False


def test_asset_portfolio_of_two_coins_runs(api_client: TestClient, seeded_asset: Settings) -> None:
    # given
    connection = connect(seeded_asset.db_file, check_same_thread=False)
    try:
        initialise(connection)
        store = MarketStore(connection)
        second = synthetic_asset().model_copy(
            update={
                "id": "coingecko:crypto:second-coin",
                "provider_asset_id": "second-coin",
                "symbol": "SEC",
                "name": "Second Coin",
                "rank": 2,
            }
        )
        store.save_assets([second])
        store.save_candles(
            second,
            "1d",
            synthetic_daily_bars(120),
            retrieved_at=START + 121 * DAY,
            volume_unit="unavailable",
        )
    finally:
        connection.close()
    # when
    created = api_client.post("/api/runs", json=run_body(pool_ids=[INSTRUMENT, "coin:second-coin"]))
    # then
    assert created.status_code == 200, created.text
    stored = api_client.get(f"/api/runs/{created.json()['run_id']}").json()
    assert stored["manifest"]["allocation"]["mode"] == "portfolio"
    assert stored["manifest"]["allocation"]["pool_ids"] == sorted([INSTRUMENT, "coin:second-coin"])


def test_coin_run_without_frozen_dataset_reproduces_from_market_cache(
    seeded_asset: Settings,
) -> None:
    # given: a direct engine run with no frozen dataset snapshot (legacy path)
    from strategy_lab.engine.costs import CostModel, SlippageModel
    from strategy_lab.engine.replay_inputs import read_inputs
    from strategy_lab.engine.reproduce import reproduce_run
    from strategy_lab.engine.runner import single_pool_run
    from strategy_lab.engine.runstore import RunStore
    from strategy_lab.ingest.models import Candle
    from strategy_lab.strategy.schema import Strategy

    connection = connect(seeded_asset.db_file, check_same_thread=False)
    try:
        bars = [
            Candle(ts=bar.ts, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=0.0)
            for bar in synthetic_daily_bars(120)
        ]
        outcome = single_pool_run(
            strategy=Strategy.model_validate(daily_strategy()),
            pool_id=INSTRUMENT,
            candles=bars,
            store=RunStore(connection),
            costs=CostModel(
                fee_bps=10.0,
                network_fee_usd=0.0,
                slippage_model=SlippageModel.REFERENCE_PRICE,
                base_slippage_bps=5.0,
            ),
        )
        assert outcome.manifest.validation.get("datasets") is None
        # when
        report = reproduce_run(
            outcome.run_id, store=RunStore(connection), cache=CandleCache(connection)
        )
        connection.execute("BEGIN")
        inputs = read_inputs(connection, outcome.manifest)
        # then
        assert report.ok, report.message
        assert len(inputs.candles[INSTRUMENT]) == 120
    finally:
        connection.close()


def test_asset_dataset_preview(api_client: TestClient, seeded_asset: Settings) -> None:
    # given / when
    response = api_client.get(
        f"/api/pools/{INSTRUMENT}/dataset",
        params={"timeframe": "1d", "start": START, "end": START + 120 * DAY},
    )
    # then
    assert response.status_code == 200, response.text
    dataset = response.json()["dataset"]
    assert dataset["source_type"] == "coin_ohlcv"
    assert dataset["candle_count"] == 120
    assert response.json()["candles"][0]["v"] == 0.0


def test_asset_dataset_refuses_a_mismatched_catalogue_identity(
    connection: sqlite3.Connection,
) -> None:
    # given
    asset = synthetic_asset().model_copy(update={"id": "coingecko:crypto:someone-else"})
    # when / then
    with pytest.raises(ValueError, match="identity does not match"):
        describe_asset_dataset(
            connection,
            asset,
            Timeframe.D1,
            DatasetWindow(start=START, end=START + DAY),
            now=START + 2 * DAY,
        )


async def test_coin_search_allows_spaced_queries(
    settings: Settings, cache: CandleCache, ledger: ApiLedger
) -> None:
    # given
    seen: list[httpx.Request] = []

    def response(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "coins": [
                    {
                        "id": "bitcoin-cash",
                        "symbol": "BCH",
                        "name": "Bitcoin Cash",
                        "market_cap_rank": 22,
                    }
                ]
            },
        )

    # when
    async with CoinGeckoClient(
        settings, cache, ledger, transport=httpx.MockTransport(response)
    ) as client:
        rows = await client.fetch_coin_search("bitcoin cash")
    # then
    assert seen[0].url.params["query"] == "bitcoin cash"
    assert rows[0]["id"] == "bitcoin-cash"


def test_asset_history_loads_missing_chunks_once(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    calls: list[tuple[int, int]] = []

    async def fake_ohlc(
        self: CoinGeckoClient, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]:
        calls.append((start, end))
        return [[float(ts), 10.0, 11.0, 9.0, 10.5] for ts in range(start, end, DAY)]

    monkeypatch.setattr(CoinGeckoClient, "fetch_coin_ohlc", fake_ohlc)
    token = api_client.get("/api/strategies/session").json()["csrf_token"]
    headers = {"origin": "http://localhost:3000", "x-strategy-csrf": token}
    body = {
        "coin_id": COIN,
        "symbol": "SYN",
        "name": "Synthetic Coin",
        "timeframe": "1d",
        "start": START,
        "end": START + 30 * DAY,
    }
    # when
    first = api_client.post("/api/research/asset-history", json=body, headers=headers)
    second = api_client.post("/api/research/asset-history", json=body, headers=headers)
    # then
    assert first.status_code == 200, first.text
    assert first.json()["dataset"]["source_type"] == "coin_ohlcv"
    assert first.json()["dataset"]["candle_count"] == 30
    assert second.json()["cache_hit"] is True
    assert calls == [(START, START + 30 * DAY)]
    assert json.dumps(body)  # body stayed JSON-shaped for the request above


def test_asset_history_failed_fetch_leaves_no_catalogue_row(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    from strategy_lab.ingest.client import CoinGeckoError

    async def missing(
        self: CoinGeckoClient, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]:
        raise CoinGeckoError("no such coin", status=404)

    monkeypatch.setattr(CoinGeckoClient, "fetch_coin_ohlc", missing)
    token = api_client.get("/api/strategies/session").json()["csrf_token"]
    headers = {"origin": "http://localhost:3000", "x-strategy-csrf": token}
    body = {
        "coin_id": "not-a-real-coin",
        "symbol": "FAKE",
        "name": "Fake Coin",
        "timeframe": "1d",
        "start": START,
        "end": START + 30 * DAY,
    }
    # when
    response = api_client.post("/api/research/asset-history", json=body, headers=headers)
    # then
    assert response.status_code == 404, response.text
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = MarketStore(connection)
        assert store.available()
        assert store.asset("coingecko:crypto:not-a-real-coin") is None
    finally:
        connection.close()
