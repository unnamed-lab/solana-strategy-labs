"""The HTTP surface, driven the way the browser drives it.

Every test uses a temporary database seeded with synthetic bars, so the suite
never touches the network and never reads the developer's cache. The bars are
labelled synthetic because they are: an API test that needed real market data
would not run in CI.

The run routes are checked against the engine's own payload, not against a
hand-written expectation, because the point of the API is that it cannot produce
a run the CLI could not.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from helpers import simple_strategy, trending_bars
from strategy_lab.api.app import app
from strategy_lab.api.deps import connection_dep, settings_dep
from strategy_lab.config import Settings
from strategy_lab.engine.report import TRADE_COLUMNS
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universes import Universe, UniverseCriteria
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

POOL = "demo-pool-address"
UNIVERSE_ID = "universe-test"


@pytest.fixture
def seeded(settings: Settings) -> Settings:
    """One pool with synthetic 15m bars, its metadata and a frozen universe."""
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(
            PoolMeta(
                pool_id=POOL,
                network="solana",
                address=POOL,
                api_pool_id=f"solana_{POOL}",
                dex="raydium",
                base_token="synthetic-base",
                quote_token="synthetic-quote",
                created_at=1_700_000_000,
                name="Synthetic / USD",
                base_symbol="SYN",
                quote_symbol="USD",
                reserve_usd=120_000.0,
                volume_h24_usd=48_000.0,
            )
        )
        cache.upsert_candles(POOL, Timeframe.M15, trending_bars())
        cache.save_universe(
            Universe(
                id=UNIVERSE_ID,
                criteria=UniverseCriteria(),
                pool_ids=(POOL,),
                universe_hash="a" * 64,
                created_at=1_700_000_000,
            )
        )
    finally:
        connection.close()
    return settings


@pytest.fixture
def client(seeded: Settings) -> Iterator[TestClient]:
    """A client whose database is the temporary one, not the developer's.

    The connection dependency is replaced with the same one-per-request pattern
    the service uses, so the tests exercise the real threading behaviour.
    """

    def temp_connection() -> Iterator[sqlite3.Connection]:
        connection = connect(seeded.db_file, check_same_thread=False)
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[connection_dep] = temp_connection
    app.dependency_overrides[settings_dep] = lambda: seeded
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _body(*, direction: str = "long", leverage: float = 1.0, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "strategy": json.loads(simple_strategy().canonical()),
        "direction": direction,
        "leverage": leverage,
        "margin_mode": "cross",
        "pool_ids": [POOL],
    }
    payload.update(overrides)
    return payload


def _create(client: TestClient, **body: Any) -> str:
    response = client.post("/api/runs", json=_body(**body))
    assert response.status_code == 200, response.text
    run_id = response.json()["run_id"]
    assert isinstance(run_id, str)
    return run_id


# Health -------------------------------------------------------------------


def test_health_matches_the_contract_shape(client: TestClient) -> None:
    # given
    # when
    response = client.get("/api/health")

    # then
    assert response.status_code == 200
    assert set(response.json()) == {"status", "mode", "engine_version", "time"}
    assert response.json()["mode"] == "live"


def test_health_never_leaks_the_key_value(client: TestClient) -> None:
    # given
    # when
    response = client.get("/api/health")

    # then
    assert "placeholder-test-key" not in response.text
    assert "api_key" not in response.text.lower()


# Creating a run -----------------------------------------------------------


def test_create_run_stores_a_run_the_engine_wrote(client: TestClient) -> None:
    # given
    body = _body()

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    run_id = response.json()["run_id"]
    detail = client.get(f"/api/runs/{run_id}").json()
    assert set(detail) == {"run_id", "manifest", "result"}
    assert detail["manifest"]["strategy"] == simple_strategy().canonical()
    assert detail["result"]["result_hash"] == detail["manifest"]["result_hash"]


def test_create_run_records_the_derived_tables(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    result = client.get(f"/api/runs/{run_id}").json()["result"]

    # then
    assert len(result["splits"]["segments"]) == 3
    assert result["cost_sensitivity"]["multipliers"] == [1.0, 2.0]


def test_create_run_from_a_universe_links_the_summary_to_it(client: TestClient) -> None:
    # given
    body = _body()
    del body["pool_ids"]
    body["universe_id"] = UNIVERSE_ID

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 200
    summaries = client.get("/api/runs").json()["runs"]
    created = next(row for row in summaries if row["id"] == response.json()["run_id"])
    assert created["universe_id"] == UNIVERSE_ID


def test_create_run_accepts_the_api_pool_id_prefix(client: TestClient) -> None:
    # given
    body = _body(pool_ids=[f"solana_{POOL}"])

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 200
    manifest = client.get(f"/api/runs/{response.json()['run_id']}").json()["manifest"]
    assert manifest["allocation"]["pool_ids"] == [POOL]


def test_leverage_makes_the_run_a_margin_account(client: TestClient) -> None:
    # given
    body = _body(leverage=3.0)

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 200
    manifest = client.get(f"/api/runs/{response.json()['run_id']}").json()["manifest"]
    assert manifest["risk_config"]["market_mode"] == "margin"
    assert manifest["risk_config"]["max_leverage"] == 3.0


def test_one_times_long_is_a_spot_account(client: TestClient) -> None:
    # given
    run_id = _create(client, leverage=1.0)

    # when
    manifest = client.get(f"/api/runs/{run_id}").json()["manifest"]

    # then
    assert manifest["risk_config"]["market_mode"] == "spot"
    assert manifest["risk_config"]["allow_short"] is False


# Refusals -----------------------------------------------------------------


def test_unknown_run_is_a_404_in_the_error_envelope(client: TestClient) -> None:
    # given
    # when
    response = client.get("/api/runs/run_missing")

    # then
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["error"]["message"]


def test_short_direction_is_refused(client: TestClient) -> None:
    # given
    body = _body(direction="short")

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "not_implemented"
    assert error["field_errors"][0]["path"] == "direction"


def test_isolated_margin_is_refused(client: TestClient) -> None:
    # given
    body = _body(leverage=3.0, margin_mode="isolated")

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"][0]["path"] == "margin_mode"


def test_label_is_persisted_and_returned_in_summary(client: TestClient) -> None:
    # given
    body = _body(label="my first run")

    # when
    created = client.post("/api/runs", json=body)

    # then
    assert created.status_code == 200
    run_id = created.json()["run_id"]
    listed = client.get("/api/runs")
    assert listed.status_code == 200
    row = next(item for item in listed.json()["runs"] if item["id"] == run_id)
    assert row["label"] == "my first run"


def test_both_directions_need_a_short_entry_group(client: TestClient) -> None:
    # given
    body = _body(direction="both", leverage=2.0)

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"][0]["path"] == "strategy.shortEntry"


def test_pool_with_no_cached_bars_is_refused(client: TestClient) -> None:
    # given
    body = _body(pool_ids=["no-such-pool"])

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_data"


def test_unknown_risk_field_is_refused(client: TestClient) -> None:
    # given
    body = _body(risk={"max_leverage": 2.0, "max_levrage": 2.0})

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    paths = [field["path"] for field in response.json()["error"]["field_errors"]]
    assert "risk.max_levrage" in paths


def test_unknown_body_field_is_a_validation_error_with_a_path(client: TestClient) -> None:
    # given
    body = _body(surprise="value")

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["field_errors"][0]["path"] == "surprise"


def test_a_split_that_does_not_sum_to_one_is_refused(client: TestClient) -> None:
    # given
    body = _body(split={"train": 0.6, "validation": 0.2, "out_of_sample": 0.1})

    # when
    response = client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"][0]["path"] == "split"


# Reading a run ------------------------------------------------------------


def test_summary_reads_the_manifest_it_ran_under(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    summaries = client.get("/api/runs").json()["runs"]

    # then
    created = next(row for row in summaries if row["id"] == run_id)
    assert created["strategy_name"] == "reproduction test"
    assert created["direction"] == "long"
    assert created["status"] == "succeeded"
    assert created["anchored"] is False


def test_trades_page_reports_the_total_and_the_truncation(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    page = client.get(f"/api/runs/{run_id}/trades?limit=1").json()

    # then
    assert page["total"] >= 1
    assert len(page["trades"]) == 1
    assert page["truncated"] is (page["total"] > 1)


def test_equity_downsampling_keeps_the_last_bar(client: TestClient) -> None:
    # given
    run_id = _create(client)
    full = client.get(f"/api/runs/{run_id}/equity?max_points=20000").json()["points"]

    # when
    small = client.get(f"/api/runs/{run_id}/equity?max_points=10").json()

    # then
    assert small["downsampled"] is True
    assert small["points"][-1] == full[-1]


def test_risk_events_report_the_state_the_engine_ended_in(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    body = client.get(f"/api/runs/{run_id}/risk-events").json()

    # then
    assert body == {"run_id": run_id, "state": "ACTIVE", "events": []}


def test_a_halting_run_serves_its_risk_log(client: TestClient) -> None:
    # given
    body = _body(
        risk={
            "daily_loss_limit_pct": 50.0,
            "weekly_loss_limit_pct": 50.0,
            "max_drawdown_pct": 0.01,
        }
    )

    # when
    run_id = client.post("/api/runs", json=body).json()["run_id"]
    log = client.get(f"/api/runs/{run_id}/risk-events").json()

    # then
    assert log["state"] == "DRAWDOWN_HALTED"
    assert [event["rule"] for event in log["events"]][-1] == "drawdownHalt"
    assert all(event["run_id"] == run_id for event in log["events"])


def test_csv_export_carries_the_trade_columns(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    export = client.get(f"/api/runs/{run_id}/export?format=csv").json()

    # then
    header = export["body"].splitlines()[0]
    assert header == ",".join(TRADE_COLUMNS)
    assert export["content_type"] == "text/csv"


def test_json_export_is_the_envelope(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    export = client.get(f"/api/runs/{run_id}/export?format=json").json()

    # then
    assert json.loads(export["body"])["run_id"] == run_id


def test_reproduce_replays_the_stored_run(client: TestClient) -> None:
    # given
    run_id = _create(client)

    # when
    report = client.post(f"/api/runs/{run_id}/reproduce").json()

    # then
    assert report["match"] is True
    assert report["stored_hash"] == report["replayed_hash"]


def test_reproduce_reports_a_changed_candle_set(client: TestClient, settings: Settings) -> None:
    # given
    run_id = _create(client)
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        connection.execute("DELETE FROM candles WHERE pool_id = ? AND ts = ?", (POOL, 0))
    finally:
        connection.close()

    # when
    report = client.get(f"/api/runs/{run_id}/reproduce").json()

    # then
    assert report["match"] is False
    assert report["first_difference"] or report["message"]


# Reference reads ----------------------------------------------------------


def test_universe_document_states_activity_per_pool(client: TestClient) -> None:
    # given
    # when
    body = client.get(f"/api/universe?universe_id={UNIVERSE_ID}").json()

    # then
    assert body["id"] == UNIVERSE_ID
    row = body["pools"][0]
    assert row["pool_id"] == POOL
    assert row["status"] == "dead"
    assert row["last_bar_ts"] == 19 * 900


def test_unknown_universe_is_a_404(client: TestClient) -> None:
    # given
    # when
    response = client.get("/api/universe?universe_id=nope")

    # then
    assert response.status_code == 404


def test_pools_lists_the_cached_pool(client: TestClient) -> None:
    # given
    # when
    body = client.get("/api/pools").json()

    # then
    assert [row["pool_id"] for row in body["pools"]] == [POOL]


def test_candles_are_returned_oldest_first(client: TestClient) -> None:
    # given
    # when
    body = client.get(f"/api/pools/{POOL}/candles?timeframe=15m").json()

    # then
    stamps = [row["ts"] for row in body["candles"]]
    assert stamps == sorted(stamps)


def test_candles_for_an_unseeded_pool_are_a_404(client: TestClient) -> None:
    # given
    # when
    response = client.get("/api/pools/absent/candles?timeframe=15m")

    # then
    assert response.status_code == 404


def test_indicators_come_from_the_registry(client: TestClient) -> None:
    # given
    # when
    body = client.get("/api/indicators").json()

    # then
    names = [spec["name"] for spec in body["indicators"]]
    assert "ema" in names
    assert all("component_outputs" in spec for spec in body["indicators"])


def test_risk_presets_are_configs_the_engine_accepts() -> None:
    # given
    from strategy_lab.engine.manifest import risk_config_from_document

    # when
    presets = TestClient(app).get("/api/risk-presets").json()["presets"]

    # then
    assert len(presets) >= 2
    for preset in presets:
        assert risk_config_from_document(preset["config"]).profile == preset["id"]
