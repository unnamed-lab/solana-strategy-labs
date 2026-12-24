"""Admission for one bounded historical simulation. Only the runner can publish a result."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
from collections.abc import Sequence
from contextlib import closing
from multiprocessing import get_context
from threading import Timer
from typing import Any

from strategy_lab.api.errors import ApiError
from strategy_lab.api.run_access import JUDGE_OWNER
from strategy_lab.api.schemas import CreateRunRequest
from strategy_lab.config import Settings
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.models import Candle
from strategy_lab.postgres import close_pools
from strategy_lab.store import connect
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.schema import Strategy


def bound(request: CreateRunRequest, settings: Settings) -> int:
    window = request.dataset
    if (
        request.universe_id is not None
        or len(request.pool_ids or []) != 1
        or window is None
        or not window.fingerprint
        or window.allow_partial
    ):
        raise ApiError(
            422, "validation_required", "Validate one complete pool history before running."
        )
    step = request.strategy.base_timeframe.seconds
    seconds = window.end - window.start
    bars = seconds // step
    size = len(request.strategy.model_dump_json().encode())
    work = bars * (1 + size // 128)
    if (
        window.end > int(time.time()) - 15
        or window.start % step
        or window.end % step
        or seconds > settings.backtest_max_days * 86400
        or bars > settings.backtest_max_candles
        or work > settings.backtest_max_work
        or size > 16384
    ):
        raise ApiError(422, "work_limit", "Choose a shorter exact window or a simpler strategy.")
    return work


def _bounded_timeout_seconds(settings: Settings) -> int:
    # A spawned child re-imports the application and opens a fresh pool
    # before it simulates; on the hosted free instance that startup alone can
    # exceed a small configured allowance. 50s is the floor, env may raise it.
    return max(settings.backtest_timeout_seconds, 50)


def daily_limit(db: sqlite3.Connection, settings: Settings, owner: str, now: int) -> int:
    if owner == JUDGE_OWNER:
        return settings.backtest_judge_daily
    limits = [settings.backtest_free_daily]
    basic = db.execute(
        "SELECT 1 FROM basic_claims WHERE address=? AND expires_at>?", (owner, now)
    ).fetchone()
    if basic:
        limits.append(settings.backtest_basic_daily)
    row = db.execute(
        "SELECT 1 FROM judge_grants WHERE address=? AND expires_at>?", (owner, now)
    ).fetchone()
    if row:
        limits.append(settings.backtest_judge_daily)
    return max(limits)


def reserve(
    db: sqlite3.Connection, settings: Settings, owner: str, digest: str, work: int, *, now: int
) -> tuple[str, str | None]:
    """The same transaction serialises admission across owners and API processes."""
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute(
            "UPDATE backtest_jobs SET state='failed' WHERE state='running' AND deadline<=?", (now,)
        )
        prior = db.execute(
            "SELECT id,state,run_id FROM backtest_jobs WHERE owner=? AND digest=? "
            "AND (state='running' OR started_at>?) ORDER BY started_at DESC LIMIT 1",
            (owner, digest, now - 300),
        ).fetchone()
        if prior and prior["state"] == "complete":
            db.execute("COMMIT")
            return str(prior["id"]), str(prior["run_id"])
        if prior:
            raise ApiError(
                409, "duplicate_run", "This submission is running or recently failed. Check Runs."
            )
        day = now - now % 86400
        usage = db.execute(
            "SELECT COUNT(*) AS total, COUNT(CASE WHEN owner=? THEN 1 END) AS personal "
            "FROM backtest_jobs WHERE started_at>=?",
            (owner, day),
        ).fetchone()
        limit = daily_limit(db, settings, owner, now)
        if usage["total"] >= settings.backtest_global_daily or usage["personal"] >= limit:
            raise ApiError(
                429,
                "rate_limited",
                "Daily backtest budget reached. Retry after midnight UTC.",
                retry_after=day + 86400 - now,
            )
        active = db.execute("SELECT owner FROM backtest_jobs WHERE state='running'").fetchall()
        if len(active) >= settings.backtest_max_concurrency or any(
            row[0] == owner for row in active
        ):
            raise ApiError(
                429, "rate_limited", "A backtest is already running. Retry shortly.", retry_after=5
            )
        if (usage["total"] + 1) * 5 >= settings.backtest_global_daily * 4:
            logging.getLogger(__name__).warning("Backtest budget at or above 80 percent")
        job = secrets.token_hex(16)
        if owner == JUDGE_OWNER:
            # Judge cookies minted before the sentinel row existed still need
            # the FK parent row before their first reservation.
            db.execute(
                "INSERT INTO accounts(address,created_at) VALUES (?,?) ON CONFLICT DO NOTHING",
                (owner, now),
            )
        db.execute(
            "INSERT INTO backtest_jobs(id,owner,digest,started_at,deadline,work,state) "
            "VALUES (?,?,?,?,?,?,'running')",
            (job, owner, digest, now, now + _bounded_timeout_seconds(settings) + 15, work),
        )
        db.execute("COMMIT")
        return job, None
    except ApiError:
        # Keep expiry classification even when the current ticket is refused.
        db.execute("COMMIT")
        raise
    except BaseException:
        db.execute("ROLLBACK")
        raise


def warm(strategy: Strategy, bars: Sequence[Candle]) -> bool:
    compiled = compile_strategy(strategy, bars)
    return all(
        any(
            compiled.evaluator.evaluate(signal, index) is not None for index in range(len(bars) - 1)
        )
        for signal in (strategy.entry, strategy.short_entry, strategy.exit)
        if signal is not None
    )


def _enforce_worker_lifetime(deadline: float) -> None:
    """Bound an orphaned child even if the API dies during a simulation."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        os._exit(124)
    watchdog = Timer(remaining, os._exit, args=(124,))
    watchdog.daemon = True
    watchdog.start()


