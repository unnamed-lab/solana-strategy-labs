"""Model Lab persistence for datasets, experiments, trials and model records.

Additive tables use the MarketStore rules: per-statement DDL for the
PostgreSQL session wrapper, BIGINT timestamps there, and no change to any
existing table. Training and trial execution stay outside the store. Trial
reservation fields are immutable; lifecycle transitions and result publication
are atomic and state-guarded.

Clocks are caller-supplied (`now` epoch seconds) so tests and the worker
stay deterministic about expiry.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from strategy_lab.modellab.datasets import DatasetSnapshot

__all__ = [
    "MODEL_ACTIONS",
    "ExperimentRecord",
    "ExperimentState",
    "JobState",
    "ModelLabStoreError",
    "ModelRecord",
    "ModelState",
    "TrainingJob",
    "TrialReservation",
    "TrialState",
    "cancel_trial",
    "claim_next_job",
    "complete_job",
    "complete_trial",
    "create_experiment",
    "current_champion",
    "enqueue_job",
    "expire_trials",
    "fail_job",
    "fail_trial",
    "get_dataset",
    "get_experiment",
    "get_trial",
    "initialise",
    "list_datasets",
    "list_experiments",
    "list_jobs",
    "list_models",
    "make_experiment_id",
    "model_events",
    "register_model",
    "reserve_trial",
    "save_dataset",
    "start_trial",
    "transition_model",
]


class ModelLabStoreError(ValueError):
    """A store refusal with a plain reason the caller can show as-is."""


class ExperimentState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TrialState(StrEnum):
    RESERVED = "reserved"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class ExperimentRecord:
    experiment_id: str
    owner: str
    dataset_hash: str
    state: ExperimentState
    document: dict[str, object]
    metrics: dict[str, object] | None
    failure_reason: str | None
    created_at: int
    updated_at: int


@dataclass(frozen=True, slots=True)
class TrainingJob:
    job_id: str
    owner: str
    experiment_id: str
    digest: str
    work: dict[str, object]
    state: JobState
    created_at: int
    deadline: int
    failure_reason: str | None


@dataclass(frozen=True, slots=True)
class TrialReservation:
    reservation_id: str
    owner: str
    experiment_id: str
    trial_key: str
    trial_document: dict[str, object]
    trial_hash: str
    dataset_hash: str
    window_start: int
    window_end: int
    embargo_seconds: int
    state: TrialState
    reserved_at: int
    reservation_expires_at: int
    lease_expires_at: int | None
    completed_at: int | None
    result_hash: str | None
    result: dict[str, object] | None
    failure_reason: str | None


def _schema_statements(*, postgres: bool) -> tuple[str, ...]:
    big = "BIGINT" if postgres else "INTEGER"
    return (
        f"""
CREATE TABLE IF NOT EXISTS ml_datasets (
    dataset_hash TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    provider TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    window_start {big} NOT NULL,
    window_end {big} NOT NULL,
    bar_count {big} NOT NULL,
    gap_count {big} NOT NULL,
    candle_hash TEXT NOT NULL,
    document TEXT NOT NULL,
    created_at {big} NOT NULL
)
""",
        f"""
CREATE TABLE IF NOT EXISTS ml_experiments (
    experiment_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    state TEXT NOT NULL,
    document TEXT NOT NULL,
    metrics TEXT,
    failure_reason TEXT,
    created_at {big} NOT NULL,
    updated_at {big} NOT NULL
)
""",
        "CREATE INDEX IF NOT EXISTS ml_experiments_owner_created "
        "ON ml_experiments(owner, created_at)",
        f"""
CREATE TABLE IF NOT EXISTS ml_jobs (
    job_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    experiment_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    work TEXT NOT NULL,
    state TEXT NOT NULL,
    failure_reason TEXT,
    created_at {big} NOT NULL,
    deadline {big} NOT NULL
)
""",
        "CREATE INDEX IF NOT EXISTS ml_jobs_state_created ON ml_jobs(state, created_at)",
        "CREATE INDEX IF NOT EXISTS ml_jobs_owner_digest ON ml_jobs(owner, digest)",
        f"""
CREATE TABLE IF NOT EXISTS ml_trial_attempts (
    reservation_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    experiment_id TEXT NOT NULL,
    trial_key TEXT NOT NULL,
    trial_document TEXT NOT NULL,
    trial_hash TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    window_start {big} NOT NULL,
    window_end {big} NOT NULL,
    embargo_seconds {big} NOT NULL,
    state TEXT NOT NULL,
    reserved_at {big} NOT NULL,
    reservation_expires_at {big} NOT NULL,
    lease_expires_at {big},
    completed_at {big},
    result_hash TEXT,
    result TEXT,
    failure_reason TEXT
)
""",
        "CREATE INDEX IF NOT EXISTS ml_trial_attempts_owner_window "
        "ON ml_trial_attempts(owner, window_start, window_end)",
        f"""
CREATE TABLE IF NOT EXISTS ml_models (
    model_id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    experiment_id TEXT NOT NULL,
    family TEXT NOT NULL,
    artifact_hash TEXT NOT NULL,
    artifact_ref TEXT NOT NULL,
    state TEXT NOT NULL,
    evaluation TEXT NOT NULL,
    created_at {big} NOT NULL,
    updated_at {big} NOT NULL
)
""",
        "CREATE INDEX IF NOT EXISTS ml_models_owner_family ON ml_models(owner, family, state)",
        f"""
CREATE TABLE IF NOT EXISTS ml_model_events (
    event_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    owner TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at {big} NOT NULL
)
""",
        "CREATE INDEX IF NOT EXISTS ml_model_events_model ON ml_model_events(model_id, created_at)",
    )


def initialise(connection: sqlite3.Connection) -> None:
    """Create Model Lab tables. Idempotent; safe on reopen."""
    for statement in _schema_statements(postgres=not hasattr(connection, "executescript")):
        connection.execute(statement)


@contextmanager
def _transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """Acquire the store's write lock before reading state for a transition."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise


