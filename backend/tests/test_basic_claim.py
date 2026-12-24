"""Basic-tier claim gate: verified owner post plus follow attestation."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from helpers import signed_in_client
from strategy_lab.config import Settings

GOOD_POST = "https://x.com/unnamedcodes/status/1234567890123456789"
OTHER_POST = "https://x.com/someoneelse/status/1234567890123456789"


class FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict[str, Any]:
        return self._payload


def fake_oembed(*, author_handle: str = "unnamedcodes", outage: bool = False) -> Any:
    def get(url: str, params: Any = None, timeout: Any = None, **_kwargs: Any) -> FakeResponse:
        if outage:
            raise httpx.ConnectError("offline", request=httpx.Request("GET", url))
        return FakeResponse(
            200,
            {
                "author_name": "Test Owner",
                "author_url": f"https://twitter.com/{author_handle}",
            },
        )

    return get


def claim_headers(client: TestClient) -> dict[str, str]:
    token = client.get("/api/strategies/session").json()["csrf_token"]
    return {"origin": "http://localhost:3000", "x-strategy-csrf": token}


def test_claim_without_wallet_session_is_refused(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    response = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": GOOD_POST},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "sign_in_required"


def test_wrong_author_post_is_refused(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr(
        "strategy_lab.ingest.x_post.httpx.get", fake_oembed(author_handle="someoneelse")
    )
    # when
    response = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": OTHER_POST},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "post_not_by_owner"


def test_malformed_post_url_is_refused(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    response = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": "https://example.com/unnamedcodes/status/1"},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_post_url"


def test_follow_attestation_is_required(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    response = api_client.post(
        "/api/auth/basic-claim",
        json={"post_url": GOOD_POST, "followed": False},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "follow_attestation_required"


def test_check_verifies_without_granting(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    checked = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": GOOD_POST},
        headers=claim_headers(api_client),
    )
    access = api_client.get("/api/auth/access").json()
    # then
    assert checked.status_code == 200
    assert checked.json()["verified"] is True
    assert access["tier"] == "free"


def test_happy_path_grants_basic_tier(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    claimed = api_client.post(
        "/api/auth/basic-claim",
        json={"post_url": GOOD_POST, "followed": True},
        headers=claim_headers(api_client),
    )
    access = api_client.get("/api/auth/access").json()
    # then
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["tier"] == "basic"
    assert claimed.json()["daily"] == settings.backtest_basic_daily
    assert access["tier"] == "basic"
    assert access["daily"] == settings.backtest_basic_daily
    assert access["basic_active"] is True
    assert access["restricted"] is False


def test_malformed_oembed_body_is_unavailable_not_a_crash(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)

    class BadResponse:
        status_code = 200

        def json(self) -> dict[str, Any]:
            raise ValueError("not json")

    def get(url: str, params: Any = None, timeout: Any = None, **_kwargs: Any) -> BadResponse:
        return BadResponse()

    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", get)
    # when
    response = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": GOOD_POST},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "post_verification_unavailable"


def test_verification_outage_grants_nothing(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed(outage=True))
    # when
    response = api_client.post(
        "/api/auth/basic-claim",
        json={"post_url": GOOD_POST, "followed": True},
        headers=claim_headers(api_client),
    )
    access = api_client.get("/api/auth/access").json()
    # then
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "post_verification_unavailable"
    assert access["tier"] == "free"


def test_non_object_oembed_payloads_are_unavailable(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)

    class ListResponse:
        status_code = 200

        def json(self) -> Any:
            return ["not", "an", "object"]

    def get(url: str, params: Any = None, timeout: Any = None, **_kwargs: Any) -> ListResponse:
        return ListResponse()

    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", get)
    # when
    response = api_client.post(
        "/api/auth/basic-claim/check",
        json={"post_url": GOOD_POST},
        headers=claim_headers(api_client),
    )
    # then
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "post_verification_unavailable"


def test_claim_without_csrf_is_refused(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    # when
    response = api_client.post(
        "/api/auth/basic-claim",
        json={"post_url": GOOD_POST, "followed": True},
        headers={"origin": "http://localhost:3000"},
    )
    # then
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_refused"


def test_judge_holder_daily_limit_not_lowered_by_basic_claim(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    from strategy_lab.api.access import daily_limit
    from strategy_lab.store import connect

    settings.backtest_judge_daily = 20
    settings.backtest_basic_daily = 5
    address = signed_in_client(api_client)
    monkeypatch.setattr("strategy_lab.ingest.x_post.httpx.get", fake_oembed())
    connection = connect(settings.db_file)
    try:
        connection.execute(
            "INSERT INTO judge_grants(address, expires_at) VALUES (?, ?)",
            (address, 4_102_444_800),
        )
        connection.commit()
        # when
        claimed = api_client.post(
            "/api/auth/basic-claim",
            json={"post_url": GOOD_POST, "followed": True},
            headers=claim_headers(api_client),
        )
        access = api_client.get("/api/auth/access").json()
        limit = daily_limit(connection, settings, address, now=1_800_000_000)
    finally:
        connection.close()
    # then
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["daily"] == 20
    assert access["daily"] == 20
    assert limit == 20
