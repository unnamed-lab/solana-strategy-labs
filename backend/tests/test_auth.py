"""Sign In With Solana: the happy path and the five ways it must refuse.

Each rejection is its own test because each one is a different attack: a message
the server never issued, an expired nonce, a redeemed one, a signature over
different bytes, and a wallet tricked into signing a transaction instead of a
login. A single "invalid input" test would let one of them regress unnoticed.
"""

from __future__ import annotations

import base64
import time
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from strategy_lab.auth.siws import SiwsError, build_message, decode_address, verify_signature

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def encode_address(raw: bytes) -> str:
    """Base58, so the tests build addresses the same way a wallet would."""
    number = int.from_bytes(raw, "big")
    digits = ""
    while number:
        number, remainder = divmod(number, 58)
        digits = _ALPHABET[remainder] + digits
    padding = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * padding + (digits or "")


def keypair() -> tuple[Ed25519PrivateKey, str]:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return private, encode_address(public)


def sign(private: Ed25519PrivateKey, message: str) -> str:
    return base64.b64encode(private.sign(message.encode("utf-8"))).decode("ascii")


def nonce_for(client: TestClient, address: str) -> dict[str, Any]:
    response = client.post("/api/auth/nonce", json={"address": address})
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def sign_in(client: TestClient, private: Ed25519PrivateKey, address: str) -> Any:
    issued = nonce_for(client, address)
    return client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(private, str(issued["message"])),
            "message": issued["message"],
        },
    )


# The happy path -----------------------------------------------------------


def test_a_wallet_that_signs_the_message_gets_a_session(api_client: TestClient) -> None:
    # given
    private, address = keypair()

    # when
    response = sign_in(api_client, private, address)

    # then
    assert response.status_code == 200, response.text
    assert response.json()["address"] == address
    assert "sslab_session" in response.cookies
    session = api_client.get("/api/auth/session").json()
    assert session["address"] == address


def test_the_message_names_the_domain_and_expires(api_client: TestClient) -> None:
    # given
    _private, address = keypair()

    # when
    issued = nonce_for(api_client, address)

    # then
    message = str(issued["message"])
    assert message.startswith("localhost:3000 wants you to sign in with your Solana account:")
    assert f"Nonce: {issued['nonce']}" in message
    assert int(issued["expires_at"]) > int(time.time())


def test_signing_out_clears_the_session(api_client: TestClient) -> None:
    # given
    private, address = keypair()
    sign_in(api_client, private, address)

    # when
    api_client.delete("/api/auth/session")

    # then
    assert api_client.get("/api/auth/session").json()["address"] is None


def test_no_session_is_an_empty_answer_not_an_error(api_client: TestClient) -> None:
    # given
    # when
    response = api_client.get("/api/auth/session")

    # then
    assert response.status_code == 200
    assert response.json() == {"address": None, "expires_at": None}


# The five refusals --------------------------------------------------------


def test_a_message_the_server_never_issued_is_refused(api_client: TestClient) -> None:
    # given
    private, address = keypair()
    invented = build_message(
        domain="localhost:3000",
        address=address,
        nonce="invented-nonce",
        issued_at=int(time.time()),
        expires_at=int(time.time()) + 300,
        uri="http://localhost:3000",
    )

    # when
    response = api_client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(private, invented.text),
            "message": invented.text,
        },
    )

    # then
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "sign_in_refused"


def test_a_message_with_another_domain_is_refused(api_client: TestClient) -> None:
    # given
    private, address = keypair()
    issued = nonce_for(api_client, address)
    tampered = str(issued["message"]).replace("localhost:3000", "evil.example", 1)

    # when
    response = api_client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(private, tampered),
            "message": tampered,
        },
    )

    # then
    assert response.status_code == 401


def test_an_expired_nonce_is_refused(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    private, address = keypair()
    issued = nonce_for(api_client, address)
    later = int(issued["expires_at"]) + 60
    monkeypatch.setattr("strategy_lab.api.auth._now", lambda: later)

    # when
    response = api_client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(private, str(issued["message"])),
            "message": issued["message"],
        },
    )

    # then
    assert response.status_code == 401
    assert "expired" in response.json()["error"]["message"].lower()


def test_a_replayed_signature_is_refused(api_client: TestClient) -> None:
    # given
    private, address = keypair()
    issued = nonce_for(api_client, address)
    payload = {
        "address": address,
        "signature": sign(private, str(issued["message"])),
        "message": issued["message"],
    }
    first = api_client.post("/api/auth/verify", json=payload)

    # when
    second = api_client.post("/api/auth/verify", json=payload)

    # then
    assert first.status_code == 200
    assert second.status_code == 401
    assert "already used" in second.json()["error"]["message"].lower()


def test_a_tampered_signature_is_refused(api_client: TestClient) -> None:
    # given
    _private, address = keypair()
    other, _ = keypair()
    issued = nonce_for(api_client, address)

    # when
    response = api_client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(other, str(issued["message"])),
            "message": issued["message"],
        },
    )

    # then
    assert response.status_code == 401
    assert "does not match" in response.json()["error"]["message"]


def test_a_serialised_transaction_is_refused_before_it_is_signed() -> None:
    # given
    private, address = keypair()
    blob = base64.b64encode(b"\x01" * 400).decode("ascii")

    # when
    with pytest.raises(SiwsError) as caught:
        verify_signature(address=address, message=blob, signature=sign(private, blob))

    # then
    assert "serialised transaction" in str(caught.value)


def test_a_bad_address_is_refused_at_the_nonce(api_client: TestClient) -> None:
    # given
    # when
    # 32 characters, and every one of the four is excluded from base58
    response = api_client.post("/api/auth/nonce", json={"address": "0OIl" * 8})

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_address"


# The primitives -----------------------------------------------------------


def test_base58_round_trips_a_32_byte_key() -> None:
    # given
    _private, address = keypair()

    # when
    decoded = decode_address(address)

    # then
    assert len(decoded) == 32
    assert encode_address(decoded) == address


def test_a_signature_over_other_bytes_does_not_verify() -> None:
    # given
    private, address = keypair()
    message = "hello"

    # when
    with pytest.raises(SiwsError):
        verify_signature(address=address, message="goodbye", signature=sign(private, message))

    # then
    assert sign(private, message)
