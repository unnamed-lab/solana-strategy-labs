"""Opt-in local verification after loading a development copy. Never use a hosted DSN."""

import json
import os
import sqlite3
import sys
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient

from strategy_lab.config import get_settings
from strategy_lab.store import connect


def local_only() -> None:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        pytest.skip("Requires an isolated local PostgreSQL copy")
    parsed = urlsplit(url)
    assert parsed.hostname == "127.0.0.1" and parsed.path == "/lab_eval" and not parsed.query
    assert not os.environ.get("COINGECKO_API_KEY")


def test_float_round_trip_is_exact_after_configure() -> None:
    local_only()
    from strategy_lab.postgres import _configure

    url = os.environ["DATABASE_URL"]
    value = 67.23729837706244
    with psycopg.connect(url, autocommit=True, connect_timeout=5) as db:
        _configure(db)
        db.execute("CREATE TEMP TABLE float_probe (x double precision)")
        db.execute("INSERT INTO float_probe VALUES (%s)", (value,))
        row = db.execute("SELECT x FROM float_probe").fetchone()
        assert row is not None and row[0] == value


def test_postgres_snapshot_and_queries() -> None:
    local_only()
    from strategy_lab.api.app import app

    settings = get_settings()
    with TestClient(app) as client:
        batch = connect(settings.database, read_only=True)
        try:
            with pytest.raises(sqlite3.OperationalError):
                batch.executemany("UPDATE schema_meta SET value = ? WHERE false", [("probe",)])
        finally:
            batch.close()
        db = connect(settings.database, read_only=True)
        try:
            assert db.execute("SELECT COUNT(*) FROM candles").fetchone()[0] > 0
            with pytest.raises(sqlite3.OperationalError):
                db.execute("INSERT INTO schema_meta VALUES ('read_probe','1')")
        finally:
            db.close()
        assert client.get("/api/health").json()["status"] == "ok"
        for path in ("/api/pools?q=SOL", "/api/research/pools?timeframe=15m", "/api/runs"):
            response = client.get(path)
            assert response.status_code == 200, (path, response.status_code)


@pytest.fixture
def operator() -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    """Keep operator duties separate from runtime SQL, also in the spawned worker."""
    local_only()
    url = os.environ.pop("LAB_TEST_OPERATOR_URL", "")
    if not url:
        pytest.skip("Set LAB_TEST_OPERATOR_URL for the isolated judge fixture")
    try:
        operator_target, runtime = urlsplit(url), urlsplit(os.environ["DATABASE_URL"])
        assert operator_target.hostname == "127.0.0.1" and not operator_target.query
        assert (operator_target.port, operator_target.path) == (runtime.port, runtime.path)
        with psycopg.connect(url, autocommit=True, connect_timeout=5) as db:
            db.execute("SET search_path TO strategy_lab, pg_catalog")
            yield db
    finally:
        os.environ["LAB_TEST_OPERATOR_URL"] = url


