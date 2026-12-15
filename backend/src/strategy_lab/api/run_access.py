"""Read-only run identities shared by results and replay authorisation."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

from fastapi import Request

from strategy_lab.api.auth import COOKIE_NAME, JUDGE_OWNER, judge_identity
from strategy_lab.auth.store import AuthStore
from strategy_lab.config import Settings
from strategy_lab.strategy.saved import token_hash

GUEST_COOKIE_NAME = "sslab_strategy_guest"

__all__ = ["GUEST_COOKIE_NAME", "JUDGE_OWNER", "RunIdentity", "run_identity"]


@dataclass(frozen=True)
class RunIdentity:
    owner: str
    expires_at: int


def run_identity(
    request: Request, connection: sqlite3.Connection, settings: Settings | None = None
) -> RunIdentity | None:
    now = int(time.time())
    account = AuthStore(connection).session(request.cookies.get(COOKIE_NAME, ""), now=now)
    if account is not None:
        return RunIdentity(account.address, account.expires_at)
    if settings is not None:
        judge_expiry = judge_identity(request, settings)
        if judge_expiry is not None:
            return RunIdentity(JUDGE_OWNER, judge_expiry)
    token = request.cookies.get(GUEST_COOKIE_NAME)
    if not token:
        return None
    digest = token_hash(token)
    row = connection.execute(
        "SELECT expires_at FROM strategy_guest_sessions WHERE token_hash = ? AND expires_at > ?",
        (digest, now),
    ).fetchone()
    return None if row is None else RunIdentity(f"guest:{digest}", int(row["expires_at"]))
