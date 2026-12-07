"""Sign In With Solana: the message the server issues, and the proof it wants back.

The rule that makes this safe: the server never parses a message a client made up.
It issues the message, stores it with the nonce, and on verification requires the
submitted text to be byte-identical to the one it stored. A wallet that edits the
domain, the address or the expiry is rejected because its bytes differ, not
because a parser was lenient.

The signature is an ed25519 signature over exactly those bytes, checked against
the address as a public key. Nothing here holds a private key, and nothing here
can sign: verification only.
"""

from __future__ import annotations

import base64
import binascii
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

__all__ = [
    "SiwsError",
    "SiwsMessage",
    "build_message",
    "decode_address",
    "nonce_token",
    "verify_signature",
]

STATEMENT = "Sign in to Solana Strategy Lab. This proves you own the address; it cannot move funds."
VERSION = "1"
CHAIN_ID = "mainnet"
_TX_MIN_BYTES = 200


class SiwsError(RuntimeError):
    """A signature that cannot be accepted, with a reason a user can act on."""


@dataclass(frozen=True, slots=True)
class SiwsMessage:
    """One issued message and the fields it was built from."""

    domain: str
    address: str
    nonce: str
    issued_at: int
    expires_at: int
    text: str


def nonce_token() -> str:
    """A short, unguessable nonce. Base32 so it survives any copy-paste."""
    return base64.b32encode(secrets.token_bytes(16)).decode("ascii").rstrip("=").lower()


def _timestamp(epoch: int) -> str:
    return (
        datetime.fromtimestamp(epoch, tz=UTC)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def build_message(
    *,
    domain: str,
    address: str,
    nonce: str,
    issued_at: int,
    expires_at: int,
    uri: str,
) -> SiwsMessage:
    """The exact text a wallet displays and signs.

    The field order and labels follow the Sign In With Solana convention wallets
    already implement; a wallet that renders this message is showing the user
    something they can check against the site they are on.
    """
    if not domain or not address or not nonce:
        raise SiwsError("a sign-in message needs a domain, an address and a nonce")
    if expires_at <= issued_at:
        raise SiwsError("a sign-in message must expire after it is issued")
    text = "\n".join(
        [
            f"{domain} wants you to sign in with your Solana account:",
            address,
            "",
            STATEMENT,
            "",
            f"URI: {uri}",
            f"Version: {VERSION}",
            f"Chain ID: {CHAIN_ID}",
            f"Nonce: {nonce}",
            f"Issued At: {_timestamp(issued_at)}",
            f"Expiration Time: {_timestamp(expires_at)}",
        ]
    )
    return SiwsMessage(
        domain=domain,
        address=address,
        nonce=nonce,
        issued_at=issued_at,
        expires_at=expires_at,
        text=text,
    )


_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_INDEX = {character: index for index, character in enumerate(_B58_ALPHABET)}


def decode_address(address: str) -> bytes:
    """Base58 to bytes. An address that is not 32 bytes is not a Solana key."""
    if not address:
        raise SiwsError("the address is empty")
    total = 0
    for character in address:
        try:
            total = total * 58 + _B58_INDEX[character]
        except KeyError as exc:
            raise SiwsError("the address is not base58") from exc
    length = (total.bit_length() + 7) // 8
    decoded = total.to_bytes(length, "big") if length else b""
    padding = len(address) - len(address.lstrip("1"))
    decoded = b"\x00" * padding + decoded
    if len(decoded) != 32:
        raise SiwsError(f"a Solana address is 32 bytes, and this one is {len(decoded)}")
    return decoded


def verify_signature(*, address: str, message: str, signature: str) -> None:
    """Raise `SiwsError` unless the signature is the address's over this message."""
    if _looks_like_a_transaction(message):
        raise SiwsError(
            "the message is a serialised transaction, not a sign-in message. "
            "This app only ever asks you to sign a text message."
        )
    try:
        raw_signature = base64.b64decode(signature, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SiwsError("the signature is not base64") from exc
    if len(raw_signature) != 64:
        raise SiwsError(f"an ed25519 signature is 64 bytes, and this one is {len(raw_signature)}")
    public_key = Ed25519PublicKey.from_public_bytes(decode_address(address))
    try:
        public_key.verify(raw_signature, message.encode("utf-8"))
    except InvalidSignature as exc:
        raise SiwsError(
            "the signature does not match this address and this message. "
            "Sign again with the wallet that owns the address."
        ) from exc


def _looks_like_a_transaction(message: str) -> bool:
    """A base64 blob big enough to be a transaction, rather than readable text.

    The sign-in message is a sentence a user reads. Anything that decodes as a
    large binary payload is refused before the signature is even checked, so a
    compromised page cannot get a transaction signed under the guise of a login.
    """
    compact = "".join(message.split())
    if " " in message or "\n" in message:
        return False
    try:
        decoded = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError):
        return False
    return len(decoded) >= _TX_MIN_BYTES
