"""Rate limits and response headers, in two middleware and nothing else.

One place decides both, because a limit that lives on a route is a limit a new
route forgets. The table below is deliberately short: it names the endpoints that
cost the most, and everything else gets a generous default.

Limits are per client address. Behind a proxy every request looks like the
proxy, so `TRUST_PROXY` makes the first `X-Forwarded-For` entry the key; it is off
by default, because trusting a header nobody validates is how a rate limit
becomes decorative.

The headers are the ones a JSON API can keep: no HTML is ever served, so the
content policy is `default-src 'none'`, and framing is denied outright.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

__all__ = [
    "LIMITS",
    "SECURITY_HEADERS",
    "RateLimitMiddleware",
    "RateLimiter",
    "SecurityHeadersMiddleware",
    "client_key",
    "hsts_header",
]

# endpoint pattern: (requests, window seconds). First match wins, so the
# expensive and the cheap are listed before the default.
LIMITS: tuple[tuple[str, int, int], ...] = (
    ("POST /api/runs", 6, 60),
    ("POST /api/paper/sessions", 6, 60),
    ("POST /api/auth/nonce", 20, 60),
    ("POST /api/auth/verify", 20, 60),
    ("POST /api/anchor/prepare", 10, 60),
    ("POST /api/anchor/confirm", 10, 60),
    ("GET /api/anchor/verify", 10, 60),
    ("GET /api/runs/{id}/reproduce", 10, 60),
    ("POST /api/paper/sessions/{id}/verify", 10, 60),
    ("WRITE", 30, 60),
    ("DEFAULT", 300, 60),
)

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


def _rule(method: str, path: str) -> tuple[int, int]:
    for pattern, limit, window in LIMITS:
        if pattern in {"WRITE", "DEFAULT"}:
            continue
        wanted_method, _, wanted_path = pattern.partition(" ")
        if method != wanted_method:
            continue
        if _matches(wanted_path, path):
            return limit, window
    if method not in {"GET", "HEAD", "OPTIONS"}:
        for pattern, limit, window in LIMITS:
            if pattern == "WRITE":
                return limit, window
    for pattern, limit, window in LIMITS:
        if pattern == "DEFAULT":
            return limit, window
    return 300, 60


def _matches(pattern: str, path: str) -> bool:
    """A path template matches when its literal segments do and its slots do not care."""
    wanted = pattern.strip("/").split("/")
    actual = path.strip("/").split("/")
    if len(actual) < len(wanted):
        return False
    for want, got in zip(wanted, actual, strict=False):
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


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, *, limiter: RateLimiter, trust_proxy: bool) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._limiter = limiter
        self._trust_proxy = trust_proxy

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not request.url.path.startswith("/api/"):
            return await call_next(request)
        limit, window = _rule(request.method, request.url.path)
        identity = client_key(request, trust_proxy=self._trust_proxy)
        key = f"{identity}:{request.method}:{request.url.path}"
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
