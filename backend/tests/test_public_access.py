"""Exercise evaluation policy with isolated test data and a real SQL store."""

import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager

import pytest
from fastapi.testclient import TestClient

from helpers import simple_strategy
from strategy_lab.api.errors import ApiError
from strategy_lab.config import Settings
from strategy_lab.store import connect


def test_read_request_does_not_write_schema_metadata() -> None:
    from strategy_lab.api.deps import connection_dep
    from strategy_lab.config import get_settings

    # given a local database already initialised by the application lifespan
    with closing(connect(get_settings().database)) as observer:
        observer.execute("BEGIN IMMEDIATE")
        # when a new request reads from the run registry
        with contextmanager(connection_dep)() as reader:
            # then the read succeeds while SQLite's writer slot is occupied
            assert reader.execute("SELECT id FROM runs LIMIT 1").fetchall() == []


def _slow_task() -> None:
    from strategy_lab.api.access import _enforce_worker_lifetime

    _enforce_worker_lifetime(time.monotonic() + 0.2)
    time.sleep(4)


def test_worker_enforces_its_own_deadline() -> None:
    from multiprocessing import get_context

    # given a worker whose parent does not enforce a timeout
    worker = get_context("spawn").Process(target=_slow_task)
    worker.start()
    # when the independent deadline passes
    worker.join(20)
    # then the worker stopped itself before completing the slow task
    assert worker.exitcode == 124


def test_shared_request_budget(settings: Settings) -> None:
    from fastapi import Request

    from strategy_lab.api.security import shared_limit

    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/runs",
            "headers": [],
            "client": ("127.0.0.1", 8080),
        }
    )
    settings.endpoint_limits = {"POST /api/runs": 1}
    assert shared_limit(request, settings, now=61) == 0
    assert shared_limit(request, settings, now=62) == 58
    assert shared_limit(request, settings, now=120) == 0


def test_restricted_access_requires_login(api_client: TestClient, settings: Settings) -> None:
    settings.public_access = True
    body = {"strategy": simple_strategy().model_dump(mode="json", by_alias=True), "pool_ids": ["x"]}
    assert api_client.post("/api/runs", json=body).status_code == 401
    token = api_client.get("/api/strategies/session").json()["csrf_token"]
    headers = {"origin": settings.web_origin, "x-strategy-csrf": token}
    assert api_client.post("/api/runs", json=body, headers=headers).status_code == 401


def test_duplicate_and_concurrent_admission(settings: Settings) -> None:
    from strategy_lab.api.access import reserve

    def submit(key: str) -> int:
        with closing(connect(settings.db_file)) as db:
            try:
                reserve(db, settings, "owner", key, 100, now=100)
                return 200
            except ApiError as exc:
                return exc.status_code

    with closing(connect(settings.db_file)) as db:
        db.execute("INSERT INTO accounts VALUES ('owner', 0)")
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, ["one", "one"])) == [200, 409]
    assert submit("two") == 429


def test_quota_survives_failure_and_expires(
    connection: sqlite3.Connection, settings: Settings
) -> None:
    from strategy_lab.api.access import reserve

    connection.execute("INSERT INTO accounts VALUES ('owner', 0)")
    settings.backtest_free_daily = 1
    reserve(connection, settings, "owner", "a", 100, now=1)
    with pytest.raises(ApiError) as error:
        reserve(connection, settings, "owner", "b", 100, now=500)
    assert error.value.status_code == 429
    reserve(connection, settings, "owner", "b", 100, now=86401)
    assert (
        connection.execute("SELECT state FROM backtest_jobs WHERE digest='a'").fetchone()[0]
        == "failed"
    )
