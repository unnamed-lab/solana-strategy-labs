from __future__ import annotations

from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.datasets import build_snapshot
from strategy_lab.modellab.store import (
    create_experiment,
    initialise,
    register_model,
    save_dataset,
)
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

NOW = 1_700_100_000


def _seed_model(settings: Settings, *, owner: str = "anonymous") -> str:
    start = NOW - NOW % 3600
    bars = [
        Candle(ts=start + index * 3600, o=100.0, h=102.0, l=99.0, c=101.0, v=0.0)
        for index in range(3)
    ]
    snapshot = build_snapshot(
        bars,
        instrument_id="coin:bitcoin",
        kind="asset",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=start,
        window_end=start + 3 * 3600,
        volume_unit="unavailable",
    )
    connection = connect(settings.db_file)
    try:
        initialise(connection)
        save_dataset(connection, snapshot, now=NOW)
        experiment_id = create_experiment(
            connection,
            owner=owner,
            dataset_hash=snapshot.dataset_hash,
            document={"family": "signal-quality"},
            nonce="api-exp-1",
            now=NOW,
        )
        return register_model(
            connection,
            owner=owner,
            experiment_id=experiment_id,
            family="signal-quality",
            artifact_hash="artifact-api-1",
            artifact_ref="models/artifact-api-1.pkl",
            evaluation={"holdoutReturn": 0.1},
            nonce="api-model-1",
            now=NOW,
        )
    finally:
        connection.close()


def test_overview_reports_an_empty_lab_honestly(api_client: TestClient) -> None:
    # given / when
    response = api_client.get("/api/modellab/overview")

    # then
    assert response.status_code == 200
    body = response.json()
    assert body["simulationOnly"] is True
    assert body["datasets"]["count"] == 0
    assert body["experiments"]["count"] == 0
    assert body["champions"] == []


def test_stopped_signal_quality_model_is_listed_but_not_promotable_through_the_api(
    api_client: TestClient, settings: Settings
) -> None:
    # given
    model_id = _seed_model(settings)

    # when
    listed = api_client.get("/api/modellab/models?family=signal-quality")
    promoted = api_client.post(
        f"/api/modellab/models/{model_id}/transition",
        json={"action": "promote", "reason": "holdout beats baseline"},
    )
    overview = api_client.get("/api/modellab/overview")

    # then
    assert listed.status_code == 200
    assert listed.json()["models"][0]["modelId"] == model_id
    assert listed.json()["champion"] is None
    assert promoted.status_code == 422
    assert promoted.json()["error"]["code"] == "model_transition_refused"
    assert "stopped" in promoted.json()["error"]["message"]
    assert "signal-quality" in promoted.json()["error"]["message"]
    assert overview.json()["champions"] == []


def test_a_transition_without_a_reason_is_refused(
    api_client: TestClient, settings: Settings
) -> None:
    # given
    model_id = _seed_model(settings)

    # when / then
    response = api_client.post(
        f"/api/modellab/models/{model_id}/transition", json={"action": "promote"}
    )
    assert response.status_code == 422


def test_an_unknown_model_transition_is_a_plain_refusal(api_client: TestClient) -> None:
    # given / when
    response = api_client.post(
        "/api/modellab/models/model_missing/transition",
        json={"action": "promote", "reason": "try it"},
    )

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "model_transition_refused"


def test_another_owners_experiment_is_not_visible(
    api_client: TestClient, settings: Settings
) -> None:
    # given
    _seed_model(settings, owner="someone-else")

    # when / then
    assert api_client.get("/api/modellab/experiments").json()["experiments"] == []
    assert api_client.get("/api/modellab/models").json()["models"] == []
