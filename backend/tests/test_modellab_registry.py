from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.datasets import build_snapshot
from strategy_lab.modellab.store import (
    ModelLabStoreError,
    ModelState,
    create_experiment,
    current_champion,
    initialise,
    list_models,
    model_events,
    register_model,
    save_dataset,
    transition_model,
)
from strategy_lab.timeframes import Timeframe

OWNER = "owner-a"
NOW = 1_700_100_000


def _connect(tmp_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(tmp_path / "modellab.sqlite")
    initialise(connection)
    return connection


def _experiment(connection: sqlite3.Connection, nonce: str) -> str:
    start = NOW - NOW % 3600
    bars = [
        Candle(ts=start + index * 3600, o=100.0, h=102.0, l=99.0, c=101.0, v=10.0)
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
        volume_unit="usd",
    )
    save_dataset(connection, snapshot, now=NOW)
    return create_experiment(
        connection,
        owner=OWNER,
        dataset_hash=snapshot.dataset_hash,
        document={"family": "signal-quality", "nonce": nonce},
        nonce=nonce,
        now=NOW,
    )


def _register(connection: sqlite3.Connection, experiment_id: str, nonce: str) -> str:
    return register_model(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        family="signal-quality",
        artifact_hash=f"artifact-{nonce}",
        artifact_ref=f".cache/models/{nonce}.joblib",
        evaluation={"holdoutReturn": 0.12},
        nonce=nonce,
        now=NOW,
    )


def test_promotion_makes_one_champion_and_archives_the_incumbent(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    first = _register(connection, _experiment(connection, "e1"), "m1")
    second = _register(connection, _experiment(connection, "e2"), "m2")
    transition_model(
        connection, owner=OWNER, model_id=first, action="promote", reason="v1 wins", now=NOW + 1
    )

    # when
    transition_model(
        connection,
        owner=OWNER,
        model_id=second,
        action="promote",
        reason="v2 beats v1",
        now=NOW + 2,
    )

    # then
    champion = current_champion(connection, OWNER, "signal-quality")
    assert champion is not None and champion.model_id == second
    states = {
        model.model_id: model.state for model in list_models(connection, OWNER, "signal-quality")
    }
    assert states[first] is ModelState.ARCHIVED
    assert [event["action"] for event in model_events(connection, OWNER, first)] == [
        "registered",
        "promote",
        "superseded",
    ]


def test_rollback_restores_the_previous_champion_by_new_event(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    first = _register(connection, _experiment(connection, "e1"), "m1")
    second = _register(connection, _experiment(connection, "e2"), "m2")
    transition_model(
        connection, owner=OWNER, model_id=first, action="promote", reason="v1", now=NOW + 1
    )
    transition_model(
        connection, owner=OWNER, model_id=second, action="promote", reason="v2", now=NOW + 2
    )

    # when
    state = transition_model(
        connection,
        owner=OWNER,
        model_id=first,
        action="rollback",
        reason="v2 decayed live",
        now=NOW + 3,
    )

    # then
    assert state is ModelState.CHAMPION
    champion = current_champion(connection, OWNER, "signal-quality")
    assert champion is not None and champion.model_id == first
    assert model_events(connection, OWNER, first)[-1]["action"] == "rollback"


def test_rejected_models_are_terminal(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    model_id = _register(connection, _experiment(connection, "e1"), "m1")
    transition_model(
        connection,
        owner=OWNER,
        model_id=model_id,
        action="reject",
        reason="below baseline",
        now=NOW + 1,
    )

    # when / then
    with pytest.raises(ModelLabStoreError, match="Cannot promote"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=model_id,
            action="promote",
            reason="retry",
            now=NOW + 2,
        )


def test_transitions_need_a_reason_and_the_right_owner(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    model_id = _register(connection, _experiment(connection, "e1"), "m1")

    # when / then
    with pytest.raises(ModelLabStoreError, match="written reason"):
        transition_model(
            connection, owner=OWNER, model_id=model_id, action="promote", reason=" ", now=NOW + 1
        )
    with pytest.raises(ModelLabStoreError, match="different owner"):
        transition_model(
            connection,
            owner="other",
            model_id=model_id,
            action="promote",
            reason="mine now",
            now=NOW + 1,
        )
    assert current_champion(connection, OWNER, "signal-quality") is None


def test_a_recorded_inconclusive_verdict_blocks_promotion(tmp_path: Path) -> None:
    # given two candidates carrying recorded verdicts
    connection = _connect(tmp_path)
    blocked = register_model(
        connection,
        owner=OWNER,
        experiment_id=_experiment(connection, "e1"),
        family="signal-quality",
        artifact_hash="artifact-blocked",
        artifact_ref="models/blocked.json",
        evaluation={"verdict": "inconclusive"},
        nonce="m-blocked",
        now=NOW,
    )
    allowed = register_model(
        connection,
        owner=OWNER,
        experiment_id=_experiment(connection, "e2"),
        family="signal-quality",
        artifact_hash="artifact-allowed",
        artifact_ref="models/allowed.json",
        evaluation={"verdict": "candidate"},
        nonce="m-allowed",
        now=NOW,
    )

    # when / then the inconclusive verdict can never promote, the candidate can
    with pytest.raises(ModelLabStoreError, match="recorded verdict"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=blocked,
            action="promote",
            reason="try anyway",
            now=NOW + 1,
        )
    state = transition_model(
        connection,
        owner=OWNER,
        model_id=allowed,
        action="promote",
        reason="gates passed",
        now=NOW + 1,
    )
    assert state is ModelState.CHAMPION


def test_registration_requires_a_stored_experiment(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)

    # when / then
    with pytest.raises(ModelLabStoreError, match="Unknown experiment_id"):
        register_model(
            connection,
            owner=OWNER,
            experiment_id="missing",
            family="signal-quality",
            artifact_hash="a",
            artifact_ref="r",
            evaluation={},
            nonce="m1",
            now=NOW,
        )
