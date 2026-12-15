"""Rate limits, bounded request bodies and response headers.

One place decides both, because a limit that lives on a route is a limit a new
route forgets. The table below is deliberately short: it names the endpoints that
cost the most, and everything else gets a generous default.

Public limits apply to the peer and any verified identity. When configured,
only known ingress peers may supply the final forwarded address.

The headers are the ones a JSON API can keep: no HTML is ever served, so the
content policy is `default-src 'none'`, and framing is denied outright.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
import time
from collections import defaultdict, deque
from collections.abc import Callable
from contextlib import closing, suppress
from ipaddress import ip_address

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from strategy_lab.api.errors import error_body
from strategy_lab.api.run_access import run_identity
from strategy_lab.config import Settings, get_settings
from strategy_lab.store import connect

log = logging.getLogger(__name__)

__all__ = [
    "LIMITS",
    "MAX_BODY_BYTES",
    "SECURITY_HEADERS",
    "BodySizeMiddleware",
    "RateLimitMiddleware",
    "RateLimiter",
    "SecurityHeadersMiddleware",
    "client_key",
    "hsts_header",
]

# endpoint pattern: (requests, window seconds). First match wins, so the
# expensive and the cheap are listed before the default.
LIMITS: tuple[tuple[str, int, int], ...] = (
    ("POST /api/research/history", 6, 60),
    ("POST /api/research/discovery", 10, 60),
    ("POST /api/research/asset-history", 10, 60),
    ("POST /api/markets/search", 10, 60),
    ("POST /api/research/structures", 6, 60),
    ("POST /api/synthetic/experiment", 6, 60),
    ("POST /api/runs", 6, 60),
    ("GET /api/strategies/session", 30, 60),
    ("GET /api/pools/{id}/dataset", 20, 60),
    ("GET /api/research/pools", 30, 60),
    ("POST /api/paper/sessions", 6, 60),
    ("POST /api/paper/forward-sessions", 6, 60),
    ("POST /api/paper/forward-sessions/{id}/advance", 12, 60),
    ("POST /api/paper/forward-sessions/{id}/controls", 30, 60),
    ("POST /api/auth/nonce", 20, 60),
    ("POST /api/auth/verify", 20, 60),
    ("POST /api/auth/judge-access", 10, 60),
    ("POST /api/anchor/prepare", 10, 60),
    ("POST /api/anchor/confirm", 10, 60),
    ("GET /api/anchor/verify/{signature}", 10, 60),
    ("GET /api/runs/{id}/reproduce", 10, 60),
    ("GET /api/paper/sessions/{id}/verify", 10, 60),
    ("POST /api/paper/sessions/{id}/verify", 10, 60),
    ("GET /api/pools/{id}/candles", 60, 60),
    ("GET /api/runs/{id}/replay/v1", 60, 60),
    ("GET /api/runs/{id}/replay/v1/frames", 120, 60),
    ("POST /api/paper/sessions/{id}/verify", 10, 60),
    ("WRITE", 30, 60),
    ("DEFAULT", 300, 60),
)

# A strategy document is a few kilobytes. 256 KB is generous for one and far
# below what it takes to hold a worker, so anything larger is refused before it is
# parsed.
MAX_BODY_BYTES = 256 * 1024


SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}


class RateLimiter:
    """A sliding window per key. Small, in process, and honest about it.

    A single process holds the counters, so a second worker would double every
    limit. One always-on service is the deployment this project documents, and
    the runbook says so rather than pretending the limit is distributed.
    """

    def __init__(self, *, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def hit(self, key: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Record a request. Returns (allowed, retry_after_seconds)."""
        now = self._clock()
        window = self._hits[key]
        cutoff = now - window_seconds
        while window and window[0] <= cutoff:
            window.popleft()
        if len(window) >= limit:
            retry = max(1, int(window[0] + window_seconds - now) + 1)
            return False, retry
        window.append(now)
        return True, 0

    def reset(self) -> None:
        self._hits.clear()


def _rule(method: str, path: str) -> tuple[str, int, int]:
    """The template that matched, and its budget.

    The template is returned so the counter can key on it: keying on the concrete
    path gives every run id or session id its own bucket, which turns a limit on
    an expensive recompute into a limit per object and hands an attacker the
    whole corpus from the public list routes.
    """
    for pattern, limit, window in LIMITS:
        if pattern in {"WRITE", "DEFAULT"}:
            continue
        wanted_method, _, wanted_path = pattern.partition(" ")
        if method != wanted_method:
            continue
        if _matches(wanted_path, path):
            return pattern, limit, window
    if method not in {"GET", "HEAD", "OPTIONS"}:
        for pattern, limit, window in LIMITS:
            if pattern == "WRITE":
                return pattern, limit, window
    for pattern, limit, window in LIMITS:
        if pattern == "DEFAULT":
            return pattern, limit, window
    return "DEFAULT", 300, 60


def _matches(pattern: str, path: str) -> bool:
    """An exact segment match, with `{slot}` matching any one segment.

    Exact length on purpose: a prefix match would let a path with a variable
    segment fall into its parent's bucket, so `POST /api/paper/sessions/{id}/verify`
    would share a counter with `POST /api/paper/sessions` and the tighter limit on
    the recompute would never apply.
    """
    wanted = pattern.strip("/").split("/")
    actual = path.strip("/").split("/")
    if len(actual) != len(wanted):
        return False
    for want, got in zip(wanted, actual, strict=True):
        if want.startswith("{") and want.endswith("}"):
            continue
        if want != got:
            return False
    return True


