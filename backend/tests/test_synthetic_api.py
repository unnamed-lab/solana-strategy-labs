"""Stateless synthetic routes never write test candles into the real cache."""

from __future__ import annotations

from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.price_action.formations import detect_formations
from strategy_lab.store import connect
from strategy_lab.synthetic.generator import generate_dataset
from strategy_lab.synthetic.models import GenerationConfig


def test_experiment_returns_independent_artifacts(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post(
        "/api/synthetic/experiment",
        json={"config": {"mode": "focused"}, "detect": True, "audit": True},
    )
    body = response.json()
    # #then
    assert (
        response.status_code,
        body["schema"],
        len(body["candles"]),
        body["evaluation"]["true_positive"],
        body["audit"]["violations"],
    ) == (200, "synthetic-experiment/v1", 256, 1, 0)


def test_generation_does_not_imply_a_detector_was_run(api_client: TestClient) -> None:
    # #given / #when
    body = api_client.post("/api/synthetic/experiment", json={"config": {"mode": "focused"}}).json()
    # #then
    assert (
        body["predictions"],
        body["evaluation"],
        body["audit"],
        body["manifest"]["detector_version"],
    ) == (None, None, None, None)


def test_derived_candles_share_the_base_path_but_not_its_labels(api_client: TestClient) -> None:
    # #given
    base = generate_dataset(GenerationConfig(mode="focused"))
    # #when
    body = api_client.post(
        "/api/synthetic/experiment",
        json={"config": {"mode": "focused"}, "detect": True, "derived_timeframe": "1h"},
    ).json()
    # #then
    assert (
        len(body["candles"]),
        body["candles"][0]["h"],
        body["ground_truth"],
        body["evaluation"],
    ) == (64, max(bar.h for bar in base.candles[:4]), [], None)


def test_finer_derived_timeframe_is_refused(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post(
        "/api/synthetic/experiment",
        json={"config": {"mode": "focused", "timeframe": "1h"}, "derived_timeframe": "15m"},
    )
    # #then
    assert (response.status_code, response.json()["error"]["code"]) == (422, "synthetic_invalid")


def test_derived_manifest_cannot_be_mistaken_for_base_truth(api_client: TestClient) -> None:
    # #given / #when
    body = api_client.post(
        "/api/synthetic/experiment",
        json={
            "config": {"mode": "focused", "gaps": True},
            "detect": True,
            "audit": True,
            "derived_timeframe": "1h",
        },
    ).json()
    # #then
    assert (
        "cases" in body["manifest"],
        body["manifest"]["bars"] == len(body["candles"]),
        body["ground_truth"],
        body["audit"]["violations"],
        body["manifest"]["base_provenance"]["config"]["timeframe"],
    ) == (False, True, [], 0, "15m")


def test_coverage_read_returns_real_library_counts(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.get("/api/synthetic/coverage")
    # #then
    assert (response.status_code, response.json()["total"]) == (200, 154)


def test_excessive_history_is_refused_without_provider_fallback(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post("/api/synthetic/experiment", json={"config": {"timeframe": "1m"}})
    # #then
    assert (response.status_code, response.json()["error"]["code"]) == (422, "synthetic_invalid")


def test_unknown_fields_are_not_silently_ignored(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post(
        "/api/synthetic/experiment", json={"config": {"mode": "focused", "truth_override": True}}
    )
    # #then
    assert response.status_code == 422


def test_audit_cannot_claim_detection_that_was_not_run(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post(
        "/api/synthetic/experiment", json={"config": {"mode": "focused"}, "audit": True}
    )
    # #then
    assert response.status_code == 422


def test_experiment_never_populates_the_real_candle_cache(
    api_client: TestClient, settings: Settings
) -> None:
    # #given / #when
    api_client.post(
        "/api/synthetic/experiment", json={"config": {"mode": "focused"}, "detect": True}
    )
    connection = connect(settings.db_file)
    try:
        count = connection.execute("SELECT COUNT(*) FROM candles").fetchone()[0]
    finally:
        connection.close()
    # #then
    assert count == 0


def test_expensive_experiment_is_rate_limited(api_client: TestClient) -> None:
    # #given
    for _ in range(6):
        api_client.post("/api/synthetic/experiment", json={"config": {"mode": "focused"}})
    # #when
    response = api_client.post("/api/synthetic/experiment", json={"config": {"mode": "focused"}})
    # #then
    assert (response.status_code, int(response.headers["retry-after"]) > 0) == (429, True)


def test_generation_has_no_implicit_formation_detection(api_client: TestClient) -> None:
    # #given / #when
    body = api_client.post("/api/synthetic/experiment", json={"config": {"mode": "focused"}}).json()
    # #then
    assert body["formations"] is None


def test_formation_settings_cannot_change_resistance_benchmark(api_client: TestClient) -> None:
    # #given
    request = {"config": {"mode": "focused"}, "detect": True, "audit": True}
    original = api_client.post("/api/synthetic/experiment", json=request).json()
    # #when
    changed = api_client.post(
        "/api/synthetic/experiment",
        json={**request, "formation_config": {"confirmation_touches": 4}},
    ).json()
    # #then
    assert [(key, changed[key]) for key in ("predictions", "evaluation", "audit")] == [
        (key, original[key]) for key in ("predictions", "evaluation", "audit")
    ]


def test_formation_configuration_is_recorded(api_client: TestClient) -> None:
    # #given / #when
    body = api_client.post(
        "/api/synthetic/experiment",
        json={
            "config": {"mode": "focused"},
            "detect": True,
            "formation_config": {"confirmation_touches": 4},
        },
    ).json()
    # #then
    assert body["formations"]["config"] == body["manifest"]["formation_parameters"]


def test_formation_configuration_cannot_receive_truth(api_client: TestClient) -> None:
    # #given / #when
    response = api_client.post(
        "/api/synthetic/experiment",
        json={
            "config": {"mode": "focused"},
            "detect": True,
            "formation_config": {"ground_truth": []},
        },
    )
    # #then
    assert response.status_code == 422


def test_derived_formations_use_only_derived_candles(api_client: TestClient) -> None:
    from strategy_lab.ingest.models import Candle

    # #given / #when
    body = api_client.post(
        "/api/synthetic/experiment",
        json={"config": {"mode": "focused"}, "detect": True, "derived_timeframe": "1h"},
    ).json()
    candles = tuple(Candle(**bar) for bar in body["candles"])
    # #then
    assert body["formations"] == detect_formations(candles, 3600)


def test_chart_analysis_uses_the_same_walk_without_truth(api_client: TestClient) -> None:
    # given
    bars = generate_dataset(GenerationConfig(mode="focused")).candles
    candles: list[list[int | float]] = [[b.ts, b.o, b.h, b.l, b.c, b.v] for b in bars]
    data = {"seconds": 900, "candles": candles}
    # when
    url = "/api/research/structures"
    response = api_client.post(url, json=data)
    invalid = api_client.post(url, json={**data, "ground_truth": []})
    duplicate = api_client.post(url, json={**data, "candles": [candles[0]] * 2})
    # then
    assert (response.json(), invalid.status_code, duplicate.status_code) == (
        detect_formations(bars, 900),
        422,
        422,
    )


def test_empty_derived_buckets_are_refused(api_client: TestClient) -> None:
    # given / when
    result = api_client.post(
        "/api/synthetic/experiment",
        json={
            "config": {"mode": "focused", "timeframe": "1m"},
            "derived_timeframe": "1d",
        },
    )
    # then
    assert result.status_code == 422
