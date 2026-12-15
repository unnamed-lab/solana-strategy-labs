"""Private saved-strategy API with wallet and guest ownership."""

from __future__ import annotations

import hmac
import time
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from strategy_lab.api.auth import (
    COOKIE_NAME,
    JUDGE_COOKIE_NAME,
    JUDGE_OWNER,
    judge_csrf,
    judge_identity,
)
from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.security import MAX_BODY_BYTES
from strategy_lab.auth.store import AuthStore
from strategy_lab.strategy.saved import (
    GUEST_TTL_SECONDS,
    GuestSession,
    SavedStrategiesError,
    SavedStrategyStore,
    csrf_token_for_session,
    owner_key,
    token_hash,
)

__all__ = ["GUEST_COOKIE_NAME", "router"]

router = APIRouter(prefix="/api/strategies", tags=["strategies"])
GUEST_COOKIE_NAME = "sslab_strategy_guest"


class CreateStrategyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    document: dict[str, Any]
    builder: dict[str, Any] | None = None


class UpdateStrategyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    document: dict[str, Any] | None = None
    builder: dict[str, Any] | None = None
    archived: bool | None = None
    expected_revision: int = Field(ge=1)


def _now() -> int:
    return int(time.time())


def _trusted_request(request: Request, origin: str) -> None:
    request_origin = request.headers.get("origin")
    fetch_site = request.headers.get("sec-fetch-site", "").lower()
    if request_origin is not None and request_origin != origin:
        raise ApiError(403, "origin_refused", "This request did not come from the trusted app.")
    if fetch_site == "cross-site":
        raise ApiError(403, "origin_refused", "Cross-site requests are not accepted.")


def _mutation_guard(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    csrf_token: str | None,
) -> str:
    if request.headers.get("origin") != settings.web_origin:
        raise ApiError(403, "origin_refused", "A trusted Origin header is required.")
    if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
        raise ApiError(403, "origin_refused", "Cross-site requests are not accepted.")
    if not csrf_token:
        raise ApiError(403, "csrf_refused", "Load the strategy session before changing drafts.")

    now = _now()
    auth_token = request.cookies.get(COOKIE_NAME)
    account = AuthStore(connection).session(auth_token or "", now=now)
    if account is not None and auth_token:
        row = connection.execute(
            "SELECT csrf_hash FROM auth_sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash(auth_token), now),
        ).fetchone()
        if (
            row is not None
            and row["csrf_hash"] is not None
            and hmac.compare_digest(str(row["csrf_hash"]), token_hash(csrf_token))
        ):
            return f"wallet:{account.address}"
        raise ApiError(403, "csrf_refused", "The strategy session token is invalid or expired.")

    if judge_identity(request, settings) is not None:
        expected = judge_csrf(settings, request.cookies.get(JUDGE_COOKIE_NAME, ""))
        if expected is not None and hmac.compare_digest(csrf_token, expected):
            return f"wallet:{JUDGE_OWNER}"
        raise ApiError(403, "csrf_refused", "The strategy session token is invalid or expired.")

    if settings.restricted:
        raise ApiError(401, "login_required", "Sign in to save a private strategy.")
    guest_token = request.cookies.get(GUEST_COOKIE_NAME)
    guest_sessions = GuestSession(connection)
    if guest_token:
        guest_sessions.purge_expired(now=now)
    if guest_token and guest_sessions.csrf_matches(guest_token, csrf_token, now=now):
        return owner_key(wallet=None, guest_token=guest_token) or ""
    raise ApiError(403, "csrf_refused", "The strategy session token is invalid or expired.")


def _store_call[T](call: Callable[[], T]) -> T:
    try:
        return call()
    except SavedStrategiesError as exc:
        raise ApiError(exc.status_code, exc.code, str(exc), exc.field_errors) from exc


async def _bounded_body(request: Request) -> bytes:
    """Cap streamed strategy bodies when no Content-Length was supplied."""
    content_length = request.headers.get("content-length")
    if (
        content_length is not None
        and content_length.isdigit()
        and int(content_length) > MAX_BODY_BYTES
    ):
        raise ApiError(
            413,
            "payload_too_large",
            f"The request body is larger than {MAX_BODY_BYTES} bytes.",
        )
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            raise ApiError(
                413,
                "payload_too_large",
                f"The request body is larger than {MAX_BODY_BYTES} bytes.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def _create_body(request: Request) -> CreateStrategyRequest:
    try:
        return CreateStrategyRequest.model_validate_json(await _bounded_body(request))
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(), body=None) from exc


async def _update_body(request: Request) -> UpdateStrategyRequest:
    try:
        return UpdateStrategyRequest.model_validate_json(await _bounded_body(request))
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(), body=None) from exc


