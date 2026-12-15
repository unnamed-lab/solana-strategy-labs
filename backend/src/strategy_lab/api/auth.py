"""The three sign-in routes, and the cookie the rest of the API reads.

The session token lives in an httpOnly, SameSite=Lax cookie, so browser code
cannot read it and a cross-site form cannot spend it. Only the sha256 of the
token is stored, so a database leak is not a set of live sessions.

Signing in grants an address, nothing else. No route that moves value exists, and
the only writes it unlocks are the ones that belong to that address.
"""

from __future__ import annotations

import hashlib
import hmac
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
from strategy_lab.config import Settings

__all__ = [
    "COOKIE_NAME",
    "JUDGE_COOKIE_NAME",
    "JUDGE_OWNER",
    "judge_csrf",
    "judge_identity",
    "router",
    "signed_in",
]

router = APIRouter(prefix="/api/auth", tags=["auth"])

COOKIE_NAME = "sslab_session"
JUDGE_COOKIE_NAME = "sslab_judge"
JUDGE_OWNER = "judge:shared"
JUDGE_TTL_SECONDS = 7 * 86_400


def _judge_key(settings: Settings) -> bytes | None:
    code = settings.judge_access_code
    if code is None or not code.get_secret_value().strip():
        return None
    return hashlib.sha256(f"strategy-lab-judge:{code.get_secret_value()}".encode()).digest()


def _judge_mac(key: bytes, message: str) -> str:
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


def mint_judge_token(settings: Settings, *, now: int) -> str | None:
    key = _judge_key(settings)
    if key is None:
        return None
    expires_at = now + JUDGE_TTL_SECONDS
    return f"{expires_at}.{_judge_mac(key, f'judge:{expires_at}')}"


def judge_identity(request: Request, settings: Settings) -> int | None:
    """Expiry of a valid judge cookie, or None. Stateless: the MAC is the proof."""
    key = _judge_key(settings)
    raw = request.cookies.get(JUDGE_COOKIE_NAME, "")
    if key is None or "." not in raw:
        return None
    expires_text, separator, mac = raw.partition(".")
    if not separator or not expires_text.isdigit():
        return None
    expires_at = int(expires_text)
    if expires_at <= _now() or not hmac.compare_digest(mac, _judge_mac(key, f"judge:{expires_at}")):
        return None
    return expires_at


def judge_csrf(settings: Settings, cookie_value: str) -> str | None:
    key = _judge_key(settings)
    if key is None or not cookie_value:
        return None
    return _judge_mac(key, f"judge-csrf:{cookie_value}")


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


class JudgeAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1, max_length=200)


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


@router.post("/judge-access")
def judge_access(
    body: JudgeAccessRequest,
    settings: SettingsDep,
    connection: ConnectionDep,
    response: Response,
) -> dict[str, Any]:
    """Redeem the shared judge code for a signed cookie. No wallet involved."""
    if not settings.judge_gate_enabled:
        raise ApiError(
            503, "judge_gate_disabled", "Judge access is not configured on this deployment."
        )
    configured = settings.judge_access_code
    assert configured is not None
    if not hmac.compare_digest(body.code, configured.get_secret_value()):
        raise ApiError(401, "invalid_access_code", "That access code was not accepted.")
    now = _now()
    # backtest_jobs.owner references accounts; the shared judge identity
    # needs its sentinel row before any bounded run can reserve work.
    connection.execute(
        "INSERT INTO accounts(address,created_at) VALUES (?,?) ON CONFLICT DO NOTHING",
        (JUDGE_OWNER, now),
    )
    token = mint_judge_token(settings, now=now)
    assert token is not None
    response.set_cookie(
        JUDGE_COOKIE_NAME,
        token,
        max_age=JUDGE_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=_secure(settings),
        path="/",
    )
    return {"judge_active": True, "expires_at": now + JUDGE_TTL_SECONDS}


@router.get("/access")
def access(request: Request, connection: ConnectionDep, settings: SettingsDep) -> dict[str, Any]:
    account = _account(request, connection)
    now = _now()
    tier, daily, used = "guest", 0, 0
    judge_expiry = judge_identity(request, settings) if account is None else None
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
    elif judge_expiry is not None:
        tier = "judge"
        daily = settings.backtest_judge_daily
        used = connection.execute(
            "SELECT COUNT(*) FROM backtest_jobs WHERE owner=? AND started_at>=?",
            (JUDGE_OWNER, now - now % 86400),
        ).fetchone()[0]
    sign_in_required = settings.restricted and account is None and judge_expiry is None
    if sign_in_required:
        # The compulsory-login fallback quota, shown before sign-in so the
        # gate can state the free tier honestly.
        daily = settings.backtest_free_daily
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
        "judge_gate": settings.judge_gate_enabled,
        "judge_active": judge_expiry is not None,
        "sign_in_required": sign_in_required,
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
    response.delete_cookie(JUDGE_COOKIE_NAME, path="/")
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