def _canonical(document: dict[str, object]) -> str:
    return json.dumps(
        document, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True
    )


def _digest(payload: object) -> str:
    canonical = json.dumps(
        payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _document(text: str) -> dict[str, object]:
    parsed: object = json.loads(text)
    if not isinstance(parsed, dict):
        raise ModelLabStoreError("Stored Model Lab document is not a JSON object")
    return parsed


def save_dataset(connection: sqlite3.Connection, snapshot: DatasetSnapshot, *, now: int) -> bool:
    """Insert a snapshot once. Returns False when the hash already exists."""
    document = snapshot.document()
    with _transaction(connection):
        cursor = connection.execute(
            "INSERT INTO ml_datasets(dataset_hash, instrument_id, kind, provider, timeframe,"
            " window_start, window_end, bar_count, gap_count, candle_hash, document, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(dataset_hash) DO NOTHING",
            (
                snapshot.dataset_hash,
                snapshot.instrument_id,
                snapshot.kind,
                snapshot.provider,
                snapshot.timeframe.value,
                snapshot.window_start,
                snapshot.window_end,
                snapshot.bar_count,
                snapshot.gap_count,
                snapshot.candle_hash,
                _canonical(document),
                now,
            ),
        )
        return cursor.rowcount == 1


def get_dataset(connection: sqlite3.Connection, dataset_hash: str) -> dict[str, object] | None:
    row = connection.execute(
        "SELECT document FROM ml_datasets WHERE dataset_hash=?", (dataset_hash,)
    ).fetchone()
    if row is None:
        return None
    return _document(str(row[0]))


def make_experiment_id(document: dict[str, object], nonce: str) -> str:
    """Deterministic experiment id from content plus a caller nonce."""
    if not nonce:
        raise ModelLabStoreError("An experiment needs a nonce so ids stay unique per submission")
    return f"exp_{_digest([document, nonce])[:32]}"


def create_experiment(
    connection: sqlite3.Connection,
    *,
    owner: str,
    dataset_hash: str,
    document: dict[str, object],
    nonce: str,
    now: int,
) -> str:
    """Register a queued experiment against a stored dataset snapshot."""
    experiment_id = make_experiment_id(document, nonce)
    with _transaction(connection):
        known = connection.execute(
            "SELECT dataset_hash FROM ml_datasets WHERE dataset_hash=?", (dataset_hash,)
        ).fetchone()
        if known is None:
            raise ModelLabStoreError(
                "Unknown dataset_hash: store the snapshot before the experiment"
            )
        existing = connection.execute(
            "SELECT experiment_id FROM ml_experiments WHERE experiment_id=?", (experiment_id,)
        ).fetchone()
        if existing is not None:
            raise ModelLabStoreError("This experiment submission already exists (same nonce)")
        connection.execute(
            "INSERT INTO ml_experiments(experiment_id, owner, dataset_hash, state, document,"
            " metrics, failure_reason, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, NULL, NULL, ?, ?)",
            (
                experiment_id,
                owner,
                dataset_hash,
                ExperimentState.QUEUED.value,
                _canonical(document),
                now,
                now,
            ),
        )
    return experiment_id


def _expire_jobs(connection: sqlite3.Connection, *, now: int) -> None:
    """Fail running jobs past their deadline, with their experiments."""
    expired = connection.execute(
        "SELECT job_id, experiment_id FROM ml_jobs WHERE state=? AND deadline<=?",
        (JobState.RUNNING.value, now),
    ).fetchall()
    for job_id, experiment_id in expired:
        connection.execute(
            "UPDATE ml_jobs SET state=?, failure_reason=? WHERE job_id=? AND state=?",
            (JobState.FAILED.value, "deadline exceeded", job_id, JobState.RUNNING.value),
        )
        connection.execute(
            "UPDATE ml_experiments SET state=?, failure_reason=?, updated_at=?"
            " WHERE experiment_id=? AND state=?",
            (
                ExperimentState.FAILED.value,
                "deadline exceeded",
                now,
                experiment_id,
                ExperimentState.RUNNING.value,
            ),
        )


def enqueue_job(
    connection: sqlite3.Connection,
    *,
    owner: str,
    experiment_id: str,
    work: dict[str, object],
    nonce: str,
    deadline: int,
    now: int,
    max_pending: int = 2,
) -> str:
    """Queue bounded training work. Identical submissions dedupe to one job.

    `max_pending` bounds one owner's queued plus running jobs, so a queue
    cannot grow without bound behind a busy worker. Requeueing a failed
    experiment is the safe retry path: its failure reason clears and the
    earlier attempt stays visible in the job history.
    """
    if not nonce:
        raise ModelLabStoreError("A training job needs a nonce so ids stay unique per submission")
    if deadline <= now:
        raise ModelLabStoreError("Job deadline must be after now")
    if max_pending < 1:
        raise ModelLabStoreError("max_pending must be at least 1")
    digest = _digest([experiment_id, work])
    job_id = f"job_{_digest([digest, nonce])[:32]}"
    with _transaction(connection):
        _expire_jobs(connection, now=now)
        experiment = connection.execute(
            "SELECT owner, state FROM ml_experiments WHERE experiment_id=?", (experiment_id,)
        ).fetchone()
        if experiment is None:
            raise ModelLabStoreError("Unknown experiment_id: create the experiment first")
        if str(experiment[0]) != owner:
            raise ModelLabStoreError("Experiment belongs to a different owner")
        if str(experiment[1]) not in (ExperimentState.QUEUED.value, ExperimentState.FAILED.value):
            raise ModelLabStoreError("Only a queued experiment can be given training work")
        if str(experiment[1]) == ExperimentState.FAILED.value:
            connection.execute(
                "UPDATE ml_experiments SET state=?, failure_reason=NULL, updated_at=?"
                " WHERE experiment_id=?",
                (ExperimentState.QUEUED.value, now, experiment_id),
            )
        prior = connection.execute(
            "SELECT job_id, state FROM ml_jobs WHERE owner=? AND digest=?"
            " AND state IN (?, ?) ORDER BY created_at DESC LIMIT 1",
            (owner, digest, JobState.QUEUED.value, JobState.RUNNING.value),
        ).fetchone()
        if prior is not None:
            return str(prior[0])
        active = connection.execute(
            "SELECT COUNT(*) FROM ml_jobs WHERE owner=? AND state IN (?, ?)",
            (owner, JobState.QUEUED.value, JobState.RUNNING.value),
        ).fetchone()
        if active is not None and int(active[0]) >= max_pending:
            raise ModelLabStoreError(
                "Too many queued or running training jobs. Wait for the worker to catch up."
            )
        connection.execute(
            "INSERT INTO ml_jobs(job_id, owner, experiment_id, digest, work, state,"
            " failure_reason, created_at, deadline) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)",
            (
                job_id,
                owner,
                experiment_id,
                digest,
                _canonical(work),
                JobState.QUEUED.value,
                now,
                deadline,
            ),
        )
    return job_id


def _job_from_row(values: Sequence[object]) -> TrainingJob:
    return TrainingJob(
        job_id=str(values[0]),
        owner=str(values[1]),
        experiment_id=str(values[2]),
        digest=str(values[3]),
        work=_document(str(values[4])),
        state=JobState(str(values[5])),
        created_at=int(str(values[6])),
        deadline=int(str(values[7])),
        failure_reason=None if values[8] is None else str(values[8]),
    )


def claim_next_job(
    connection: sqlite3.Connection, *, now: int, max_concurrent: int = 1
) -> TrainingJob | None:
    """Claim the oldest queued job for the worker, honouring concurrency."""
    if max_concurrent < 1:
        raise ModelLabStoreError("max_concurrent must be at least 1")
    with _transaction(connection):
        _expire_jobs(connection, now=now)
        running = connection.execute(
            "SELECT COUNT(*) FROM ml_jobs WHERE state=?", (JobState.RUNNING.value,)
        ).fetchone()
        if running is not None and int(running[0]) >= max_concurrent:
            return None
        row = connection.execute(
            "SELECT job_id, owner, experiment_id, digest, work, state, created_at, deadline,"
            " failure_reason FROM ml_jobs WHERE state=? ORDER BY created_at, job_id LIMIT 1",
            (JobState.QUEUED.value,),
        ).fetchone()
        if row is None:
            return None
        job = _job_from_row(row)
        cursor = connection.execute(
            "UPDATE ml_jobs SET state=? WHERE job_id=? AND state=?",
            (JobState.RUNNING.value, job.job_id, JobState.QUEUED.value),
        )
        if cursor.rowcount != 1:
            raise ModelLabStoreError("Job was claimed by another worker first; retry")
        cursor = connection.execute(
            "UPDATE ml_experiments SET state=?, updated_at=? WHERE experiment_id=? AND state=?",
            (ExperimentState.RUNNING.value, now, job.experiment_id, ExperimentState.QUEUED.value),
        )
        if cursor.rowcount != 1:
            raise ModelLabStoreError("Experiment is no longer queued; refusing to run its job")
        return TrainingJob(
            job_id=job.job_id,
            owner=job.owner,
            experiment_id=job.experiment_id,
            digest=job.digest,
            work=job.work,
            state=JobState.RUNNING,
            created_at=job.created_at,
            deadline=job.deadline,
            failure_reason=None,
        )


def _finish_job(
    connection: sqlite3.Connection,
    job_id: str,
    *,
    job_state: JobState,
    experiment_state: ExperimentState,
    metrics: dict[str, object] | None,
    reason: str | None,
    now: int,
) -> None:
    with _transaction(connection):
        row = connection.execute(
            "SELECT experiment_id, state FROM ml_jobs WHERE job_id=?", (job_id,)
        ).fetchone()
        if row is None:
            raise ModelLabStoreError("Unknown training job")
        if str(row[1]) != JobState.RUNNING.value:
            raise ModelLabStoreError("Only a running job can finish; this job already ended")
        cursor = connection.execute(
            "UPDATE ml_jobs SET state=?, failure_reason=? WHERE job_id=? AND state=?",
            (job_state.value, reason, job_id, JobState.RUNNING.value),
        )
        if cursor.rowcount != 1:
            raise ModelLabStoreError("Job changed state concurrently; refusing to overwrite it")
        cursor = connection.execute(
            "UPDATE ml_experiments SET state=?, metrics=?, failure_reason=?, updated_at=?"
            " WHERE experiment_id=? AND state=?",
            (
                experiment_state.value,
                None if metrics is None else _canonical(metrics),
                reason,
                now,
                str(row[0]),
                ExperimentState.RUNNING.value,
            ),
        )
        if cursor.rowcount != 1:
            raise ModelLabStoreError("Experiment was not running; refusing to finish its job")


def complete_job(
    connection: sqlite3.Connection,
    job_id: str,
    *,
    metrics: dict[str, object],
    now: int,
) -> None:
    """Mark a running job and its experiment completed, storing metrics."""
    _finish_job(
        connection,
        job_id,
        job_state=JobState.COMPLETED,
        experiment_state=ExperimentState.COMPLETED,
        metrics=metrics,
        reason=None,
        now=now,
    )


def fail_job(connection: sqlite3.Connection, job_id: str, *, reason: str, now: int) -> None:
    """Fail a running job and its experiment with a plain reason."""
    _finish_job(
        connection,
        job_id,
        job_state=JobState.FAILED,
        experiment_state=ExperimentState.FAILED,
        metrics=None,
        reason=reason,
        now=now,
    )


def cancel_job(connection: sqlite3.Connection, job_id: str, *, now: int) -> None:
    """Cancel a queued or running job. Finished jobs refuse."""
    with _transaction(connection):
        row = connection.execute(
            "SELECT experiment_id, state FROM ml_jobs WHERE job_id=?", (job_id,)
        ).fetchone()
        if row is None:
            raise ModelLabStoreError("Unknown training job")
        if str(row[1]) not in (JobState.QUEUED.value, JobState.RUNNING.value):
            raise ModelLabStoreError("This job already finished and cannot be cancelled")
        connection.execute(
            "UPDATE ml_jobs SET state=?, failure_reason=? WHERE job_id=?",
            (JobState.CANCELLED.value, "cancelled by owner", job_id),
        )
        connection.execute(
            "UPDATE ml_experiments SET state=?, failure_reason=?, updated_at=?"
            " WHERE experiment_id=? AND state IN (?, ?)",
            (
                ExperimentState.CANCELLED.value,
                "cancelled by owner",
                now,
                str(row[0]),
                ExperimentState.QUEUED.value,
                ExperimentState.RUNNING.value,
            ),
        )


def _experiment_from_row(row: Sequence[object]) -> ExperimentRecord:
    return ExperimentRecord(
        experiment_id=str(row[0]),
        owner=str(row[1]),
        dataset_hash=str(row[2]),
        state=ExperimentState(str(row[3])),
        document=_document(str(row[4])),
        metrics=None if row[5] is None else _document(str(row[5])),
        failure_reason=None if row[6] is None else str(row[6]),
        created_at=int(str(row[7])),
        updated_at=int(str(row[8])),
    )


_EXPERIMENT_SELECT = (
    "SELECT experiment_id, owner, dataset_hash, state, document, metrics,"
    " failure_reason, created_at, updated_at FROM ml_experiments"
)


def get_experiment(
    connection: sqlite3.Connection, owner: str, experiment_id: str
) -> ExperimentRecord | None:
    """Read one experiment for its owner; other owners see nothing."""
    row = connection.execute(
        _EXPERIMENT_SELECT + " WHERE experiment_id=? AND owner=?",
        (experiment_id, owner),
    ).fetchone()
    return None if row is None else _experiment_from_row(row)


def list_experiments(
    connection: sqlite3.Connection, owner: str, *, limit: int = 50
) -> tuple[ExperimentRecord, ...]:
    """Recent experiments for one owner, newest first."""
    rows = connection.execute(
        _EXPERIMENT_SELECT + " WHERE owner=? ORDER BY created_at DESC, experiment_id DESC LIMIT ?",
        (owner, max(1, min(limit, 200))),
    ).fetchall()
    return tuple(_experiment_from_row(row) for row in rows)


def list_datasets(
    connection: sqlite3.Connection, *, limit: int = 50
) -> tuple[dict[str, object], ...]:
    """Recent dataset snapshot documents, newest first."""
    rows = connection.execute(
        "SELECT document FROM ml_datasets ORDER BY created_at DESC, dataset_hash DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    ).fetchall()
    return tuple(_document(str(row[0])) for row in rows)


def list_jobs(
    connection: sqlite3.Connection, owner: str, *, limit: int = 50
) -> tuple[TrainingJob, ...]:
    """Recent training jobs for one owner, newest first."""
    rows = connection.execute(
        "SELECT job_id, owner, experiment_id, digest, work, state, created_at, deadline,"
        " failure_reason FROM ml_jobs WHERE owner=? ORDER BY created_at DESC, job_id DESC"
        " LIMIT ?",
        (owner, max(1, min(limit, 200))),
    ).fetchall()
    return tuple(_job_from_row(row) for row in rows)


_TRIAL_SELECT = (
    "SELECT reservation_id, owner, experiment_id, trial_key, trial_document, trial_hash,"
    " dataset_hash, window_start, window_end, embargo_seconds, state, reserved_at,"
    " reservation_expires_at, lease_expires_at, completed_at, result_hash, result,"
    " failure_reason FROM ml_trial_attempts"
)
_FRESH_TRIAL_EPOCH = 1_798_761_600
_MIN_TRIAL_EMBARGO_SECONDS = 25 * 3_600


def _trial_from_row(row: Sequence[object]) -> TrialReservation:
    return TrialReservation(
        reservation_id=str(row[0]),
        owner=str(row[1]),
        experiment_id=str(row[2]),
        trial_key=str(row[3]),
        trial_document=_document(str(row[4])),
        trial_hash=str(row[5]),
        dataset_hash=str(row[6]),
        window_start=int(str(row[7])),
        window_end=int(str(row[8])),
        embargo_seconds=int(str(row[9])),
        state=TrialState(str(row[10])),
        reserved_at=int(str(row[11])),
        reservation_expires_at=int(str(row[12])),
        lease_expires_at=None if row[13] is None else int(str(row[13])),
        completed_at=None if row[14] is None else int(str(row[14])),
        result_hash=None if row[15] is None else str(row[15]),
        result=None if row[16] is None else _document(str(row[16])),
        failure_reason=None if row[17] is None else str(row[17]),
    )


def _trial_row(
    connection: sqlite3.Connection, owner: str, reservation_id: str
) -> Sequence[object] | None:
    row = connection.execute(
        _TRIAL_SELECT + " WHERE reservation_id=? AND owner=?",
        (reservation_id, owner),
    ).fetchone()
    return cast(Sequence[object] | None, row)


def reserve_trial(
    connection: sqlite3.Connection,
    *,
    owner: str,
    experiment_id: str,
    trial_key: str,
    trial_document: dict[str, object],
    window_start: int,
    window_end: int,
    embargo_seconds: int,
    expires_at: int,
    nonce: str,
    now: int,
) -> TrialReservation:
    """Append a chargeable reservation whose outcome window can never be reused."""
    if not owner or not trial_key.strip() or not nonce:
        raise ModelLabStoreError("A trial reservation needs an owner, key and nonce")
    if window_start >= window_end or window_start % 3600 or window_end % 3600:
        raise ModelLabStoreError("Trial windows must be non-empty whole UTC hours")
    if window_start < _FRESH_TRIAL_EPOCH or window_start <= now:
        raise ModelLabStoreError("Trial window must be fresh and start after the reservation")
    if embargo_seconds < _MIN_TRIAL_EMBARGO_SECONDS:
        raise ModelLabStoreError("Trial embargo must be at least 25 hours")
    if expires_at <= now:
        raise ModelLabStoreError("Trial reservation expiry must be in the future")
    try:
        trial_hash = _digest(trial_document)
    except (TypeError, ValueError) as exc:
        raise ModelLabStoreError("Trial document must be canonical JSON data") from exc
    reservation_id = f"trial_{_digest([owner, experiment_id, trial_key, trial_hash, nonce])[:32]}"
    with _transaction(connection):
        experiment = connection.execute(
            "SELECT owner, dataset_hash FROM ml_experiments WHERE experiment_id=?",
            (experiment_id,),
        ).fetchone()
        if experiment is None:
            raise ModelLabStoreError("Unknown experiment for trial reservation")
        if str(experiment[0]) != owner:
            raise ModelLabStoreError("Experiment belongs to a different owner")
        existing = connection.execute(
            "SELECT window_start, window_end, embargo_seconds FROM ml_trial_attempts"
        ).fetchall()
        for prior in existing:
            prior_start, prior_end, prior_embargo = (int(str(value)) for value in prior)
            separation = max(embargo_seconds, prior_embargo)
            if window_start < prior_end + separation and prior_start < window_end + separation:
                raise ModelLabStoreError("Trial window overlaps an existing trial reservation")
        if _trial_row(connection, owner, reservation_id) is not None:
            raise ModelLabStoreError("This trial attempt already exists; every look is chargeable")
        connection.execute(
            "INSERT INTO ml_trial_attempts(reservation_id, owner, experiment_id, trial_key,"
            " trial_document, trial_hash, dataset_hash, window_start, window_end, embargo_seconds,"
            " state, reserved_at, reservation_expires_at, lease_expires_at, completed_at,"
            " result_hash, result, failure_reason)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, NULL, NULL)",
            (
                reservation_id,
                owner,
                experiment_id,
                trial_key,
                _canonical(trial_document),
                trial_hash,
                str(experiment[1]),
                window_start,
                window_end,
                embargo_seconds,
                TrialState.RESERVED.value,
                now,
                expires_at,
            ),
        )
        row = _trial_row(connection, owner, reservation_id)
        assert row is not None
        return _trial_from_row(row)


def get_trial(
    connection: sqlite3.Connection, owner: str, reservation_id: str
) -> TrialReservation | None:
    """Read one trial attempt for its owner; other owners see nothing."""
    row = _trial_row(connection, owner, reservation_id)
    return None if row is None else _trial_from_row(row)


def start_trial(
    connection: sqlite3.Connection,
    owner: str,
    reservation_id: str,
    *,
    lease_expires_at: int,
    now: int,
) -> TrialReservation:
    if lease_expires_at <= now:
        raise ModelLabStoreError("Trial worker lease expiry must be in the future")
    expired = False
    with _transaction(connection):
        row = _trial_row(connection, owner, reservation_id)
        if row is None:
            raise ModelLabStoreError("Unknown trial reservation")
        trial = _trial_from_row(row)
        if trial.state is not TrialState.RESERVED:
            raise ModelLabStoreError("Trial reservation is not reserved")
        if trial.reservation_expires_at <= now:
            connection.execute(
                "UPDATE ml_trial_attempts SET state=?, completed_at=? WHERE reservation_id=?",
                (TrialState.EXPIRED.value, now, reservation_id),
            )
            expired = True
        else:
            connection.execute(
                "UPDATE ml_trial_attempts SET state=?, lease_expires_at=?"
                " WHERE reservation_id=? AND owner=? AND state=?",
                (
                    TrialState.RUNNING.value,
                    lease_expires_at,
                    reservation_id,
                    owner,
                    TrialState.RESERVED.value,
                ),
            )
    if expired:
        raise ModelLabStoreError("Trial reservation expired before it started")
    stored = get_trial(connection, owner, reservation_id)
    assert stored is not None
    return stored


def _terminate_trial(
    connection: sqlite3.Connection,
    owner: str,
    reservation_id: str,
    *,
    state: TrialState,
    now: int,
    reason: str | None = None,
) -> TrialReservation:
    if reason is not None and not reason.strip():
        raise ModelLabStoreError("A failed trial needs a written reason")
    with _transaction(connection):
        row = _trial_row(connection, owner, reservation_id)
        if row is None:
            raise ModelLabStoreError("Unknown trial reservation")
        trial = _trial_from_row(row)
        if trial.state not in (TrialState.RESERVED, TrialState.RUNNING):
            raise ModelLabStoreError("Trial reservation is already terminal")
        connection.execute(
            "UPDATE ml_trial_attempts SET state=?, completed_at=?, failure_reason=?"
            " WHERE reservation_id=? AND owner=? AND state=?",
            (state.value, now, reason, reservation_id, owner, trial.state.value),
        )
    stored = get_trial(connection, owner, reservation_id)
    assert stored is not None
    return stored


def cancel_trial(
    connection: sqlite3.Connection, owner: str, reservation_id: str, *, now: int
) -> TrialReservation:
    return _terminate_trial(connection, owner, reservation_id, state=TrialState.CANCELLED, now=now)


def fail_trial(
    connection: sqlite3.Connection,
    owner: str,
    reservation_id: str,
    *,
    reason: str,
    now: int,
) -> TrialReservation:
    return _terminate_trial(
        connection,
        owner,
        reservation_id,
        state=TrialState.FAILED,
        now=now,
        reason=reason,
    )


def complete_trial(
    connection: sqlite3.Connection,
    owner: str,
    reservation_id: str,
    *,
    result: dict[str, object],
    now: int,
) -> TrialReservation:
    try:
        result_document = _canonical(result)
    except (TypeError, ValueError) as exc:
        raise ModelLabStoreError("Trial result must be canonical JSON data") from exc
    result_hash = hashlib.sha256(result_document.encode("utf-8")).hexdigest()
    expired = False
    with _transaction(connection):
        row = _trial_row(connection, owner, reservation_id)
        if row is None:
            raise ModelLabStoreError("Unknown trial reservation")
        trial = _trial_from_row(row)
        if trial.state is not TrialState.RUNNING:
            raise ModelLabStoreError("Trial reservation is not running")
        if trial.lease_expires_at is None or trial.lease_expires_at <= now:
            connection.execute(
                "UPDATE ml_trial_attempts SET state=?, completed_at=?"
                " WHERE reservation_id=? AND owner=? AND state=?",
                (
                    TrialState.EXPIRED.value,
                    now,
                    reservation_id,
                    owner,
                    TrialState.RUNNING.value,
                ),
            )
            expired = True
        else:
            connection.execute(
                "UPDATE ml_trial_attempts SET state=?, completed_at=?, result_hash=?, result=?"
                " WHERE reservation_id=? AND owner=? AND state=?",
                (
                    TrialState.COMPLETED.value,
                    now,
                    result_hash,
                    result_document,
                    reservation_id,
                    owner,
                    TrialState.RUNNING.value,
                ),
            )
    if expired:
        raise ModelLabStoreError("Trial worker lease expired before publication")
    stored = get_trial(connection, owner, reservation_id)
    assert stored is not None
    return stored


def expire_trials(connection: sqlite3.Connection, *, now: int) -> tuple[str, ...]:
    """Expire stale reservations and worker leases without publishing results."""
    with _transaction(connection):
        rows = connection.execute(
            "SELECT reservation_id, state FROM ml_trial_attempts WHERE"
            " (state=? AND reservation_expires_at<=?) OR"
            " (state=? AND lease_expires_at<=?)",
            (TrialState.RESERVED.value, now, TrialState.RUNNING.value, now),
        ).fetchall()
        identifiers = tuple(str(row[0]) for row in rows)
        for reservation_id, state in rows:
            connection.execute(
                "UPDATE ml_trial_attempts SET state=?, completed_at=?"
                " WHERE reservation_id=? AND state=?",
                (TrialState.EXPIRED.value, now, str(reservation_id), str(state)),
            )
    return identifiers


# --- Model registry (ML-05) -------------------------------------------------
#
# Promotion is an appended event, never an edit to history. At most one
# champion exists per (owner, family); promoting a challenger archives the
# incumbent with its own superseded event, and rollback is a fresh
# promotion of an archived model recorded as such. Running sessions keep
# the snapshot they froze at start, so a promotion here cannot mutate them.


class ModelState(StrEnum):
    CANDIDATE = "candidate"
    CHAMPION = "champion"
    REJECTED = "rejected"
    ARCHIVED = "archived"
    DEPRECATED = "deprecated"


MODEL_ACTIONS = ("promote", "rollback", "reject", "archive", "deprecate")
_STOPPED_PROMOTION_FAMILIES = frozenset({"signal-quality"})
_CONFIRMED_VERDICT_FAMILIES = frozenset({"expectancy-v1"})

_TRANSITIONS: dict[str, tuple[ModelState, ...]] = {
    "promote": (ModelState.CANDIDATE, ModelState.ARCHIVED, ModelState.DEPRECATED),
    "rollback": (ModelState.ARCHIVED, ModelState.DEPRECATED),
    "reject": (ModelState.CANDIDATE,),
    "archive": (ModelState.CANDIDATE, ModelState.CHAMPION, ModelState.DEPRECATED),
    "deprecate": (ModelState.CANDIDATE, ModelState.CHAMPION, ModelState.ARCHIVED),
}

_TARGET_STATE: dict[str, ModelState] = {
    "promote": ModelState.CHAMPION,
    "rollback": ModelState.CHAMPION,
    "reject": ModelState.REJECTED,
    "archive": ModelState.ARCHIVED,
    "deprecate": ModelState.DEPRECATED,
}


@dataclass(frozen=True, slots=True)
class ModelRecord:
    model_id: str
    owner: str
    experiment_id: str
    family: str
    artifact_hash: str
    artifact_ref: str
    state: ModelState
    evaluation: dict[str, object]
    created_at: int
    updated_at: int


def register_model(
    connection: sqlite3.Connection,
    *,
    owner: str,
    experiment_id: str,
    family: str,
    artifact_hash: str,
    artifact_ref: str,
    evaluation: dict[str, object],
    nonce: str,
    now: int,
) -> str:
    """Register a trained artifact as a candidate model with its evaluation."""
    if not nonce:
        raise ModelLabStoreError("A model registration needs a nonce")
    if not family or not artifact_hash:
        raise ModelLabStoreError("A model needs a family and an artifact hash")
    model_id = f"model_{_digest([experiment_id, artifact_hash, nonce])[:32]}"
    with _transaction(connection):
        experiment = connection.execute(
            "SELECT owner FROM ml_experiments WHERE experiment_id=?", (experiment_id,)
        ).fetchone()
        if experiment is None:
            raise ModelLabStoreError(
                "Unknown experiment_id: register models from stored experiments"
            )
        if str(experiment[0]) != owner:
            raise ModelLabStoreError("Experiment belongs to a different owner")
        existing = connection.execute(
            "SELECT model_id FROM ml_models WHERE model_id=?", (model_id,)
        ).fetchone()
        if existing is not None:
            raise ModelLabStoreError("This model registration already exists (same nonce)")
        connection.execute(
            "INSERT INTO ml_models(model_id, owner, experiment_id, family, artifact_hash,"
            " artifact_ref, state, evaluation, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                model_id,
                owner,
                experiment_id,
                family,
                artifact_hash,
                artifact_ref,
                ModelState.CANDIDATE.value,
                _canonical(evaluation),
                now,
                now,
            ),
        )
        _append_event(
            connection,
            model_id=model_id,
            owner=owner,
            action="registered",
            reason="candidate registered from experiment evaluation",
            now=now,
        )
    return model_id


def _append_event(
    connection: sqlite3.Connection,
    *,
    model_id: str,
    owner: str,
    action: str,
    reason: str,
    now: int,
) -> None:
    event_id = f"evt_{_digest([model_id, action, reason, now])[:32]}"
    existing = connection.execute(
        "SELECT event_id FROM ml_model_events WHERE event_id=?", (event_id,)
    ).fetchone()
    if existing is not None:  # same second, same words: keep ids unique per append
        event_id = f"{event_id}_{model_id[:6]}"
    connection.execute(
        "INSERT INTO ml_model_events(event_id, model_id, owner, action, reason, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (event_id, model_id, owner, action, reason, now),
    )


def _validate_forward_evidence(
    connection: sqlite3.Connection,
    evidence: object,
    *,
    owner: str,
    frozen_at: int,
    now: int,
) -> None:
    if not isinstance(evidence, dict):
        raise ModelLabStoreError("Cannot promote an expectancy model without forward evidence")
    required = {
        "experimentId",
        "datasetHash",
        "resultHash",
        "frozenAt",
        "windowStart",
        "windowEnd",
        "observedAt",
        "eventCount",
        "evidenceHash",
    }
    if set(evidence) != required:
        raise ModelLabStoreError("Forward evidence fields are incomplete or unexpected")
    experiment_id = evidence["experimentId"]
    dataset_hash = evidence["datasetHash"]
    result_hash = evidence["resultHash"]
    frozen = evidence["frozenAt"]
    window_start = evidence["windowStart"]
    window_end = evidence["windowEnd"]
    observed_at = evidence["observedAt"]
    event_count = evidence["eventCount"]
    evidence_hash = evidence["evidenceHash"]
    if not isinstance(experiment_id, str) or not experiment_id:
        raise ModelLabStoreError("Forward evidence needs a persisted forward experiment")
    for value in (frozen, window_start, window_end, observed_at, event_count):
        if not isinstance(value, int) or isinstance(value, bool):
            raise ModelLabStoreError("Forward evidence timestamps and event count must be integers")
    if (
        not isinstance(dataset_hash, str)
        or len(dataset_hash) != 64
        or any(char not in "0123456789abcdef" for char in dataset_hash)
        or not isinstance(result_hash, str)
        or len(result_hash) != 64
        or any(char not in "0123456789abcdef" for char in result_hash)
    ):
        raise ModelLabStoreError("Forward evidence needs valid dataset and result hashes")
    if not isinstance(evidence_hash, str):
        raise ModelLabStoreError("Forward evidence needs a content hash")
    payload = {key: value for key, value in evidence.items() if key != "evidenceHash"}
    if _digest(payload) != evidence_hash:
        raise ModelLabStoreError("Forward evidence content hash does not match")
    if frozen != frozen_at or window_start <= frozen or window_end <= window_start:
        raise ModelLabStoreError("Forward evidence window is not after the model freeze")
    if observed_at < window_end or observed_at > now or event_count < 30:
        raise ModelLabStoreError(
            "Forward evidence is incomplete, premature or below its event floor"
        )

    forward = connection.execute(
        "SELECT dataset_hash, state, metrics, owner, created_at, updated_at"
        " FROM ml_experiments WHERE experiment_id=?",
        (experiment_id,),
    ).fetchone()
    if forward is None or str(forward[3]) != owner:
        raise ModelLabStoreError("Forward evidence must link to a persisted forward experiment")
    if str(forward[0]) != dataset_hash or str(forward[1]) != ExperimentState.COMPLETED.value:
        raise ModelLabStoreError("Persisted forward experiment does not match its evidence")
    if forward[2] is None:
        raise ModelLabStoreError("Persisted forward experiment has no completed metrics")
    forward_created_at = int(str(forward[4]))
    forward_completed_at = int(str(forward[5]))
    if forward_created_at < frozen or forward_completed_at > observed_at:
        raise ModelLabStoreError(
            "Forward evidence predates its persisted completion or freeze chronology"
        )
    metrics = _document(str(forward[2]))
    if metrics.get("resultHash") != result_hash or metrics.get("eventCount") != event_count:
        raise ModelLabStoreError("Persisted forward experiment result does not match its evidence")
    dataset = connection.execute(
        "SELECT window_start, window_end, created_at FROM ml_datasets WHERE dataset_hash=?",
        (dataset_hash,),
    ).fetchone()
    if (
        dataset is None
        or int(str(dataset[0])) != window_start
        or int(str(dataset[1])) != window_end
    ):
        raise ModelLabStoreError("Persisted forward dataset window does not match its evidence")
    if int(str(dataset[2])) < frozen:
        raise ModelLabStoreError("Forward dataset existed before the model freeze")


def transition_model(
    connection: sqlite3.Connection,
    *,
    owner: str,
    model_id: str,
    action: str,
    reason: str,
    now: int,
) -> ModelState:
    """Apply one registry transition and append its event. Returns new state."""
    if action not in MODEL_ACTIONS:
        raise ModelLabStoreError(f"Unsupported model action {action!r}")
    if not reason.strip():
        raise ModelLabStoreError("A registry transition needs a written reason")
    with _transaction(connection):
        row = connection.execute(
            "SELECT owner, family, state, evaluation, created_at FROM ml_models WHERE model_id=?",
            (model_id,),
        ).fetchone()
        if row is None:
            raise ModelLabStoreError("Unknown model")
        if str(row[0]) != owner:
            raise ModelLabStoreError("Model belongs to a different owner")
        family = str(row[1])
        if action in ("promote", "rollback"):
            evaluation = _document(str(row[3]))
            recorded = evaluation.get("verdict")
            if family in _STOPPED_PROMOTION_FAMILIES:
                raise ModelLabStoreError(
                    f"Cannot {action} a model from the stopped {family!r} family"
                )
            if family in _CONFIRMED_VERDICT_FAMILIES and recorded != "confirmed":
                raise ModelLabStoreError(
                    f"Cannot {action} a {family!r} model without a confirmed verdict"
                )
            if family in _CONFIRMED_VERDICT_FAMILIES:
                _validate_forward_evidence(
                    connection,
                    evaluation.get("forwardEvidence"),
                    owner=owner,
                    frozen_at=int(str(row[4])),
                    now=now,
                )
            if action == "rollback":
                approved = connection.execute(
                    "SELECT 1 FROM ml_model_events WHERE model_id=? AND owner=?"
                    " AND action IN ('promote', 'rollback') LIMIT 1",
                    (model_id, owner),
                ).fetchone()
                if approved is None:
                    raise ModelLabStoreError(
                        "Cannot rollback a model that was not previously approved"
                    )
            if recorded is not None and recorded not in ("candidate", "confirmed"):
                raise ModelLabStoreError(
                    f"Cannot {action} a model whose recorded verdict is {recorded!r}"
                )
        current = ModelState(str(row[2]))
        if current not in _TRANSITIONS[action]:
            raise ModelLabStoreError(
                f"Cannot {action} a model in state {current.value}; "
                f"allowed from: {', '.join(s.value for s in _TRANSITIONS[action])}"
            )
        if action in ("promote", "rollback"):
            incumbent = connection.execute(
                "SELECT model_id FROM ml_models WHERE owner=? AND family=? AND state=?"
                " AND model_id<>?",
                (owner, family, ModelState.CHAMPION.value, model_id),
            ).fetchone()
            if incumbent is not None:
                old_id = str(incumbent[0])
                connection.execute(
                    "UPDATE ml_models SET state=?, updated_at=? WHERE model_id=?",
                    (ModelState.ARCHIVED.value, now, old_id),
                )
                _append_event(
                    connection,
                    model_id=old_id,
                    owner=owner,
                    action="superseded",
                    reason=f"superseded by {model_id}",
                    now=now,
                )
        target = _TARGET_STATE[action]
        connection.execute(
            "UPDATE ml_models SET state=?, updated_at=? WHERE model_id=?",
            (target.value, now, model_id),
        )
        _append_event(
            connection,
            model_id=model_id,
            owner=owner,
            action=action,
            reason=reason,
            now=now,
        )
        return target
    raise ModelLabStoreError("unreachable")  # pragma: no cover


def _model_from_row(row: Sequence[object]) -> ModelRecord:
    return ModelRecord(
        model_id=str(row[0]),
        owner=str(row[1]),
        experiment_id=str(row[2]),
        family=str(row[3]),
        artifact_hash=str(row[4]),
        artifact_ref=str(row[5]),
        state=ModelState(str(row[6])),
        evaluation=_document(str(row[7])),
        created_at=int(str(row[8])),
        updated_at=int(str(row[9])),
    )


_MODEL_SELECT = (
    "SELECT model_id, owner, experiment_id, family, artifact_hash, artifact_ref, state,"
    " evaluation, created_at, updated_at FROM ml_models"
)


def current_champion(connection: sqlite3.Connection, owner: str, family: str) -> ModelRecord | None:
    row = connection.execute(
        _MODEL_SELECT + " WHERE owner=? AND family=? AND state=?",
        (owner, family, ModelState.CHAMPION.value),
    ).fetchone()
    return None if row is None else _model_from_row(row)


def list_models(connection: sqlite3.Connection, owner: str, family: str) -> tuple[ModelRecord, ...]:
    rows = connection.execute(
        _MODEL_SELECT + " WHERE owner=? AND family=? ORDER BY created_at, model_id",
        (owner, family),
    ).fetchall()
    return tuple(_model_from_row(row) for row in rows)


def model_events(
    connection: sqlite3.Connection, owner: str, model_id: str
) -> tuple[dict[str, object], ...]:
    """The appended promotion history for one model, oldest first."""
    rows = connection.execute(
        "SELECT event_id, action, reason, created_at FROM ml_model_events"
        " WHERE model_id=? AND owner=? ORDER BY created_at, event_id",
        (model_id, owner),
    ).fetchall()
    return tuple(
        {
            "eventId": str(row[0]),
            "action": str(row[1]),
            "reason": str(row[2]),
            "createdAt": int(str(row[3])),
        }
        for row in rows
    )
