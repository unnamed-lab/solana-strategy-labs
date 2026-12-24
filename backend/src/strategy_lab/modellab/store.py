"""Model Lab persistence: dataset snapshots, experiments and training jobs.

Additive tables only (`ml_datasets`, `ml_experiments`, `ml_jobs`), created
with the MarketStore rules: per-statement DDL so the PostgreSQL session
wrapper can run it, BIGINT timestamps there, and no change to any existing
table. Nothing here executes training; ML-03 supplies the executor. This
layer owns admission and lifecycle, mirroring `backtest_jobs`: deadline
expiry sweeps stale running jobs, identical work digests dedupe, at most a
bounded number of jobs run at once, and every transition is state-guarded
so a second completion or a cancel-after-complete is refused, not ignored.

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

from strategy_lab.modellab.datasets import DatasetSnapshot

__all__ = [
    "ExperimentRecord",
    "ExperimentState",
    "JobState",
    "ModelLabStoreError",
    "TrainingJob",
    "claim_next_job",
    "complete_job",
    "create_experiment",
    "enqueue_job",
    "fail_job",
    "get_dataset",
    "get_experiment",
    "initialise",
    "make_experiment_id",
    "save_dataset",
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
    )


def initialise(connection: sqlite3.Connection) -> None:
    """Create Model Lab tables. Idempotent; safe on reopen."""
    for statement in _schema_statements(postgres=not hasattr(connection, "executescript")):
        connection.execute(statement)


@contextmanager
def _transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """sqlite3 connections are context managers; the PostgreSQL wrapper is not."""
    if hasattr(connection, "__enter__"):
        with connection:
            yield
        return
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
    return None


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


def get_experiment(
    connection: sqlite3.Connection, owner: str, experiment_id: str
) -> ExperimentRecord | None:
    """Read one experiment for its owner; other owners see nothing."""
    row = connection.execute(
        "SELECT experiment_id, owner, dataset_hash, state, document, metrics,"
        " failure_reason, created_at, updated_at FROM ml_experiments"
        " WHERE experiment_id=? AND owner=?",
        (experiment_id, owner),
    ).fetchone()
    if row is None:
        return None
    return ExperimentRecord(
        experiment_id=str(row[0]),
        owner=str(row[1]),
        dataset_hash=str(row[2]),
        state=ExperimentState(str(row[3])),
        document=_document(str(row[4])),
        metrics=None if row[5] is None else _document(str(row[5])),
        failure_reason=None if row[6] is None else str(row[6]),
        created_at=int(row[7]),
        updated_at=int(row[8]),
    )
