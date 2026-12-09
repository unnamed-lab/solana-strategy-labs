"""Replay reads are private by default, read-only and never perform preparation."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from strategy_lab.auth.store import AuthStore
from strategy_lab.config import Settings
from strategy_lab.engine.runstore import RunStore
from strategy_lab.store import connect
from test_replaystore import replay_case, save_case

OWNER = "synthetic-owner"
OTHER = "synthetic-other-owner"
RUN = "run_replay"


@pytest.fixture
def replay_client(settings: Settings) -> Iterator[TestClient]:
    from strategy_lab.api.app import app
    from strategy_lab.api.deps import settings_dep

    connection = connect(settings.db_file)
    save_case(connection, owner=OWNER)
    connection.close()
    app.dependency_overrides[settings_dep] = lambda: settings
    # No lifespan: these tests never create or inspect the developer's database.
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()


def sign_in(client: TestClient, settings: Settings, *, address: str = OWNER) -> None:
    from strategy_lab.api.auth import COOKIE_NAME

    connection = connect(settings.db_file)
    try:
        token = AuthStore(connection).create_session(
            address=address, now=int(time.time()), expires_at=int(time.time()) + 600
        )
    finally:
        connection.close()
    client.cookies.set(COOKIE_NAME, token)


def info(client: TestClient) -> dict[str, Any]:
    response = client.get(f"/api/runs/{RUN}/replay/v1")
    assert response.status_code == 200, response.text
    document: dict[str, Any] = response.json()
    return document


def frames_path(artifact_hash: str, *, run_id: str = RUN) -> str:
    return f"/api/runs/{run_id}/replay/v1/frames?artifact_hash={artifact_hash}"


def test_signed_in_owner_can_read_descriptor_and_bound_chunk(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    # when
    document = info(replay_client)
    page = replay_client.get(frames_path(document["artifact_hash"]))
    # then
    assert document["status"] == "ready"
    assert document["trace_origin"] == "recorded" and document["data_origin"] == "synthetic"
    assert page.status_code == 200
    assert page.json()["complete"] is True
    assert page.json()["chunk_hash"] == document["chunks"][0]["hash"]


@pytest.mark.parametrize("access", ["signedOut", "otherWallet", "unowned"])
def test_private_or_unowned_replays_are_never_public_by_default(
    replay_client: TestClient, settings: Settings, access: str
) -> None:
    # given
    if access == "otherWallet":
        sign_in(replay_client, settings, address=OTHER)
    elif access == "unowned":
        connection = connect(settings.db_file)
        connection.execute("UPDATE runs SET owner = NULL WHERE id = ?", (RUN,))
        connection.close()
        sign_in(replay_client, settings)
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    chunk = replay_client.get(frames_path("a" * 64))
    # then
    assert response.status_code == chunk.status_code == 404


def test_demo_allowlist_is_explicit_and_does_not_depend_on_a_wallet(
    replay_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr(settings, "replay_public_run_ids", (RUN,))
    # when
    document = info(replay_client)
    response = replay_client.get(frames_path(document["artifact_hash"]))
    # then
    assert response.status_code == 200


def test_owner_check_happens_before_any_descriptor_or_source_loading(
    replay_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    def forbidden_load(*args: object, **kwargs: object) -> None:
        raise AssertionError("Unauthorised replay data was loaded")

    monkeypatch.setattr("strategy_lab.api.replay.ReplayStore.descriptor", forbidden_load)
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    # then
    assert response.status_code == 404


def test_missing_legacy_trace_reports_not_recorded_without_preparation(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    connection = connect(settings.db_file)
    manifest, result, _, _ = replay_case()
    RunStore(connection).save("run_old", manifest, result, owner=OWNER)
    connection.close()
    sign_in(replay_client, settings)
    # when
    response = replay_client.get("/api/runs/run_old/replay/v1")
    # then
    assert response.status_code == 200
    assert response.json()["reason"] == "notRecorded"
    assert response.json()["artifact_hash"] is None
    assert response.json()["trace_origin"] is None


def test_copied_private_artifact_hash_does_not_grant_access(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    document = info(replay_client)
    sign_in(replay_client, settings, address=OTHER)
    # when
    response = replay_client.get(frames_path(document["artifact_hash"]))
    # then
    assert response.status_code == 404


def test_expired_or_invalid_cookie_does_not_grant_access(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    from strategy_lab.api.auth import COOKIE_NAME

    connection = connect(settings.db_file)
    token = AuthStore(connection).create_session(address=OWNER, now=1, expires_at=2)
    connection.close()
    replay_client.cookies.set(COOKIE_NAME, token)
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    # then
    assert response.status_code == 404


@pytest.mark.parametrize("query", ["start=-1", "start=1", "limit=0", "limit=257", "limit=1"])
def test_bad_pagination_is_a_bounded_error_envelope(
    replay_client: TestClient, settings: Settings, query: str
) -> None:
    # given
    sign_in(replay_client, settings)
    document = info(replay_client)
    # when
    response = replay_client.get(frames_path(document["artifact_hash"]) + "&" + query)
    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] in {"validation_error", "invalid_range"}


def test_changed_source_metrics_fail_closed_with_no_paths_or_evidence_in_error(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    connection = connect(settings.db_file)
    result = json.loads(connection.execute("SELECT result_json FROM runs").fetchone()[0])
    result["metrics"]["fees_usd"] = 999
    connection.execute("UPDATE runs SET result_json = ?", (json.dumps(result),))
    connection.close()
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    # then
    assert response.status_code == 409
    assert "resultMismatch" in response.text
    assert str(settings.db_file) not in response.text
    assert "placeholder-test-key" not in response.text


def test_stale_artifact_identity_is_refused(replay_client: TestClient, settings: Settings) -> None:
    # given
    sign_in(replay_client, settings)
    # when
    response = replay_client.get(frames_path("a" * 64))
    # then
    assert response.status_code == 409 and response.json()["error"]["code"] == "artifact_mismatch"


def test_replay_routes_use_only_readonly_connection_and_leave_database_unchanged(
    replay_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    sign_in(replay_client, settings)
    before_connection = connect(settings.db_file, read_only=True)
    before = list(before_connection.iterdump())
    before_connection.close()
    from strategy_lab.api.app import app
    from strategy_lab.api.deps import connection_dep

    def no_writable_dependency() -> None:
        raise AssertionError("Replay GET used the writable dependency")

    def no_ingestion(*args: object, **kwargs: object) -> None:
        raise AssertionError("Replay GET attempted ingestion or execution")

    app.dependency_overrides[connection_dep] = no_writable_dependency
    monkeypatch.setattr("strategy_lab.ingest.client.CoinGeckoClient.__init__", no_ingestion)
    monkeypatch.setattr("strategy_lab.engine.runner.single_pool_run", no_ingestion)
    # when
    document = info(replay_client)
    good = replay_client.get(frames_path(document["artifact_hash"]))
    bad = replay_client.get(frames_path("a" * 64))
    after_connection = connect(settings.db_file, read_only=True)
    try:
        after = list(after_connection.iterdump())
    finally:
        after_connection.close()
    # then
    assert (good.status_code, bad.status_code, after) == (200, 409, before)


@pytest.mark.parametrize("route,budget", [("descriptor", 60), ("chunk", 120)])
def test_declared_per_client_limits_apply_before_decoding(
    replay_client: TestClient, settings: Settings, route: str, budget: int
) -> None:
    # given
    sign_in(replay_client, settings)
    document = info(replay_client)
    from strategy_lab.api.app import _limiter
    from strategy_lab.api.security import _rule

    _limiter.reset()
    url = (
        f"/api/runs/{RUN}/replay/v1"
        if route == "descriptor"
        else frames_path(document["artifact_hash"])
    )
    template, _, window = _rule("GET", url.split("?")[0])
    for _ in range(budget - 1):
        allowed, _ = _limiter.hit(f"testclient:{template}", limit=budget, window_seconds=window)
        assert allowed
    # when
    responses = [replay_client.get(url), replay_client.get(url)]
    # then
    assert [response.status_code for response in responses] == [200, 429]


def test_readonly_dependency_missing_database_never_makes_a_directory(
    replay_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # given
    missing = tmp_path / "not-created" / "missing.sqlite"
    monkeypatch.setattr(settings, "db_path", missing)
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    # then
    assert response.status_code == 503 and not missing.parent.exists()
    assert str(missing) not in response.text


def test_no_http_preparation_route_exists(replay_client: TestClient, settings: Settings) -> None:
    # given
    sign_in(replay_client, settings)
    # when
    response = replay_client.post(f"/api/runs/{RUN}/replay/v1")
    # then
    assert response.status_code == 405


def test_descriptor_and_chunks_are_never_shared_cacheable(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    # when
    chunk = replay_client.get(frames_path(response.json()["artifact_hash"]))
    # then
    assert response.headers["cache-control"] == chunk.headers["cache-control"] == "no-store"


def test_canonical_delivery_is_the_exact_sealed_payload_not_a_json_round_trip(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    document = info(replay_client)
    connection = connect(settings.db_file, read_only=True)
    try:
        stored = connection.execute("SELECT payload_json FROM replay_chunks").fetchone()[0]
    finally:
        connection.close()
    # when
    response = replay_client.get(frames_path(document["artifact_hash"]) + "&format=canonical")
    # then
    expected = document["chunks"][0]
    assert response.status_code == 200
    assert response.content == stored.encode("utf-8")
    assert hashlib.sha256(response.content).hexdigest() == expected["hash"]
    assert len(response.content) == expected["bytes"]
    assert b"10000.0" in response.content
    assert response.json()["schema"] == "replay-frames-content/v1"
    assert response.headers["content-type"].startswith(
        "application/vnd.strategy-lab.replay-content.v1+json"
    )


def test_private_access_metadata_contains_expiry_but_never_the_cookie(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    # when
    response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    page = replay_client.get(frames_path(response.json()["artifact_hash"]) + "&format=canonical")
    # then
    for read in (response, page):
        assert read.headers["x-replay-access"] == "private"
        assert int(read.headers["x-replay-session-expires-at"]) > time.time()
        assert "set-cookie" not in read.headers
        assert "sslab_session" not in read.text
        assert read.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("change", ["logout", "expiry", "wallet"])
def test_loaded_private_replay_descriptor_and_bytes_reauthorise_every_read(
    replay_client: TestClient, settings: Settings, change: str
) -> None:
    # given
    from strategy_lab.api.auth import COOKIE_NAME

    sign_in(replay_client, settings)
    document = info(replay_client)
    connection = connect(settings.db_file)
    try:
        if change == "logout":
            AuthStore(connection).end_session(replay_client.cookies.get(COOKIE_NAME) or "")
        elif change == "expiry":
            connection.execute("UPDATE auth_sessions SET expires_at = 1")
        else:
            connection.execute("UPDATE auth_sessions SET address = ?", (OTHER,))
    finally:
        connection.close()
    # when
    descriptor_response = replay_client.get(f"/api/runs/{RUN}/replay/v1")
    canonical = replay_client.get(frames_path(document["artifact_hash"]) + "&format=canonical")
    # then
    assert (descriptor_response.status_code, canonical.status_code) == (404, 404)


def test_public_allowlisted_canonical_payload_remains_anonymous(
    replay_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr(settings, "replay_public_run_ids", (RUN,))
    document = info(replay_client)
    # when
    response = replay_client.get(frames_path(document["artifact_hash"]) + "&format=canonical")
    # then
    assert (response.status_code, response.headers["x-replay-access"]) == (200, "public")
    assert "x-replay-session-expires-at" not in response.headers


def test_corrupt_canonical_payload_is_not_sent_with_an_echoed_valid_hash(
    replay_client: TestClient, settings: Settings
) -> None:
    # given
    sign_in(replay_client, settings)
    document = info(replay_client)
    connection = connect(settings.db_file)
    try:
        connection.execute("DROP TRIGGER replay_chunks_no_update")
        connection.execute(
            "UPDATE replay_chunks SET payload_json = REPLACE(payload_json, '10000.0', '10001.0')"
        )
    finally:
        connection.close()
    # when
    response = replay_client.get(frames_path(document["artifact_hash"]) + "&format=canonical")
    # then
    assert response.status_code == 409
