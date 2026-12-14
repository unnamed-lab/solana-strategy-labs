"""New API runs own immutable recorded replays, using synthetic offline bars only."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from helpers import signed_in_client, simple_strategy, trending_bars
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Interval, PoolMeta, Timeframe
from strategy_lab.store import connect

POOL = "synthetic-flow-pool"


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*args: object, **kwargs: object) -> None:
        raise AssertionError("Run creation and replay must never ingest or use the network")

    monkeypatch.setattr("httpx.HTTPTransport.handle_request", refused)
    monkeypatch.setattr("httpx.AsyncHTTPTransport.handle_async_request", refused)
    monkeypatch.setattr("strategy_lab.ingest.client.CoinGeckoClient.__init__", refused)


@pytest.fixture
def flow_client(api_client: TestClient, settings: Settings) -> TestClient:
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        for pool_id in (POOL, POOL + "-second"):
            cache.upsert_pool(
                PoolMeta(pool_id=pool_id, network="solana", address=pool_id, base_symbol="SYN")
            )
            cache.upsert_candles(pool_id, Timeframe.M15, trending_bars())
    finally:
        connection.close()
    return api_client


def body(*, portfolio: bool = False) -> dict[str, Any]:
    return {
        "strategy": json.loads(simple_strategy().canonical()),
        "pool_ids": [POOL, POOL + "-second"] if portfolio else [POOL],
        "direction": "long",
        "leverage": 1,
        "margin_mode": "cross",
    }


def mutation_headers(client: TestClient, settings: Settings) -> dict[str, str]:
    session = client.get("/api/strategies/session", headers={"origin": settings.web_origin})
    assert session.status_code == 200, session.text
    return {"origin": settings.web_origin, "x-strategy-csrf": session.json()["csrf_token"]}


def create(client: TestClient, settings: Settings, *, portfolio: bool = False) -> str:
    response = client.post(
        "/api/runs", json=body(portfolio=portfolio), headers=mutation_headers(client, settings)
    )
    assert response.status_code == 200, response.text
    return str(response.json()["run_id"])


@pytest.mark.parametrize("portfolio", [False, True])
def test_new_signed_in_run_has_an_exact_recorded_replay(
    flow_client: TestClient, settings: Settings, portfolio: bool
) -> None:
    # given
    owner = signed_in_client(flow_client)
    # when
    run_id = create(flow_client, settings, portfolio=portfolio)
    detail = flow_client.get(f"/api/runs/{run_id}").json()
    descriptor_response = flow_client.get(f"/api/runs/{run_id}/replay/v1")
    assert descriptor_response.status_code == 200, descriptor_response.text
    descriptor = descriptor_response.json()
    frames_response = flow_client.get(
        f"/api/runs/{run_id}/replay/v1/frames",
        params={"artifact_hash": descriptor["artifact_hash"]},
    )
    reproduction = flow_client.post(f"/api/runs/{run_id}/reproduce").json()
    connection = connect(settings.db_file, read_only=True)
    try:
        stored_owner = connection.execute(
            "SELECT owner FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
        calls = connection.execute("SELECT COUNT(*) FROM api_ledger").fetchone()[0]
    finally:
        connection.close()
    # then
    assert stored_owner["owner"] == owner
    assert descriptor["status"] == "ready"
    assert descriptor["trace_origin"] == "recorded"
    assert descriptor["data_origin"] == "unknown"
    assert descriptor["result_hash"] == detail["result"]["result_hash"]
    assert descriptor["final_metrics"] == detail["result"]["metrics"]
    assert frames_response.status_code == 200, frames_response.text
    page = frames_response.json()
    final_equity = detail["result"]["equity"][-1]["equity_usd"]
    assert page["frames"][-1]["account"]["equity_usd"] == final_equity
    assert reproduction["match"] is True
    assert calls == 0


def test_saved_strategy_edits_cannot_rewrite_a_runs_strategy_snapshot(
    flow_client: TestClient, settings: Settings
) -> None:
    # given
    signed_in_client(flow_client)
    headers = mutation_headers(flow_client, settings)
    original = json.loads(simple_strategy().canonical())
    saved_response = flow_client.post(
        "/api/strategies", json={"document": original}, headers=headers
    )
    saved = saved_response.json()["strategy"]
    run_id = create(flow_client, settings)
    before = flow_client.get(f"/api/runs/{run_id}/replay/v1").json()
    edited = {**original, "name": "Changed after the run"}
    # when
    changed = flow_client.patch(
        f"/api/strategies/{saved['id']}",
        json={"document": edited, "expected_revision": saved["revision"]},
        headers=headers,
    )
    after = flow_client.get(f"/api/runs/{run_id}/replay/v1").json()
    detail = flow_client.get(f"/api/runs/{run_id}").json()
    # then
    assert changed.status_code == 200, changed.text
    assert before == after
    assert after["strategy"] == original
    assert json.loads(detail["manifest"]["strategy"]) == original


@pytest.mark.parametrize("visitor", ["signed_out", "different_wallet"])
def test_new_private_replay_is_not_readable_by_another_visitor(
    flow_client: TestClient, settings: Settings, visitor: str
) -> None:
    # given
    signed_in_client(flow_client)
    run_id = create(flow_client, settings)
    descriptor = flow_client.get(f"/api/runs/{run_id}/replay/v1").json()
    flow_client.cookies.clear()
    if visitor == "different_wallet":
        signed_in_client(flow_client)
    # when
    info = flow_client.get(f"/api/runs/{run_id}/replay/v1")
    chunk = flow_client.get(
        f"/api/runs/{run_id}/replay/v1/frames",
        params={"artifact_hash": descriptor["artifact_hash"]},
    )
    # then
    assert (info.status_code, chunk.status_code) == (404, 404)


@pytest.mark.parametrize(
    "guard", ["missing_origin", "wrong_origin", "missing_csrf", "wrong_csrf", "cross_site"]
)
def test_cookie_owned_run_creation_requires_the_existing_origin_and_csrf_guard(
    flow_client: TestClient, settings: Settings, guard: str
) -> None:
    # given
    signed_in_client(flow_client)
    headers = mutation_headers(flow_client, settings)
    if guard == "missing_origin":
        del headers["origin"]
    elif guard == "wrong_origin":
        headers["origin"] = "https://untrusted.example"
    elif guard == "missing_csrf":
        del headers["x-strategy-csrf"]
    elif guard == "wrong_csrf":
        headers["x-strategy-csrf"] = "not-the-session-token"
    else:
        headers["sec-fetch-site"] = "cross-site"
    # when
    response = flow_client.post("/api/runs", json=body(), headers=headers)
    connection = connect(settings.db_file, read_only=True)
    try:
        runs = connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    finally:
        connection.close()
    # then
    assert response.status_code == 403, response.text
    assert runs == 0


def test_guest_can_read_their_recorded_replay_without_publishing_it(
    flow_client: TestClient, settings: Settings
) -> None:
    # given
    run_id = create(flow_client, settings)
    # when
    response = flow_client.get(f"/api/runs/{run_id}/replay/v1")
    descriptor = response.json()
    chunk = flow_client.get(
        f"/api/runs/{run_id}/replay/v1/frames",
        params={"artifact_hash": descriptor["artifact_hash"]},
    )
    # then
    assert (
        response.status_code,
        descriptor["status"],
        chunk.status_code,
        response.headers["x-replay-access"],
    ) == (200, "ready", 200, "private")


def test_rest_coverage_alone_never_labels_synthetic_cache_rows_as_coingecko(
    flow_client: TestClient, settings: Settings
) -> None:
    # given
    signed_in_client(flow_client)
    connection = connect(settings.db_file)
    try:
        CandleCache(connection).record_fetch(
            POOL, Timeframe.M15, Interval(0, 20 * 900), rows=20, source="rest"
        )
    finally:
        connection.close()
    # when
    run_id = create(flow_client, settings)
    descriptor = flow_client.get(f"/api/runs/{run_id}/replay/v1").json()
    # then
    assert descriptor["data_origin"] == "unknown"


@pytest.mark.parametrize("visitor", ["different_guest", "signed_out", "expired", "invalid"])
def test_guest_run_and_replay_refuse_other_or_expired_sessions(
    flow_client: TestClient,
    settings: Settings,
    visitor: str,
) -> None:
    # given
    from strategy_lab.api.run_access import GUEST_COOKIE_NAME

    run_id = create(flow_client, settings)
    descriptor = flow_client.get(f"/api/runs/{run_id}/replay/v1").json()
    if visitor == "expired":
        connection = connect(settings.db_file)
        try:
            connection.execute("UPDATE strategy_guest_sessions SET expires_at = 1")
        finally:
            connection.close()
    else:
        flow_client.cookies.clear()
        if visitor == "different_guest":
            mutation_headers(flow_client, settings)
        elif visitor == "invalid":
            flow_client.cookies.set(GUEST_COOKIE_NAME, "synthetic-invalid-guest")
    # when
    responses = [
        flow_client.get(f"/api/runs/{run_id}{suffix}")
        for suffix in (
            "",
            "/replay/v1",
            "/replay/v1/frames?artifact_hash=" + descriptor["artifact_hash"],
        )
    ]
    listing = flow_client.get("/api/runs").json()
    # then
    assert (
        [response.status_code for response in responses],
        run_id in {row["id"] for row in listing["runs"]},
    ) == ([404, 404, 404], False)


@pytest.mark.parametrize("guard", ["missing_origin", "wrong_csrf", "missing_csrf", "cross_site"])
def test_guest_run_creation_needs_origin_and_csrf(
    flow_client: TestClient,
    settings: Settings,
    guard: str,
) -> None:
    # given
    headers = mutation_headers(flow_client, settings)
    if guard == "missing_origin":
        del headers["origin"]
    elif guard == "missing_csrf":
        del headers["x-strategy-csrf"]
    elif guard == "wrong_csrf":
        headers["x-strategy-csrf"] = "synthetic-wrong-csrf"
    else:
        headers["sec-fetch-site"] = "cross-site"
    # when
    response = flow_client.post("/api/runs", json=body(), headers=headers)
    # then
    assert response.status_code == 403


def test_guest_can_read_list_export_and_reproduce_their_private_run(
    flow_client: TestClient,
    settings: Settings,
) -> None:
    # given
    run_id = create(flow_client, settings)
    # when
    detail = flow_client.get(f"/api/runs/{run_id}")
    listing = flow_client.get("/api/runs").json()
    exported = flow_client.get(f"/api/runs/{run_id}/export?format=json")
    reproduced = flow_client.post(f"/api/runs/{run_id}/reproduce").json()
    # then
    assert (
        detail.status_code,
        run_id in {row["id"] for row in listing["runs"]},
        exported.status_code,
        reproduced["match"],
    ) == (200, True, 200, True)


@pytest.mark.parametrize(
    "extra", [{"owner": "another-wallet"}, {"data_origin": "coingecko"}, {"candles": []}]
)
def test_caller_cannot_supply_ownership_provenance_or_raw_candles(
    flow_client: TestClient, extra: dict[str, object]
) -> None:
    # given / when
    response = flow_client.post("/api/runs", json={**body(), **extra})
    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


RUN_READ_SUFFIXES = (
    "",
    "/status",
    "/trades",
    "/equity",
    "/intents",
    "/risk-events",
    "/export?format=json",
    "/export?format=csv",
    "/export/equity",
    "/reproduce",
)


@pytest.mark.parametrize("visitor", ["signed_out", "different_wallet"])
def test_all_owned_run_reads_and_reproduction_refuse_other_visitors_before_loading(
    flow_client: TestClient,
    settings: Settings,
    visitor: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    signed_in_client(flow_client)
    run_id = create(flow_client, settings)
    flow_client.cookies.clear()
    if visitor == "different_wallet":
        signed_in_client(flow_client)

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("Private run data was loaded or reproduced before authorisation")

    monkeypatch.setattr("strategy_lab.engine.runstore.RunStore.get", forbidden)
    monkeypatch.setattr("strategy_lab.api.runs.reproduce_run", forbidden)
    # when
    responses = [flow_client.get(f"/api/runs/{run_id}{suffix}") for suffix in RUN_READ_SUFFIXES]
    responses.append(flow_client.post(f"/api/runs/{run_id}/reproduce"))
    listing = flow_client.get("/api/runs").json()
    # then
    assert all(response.status_code == 404 for response in responses)
    assert all(
        response.json()["error"]["message"] == "No accessible run was found."
        for response in responses
    )
    assert run_id not in {row["id"] for row in listing["runs"]}


def test_owner_can_read_list_export_and_reproduce_their_run(
    flow_client: TestClient, settings: Settings
) -> None:
    # given
    signed_in_client(flow_client)
    run_id = create(flow_client, settings)
    # when
    responses = [flow_client.get(f"/api/runs/{run_id}{suffix}") for suffix in RUN_READ_SUFFIXES]
    reproduced = flow_client.post(f"/api/runs/{run_id}/reproduce")
    listing = flow_client.get("/api/runs").json()
    # then
    assert all(response.status_code == 200 for response in responses)
    assert reproduced.json()["match"] is True
    assert run_id in {row["id"] for row in listing["runs"]}


@pytest.mark.parametrize("public_kind", ["legacy_unowned", "approved_demo"])
def test_only_unowned_legacy_or_explicit_demo_runs_remain_public(
    flow_client: TestClient,
    settings: Settings,
    public_kind: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    if public_kind == "approved_demo":
        signed_in_client(flow_client)
    run_id = (
        create(flow_client, settings)
        if public_kind == "approved_demo"
        else flow_client.post("/api/runs", json=body()).json()["run_id"]
    )
    if public_kind == "approved_demo":
        monkeypatch.setattr(settings, "replay_public_run_ids", (run_id,))
    flow_client.cookies.clear()
    # when
    responses = [flow_client.get(f"/api/runs/{run_id}{suffix}") for suffix in RUN_READ_SUFFIXES]
    reproduced = flow_client.post(f"/api/runs/{run_id}/reproduce")
    listing = flow_client.get("/api/runs").json()
    # then
    assert all(response.status_code == 200 for response in responses)
    assert reproduced.json()["match"] is True
    assert run_id in {row["id"] for row in listing["runs"]}


def test_private_rows_are_filtered_in_sql_before_pagination(
    flow_client: TestClient, settings: Settings
) -> None:
    # given
    public_id = flow_client.post("/api/runs", json=body()).json()["run_id"]
    signed_in_client(flow_client)
    create(flow_client, settings)
    connection = connect(settings.db_file)
    try:
        connection.execute("UPDATE runs SET started_at = 1 WHERE id = ?", (public_id,))
    finally:
        connection.close()
    flow_client.cookies.clear()
    # when
    page = flow_client.get("/api/runs?limit=1").json()
    # then
    assert [row["id"] for row in page["runs"]] == [public_id]


@pytest.mark.parametrize(
    "column,value",
    [
        ("o", 0),
        ("c", -1),
        ("h", 1),
        ("l", 100),
        ("v", -1),
        ("v", float("inf")),
        ("c", "malformed"),
        ("ts", 0.5),
        ("flags", 0.5),
        ("flags", -1),
        ("ts", -900),
        ("ts", 1),
        ("ts", "forming"),
    ],
)
def test_malformed_or_unsettled_raw_cache_rows_never_create_a_run(
    flow_client: TestClient, settings: Settings, column: str, value: object
) -> None:
    # given
    if value == "forming":
        value = int(time.time()) // 900 * 900
    assert column in {"o", "c", "h", "l", "v", "ts", "flags"}
    connection = connect(settings.db_file)
    try:
        connection.execute(
            f"UPDATE candles SET {column} = ? WHERE pool_id = ? AND ts = 0",  # noqa: S608 - allowlisted test column
            (value, POOL),
        )
    finally:
        connection.close()
    # when
    response = flow_client.post("/api/runs", json=body())
    connection = connect(settings.db_file, read_only=True)
    try:
        runs = connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    finally:
        connection.close()
    # then
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "invalid_cached_candles"
    assert runs == 0
