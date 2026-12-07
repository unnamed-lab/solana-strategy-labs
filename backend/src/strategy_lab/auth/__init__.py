"""Sign In With Solana: nonces, signature verification and session tokens.

The server issues the message, stores it, and accepts only the bytes it issued.
A wallet signs text a user can read; nothing here can sign, and no private key,
seed phrase or transaction ever reaches this package.

Simulation only still holds: signing in proves an address, and grants nothing
beyond the ability to save a strategy and anchor a result you already ran.
"""

from strategy_lab.auth.service import (
    AuthError,
    issue_nonce,
    session_account,
    sign_out,
    verify_sign_in,
)
from strategy_lab.auth.siws import SiwsError, SiwsMessage, build_message, decode_address
from strategy_lab.auth.store import (
    NONCE_TTL_SECONDS,
    SESSION_TTL_SECONDS,
    Account,
    AuthStore,
    IssuedNonce,
)

__all__ = [
    "NONCE_TTL_SECONDS",
    "SESSION_TTL_SECONDS",
    "Account",
    "AuthError",
    "AuthStore",
    "IssuedNonce",
    "SiwsError",
    "SiwsMessage",
    "build_message",
    "decode_address",
    "issue_nonce",
    "session_account",
    "sign_out",
    "verify_sign_in",
]