def client_key(request: Request, *, trust_proxy: bool) -> str:
    if trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            first = forwarded.split(",")[0].strip()
            if first:
                return first
    return request.client.host if request.client is not None else "unknown"


def shared_limit(request: Request, settings: Settings, *, now: int) -> int:
    template, default, window = _rule(request.method, request.url.path)
    limit = settings.endpoint_limits.get(template, default)
    peer = client_key(request, trust_proxy=False)
    if settings.trust_proxy and peer in settings.trusted_proxies:
        with suppress(ValueError):
            peer = str(
                ip_address(request.headers.get("x-forwarded-for", "").split(",")[-1].strip())
            )
    start = now - now % window
    with closing(connect(settings.database)) as db:
        identity = run_identity(request, db, settings)
        subjects = ["ip:" + peer]
        if identity:
            subjects.append("owner:" + identity.owner)
        db.execute("BEGIN")
        for subject in subjects:
            for rule, ceiling in [
                ("ALL", settings.endpoint_limits.get("ALL", 300)),
                (template, limit),
            ]:
                key = hashlib.sha256(f"{subject}:{rule}".encode()).hexdigest()
                hit = db.execute(
                    """INSERT INTO request_usage(bucket,window_start,hits) VALUES (?,?,1)
                    ON CONFLICT(bucket) DO UPDATE SET window_start=excluded.window_start,
                    hits=CASE WHEN request_usage.window_start=excluded.window_start
                    THEN request_usage.hits+1 ELSE 1 END RETURNING hits""",
                    (key, start),
                ).fetchall()[0][0]
                if hit > ceiling:
                    db.execute("COMMIT")
                    return start + window - now
        db.execute("DELETE FROM request_usage WHERE window_start<?", (start - 3600,))
        db.execute("COMMIT")
    return 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, *, limiter: RateLimiter, trust_proxy: bool) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._limiter = limiter
        self._trust_proxy = trust_proxy

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not request.url.path.startswith("/api/"):
            return await call_next(request)
        settings = get_settings()
        if settings.restricted:
            try:
                retry = await run_in_threadpool(
                    shared_limit, request, settings, now=int(time.time())
                )
            except sqlite3.Error:
                # One fresh attempt: pool waits and lock queues are transient,
                # and a silent 503 here reads as a broken product.
                try:
                    retry = await run_in_threadpool(
                        shared_limit, request, settings, now=int(time.time())
                    )
                except sqlite3.Error:
                    log.exception("rate_limit.storage_failed path=%s", request.url.path)
                    return JSONResponse(
                        error_body("storage_unavailable", "Storage unavailable. Retry shortly."),
                        503,
                    )
            if retry:
                return _too_many(retry)
            return await call_next(request)
        template, limit, window = _rule(request.method, request.url.path)
        peer = client_key(request, trust_proxy=False)
        identity = client_key(
            request, trust_proxy=self._trust_proxy and peer in settings.trusted_proxies
        )
        if request.method in {"GET", "HEAD"}:
            allowed, retry_after = self._limiter.hit(
                f"{identity}:READ_GLOBAL", limit=300, window_seconds=60
            )
            if not allowed:
                return _too_many(retry_after)
        key = f"{identity}:{template}"
        allowed, retry_after = self._limiter.hit(key, limit=limit, window_seconds=window)
        if not allowed:
            return _too_many(retry_after)
        return await call_next(request)


def _too_many(retry_after: int) -> Response:
    import json

    body = {
        "error": {
            "code": "rate_limited",
            "message": (
                f"Too many requests. Try again in {retry_after} second(s); the limit keeps "
                "the demo and the data budget for everyone."
            ),
        }
    }
    return Response(
        content=json.dumps(body),
        status_code=429,
        media_type="application/json",
        headers={"Retry-After": str(retry_after)},
    )


def hsts_header(*, secure: bool) -> dict[str, str]:
    """Only over https: a browser that sees HSTS on plain http cannot undo it."""
    if not secure:
        return {}
    return {"Strict-Transport-Security": "max-age=31536000; includeSubDomains"}


class BodySizeMiddleware(BaseHTTPMiddleware):
    """Refuse an oversized body before a parser has to look at it."""

    def __init__(self, app: object, *, limit: int = MAX_BODY_BYTES) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._limit = limit

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        header = request.headers.get("content-length")
        # Only the stateless chart endpoint accepts an OHLCV series (up to 50k rows).
        limit = (
            6 * 1024 * 1024
            if request.method == "POST" and request.url.path == "/api/research/structures"
            else self._limit
        )
        oversized = header is not None and (
            not header.isdecimal() or len(header) > 10 or int(header) > limit
        )
        if not oversized and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            import asyncio

            parts = bytearray()
            try:
                async with asyncio.timeout(10):
                    async for chunk in request.stream():
                        if len(parts) + len(chunk) > limit:
                            oversized = True
                            break
                        parts.extend(chunk)
            except TimeoutError:
                return JSONResponse(error_body("timeout", "Request body timed out."), 408)
            # Starlette's cached request replays this bounded body to the parser.
            request._body = bytes(parts)
        if oversized:
            import json

            body = {
                "error": {
                    "code": "payload_too_large",
                    "message": (
                        f"The request body is larger than {limit} bytes. A strategy "
                        "document is a few kilobytes."
                    ),
                }
            }
            return Response(
                content=json.dumps(body),
                status_code=413,
                media_type="application/json",
            )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, *, secure: bool) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._secure = secure

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        for name, value in hsts_header(secure=self._secure).items():
            response.headers.setdefault(name, value)
        response.headers.setdefault("Cache-Control", "no-store")
        return response
