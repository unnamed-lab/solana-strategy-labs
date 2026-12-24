from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.datasets import DatasetSnapshot, build_snapshot
from strategy_lab.modellab.store import (
    ExperimentState,
    JobState,
    ModelLabStoreError,
    cancel_job,
    claim_next_job,
    complete_job,
    create_experiment,
    enqueue_job,
    fail_job,
    get_dataset,
    get_experiment,
    initialise,
    save_dataset,
)
from strategy_lab.timeframes import Timeframe

OWNER = "owner-a"
NOW = 1_700_100_000


def _connect(tmp_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(tmp_path / "modellab.sqlite")
    initialise(connection)
    return connection


def _snapshot() -> DatasetSnapshot:
    start = NOW - NOW % 3600
    bars = [
        Candle(ts=start + index * 3600, o=100.0, h=102.0, l=99.0, c=101.0, v=10.0)
        for index in range(3)
    ]
    return build_snapshot(
        bars,
        instrument_id="coin:bitcoin",
        kind="asset",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=start,
        window_end=start + 3 * 3600,
        volume_unit="usd",
    )


def _experiment(connection: sqlite3.Connection, nonce: str = "n1") -> str:
    snapshot = _snapshot()
    save_dataset(connection, snapshot, now=NOW)
    return create_experiment(
        connection,
        owner=OWNER,
        dataset_hash=snapshot.dataset_hash,
        document={"family": "signal-quality", "seed": 7},
        nonce=nonce,
        now=NOW,
    )


def test_initialise_is_idempotent_and_dataset_save_dedupes(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    initialise(connection)
    snapshot = _snapshot()

    # when / then
    assert save_dataset(connection, snapshot, now=NOW) is True
    assert save_dataset(connection, snapshot, now=NOW + 1) is False
    stored = get_dataset(connection, snapshot.dataset_hash)
    assert stored is not None
    assert stored["instrumentId"] == "coin:bitcoin"


def test_an_experiment_refuses_an_unknown_dataset(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)

    # when / then
    with pytest.raises(ModelLabStoreError, match="Unknown dataset_hash"):
        create_experiment(
            connection,
            owner=OWNER,
            dataset_hash="missing",
            document={"family": "signal-quality"},
            nonce="n1",
            now=NOW,
        )


def test_identical_job_submissions_dedupe_to_one_job(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)

    # when
    first = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "signal-quality"},
        nonce="j1",
        deadline=NOW + 600,
        now=NOW,
    )
    second = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "signal-quality"},
        nonce="j2",
        deadline=NOW + 600,
        now=NOW,
    )

    # then
    assert first == second


def test_the_worker_claims_one_job_at_a_time(tmp_path: Path) -> None:
    # given: two experiments queued for one owner
    connection = _connect(tmp_path)
    first_experiment = _experiment(connection, nonce="n1")
    second_experiment = _experiment(connection, nonce="n2")
    enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=first_experiment,
        work={"family": "a"},
        nonce="j1",
        deadline=NOW + 600,
        now=NOW,
    )
    enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=second_experiment,
        work={"family": "b"},
        nonce="j2",
        deadline=NOW + 600,
        now=NOW,
    )

    # when
    claimed = claim_next_job(connection, now=NOW)
    busy = claim_next_job(connection, now=NOW)

    # then
    assert claimed is not None
    assert claimed.state is JobState.RUNNING
    assert busy is None
    complete_job(connection, claimed.job_id, metrics={"holdout": 0.1}, now=NOW + 10)
    record = get_experiment(connection, OWNER, claimed.experiment_id)
    assert record is not None
    assert record.state is ExperimentState.COMPLETED
    assert record.metrics == {"holdout": 0.1}


def test_a_job_past_its_deadline_expires_and_frees_the_worker(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)
    job_id = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "a"},
        nonce="j1",
        deadline=NOW + 60,
        now=NOW,
    )
    claimed = claim_next_job(connection, now=NOW)
    assert claimed is not None and claimed.job_id == job_id

    # when: the worker returns after the deadline
    after = claim_next_job(connection, now=NOW + 120)

    # then
    assert after is None
    record = get_experiment(connection, OWNER, experiment_id)
    assert record is not None
    assert record.state is ExperimentState.FAILED
    assert record.failure_reason == "deadline exceeded"


def test_finished_jobs_refuse_a_second_finish_and_cancel(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)
    job_id = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "a"},
        nonce="j1",
        deadline=NOW + 600,
        now=NOW,
    )
    claimed = claim_next_job(connection, now=NOW)
    assert claimed is not None
    complete_job(connection, job_id, metrics={"ok": True}, now=NOW + 1)

    # when / then
    with pytest.raises(ModelLabStoreError, match="already ended"):
        complete_job(connection, job_id, metrics={"ok": True}, now=NOW + 2)
    with pytest.raises(ModelLabStoreError, match="already finished"):
        cancel_job(connection, job_id, now=NOW + 2)


def test_a_failed_experiment_can_be_requeued_as_a_safe_retry(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)
    job_id = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "a"},
        nonce="j1",
        deadline=NOW + 600,
        now=NOW,
    )
    claimed = claim_next_job(connection, now=NOW)
    assert claimed is not None
    fail_job(connection, job_id, reason="worker died", now=NOW + 5)

    # when
    retry_id = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "a"},
        nonce="j2",
        deadline=NOW + 900,
        now=NOW + 10,
    )
    reclaimed = claim_next_job(connection, now=NOW + 10)

    # then
    assert retry_id != job_id
    assert reclaimed is not None and reclaimed.job_id == retry_id


def test_another_owner_cannot_read_the_experiment(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)

    # when / then
    assert get_experiment(connection, "someone-else", experiment_id) is None
    assert get_experiment(connection, OWNER, experiment_id) is not None


def test_cancelling_a_queued_job_cancels_its_experiment(tmp_path: Path) -> None:
    # given
    connection = _connect(tmp_path)
    experiment_id = _experiment(connection)
    job_id = enqueue_job(
        connection,
        owner=OWNER,
        experiment_id=experiment_id,
        work={"family": "a"},
        nonce="j1",
        deadline=NOW + 600,
        now=NOW,
    )

    # when
    cancel_job(connection, job_id, now=NOW + 1)

    # then
    record = get_experiment(connection, OWNER, experiment_id)
    assert record is not None
    assert record.state is ExperimentState.CANCELLED
    assert claim_next_job(connection, now=NOW + 1) is None
