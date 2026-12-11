"""Versioned builder payloads saved beside a strategy, never inside it.

The builder carries the rule-builder screen state and the run settings that
screen showed. These tests pin its contract: one schema marker, plain JSON only,
a 32 KB ceiling, a nullable column for drafts saved before it existed, and an
optimistic revision guard that still applies when only the builder changes.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from helpers import simple_strategy
from strategy_lab.api.app import app
from strategy_lab.api.deps import connection_dep, settings_dep
from strategy_lab.config import Settings
from strategy_lab.store import connect
from strategy_lab.strategy.saved import (
    BUILDER_SCHEMA,
    MAX_BUILDER_BYTES,
    SavedStrategiesError,
    SavedStrategyStore,
    parse_builder,
)

ORIGIN = "http://localhost:3000"

LEGACY_SAVED_STRATEGIES_SQL = """
CREATE TABLE saved_strategies (
  id            TEXT PRIMARY KEY,
  owner         TEXT NOT NULL,
  document_json TEXT NOT NULL CHECK (length(CAST(document_json AS BLOB)) <= 262144),
  strategy_hash TEXT NOT NULL,
  revision      INTEGER NOT NULL CHECK (revision >= 1),
  created_at    INTEGER NOT NULL,
  updated_at    INTEGER NOT NULL,
  archived_at   INTEGER
);
"""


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


def _document(name: str = "Builder draft") -> dict[str, Any]:
    document = json.loads(simple_strategy().canonical())
    document["name"] = name
    return cast(dict[str, Any], document)


def _builder(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": BUILDER_SCHEMA,
        "form": {
            "entry": {"op": ">", "price": "close"},
            "indicators": ["ema", "rsi"],
            "universe": ["pool-a", "pool-b"],
        },
        "run": {
            "initialEquityUsd": 10_000.0,
            "leverage": 2,
            "allowShorts": False,
            "label": None,
        },
        "view": {"step": "results", "version": 3},
    }
    payload.update(overrides)
    return payload


def _canonical_size(payload: dict[str, Any]) -> int:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return len(encoded.encode("utf-8"))


def _session(client: TestClient) -> str:
    response = client.get("/api/strategies/session")
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def _headers(csrf: str) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-Strategy-CSRF": csrf}


def test_builder_round_trips_across_reopen_and_builder_only_update(tmp_path: Path) -> None:
    # given
    path = tmp_path / "saved.sqlite"
    first_connection = connect(path)
    try:
        created = SavedStrategyStore(first_connection).create(
            "wallet:owner", _document(), builder=_builder(), now=10
        )
    finally:
        first_connection.close()
    assert created.builder == _builder()

    # when
    reopened = connect(path)
    try:
        store = SavedStrategyStore(reopened)
        stored = store.get("wallet:owner", created.id)
        assert stored is not None
        changed = store.update(
            "wallet:owner",
            created.id,
            expected_revision=1,
            builder=_builder(run={"initialEquityUsd": 25_000.0, "leverage": 1}),
            now=20,
        )
    finally:
        reopened.close()

    # then
    assert changed.revision == 2
    assert changed.builder is not None
    assert changed.builder["run"] == {"initialEquityUsd": 25_000.0, "leverage": 1}
    assert changed.document == stored.document
    assert changed.strategy_hash == stored.strategy_hash

    final_connection = connect(path)
    try:
        final = SavedStrategyStore(final_connection).get("wallet:owner", created.id)
    finally:
        final_connection.close()
    assert final is not None and final.builder == changed.builder


def test_builder_only_update_needs_no_document_and_keeps_the_hash(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = SavedStrategyStore(connection)
    row = store.create("wallet:owner", _document(), builder=_builder(), now=1)

    # when
    updated = store.update("wallet:owner", row.id, expected_revision=1, builder=_builder(form={}))

    # then
    assert updated.revision == 2
    assert updated.document == row.document
    assert updated.strategy_hash == row.strategy_hash
    assert updated.builder == _builder(form={})


def test_builder_update_honours_revision_and_ownership(connection: sqlite3.Connection) -> None:
    # given
    store = SavedStrategyStore(connection)
    row = store.create("wallet:owner", _document(), builder=_builder(), now=1)

    # when
    with pytest.raises(SavedStrategiesError) as stale:
        store.update("wallet:owner", row.id, expected_revision=2, builder=_builder())
    with pytest.raises(SavedStrategiesError) as foreign:
        store.update("wallet:other", row.id, expected_revision=1, builder=_builder())

    # then
    assert stale.value.code == "revision_conflict"
    assert stale.value.status_code == 409
    assert foreign.value.code == "not_found"
    assert foreign.value.status_code == 404
    current = store.get("wallet:owner", row.id)
    assert current is not None
    assert current.revision == 1
    assert current.builder == _builder()


def test_absent_builder_is_stored_and_returned_as_null(connection: sqlite3.Connection) -> None:
    # given
    store = SavedStrategyStore(connection)

    # when
    row = store.create("wallet:owner", _document(), builder=None, now=1)

    # then
    assert row.builder is None
    stored = connection.execute(
        "SELECT builder_json FROM saved_strategies WHERE id = ?", (row.id,)
    ).fetchone()
    assert stored is not None and stored["builder_json"] is None


_INVALID_BUILDERS: list[Any] = [
    "not an object",
    ["schema", BUILDER_SCHEMA],
    {"form": {"entry": 1}},
    {"schema": "builder/v0", "form": {}},
    {"schema": "BUILDER/V1", "form": {}},
    {"schema": BUILDER_SCHEMA, "score": float("nan")},
    {"schema": BUILDER_SCHEMA, "score": float("inf")},
    {"schema": BUILDER_SCHEMA, "score": float("-inf")},
    {"schema": BUILDER_SCHEMA, "blob": b"bytes"},
    {"schema": BUILDER_SCHEMA, "rows": (1, 2)},
    {"schema": BUILDER_SCHEMA, "nested": {1: "text"}},
    {"schema": BUILDER_SCHEMA, "nested": [{"rows": {2.5: "text"}}]},
]


@pytest.mark.parametrize("builder", _INVALID_BUILDERS)
def test_invalid_builder_payloads_are_refused_before_any_write(
    connection: sqlite3.Connection, builder: Any
) -> None:
    # given
    store = SavedStrategyStore(connection)

    # when
    with pytest.raises(SavedStrategiesError) as error:
        store.create("wallet:owner", _document(), builder=builder)

    # then
    assert error.value.code == "invalid_builder"
    assert error.value.status_code == 422
    assert error.value.field_errors
    assert all(set(item) == {"path", "message"} for item in error.value.field_errors)
    count = connection.execute("SELECT COUNT(*) AS rows FROM saved_strategies").fetchone()
    assert count is not None and int(count["rows"]) == 0


def test_builder_size_limit_is_the_documented_boundary(connection: sqlite3.Connection) -> None:
    # given
    store = SavedStrategyStore(connection)
    padding = MAX_BUILDER_BYTES - _canonical_size({"schema": BUILDER_SCHEMA, "pad": ""})
    at_limit = {"schema": BUILDER_SCHEMA, "pad": "x" * padding}
    over_limit = {"schema": BUILDER_SCHEMA, "pad": "x" * (padding + 1)}
    assert _canonical_size(at_limit) == MAX_BUILDER_BYTES
    assert _canonical_size(over_limit) == MAX_BUILDER_BYTES + 1

    # when
    accepted = store.create("wallet:owner", _document(), builder=at_limit, now=1)
    with pytest.raises(SavedStrategiesError) as error:
        store.create("wallet:owner", _document(), builder=over_limit, now=2)

    # then
    assert accepted.builder == at_limit
    assert error.value.code == "builder_too_large"
    assert error.value.status_code == 413


def test_builder_payload_is_stored_canonically(connection: sqlite3.Connection) -> None:
    # given
    store = SavedStrategyStore(connection)
    builder = _builder()
    builder["form"] = {"universe": ["pool-b", "pool-a"], "entry": {"price": "close"}}

    # when
    row = store.create("wallet:owner", _document(), builder=builder, now=1)

    # then
    stored = connection.execute(
        "SELECT builder_json FROM saved_strategies WHERE id = ?", (row.id,)
    ).fetchone()
    assert stored is not None
    text = str(stored["builder_json"])
    assert text == json.dumps(builder, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert parse_builder(builder)[0] == row.builder


def test_hand_edited_builder_rows_fail_closed(connection: sqlite3.Connection) -> None:
    # given
    store = SavedStrategyStore(connection)
    row = store.create("wallet:owner", _document(), builder=_builder(), now=1)

    # when
    connection.execute(
        "UPDATE saved_strategies SET builder_json = ? WHERE id = ?",
        ('{"schema":"builder/v0","form":{}}', row.id),
    )
    with pytest.raises(SavedStrategiesError) as error:
        store.get("wallet:owner", row.id)

    # then
    assert error.value.code == "corrupt_saved_strategy"
    assert error.value.status_code == 500


def test_legacy_rows_without_the_column_migrate_to_a_null_builder(tmp_path: Path) -> None:
    # given a database written before builder_json existed
    path = tmp_path / "legacy.sqlite"
    strategy = simple_strategy()
    raw = sqlite3.connect(str(path))
    try:
        raw.executescript(LEGACY_SAVED_STRATEGIES_SQL)
        raw.execute(
            "INSERT INTO saved_strategies "
            "(id, owner, document_json, strategy_hash, revision, created_at, updated_at, "
            "archived_at) VALUES (?, ?, ?, ?, 1, 5, 5, NULL)",
            ("legacy-id", "wallet:owner", strategy.canonical(), strategy.strategy_hash()),
        )
        raw.commit()
    finally:
        raw.close()

    # when
    connection = connect(path)
    try:
        columns = {
            str(row["name"])
            for row in connection.execute("SELECT name FROM pragma_table_info('saved_strategies')")
        }
        store = SavedStrategyStore(connection)
        legacy = store.get("wallet:owner", "legacy-id")
        assert legacy is not None
        upgraded = store.update(
            "wallet:owner", "legacy-id", expected_revision=1, builder=_builder(), now=6
        )
    finally:
        connection.close()

    # then
    assert "builder_json" in columns
    assert legacy.builder is None
    assert upgraded.revision == 2
    assert upgraded.builder == _builder()


def test_api_create_reopen_and_update_a_builder_payload(client: TestClient) -> None:
    # given
    csrf = _session(client)

    # when
    created = client.post(
        "/api/strategies",
        json={"document": _document(), "builder": _builder()},
        headers=_headers(csrf),
    )
    row = created.json()["strategy"]
    reopened = client.get(f"/api/strategies/{row['id']}")
    updated = client.patch(
        f"/api/strategies/{row['id']}",
        json={"builder": _builder(run={"leverage": 1}), "expected_revision": 1},
        headers=_headers(csrf),
    )

    # then
    assert created.status_code == 200, created.text
    assert row["builder"] == _builder()
    assert reopened.status_code == 200
    assert reopened.json()["strategy"]["builder"] == _builder()
    assert updated.status_code == 200, updated.text
    changed = updated.json()["strategy"]
    assert changed["revision"] == 2
    assert changed["builder"] == _builder(run={"leverage": 1})
    assert changed["document"] == row["document"]
    assert changed["strategy_hash"] == row["strategy_hash"]


def test_api_omitted_builder_returns_null_and_survives_a_document_update(
    client: TestClient,
) -> None:
    # given
    csrf = _session(client)

    # when
    created = client.post("/api/strategies", json={"document": _document()}, headers=_headers(csrf))
    row = created.json()["strategy"]
    changed = client.patch(
        f"/api/strategies/{row['id']}",
        json={"document": _document("Renamed"), "expected_revision": 1},
        headers=_headers(csrf),
    )
    listed = client.get("/api/strategies")

    # then
    assert created.status_code == 200, created.text
    assert "builder" in row and row["builder"] is None
    assert changed.status_code == 200, changed.text
    changed_row = changed.json()["strategy"]
    assert changed_row["builder"] is None
    assert changed_row["document"]["name"] == "Renamed"
    assert listed.json()["strategies"][0]["builder"] is None


def test_api_builder_refusals_keep_the_error_shape(client: TestClient) -> None:
    # given
    csrf = _session(client)
    created = client.post("/api/strategies", json={"document": _document()}, headers=_headers(csrf))
    row = created.json()["strategy"]

    # when
    bad_schema = client.patch(
        f"/api/strategies/{row['id']}",
        json={"builder": {"schema": "builder/v2"}, "expected_revision": 1},
        headers=_headers(csrf),
    )
    not_an_object = client.patch(
        f"/api/strategies/{row['id']}",
        json={"builder": ["schema", BUILDER_SCHEMA], "expected_revision": 1},
        headers=_headers(csrf),
    )
    oversize = client.patch(
        f"/api/strategies/{row['id']}",
        json={
            "builder": {"schema": BUILDER_SCHEMA, "pad": "x" * MAX_BUILDER_BYTES},
            "expected_revision": 1,
        },
        headers=_headers(csrf),
    )
    nonfinite = client.post(
        "/api/strategies",
        content=(
            '{"document": '
            + json.dumps(_document(), separators=(",", ":"))
            + ', "builder": {"schema": "builder/v1", "score": NaN}}'
        ),
        headers={**_headers(csrf), "Content-Type": "application/json"},
    )

    # then
    assert bad_schema.status_code == 422
    assert bad_schema.json()["error"]["code"] == "invalid_builder"
    assert bad_schema.json()["error"]["field_errors"][0]["path"] == "builder.schema"
    assert not_an_object.status_code in {422}
    assert oversize.status_code == 413, oversize.text
    assert oversize.json()["error"]["code"] == "builder_too_large"
    assert nonfinite.status_code == 422
    current = client.get(f"/api/strategies/{row['id']}").json()["strategy"]
    assert current["revision"] == 1
    assert current["builder"] is None


def test_api_stale_builder_update_is_a_conflict(client: TestClient) -> None:
    # given
    csrf = _session(client)
    row = client.post(
        "/api/strategies",
        json={"document": _document(), "builder": _builder()},
        headers=_headers(csrf),
    ).json()["strategy"]
    first = client.patch(
        f"/api/strategies/{row['id']}",
        json={"builder": _builder(form={}), "expected_revision": 1},
        headers=_headers(csrf),
    )

    # when
    stale = client.patch(
        f"/api/strategies/{row['id']}",
        json={"builder": _builder(form={"entry": {}}), "expected_revision": 1},
        headers=_headers(csrf),
    )

    # then
    assert first.status_code == 200, first.text
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "revision_conflict"
    current = client.get(f"/api/strategies/{row['id']}").json()["strategy"]
    assert current["revision"] == 2
    assert current["builder"] == _builder(form={})


def test_api_builder_never_touches_saved_historical_runs(
    client: TestClient, seeded_run: str, settings: Settings
) -> None:
    # given
    csrf = _session(client)
    row = client.post(
        "/api/strategies",
        json={"document": _document(), "builder": _builder()},
        headers=_headers(csrf),
    ).json()["strategy"]
    connection = connect(settings.db_file)
    try:
        before = connection.execute(
            "SELECT manifest_json, strategy_hash FROM runs WHERE id = ?", (seeded_run,)
        ).fetchone()
        assert before is not None

        # when
        updated = client.patch(
            f"/api/strategies/{row['id']}",
            json={"builder": _builder(run={"leverage": 40}), "expected_revision": 1},
            headers=_headers(csrf),
        )
        after = connection.execute(
            "SELECT manifest_json, strategy_hash FROM runs WHERE id = ?", (seeded_run,)
        ).fetchone()

        # then
        assert updated.status_code == 200, updated.text
        assert after is not None
        assert after["manifest_json"] == before["manifest_json"]
        assert after["strategy_hash"] == before["strategy_hash"]
    finally:
        connection.close()
