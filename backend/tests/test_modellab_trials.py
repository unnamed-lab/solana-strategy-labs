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
    TrialState,
    cancel_trial,
    complete_trial,
    create_experiment,
    expire_trials,
    fail_trial,
    get_trial,
    initialise,
    reserve_trial,
    save_dataset,
    start_trial,
)
from strategy_lab.timeframes import Timeframe

OWNER = "trial-owner"
NOW = 1_800_000_000
WINDOW_START = NOW + 10 * 86_400
WINDOW_END = WINDOW_START + 120 * 86_400


def _experiment(connection: sqlite3.Connection, nonce: str, *, owner: str = OWNER) -> str:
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
        owner=owner,
        dataset_hash=snapshot.dataset_hash,
        document={"nonce": nonce},
        nonce=nonce,
        now=NOW,
    )


def _reserve(
    connection: sqlite3.Connection,
    experiment_id: str,
    nonce: str,
    *,
    owner: str = OWNER,
    window_start: int = WINDOW_START,
    window_end: int = WINDOW_END,
) -> str:
    record = reserve_trial(
        connection,
        owner=owner,
        experiment_id=experiment_id,
        trial_key=f"primary-{nonce}",
        trial_document={"side": "long", "policy": "10bps", "nonce": nonce},
        window_start=window_start,
        window_end=window_end,
        embargo_seconds=25 * 3600,
        expires_at=NOW + 5 * 86_400,
        nonce=nonce,
        now=NOW,
    )
    return record.reservation_id


def _start(connection: sqlite3.Connection, reservation_id: str, *, now: int = NOW + 1) -> None:
    start_trial(
        connection,
        OWNER,
        reservation_id,
        lease_expires_at=WINDOW_END + 30 * 86_400,
        now=now,
    )


def _connection(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=5.0)
    initialise(connection)
    return connection


def test_trial_reservation_is_immutable_and_rejects_cross_experiment_overlap(
    tmp_path: Path,
) -> None:
    # given two experiments reserving overlapping holdout windows
    connection = _connection(tmp_path / "trials.sqlite")
    first_experiment = _experiment(connection, "first")
    second_experiment = _experiment(connection, "second")
    first = _reserve(connection, first_experiment, "first")

    # when / then a different experiment cannot reserve the same calendar evidence
    with pytest.raises(ModelLabStoreError, match="overlaps an existing trial"):
        _reserve(
            connection,
            second_experiment,
            "second",
            window_start=WINDOW_START + 3600,
            window_end=WINDOW_END + 3600,
        )
    stored = get_trial(connection, OWNER, first)
    assert stored is not None
    assert stored.state is TrialState.RESERVED
    assert stored.trial_document == {"side": "long", "policy": "10bps", "nonce": "first"}


def test_overlapping_trial_windows_are_reserved_globally_across_owners(
    tmp_path: Path,
) -> None:
    # given experiments owned by separate users competing for the same shared holdout
    connection = _connection(tmp_path / "global-window.sqlite")
    first_experiment = _experiment(connection, "owner-a")
    second_experiment = _experiment(connection, "owner-b", owner="trial-owner-b")
    _reserve(connection, first_experiment, "owner-a")

    # when / then only the first owner can reserve those shared calendar outcomes
    with pytest.raises(ModelLabStoreError, match="overlaps an existing trial"):
        _reserve(connection, second_experiment, "owner-b", owner="trial-owner-b")


def test_trial_reservation_rejects_past_or_pre_2027_windows_and_short_embargo(
    tmp_path: Path,
) -> None:
    # given a stored experiment and windows that violate fresh-period requirements
    connection = _connection(tmp_path / "freshness.sqlite")
    experiment_id = _experiment(connection, "freshness")
    before_2027 = 1_798_000_000
    before_2027 -= before_2027 % 3_600

    # when / then a stale or pre-registered historical interval cannot be reserved
    with pytest.raises(ModelLabStoreError, match="fresh and start after"):
        reserve_trial(
            connection,
            owner=OWNER,
            experiment_id=experiment_id,
            trial_key="old-window",
            trial_document={"side": "long"},
            window_start=before_2027 + 3600,
            window_end=before_2027 + 121 * 86_400,
            embargo_seconds=25 * 3600,
            expires_at=before_2027 + 86_400,
            nonce="old-window",
            now=before_2027,
        )
    with pytest.raises(ModelLabStoreError, match="fresh and start after"):
        reserve_trial(
            connection,
            owner=OWNER,
            experiment_id=experiment_id,
            trial_key="past-window",
            trial_document={"side": "long"},
            window_start=WINDOW_START,
            window_end=WINDOW_END,
            embargo_seconds=25 * 3600,
            expires_at=NOW + 86_400,
            nonce="past-window",
            now=WINDOW_START,
        )
    with pytest.raises(ModelLabStoreError, match="at least 25 hours"):
        reserve_trial(
            connection,
            owner=OWNER,
            experiment_id=experiment_id,
            trial_key="short-embargo",
            trial_document={"side": "long"},
            window_start=WINDOW_START,
            window_end=WINDOW_END,
            embargo_seconds=24 * 3600,
            expires_at=NOW + 86_400,
            nonce="short-embargo",
            now=NOW,
        )


