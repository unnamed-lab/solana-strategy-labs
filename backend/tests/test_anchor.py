"""Anchoring: the memo, the transaction read back, and the public proof page.

The node is faked here on purpose. A unit test that needed mainnet would fail in
CI, and the thing worth testing is not Solana's RPC but this code's promises: the
memo is deterministic, only a matching memo confirms, a tampered result stops
matching, and the verify page never needs a signature from the user.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from helpers import keypair, signed_in_client
from strategy_lab.anchor import MEMO_PROGRAM_ID, MemoError, build_memo, parse_memo
from strategy_lab.config import Settings
from strategy_lab.store import connect

RPC_URL = "https://rpc.example.test"
SIGNATURE = "5" * 88
# Captured before any test monkeypatches the module attribute, so a test that
# installs a transport twice still wraps the real client rather than the first
# fake one.
_REAL_ASYNC_CLIENT = httpx.AsyncClient


def rpc_responder(
    monkeypatch: pytest.MonkeyPatch, memo: str | None, *, payer: str
) -> list[dict[str, Any]]:
    """Answer getTransaction with one memo instruction, and record the calls."""
    calls: list[dict[str, Any]] = []
    instruction = (
        {"program": "spl-memo", "programId": MEMO_PROGRAM_ID, "parsed": memo}
        if memo is not None
        else {"program": "system", "programId": "11111111111111111111111111111111", "parsed": {}}
    )

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        calls.append(payload)
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "slot": 123,
                    "blockTime": 1_700_000_000,
                    "meta": {"err": None},
                    "transaction": {
                        "message": {
                            "accountKeys": [{"pubkey": payer, "signer": True}],
                            "instructions": [instruction],
                        }
                    },
                },
            },
        )

    transport = httpx.MockTransport(handler)

    def patched(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        return _REAL_ASYNC_CLIENT(*args, transport=transport, **kwargs)

    monkeypatch.setattr("strategy_lab.ingest.rpc.httpx.AsyncClient", patched)
    return calls


# The memo itself ----------------------------------------------------------


def test_the_memo_is_short_and_deterministic() -> None:
    # given
    run_id = "run_b9d6b54a70674c76"
    result_hash = "a" * 64

    # when
    first = build_memo(run_id=run_id, result_hash=result_hash)
    second = build_memo(run_id=run_id, result_hash=result_hash)

    # then
    assert first == second
    assert first == f"sslab:v1:run_b9d6b54a:{'a' * 32}"
    assert parse_memo(first).matches_run(run_id)
    assert parse_memo(first).matches_hash(result_hash)


def test_a_memo_from_another_app_is_refused() -> None:
    # given
    # when
    with pytest.raises(MemoError):
        parse_memo("some other app:run_123:abc")

    # then
    assert MEMO_PROGRAM_ID.startswith("MemoSq4")


def test_a_memo_with_a_bad_hash_is_refused() -> None:
    # given
    # when
    with pytest.raises(MemoError):
        parse_memo("sslab:v1:run_b9d6b54a:ZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZ")

    # then
    assert True


# The routes ---------------------------------------------------------------


def test_prepare_needs_a_signed_in_wallet(api_client: TestClient, seeded_run: str) -> None:
    # given
    # when
    response = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    )

    # then
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "signed_out"


def test_prepare_returns_the_memo_for_a_run(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None
) -> None:
    # given
    signed_in_client(api_client)

    # when
    response = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    )

    # then
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["memo_program_id"] == MEMO_PROGRAM_ID
    assert body["memo"].startswith("sslab:v1:")
    assert body["result_hash"] == body["result_hash"].lower()
    assert len(body["result_hash"]) == 64


def test_prepare_refuses_an_unknown_run(api_client: TestClient, settings_for_rpc: None) -> None:
    # given
    signed_in_client(api_client)

    # when
    response = api_client.post(
        "/api/anchor/prepare", json={"run_id": "run_missing", "cluster": "devnet"}
    )

    # then
    assert response.status_code == 404


def test_confirm_stores_a_matching_transaction(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    address = signed_in_client(api_client)
    prepared = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    ).json()
    calls = rpc_responder(monkeypatch, str(prepared["memo"]), payer=address)

    # when
    response = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # then
    assert response.status_code == 200, response.text
    assert response.json()["signature"] == SIGNATURE
    assert calls and calls[0]["method"] == "getTransaction"
    assert calls[0]["params"][0] == SIGNATURE


def test_confirm_refuses_a_transaction_with_another_memo(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    other = build_memo(run_id="run_ffffffffffffffff", result_hash="b" * 64)
    rpc_responder(monkeypatch, other, payer=signed_in_client(api_client))

    # when
    response = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # then
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "memo_mismatch"


def test_confirm_refuses_a_transaction_without_a_memo(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    rpc_responder(monkeypatch, None, payer=signed_in_client(api_client))

    # when
    response = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # then
    assert response.status_code == 409


def test_verify_is_public_and_recomputes_the_run(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    address = signed_in_client(api_client)
    prepared = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    ).json()
    rpc_responder(monkeypatch, str(prepared["memo"]), payer=address)
    api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # when
    api_client.delete("/api/auth/session")
    response = api_client.get(f"/api/anchor/verify/{SIGNATURE}?cluster=devnet")

    # then
    body = response.json()
    assert response.status_code == 200
    assert body["run_id"] == seeded_run
    assert body["match"] is True
    assert body["explorer_url"].startswith("https://explorer.solana.com/tx/")


def test_verify_reports_a_tampered_result_as_a_mismatch(
    api_client: TestClient,
    seeded_run: str,
    settings: Settings,
    settings_for_rpc: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    address = signed_in_client(api_client)
    prepared = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    ).json()
    rpc_responder(monkeypatch, str(prepared["memo"]), payer=address)
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        row = connection.execute(
            "SELECT result_json FROM runs WHERE id = ?", (seeded_run,)
        ).fetchone()
        assert row is not None
        tampered = json.loads(str(row["result_json"]))
        # the hash covers the trades, so a changed trade is what a mismatch means
        tampered["trades"][0]["pnl_usd"] = float(tampered["trades"][0]["pnl_usd"]) + 1.0
        connection.execute(
            "UPDATE runs SET result_json = ? WHERE id = ?",
            (json.dumps(tampered), seeded_run),
        )
    finally:
        connection.close()

    # when
    body = api_client.get(f"/api/anchor/verify/{SIGNATURE}?cluster=devnet").json()

    # then
    assert body["match"] is False


def test_verify_says_no_when_the_chain_has_nothing(
    api_client: TestClient, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": None})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        "strategy_lab.ingest.rpc.httpx.AsyncClient",
        lambda *a, **k: _REAL_ASYNC_CLIENT(*a, transport=transport, **k),
    )

    # when
    body = api_client.get(f"/api/anchor/verify/{SIGNATURE}?cluster=devnet").json()

    # then
    assert body["match"] is False
    assert body["run_id"] is None
    assert body["signature"] == SIGNATURE


def test_a_cluster_the_deployment_is_not_configured_for_is_refused(
    api_client: TestClient, settings_for_rpc: None
) -> None:
    # given
    # when
    response = api_client.get(f"/api/anchor/verify/{SIGNATURE}?cluster=mainnet-beta")

    # then
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "cluster_not_configured"


@pytest.mark.parametrize("action", ["verify", "confirm"])
def test_an_unconfigured_rpc_is_reported_in_the_api_error_envelope(
    api_client: TestClient,
    seeded_run: str,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
) -> None:
    # #given
    monkeypatch.setattr(settings, "solana_rpc_url", "")
    if action == "confirm":
        signed_in_client(api_client)

    # #when
    if action == "verify":
        response = api_client.get(f"/api/anchor/verify/{SIGNATURE}?cluster=devnet")
    else:
        response = api_client.post(
            "/api/anchor/confirm",
            json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
        )

    # #then
    assert {"status": response.status_code, "body": response.json()} == {
        "status": 409,
        "body": {
            "error": {
                "code": "transaction_unusable",
                "message": "no Solana RPC URL is configured",
            }
        },
    }


def test_confirm_refuses_a_transaction_paid_by_another_wallet(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An anchor is attributed to the wallet that sent it, so the payer must match."""
    # given
    signed_in_client(api_client)
    prepared = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    ).json()
    _stranger, stranger = keypair()
    rpc_responder(monkeypatch, str(prepared["memo"]), payer=stranger)

    # when
    response = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # then
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_your_transaction"


def test_a_run_is_anchored_once_per_cluster(
    api_client: TestClient, seeded_run: str, settings_for_rpc: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second caller cannot take the attribution or rewrite the timestamp."""
    # given
    first = signed_in_client(api_client)
    prepared = api_client.post(
        "/api/anchor/prepare", json={"run_id": seeded_run, "cluster": "devnet"}
    ).json()
    rpc_responder(monkeypatch, str(prepared["memo"]), payer=first)
    first_confirm = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )
    assert first_confirm.status_code == 200, first_confirm.text

    api_client.delete("/api/auth/session")
    second = signed_in_client(api_client)
    rpc_responder(monkeypatch, str(prepared["memo"]), payer=second)

    # when
    response = api_client.post(
        "/api/anchor/confirm",
        json={"run_id": seeded_run, "signature": SIGNATURE, "cluster": "devnet"},
    )

    # then
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "already_anchored"