def test_signed_judge_backtest_survives_restart(
    operator: psycopg.Connection[tuple[object, ...]],
) -> None:
    from strategy_lab.api.app import app

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "backend/tests"))
    from helpers import keypair, sign

    settings = get_settings()
    private, address = keypair()

    def login(client: TestClient) -> dict[str, str]:
        response = client.post("/api/auth/nonce", json={"address": address})
        assert response.status_code == 200
        message = response.json()["message"]
        verified = client.post(
            "/api/auth/verify",
            json={"address": address, "signature": sign(private, message), "message": message},
        )
        assert verified.status_code == 200
        csrf = client.get("/api/strategies/session").json()["csrf_token"]
        return {"origin": settings.web_origin, "x-strategy-csrf": csrf}

    # given an isolated registered user, an operator grant and verified native history
    doc = json.loads((root / "fixtures/strategies/ema-crossover.json").read_text())
    pool = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2"
    end = 1797147900
    window = {"start": end - 720 * 900, "end": end}
    with TestClient(app) as client:
        assert client.post("/api/research/history", json={}).status_code == 404
        headers = login(client)
        with closing(connect(settings.database)) as db:
            assert db.execute("SELECT current_user").fetchone()[0] == "lab_api"
            assert not db.execute("SELECT has_table_privilege('judge_grants','INSERT')").fetchone()[
                0
            ]
        before = operator.execute("SELECT COUNT(*) FROM api_ledger").fetchone()
        operator.execute(
            "INSERT INTO judge_grants VALUES (%s,%s)", (address, int(time.time()) + 600)
        )
        assert client.get("/api/auth/access").json()["tier"] == "judge"
        saved = client.post("/api/strategies", json={"document": doc}, headers=headers)
        assert saved.status_code == 200, saved.status_code
        draft = "/api/strategies/" + saved.json()["strategy"]["id"]
        assert (
            client.patch(
                draft, json={"expected_revision": 1, "document": doc}, headers=headers
            ).status_code
            == 200
        )
        data = client.get(
            f"/api/pools/{pool}/dataset", params={**window, "timeframe": "15m"}
        ).json()["dataset"]
        assert data["provider"] == "coingecko" and data["candle_count"] == 720
        assert data["missing_intervals"] == data["flagged_candles"] == 0
        body = {
            "strategy": doc,
            "pool_ids": [pool],
            "dataset": {**window, "fingerprint": data["fingerprint"]},
            "initial_equity_usd": 1000,
            "label": "Saved example: EMA 20/50, 720 bars",
        }
        # when the original and duplicate tickets arrive
        start = time.perf_counter()
        created = client.post("/api/runs", json=body, headers=headers)
        assert created.status_code == 200, created.json().get("error", {}).get("code")
        run = "/api/runs/" + created.json()["run_id"]
        print(
            "EMA sample",
            created.json()["run_id"],
            "elapsed_ms",
            round((time.perf_counter() - start) * 1000),
        )
        retry = client.post("/api/runs", json=body, headers=headers)
        assert retry.json() == created.json()
        report = client.get(run).json()
        assert report["result"]["metrics"]
        assert client.get("/api/auth/access").json()["used"] == 1
        assert client.delete("/api/auth/session", headers=headers).status_code == 200
        assert client.get(run).status_code == 404

    # then close all pools and run the application lifespan again
    with TestClient(app) as client:
        from helpers import signed_in_client

        assert signed_in_client(client) != address
        assert client.get(draft).status_code == 404
        for suffix in ("", "/export", "/replay/v1", "/dataset"):
            assert client.get(run + suffix).status_code == 404
        headers = login(client)
        assert client.get(draft).json()["strategy"]["revision"] == 2
        assert client.get(run).json() == report
        assert client.get("/api/runs?limit=1").json()["runs"][0]["id"] == created.json()["run_id"]
        exported = json.loads(client.get(run + "/export?format=json").json()["body"])
        assert exported["manifest"]["result_hash"] == report["manifest"]["result_hash"]
        assert client.get(run + "/dataset").json()["dataset"]["fingerprint"] == data["fingerprint"]
        descriptor = client.get(run + "/replay/v1").json()
        checkpoints = []
        for chunk in descriptor["chunks"]:
            frames = client.get(
                run + "/replay/v1/frames",
                params={
                    "artifact_hash": descriptor["artifact_hash"],
                    "start": chunk["start_frame"],
                },
            )
            assert frames.status_code == 200 and frames.json()["run_id"] == created.json()["run_id"]
            checkpoints.extend(f["account"]["equity_usd"] for f in frames.json()["frames"])
        assert len(checkpoints) == 720
        assert checkpoints == [point["equity_usd"] for point in report["result"]["equity"]]
        assert client.delete(draft + "?expected_revision=2", headers=headers).status_code == 200
        assert operator.execute("SELECT COUNT(*) FROM api_ledger").fetchone() == before
        operator.execute("DELETE FROM judge_grants WHERE address=%s", (address,))
        assert client.get("/api/auth/access").json()["tier"] == "free"
