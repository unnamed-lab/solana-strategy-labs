from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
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


def _experiment(
    connection: sqlite3.Connection, nonce: str, *, family: str = "research-signal"
) -> str:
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
        document={"family": family, "nonce": nonce},
        nonce=nonce,
        now=NOW,
    )


def _register(
    connection: sqlite3.Connection,
    experiment_id: str,
    nonce: str,
    *,
    family: str = "research-signal",
    evaluation: dict[str, object] | None = None,
) -> str:
    return register_model(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        family=family,
        artifact_hash=f"artifact-{nonce}",
        artifact_ref=f".cache/models/{nonce}.joblib",
        evaluation=evaluation if evaluation is not None else {"holdoutReturn": 0.12},
        nonce=nonce,
        now=NOW,
    )


def _confirmed_evaluation(connection: sqlite3.Connection, nonce: str) -> dict[str, object]:
    # A completed, separately persisted forward experiment is the only source
    # from which an expectancy model can obtain its confirmation evidence.
    start = NOW + 3_600
    bars = [
        Candle(ts=start + index * 3_600, o=100.0, h=102.0, l=99.0, c=101.0, v=10.0)
        for index in range(3)
    ]
    snapshot = build_snapshot(
        bars,
        instrument_id="coin:bitcoin",
        kind="asset",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=start,
        window_end=start + 3 * 3_600,
        volume_unit="usd",
    )
    save_dataset(connection, snapshot, now=NOW + 4_000)
    experiment_id = create_experiment(
        connection,
        owner=OWNER,
        dataset_hash=snapshot.dataset_hash,
        document={"family": "expectancy-v1", "nonce": nonce},
        nonce=nonce,
        now=NOW + 4_000,
    )
    result_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    metrics = json.dumps({"resultHash": result_hash, "eventCount": 100})
    connection.execute(
        "UPDATE ml_experiments SET state='completed', metrics=?, updated_at=?"
        " WHERE experiment_id=?",
        (metrics, NOW + 3 * 86_400, experiment_id),
    )
    connection.commit()
    evidence: dict[str, object] = {
        "experimentId": experiment_id,
        "datasetHash": snapshot.dataset_hash,
        "resultHash": result_hash,
        "frozenAt": NOW,
        "windowStart": start,
        "windowEnd": start + 3 * 3_600,
        "observedAt": NOW + 3 * 86_400,
        "eventCount": 100,
    }
    evidence["evidenceHash"] = hashlib.sha256(
        json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {"verdict": "confirmed", "forwardEvidence": evidence}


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
    champion = current_champion(connection, OWNER, "research-signal")
    assert champion is not None and champion.model_id == second
    states = {
        model.model_id: model.state for model in list_models(connection, OWNER, "research-signal")
    }
    assert states[first] is ModelState.ARCHIVED
    assert [event["action"] for event in model_events(connection, OWNER, first)] == [
        "registered",
        "promote",
        "superseded",
    ]
    archived = next(
        model
        for model in list_models(connection, OWNER, "research-signal")
        if model.model_id == first
    )
    assert archived.evaluation == {"holdoutReturn": 0.12}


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
    champion = current_champion(connection, OWNER, "research-signal")
    assert champion is not None and champion.model_id == first
    assert model_events(connection, OWNER, first)[-1]["action"] == "rollback"


def test_archived_candidate_cannot_be_rolled_back_without_prior_approval(tmp_path: Path) -> None:
    # given a candidate archived without ever becoming a champion
    connection = _connect(tmp_path)
    candidate = _register(connection, _experiment(connection, "never-approved"), "m-archived")
    transition_model(
        connection,
        owner=OWNER,
        model_id=candidate,
        action="archive",
        reason="not approved",
        now=NOW + 1,
    )

    # when / then rollback is reserved for a previously approved model
    with pytest.raises(ModelLabStoreError, match="previously approved"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="rollback",
            reason="restore prior champion",
            now=NOW + 2,
        )


def test_concurrent_promotions_leave_exactly_one_champion(tmp_path: Path) -> None:
    # given two contenders and independent SQLite connections
    setup = _connect(tmp_path)
    first = _register(setup, _experiment(setup, "race-a"), "m-race-a")
    second = _register(setup, _experiment(setup, "race-b"), "m-race-b")
    setup.close()
    barrier = threading.Barrier(2)

    def promote(model_id: str) -> ModelState:
        connection = sqlite3.connect(tmp_path / "modellab.sqlite", timeout=5.0)
        try:
            barrier.wait()
            return transition_model(
                connection,
                owner=OWNER,
                model_id=model_id,
                action="promote",
                reason=f"race promotion {model_id}",
                now=NOW + 1,
            )
        finally:
            connection.close()

    # when
    with ThreadPoolExecutor(max_workers=2) as executor:
        states = list(executor.map(promote, (first, second)))

    # then both transitions serialize and exactly one model remains champion
    assert states == [ModelState.CHAMPION, ModelState.CHAMPION]
    check = sqlite3.connect(tmp_path / "modellab.sqlite")
    assert (
        check.execute(
            "SELECT COUNT(*) FROM ml_models WHERE owner=? AND family=? AND state=?",
            (OWNER, "research-signal", ModelState.CHAMPION.value),
        ).fetchone()[0]
        == 1
    )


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
    assert current_champion(connection, OWNER, "research-signal") is None


def test_expectancy_promotion_requires_confirmed_verdict(tmp_path: Path) -> None:
    # given an expectancy candidate with only a development verdict
    connection = _connect(tmp_path)
    candidate = _register(
        connection,
        _experiment(connection, "e1", family="expectancy-v1"),
        "m-candidate",
        family="expectancy-v1",
        evaluation={"verdict": "candidate"},
    )

    # when / then the candidate cannot become a champion before confirmation
    with pytest.raises(ModelLabStoreError, match="confirmed"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="promote",
            reason="development evidence only",
            now=NOW + 1,
        )
    stored_candidate = next(
        model
        for model in list_models(connection, OWNER, "expectancy-v1")
        if model.model_id == candidate
    )
    assert stored_candidate.state is ModelState.CANDIDATE
    assert stored_candidate.evaluation == {"verdict": "candidate"}
    assert [event["action"] for event in model_events(connection, OWNER, candidate)] == [
        "registered"
    ]

    confirmed_evaluation = _confirmed_evaluation(connection, "forward-confirmed")
    confirmed = _register(
        connection,
        _experiment(connection, "e2", family="expectancy-v1"),
        "m-confirmed",
        family="expectancy-v1",
        evaluation=confirmed_evaluation,
    )
    state = transition_model(
        connection,
        owner=OWNER,
        model_id=confirmed,
        action="promote",
        reason="two fresh windows passed",
        now=NOW + 4 * 86_400,
    )
    assert state is ModelState.CHAMPION


def test_expectancy_promotion_rejects_unlinked_forward_evidence(tmp_path: Path) -> None:
    # given a forged summary with a syntactically complete but unpersisted forward result
    connection = _connect(tmp_path)
    fake = {
        "experimentId": "exp-not-stored",
        "datasetHash": "a" * 64,
        "resultHash": "b" * 64,
        "frozenAt": NOW,
        "windowStart": NOW + 1,
        "windowEnd": NOW + 10,
        "observedAt": NOW + 10,
        "eventCount": 100,
    }
    fake["evidenceHash"] = hashlib.sha256(
        json.dumps(fake, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    candidate = _register(
        connection,
        _experiment(connection, "unlinked", family="expectancy-v1"),
        "m-unlinked",
        family="expectancy-v1",
        evaluation={"verdict": "confirmed", "forwardEvidence": fake},
    )

    # when / then persisted experiment, dataset and result lineage are required
    with pytest.raises(ModelLabStoreError, match="persisted forward experiment"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="promote",
            reason="forged evidence must not pass",
            now=NOW + 1_000,
        )


def test_expectancy_promotion_rejects_evidence_predating_persisted_forward_result(
    tmp_path: Path,
) -> None:
    # given valid lineage whose claimed observation predates the stored result
    connection = _connect(tmp_path)
    evidence = _confirmed_evaluation(connection, "forward-after-observed")
    forward = evidence["forwardEvidence"]
    assert isinstance(forward, dict)
    forward["observedAt"] = NOW + 20_000
    forward["evidenceHash"] = hashlib.sha256(
        json.dumps(
            {key: value for key, value in forward.items() if key != "evidenceHash"},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    candidate = _register(
        connection,
        _experiment(connection, "forward-after-observed-model", family="expectancy-v1"),
        "m-forward-after-observed",
        family="expectancy-v1",
        evaluation=evidence,
    )

    # when / then a valid hash cannot move the observed time before persistence
    with pytest.raises(ModelLabStoreError, match="predates its persisted completion"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="promote",
            reason="reject backdated forward evidence",
            now=NOW + 4 * 86_400,
        )


def test_expectancy_promotion_rejects_forward_dataset_predating_model_freeze(
    tmp_path: Path,
) -> None:
    # given a forward dataset whose claimed window is fresh but whose stored row predates freeze
    connection = _connect(tmp_path)
    evidence = _confirmed_evaluation(connection, "dataset-before-freeze")
    forward = evidence["forwardEvidence"]
    assert isinstance(forward, dict)
    connection.execute(
        "UPDATE ml_datasets SET created_at=? WHERE dataset_hash=?",
        (NOW - 1, forward["datasetHash"]),
    )
    connection.commit()
    candidate = _register(
        connection,
        _experiment(connection, "dataset-before-freeze-model", family="expectancy-v1"),
        "m-dataset-before-freeze",
        family="expectancy-v1",
        evaluation=evidence,
    )

    # when / then the stored dataset timestamp, not claimed window labels, decides chronology
    with pytest.raises(ModelLabStoreError, match="Forward dataset existed before the model freeze"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="promote",
            reason="reject a pre-freeze dataset",
            now=NOW + 4 * 86_400,
        )


def test_expectancy_confirmation_requires_persisted_forward_evidence(tmp_path: Path) -> None:
    # given a forged confirmed verdict without linked forward evidence
    connection = _connect(tmp_path)
    candidate = _register(
        connection,
        _experiment(connection, "forged-confirmed", family="expectancy-v1"),
        "m-forged-confirmed",
        family="expectancy-v1",
        evaluation={"verdict": "confirmed"},
    )

    # when / then summary text alone cannot promote the candidate
    with pytest.raises(ModelLabStoreError, match="forward evidence"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=candidate,
            action="promote",
            reason="claimed confirmation",
            now=NOW + 1,
        )


@pytest.mark.parametrize("action", ["promote", "rollback"])
@pytest.mark.parametrize("evaluation", [{}, {"verdict": "candidate"}, {"verdict": "confirmed"}])
def test_stopped_signal_quality_family_cannot_change_champion_state(
    tmp_path: Path, action: str, evaluation: dict[str, object]
) -> None:
    # given a candidate in the stopped hurdle-probability family
    connection = _connect(tmp_path)
    model_id = _register(
        connection,
        _experiment(connection, f"{action}-stopped", family="signal-quality"),
        f"m-{action}-stopped",
        family="signal-quality",
        evaluation=evaluation,
    )

    # when / then neither transition can put the stopped family back in play
    with pytest.raises(ModelLabStoreError, match="stopped"):
        transition_model(
            connection,
            owner=OWNER,
            model_id=model_id,
            action=action,
            reason="family remains stopped",
            now=NOW + 1,
        )
    stored = next(
        model
        for model in list_models(connection, OWNER, "signal-quality")
        if model.model_id == model_id
    )
    assert stored.state is ModelState.CANDIDATE
    assert stored.evaluation == evaluation
    assert [event["action"] for event in model_events(connection, OWNER, model_id)] == [
        "registered"
    ]


def test_an_unconfigured_family_keeps_the_manual_owner_transition(tmp_path: Path) -> None:
    # given a candidate with no verdict in a family without a special policy
    connection = _connect(tmp_path)
    model_id = _register(
        connection,
        _experiment(connection, "manual-family", family="unconfigured-research-v1"),
        "m-manual-family",
        family="unconfigured-research-v1",
        evaluation={},
    )

    # when / then the existing owner-reason transition remains available
    state = transition_model(
        connection,
        owner=OWNER,
        model_id=model_id,
        action="promote",
        reason="approved outside Model Lab",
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
