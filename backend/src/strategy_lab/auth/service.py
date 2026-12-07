"""The four steps of a sign-in, without a framework in sight.

Issue a message, check the signature over exactly that message, burn the nonce,
hand back a session token. Each step is one function so the routes stay a thin
translation of HTTP into these calls, and so a test can drive the whole sequence
without a browser or a wallet process.
"""

from __future__ import annotations

from strategy_lab.auth.siws import SiwsError, decode_address, verify_signature
from strategy_lab.auth.store import Account, AuthStore, IssuedNonce

__all__ = ["AuthError", "issue_nonce", "session_account", "sign_out", "verify_sign_in"]


class AuthError(RuntimeError):
    """A sign-in the server refuses, in words a user can act on."""


def issue_nonce(auth: AuthStore, *, address: str, domain: str, uri: str, now: int) -> IssuedNonce:
    """Validate the address before storing anything about it."""
    try:
        decode_address(address)
    except SiwsError as exc:
        raise AuthError(f"That is not a Solana address: {exc}") from exc
    auth.purge(now=now)
    return auth.issue(address=address, domain=domain, uri=uri, now=now)


def verify_sign_in(
    auth: AuthStore,
    *,
    address: str,
    message: str,
    signature: str,
    now: int,
) -> tuple[str, int]:
    """Redeem a nonce for a session token, or say why not.

    The order matters: the message must be one this server issued, the nonce must
    be redeemable, and only then is the signature checked. A cheap rejection comes
    before an expensive one, and no branch creates a session for a request that
    failed earlier.
    """
    try:
        decode_address(address)
    except SiwsError as exc:
        raise AuthError(f"That is not a Solana address: {exc}") from exc

    with auth.transaction():
        consumed = auth.consume(address=address, message=message, now=now)
        if consumed is None:
            raise AuthError(
                "This sign-in message is unknown, already used or expired. "
                "Start the sign-in again to get a fresh one."
            )
        try:
            verify_signature(address=address, message=message, signature=signature)
        except SiwsError as exc:
            raise AuthError(str(exc)) from exc
        session_address, expires_at = consumed
        token = auth.create_session(address=session_address, now=now, expires_at=expires_at)
    return token, expires_at


def session_account(auth: AuthStore, token: str | None, *, now: int) -> Account | None:
    return None if not token else auth.session(token, now=now)


def sign_out(auth: AuthStore, token: str | None) -> None:
    if token:
        auth.end_session(token)
