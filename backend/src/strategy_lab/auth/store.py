"""Nonces and sessions, in SQLite, with the smallest surface that is safe.

A nonce is single use: the row is marked used in the same transaction that
creates the session, so a replayed signature finds nothing to redeem. A session
is a random token whose sha256 is stored, so a database read cannot be turned
into a signed-in browser.

Neither table holds a key, a seed phrase or a signature.
"""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from strategy_lab.auth.siws import SiwsMessage, build_message, nonce_token

__all__ = ["NONCE_TTL_SECONDS", "SESSION_TTL_SECONDS", "Account", "AuthStore", "IssuedNonce"]

NONCE_TTL_SECONDS = 5 * 60
SESSION_TTL_SECONDS = 7 * 86_400
_COOKIE_TOKEN_BYTES = 32


@dataclass(frozen=True, slots=True)
class IssuedNonce:
    message: SiwsMessage
    expires_at: int


@dataclass(frozen=True, slots=True)
class Account:
    address: str
    expires_at: int


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    # Nonces ----------------------------------------------------------------

    def issue(self, *, address: str, domain: str, uri: str, now: int) -> IssuedNonce:
        nonce = nonce_token()
        message = build_message(
            domain=domain,
            address=address,
            nonce=nonce,
            issued_at=now,
            expires_at=now + NONCE_TTL_SECONDS,
            uri=uri,
        )
        self._db.execute(
            """
            INSERT INTO auth_nonces (nonce, address, message, issued_at, expires_at, used_at)
            VALUES (?, ?, ?, ?, ?, NULL)
            """,
            (nonce, address, message.text, now, message.expires_at),
        )
        return IssuedNonce(message=message, expires_at=message.expires_at)

    def consume(self, *, address: str, message: str, now: int) -> tuple[str, int] | None:
        """Redeem a nonce once. Returns the address and the session expiry, or None.

        The row is selected and marked used in one statement, so two concurrent
        verifications of the same signature cannot both succeed.
        """
        row = self._db.execute(
            """
            SELECT nonce, address, expires_at, used_at
            FROM auth_nonces WHERE message = ?
            """,
            (message,),
        ).fetchone()
        if row is None:
            return None
        if str(row["address"]) != address:
            return None
        if row["used_at"] is not None:
            return None
        if int(row["expires_at"]) <= now:
            return None
        updated = self._db.execute(
            "UPDATE auth_nonces SET used_at = ? WHERE nonce = ? AND used_at IS NULL",
            (now, str(row["nonce"])),
        )
        if updated.rowcount != 1:
            return None
        return address, now + SESSION_TTL_SECONDS

    def purge(self, *, now: int) -> int:
        """Drop nonces that can no longer be redeemed. Cheap, run on issue."""
        deleted = self._db.execute(
            "DELETE FROM auth_nonces WHERE expires_at <= ? OR used_at IS NOT NULL",
            (now,),
        ).rowcount
        return int(deleted)

    # Sessions --------------------------------------------------------------

    def create_session(self, *, address: str, now: int, expires_at: int) -> str:
        token = secrets.token_urlsafe(_COOKIE_TOKEN_BYTES)
        self._db.execute(
            "INSERT INTO accounts(address,created_at) VALUES (?,?) ON CONFLICT DO NOTHING",
            (address, now),
        )
        self._db.execute(
            "INSERT INTO auth_sessions (token_hash, address, created_at, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (_hash_token(token), address, now, expires_at),
        )
        return token

    def session(self, token: str, *, now: int) -> Account | None:
        if not token:
            return None
        row = self._db.execute(
            "SELECT address, expires_at FROM auth_sessions WHERE token_hash = ?",
            (_hash_token(token),),
        ).fetchone()
        if row is None:
            return None
        expires_at = int(row["expires_at"])
        if expires_at <= now:
            return None
        return Account(address=str(row["address"]), expires_at=expires_at)

    def end_session(self, token: str) -> None:
        self._db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_hash_token(token),))

    # One transaction -------------------------------------------------------

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Place the nonce burn and the session insert in one unit of work."""
        self._db.execute("BEGIN")
        try:
            yield
        except Exception:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")
