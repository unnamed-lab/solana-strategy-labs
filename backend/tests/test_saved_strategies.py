"""Private saved strategies: ownership, CSRF, revisions and stored integrity."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from helpers import keypair, sign, simple_strategy
from strategy_lab.api.app import app
from strategy_lab.api.auth import COOKIE_NAME
from strategy_lab.api.deps import connection_dep, settings_dep
from strategy_lab.config import Settings
from strategy_lab.store import connect
from strategy_lab.strategy.saved import SavedStrategiesError, SavedStrategyStore

ORIGIN = "http://localhost:3000"


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    def temporary_connection() -> Iterator[sqlite3.Connection]:
        connection = connect(settings.db_file, check_same_thread=False)
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[connection_dep] = temporary_connection
    app.dependency_overrides[settings_dep] = lambda: settings
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _session(client: TestClient) -> str:
    response = client.get("/api/strategies/session")
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def _headers(csrf: str, origin: str = ORIGIN) -> dict[str, str]:
    return {"Origin": origin, "X-Strategy-CSRF": csrf}


def _document(name: str = "Saved test") -> dict[str, Any]:
    document = json.loads(simple_strategy().canonical())
    document["name"] = name
    return cast(dict[str, Any], document)


def _sign_in(client: TestClient) -> str:
    private, address = keypair()
    nonce_response = client.post("/api/auth/nonce", json={"address": address})
    assert nonce_response.status_code == 200
    message = str(nonce_response.json()["message"])
    response = client.post(
        "/api/auth/verify",
        json={"address": address, "message": message, "signature": sign(private, message)},
    )
    assert response.status_code == 200
    assert COOKIE_NAME in response.cookies
    return address


def test_guest_crud_round_trips_and_archives(client: TestClient) -> None:
    # given
    csrf = _session(client)

    # when
    created = client.post("/api/strategies", json={"document": _document()}, headers=_headers(csrf))

    # then
    assert created.status_code == 200, created.text
    row = created.json()["strategy"]
    assert set(row) == {
        "id",
        "document",
        "strategy_hash",
        "revision",
        "created_at",
        "updated_at",
        "archived_at",
        "builder",
    }
    assert row["revision"] == 1
    assert row["strategy_hash"]
    assert row["archived_at"] is None
    assert client.get("/api/strategies").json() == {"strategies": [row]}
    fetched = client.get(f"/api/strategies/{row['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == {"strategy": row}

    archived = client.patch(
        f"/api/strategies/{row['id']}",
        json={"archived": True, "expected_revision": 1},
        headers=_headers(csrf),
    )
    assert archived.status_code == 200, archived.text
    assert archived.json()["strategy"]["revision"] == 2
    assert archived.json()["strategy"]["archived_at"] is not None

    unarchived = client.patch(
        f"/api/strategies/{row['id']}",
        json={"archived": False, "expected_revision": 2},
        headers=_headers(csrf),
    )
    assert unarchived.status_code == 200
    assert unarchived.json()["strategy"]["archived_at"] is None
    removed = client.delete(
        f"/api/strategies/{row['id']}?expected_revision=3", headers=_headers(csrf)
    )
    assert removed.status_code == 200
    assert removed.json() == {"deleted": True}
    assert client.get(f"/api/strategies/{row['id']}").status_code == 404


def test_guest_cookie_and_csrf_are_only_stored_as_hashes(
    client: TestClient, settings: Settings
) -> None:
    # given
    csrf = _session(client)
    guest_token = client.cookies.get("sslab_strategy_guest")
    assert guest_token is not None

    # when
    response = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf)
    )

    # then
    assert response.status_code == 200
    connection = connect(settings.db_file)
    try:
        guest = connection.execute("SELECT * FROM strategy_guest_sessions").fetchone()
        saved = connection.execute("SELECT owner FROM saved_strategies").fetchone()
        assert guest is not None
        assert guest_token not in str(dict(guest))
        assert csrf not in str(dict(guest))
        assert saved is not None
        assert guest_token not in str(saved["owner"])
        assert csrf not in str(saved["owner"])
    finally:
        connection.close()


def test_guest_csrf_token_is_stable_across_session_reads(client: TestClient) -> None:
    # given
    first = _session(client)

    # when
    second = _session(client)
    created = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(first)
    )

    # then
    assert second == first
    assert created.status_code == 200, created.text


def test_two_guest_sessions_are_isolated(client: TestClient) -> None:
    # given
    csrf_a = _session(client)
    row = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf_a)
    ).json()["strategy"]
    client.cookies.clear()
    csrf_b = _session(client)

    # when
    hidden = client.get(f"/api/strategies/{row['id']}")

    # then
    assert hidden.status_code == 404
    assert client.get("/api/strategies").json() == {"strategies": []}
    assert (
        client.delete(
            f"/api/strategies/{row['id']}?expected_revision=1", headers=_headers(csrf_b)
        ).status_code
        == 404
    )


def test_wallet_strategies_are_private_and_guest_drafts_do_not_transfer(
    client: TestClient,
) -> None:
    # given
    guest_csrf = _session(client)
    guest_row = client.post(
        "/api/strategies", json={"document": _document("Guest")}, headers=_headers(guest_csrf)
    ).json()["strategy"]
    _sign_in(client)
    wallet_csrf = _session(client)

    # when
    wallet_row = client.post(
        "/api/strategies", json={"document": _document("Wallet")}, headers=_headers(wallet_csrf)
    ).json()["strategy"]

    # then
    assert wallet_row["document"]["name"] == "Wallet"
    assert client.get(f"/api/strategies/{guest_row['id']}").status_code == 404
    client.cookies.clear()
    _sign_in(client)
    assert client.get(f"/api/strategies/{wallet_row['id']}").status_code == 404


def test_mutations_refuse_missing_csrf_wrong_origin_and_cross_site(
    client: TestClient,
) -> None:
    # given
    _session(client)
    no_token = client.post(
        "/api/strategies", json={"document": _document()}, headers={"Origin": ORIGIN}
    )
    wrong_origin = client.post(
        "/api/strategies",
        json={"document": _document()},
        headers=_headers("bad-token", "https://attacker.example"),
    )
    cross_site = client.get(
        "/api/strategies/session", headers={"Origin": ORIGIN, "Sec-Fetch-Site": "cross-site"}
    )
    hostile_origin = client.get("/api/strategies/session", headers={"Origin": "null"})

    # then
    assert no_token.status_code == 403
    assert wrong_origin.status_code == 403
    assert cross_site.status_code == 403
    assert hostile_origin.status_code == 403


def test_absent_or_expired_guest_session_is_not_an_owner(
    client: TestClient, settings: Settings
) -> None:
    # given
    response = client.post(
        "/api/strategies",
        json={"document": _document()},
        headers=_headers("not-a-token"),
    )
    assert response.status_code == 403
    _session(client)
    guest_token = client.cookies.get("sslab_strategy_guest")
    assert guest_token is not None

    # when
    # Expire the recorded row through the fixture's test-owned database.
    expired_db = connect(settings.db_file)
    try:
        expired_db.execute(
            "UPDATE strategy_guest_sessions SET expires_at = ?",
            (int(time.time()) - 1,),
        )
    finally:
        expired_db.close()

    # then
    assert client.get("/api/strategies").status_code == 401


def test_expired_guest_cleanup_deletes_only_drafts_not_historical_runs(
    client: TestClient, settings: Settings, seeded_run: str
) -> None:
    # given
    csrf = _session(client)
    draft = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf)
    ).json()["strategy"]
    connection = connect(settings.db_file)
    try:
        connection.execute(
            "UPDATE strategy_guest_sessions SET expires_at = ?",
            (int(time.time()) - 1,),
        )
    finally:
        connection.close()

    # when
    renewed_csrf = _session(client)

    # then
    assert renewed_csrf != csrf
    assert client.get(f"/api/strategies/{draft['id']}").status_code == 404
    connection = connect(settings.db_file)
    try:
        assert (
            connection.execute("SELECT 1 FROM runs WHERE id = ?", (seeded_run,)).fetchone()
            is not None
        )
        assert (
            connection.execute(
                "SELECT 1 FROM saved_strategies WHERE id = ?", (draft["id"],)
            ).fetchone()
            is None
        )
    finally:
        connection.close()


def test_revision_conflict_is_atomic_and_unknown_ids_are_not_found(client: TestClient) -> None:
    # given
    csrf = _session(client)
    row = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf)
    ).json()["strategy"]

    # when
    changed = client.patch(
        f"/api/strategies/{row['id']}",
        json={"document": _document("Updated"), "expected_revision": 1},
        headers=_headers(csrf),
    )
    stale = client.patch(
        f"/api/strategies/{row['id']}",
        json={"archived": True, "expected_revision": 1},
        headers=_headers(csrf),
    )

    # then
    assert changed.status_code == 200
    assert stale.status_code == 409
    current = client.get(f"/api/strategies/{row['id']}").json()["strategy"]
    assert current["revision"] == 2
    assert current["document"]["name"] == "Updated"
    assert (
        client.patch(
            "/api/strategies/missing",
            json={"archived": True, "expected_revision": 1},
            headers=_headers(csrf),
        ).status_code
        == 404
    )
    assert (
        client.delete(
            "/api/strategies/missing?expected_revision=1", headers=_headers(csrf)
        ).status_code
        == 404
    )


def test_invalid_dsl_and_oversized_body_are_refused(client: TestClient) -> None:
    # given
    csrf = _session(client)

    # when
    invalid = client.post(
        "/api/strategies",
        json={"document": {"schema": "strategy/v9"}},
        headers=_headers(csrf),
    )
    oversized_tree = _document()
    oversized_tree["entry"] = {"all": [{"left": {"price": "close"}, "op": ">", "right": 1}] * 65}
    too_many_conditions = client.post(
        "/api/strategies",
        json={"document": oversized_tree},
        headers=_headers(csrf),
    )
    too_many_rows = client.get("/api/strategies?limit=101")
    oversized = client.post(
        "/api/strategies",
        content='{"document":"' + ("x" * (256 * 1024)) + '"}',
        headers={**_headers(csrf), "Content-Type": "application/json"},
    )

    # then
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "invalid_strategy"
    field_errors = invalid.json()["error"]["field_errors"]
    assert field_errors
    assert all(set(error) == {"path", "message"} for error in field_errors)
    assert too_many_conditions.status_code == 422
    assert too_many_rows.status_code == 422
    assert oversized.status_code == 413


def test_saved_strategy_quota_counts_archived_drafts_atomically(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = SavedStrategyStore(connection)
    rows = [store.create("wallet:owner", _document(str(index)), now=index) for index in range(100)]
    for row in rows:
        store.update(
            "wallet:owner",
            row.id,
            expected_revision=1,
            archived=True,
            now=101,
        )

    # when
    with pytest.raises(SavedStrategiesError) as error:
        store.create("wallet:owner", _document("quota"), now=102)

    # then
    assert error.value.status_code == 409
    assert error.value.code == "strategy_quota_exceeded"
    assert len(store.list("wallet:owner", limit=100)) == 100


def test_saved_strategy_total_storage_quota_is_enforced(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = SavedStrategyStore(connection)
    for index in range(17):
        row = store.create("wallet:owner", _document(str(index)), now=index)
        connection.execute(
            "UPDATE saved_strategies SET document_json = ? WHERE id = ?",
            ('"' + ("x" * 250_000) + '"', row.id),
        )

    # when
    with pytest.raises(SavedStrategiesError) as error:
        store.create("wallet:owner", _document("over storage"), now=2)

    # then
    assert error.value.status_code == 409
    assert error.value.code == "strategy_quota_exceeded"


def test_corrupt_or_hash_mismatched_rows_fail_closed(
    client: TestClient, settings: Settings
) -> None:
    # given
    csrf = _session(client)
    row = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf)
    ).json()["strategy"]
    connection = connect(settings.db_file)
    try:
        connection.execute(
            "UPDATE saved_strategies SET strategy_hash = ? WHERE id = ?",
            ("0" * 64, row["id"]),
        )
    finally:
        connection.close()

    # when
    response = client.get(f"/api/strategies/{row['id']}")

    # then
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "corrupt_saved_strategy"
    assert "document_json" not in response.text


def test_saved_strategy_mutations_do_not_change_historical_runs(
    client: TestClient, settings: Settings, seeded_run: str
) -> None:
    # given
    csrf = _session(client)
    row = client.post(
        "/api/strategies", json={"document": _document()}, headers=_headers(csrf)
    ).json()["strategy"]
    connection = connect(settings.db_file)
    try:
        before = connection.execute(
            "SELECT manifest_json FROM runs WHERE id = ?", (seeded_run,)
        ).fetchone()
        assert before is not None

        # when
        deleted = client.delete(
            f"/api/strategies/{row['id']}?expected_revision=1", headers=_headers(csrf)
        )
        after = connection.execute(
            "SELECT manifest_json FROM runs WHERE id = ?", (seeded_run,)
        ).fetchone()

        # then
        assert deleted.status_code == 200
        assert after is not None and after["manifest_json"] == before["manifest_json"]
    finally:
        connection.close()
