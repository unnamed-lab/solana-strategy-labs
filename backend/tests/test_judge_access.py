"""Judge access-code gate: shared code in, signed cookie identity out."""

from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from helpers import simple_strategy
from strategy_lab.config import Settings

CODE = "test-judge-code-42"


@pytest.fixture
def gated(settings: Settings) -> Settings:
    settings.public_access = True
    settings.judge_access_code = SecretStr(CODE)
    return settings


def unlock(client: TestClient) -> dict[str, str]:
    token = client.get("/api/strategies/session").json()["csrf_token"]
    return {"origin": "http://localhost:3000", "x-strategy-csrf": token}


def test_wrong_code_is_refused_and_right_code_unlocks(
    api_client: TestClient, gated: Settings
) -> None:
    # given / when
    wrong = api_client.post("/api/auth/judge-access", json={"code": "nope"})
    right = api_client.post("/api/auth/judge-access", json={"code": CODE})
    access = api_client.get("/api/auth/access").json()
    # then
    assert wrong.status_code == 401
    assert right.status_code == 200, right.text
    assert access["judge_gate"] is True
    assert access["judge_active"] is True
    assert access["tier"] == "judge"
    assert access["daily"] == gated.backtest_judge_daily


def test_gate_is_hidden_without_a_configured_code(
    api_client: TestClient, settings: Settings
) -> None:
    # given / when
    response = api_client.post("/api/auth/judge-access", json={"code": CODE})
    access = api_client.get("/api/auth/access").json()
    # then
    assert response.status_code == 503
    assert access["judge_gate"] is False
    assert access["judge_active"] is False


def test_restricted_without_code_requires_wallet_sign_in(
    api_client: TestClient, settings: Settings
) -> None:
    # given: restricted deployment, no judge code configured
    settings.public_access = True
    # when
    access = api_client.get("/api/auth/access").json()
    # then
    assert access["sign_in_required"] is True
    assert access["judge_gate"] is False
    assert access["daily"] == settings.backtest_free_daily
    assert settings.backtest_free_daily < settings.backtest_judge_daily


def test_judge_list_rows_include_all_owners(connection: sqlite3.Connection) -> None:
    # given two stored runs owned by different identities
    from helpers import simple_strategy, trending_bars
    from strategy_lab.engine.runner import single_pool_run
    from strategy_lab.engine.runstore import RunStore

    judge_run = single_pool_run(
        strategy=simple_strategy(),
        pool_id="judge-pool",
        candles=trending_bars(),
        store=RunStore(connection),
        owner="judge:shared",
    )
    wallet_run = single_pool_run(
        strategy=simple_strategy(),
        pool_id="wallet-pool",
        candles=trending_bars(),
        store=RunStore(connection),
        owner="wallet:SomeAddress1111111111111111111111111111",
    )
    store = RunStore(connection)
    # when
    all_rows = store.list_rows(include_all=True, include_unowned=False)
    own_rows = store.list_rows(owner_filter="judge:shared", include_unowned=False)
    # then
    assert {row.run_id for row in all_rows} == {judge_run.run_id, wallet_run.run_id}
    assert [row.run_id for row in own_rows] == [judge_run.run_id]


def test_judge_can_read_a_seeded_run_anonymously_denied(
    api_client: TestClient, gated: Settings, seeded_run: str
) -> None:
    # given / when
    denied = api_client.get(f"/api/runs/{seeded_run}")
    api_client.post("/api/auth/judge-access", json={"code": CODE})
    allowed = api_client.get(f"/api/runs/{seeded_run}")
    listed = api_client.get("/api/runs").json()["runs"]
    # then
    assert denied.status_code == 404
    assert allowed.status_code == 200, allowed.text
    assert any(row["id"] == seeded_run for row in listed)


def test_judge_can_save_and_list_strategies(api_client: TestClient, gated: Settings) -> None:
    # given
    api_client.post("/api/auth/judge-access", json={"code": CODE})
    headers = unlock(api_client)
    # when
    created = api_client.post(
        "/api/strategies",
        json={"document": json.loads(simple_strategy().canonical())},
        headers=headers,
    )
    listed = api_client.get("/api/strategies").json()["strategies"]
    # then
    assert created.status_code == 200, created.text
    assert any(row["id"] == created.json()["strategy"]["id"] for row in listed)


def test_wallet_session_wins_over_leftover_judge_cookie(
    api_client: TestClient, gated: Settings
) -> None:
    # given: judge unlocked first, then wallet sign-in on the same client
    from helpers import signed_in_client

    api_client.post("/api/auth/judge-access", json={"code": CODE})
    signed_in_client(api_client)
    headers = unlock(api_client)
    # when
    created = api_client.post(
        "/api/strategies",
        json={"document": json.loads(simple_strategy().canonical())},
        headers=headers,
    )
    listed = api_client.get("/api/strategies").json()["strategies"]
    # then: the session CSRF belongs to the wallet identity, not the judge one
    assert created.status_code == 200, created.text
    assert any(row["id"] == created.json()["strategy"]["id"] for row in listed)


def test_judge_reservation_creates_sentinel_account(
    connection: sqlite3.Connection, gated: Settings
) -> None:
    # given a judge cookie minted before the sentinel account existed
    from strategy_lab.api.access import reserve

    # when
    job, prior = reserve(connection, gated, "judge:shared", "d" * 64, work=10, now=1_800_000_000)
    # then
    assert prior is None
    row = connection.execute("SELECT 1 FROM accounts WHERE address='judge:shared'").fetchone()
    assert row is not None
    job_row = connection.execute("SELECT owner FROM backtest_jobs WHERE id=?", (job,)).fetchone()
    assert job_row[0] == "judge:shared"


def test_judge_run_creation_passes_auth(api_client: TestClient, gated: Settings) -> None:
    # given
    api_client.post("/api/auth/judge-access", json={"code": CODE})
    headers = unlock(api_client)
    # when
    response = api_client.post(
        "/api/runs",
        json={"strategy": json.loads(simple_strategy().canonical())},
        headers=headers,
    )
    # then: admission may refuse the shape, but never the identity
    assert response.status_code != 401, response.text
    assert response.status_code != 403, response.text