@router.get("/session")
def strategy_session(
    request: Request,
    response: Response,
    connection: ConnectionDep,
    settings: SettingsDep,
) -> dict[str, int | str]:
    """Return a CSRF token and establish an isolated anonymous draft identity."""
    _trusted_request(request, settings.web_origin)
    now = _now()
    auth_token = request.cookies.get(COOKIE_NAME)
    account = AuthStore(connection).session(auth_token or "", now=now)
    if account is not None and auth_token:
        # Wallet identity wins over a leftover judge cookie: run creation and
        # the mutation guard resolve wallet first, so the CSRF must too.
        csrf_token = csrf_token_for_session(auth_token)
        connection.execute(
            "UPDATE auth_sessions SET csrf_hash = ? WHERE token_hash = ? AND expires_at > ?",
            (token_hash(csrf_token), token_hash(auth_token), now),
        )
        return {"csrf_token": csrf_token}
    if judge_identity(request, settings) is not None:
        csrf = judge_csrf(settings, request.cookies.get(JUDGE_COOKIE_NAME, ""))
        if csrf is not None:
            return {"csrf_token": csrf}

    guest_token, csrf_token, expires_at, created = GuestSession(connection).get_or_create(
        request.cookies.get(GUEST_COOKIE_NAME), now=now
    )
    if created:
        response.set_cookie(
            GUEST_COOKIE_NAME,
            guest_token,
            max_age=GUEST_TTL_SECONDS,
            expires=expires_at,
            httponly=True,
            samesite="lax",
            secure=settings.web_origin.startswith("https://"),
            path="/",
        )
    return {"csrf_token": csrf_token}


@router.get("")
def list_strategies(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    owner = _owner(request, connection, settings)
    strategies = _store_call(
        lambda: SavedStrategyStore(connection).list(owner, limit=limit, offset=offset)
    )
    return {"strategies": [strategy.model_dump(mode="json") for strategy in strategies]}


@router.post("")
def create_strategy(
    body: Annotated[CreateStrategyRequest, Depends(_create_body)],
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    owner = _mutation_guard(request, connection, settings, x_strategy_csrf)
    strategy = _store_call(
        lambda: SavedStrategyStore(connection).create(owner, body.document, builder=body.builder)
    )
    return {"strategy": strategy.model_dump(mode="json")}


@router.get("/{strategy_id}")
def get_strategy(
    strategy_id: Annotated[str, Path(min_length=1, max_length=64)],
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    owner = _owner(request, connection, settings)
    strategy = _store_call(lambda: SavedStrategyStore(connection).get(owner, strategy_id))
    if strategy is None:
        raise ApiError(404, "not_found", "No saved strategy with that id.")
    return {"strategy": strategy.model_dump(mode="json")}


@router.patch("/{strategy_id}")
def update_strategy(
    strategy_id: Annotated[str, Path(min_length=1, max_length=64)],
    body: Annotated[UpdateStrategyRequest, Depends(_update_body)],
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    owner = _mutation_guard(request, connection, settings, x_strategy_csrf)
    strategy = _store_call(
        lambda: SavedStrategyStore(connection).update(
            owner,
            strategy_id,
            expected_revision=body.expected_revision,
            document=body.document,
            builder=body.builder,
            archived=body.archived,
        )
    )
    return {"strategy": strategy.model_dump(mode="json")}


@router.delete("/{strategy_id}")
def delete_strategy(
    strategy_id: Annotated[str, Path(min_length=1, max_length=64)],
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    expected_revision: Annotated[int, Query(ge=1)],
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, bool]:
    owner = _mutation_guard(request, connection, settings, x_strategy_csrf)
    _store_call(
        lambda: SavedStrategyStore(connection).delete(
            owner, strategy_id, expected_revision=expected_revision
        )
    )
    return {"deleted": True}


def _owner(request: Request, connection: ConnectionDep, settings: SettingsDep) -> str:
    now = _now()
    auth_token = request.cookies.get(COOKIE_NAME)
    account = AuthStore(connection).session(auth_token or "", now=now)
    if account is not None:
        return f"wallet:{account.address}"
    if judge_identity(request, settings) is not None:
        return f"wallet:{JUDGE_OWNER}"
    guest_token = request.cookies.get(GUEST_COOKIE_NAME)
    if guest_token:
        GuestSession(connection).purge_expired(now=now)
        row = connection.execute(
            "SELECT 1 FROM strategy_guest_sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash(guest_token), now),
        ).fetchone()
        if row is not None:
            return owner_key(wallet=None, guest_token=guest_token) or ""
    raise ApiError(401, "strategy_session_required", "Load the strategy session to continue.")
