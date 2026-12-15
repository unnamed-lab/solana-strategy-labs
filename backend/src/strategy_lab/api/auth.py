"""The three sign-in routes, and the cookie the rest of the API reads.

The session token lives in an httpOnly, SameSite=Lax cookie, so browser code
cannot read it and a cross-site form cannot spend it. Only the sha256 of the
token is stored, so a database leak is not a set of live sessions.

Signing in grants an address, nothing else. No route that moves value exists, and
the only writes it unlocks are the ones that belong to that address.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.auth import (
    Account,
    AuthError,
    AuthStore,
    issue_nonce,
    session_account,
    sign_out,
)
from strategy_lab.auth.service import verify_sign_in

__all__ = ["COOKIE_NAME", "router", "signed_in"]

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE_NAME = "sslab_session"


def _now() -> int:
    return int(time.time())


class NonceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    address: str = Field(min_length=32, max_length=44)


class VerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    address: str = Field(min_length=32, max_length=44)
    signature: str = Field(min_length=1)
    message: str = Field(min_length=1)


@router.post("/nonce")
def request_nonce(
    body: NonceRequest,
    settings: SettingsDep,
    connection: ConnectionDep,
) -> dict[str, Any]:
    """Issue a message worth signing. Five minutes, single use, one address."""
    auth = AuthStore(connection)
    try:
        issued = issue_nonce(
            auth,
            address=body.address,
            domain=settings.siws_domain,
            uri=settings.web_origin,
            now=_now(),
        )
    except AuthError as exc:
        raise ApiError(
            422,
            "invalid_address",
            str(exc),
            [{"path": "address", "message": str(exc)}],
        ) from exc
    return {
        "nonce": issued.message.nonce,
        "message": issued.message.text,
        "expires_at": issued.expires_at,
    }


@router.post("/verify")
def verify(
    body: VerifyRequest,
    settings: SettingsDep,
    connection: ConnectionDep,
    response: Response,
) -> dict[str, Any]:
    """Redeem the signature for a session cookie."""
    auth = AuthStore(connection)
    try:
        token, expires_at = verify_sign_in(
            auth,
            address=body.address,
            message=body.message,
            signature=body.signature,
            now=_now(),
        )
    except AuthError as exc:
        raise ApiError(401, "sign_in_refused", str(exc)) from exc
    _set_cookie(response, token=token, expires_at=expires_at, secure=_secure(settings))
    return {"address": body.address, "expires_at": expires_at}


@router.get("/session")
def read_session(
    request: Request,
    connection: ConnectionDep,
) -> dict[str, Any]:
    account = _account(request, connection)
    return {
        "address": None if account is None else account.address,
        "expires_at": None if account is None else account.expires_at,
    }


@router.get("/access")
def access(request: Request, connection: ConnectionDep, settings: SettingsDep) -> dict[str, Any]:
    account = _account(request, connection)
    now = _now()
    tier, daily, used = "guest", 0, 0
    if account:
        grant = connection.execute(
            "SELECT 1 FROM judge_grants WHERE address=? AND expires_at>?", (account.address, now)
        ).fetchone()
        tier = "judge" if grant else "free"
        daily = settings.backtest_judge_daily if grant else settings.backtest_free_daily
        used = connection.execute(
            "SELECT COUNT(*) FROM backtest_jobs WHERE owner=? AND started_at>=?",
            (account.address, now - now % 86400),
        ).fetchone()[0]
    sample = next(
        (
            run_id
            for run_id in settings.replay_public_run_ids
            if connection.execute(
                "SELECT 1 FROM runs JOIN replay_artifacts ON runs.id=replay_artifacts.run_id "
                "WHERE runs.id=? AND status='complete'",
                (run_id,),
            ).fetchone()
        ),
        None,
    )
    return {
        "tier": tier,
        "daily": daily,
        "used": used,
        "sample": sample,
        "address": account.address if account else None,
        "max_candles": settings.backtest_max_candles,
    }


@router.delete("/session")
def end_session(
    request: Request, connection: ConnectionDep, response: Response, settings: SettingsDep
) -> dict[str, Any]:
    if settings.restricted and _account(request, connection):
        from strategy_lab.api.strategies import _mutation_guard

        _mutation_guard(request, connection, settings, request.headers.get("x-strategy-csrf"))
    sign_out(AuthStore(connection), request.cookies.get(COOKIE_NAME))
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"address": None, "expires_at": None}


def _account(request: Request, connection: ConnectionDep) -> Account | None:
    return session_account(AuthStore(connection), request.cookies.get(COOKIE_NAME), now=_now())


def _set_cookie(response: Response, *, token: str, expires_at: int, secure: bool) -> None:
    max_age = max(0, expires_at - _now())
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def _secure(settings: SettingsDep) -> bool:
    return settings.web_origin.startswith("https://")


def signed_in(request: Request, connection: ConnectionDep) -> str | None:
    """The address on the cookie, or None. A route decides what None means."""
    account = _account(request, connection)
    return None if account is None else account.address