def _compute(settings: Settings, job: str, arguments: dict[str, Any], deadline: float) -> None:
    _enforce_worker_lifetime(deadline)
    try:
        if not warm(arguments["strategy"], arguments["candles"]):
            raise SystemExit(3)
        with closing(connect(settings.database)) as db:
            single_pool_run(store=RunStore(db, job=job), **arguments)
    except ValueError:
        raise SystemExit(2) from None
    except Exception:
        raise SystemExit(1) from None
    finally:
        close_pools()


def execute_bounded(
    db: sqlite3.Connection,
    settings: Settings,
    request: CreateRunRequest,
    owner: str,
    work: int,
    **arguments: Any,
) -> str:
    digest = hashlib.sha256(
        json.dumps(request.model_dump(mode="json"), sort_keys=True).encode()
    ).hexdigest()
    job, prior = reserve(db, settings, owner, digest, work, now=int(time.time()))
    if prior:
        return prior
    deadline = time.monotonic() + _bounded_timeout_seconds(settings)
    try:
        process = get_context("spawn").Process(
            target=_compute, args=(settings, job, dict(owner=owner, **arguments), deadline)
        )
        process.start()
    except Exception:
        db.execute("DELETE FROM backtest_jobs WHERE id=? AND state='running'", (job,))
        raise ApiError(
            503, "run_unavailable", "Could not start a simulation. Retry shortly."
        ) from None
    try:
        process.join(max(0, deadline - time.monotonic()))
        timeout = process.is_alive() or process.exitcode == 124
    finally:
        if process.is_alive():
            process.kill()
            process.join(3)
    if process.exitcode == 3:
        db.execute("DELETE FROM backtest_jobs WHERE id=? AND state='running'", (job,))
        raise ApiError(422, "insufficient_warmup", "Choose more candles to warm up every signal.")
    db.execute("UPDATE backtest_jobs SET state='failed' WHERE id=? AND state='running'", (job,))
    row = db.execute(
        "SELECT run_id FROM backtest_jobs WHERE id=? AND state='complete'", (job,)
    ).fetchone()
    if row:
        return str(row[0])
    if process.exitcode == 2:
        raise ApiError(
            422, "run_refused", "The engine refused this strategy. Check its parameters."
        )
    raise ApiError(
        504 if timeout else 503,
        "run_unavailable",
        "The run did not complete. Check Runs before retrying.",
    )
