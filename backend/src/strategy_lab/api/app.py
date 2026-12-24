"""FastAPI surface.

One app, three route modules: the reference reads (health, the indicator
registry, universes and pools), the run registry and, later, paper sessions and
anchoring.

Every route answers in the shape the web contract validates, and every failure
answers in the contract's error envelope rather than FastAPI's default
`{"detail": ...}`, because a screen that cannot show why a request failed is a
screen that blames the user.

Simulation only: no route places an order, holds a venue key or signs anything
the user did not build in their own wallet.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from strategy_lab import __version__
from strategy_lab.api.anchor import router as anchor_router
from strategy_lab.api.auth import router as auth_router
from strategy_lab.api.errors import ApiError, api_error_handler, validation_error_handler
from strategy_lab.api.history import router as history_router
from strategy_lab.api.markets import router as markets_router
from strategy_lab.api.modellab import router as modellab_router
from strategy_lab.api.paper import router as paper_router
from strategy_lab.api.reference import router as reference_router
from strategy_lab.api.replay import router as replay_router
from strategy_lab.api.research import router as research_router
from strategy_lab.api.runs import router as runs_router
from strategy_lab.api.security import (
    BodySizeMiddleware,
    RateLimiter,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)
from strategy_lab.api.strategies import router as strategies_router
from strategy_lab.api.synthetic import router as synthetic_router
from strategy_lab.api.universe import router as universe_router
from strategy_lab.config import get_settings
from strategy_lab.store import connect


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create and migrate the database once, at boot.

    The schema is applied here rather than on the first request, so the health
    probe can open the database read-only and a fresh volume still comes up
    healthy. A probe that had to create the file it checks would be a probe that
    changes the thing it is measuring.
    """
    settings = get_settings()
    origin = urlsplit(settings.web_origin)
    if settings.restricted and (
        settings.database_url is None
        or origin.netloc != settings.siws_domain
        or origin.path
        or origin.query
        or origin.fragment
        or origin.username
        or (origin.scheme != "https" and origin.hostname not in {"localhost", "127.0.0.1", "::1"})
    ):
        raise RuntimeError(
            "Public access requires PostgreSQL and an exact HTTPS web origin and SIWS domain"
        )
    connection = connect(settings.database)
    try:
        from strategy_lab.modellab.store import initialise as initialise_modellab

        initialise_modellab(connection)
        if settings.database_url is not None:
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key='postgres'"
            ).fetchone()
            if not row or row[0] != "3":
                raise RuntimeError("Apply the PostgreSQL migration before serving requests")
    finally:
        connection.close()
    try:
        yield
    finally:
        if settings.database_url is not None:
            from strategy_lab.postgres import close_pools

            close_pools()


app = FastAPI(
    lifespan=lifespan,
    title="Solana Strategy Lab",
    version=__version__,
    description=(
        "Historical simulations using available indexed Solana pool history. "
        "Simulation only: no live orders, ever."
    ),
)


def _allowed_origins() -> list[str]:
    return [get_settings().web_origin]


_limiter = RateLimiter()
app.add_middleware(BodySizeMiddleware)
app.add_middleware(
    RateLimitMiddleware,
    limiter=_limiter,
    trust_proxy=get_settings().trust_proxy,
)
app.add_middleware(
    SecurityHeadersMiddleware,
    secure=get_settings().web_origin.startswith("https://"),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["content-type", "x-strategy-csrf"],
    expose_headers=["Retry-After"],
)

app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.include_router(reference_router)
app.include_router(research_router)
app.include_router(markets_router)
app.include_router(modellab_router)
app.include_router(runs_router)
app.include_router(replay_router)
app.include_router(auth_router)
app.include_router(strategies_router)
if not get_settings().restricted:
    app.include_router(paper_router)
    app.include_router(anchor_router)
    app.include_router(synthetic_router)
# History stays registered in restricted mode: discovery refuses itself there,
# and history loads require a wallet session (the mutation guard), a
# configured key, the shared single-flight lock and the hourly allowance.
app.include_router(history_router)
app.include_router(universe_router)