def test_concurrent_trial_reservations_cannot_claim_the_same_window(tmp_path: Path) -> None:
    # given two workers and separate SQLite sessions racing for one interval
    setup = _connection(tmp_path / "race.sqlite")
    experiments = [_experiment(setup, "race-a"), _experiment(setup, "race-b")]
    setup.close()
    barrier = threading.Barrier(2)

    def reserve(index: int) -> str | None:
        connection = _connection(tmp_path / "race.sqlite")
        try:
            barrier.wait()
            try:
                return _reserve(connection, experiments[index], f"race-{index}")
            except ModelLabStoreError:
                return None
        finally:
            connection.close()

    # when
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(reserve, (0, 1)))

    # then exactly one reservation commits; the other is refused
    assert sum(isinstance(result, str) for result in results) == 1
    check = _connection(tmp_path / "race.sqlite")
    rows = check.execute("SELECT COUNT(*) FROM ml_trial_attempts").fetchone()
    assert rows[0] == 1


def test_cancelled_trial_cannot_publish_a_late_worker_result(tmp_path: Path) -> None:
    # given a running trial cancelled before its worker returns
    connection = _connection(tmp_path / "cancel.sqlite")
    experiment_id = _experiment(connection, "cancel")
    reservation_id = _reserve(connection, experiment_id, "cancel")
    _start(connection, reservation_id)

    # when / then cancellation is terminal and leaves no partial result
    cancel_trial(connection, OWNER, reservation_id, now=NOW + 2)
    with pytest.raises(ModelLabStoreError, match="not running"):
        complete_trial(
            connection,
            OWNER,
            reservation_id,
            result={"published": True},
            now=NOW + 3,
        )
    stored = get_trial(connection, OWNER, reservation_id)
    assert stored is not None
    assert stored.state is TrialState.CANCELLED
    assert stored.result is None
    assert stored.result_hash is None


def test_expired_or_crashed_worker_cannot_publish_and_attempt_is_retained(tmp_path: Path) -> None:
    # given a running worker whose lease expires while the process is unavailable
    connection = _connection(tmp_path / "expiry.sqlite")
    experiment_id = _experiment(connection, "expiry")
    reservation_id = _reserve(connection, experiment_id, "expiry")
    start_trial(
        connection,
        OWNER,
        reservation_id,
        lease_expires_at=NOW + 5 * 86_400,
        now=NOW + 1,
    )
    connection.close()

    # when
    reopened = _connection(tmp_path / "expiry.sqlite")
    expired = expire_trials(reopened, now=NOW + 6 * 86_400)

    # then the reservation remains chargeable but its result cannot be published
    assert expired == (reservation_id,)
    with pytest.raises(ModelLabStoreError, match="not running"):
        complete_trial(
            reopened,
            OWNER,
            reservation_id,
            result={"late": True},
            now=NOW + 6 * 86_400,
        )
    stored = get_trial(reopened, OWNER, reservation_id)
    assert stored is not None
    assert stored.state is TrialState.EXPIRED
    assert stored.result is None
    assert reopened.execute("SELECT COUNT(*) FROM ml_trial_attempts").fetchone()[0] == 1


def test_late_completion_marks_expired_without_a_sweeper(tmp_path: Path) -> None:
    # given a worker that returns after its lease but before the expiry sweep
    connection = _connection(tmp_path / "late.sqlite")
    experiment_id = _experiment(connection, "late")
    reservation_id = _reserve(connection, experiment_id, "late")
    start_trial(
        connection,
        OWNER,
        reservation_id,
        lease_expires_at=NOW + 100,
        now=NOW + 1,
    )

    # when / then the late worker cannot publish, and its expired state persists
    with pytest.raises(ModelLabStoreError, match="lease expired"):
        complete_trial(
            connection,
            OWNER,
            reservation_id,
            result={"tooLate": True},
            now=NOW + 101,
        )
    stored = get_trial(connection, OWNER, reservation_id)
    assert stored is not None
    assert stored.state is TrialState.EXPIRED
    assert stored.result is None
    assert stored.result_hash is None


def test_failed_look_is_retained_and_cannot_reuse_its_interval(tmp_path: Path) -> None:
    # given a trial that started and failed without a result
    connection = _connection(tmp_path / "failed.sqlite")
    experiment_id = _experiment(connection, "failure")
    reservation_id = _reserve(connection, experiment_id, "failure")
    _start(connection, reservation_id)

    # when / then failure is durable and its interval is not reusable
    fail_trial(connection, OWNER, reservation_id, reason="synthetic worker failure", now=NOW + 2)
    with pytest.raises(ModelLabStoreError, match="overlaps an existing trial"):
        _reserve(connection, experiment_id, "retry")
    stored = get_trial(connection, OWNER, reservation_id)
    assert stored is not None
    assert stored.state is TrialState.FAILED
    assert stored.failure_reason == "synthetic worker failure"
    assert stored.result is None


def test_success_publishes_result_and_hash_atomically_once(tmp_path: Path) -> None:
    # given one live reservation
    connection = _connection(tmp_path / "complete.sqlite")
    experiment_id = _experiment(connection, "complete")
    reservation_id = _reserve(connection, experiment_id, "complete")
    _start(connection, reservation_id)

    # when
    result = {"verdict": "inconclusive", "trials": 3}
    completed = complete_trial(
        connection,
        OWNER,
        reservation_id,
        result=result,
        now=NOW + 2,
    )

    # then publication is complete, content-bound and cannot be overwritten
    assert completed.state is TrialState.COMPLETED
    assert completed.result == result
    expected_document = json.dumps(
        result, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    assert completed.result_hash == hashlib.sha256(expected_document.encode("utf-8")).hexdigest()
    with pytest.raises(ModelLabStoreError, match="not running"):
        complete_trial(
            connection,
            OWNER,
            reservation_id,
            result={"verdict": "candidate"},
            now=NOW + 3,
        )
